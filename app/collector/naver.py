from __future__ import annotations

import re
from email.utils import parsedate_to_datetime

import requests

from app.config import Settings
from app.models.schemas import RawArticle

NAVER_NEWS_ENDPOINT = "https://openapi.naver.com/v1/search/news.json"


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", text).strip()


def search_news(query: str, settings: Settings, display: int, sort: str = "date") -> list[RawArticle]:
    headers = {
        "X-Naver-Client-Id": settings.naver_client_id,
        "X-Naver-Client-Secret": settings.naver_client_secret,
    }
    params = {"query": query, "display": display, "start": 1, "sort": sort}
    response = requests.get(NAVER_NEWS_ENDPOINT, headers=headers, params=params, timeout=30)
    response.raise_for_status()
    items = response.json().get("items", [])

    records: list[RawArticle] = []
    for item in items:
        pub_raw = item.get("pubDate", "")
        try:
            published = parsedate_to_datetime(pub_raw)
        except Exception:
            published = None

        records.append(
            RawArticle(
                query=query,
                title=_strip_html(item.get("title", "")),
                description=_strip_html(item.get("description", "")),
                link=item.get("link") or "",
                origin_link=item.get("originallink") or "",
                source="naver",
                published_at=published,
            )
        )
    return records
