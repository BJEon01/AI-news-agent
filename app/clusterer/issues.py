from __future__ import annotations

import hashlib
from collections import defaultdict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.schemas import ArticleRecord, IssueCluster


def _issue_id(urls: list[str]) -> str:
    base = "|".join(sorted(urls))
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def _cluster_indices(texts: list[str], threshold: float = 0.45) -> list[list[int]]:
    if not texts:
        return []
    if len(texts) == 1:
        return [[0]]

    vec = TfidfVectorizer(min_df=1, ngram_range=(1, 2))
    x = vec.fit_transform(texts)
    sim = cosine_similarity(x)

    clusters: list[list[int]] = []
    for idx in range(len(texts)):
        best_cluster = -1
        best_score = -1.0
        for c_idx, cluster in enumerate(clusters):
            score = float(np.mean([sim[idx, member] for member in cluster]))
            if score > best_score:
                best_score = score
                best_cluster = c_idx
        if best_score >= threshold and best_cluster >= 0:
            clusters[best_cluster].append(idx)
        else:
            clusters.append([idx])
    return clusters


def cluster_articles(records: list[ArticleRecord]) -> list[IssueCluster]:
    if not records:
        return []

    by_category: dict[str, list[ArticleRecord]] = defaultdict(list)
    for rec in records:
        by_category[rec.category].append(rec)

    issues: list[IssueCluster] = []
    for category, items in by_category.items():
        texts = [f"{item.title} {item.one_liner} {item.summary}" for item in items]
        for cluster in _cluster_indices(texts):
            members = [items[i] for i in cluster]
            members = sorted(members, key=lambda x: x.importance_score, reverse=True)
            lead = members[0]
            urls = [m.canonical_url for m in members if m.canonical_url]
            key_numbers = []
            triggers = []
            snippets = []
            for member in members:
                key_numbers.extend(member.key_numbers[:2])
                triggers.extend(member.trigger_keywords[:2])
                if member.body_text:
                    snippets.append(member.body_text[:180])

            trend_score = float(np.mean([m.importance_score for m in members])) + min(len(members), 5) * 0.4
            issues.append(
                IssueCluster(
                    issue_id=_issue_id(urls or [lead.title]),
                    label=lead.title,
                    category=category,
                    summary=lead.summary or lead.one_liner,
                    trend_score=round(trend_score, 2),
                    importance_score=int(round(np.mean([m.importance_score for m in members]))),
                    article_urls=urls[:6],
                    key_numbers=list(dict.fromkeys(key_numbers))[:5],
                    trigger_keywords=list(dict.fromkeys(triggers))[:6],
                    evidence_snippets=snippets[:3],
                )
            )

    issues.sort(key=lambda x: (x.trend_score, x.importance_score), reverse=True)
    return issues


def top_issues_by_category(issues: list[IssueCluster], top_n: int = 3) -> dict[str, list[IssueCluster]]:
    grouped: dict[str, list[IssueCluster]] = defaultdict(list)
    for issue in issues:
        grouped[issue.category].append(issue)

    result: dict[str, list[IssueCluster]] = {}
    for category, rows in grouped.items():
        result[category] = sorted(rows, key=lambda x: (x.trend_score, x.importance_score), reverse=True)[:top_n]
    return result
