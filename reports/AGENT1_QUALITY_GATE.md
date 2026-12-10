# AGENT 1 — Quality Gate & Runtime Testing (handoff)

Base `d002da7` on `lvmai/custom-ui-fixes`. Scope only: runtime checker, harness teardown,
batch verdicts, checker tests. No BotControl/Worker/attack/OCR source touched.

## Files changed

- `tools/check_runtime_report.py` — rewritten around pure `check_report(data, require_cycles)`.
- `tools/live_runtime_test.py` — ordered harness teardown (stop heartbeat, 300 ms timer drain,
  then `app.quit()`; window deliberately not closed, see below).
- `validate_runtime.bat` — checker now `--require-cycles 20`; verdicts PASS /
  PASS_WITH_WARNING / FAIL, real-ADB tier NOT_RUN surfaced in the final line.
- `tests/test_runtime_checker.py` — new, 19 tests (written first).

## Confirmed bugs (pre-fix checker: 10 FAIL + 1 ERROR of 19)

1. Startup-only report PASSed: lifecycle gate was `not startup AND not lifecycle` — startup
   alone satisfied it. Now startup (`startup_clean ok`) and lifecycle are required separately.
2. Missing fields PASSed: rows without `scenario`/`threads_after`, reports without
   `tracebacks`/`meta`. Now required-field checks (top-level + per-row).
3. Duplicate scenario rows PASSed; unfinished/timeout rows recorded by name
   (`ready_poll_timeout`) PASSed; incomplete repeat cycles PASSed (no cycle requirement).
4. Non-object JSON root crashed with AttributeError instead of a clean FAIL.
5. Forced termination was not detectable from report data (now flagged via meta/row flags).

## Test results

- New checker tests: pre-fix 10 FAIL + 1 ERROR → post-fix **19/19 OK**.
- Real pre-existing report (28 rows) re-checked: OK with `--require-cycles 20`.
- `validate.bat`: **ALL CHECKS PASSED** — 188 unittest OK, audit clean, exit 0.
- `validate_runtime.bat`: exit 0, checker OK (28 rows, 20/20 cycles), real-ADB tier ran
  read-only on the live device; final verdict **PASSED_WITH_WARNING** (teardown, below).
- `git diff --check`: clean (exit 0).

## Runtime teardown 0xC0000005 — evidence for Agent 2

Reproduced deterministically (every run −1073741819, report always written first).
Bisected with stage markers in the harness (startup-only runs):

1. Report written → heartbeat stopped, timers drained (300 ms), `processEvents()`, loop quit:
   all harness steps complete and print.
2. Calling production `window.close()` in teardown crashes *earlier* (before a 300 ms drain
   timer fires) — the harness now avoids it; production `closeEvent` path is suspect too.
3. After `app.quit()` returns, the crash occurs inside `crb.app.run()` post-exec teardown
   (`cleanup_children()` → sleep → `faulthandler.disable()` → `os._exit(code)` in
   `source/crb/app.py`). At `finish()` only `MainThread` is alive; the worker is stopped.
   `PYTHONFAULTHANDLER=1` produced no dump, consistent with the fault happening after
   production code disables faulthandler (at/inside `os._exit` DLL unload).

**Agent 2 must handle:** `source/crb/app.py` post-exec exit path and the `closeEvent`
interaction in `source/crb/form_window.py` (worker/`_debug_thread` stop during close).
No `os._exit` trick was added to the harness to mask this; the batch reports
`PASS_WITH_WARNING` instead of a silent PASS.

## Remaining issues

- Full clean-exit PASS is blocked on the Agent 2 teardown item above.
- Checker flags forced termination only when the report records it (meta/row flags);
  `terminate()` has no report signal today — Agent 2 could record one if desired.
- Real-account farm loop remains NOT_RUN by policy (not attempted).

## Exit codes

| Gate | Result | Exit |
|---|---|---|
| checker unit tests (19) | OK | 0 |
| `validate.bat` (188 tests) | ALL CHECKS PASSED | 0 |
| `validate_runtime.bat` | PASSED_WITH_WARNING (0xC0000005 after `app.quit()`) | 0 |
| `git diff --check` | clean | 0 |
