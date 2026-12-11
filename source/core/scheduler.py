# scheduler.py - active hours, humanised breaks and end conditions (new module, Pro feature).
#
# Idea from MyBot PHMOD (IsSearchAttackEnabled / AddIdleTime / the PHMOD scheduler), re-implemented:
#   * active hours: the bot only plays between SCHED_START_HOUR and SCHED_END_HOUR (wraps midnight).
#   * breaks: after a random 40-90 min (configurable) of play, close CoC for a random 5-15 min.
#   * end conditions: stop the bot after N attacks, N hours, or once the gold / elixir / dark gained
#     in this session reach the targets.
# Outside active hours and during breaks CoC is closed (like a player putting the phone away);
# farming then returns 'RECOVERY', which relaunches the game and confirms the home village.
import time
from datetime import datetime, timedelta

from emulator import adb
from core.control import BotControl

COC_PACKAGE = 'com.supercell.clashofclans'

_state = {'next_break': None, 'session_start': time.time()}


def reset():
    """Reset scheduler state on fresh start."""
    _state['next_break'] = None
    _state['session_start'] = time.time()


def _log(msg):
    print(f'[SCHEDULE] {msg}')


def _idle(seconds, reason, pause_if_needed=None):
    """Close CoC and wait; returns False when the bot was stopped meanwhile."""
    resume = datetime.now() + timedelta(seconds=seconds)
    _log(f'{reason}: closing Clash of Clans until {resume:%H:%M}')
    try:
        adb.force_stop(COC_PACKAGE)
    except Exception as e:
        _log(f'Could not close CoC ({e.__class__.__name__}: {e})')
    deadline = time.time() + seconds
    while time.time() < deadline:
        if not BotControl.running:
            return False
        if callable(pause_if_needed):
            pause_if_needed()
        time.sleep(min(5.0, max(0.0, deadline - time.time())))
    _log('Resuming')
    return True
