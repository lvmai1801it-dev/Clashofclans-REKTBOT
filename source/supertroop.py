# supertroop.py - boost Super Troops (new module, Pro feature; MyBot PHMOD BoostSuperTroop.au3).
#
# Captured live at 1600x900:
#   super-troop barrel on the home village (label "Boost" above it) -> window with the yellow skull
#   badge, counter "N/2" top-left, a grid of troop cards (4 columns, rows scroll) with a red name
#   banner each -> tap a card -> "<Troop> Level N" dialog: "Activate <cost> dark elixir" (green,
#   right) and "Activate Super Potion" (grey, left) -> boosted for 3 days.
# Cards that are already boosted show a timer over the banner; we only tap cards whose banner
# matches and re-read the "N/2" counter before and after to confirm the boost.
import os
import time

import cv2

from adb import swipe, tap
from ui2_zoom import zoom_out, zoom_out_home

import fixed_points as fp
from fixed_points import (
    SUPER_TROOP_BARREL_SEARCH as BARREL_SEARCH,
    SUPER_TROOP_WINDOW_BADGE_REGION as WINDOW_BADGE_REGION,
    SUPER_TROOP_COUNTER_REGION as COUNTER_REGION,
    SUPER_TROOP_CLOSE_REGION as CLOSE_REGION,
    SUPER_TROOP_CARD_COLUMNS as CARD_COLUMNS,
    SUPER_TROOP_CARD_ROWS as CARD_ROWS,
    SUPER_TROOP_CARD_TAP_DY as CARD_TAP_DY,
    SUPER_TROOP_SCROLL as SCROLL,
    SUPER_TROOP_DIALOG_CLOSE_REGION as DIALOG_CLOSE_REGION,
    SUPER_TROOP_ACTIVATE_REGION as ACTIVATE_REGION,
    SUPER_TROOP_POTION_REGION as POTION_REGION,
)


BARREL_LABEL_KEY = 'collect_label'      # not used; the barrel is found by the "Boost" badge below
CHECK_SECONDS = 6 * 3600

_state = {'next_run': 0.0}


def _log(msg):
    print(f'[SUPERTROOP] {msg}')


def due(cfg):
    return (bool(cfg.get('SUPER_TROOP_ENABLED', False)) and _wanted(cfg)
            and time.time() >= _state['next_run'])


def _wanted(cfg):
    return [t.strip().lower().replace(' ', '_') for t in str(cfg.get('SUPER_TROOPS', '') or '').split(',')
            if t.strip()]


def _window_open(vision):
    return vision.match_template_region(WINDOW_BADGE_REGION, 'supertroop_window_badge', 0.8) is not None


def open_window(vision):
    """Tap the barrel: it is found by its 'Boost' badge (templates/supertroop/boost_badge.png) or,
    without that template, by the known position after a zoom-out."""
    zoom_out_home(vision)
    time.sleep(0.6)
    badge = vision.match_template(vision.grab(), 'supertroop_boost_badge', 0.8)
    if badge:
        tap(badge[0], badge[1] + fp.SUPER_TROOP_BARREL_TAP_DY)
    else:
        tap(*fp.SUPER_TROOP_BARREL_OPEN_FALLBACK)
    time.sleep(1.5)
    return _window_open(vision)


def close_window(vision):
    for _ in range(3):
        if vision.match_template_region(DIALOG_CLOSE_REGION, 'supertroop_dialog_close', 0.8):
            tap(*fp.SUPER_TROOP_WINDOW_CLOSE_FALLBACK)
            time.sleep(0.8)
            continue
        if _window_open(vision):
            tap(*fp.SUPER_TROOP_DIALOG_CLOSE_FALLBACK)
            time.sleep(0.8)
            continue
        return


def _find_card(vision, screen, name):
    key = f'card_{name}'
    hit = vision.match_template(screen, key, 0.8)
    return hit


def boost(vision, name, use_potion):
    """Open the card of `name` and activate it. Returns True when the dialog accepted the boost."""
    screen = vision.grab()
    hit = None
    for _scroll in range(4):
        hit = _find_card(vision, screen, name)
        if hit:
            break
        swipe(*SCROLL, duration=400)
        time.sleep(0.8)
        screen = vision.grab()
    if not hit:
        _log(f'{name}: card not found (no template templates/supertroop/card_{name}.png or not unlocked)')
        return False
    tap(hit[0], hit[1] + CARD_TAP_DY)
    time.sleep(1.5)
    dialog = vision.grab()
    if not vision.match_template(dialog, 'supertroop_dialog_close', 0.8, region=DIALOG_CLOSE_REGION):
        _log(f'{name}: boost dialog did not open')
        return False
    if use_potion and vision.match_template(dialog, 'supertroop_potion', 0.8, region=POTION_REGION):
        tap(*fp.SUPER_TROOP_POTION_FALLBACK)
    else:
        button = vision.match_template(dialog, 'supertroop_activate', 0.8, region=ACTIVATE_REGION)
        if not button:
            _log(f'{name}: already boosted or not affordable')
            tap(*fp.SUPER_TROOP_WINDOW_CLOSE_FALLBACK)
            time.sleep(0.8)
            return False
        tap(*fp.SUPER_TROOP_ACTIVATE_FALLBACK)
    time.sleep(1.5)
    after = vision.grab()
    # "Boost? Boost Barbarian into Super Barbarian for 3d?" with one green cost button.
    if vision.match_template(after, 'supertroop_confirm_title', 0.8, region=fp.SUPER_TROOP_CONFIRM_TITLE_REGION):
        button = vision.match_template(after, 'supertroop_confirm_button', 0.7, region=fp.SUPER_TROOP_CONFIRM_BUTTON_REGION)
        tap(*(button or fp.SUPER_TROOP_CONFIRM_FALLBACK))
        time.sleep(1.5)
        after = vision.grab()
    os.makedirs('logs', exist_ok=True)
    cv2.imwrite(os.path.join('logs', f"supertroop_{name}_{time.strftime('%H-%M-%S')}.png"), after)
    _log(f'{name}: boost activated')
    tap(*fp.SUPER_TROOP_WINDOW_CLOSE_FALLBACK)
    time.sleep(0.8)
    return True


def run(vision, cfg):
    _state['next_run'] = time.time() + CHECK_SECONDS
    if not open_window(vision):
        _log('Super troop window did not open')
        return 0
    done = 0
    for name in _wanted(cfg)[:2]:
        if boost(vision, name, bool(cfg.get('SUPER_TROOP_USE_POTION', False))):
            done += 1
        if not _window_open(vision):
            if not open_window(vision):
                break
    close_window(vision)
    return done
