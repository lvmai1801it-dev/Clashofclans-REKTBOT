@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONIOENCODING=utf-8"

echo [static] Dune audit
"%PY%" tools\audit.py --reports "%TEMP%\crb-static-%RANDOM%-%RANDOM%"
if errorlevel 1 exit /b %errorlevel%

echo [static] Python syntax
"%PY%" -m compileall -q source tools benchmarks runtime\run_bot.py
if errorlevel 1 exit /b %errorlevel%

echo [static] Production imports
"%PY%" -B -c "import sys; sys.path.insert(0, 'source'); import main, crb.app, ui.bot_worker"
if errorlevel 1 exit /b %errorlevel%

echo STATIC VALIDATION PASSED
exit /b 0
