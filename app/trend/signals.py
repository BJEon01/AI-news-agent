from __future__ import annotations

from collections import Counter

from app.models.schemas import IssueCluster


def build_watchlist(issues: list[IssueCluster], top_n: int = 6) -> list[str]:
    keywords = Counter()
    for issue in issues[:12]:
        for key in issue.trigger_keywords:
            keywords[key] += 1

    rows = []
    for keyword, count in keywords.most_common(top_n):
        rows.append(f"{keyword}: 관련 이슈 {count}건 추적 필요")
    return rows


def summarize_signals(issues: list[IssueCluster]) -> dict[str, float]:
    if not issues:
        return {"avg_trend_score": 0.0, "avg_importance": 0.0}
    avg_trend = sum(i.trend_score for i in issues) / len(issues)
    avg_importance = sum(i.importance_score for i in issues) / len(issues)
    return {"avg_trend_score": round(avg_trend, 2), "avg_importance": round(avg_importance, 2)}
