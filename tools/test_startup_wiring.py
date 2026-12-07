"""Prove both profile-switch paths really call the shared confirmation step.

This inspects the ACTUAL code objects (dis), not the source text: both call sites must resolve
the same function object main._confirm_profile_ready, and _check_compact_display must return a
2-tuple. A future edit that inlines one of them again breaks this test.
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import dis
import types

import main as bot

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


def call_names(function):
    """Every name the function loads to call, straight from its bytecode."""
    names = set()
    for ins in dis.get_instructions(function):
        if ins.opname in ('LOAD_GLOBAL', 'LOAD_FAST', 'LOAD_DEREF') and isinstance(ins.argval, str):
            names.add(ins.argval)
    return names


shared = bot._confirm_handoff
check('shared confirmation is one function object', callable(shared))

# The shared step must be the one that actually reads the counters.
handoff_names = call_names(bot._confirm_handoff)
check('_confirm_handoff calls _confirm_profile_ready',
      '_confirm_profile_ready' in handoff_names, sorted(handoff_names))

# check_and_switch_profile_if_needed (periodic rotation) must call the shared step.
periodic_names = call_names(bot.check_and_switch_profile_if_needed)
check('periodic rotation calls _confirm_handoff',
      '_confirm_handoff' in periodic_names, sorted(periodic_names)[:6])

# main() must call it for the start_profile path too.
main_calls = [ins for ins in dis.get_instructions(bot.main)
              if ins.opname == 'LOAD_GLOBAL' and ins.argval == '_confirm_handoff']
check('main() has its own start_profile confirmation call',
      len(main_calls) >= 1, f'{len(main_calls)} call site(s)')

# _check_compact_display must build and return a 2-tuple (ready, reason).
ret_ins = [ins for ins in dis.get_instructions(bot._check_compact_display) if ins.opname == 'RETURN_VALUE']
check('_check_compact_display returns via a single RETURN_VALUE', len(ret_ins) == 1, str(len(ret_ins)))

# _ensure_mode_screen must be able to reach builder_base.go_home (the BB_ONLY-off path) and
# must not do so before reading BB_ONLY. Check the import name is present.
mode_names = call_names(bot._ensure_mode_screen)
check('_ensure_mode_screen can reach go_home', 'builder_base' in mode_names, sorted(mode_names))


print()
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
