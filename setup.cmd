@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe manage.py seed_demo --if-empty
if errorlevel 1 exit /b 1
echo Setup complete. Run start_demo.cmd.
