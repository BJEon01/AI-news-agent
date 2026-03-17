from __future__ import annotations

import os
import re
import json
import time
import subprocess
import tempfile
import textwrap
from typing import Any, Dict, List, Tuple
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

# Optional but recommended for extraction
try:
    import trafilatura
except Exception:
    trafilatura = None


# =============================================================================
# CONFIG / ENV
# =============================================================================
NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID", "")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET", "")

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")
NOTION_VERSION = os.getenv("NOTION_VERSION", "2022-06-28")

MAX_PER_QUERY = int(os.getenv("MAX_PER_QUERY", "10"))
SAVE_TOP_N = int(os.getenv("SAVE_TOP_N", "3"))

NAVER_NEWS_ENDPOINT = "https://openapi.naver.com/v1/search/news.json"
NOTION_API_BASE = "https://api.notion.com/v1"

# ✅ Codex 절대경로
DEFAULT_CODEX_CMD = r"%APPDATA%\npm\codex.cmd"
CODEX_CMD = os.path.expandvars(os.getenv("CODEX_PATH", DEFAULT_CODEX_CMD))

WORKDIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(WORKDIR, "news_schema.json")

FIELDS = [
    "경제",
    "정치",
    "IT",
    "사회",
    "국제",
    "오피니언",
    "종합",
    "생활금융",
    "부동산",
    "라이프스타일",
    "산업",
    "문화예술교육",
]

# 관심 키워드(원하면 조절)
QUERIES = [
    "금리", "환율", "물가", "부동산", "주식", "반도체",
    "노동", "연금", "복지", "교육",
    "여행", "건강", "생활물가", "식품",
    "미국", "중국", "일본", "러시아", "우크라이나", "중동"
]

EXCLUDE_HINTS = [
    "화보", "포토", "직캠", "예능", "연예", "아이돌",
    "야구", "축구", "농구", "골프", "e스포츠",
    "분양", "홍보", "협찬"
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


# =============================================================================
# UTILS
# =============================================================================
def strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", s).strip()


def clean_text(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "")).strip()


def ensure_ready() -> None:
    if not (NAVER_CLIENT_ID and NAVER_CLIENT_SECRET):
        raise RuntimeError("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 환경변수가 필요합니다.")
    if not (NOTION_TOKEN and NOTION_DATABASE_ID):
        raise RuntimeError("NOTION_TOKEN / NOTION_DATABASE_ID 환경변수가 필요합니다.")
    if not os.path.exists(CODEX_CMD):
        raise FileNotFoundError(f"codex.cmd를 찾을 수 없습니다: {CODEX_CMD}")
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(f"news_schema.json을 찾을 수 없습니다: {SCHEMA_PATH}")


# =============================================================================
# NAVER SEARCH
# =============================================================================
def naver_search_news(query: str, display: int = 10, start: int = 1, sort: str = "date") -> List[Dict[str, Any]]:
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }
    params = {"query": query, "display": display, "start": start, "sort": sort}
    r = requests.get(NAVER_NEWS_ENDPOINT, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    return r.json().get("items", [])


# =============================================================================
# ARTICLE FETCH & EXTRACT
# =============================================================================
def fetch_html(url: str) -> str:
    r = requests.get(url, timeout=20, headers={"User-Agent": UA})
    r.raise_for_status()
    return r.text


def extract_from_naver_news(html: str) -> str:
    """네이버 뉴스 본문 추출(성공률 높음)."""
    soup = BeautifulSoup(html, "lxml")

    selectors = [
        "#dic_area",
        "article#dic_area",
        "#newsct_article",
        "article#newsct_article",
        "div#articleBodyContents",  # 구형
        "div#articeBody"
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el:
            text = clean_text(el.get_text(" ", strip=True))
            if len(text) >= 300:
                return text

    art = soup.find("article")
    if art:
        text = clean_text(art.get_text(" ", strip=True))
        if len(text) >= 300:
            return text
    return ""


def extract_with_trafilatura(url: str) -> str:
    """원문 사이트 본문 추출(사이트마다 편차)."""
    if trafilatura is None:
        return ""
    try:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return ""
        text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
        text = clean_text(text or "")
        return text if len(text) >= 300 else ""
    except Exception:
        return ""


def extract_article_text(link: str, originallink: str, desc: str) -> Tuple[str, str]:
    """
    returns (article_text, source_used)
    source_used: 'naver' | 'trafilatura' | 'desc'
    """
    # 1) 네이버 뉴스면 우선
    if link and "news.naver.com" in link:
        try:
            html = fetch_html(link)
            text = extract_from_naver_news(html)
            if text:
                return text, "naver"
        except Exception:
            pass

    # 2) 원문에서 시도
    if originallink:
        text = extract_with_trafilatura(originallink)
        if text:
            return text, "trafilatura"

    # 3) 마지막 fallback: description
    return clean_text(desc), "desc"


# =============================================================================
# CODEX AGENT
# =============================================================================
def codex_agent_summarize(title: str, query: str, desc: str, article_text: str) -> Dict[str, Any]:
    # 간단 제외
    t = f"{title} {desc}"
    if any(x in t for x in EXCLUDE_HINTS):
        return {
            "should_save": False,
            "field": "사회",
            "importance_score": 1,
            "keywords": [],
            "one_liner": "",
            "summary": "",
            "key_points": ["", "", ""],
            "easy_explain": "",
            "context": ["", ""],
            "why_it_matters": ["", ""],
        }

    # 토큰 절약(너무 길면 컷)
    article_clip = (article_text or desc)[:6500]

    prompt = textwrap.dedent(f"""
    너는 "뉴스 스크랩/요약 에이전트"다.
    입력(제목/검색키워드/기사텍스트)을 보고, 노션 페이지 본문에 넣을 '컴팩트한 요약 카드'를 만든다.
    출력은 반드시 JSON 하나만. 다른 문장 금지.

    [저장 기준]
    - 연예/스포츠/포토/홍보성/낚시성은 should_save=false
    - field는 반드시 아래 목록 중 하나로만 선택:
      {FIELDS}
    - 위 목록 어디에도 명확히 안 들어가면 should_save=false

    [중요: 초보자 기준]
    - 배경지식이 전혀 없는 사람이 읽는다고 가정한다.
    - 전문 용어가 나오면 (예: 금리, 환율, 국채, CPI, 긴축, 관세) "아주 짧게" 풀어쓴다.
    - 추측 금지. 기사에 없는 수치는 만들지 말고, 불확실하면 '가능성/전망'으로 표현한다.
    - ✅ summary는 반드시 "무슨 일이 있었나 → 왜/배경 → 영향" 순서로 쓴다.
    - ✅ 숫자는 기사에 나온 것만 사용한다.

    [출력 규칙]
    - field: {FIELDS} 중 1개
    - importance_score: 1~10 정수 (오늘 기준 중요도, 높을수록 중요)
    - keywords: 3~6개(핵심 명사)
    - one_liner: 한국어 1문장(기사 핵심 결론)
    - summary: 4~7줄의 짧은 문단(문장 짧게, 정보 밀도 높게)
    - key_points: 3~5개 (각 항목 1문장, 사실 중심)
    - easy_explain: "쉽게 말하면" 톤으로 2~4문장(비유 1개까지 허용)
    - context: 2~4개 불릿(배경지식/용어 풀이/전제)
    - why_it_matters: 2~4개 불릿(누가/무엇에 영향? 행동 힌트 1개까지)

    [입력]
    query: {query}
    title: {title}
    description: {desc}
    article_text:
    {article_clip}
    """).strip()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as out:
        out_path = out.name

    try:
        subprocess.run(
            [
                CODEX_CMD, "exec",
                "--skip-git-repo-check",
                "--sandbox", "read-only",
                "--output-schema", SCHEMA_PATH,
                "--output-last-message", out_path,
                "-"
            ],
            input=prompt.encode("utf-8"),
            check=True,
        )
        with open(out_path, "r", encoding="utf-8") as f:
            return json.load(f)
    finally:
        try:
            os.remove(out_path)
        except Exception:
            pass


def select_top_candidates(candidates: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    """Pick top items by importance, then fill remaining slots by score."""
    if not candidates or limit <= 0:
        return []

    ranked = sorted(
        candidates,
        key=lambda x: (int(x.get("importance_score", 1)), float(x.get("pub_ts", 0.0))),
        reverse=True,
    )

    selected: List[Dict[str, Any]] = []
    used_fields = set()

    for item in ranked:
        field = item.get("field")
        if field in used_fields:
            continue
        selected.append(item)
        used_fields.add(field)
        if len(selected) >= limit:
            return selected

    for item in ranked:
        if item in selected:
            continue
        selected.append(item)
        if len(selected) >= limit:
            break
    return selected


# =============================================================================
# NOTION (DB 타입: 분야=multi_select, 키워드=text, 링크=text)
# =============================================================================
def notion_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def notion_page_exists_by_url(url: str) -> bool:
    # 링크 컬럼이 rich_text(텍스트)이므로 filter도 rich_text 사용
    payload = {"filter": {"property": "링크", "rich_text": {"equals": url}}}
    r = requests.post(
        f"{NOTION_API_BASE}/databases/{NOTION_DATABASE_ID}/query",
        headers=notion_headers(),
        json=payload,
        timeout=30,
    )
    r.raise_for_status()
    return len(r.json().get("results", [])) > 0


def notion_create_news_page(
    title: str,
    field: str,
    keywords: List[str],
    one_liner: str,
    date_iso: str,
    url: str,
    summary: str,
    key_points: List[str],
    easy_explain: str,
    context: List[str],
    why_it_matters: List[str],
) -> None:
    # DB 속성 매핑(너 DB 타입 맞춤)
    props = {
        "제목": {"title": [{"text": {"content": title[:200]}}]},
        "분야": {"multi_select": [{"name": field}]},
        "키워드": {"rich_text": [{"text": {"content": ", ".join(keywords)[:2000]}}]},
        "한줄요약": {"rich_text": [{"text": {"content": one_liner[:1000]}}]},
        "날짜": {"date": {"start": date_iso}},
        "링크": {"rich_text": [{"text": {"content": url[:2000]}}]},
    }

    # ---- Notion page body blocks (compact + dense) ----
    def h3(text: str):
        return {
            "object": "block",
            "type": "heading_3",
            "heading_3": {"rich_text": [{"type": "text", "text": {"content": text}}]},
        }

    def p(text: str):
        return {
            "object": "block",
            "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": (text or "")[:2000]}}]},
        }

    def bul(items: List[str]):
        blocks = []
        for it in items:
            it = (it or "").strip()
            if not it:
                continue
            blocks.append(
                {
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": [{"type": "text", "text": {"content": it[:600]}}]
                    },
                }
            )
        return blocks

    children = []
    children.append(h3("🧾 요약"))
    children.append(p((summary or one_liner).strip()[:2000]))

    children.append(h3("✅ 핵심 포인트"))
    children.extend(bul(key_points))

    children.append(h3("🧠 쉽게 설명"))
    children.append(p((easy_explain or "").strip()[:2000]))

    children.append(h3("📌 배경/용어"))
    children.extend(bul(context))

    children.append(h3("📈 의미/영향"))
    children.extend(bul(why_it_matters))

    payload = {"parent": {"database_id": NOTION_DATABASE_ID}, "properties": props, "children": children}

    r = requests.post(
        f"{NOTION_API_BASE}/pages",
        headers=notion_headers(),
        json=payload,
        timeout=30,
    )
    if r.status_code >= 400:
        print("\n[NOTION STATUS]", r.status_code)
        print("[NOTION ERROR BODY]", r.text)
        r.raise_for_status()


# =============================================================================
# MAIN
# =============================================================================
def run_once() -> None:
    ensure_ready()
    candidates: List[Dict[str, Any]] = []
    seen_urls = set()

    for q in QUERIES:
        items = naver_search_news(q, display=MAX_PER_QUERY, sort="date")

        for it in items:
            title = strip_html(it.get("title", ""))
            desc = strip_html(it.get("description", ""))

            link = it.get("link") or ""
            origin = it.get("originallink") or ""

            # 날짜
            pub_raw = it.get("pubDate", "")
            try:
                pub_dt = parsedate_to_datetime(pub_raw)
                date_iso = pub_dt.date().isoformat()
                pub_ts = pub_dt.timestamp()
            except Exception:
                date_iso = time.strftime("%Y-%m-%d")
                pub_ts = 0.0

            url_for_dup = origin or link
            if (not url_for_dup) or (url_for_dup in seen_urls):
                continue
            seen_urls.add(url_for_dup)

            # 중복 스킵
            try:
                if notion_page_exists_by_url(url_for_dup):
                    continue
            except Exception as e:
                print("[WARN] notion duplicate check failed:", e)

            # 1) 원문 텍스트 확보
            article_text, _ = extract_article_text(link=link, originallink=origin, desc=desc)

            # 2) Codex 요약/설명 생성
            try:
                d = codex_agent_summarize(title=title, query=q, desc=desc, article_text=article_text)
            except subprocess.CalledProcessError as e:
                print("[ERROR] codex exec failed:", e)
                continue
            except Exception as e:
                print("[ERROR] agent failed:", e)
                continue

            if not d.get("should_save", False):
                continue

            field = d.get("field", "사회")
            if field not in FIELDS:
                continue

            score_raw = d.get("importance_score", 1)
            try:
                importance_score = int(score_raw)
            except Exception:
                importance_score = 1
            importance_score = max(1, min(10, importance_score))

            keywords = d.get("keywords", []) or []
            one_liner = (d.get("one_liner", "") or "").strip() or desc[:120]

            summary = (d.get("summary", "") or "").strip()
            key_points = d.get("key_points", []) or []

            easy_explain = (d.get("easy_explain", "") or "").strip()
            context = d.get("context", []) or []
            why_it_matters = d.get("why_it_matters", []) or []

            candidates.append(
                {
                    "title": title,
                    "field": field,
                    "importance_score": importance_score,
                    "keywords": keywords,
                    "one_liner": one_liner,
                    "date_iso": date_iso,
                    "url": url_for_dup,
                    "summary": summary,
                    "key_points": key_points,
                    "easy_explain": easy_explain,
                    "context": context,
                    "why_it_matters": why_it_matters,
                    "pub_ts": pub_ts,
                }
            )

            time.sleep(0.2)

    selected = select_top_candidates(candidates, SAVE_TOP_N)
    print(f"[INFO] candidates={len(candidates)}, selected={len(selected)}")

    for item in selected:
        try:
            notion_create_news_page(
                title=item["title"],
                field=item["field"],
                keywords=item["keywords"],
                one_liner=item["one_liner"],
                date_iso=item["date_iso"],
                url=item["url"],
                summary=item["summary"],
                key_points=item["key_points"],
                easy_explain=item["easy_explain"],
                context=item["context"],
                why_it_matters=item["why_it_matters"],
            )
            print(f"[OK] saved: {item['title']} ({item['field']}, score={item['importance_score']})")
        except Exception as e:
            print("[ERROR] notion create failed:", e)


if __name__ == "__main__":
    run_once()
