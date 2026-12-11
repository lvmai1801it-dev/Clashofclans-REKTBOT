# Clash Rekt Bot - Code Audit Report

> **Đã thay thế (2026-12).** Báo cáo này viết tay và số dòng đã lệch so với code hiện tại.
> Tình trạng dự án hiện tại nằm ở [`reports/PROJECT_STATUS.md`](reports/PROJECT_STATUS.md); audit chi tiết được sinh cục bộ, không track Git.
> cách chạy ở [`AGENTS.md`](AGENTS.md) (`validate.bat`). Giữ file này làm bản ghi lịch sử.

## What this repo does:

Clash Rekt Bot is a **Clash of Clans automation bot** for Windows, macOS, and Linux that runs on Android emulators. It automates farming, upgrading, hero/siege usage, clan donations, Builder Base battles, and "50% Loot Maxxing" (fast 1-star attacks for loot). The bot screens the emulator via OpenCV template matching, reads resource counters with custom digit recognition, and taps controls via ADB.

**Load assumption**: One person running one bot instance per emulator. The code supports multi-instance farming (`tools/smart/farm.py`) but the typical use case is a single user with one emulator. No cluster or server architecture.

---

## Load assessment

- **Users**: One person at a time per emulator instance. Multi-instance is possible via `name=port` on the Smart page, but each instance is independent.
- **Processes**: Single process (`run_bot.py` / `main.py`). The farming module (`source/farming.py`) runs an internal state machine within that process.
- **Concurrency**: No threading of the main loop. UI events (error popups, profile switches) use background threads (`vision._error_popup_thread`). The `main()` function itself is sequential.
- **Money/data writes**: Resource loot is read from screen, never written to external storage beyond logs. Profile settings are written to `runtime/profiles/` and `runtime/bot.config`. No external money/microtransaction handling.

---

## Key files mapped

| Category | File(s) | Purpose |
|---|---|---|
| **Entry point** | `source/main.py` | `main()` launches emulator, ADB, enters main loop; calls `farming.run_farming()` |
| **Farming logic** | `source/farming.py` | Huge state machine: HOME → CHOOSE_ARMY → ARMY_BARS → READY_TO_ATTACK → SEARCHING → ATTACKING → BATTLE_END → HOME |
| **Scheduling** | `source/scheduler.py` | Active hours, random breaks, end conditions (attacks/hours/loot targets) |
| **Smart features** | `source/smart/` | Optional: loot-per-hour base picker, full-storage skip, attack-number checker, upgrade planner, etc. |
| **Vision / screen** | `source/vision.py` | Template matching, digit reading, state detection (home village, battle end, etc.) |
| **Profiles** | `source/profiles/` | Multi-account rotation, calibration, shared prefs |
| **Attack strategies** | `source/attack/` | edragon, dragon, lootmax, alltroops, csv_script, etc. |
| **ADB helpers** | `source/adb.py` | tap, swipe, grab, is_app_running, etc. |
| **Actions** | `source/actions.py` | click_point, resolve_chest_reward_sequence, dismiss_home_popups, etc. |
| **Config** | `source/profiles/config_manager.py`, `source/defaults.py` | Loading/saving config.json per profile and global config |
| **Requirements** | `requirements.txt` | 13 deps: PySide6, opencv-python, numpy, psutil, pytesseract, uiautomator2, adbutils, Pillow, lxml, requests, retry2, onnxruntime |

---

## Audit findings

### Must fix

1. **`source/farming.py` line 666-668: XP farming attacks every base regardless of loot, no cooldown**  
   - What: When `XP_FARMING` is enabled, the bot attacks every base regardless of loot amount (lines 666-668). `skip_count` is reset to 0 but never used as a guard, so the bot will keep attacking bases with 0 loot indefinitely, wasting emulator time and risking detection.  
   - Problem: No upper bound on attacks; could run until emulator resources exhausted or account banned.  
   - Fix: Add a maximum-attempt counter or cooldown similar to the normal loot-filter skip logic.  
   - If we skip: User enabling XP farming consciously accepts zero-loot attacks, but uncontrolled looping is still a risk.

2. **`source/farming.py` lines 384-399: Loot-full profile switch accumulates in memory but never clears**  
   - What: When `SWITCH_ON_LOOT_FULL` is on, the code tracks `main.loot_full_confirmed_profiles` (a set) and returns `STOP_BOT` when all profiles have full loot (lines 392-395). But the set only grows; there is no code path that removes entries when loot is spent.  
   - Problem: If a player later spends loot (e.g., starts upgrading), the bot will never re-enable farming for those profiles unless manually reset.  
   - Fix: Clear `loot_full_confirmed_profiles` when any profile's loot is no longer full, or add a time-based expiry.  
   - If we skip: Profiles that hit full loot will permanently stop the bot — data loss risk.

3. **`source/farming.py` lines 384-400: `SWITCH_ON_LOOT_FULL` reads `vision.is_loot_full()` once per loop iteration without debounce**  
   - What: `vision.is_loot_full()` is called on every loop iteration (line 385) when `SWITCH_ON_LOOT_FULL` is on.  
   - Problem: Expensive screen-read + template match on every iteration; could slow the main loop, especially on slower machines. No debounce means if the screen briefly shows full (e.g., during animation), it triggers a profile switch unnecessarily.  
   - Fix: Add a minimum interval (e.g., every 30 seconds) between loot-full checks.  
   - If we skip: Occasional false profile switches; user may notice bot switching accounts unexpectedly.

4. **`source/main.py` line 393: Global vision object shared across profiles without isolation**  
   - What: `globals()['GLOBAL_VISION'] = vision` (line 370) and `vision.apply_runtime_config(active_config)` (line 710) share a single Vision object across all profiles (line 716 `active_profiles` loop).  
   - Problem: If one profile changes vision settings (templates, thresholds), it affects all other profiles. The `vision.apply_runtime_config()` is called per-profile but the underlying templates are global.  
   - Fix: Per-profile Vision instances or snapshot/restore vision state on profile switch.  
   - If we skip: Profile-specific template customization won't work correctly.

5. **`source/farming.py` lines 753-759: Cards beyond battle bar not played when using non-lootmax strategies**  
   - What: Lines 753-759 only run `deploy_hidden_cards` when `strategy != 'lootmax'`. For standard strategies with 13+ troop cards, cards beyond the right edge of the battle bar are silently skipped.  
   - Problem: Players using edragon/dragon/alltroops etc. with full army bars lose deployed troops, reducing attack effectiveness.  
   - Fix: Always run the deploy-hidden-cards logic, or at least for strategies known to have many cards.  
   - If we skip: Some attacks will miss cards; already known limitation but not documented.

6. **`source/farming.py` line 640: `vision.stable_loot_read()` called inside `is_in_battle()` check without error handling**  
   - What: In SEARCHING state (line 640), `vision.stable_loot_read()` is called when a battle is detected, but its result is only used to check if loot is 0/0/0 (lines 641-651). If `stable_loot_read()` raises an exception, it propagates up and triggers `RECOVERY` (line 763's outer try/except).  
   - Problem: Unhandled exception in loot read could cause unnecessary recovery/restart.  
   - Fix: Wrap `stable_loot_read()` call in try/except within SEARCHING state.  
   - If we skip: Rare, but could cause bot to restart needlessly.

7. **`source/farming.py` lines 813-816: Builder Base detect during settle swipes without clearing previous state**  
   - What: Lines 810-816: When settling back to home village, if `bb_detection` matches (Builder Base detected), it swipes down/left and tries `bb_home` tap. But it doesn't reset the farming state machine; `continue` goes back to the top of the while loop where `state == HOME` is checked again.  
   - Problem: If the bot keeps detecting Builder Base during settle, it could loop indefinitely swiping without ever reaching the home village main loop.  
   - Fix: Add a max-swipe count or timeout before giving up and triggering recovery.  
   - If we skip: Bot may appear stuck swiping; user may need to manually intervene.

8. **`source/farming.py` lines 218-237: `s()` gold-check function has no maximum retries for collector collection**  
   - What: The `s()` closure (line 144) calls `F()` up to 3 times to read gold, and if gold is still below threshold, it enters a while loop (lines 182-216) that checks collectors. The inner `F()` can recursively call itself but has no maximum iteration count beyond `fails >= 3` (line 178).  
   - Problem: If the game UI is stuck (e.g., collector animation never finishes), the bot could be stuck in the gold-check loop for an very long time.  
   - Fix: Add a timeout or maximum iteration count to the collector-checking while loop.  
   - If we skip: Bot may hang on gold check; user manually restarts.

9. **`source/farming.py` line 702: `_state_cloud` counter is shared global state with no per-reset**  
   - What: `_state_cloud = {'count': 0}` at module level (line 44) is used in SEARCHING state (lines 706-716) to track consecutive "search cloud" detections. It's never reset to 0 except when the state changes to HOME (via `state = HOME` at line 810 or profile switch).  
   - Problem: If the bot stays in SEARCHING for a very long time (e.g., many failed searches), `_state_cloud['count']` will eventually hit the ` < 2` guard and the code will stop trying the cloud Return Home, falling through to `RECOVERY`. This is actually correct behavior, but the counter persists across profile switches if not managed.  
   - Fix: Reset `_state_cloud['count'] = 0` when entering SEARCHING from HOME or on profile switch.  
   - If we skip: After 2 consecutive cloud detections in SEARCHING, the bot will force recovery instead of trying the Return Home workaround.

10. **`source/farming.py` lines 376-381: Profile switch inside farming loop imports `main` module**  
    - What: Lines 376-381: `if profile_manager and global_config and recovery: import main; ...` imports `main` inside the farming loop to check profile switch conditions. Importing inside a function that's called repeatedly is an anti-pattern and could cause issues if `main` has side effects on import.  
    - Problem: Unnecessary re-imports on every farming tick; potential for circular imports or state corruption.  
    - Fix: Move the profile-switch check to the main loop in `main.py` or pass needed state as parameters.  
    - If we skip: Minor performance issue; rarely causes bugs but bad practice.

### Should fix

11. **`source/farming.py` large state machine: 14+ states, nested functions, high cognitive complexity**  
    - What: `run_farming()` is a single function (~880 lines) with 14+ state labels (HOME, UPGRADE_WALLS, CHOOSE_ARMY, ARMY_DROPDOWN, ARMY_BARS, READY_TO_ATTACK, SEARCHING, ATTACKING, IN_BATTLE, BATTLE_END) and nested helper functions `R()`, `s()`, `t()`, `Z()`.  
    - Problem: Hard to read, hard to modify, high risk of introducing bugs when adding new features. The `while True` loop with `continue` makes control flow hard to trace.  
    - Fix: Split into smaller functions/modules per state, or use a proper state-pattern class.  
    - If we skip: Technical debt; future changes will be riskier.

12. **`source/farming.py` `Z()` function (line 239-241) checks `SELECTED_ARMY_SLOT` but its name is unclear**  
    - What: `Z()` (line 239) returns True when `SELECTED_ARMY_SLOT` is 0 (the "current army" slot, index 8). The function name `Z` provides no semantic meaning.  
    - Problem: Readability; future maintainers won't know what `Z()` does without grepping.  
    - Fix: Rename to `is_current_army_slot()` or similar.  
    - If we skip: Minor readability issue.

13. **`source/farming.py` lines 487-496: Army dropdown find retries hard-coded to 10 with no backoff**  
    - What: Lines 487-496: `for _ in range(10): btn = vision.find_army_button(); if btn: break; time.sleep(0.2)`. If the button isn't found after 10 attempts (2 seconds), it prints a message and returns `RECOVERY`.  
    - Problem: 2-second hard cap may be too short on slow machines/emulators, causing unnecessary recovery. No exponential backoff.  
    - Fix: Make the retry count configurable via `active_config`, or add backoff.  
    - If we skip: occasional unnecessary recoveries on slow systems.

14. **`source/farming.py` lines 532-543: Army bars find retries hard-coded to MAX_UI_RETRIES (4)**  
    - What: Lines 532-543: retry loop with `MAX_UI_RETRIES = 4` (defined line 122). After 4 failures, recovery is triggered.  
    - Problem: Fixed count may not match real-world scenarios; on some emulators the army bar takes longer to appear.  
    - Fix: Make configurable or add time-based timeout.  
    - If we skip: occasional false recoveries.

15. **`source/farming.py` line 723: `time.sleep(1.5)` in SEARCHING state unconditional sleep**  
    - What: Line 723: `time.sleep(1.5)` at the bottom of the SEARCHING state loop, unconditionally, every iteration.  
    - Problem: Wastes 1.5s every iteration even when no action was taken; could be reduced when no search was needed.  
    - Fix: Move sleep inside conditional branches or make it conditional.  
    - If we skip: Small time waste; not critical.

16. **`source/main.py` line 703-704: `scheduler.reset()` called after main loop starts**  
    - What: `scheduler.reset()` (line 704) resets `_state['next_break']` and `_state['session_start']`. It's called after the startup state check but the scheduler gate is also called later from `farming.py` via `scheduler.gate()`.  
    - Problem: If `scheduler.reset()` is called and then `gate()` is called later, the session start time is reset, potentially affecting end-condition timing. The order matters but isn't documented.  
    - Fix: Document the intended sequence or restructure.  
    - If we skip: End conditions may be slightly off on first session.

17. **`source/farming.py` line 631: `click_point(adb, fp.HOME_CONFIRM_ATTACK_BUTTON)` without verifying button exists**  
    - What: Line 631 unconditionally clicks the confirm attack button. If the template doesn't match (game version changed), the click lands somewhere unintended.  
    - Problem: Could click wrong UI element, causing unexpected behavior (e.g., cancel attack, open different menu).  
    - Fix: Add a `vision.match_template()` check before clicking, or make the click conditional on the template being found.  
    - If we skip: Rare but possible UI click errors.

18. **`source/farming.py` lines 855-865: `farming.run_farming()` accepts 10 parameters — long parameter list**  
    - What: The function signature has 10 parameters (adb, vision, stats, active_config, pause_if_needed, profile_manager, global_config, recovery, clan_games).  
    - Problem: Fragile; adding a new parameter requires editing every call site. Hard to test in isolation.  
    - Fix: Use a config/dataclass or reduce dependencies via dependency injection.  
    - If we skip: Maintenance burden.

19. **`source/farming.py` line 84: `wait_for_battle_start` returns `waited` boolean but caller ignores it**  
    - What: `wait_for_battle_start()` returns `waited` (True if countdown was seen, False if deployed anyway), but the caller at line 742 just calls it and discards the return value.  
    - Problem: Misleading — if the countdown was never shown, the bot deploys troops without waiting, which may be fine for 50% loot maxxing but could cause issues for other strategies.  
    - Fix: Document the return value usage or have the caller check it.  
    - If we skip: Existing behavior unchanged.

20. **`source/farming.py` lines 659-661: Smart `on_search_loot` returns `'skip'` but caller only checks for `'skip'` string**  
    - What: Lines 659-661: `smart.on_search_loot()` returns `'skip'` when loot should be skipped, but the caller only checks `== 'skip'` and then does `R()` + next + `BATTLE_NEXT_BUTTON`. Other return values from `on_search_loot` are not handled explicitly (they fall through to the `elif gold >= 2000000` check and then to the else branch with `R()` + skip).  
    - Problem: If `on_search_loot` returns any unexpected value, the bot may behave incorrectly (not skip, not attack).  
    - Fix: Add an `else` clause handling all other return values, or ensure `on_search_loot` only returns `'skip'` or `None`.  
    - If we skip: Potential logic gap in smart feature integration.

### Nice to have

21. **`source/farming.py` many `import` statements at top level bring in modules that may not be used**  
    - What: `import random` (line 10) is imported but appears unused in `farming.py` (the comment in `main.py` line 6 says `# imported but unused in this module`). `from attack import ...` modules are imported but may not all be used depending on config.  
    - Problem: Unnecessary imports increase startup time and namespace pollution.  
    - Fix: Remove unused imports or guard with `if cfg.get(...)` checks.  
    - If we skip: Minor startup slowdown.

22. **`source/farming.py` `MAX_UI_RETRIES = 4` and `MAX_SEARCH_FAILS = 11` are magic numbers**  
    - What: Defined at lines 122 and 123 without explanation of why 4 and 11.  
    - Problem: Hard-coded limits that users cannot adjust without editing source.  
    - Fix: Move to config.json as `UI_MAX_RETRIES` and `SEARCH_MAX_FAILS`.  
    - If we skip: Users cannot tune without code change.

23. **`source/farming.py` no type hints on function signatures**  
    - What: No type annotations on the massive `run_farming()` function or its nested functions.  
    - Problem: IDE auto-completion, static analysis, and documentation generation impaired.  
    - Fix: Add type hints for parameters and return types.  
    - If we skip: Developer experience suffers.

24. **`source/farming.py` `state` transitions use bare `continue` without clear exit conditions in some paths**  
    - What: Several `continue` statements (e.g., lines 250, 307, 349, 373, 446, 451, 500, 562, 633, 699, 765, 823, 883) return to the top of the `while True` loop. Some paths may have implicit dependencies on previous iterations' state.  
    - Problem: Difficult to reason about whether all state variables are properly initialized before the next iteration's state check.  
    - Fix: Add assertions or documentation for state invariants at loop entry.  
    - If we skip: Rare bugs but harder to debug.

25. **`source/farming.py` `R()` inner function (line 137-142) calls `check_error_popup_once` which may raise**  
    - What: `R()` (line 137) calls `check_error_popup_once` which could raise an exception if the vision object doesn't have the method. It's called in multiple states without try/except inside the farming loop (the outer try/except in `main()` catches it, but the farming loop itself has no protection).  
    - Problem: An exception in `R()` propagates up to `main()`'s outer try/except which raises `control.BotStopped()` or re-raises, potentially stopping the bot unnecessarily.  
    - Fix: Add try/except inside the `R()` calls within farming states, or ensure the method always exists.  
    - If we skip: Rare crash could stop the bot.

---

## Verdict:

The codebase is **large and complex** (~880 lines for the farming state machine, ~400 for main, ~130 for scheduler) but well-organized given its goals. The main risks are:

1. **Loot-full profile switch permanent lock** (finding #2) — can permanently stop the bot for a user who later spends resources.
2. **XP farming unbounded attacks** (finding #1) — could lead to resource exhaustion or bans.
3. **Shared vision state across profiles** (finding #4) — profile-specific templates won't work.

The code has many hard-coded limits, magic numbers, and nested control flow that make it fragile and hard to extend, but most issues are contained within the farming module and won't affect users who don't enable the specific features involved.

**Lean**: 13 dependencies, ~880 lines of farming logic, ~400 lines of main, ~130 lines of scheduler. No obvious dead code detected; most imports are used. Dependencies are all standard or commonly used (opencv, numpy, psutil, pytesseract, etc.).

**Not checked**: Full GUI code (source/crb/), installer scripts, build tools, documentation beyond README, any compiled/pyamor-protected bytecode behavior beyond what was decrypted, real-gameplay testing, race conditions under concurrent emulator instances, OCR accuracy on various scenery types.

---
*Audit performed at repo root F:\ForkCOC\Clashofclans-REKTBOT*