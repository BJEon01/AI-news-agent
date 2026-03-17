@echo off
setlocal
cd /d %~dp0

if not exist .venv (
  echo [ERROR] .venv not found. Create and install deps first.
  exit /b 1
)

call .venv\Scripts\activate
python -m app.jobs.daily_briefing
pause
