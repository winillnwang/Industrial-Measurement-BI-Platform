@echo off
setlocal
cd /d "%~dp0"
if not defined PROJECT_PYTHON set "PROJECT_PYTHON=%~dp0.venv\Scripts\python.exe"
"%PROJECT_PYTHON%" -c "import django, rest_framework" >nul 2>&1
if errorlevel 1 (
    echo Django dependencies missing. Run setup.cmd or set PROJECT_PYTHON to an existing Python environment.
    exit /b 1
)
"%PROJECT_PYTHON%" manage.py migrate
if errorlevel 1 exit /b 1
"%PROJECT_PYTHON%" manage.py seed_demo --if-empty
if errorlevel 1 exit /b 1
echo Open http://127.0.0.1:8000/
"%PROJECT_PYTHON%" manage.py runserver 127.0.0.1:8000 --noreload
