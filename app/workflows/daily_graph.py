from __future__ import annotations

import logging
from datetime import date
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.classifier.categorize import classify_article
from app.cleaner.extract import extract_article_text, hash_text
from app.clusterer.issues import cluster_articles, top_issues_by_category
from app.collector.naver import search_news
from app.config import get_settings
from app.llm.codex_client import CodexClient
from app.models.schemas import ArticleRecord, DailyBriefing, IssueCluster, RawArticle
from app.publisher.notion import publish_issues_to_notion
from app.trend.signals import build_watchlist, summarize_signals

logger = logging.getLogger(__name__)


class WorkflowState(TypedDict, total=False):
    queries: list[str]
    raw_articles: list[RawArticle]
    records: list[ArticleRecord]
    kept_records: list[ArticleRecord]
    issues: list[IssueCluster]
    top_issues: list[IssueCluster]
    briefing: DailyBriefing
    published_count: int


def _collect_node(state: WorkflowState) -> WorkflowState:
    settings = get_settings()
    queries = state.get("queries") or settings.query_seeds
    if not settings.naver_client_id or not settings.naver_client_secret:
        raise RuntimeError("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET is required")

    collected: list[RawArticle] = []
    for query in queries:
        try:
            collected.extend(search_news(query, settings=settings, display=settings.max_per_query))
        except Exception as exc:
            logger.warning("collector failed for query=%s: %s", query, exc)

    seen = set()
    unique: list[RawArticle] = []
    for item in collected:
        url = item.canonical_url
        if not url or url in seen:
            continue
        seen.add(url)
        unique.append(item)
    logger.info("collect done: %d", len(unique))
    return {"raw_articles": unique}


def _clean_node(state: WorkflowState) -> WorkflowState:
    raw_articles = state.get("raw_articles", [])
    records: list[ArticleRecord] = []
    for raw in raw_articles:
        text, _source = extract_article_text(raw.link, raw.origin_link, raw.description)
        text = text or raw.description
        records.append(
            ArticleRecord(
                query=raw.query,
                title=raw.title,
                description=raw.description,
                link=raw.link,
                origin_link=raw.origin_link,
                source=raw.source,
                published_at=raw.published_at,
                body_text=text,
                article_hash=hash_text(text),
            )
        )
    logger.info("clean done: %d", len(records))
    return {"records": records}


def _classify_node(state: WorkflowState) -> WorkflowState:
    settings = get_settings()
    records = state.get("records", [])
    client = CodexClient(settings.codex_path)

    kept: list[ArticleRecord] = []
    for item in records:
        row = classify_article(item, settings=settings, client=client)
        if row.should_keep and row.category in settings.categories:
            kept.append(row)

    logger.info("classify done: kept=%d / total=%d", len(kept), len(records))
    return {"kept_records": kept}


def _cluster_node(state: WorkflowState) -> WorkflowState:
    kept_records = state.get("kept_records", [])
    issues = cluster_articles(kept_records)
    logger.info("cluster done: %d issues", len(issues))
    return {"issues": issues}


def _analyze_node(state: WorkflowState) -> WorkflowState:
    settings = get_settings()
    raw_count = len(state.get("raw_articles", []))
    kept_count = len(state.get("kept_records", []))
    issues = state.get("issues", [])

    grouped = top_issues_by_category(issues, top_n=3)
    top_issues = sorted(issues, key=lambda x: (x.trend_score, x.importance_score), reverse=True)[: settings.save_top_n]

    signals = summarize_signals(issues)
    briefing = DailyBriefing(
        run_date=date.today(),
        top_issues_by_category=grouped,
        watchlist=build_watchlist(issues),
        meta={
            "raw_count": raw_count,
            "kept_count": kept_count,
            "issue_count": len(issues),
            **signals,
        },
    )
    logger.info("analyze done: top_issues=%d", len(top_issues))
    return {"briefing": briefing, "top_issues": top_issues}


def _publish_node(state: WorkflowState) -> WorkflowState:
    top_issues = state.get("top_issues", [])
    briefing = state.get("briefing")

    settings = get_settings()
    if not settings.notion_enabled:
        raise RuntimeError("NOTION_TOKEN / NOTION_DATABASE_ID is required for Notion-only mode")

    published_count = 0
    try:
        if briefing is not None and top_issues:
            published_count = publish_issues_to_notion(top_issues, briefing.run_date, settings)
    except Exception as exc:
        logger.warning("notion publish failed: %s", exc)

    logger.info("publish done: notion=%d", published_count)
    return {"published_count": published_count}


def build_daily_graph():
    graph = StateGraph(WorkflowState)
    graph.add_node("collect", _collect_node)
    graph.add_node("clean", _clean_node)
    graph.add_node("classify", _classify_node)
    graph.add_node("cluster", _cluster_node)
    graph.add_node("analyze", _analyze_node)
    graph.add_node("publish", _publish_node)

    graph.set_entry_point("collect")
    graph.add_edge("collect", "clean")
    graph.add_edge("clean", "classify")
    graph.add_edge("classify", "cluster")
    graph.add_edge("cluster", "analyze")
    graph.add_edge("analyze", "publish")
    graph.add_edge("publish", END)
    return graph.compile()


def run_daily_workflow(queries: list[str] | None = None) -> WorkflowState:
    settings = get_settings()
    app = build_daily_graph()
    initial: WorkflowState = {"queries": queries or settings.query_seeds}
    return app.invoke(initial)
