@echo off
setlocal
cd /d %~dp0

if "%NAVER_CLIENT_ID%"=="" (
  echo [ERROR] NAVER_CLIENT_ID is not set.
  exit /b 1
)

if "%NAVER_CLIENT_SECRET%"=="" (
  echo [ERROR] NAVER_CLIENT_SECRET is not set.
  exit /b 1
)

if "%NOTION_TOKEN%"=="" (
  echo [ERROR] NOTION_TOKEN is not set.
  exit /b 1
)

if "%NOTION_DATABASE_ID%"=="" (
  echo [ERROR] NOTION_DATABASE_ID is not set.
  exit /b 1
)

set CODEX_PATH=%APPDATA%\npm\codex.cmd
set MAX_PER_QUERY=3

python -m pip install -r requirements.txt
python run_news_agent.py

pause
