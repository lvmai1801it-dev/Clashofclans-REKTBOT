# crb/theme.py - Clash Rekt Bot brand: colour schemes, fonts, the application style sheet.
#
# Three schemes: "Rekt Night" (default dark), "Rekt Day" (light) and "High Contrast" (accessibility:
# pure black/white, thick focus rings). Text size is a user setting (90-160%). Every interactive
# widget gets a visible keyboard focus ring; colour is never the only signal (status also has text).
import os

from PySide6.QtGui import QFontDatabase

APP_NAME = 'Clash Rekt Bot'
APP_SHORT = 'CRB'


def _read_version():
    """The app's version: the VERSION file next to source/ (updates replace it)."""
    from pathlib import Path
    try:
        text = (Path(__file__).resolve().parents[2] / 'VERSION').read_text(encoding='utf-8').strip()
        if text:
            return text
    except OSError:
        pass
    return '0.0.0'


APP_VERSION = _read_version()

SCHEMES = {
    'night': {
        'name': 'Rekt Night',
        'bg': '#0B0E1A', 'surface': '#131830', 'surface2': '#1B2142', 'surface3': '#252C55',
        'border': '#2C3463', 'text': '#ECEFFA', 'muted': '#A3ABCF', 'faint': '#6E77A3',
        'primary': '#FF3B5C', 'primary_hover': '#FF6079', 'primary_text': '#FFFFFF',
        'gold': '#FFB938', 'success': '#22D39A', 'warning': '#FFB938', 'danger': '#FF3B5C',
        'info': '#4CC2FF', 'focus': '#FFD166', 'track_off': '#3A4273', 'knob': '#FFFFFF',
        'log_bg': '#080A14',
    },
    'day': {
        'name': 'Rekt Day',
        'bg': '#F3F5FB', 'surface': '#FFFFFF', 'surface2': '#EEF1F9', 'surface3': '#E1E6F3',
        'border': '#CDD3E6', 'text': '#141831', 'muted': '#4C5478', 'faint': '#7A82A6',
        'primary': '#D81E45', 'primary_hover': '#EE3158', 'primary_text': '#FFFFFF',
        'gold': '#B97800', 'success': '#0E9F6E', 'warning': '#B97800', 'danger': '#D81E45',
        'info': '#0B79C2', 'focus': '#1F5BFF', 'track_off': '#B9C0D8', 'knob': '#FFFFFF',
        'log_bg': '#FFFFFF',
    },
    'contrast': {
        'name': 'High Contrast',
        'bg': '#000000', 'surface': '#000000', 'surface2': '#0A0A0A', 'surface3': '#1A1A1A',
        'border': '#FFFFFF', 'text': '#FFFFFF', 'muted': '#FFFFFF', 'faint': '#D0D0D0',
        'primary': '#FFE500', 'primary_hover': '#FFF27A', 'primary_text': '#000000',
        'gold': '#FFE500', 'success': '#3DFF8B', 'warning': '#FFE500', 'danger': '#FF5C5C',
        'info': '#5CD6FF', 'focus': '#00E5FF', 'track_off': '#5A5A5A', 'knob': '#FFFFFF',
        'log_bg': '#000000',
    },
}

_FONTS = {'display': 'Bangers', 'ui': 'Inter'}


def load_fonts(assets_dir):
    """Register the bundled fonts (Bangers for the wordmark/titles, Inter for the UI)."""
    for name in ('Bangers-Regular.ttf', 'Inter-Regular.ttf', 'Inter-Bold.ttf'):
        path = os.path.join(assets_dir, name)
        if os.path.exists(path):
            fid = QFontDatabase.addApplicationFont(path)
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            if fams and name.startswith('Bangers'):
                _FONTS['display'] = fams[0]
            elif fams and name.startswith('Inter'):
                _FONTS['ui'] = fams[0]


def ui_family():
    return _FONTS['ui']


def mono_family():
    """A monospace font that exists on this machine, else the UI font. A missing family made Qt fall
    back to the first app font (Bangers), which turned the log into comic lettering (11 Nov)."""
    available = set(QFontDatabase.families())
    for fam in ('Consolas', 'Menlo', 'SF Mono', 'DejaVu Sans Mono', 'Liberation Mono', 'Courier New'):
        if fam in available:
            return f"'{fam}'"
    return f"'{ui_family()}'"


def colors(scheme):
    return SCHEMES.get(scheme, SCHEMES['night'])

