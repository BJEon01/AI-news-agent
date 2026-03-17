from __future__ import annotations

import json

from app.logging_utils import configure_logging
from app.workflows.daily_graph import run_daily_workflow


def main() -> None:
    configure_logging()
    try:
        state = run_daily_workflow()
    except Exception as exc:
        print(f"[ERROR] workflow failed: {exc}")
        return

    briefing = state.get("briefing")
    published_count = state.get("published_count", 0)

    if briefing is None:
        print("[ERROR] briefing not generated")
        return

    print("[OK] Daily briefing generated")
    print(f"- run_date: {briefing.run_date}")
    print(f"- meta: {json.dumps(briefing.meta, ensure_ascii=False)}")
    print(f"- watchlist_count: {len(briefing.watchlist)}")
    print(f"- notion_published: {published_count}")
    for category, issues in briefing.top_issues_by_category.items():
        print(f"  - {category}: {len(issues)} issues")


if __name__ == "__main__":
    main()
