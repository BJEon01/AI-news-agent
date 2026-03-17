from __future__ import annotations

from datetime import date

import requests

from app.config import Settings
from app.models.schemas import IssueCluster

NOTION_API_BASE = "https://api.notion.com/v1"


def _headers(settings: Settings) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.notion_token}",
        "Notion-Version": settings.notion_version,
        "Content-Type": "application/json",
    }


def _page_exists_by_url(url: str, settings: Settings) -> bool:
    if not url:
        return False

    payload = {"filter": {"property": "링크", "rich_text": {"equals": url}}}
    response = requests.post(
        f"{NOTION_API_BASE}/databases/{settings.notion_database_id}/query",
        headers=_headers(settings),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    return bool(response.json().get("results"))


def publish_issues_to_notion(issues: list[IssueCluster], run_date: date, settings: Settings) -> int:
    if not settings.notion_enabled:
        return 0

    created = 0
    for issue in issues:
        url = issue.article_urls[0] if issue.article_urls else ""
        if _page_exists_by_url(url, settings):
            continue

        props = {
            "제목": {"title": [{"text": {"content": issue.label[:200]}}]},
            "분야": {"multi_select": [{"name": issue.category}]},
            "키워드": {"rich_text": [{"text": {"content": ", ".join(issue.trigger_keywords)[:2000]}}]},
            "한줄요약": {"rich_text": [{"text": {"content": issue.summary[:1000]}}]},
            "날짜": {"date": {"start": run_date.isoformat()}},
            "링크": {"rich_text": [{"text": {"content": url[:2000]}}]},
        }

        def h3(text: str) -> dict:
            return {
                "object": "block",
                "type": "heading_3",
                "heading_3": {"rich_text": [{"type": "text", "text": {"content": text}}]},
            }

        def p(text: str) -> dict:
            return {
                "object": "block",
                "type": "paragraph",
                "paragraph": {"rich_text": [{"type": "text", "text": {"content": (text or "")[:2000]}}]},
            }

        def bul(items: list[str]) -> list[dict]:
            blocks = []
            for item in items:
                item = item.strip()
                if not item:
                    continue
                blocks.append(
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {
                            "rich_text": [{"type": "text", "text": {"content": item[:600]}}]
                        },
                    }
                )
            return blocks

        children = [
            h3("요약"),
            p(issue.summary),
            h3("핵심 숫자/신호"),
        ]
        children.extend(bul(issue.key_numbers))
        children.append(h3("트리거"))
        children.extend(bul(issue.trigger_keywords))
        children.append(h3("근거 링크"))
        children.extend(bul(issue.article_urls[:5]))

        payload = {"parent": {"database_id": settings.notion_database_id}, "properties": props, "children": children}
        response = requests.post(f"{NOTION_API_BASE}/pages", headers=_headers(settings), json=payload, timeout=30)
        if response.status_code < 400:
            created += 1
    return created
