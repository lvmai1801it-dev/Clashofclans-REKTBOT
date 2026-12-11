"""Read the 860x732 Home Village storage tooltip without using the bar colours."""
import time
from core import fixed_points as fp


BARS = {
    'gold': ((770, 29), 49),
    'elixir': ((770, 66), 86),
    'dark': ((797, 103), 123),
}
DISMISS = (480, 12)


def fill(amount, maximum):
    if isinstance(amount, int) and isinstance(maximum, int) and 0 <= amount <= maximum and maximum > 0:
        return amount / maximum
    return None


def read_current(vision, frame, storage_max):
    readings = vision.read_loot(frame) or (None, None, None)
    if getattr(frame, 'shape', ())[:2] != (732, 860):
        return dict(zip(BARS, readings))
    regions = (fp.HOME_GOLD_REGION, fp.HOME_ELIXIR_REGION, fp.HOME_DARK_REGION)
    amounts = {}
    for (name, amount), (x1, y1, x2, y2) in zip(zip(BARS, readings), regions):
        maximum = storage_max.get(name)
        if amount is None or maximum is None or amount > maximum:
            narrow = (x1 + 15, y1, x2 - 31, y2)
            glyph = vision._read_autoit_counter(frame, narrow, 'coc-ms', loot=True)
            compact = vision._read_compact_home_counter(frame, (x1, y1, x2, y2))
            if isinstance(glyph, int) and glyph == compact:
                amount = glyph
        amounts[name] = amount
    return amounts


def _max_anchor(vision, frame, row):
    if frame is None:
        return None
    return vision.match_template(frame, 'home_storage_max', 0.88,
                                 region=(535, row - 7, 752, row + 21))


def read_max(adb, vision, resource, current):
    """Return (verified Max or None, frame after closing the tooltip)."""
    if resource not in BARS or not isinstance(current, int) or current < 0:
        return None, vision.grab()
    point, row = BARS[resource]
    capacity = None
    adb.tap_raw(*point)
    try:
        for _ in range(3):
            time.sleep(0.2)
            frame = vision.grab()
            anchor = _max_anchor(vision, frame, row)
            if not anchor:
                continue
            x, y = anchor
            region = (x + 91, y - 11, x + 205, y + 10)
            glyph = vision._read_autoit_counter(frame, region, 'coc-ms', loot=True)
            digits = vision._read_compact_home_counter(frame, region)
            if glyph == digits and fill(current, glyph) is not None:
                capacity = glyph
                break
    finally:
        adb.tap_raw(*DISMISS)
        time.sleep(0.2)
    frame = vision.grab()
    if any(_max_anchor(vision, frame, y) for _point, y in BARS.values()):
        # Do not let SEARCH start while any resource tooltip still covers the HUD.
        return capacity, None
    return capacity, frame
