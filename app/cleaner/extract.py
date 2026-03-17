from __future__ import annotations

import hashlib
import re

import requests
from bs4 import BeautifulSoup

try:
    import trafilatura
except Exception:  # pragma: no cover
    trafilatura = None

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def hash_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def fetch_html(url: str) -> str:
    response = requests.get(url, timeout=20, headers={"User-Agent": UA})
    response.raise_for_status()
    return response.text


def extract_from_naver_news(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    selectors = [
        "#dic_area",
        "article#dic_area",
        "#newsct_article",
        "article#newsct_article",
        "div#articleBodyContents",
        "div#articeBody",
    ]
    for selector in selectors:
        node = soup.select_one(selector)
        if not node:
            continue
        text = clean_text(node.get_text(" ", strip=True))
        if len(text) >= 300:
            return text

    article = soup.find("article")
    if article:
        text = clean_text(article.get_text(" ", strip=True))
        if len(text) >= 300:
            return text
    return ""


def extract_with_trafilatura(url: str) -> str:
    if trafilatura is None:
        return ""
    try:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return ""
        text = trafilatura.extract(downloaded, include_comments=False, include_tables=False) or ""
        text = clean_text(text)
        return text if len(text) >= 300 else ""
    except Exception:
        return ""


def extract_article_text(link: str, origin_link: str, fallback_description: str) -> tuple[str, str]:
    if link and "news.naver.com" in link:
        try:
            text = extract_from_naver_news(fetch_html(link))
            if text:
                return text, "naver"
        except Exception:
            pass

    if origin_link:
        text = extract_with_trafilatura(origin_link)
        if text:
            return text, "trafilatura"

    return clean_text(fallback_description), "description"
