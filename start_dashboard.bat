@echo off
cd /d "%~dp0"
set V=%USERPROFILE%\.usd-eur-website
if not exist "%V%\ready" (
  echo First start: installing what the dashboard needs. This takes a few minutes.
  python -m venv "%V%"
  "%V%\Scripts\python" -m pip install --no-cache-dir -r requirements.txt && echo ok > "%V%\ready"
)
"%V%\Scripts\python" live\server.py
pause
