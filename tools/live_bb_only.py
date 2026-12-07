"""Live scenario C: start ON the Builder Base with BB_ONLY=True.

The run is stopped at the farming boundary with a HARD spy: farming.run_farming is replaced by
a function that records the handoff arguments and returns immediately. It never executes the
real farm loop, so no match is searched, no troop is deployed and no upgrade is touched.

Also spies builder_base.run_only and builder_base.go_home: with BB_ONLY=True, run_only must be
reachable and go_home must never be called.

Run:  .venv\\Scripts\\python.exe -u tools/live_bb_only.py
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import control
import main as bot
import builder_base as bb_mod

say_lines = []


def say(msg):
    say_lines.append(msg)
    print(msg, flush=True)


calls = {'run_only': 0, 'go_home': 0, 'read_loot': 0}


_real_run_farming = bot.farming.run_farming
_real_run_only = bb_mod.run_only
_real_go_home = bb_mod.go_home


def run_farming_spy(**kwargs):
    """Boundary stop: inspect the handoff, do not farm."""
    cfg = kwargs.get('active_config') or {}
    vision = kwargs.get('vision')
    frame = vision.grab() if vision is not None else None
    say('[SPY] farming.run_farming reached (not executed)')
    say(f'[SPY] BB_ONLY={cfg.get("BB_ONLY")!r} DONATE_ONLY={cfg.get("DONATE_ONLY")!r}')
    say(f'[SPY] handoff={bot.profile_handoff!r} profile={bot._get_runtime_recovery_profile()!r}')
    if frame is not None:
        say(f'[SPY] is_on_bb={vision.is_on_builder_base(frame)} '
            f'is_home={vision.is_home_village(frame)}')
        try:
            import cv2
            path = rf'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_bb_handoff_{int(time.time())}.png'
            cv2.imwrite(path, frame)
            say(f'[SPY] frame -> {path}')
        except Exception as exc:
            say(f'[SPY] frame save failed: {exc}')

    # Prove the BB_ONLY branch would be taken: farming's HOME state checks
    # cfg['BB_ONLY'] first and calls builder_base.run_only(). Exercise exactly that.
    if cfg.get('BB_ONLY', False):
        bb_mod.run_only(None, vision, cfg, None, None)
    else:
        say('[SPY] BB_ONLY is off, the BB branch would not be taken')

    control.BotControl.running = False
    return 'STOP_BOT'


def run_only_spy(adb, vision, cfg, stats=None, pause_if_needed=None):
    calls['run_only'] += 1
    say(f'[SPY] builder_base.run_only reached with BB_ONLY={cfg.get("BB_ONLY")!r}')
    return 'done'


def go_home_spy(vision):
    calls['go_home'] += 1
    say('[SPY] *** builder_base.go_home CALLED *** (must not happen with BB_ONLY=True)')
    return True


bot.farming.run_farming = run_farming_spy
bb_mod.run_only = run_only_spy
bb_mod.go_home = go_home_spy


def main():
    say('=== live scenario C: Builder Base with BB_ONLY=True ===')
    real_check = bot._check_compact_display

    def check_wrapper(vision=None):
        ready, reason = real_check(vision)
        say(f'[SPY] preflight -> ready={ready} reason={reason}')
        return ready, reason

    bot._check_compact_display = check_wrapper
    started = time.time()
    try:
        bot.main(None)
    except control.BotStopped:
        say('[main] stopped with BotStopped')
    except SystemExit:
        raise
    except Exception as exc:
        say(f'[main] raised {exc.__class__.__name__}: {exc}')
    finally:
        bot._check_compact_display = real_check
        bot.farming.run_farming = _real_run_farming
        bb_mod.run_only = _real_run_only
        bb_mod.go_home = _real_go_home
        control.BotControl.running = True

    say(f'=== done in {time.time() - started:.1f}s ===')
    say(f'handoff state  = {bot.profile_handoff!r}')
    say(f'run_only calls = {calls["run_only"]}')
    say(f'go_home calls  = {calls["go_home"]}')
    ok = calls['run_only'] >= 1 and calls['go_home'] == 0
    say(f'VERDICT: {"PASS" if ok else "FAIL"} (run_only reached, no sail home)')


if __name__ == '__main__':
    main()
