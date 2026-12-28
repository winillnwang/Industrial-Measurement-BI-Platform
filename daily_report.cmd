@echo off
setlocal
cd /d "%~dp0"
if not defined PROJECT_PYTHON set "PROJECT_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist logs mkdir logs
"%PROJECT_PYTHON%" manage.py export_report --period daily >>logs\daily_report.log 2>&1
exit /b %errorlevel%
