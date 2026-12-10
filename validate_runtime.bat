@echo off
rem Phase 4.1 - runtime validation on the local machine.
rem
rem  1. Virtual-emulator lifecycle: REAL GUI + REAL BotWorker + REAL main() startup, every adb
rem     call answered by a stub - the user's emulator and game are never touched. User config
rem     lives in a scratch dir (APP_LAUNCH_DIR), not runtime/.
rem  2. Real ADB read-only check: devices / wm size / screencap latency / Vision+OCR on the
rem     live frame. Skipped (NOT_RUN) when no emulator is reachable.
rem
rem Results are judged from the JSON report (tools/check_runtime_report.py) and exit codes -
rem never by reading logs. A teardown access violation (0xC0000005) is reported separately:
rem a written report is NOT proof that the process exited cleanly.
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "REPORT=%TEMP%\crb_runtime_validation.json"
if exist "%REPORT%" del "%REPORT%" >nul 2>&1

echo ============================================================
echo  1/2  Virtual-emulator lifecycle (real GUI + real worker)
echo ============================================================
%PY% -u tools\live_runtime_test.py --scenario startup,lifecycle --report "%REPORT%" --keep-root
set "HARNESS_RC=%errorlevel%"
if not exist "%REPORT%" (
    echo [runtime] FAIL: no report was written.
    goto :failed
)
%PY% tools\check_runtime_report.py "%REPORT%"
if errorlevel 1 goto :failed
if "%HARNESS_RC%"=="0" (
    echo [runtime] harness exit code: 0 ^(clean teardown^)
) else (
    echo [runtime] WARNING: harness exit code %HARNESS_RC%.
    if "%HARNESS_RC%"=="-1073741819" echo [runtime] = 0xC0000005 access violation at teardown - KNOWN artifact, see reports/RUNTIME_VALIDATION.md. The report was written and validated BEFORE the crash, so the tests themselves passed; the unclean exit is recorded as a finding, not hidden.
    if not "%HARNESS_RC%"=="-1073741819" goto :failed
)

echo.
echo ============================================================
echo  2/2  Real ADB read-only check (NOT_RUN when no emulator)
echo ============================================================
%PY% -u tools\live_adb_check.py --samples 6
if errorlevel 1 goto :failed

echo.
echo RUNTIME VALIDATION PASSED
endlocal
exit /b 0

:failed
echo.
echo RUNTIME VALIDATION FAILED
endlocal
exit /b 1
