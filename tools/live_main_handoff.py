"""Live scenario A: run the REAL main() up to the first farming handoff, then stop.

A hard stop is installed at farming.run_farming so no battle is opened and no upgrade is
confirmed. The wrapper is a spy on the real function boundary, not a replacement of main():

  * main() runs for real (ADB, Vision, profiles, preflight, handoff).
  * farming.run_farming is replaced by a spy that logs the handoff arguments and returns
    STOP_BOT so the loop ends. Nothing inside it executes.

Run:  .venv\\Scripts\\python.exe -u tools/live_main_handoff.py [--expect-profile NAME]
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import control
import main as bot

expect = None
for i, a in enumerate(sys.argv):
    if a == '--expect-profile' and i + 1 < len(sys.argv):
        expect = sys.argv[i + 1]

log = []


def say(msg):
    log.append(msg)
    print(msg, flush=True)


# --- spy on the handoff boundary: main() itself stays real -----------------------------
real_run_farming = bot.farming.run_farming


def run_farming_spy(**kwargs):
    cfg = kwargs.get('active_config') or {}
    vision = kwargs.get('vision')
    frame = vision.grab() if vision is not None else None
    say('[SPY] farming.run_farming reached')
    say(f'[SPY] BB_ONLY={cfg.get("BB_ONLY")!r} DONATE_ONLY={cfg.get("DONATE_ONLY")!r}')
    say(f'[SPY] handoff state = {bot.profile_handoff!r}')
    say(f'[SPY] profile = {bot._get_runtime_recovery_profile()!r}')
    if frame is not None:
        say(f'[SPY] is_home={vision.is_home_village(frame)} '
            f'is_on_bb={vision.is_on_builder_base(frame)}')
    try:
        import cv2
        if frame is not None:
            path = rf'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_handoff_{int(time.time())}.png'
            cv2.imwrite(path, frame)
            say(f'[SPY] frame -> {path}')
    except Exception as exc:
        say(f'[SPY] frame save failed: {exc}')
    control.BotControl.running = False
    return 'STOP_BOT'


bot.farming.run_farming = run_farming_spy


def main():
    say('=== live main() handoff run ===')
    say(f'expecting profile: {expect!r}' if expect else 'no expected profile given')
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
        bot.farming.run_farming = real_run_farming
        control.BotControl.running = True
    say(f'=== done in {time.time() - started:.1f}s ===')
    say(f'final handoff state = {bot.profile_handoff!r}')
    if expect:
        ok = bot.profile_handoff in ('ready', 'builder_base')
        say(f'VERDICT: {"PASS" if ok else "FAIL"} (handoff must be confirmed, expected {expect})')


if __name__ == '__main__':
    main()
