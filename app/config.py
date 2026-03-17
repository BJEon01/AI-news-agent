from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _csv(value: str) -> list[str]:
    return [x.strip() for x in value.split(",") if x.strip()]


@dataclass
class Settings:
    naver_client_id: str = os.getenv("NAVER_CLIENT_ID", "")
    naver_client_secret: str = os.getenv("NAVER_CLIENT_SECRET", "")

    notion_token: str = os.getenv("NOTION_TOKEN", "")
    notion_database_id: str = os.getenv("NOTION_DATABASE_ID", "")
    notion_version: str = os.getenv("NOTION_VERSION", "2022-06-28")

    codex_path: str = os.path.expandvars(os.getenv("CODEX_PATH", r"%APPDATA%\npm\codex.cmd"))

    max_per_query: int = int(os.getenv("MAX_PER_QUERY", "2"))
    save_top_n: int = int(os.getenv("SAVE_TOP_N", "3"))
    lookback_days: int = int(os.getenv("LOOKBACK_DAYS", "7"))

    categories: list[str] = field(
        default_factory=lambda: _csv(
            os.getenv(
                "CATEGORIES",
                "경제,정치,IT,사회,국제,오피니언,종합,생활금융,부동산,라이프스타일,산업,문화예술교육",
            )
        )
    )
    query_seeds: list[str] = field(
        default_factory=lambda: _csv(
            os.getenv(
                "QUERY_SEEDS",
                "금리,환율,물가,부동산,주식,반도체,연금,복지,교육,건강,생활물가,미국,중국,일본,러시아,우크라이나,중동",
            )
        )
    )

    @property
    def notion_enabled(self) -> bool:
        return bool(self.notion_token and self.notion_database_id)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
