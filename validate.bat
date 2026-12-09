@echo off
rem Engineering Harness V1.0 - one command that checks the project.
rem Read-only with respect to source/: it audits, tests and benchmarks, it does not edit.
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo ============================================================
echo  1/4  Audit  (tools\audit.py)
echo ============================================================
"%PY%" tools\audit.py
if errorlevel 1 goto :failed

echo.
echo ============================================================
echo  2/4  Tests  (unittest, offline)
echo ============================================================
"%PY%" -m unittest discover -s tests -t . -v
if errorlevel 1 goto :failed

echo.
echo ============================================================
echo  3/4  Benchmarks  (offline)
echo ============================================================
"%PY%" benchmarks\bench.py --mode quick
if errorlevel 1 goto :failed

echo.
echo ============================================================
echo  4/4  Smoke test  (import + form, off-screen)
echo ============================================================
"%PY%" tools\ci_smoke.py "%CD%" "%TEMP%\crb_validate.png"
if errorlevel 1 goto :failed

echo.
echo ALL CHECKS PASSED
endlocal
exit /b 0

:failed
echo.
echo VALIDATION FAILED (exit %errorlevel%)
endlocal
exit /b %errorlevel%
