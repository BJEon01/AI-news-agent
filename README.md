# AI News Agent

뉴스를 자주 챙겨보지 못해서, 중요한 흐름만이라도 한 번에 볼 수 있게 만들었습니다.
한국 뉴스를 수집하고, 기사들을 이슈 단위로 묶어 브리핑 형태로 정리한 뒤 Notion 데이터베이스에 발행하는 자동화 프로젝트입니다.

## 핵심 기능

- 네이버 뉴스 검색 API 기반 기사 수집
- 기사 본문 추출 및 정리
- Codex CLI 기반 기사 분류, 중요도 평가, 요약 생성
- TF-IDF 기반 유사 기사 클러스터링
- 카테고리별 상위 이슈 브리핑 생성
- Notion 데이터베이스 발행

## 처리 흐름

`뉴스 수집 -> 본문 추출 -> 기사 분류/요약 -> 이슈 클러스터링 -> 브리핑 생성 -> Notion 발행`

## Notion 발행 정보

상위 이슈 기준으로 페이지가 생성되며, 아래 정보가 포함됩니다.

- 제목
- 분야
- 키워드
- 한줄요약
- 날짜
- 대표 링크
- 요약 / 핵심 숫자 / 트리거 / 근거 링크

## 빠른 실행

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
codex login
python -m app.jobs.daily_briefing
```

또는

```powershell
run_daily.bat
```

## 환경변수

필수:

- `NAVER_CLIENT_ID`
- `NAVER_CLIENT_SECRET`
- `CODEX_PATH`
- `NOTION_TOKEN`
- `NOTION_DATABASE_ID`

선택:

- `NOTION_VERSION`
- `MAX_PER_QUERY`
- `SAVE_TOP_N`
- `LOOKBACK_DAYS`
- `CATEGORIES`
- `QUERY_SEEDS`

예시는 [.env.example](./.env.example)에 있습니다.

## 구조

```text
app/       메인 애플리케이션
scripts/   보조 스크립트
legacy/    초기 프로토타입
```
