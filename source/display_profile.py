"""Apply a resolution profile to the coordinate constants.

The gameplay code reads fixed_points and a few module-level constants.  All of them
were captured on 1600x900; on the 860x732 emulator the 860 values must replace the
base names.  `apply(860, 732)` copies every ``*_860`` constant in fixed_points onto
its base name and updates the module-local constants that are not read through
fixed_points.

Called once from main() right after the display mode is known, before Vision() is
constructed (Vision builds its TH polygon from fixed_points in __init__).
"""
from __future__ import annotations

import fixed_points as fp

_APPLIED = False


def apply(width: int, height: int) -> bool:
    global _APPLIED
    if (width, height) != (860, 732):
        return False
    if _APPLIED:
        return True

    # ---- fixed_points: every XXX_860 overrides XXX --------------------------------
    for name, value in list(vars(fp).items()):
        if name.endswith('_860'):
            setattr(fp, name[:-4], value)

    # ---- battle_end.py: module constants, not read through fp -------------------
    import battle_end
    battle_end.END_BUTTON = (70, 596)
    battle_end.END_BUTTON_REGION = (10, 570, 130, 625)
    battle_end.CONFIRM_REGION = (400, 390, 660, 500)
    # Damage %: toạ độ đo thật từ MyBot gốc (getOcrOverAllDamage 780, 527+60, 66x20).
    battle_end.DAMAGE_REGION = fp.DAMAGE_REGION_860
    battle_end.STAR_REGION = (700, 535, 860, 575)

    # ---- upgrades.py -------------------------------------------------------------
    import upgrades
    upgrades.BUILD_BUTTON = (797, 674)
    upgrades.MENU_CLOSE = (837, 25)
    upgrades.TABS.update({
        'builders': (545, 685),
        'lab': (635, 685),
        'equipment': (725, 685),
        'pets': (815, 685),
    })
    upgrades.COUNTER_BOX = 22
    upgrades.COUNTER_Y = (690, 712)
    upgrades.BUILDERS_TAB_COUNTER = (545 - 22, 690, 545 + 22, 712)
    upgrades.LIST_X = (510, 850)
    upgrades.LIST_Y = (55, 660)
    upgrades.CARD_PROBE_X = 520
    upgrades.COST_X = (720, 850)
    upgrades.SAFE_TAP = (250, 120)
    upgrades.WINDOW_CLOSE_REGION = (780, 100, 840, 160)
    upgrades.CONFIRM_REGION = (400, 390, 660, 500)
    upgrades.SCROLL = (840, 640, 840, 100)
    upgrades.TEMPLATE_X = (515, 845)
    upgrades.TEMPLATE_TOP_PADDING = 2
    upgrades.GREEN_BUTTON_REGION = (510, 300, 850, 680)
    upgrades.CRAFTED_REGION = (400, 100, 850, 680)
    upgrades.MENU_OPEN_REGION = (820, 5, 860, 45)
    # Auto-upgrade / wall upgrade are not migrated yet (colour/row taps are size-based).
    # Pause them so a test run cannot spend resources on the wrong row.
    if not upgrades._COMPACT_DISABLED:
        upgrades._COMPACT_DISABLED = True
        print('[860x732] Auto-upgrade paused until its coordinates/templates are migrated.')

    # ---- walls.py ----------------------------------------------------------------
    import walls
    walls.WALL_ACTION_REGION = (150, 555, 710, 635)
    walls.WALL_NAME_REGION = (330, 535, 520, 560)
    if not walls._COMPACT_DISABLED:
        walls._COMPACT_DISABLED = True
        print('[860x732] Wall upgrade paused until its templates are migrated.')

    # ---- village chores that still use 1600 coordinates ---------------------------
    # helperhut / collect / obstacles / supertroop / rewards / donate tap fixed 1600
    # points or templates that have no 860 cut yet; a 1600 tap on the 860 screen can
    # land on any building and the helper hut spends gems. Disable them on this
    # profile instead of letting them mis-tap (tell the user on start-up).
    for _mod_name in ('collect', 'helperhut', 'supertroop', 'obstacles', 'rewards', 'donate'):
        try:
            _mod = __import__(_mod_name)
        except Exception:
            continue
        if getattr(_mod, '_COMPACT_DISABLED', False):
            continue
        _mod._COMPACT_DISABLED = True
        _mod.due = lambda *a, **k: False
        _mod.run = lambda *a, **k: None
        print(f'[860x732] {_mod_name} paused until its coordinates/templates are migrated.')

    # ---- actions.py --------------------------------------------------------------
    import actions
    actions.WINDOW_CLOSE_REGION = (700, 80, 860, 260)
    actions.RETURN_HOME_REGION = (300, 535, 530, 640)   # Return Home button on the result screen

    # ---- attack geometry: the base centre of the 860 map -------------------------
    import attack.attacklogic as attacklogic
    attacklogic.BASE_CENTRE = (430, 366)
    try:
        import attack.lootmax as lootmax
        lootmax.MAP_CENTRE = (430, 366)
        lootmax.FIELD = (20, 20, 840, 600)
    except Exception:
        pass

    # ---- builder_base.py ----------------------------------------------------------
    # NOT measured on the Builder Base yet: every value below is the 1600 constant scaled
    # by the display ratio (sx = 860/1600, sy = 732/900). They are on-screen and the right
    # kind of size, but they are unverified against a real 860 Builder Base screenshot.
    # Two known gaps: templates_860x732/bb/bb_battle_axes.png is a crop of the HOME village
    # Battle button (not the Builder Base one), and the templates_860x732/bb set is missing
    # bb_end_battle_btn / bb_star_bonus_title / bb_start_attack_title / bb_trophy_badge.
    import builder_base
    _sx, _sy = 860 / 1600, 732 / 900

    def _p(pt):
        return (int(pt[0] * _sx), int(pt[1] * _sy))

    def _r(box):
        return (int(box[0] * _sx), int(box[1] * _sy), int(box[2] * _sx), int(box[3] * _sy))

    builder_base.BB_BOAT_REGION = _r(builder_base.BB_BOAT_REGION)
    builder_base.BB_BATTLE_REGION = _r(builder_base.BB_BATTLE_REGION)
    builder_base.BB_FIND_NOW_REGION = _r(builder_base.BB_FIND_NOW_REGION)
    builder_base.BB_TIMER_REGION = _r(builder_base.BB_TIMER_REGION)
    builder_base.BB_END_REGION = _r(builder_base.BB_END_REGION)
    builder_base.BB_BONUS_REGION = _r(builder_base.BB_BONUS_REGION)
    builder_base.BB_OKAY_REGION = _r(builder_base.BB_OKAY_REGION)
    builder_base.BB_BATTLE_BUTTON = _p(builder_base.BB_BATTLE_BUTTON)
    builder_base.MACHINE_CARD = _p(builder_base.MACHINE_CARD)
    builder_base.SAFE_TAP = _p(builder_base.SAFE_TAP)
    builder_base.CARD_Y = int(builder_base.CARD_Y * _sy)
    builder_base.CARD_XS = [int(x * _sx) for x in builder_base.CARD_XS]
    builder_base.STAGE_LINES = {k: (_p(v[0]), _p(v[1])) for k, v in builder_base.STAGE_LINES.items()}

    def _pan(p):
        x1, y1, x2, y2, *rest = p
        return (int(x1 * _sx), int(y1 * _sy), int(x2 * _sx), int(y2 * _sy), *rest)

    builder_base.HOME_BOAT_PANS = tuple(_pan(p) for p in builder_base.HOME_BOAT_PANS)
    builder_base.BB_BOAT_PANS = tuple(_pan(p) for p in builder_base.BB_BOAT_PANS)
    builder_base.BB_CORNER_PANS = tuple(_pan(p) for p in builder_base.BB_CORNER_PANS)
    builder_base.HOME_UI_ZONES = tuple(_r(z) for z in builder_base.HOME_UI_ZONES)

    _APPLIED = True
    return True
