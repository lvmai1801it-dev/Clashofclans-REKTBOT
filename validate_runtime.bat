@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONIOENCODING=utf-8"

rem Read-only MEmu probes; GUI lifecycle must be verified separately on the production app.
"%PY%" -B -u tools\live_adb_check.py %*
exit /b %errorlevel%
