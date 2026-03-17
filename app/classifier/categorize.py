from __future__ import annotations

import textwrap
from pathlib import Path

from app.config import Settings
from app.llm.codex_client import CodexClient
from app.models.schemas import ArticleRecord

EXCLUDE_HINTS = [
    "화보",
    "포토",
    "직캠",
    "예능",
    "연예",
    "아이돌",
    "야구",
    "축구",
    "농구",
    "골프",
    "e스포츠",
    "분양",
    "홍보",
    "협찬",
]

CATEGORY_HINTS = {
    "경제": ["금리", "물가", "환율", "주식", "채권", "무역", "경기", "소비"],
    "정치": ["대통령", "국회", "정당", "선거", "장관", "법안", "청와대"],
    "IT": ["AI", "인공지능", "클라우드", "소프트웨어", "플랫폼", "반도체"],
    "사회": ["사건", "사고", "노동", "교육", "복지", "의료", "치안"],
    "국제": ["미국", "중국", "일본", "러시아", "우크라이나", "중동", "EU"],
    "생활금융": ["대출", "예금", "카드", "금융소비자", "가계부채"],
    "부동산": ["부동산", "아파트", "전세", "월세", "재건축", "재개발"],
    "라이프스타일": ["여행", "건강", "식품", "소비자", "취미"],
    "산업": ["공급망", "생산", "수출", "제조", "자동차", "조선"],
    "문화예술교육": ["문화", "예술", "영화", "공연", "전시", "교육"],
    "오피니언": ["사설", "칼럼", "기고"],
    "종합": [],
}


def _fallback_category(text: str, categories: list[str]) -> str:
    for category in categories:
        hints = CATEGORY_HINTS.get(category, [])
        if any(word in text for word in hints):
            return category
    return "종합" if "종합" in categories else categories[0]


def _fallback_classification(article: ArticleRecord, settings: Settings) -> ArticleRecord:
    text = f"{article.title} {article.description} {article.body_text}"
    article.should_keep = not any(x in text for x in EXCLUDE_HINTS)
    article.category = _fallback_category(text, settings.categories)
    article.importance_score = 6 if article.should_keep else 1
    article.one_liner = article.description[:120] if article.description else article.title[:120]
    article.summary = article.one_liner
    article.key_points = [article.one_liner] * 3
    article.key_numbers = []
    article.trigger_keywords = []
    return article


def classify_article(article: ArticleRecord, settings: Settings, client: CodexClient) -> ArticleRecord:
    text = f"{article.title} {article.description}"
    if any(x in text for x in EXCLUDE_HINTS):
        article.should_keep = False
        article.category = "종합" if "종합" in settings.categories else settings.categories[0]
        article.importance_score = 1
        article.key_points = ["", "", ""]
        return article

    schema_path = Path(__file__).resolve().parents[1] / "llm" / "schemas" / "classification_schema.json"
    body_clip = (article.body_text or article.description)[:6500]
    prompt = textwrap.dedent(
        f"""
        너는 뉴스 분류/정세 분석용 에이전트다.
        출력은 JSON 하나만 반환한다.

        [목표]
        - 기사의 저장 여부(should_keep), 카테고리(category), 중요도(importance_score)를 판단
        - 요약은 반드시: 무슨 일 -> 왜/배경 -> 영향
        - 숫자는 기사에 나온 것만 사용
        - 불확실하면 key_points 문장에 '불확실'을 명시

        [카테고리]
        - category는 반드시 아래 중 하나:
          {settings.categories}

        [제외]
        - 연예/스포츠/홍보/낚시성은 should_keep=false

        [입력]
        title: {article.title}
        description: {article.description}
        query: {article.query}
        article_text:
        {body_clip}
        """
    ).strip()

    try:
        data = client.run_json(prompt=prompt, schema_path=schema_path)
    except Exception:
        return _fallback_classification(article, settings)

    category = data.get("category", "")
    if category not in settings.categories:
        category = _fallback_category(text, settings.categories)

    article.should_keep = bool(data.get("should_keep", False))
    article.category = category
    article.importance_score = max(1, min(10, int(data.get("importance_score", 1))))
    article.one_liner = str(data.get("one_liner", "")).strip()
    article.summary = str(data.get("summary", "")).strip()
    article.key_points = [str(x).strip() for x in data.get("key_points", []) if str(x).strip()]
    article.key_numbers = [str(x).strip() for x in data.get("key_numbers", []) if str(x).strip()]
    article.trigger_keywords = [str(x).strip() for x in data.get("trigger_keywords", []) if str(x).strip()]

    if len(article.key_points) < 3:
        article.key_points = (article.key_points + [article.one_liner] * 3)[:3]
    return article
