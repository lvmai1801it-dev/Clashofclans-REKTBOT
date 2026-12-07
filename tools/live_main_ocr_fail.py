"""Live scenario D: real main() + real screen, but the post-switch counter read returns None.

The failure is injected at exactly one place - Vision.read_loot - so everything else (ADB,
capture, templates, profile switch, handoff, recovery) is the production path. The spy on
farming.run_farming records whether the bot tried to start home farming.

Run:  .venv\\Scripts\\python.exe -u tools/live_main_ocr_fail.py
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import numpy as np

import control
import main as bot

log = []


def say(msg):
    log.append(msg)
    print(msg, flush=True)


real_run_farming = bot.farming.run_farming


def run_farming_spy(**kwargs):
    say('[SPY] *** farming.run_farming WAS CALLED *** (this must not happen)')
    control.BotControl.running = False
    return 'STOP_BOT'


bot.farming.run_farming = run_farming_spy

_real_vision_cls = bot.Vision
_real_check = bot._check_compact_display

# Flipped on once the preflight is done, so the failure lands exactly on the POST-SWITCH read
# (scenario D), not on startup. Preflight itself runs normally against the real screen.
phase = {'fail_counters': False}


def wrapped_check_compact_display(vision=None):
    ready, reason = _real_check(vision)
    say(f'[inject] preflight finished: ready={ready} reason={reason}')
    phase['fail_counters'] = True
    say('[inject] counters now report None from here on (post-switch read)')
    return ready, reason


bot._check_compact_display = wrapped_check_compact_display


def failing_vision_factory(*args, **kwargs):
    v = _real_vision_cls(*args, **kwargs)
    real_read_loot = v.read_loot
    state = {'real_logged': False}

    def read_loot(screen=None):
        if not phase['fail_counters']:
            return real_read_loot(screen)
        if not state['real_logged']:
            real = real_read_loot(screen)
            say(f'[inject] screen is genuinely readable -> {real!r}; reporting None instead')
            state['real_logged'] = True
        return None, None, None

    v.read_loot = read_loot
    return v


bot.Vision = failing_vision_factory


def main():
    say('=== live scenario D: real screen, injected OCR failure ===')
    real_recovery_run = bot.recovery.run
    recoveries = {'n': 0}

    def recovery_watch(*a, **k):
        recoveries['n'] += 1
        say(f'[inject] recovery #{recoveries["n"]} ran (bot is recovering, not farming)')
        # Bound the live run: the point is proven after the first recovery.
        if recoveries['n'] >= 1:
            control.BotControl.running = False
            return
        return real_recovery_run(*a, **k)

    bot.recovery.run = recovery_watch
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
        bot.Vision = _real_vision_cls
        bot._check_compact_display = _real_check
        bot.recovery.run = real_recovery_run
        control.BotControl.running = True
    say(f'=== done in {time.time() - started:.1f}s ===')
    say(f'final handoff state = {bot.profile_handoff!r}')
    say(f'recoveries spent    = {bot.handoff_recoveries}')
    verdict = 'PASS' if bot.profile_handoff != 'ready' else 'FAIL'
    say(f'VERDICT: {verdict} (handoff stayed unconfirmed, no home farming)')


if __name__ == '__main__':
    main()
