# crb/i18n.py - app language. Vietnamese ('vi') is the default; English ('en') stays available.
#
# The UI keeps English as the source of truth: every user-facing string is passed through t().
# When the language is 'vi', t() looks the string up in the merged VI dictionary and returns the
# Vietnamese wording; a missing key simply falls back to English so a translation gap never
# breaks the interface. Set CRB_I18N_DEBUG=1 to collect the missing keys in i18n.MISSING.
import os

from crb.translations_vi import VI_SETTINGS
from crb.translations_vi_window import VI_WINDOW
from crb.translations_vi_smart import VI_SMART

VI = {**VI_SETTINGS, **VI_WINDOW, **VI_SMART}

LANG = {'lang': 'vi'}
MISSING = set()
_debug = os.environ.get('CRB_I18N_DEBUG') == '1'


def available():
    """Language options shown on the Appearance page."""
    return [('vi', 'Tiếng Việt'), ('en', 'English')]


def set_lang(lang):
    LANG['lang'] = 'vi' if lang not in ('vi', 'en') else lang


def get_lang():
    return LANG['lang']


def t(s):
    """Translate an English UI string to the active language (identity for ''/None/'en')."""
    if not s or LANG['lang'] == 'en':
        return s
    out = VI.get(s)
    if out is not None:
        return out
    if _debug and s not in MISSING:
        MISSING.add(s)
    return s
