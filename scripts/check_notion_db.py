from __future__ import annotations

import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")
NOTION_VERSION = os.getenv("NOTION_VERSION", "2022-06-28")


def headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def main() -> None:
    if not NOTION_TOKEN or not NOTION_DATABASE_ID:
        print("Missing NOTION_TOKEN or NOTION_DATABASE_ID in .env")
        return

    response = requests.get(
        f"https://api.notion.com/v1/databases/{NOTION_DATABASE_ID}",
        headers=headers(),
        timeout=30,
    )
    print("status:", response.status_code)
    print(response.text)

    if response.status_code != 200:
        return

    data = response.json()
    props = data.get("properties", {})
    print("\n=== properties ===")
    for key, value in props.items():
        print(key, "->", value.get("type"))


if __name__ == "__main__":
    main()
