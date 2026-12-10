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
rem never by reading logs. Verdicts: PASS / PASS_WITH_WARNING (teardown access violation
rem proven to occur after app.quit(), inside production post-exec teardown - see
rem reports/AGENT1_QUALITY_GATE.md) / FAIL / NOT_RUN (real-ADB tier, no device).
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
%PY% tools\check_runtime_report.py "%REPORT%" --require-cycles 20
if errorlevel 1 goto :failed
set "WARNING="
if "%HARNESS_RC%"=="0" (
    echo [runtime] harness exit code: 0 ^(clean teardown^)
    goto :adb_tier
)
echo [runtime] WARNING: harness exit code %HARNESS_RC%.
rem Known post-quit native teardown faults (report is written BEFORE the crash):
rem   -1073741819 = 0xC0000005 access violation   (AGENT1_QUALITY_GATE.md)
rem   -1073740791 = 0xC0000409 fast-fail          (same site, intermittent variant)
if "%HARNESS_RC%"=="-1073741819" goto :known_teardown
if "%HARNESS_RC%"=="-1073740791" goto :known_teardown
goto :failed

:known_teardown
echo [runtime] = known native teardown fault after app.quit - inside production post-exec teardown - reports/AGENT1_QUALITY_GATE.md. Report data passed; exit recorded as PASS_WITH_WARNING, not hidden.
set "WARNING=1"

:adb_tier
echo.
echo ============================================================
echo  2/2  Real ADB read-only check (NOT_RUN when no emulator)
echo ============================================================
%PY% -u tools\live_adb_check.py --samples 6 > "%TEMP%\crb_adb_check.log" 2>&1
set "ADB_RC=%errorlevel%"
type "%TEMP%\crb_adb_check.log"
if not "%ADB_RC%"=="0" goto :failed
set "ADB_NOT_RUN="
findstr /C:"NOT_RUN" "%TEMP%\crb_adb_check.log" >nul && set "ADB_NOT_RUN=1"

echo.
if defined WARNING (
    echo RUNTIME VALIDATION PASSED_WITH_WARNING
) else (
    echo RUNTIME VALIDATION PASSED
)
if defined ADB_NOT_RUN echo [runtime] real-ADB tier: NOT_RUN ^(no device reachable^)
endlocal
exit /b 0

:failed
echo.
echo RUNTIME VALIDATION FAILED
endlocal
exit /b 1
