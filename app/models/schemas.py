from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class RawArticle(BaseModel):
    query: str
    title: str
    description: str
    link: str
    origin_link: str = ""
    source: str = "naver"
    published_at: datetime | None = None

    @property
    def canonical_url(self) -> str:
        return self.origin_link or self.link


class ArticleRecord(BaseModel):
    query: str
    title: str
    description: str
    link: str
    origin_link: str = ""
    source: str = "naver"
    published_at: datetime | None = None
    body_text: str = ""
    article_hash: str = ""

    should_keep: bool = False
    category: str = ""
    importance_score: int = 1
    one_liner: str = ""
    summary: str = ""
    key_points: list[str] = Field(default_factory=list)
    key_numbers: list[str] = Field(default_factory=list)
    trigger_keywords: list[str] = Field(default_factory=list)

    @property
    def canonical_url(self) -> str:
        return self.origin_link or self.link


class IssueCluster(BaseModel):
    issue_id: str
    label: str
    category: str
    summary: str
    trend_score: float
    importance_score: int
    article_urls: list[str] = Field(default_factory=list)
    key_numbers: list[str] = Field(default_factory=list)
    trigger_keywords: list[str] = Field(default_factory=list)
    evidence_snippets: list[str] = Field(default_factory=list)


class DailyBriefing(BaseModel):
    run_date: date
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    top_issues_by_category: dict[str, list[IssueCluster]] = Field(default_factory=dict)
    watchlist: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)
