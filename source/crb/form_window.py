# crb/form_window.py - the compact MyBot-style form window (NEW_UI.md blueprint).
#
# 520x750 fixed, tabs on top, compact 2-column group boxes, a persistent bottom deck
# (bot control + session stats + quick switches) and a status bar. Built tab by tab:
# TAB 1 (Log: real-time log + star/hour tiles) is implemented; the remaining tabs get
# placeholders until their blueprint sections are written.
# Same backend as the modern window: crb.store / ui.bot_worker / LogSink / i18n.
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal, QThread
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSpinBox, QStatusBar, QTabWidget, QTextEdit,
                               QVBoxLayout, QWidget)

from core import control
from crb import devices, schema
from utils.runtime_paths import resolve_writable_path

from crb import i18n, theme
from crb.i18n import t
from crb.log_sink import LogSink
from crb.store import SettingsStore

from core import fixed_points as fp
# classic MyBot look: light gray form, dark log box
FORM_BG = '#F0F0F0'
GROUP_BG = '#FAFAFA'
LOG_BG = '#0F172A'
LOG_FG = '#D8DEE9'

FORM_W, FORM_H = 520, 750

_TAG_COLORS = {
    'BATTLE': '#FF6B6B', 'ATTACK': '#FF6B6B', 'END BATTLE': '#FF6B6B',
    'UPGRADE': '#4EC9B0', 'COLLECT': '#4EC9B0', 'DONATE': '#4EC9B0', 'HELPER': '#4EC9B0',
    'SEARCH': '#FFD166', 'SMART': '#FFD166', 'SCHEDULE': '#FFD166', 'BB': '#FFD166',
    'WATCHDOG': '#FF5C5C', 'CRASH': '#FF5C5C', 'RECOVERY': '#FF5C5C',
    'CRB': '#6CB6FF', 'MAIN': '#6CB6FF', 'VISION': '#6CB6FF',
    'UPDATE': '#C586C0', 'WALL': '#C586C0', 'ZOOM': '#C586C0',
}


def _esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


class _FormRow:
    """A compact label + control pair for the 2-column group grids."""

    def __init__(self, label, widget):
        self.label = QLabel(label)
        self.widget = widget


class DebugAttackThread(QThread):
    log_signal = Signal(str)
    finished_signal = Signal()

    def __init__(self, max_bases):
        super().__init__()
        self.max_bases = max_bases
        self._stop_requested = False

    def stop(self):
        self._stop_requested = True

    def run(self):
        import time
        from datetime import datetime
        from pathlib import Path
        import cv2
        from emulator import adb
        from core import fixed_points as fp
        from utils.runtime_paths import resolve_writable_path

        out_dir = Path(resolve_writable_path('logs/test_attack'))
        out_dir.mkdir(parents=True, exist_ok=True)

        self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Khởi động Debug Attack: mục tiêu {self.max_bases} trận.")
        self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Thư mục lưu: {out_dir}")

        target = adb.get_active_target()
        if not target:
            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] [LỖI] Không tìm thấy thiết bị ADB!")
            self.finished_signal.emit()
            return

        self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Thiết bị ADB: {target}")

        count = 0
        while count < self.max_bases and not self._stop_requested:
            count += 1
            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] --- Trận {count}/{self.max_bases} ---")
            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Chờ căn cứ hiển thị ổn định (2s)...")
            time.sleep(2.0)
            if self._stop_requested:
                break

            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Đang Zoom out màn hình tấn công...")
            try:
                from emulator import ui2_zoom
                ui2_zoom.zoom_out_multi(offset_px=500, steps=25)
                time.sleep(0.3)
                ui2_zoom.zoom_out_multi(offset_px=500, steps=25)
            except Exception as e:
                self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Zoom multi: {e}")
                try:
                    adb.swipe(*fp.UPGRADE_TOOL_SCROLL)
                except Exception:
                    pass

            time.sleep(0.6)
            if self._stop_requested:
                break

            screen = adb.screenshot()
            if screen is not None and screen.size > 0:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"attack_{count:03d}_{ts}.png"
                filepath = out_dir / filename
                cv2.imwrite(str(filepath), screen)
                self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Đã chụp & lưu: {filename}")
            else:
                self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] [CẢNH BÁO] Không lấy được ảnh chụp màn hình!")

            if self._stop_requested:
                break

            if count < self.max_bases:
                self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Bấm nút Next ({fp.BATTLE_NEXT_BUTTON[0]}, {fp.BATTLE_NEXT_BUTTON[1]})...")
                adb.tap(*fp.BATTLE_NEXT_BUTTON)
                time.sleep(2.5)

        if self._stop_requested:
            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Đã dừng tác vụ! Chụp được {count} trận.")
        else:
            self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Hoàn thành! Đã chụp đủ {count} trận trong logs/test_attack")

        self.finished_signal.emit()


class _RemoteBridge(QObject):
    action = Signal(str)


class FormMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.store = SettingsStore()
        self.prefs = self.store.ui_prefs()
        i18n.set_lang(self.prefs.get('lang', 'vi'))
        self.running = False
        self.paused = False
        self._stopping = False
        self.user_stop = False
        self._log_lines = []
        self.restart_requested = False   # set when the language changes: app.py reopens the window
        self.controls = {}          # config key -> widget (locked while running)
        self._deps = []             # (master key, [dependent keys]) enable/disable chains
        self._type_cbs = {}
        self._type_cat_cbs = {}

        self.setWindowTitle(f'{theme.APP_NAME} {theme.APP_VERSION}')
        self.setFixedSize(FORM_W, FORM_H)
        self.setStyleSheet(f'QMainWindow {{ background: {FORM_BG}; }}')

        # ---- log sink BEFORE the worker (it captures sys.stdout when created) ----
        self.sink = LogSink(passthrough=sys.__stdout__ if sys.__stdout__ else None)
        sys.stdout = self.sink
        sys.stderr = self.sink
        self.sink.line.connect(self._on_log_line)

        from ui.bot_worker import BotWorker
        self.worker = BotWorker()
        control.BotControl.attach_worker(self.worker)
        self.worker.status.connect(self._on_status)
        self.worker.finished.connect(lambda: self._on_status('Stopped'))
        self.worker.shutdown_finished.connect(self._on_shutdown_finished)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(4, 4, 4, 2)
        lay.setSpacing(1)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet('QTabBar::tab { padding: 3px 5px; font-size: 11px; min-width: 50px; }')
        lay.addWidget(self.tabs, 1)
        lay.addLayout(self._build_profile_bar())
        lay.addLayout(self._build_deck())
        self.status_bar = QStatusBar()
        self.status_bar.setSizeGripEnabled(False)
        self.setStatusBar(self.status_bar)
        self.setCentralWidget(central)

        # ---- tabs: natural execution flow ----
        self.tabs.addTab(self._tab_attack(), t('Attack'))
        self.tabs.addTab(self._tab_village(), t('Village & Builders'))
        self.tabs.addTab(self._tab_clan(), t('Clan & Schedule'))
        self.tabs.addTab(self._tab_smart(), t('Smart'))
        self.tabs.addTab(self._tab_stats(), t('Statistics'))
        self.tabs.addTab(self._tab_system(), t('System'))
        self.tabs.addTab(self._tab_debug(), t('Debug'))
        self.tabs.addTab(self._tab_log(), t('Log'))

        self._set_running(False)
        self._refresh_status_bar()
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._refresh_stats)
        self.stats_timer.start(1000)
        self._init_remote_controls()
        print(f'[CRB] {theme.APP_NAME} {theme.APP_VERSION} form ready')

    def _init_remote_controls(self):
        from smart import service

        self._remote_bridge = _RemoteBridge(self)
        self._remote_bridge.action.connect(self._remote_action, Qt.ConnectionType.QueuedConnection)
        ctl = service.controller
        for name in ('start', 'stop', 'pause', 'resume'):
            setattr(ctl, name, lambda n=name: self._remote_bridge.action.emit(n))
        ctl.get_cfg = self.store.load
        ctl.is_running = self.worker.isRunning
        self._refresh_remote_services(self.store.load())

    def _refresh_remote_services(self, cfg, previous=None):
        from smart import remote, webdash

        def changed(prefix):
            return previous is None or any(
                previous.get(key) != cfg.get(key)
                for key in previous.keys() | cfg.keys() if key.startswith(prefix)
            )

        try:
            if changed('SMART_TELEGRAM_'):
                remote.restart(cfg)
            if changed('SMART_WEB_'):
                webdash.restart(cfg, force=bool(os.environ.get('CRB_HEADLESS')))
        except Exception as exc:
            print(f'[SMART] Could not start a remote control: {exc}')

    def _remote_action(self, name):
        if name == 'start':
            self.start_bot()
        elif name == 'stop':
            self.stop_bot()
        elif name == 'pause' and self.worker.isRunning() and not control.BotControl.paused:
            self.toggle_pause()
        elif name == 'resume' and self.worker.isRunning() and control.BotControl.paused:
            self.toggle_pause()

    # ================================================== TAB 1: log + stars/hour
    def _tab_log(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(1)

        log_box = QGroupBox(t('Activity log'))
        log_lay = QVBoxLayout(log_box)
        log_lay.setContentsMargins(4, 2, 4, 2)
        log_lay.setSpacing(1)
        btns = QHBoxLayout()
        clear = QPushButton(t('Clear log'))
        clear.clicked.connect(lambda: self.log_view.clear())
        open_log = QPushButton(t('Open log file'))
        open_log.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(resolve_writable_path('logs')))))
        btns.addStretch(1)
        btns.addWidget(clear)
        btns.addWidget(open_log)
        log_lay.addLayout(btns)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QTextEdit.NoWrap)
        font = QFont(theme.mono_family().strip("'"), 9)
        font.setStyleHint(QFont.Monospace)
        self.log_view.setFont(font)
        self.log_view.setStyleSheet(f'QTextEdit {{ background: {LOG_BG}; color: {LOG_FG};'
                                    ' border: 1px solid #2C3463; }}')
        log_lay.addWidget(self.log_view, 1)
        lay.addWidget(log_box, 1)

        perf_box = QGroupBox(t('Stars & farm per hour'))
        perf_lay = QVBoxLayout(perf_box)
        perf_lay.setContentsMargins(4, 2, 4, 2)
        perf_lay.setSpacing(1)
        self.star_line = QLabel('☆ 0: 0   ★ 1: 0   ★ 2: 0   ★ 3: 0')
        self.rate_line = QLabel(t('Gold') + ': 0 ' + t(' / hour') + ' | '
                                + t('Elixir') + ': 0 ' + t(' / hour') + ' | '
                                + t('Dark elixir') + ': 0 ' + t(' / hour'))
        for lbl in (self.star_line, self.rate_line):
            lbl.setStyleSheet(f'background: {GROUP_BG}; border: 1px solid #D5D8DE; padding: 4px;')
        perf_lay.addWidget(self.star_line)
        perf_lay.addWidget(self.rate_line)
        lay.addWidget(perf_box)
        return page

    # ================================================== TAB 2: attack (3 sub-tabs, blueprint order)
    def _tab_attack(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(1)
        sub = QTabWidget()
        sub.addTab(self._attack_sub_loot_filter(), t('Loot 50% & base filter'))
        sub.addTab(self._attack_sub_strategy_tuning(), t('Strategy & fine tuning'))
        sub.addTab(self._attack_sub_ranked_war(), t('Ranked & Clan War'))
        lay.addWidget(sub)
        return page

    def _group(self, parent_lay, title):
        box = QGroupBox(t(title))
        inner = QGridLayout(box)
        inner.setContentsMargins(6, 4, 6, 4)
        inner.setHorizontalSpacing(8)
        inner.setVerticalSpacing(2)
        parent_lay.addWidget(box)
        return inner

    def _ctl_check(self, key, label, cfg, span=1):
        cb = QCheckBox(t(label))
        cb.setChecked(bool(cfg.get(key, schema.BY_KEY.get(key, {}).get('default'))))
        cb.toggled.connect(lambda on, k=key: self._ctl_changed(k, on))
        self.controls[key] = cb
        return cb, span

    def _ctl_spin(self, key, label, cfg):
        meta = schema.BY_KEY[key]
        sp = QSpinBox()
        sp.setRange(int(meta.get('min') or 0), int(meta.get('max') or 999999))
        sp.setSingleStep(int(meta.get('step') or 1))
        sp.setGroupSeparatorShown(True)
        sp.setValue(int(cfg.get(key, meta.get('default')) or 0))
        sp.valueChanged.connect(lambda v, k=key: self._ctl_changed(k, v))
        self.controls[key] = sp
        return _FormRow(t(label), sp), 1

    def _ctl_combo(self, key, label, cfg):
        meta = schema.BY_KEY[key]
        combo = QComboBox()
        for value, text in self._choices(key):
            combo.addItem(t(text), value)
        cur = cfg.get(key, meta.get('default'))
        i = combo.findData(cur)
        if i >= 0:
            combo.setCurrentIndex(i)
        combo.currentIndexChanged.connect(
            lambda idx, k=key, c=combo: self._ctl_changed(k, c.itemData(idx)))
        self.controls[key] = combo
        return _FormRow(t(label), combo), 1

    def _choices(self, key):
        meta = schema.BY_KEY.get(key, {})
        if meta.get('choices'):
            return list(meta['choices'])
        if key in ('CSV_ATTACK_SCRIPT', 'WAR_CSV_SCRIPT'):
            try:
                from attack.csv_script import list_scripts
                return [(s, s) for s in list_scripts()]
            except Exception:
                return []
        if key == 'START_PROFILE':
            return [('', '(first enabled account)')] + [(n, n) for n in self._enabled_profiles()]
        return []

    def _onnx_check(self, cfg):
        """The ONNX red-line toggle (blueprint: use_onnx_redline). A UI preference, not a
        backend config key: it switches attack.deploy_zone between the model and the fallback."""
        from attack import deploy_zone
        cb = QCheckBox(t('ONNX red line'))
        cb.setToolTip(t('Drop troops along the deploy border from models/deploy_zone.onnx '
                        '(off: the outer map edges are used).'))
        on = bool(self.prefs.get('form_onnx', True))
        deploy_zone.ENABLED['on'] = on
        cb.setChecked(on)

        def toggle(value):
            deploy_zone.ENABLED['on'] = bool(value)
            self.store.save_ui_prefs(form_onnx=bool(value))
        cb.toggled.connect(toggle)
        self.controls['USE_ONNX_REDLINE'] = cb
        return cb, 1

    def _ctl_changed(self, key, value):
        if self.running:
            return
        self.store.set(key, value)
        if key in ('EMULATOR_IP', 'EMULATOR_PORT'):
            devices.refresh_display_picker(self.display_picker, self.store)
        cfg = self.store.load()
        self._apply_dependencies(cfg)

    def _apply_dependencies(self, cfg):
        multi_on = bool(cfg.get('MULTI_VILLAGE_ENABLED'))
        for master, keys in self._deps:
            on = bool(cfg.get(master))
            for k in keys:
                w = self.controls.get(k)
                if w is not None:
                    w.setEnabled(on and not self.running)

        # Random breaks only active when Multi Village is NOT checked
        breaks_ctl = self.controls.get('SCHED_BREAKS_ENABLED')
        if breaks_ctl is not None:
            breaks_ctl.setEnabled(not multi_on and not self.running)
            breaks_on = not multi_on and bool(cfg.get('SCHED_BREAKS_ENABLED'))
            for k in ('SCHED_BREAK_EVERY_MIN', 'SCHED_BREAK_EVERY_MAX',
                      'SCHED_BREAK_LENGTH_MIN', 'SCHED_BREAK_LENGTH_MAX',
                      'DEVICE_CONFLICT_WAIT_MINUTES'):
                w = self.controls.get(k)
                if w is not None:
                    w.setEnabled(breaks_on and not self.running)

        if hasattr(self, 'quick') and 'SCHED_BREAKS_ENABLED' in self.quick:
            self.quick['SCHED_BREAKS_ENABLED'].setEnabled(not multi_on and not self.running)

        # the CSV combo only makes sense with the Custom Script strategy
        csv_ctl = self.controls.get('CSV_ATTACK_SCRIPT')
        if csv_ctl is not None:
            csv_ctl.setEnabled(str(cfg.get('SELECTED_ATTACK_STRATEGY')) == 'csv'
                               and not self.running)

    def _add_row(self, grid, row, item, span=1):
        if isinstance(item, _FormRow):
            grid.addWidget(item.label, row, 0)
            grid.addWidget(item.widget, row, 1)
        else:
            grid.addWidget(item, row, 0, 1, span * 2)

    def _attack_sub_loot_filter(self):
        """Loot 50% + base filter + early exit, in the blueprint's order."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Loot 50% maxxing')
        row = 0
        self._add_row(g1, row, *self._ctl_check('LOOTMAX_ENABLED', 'Loot 50%', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_combo('LOOTMAX_ARMY_SLOT', 'Army slot', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('LOOTMAX_TARGET_DAMAGE', 'Destroy %', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('LOOTMAX_USE_ABILITIES', 'Hero skills', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('LOOTMAX_HUMANIZE', 'Randomize', cfg))
        self._deps.append(('LOOTMAX_ENABLED', ['LOOTMAX_ARMY_SLOT', 'LOOTMAX_TARGET_DAMAGE',
                                               'LOOTMAX_USE_ABILITIES', 'LOOTMAX_HUMANIZE']))

        g2 = self._group(lay, 'Which bases to attack')
        row = 0
        self._add_row(g2, row, *self._ctl_spin('ATTACK_MIN_GOLD', 'Min gold', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('ATTACK_MIN_ELIXIR', 'Min elixir', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('ATTACK_MIN_DARK', 'Min dark', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('XP_FARMING', 'Farm XP: hit every base', cfg))

        g3 = self._group(lay, 'End battles early')
        row = 0
        self._add_row(g3, row, *self._ctl_check('END_BATTLE_ENABLED', 'Early exit', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_BATTLE_STARS', 'Stars', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_BATTLE_DAMAGE', 'Damage %', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_BATTLE_NO_CHANGE_SECONDS', 'No change (s)', cfg))
        self._deps.append(('END_BATTLE_ENABLED', ['END_BATTLE_STARS', 'END_BATTLE_DAMAGE',
                                                  'END_BATTLE_NO_CHANGE_SECONDS']))
        self._apply_dependencies(cfg)
        return page

    def _attack_sub_strategy_tuning(self):
        """Attack strategy + deploy fine tuning."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Attack strategy')
        row = 0
        self._add_row(g1, row, *self._ctl_combo('SELECTED_ATTACK_STRATEGY', 'Strategy', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_combo('SELECTED_ARMY_SLOT', 'Army', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_combo('CSV_ATTACK_SCRIPT', 'CSV script', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('CSV_USE_REDLINE', 'Detected red line', cfg)); row += 1
        self._add_row(g1, row, *self._onnx_check(cfg)); row += 1
        self._add_row(g1, row, *self._ctl_combo('ATTACK_DIRECTIONS', 'Attack directions', cfg))
        hint = QLabel(t('Native 860x732 home core: AllTroops only. Walls, upgrades, chores, clan war '
                        'and multi-village are detached while they are rebuilt.'))
        hint.setStyleSheet('color: #6E77A3;'); hint.setWordWrap(True)
        lay.addWidget(hint)

        g2 = self._group(lay, 'Deploy fine tuning')
        row = 0
        self._add_row(g2, row, *self._ctl_check('HERO_TAP_DELAY_ENABLED', 'Hero delay', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('HERO_TAP_DELAY_SECONDS', 'Delay (s)', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('AIR_TROOP_WIDTH_ENABLED', 'Air spread', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('AIR_TROOP_WIDTH', 'Spread (px)', cfg))
        self._deps.append(('HERO_TAP_DELAY_ENABLED', ['HERO_TAP_DELAY_SECONDS']))
        self._deps.append(('AIR_TROOP_WIDTH_ENABLED', ['AIR_TROOP_WIDTH']))
        self._apply_dependencies(cfg)
        return page

    def _attack_sub_ranked_war(self):
        """Ranked tournaments + Clan War / CWL."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Ranked tournaments')
        row = 0
        self._add_row(g1, row, *self._ctl_check('RANKED_ATTACKS_ENABLED', 'Ranked', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('RANKED_MAX_PER_DAY', 'Ranked/day', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('RANKED_AUTO_SIGNUP', 'Auto signup', cfg))
        self._deps.append(('RANKED_ATTACKS_ENABLED', ['RANKED_MAX_PER_DAY', 'RANKED_AUTO_SIGNUP']))

        g2 = self._group(lay, 'Clan War and CWL')
        row = 0
        self._add_row(g2, row, *self._ctl_check('WAR_ATTACKS_ENABLED', 'Clan war', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('WAR_MAX_ATTACKS', 'War attacks', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_combo('WAR_ATTACK_STRATEGY', 'War strategy', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_combo('WAR_CSV_SCRIPT', 'War script', cfg))
        self._deps.append(('WAR_ATTACKS_ENABLED', ['WAR_MAX_ATTACKS', 'WAR_ATTACK_STRATEGY',
                                                   'WAR_CSV_SCRIPT']))
        self._apply_dependencies(cfg)
        return page

    def _enabled_profiles(self):
        try:
            from profiles.shared_prefs import SharedPrefsManager
            sp_list = SharedPrefsManager().list_saved_profiles()
            if sp_list:
                return sp_list
        except Exception:
            pass
        path = resolve_writable_path('profiles/active_profiles.json')
        try:
            import json
            return [n for n, on in json.loads(path.read_text(encoding='utf-8'))
                    .get('profiles', {}).items() if on]
        except Exception:
            return []

    def _ctl_text(self, key, label, cfg):
        meta = schema.BY_KEY[key]
        edit = QLineEdit(str(cfg.get(key, meta.get('default')) or ''))
        edit.editingFinished.connect(lambda k=key, e=edit: self._ctl_changed(k, e.text()))
        self.controls[key] = edit
        return _FormRow(t(label), edit), 1

    def _ctl_types_tree(self, key, label, cfg):
        from crb.widgets import MultiCheckTree
        from village.upgrades import UPGRADE_TREE
        tree = [(ck, cl, [(ik, il) for ik, il in kids]) for ck, cl, kids in UPGRADE_TREE]
        w = MultiCheckTree(tree, 'Choose upgrade types', 'All types')
        w.setValue(str(cfg.get(key, '') or ''))
        w.valueChanged.connect(lambda v, k=key: self._ctl_changed(k, v))
        self.controls[key] = w
        return _FormRow(label, w), 1

    # ================================================== TAB 3: village & builders
    def _tab_village(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(1)
        sub = QTabWidget()
        sub.setStyleSheet('QTabBar::tab { padding: 3px 6px; font-size: 11px; }')
        sub.addTab(self._village_sub_collect(), t('Collecting'))
        sub.addTab(self._village_sub_upgrades(), t('Upgrades'))
        sub.addTab(self._village_sub_builder(), t('Builder Base'))
        sub.addTab(self._village_sub_helpers(), t('Helpers & Super Troops'))
        lay.addWidget(sub)
        return page

    def _village_sub_collect(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Collecting')
        row = 0
        self._add_row(g1, row, *self._ctl_check('COLLECT_RESOURCES', 'Collect resources', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('COLLECT_LOOT_CART', 'Loot cart too', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('CLAIM_EVENT_REWARDS', 'Event rewards', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('REMOVE_OBSTACLES', 'Remove obstacles', cfg))
        lay.addStretch(1)
        return page

    def _village_sub_upgrades(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(1)
        sub = QTabWidget()
        sub.setStyleSheet('QTabBar::tab { padding: 3px 6px; font-size: 11px; }')
        sub.addTab(self._upg_sub_building_hero(), 'Building && Hero')
        sub.addTab(self._upg_sub_army(), 'Army Upgrades')
        sub.addTab(self._upg_sub_equipment(), 'Hero Equipment')
        sub.addTab(self._upg_sub_pet(), 'Pet')
        lay.addWidget(sub)
        return page

    def _upg_sub_building_hero(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        cfg = self.store.load()

        g = self._group(lay, 'Building && Hero')
        row = 0
        self._add_row(g, row, *self._ctl_check('AUTO_UPGRADE_BUILDINGS', 'Upgrade buildings and heroes', cfg)); row += 1
        self._add_row(g, row, *self._ctl_spin('AUTO_UPGRADE_KEEP_BUILDERS', 'Keep builders free', cfg)); row += 1
        self._add_row(g, row, *self._ctl_check('UPGRADE_WALLS', 'Upgrade walls', cfg)); row += 1
        self._add_row(g, row, *self._ctl_spin('WALL_START_FILL_PERCENT', 'Start walls at storage %', cfg)); row += 1
        self._add_row(g, row, *self._ctl_spin('WALL_STOP_FILL_PERCENT', 'Stop walls at storage %', cfg)); row += 1
        self._deps.append(('UPGRADE_WALLS', ['WALL_START_FILL_PERCENT', 'WALL_STOP_FILL_PERCENT']))

        from village.upgrades import UPGRADE_TREE
        type_tabs = QTabWidget()
        type_tabs.setStyleSheet('QTabBar::tab { padding: 3px 6px; font-size: 11px; }')
        type_tabs.setToolTip(t('For a restricted selection, capture building names in Debug → Upgrade templates.'))

        for cat_key, cat_label, kids in UPGRADE_TREE:
            type_tabs.addTab(self._build_tree_cat_page(cat_key, cat_label, kids), cat_label)

        self.controls['AUTO_UPGRADE_TYPES'] = type_tabs
        self._deps.append(('AUTO_UPGRADE_BUILDINGS', ['AUTO_UPGRADE_KEEP_BUILDERS', 'AUTO_UPGRADE_TYPES']))
        self._apply_dependencies(cfg)

        lay.addWidget(type_tabs, 1)
        self._sync_type_cbs_from_cfg(cfg)
        return page

    def _build_tree_cat_page(self, cat_key, cat_label, kids):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)

        all_cb = QCheckBox(f'All {cat_label}')
        all_cb.setStyleSheet('font-weight: bold;')
        lay.addWidget(all_cb)

        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(2)

        kid_cbs = []
        for i, (k_key, k_label) in enumerate(kids):
            cb = QCheckBox(k_label)
            self._type_cbs[k_key] = cb
            kid_cbs.append((k_key, cb))
            grid.addWidget(cb, i // 2, i % 2)
            cb.toggled.connect(self._on_type_changed)

        lay.addWidget(grid_w)
        lay.addStretch(1)

        def _on_all_toggled(checked):
            for _k, c in kid_cbs:
                c.blockSignals(True)
                c.setChecked(checked)
                c.blockSignals(False)
            self._on_type_changed()

        all_cb.toggled.connect(_on_all_toggled)
        self._type_cat_cbs[cat_key] = (all_cb, kid_cbs)
        return page

    def _sync_type_cbs_from_cfg(self, cfg):
        from village.upgrades import UPGRADE_TREE
        raw = str(cfg.get('AUTO_UPGRADE_TYPES', '') or '').strip().lower()
        if not raw:
            picked = set(self._type_cbs.keys())
        else:
            p_raw = {x.strip() for x in raw.split(',') if x.strip()}
            picked = set()
            for cat_key, _cl, kids in UPGRADE_TREE:
                if cat_key in p_raw:
                    picked.update(k for k, _l in kids)
                else:
                    for k, _l in kids:
                        if k in p_raw:
                            picked.add(k)

        for k, cb in self._type_cbs.items():
            cb.blockSignals(True)
            cb.setChecked(k in picked)
            cb.blockSignals(False)

        for cat_key, (all_cb, kid_cbs) in self._type_cat_cbs.items():
            all_checked = (all(cb.isChecked() for _k, cb in kid_cbs) if kid_cbs
                           else not raw or cat_key in p_raw)
            all_cb.blockSignals(True)
            all_cb.setChecked(all_checked)
            all_cb.blockSignals(False)

    def _on_type_changed(self):
        checked = [k for k, cb in self._type_cbs.items() if cb.isChecked()]
        for cat_key, (all_cb, kid_cbs) in self._type_cat_cbs.items():
            if not kid_cbs:
                if all_cb.isChecked():
                    checked.append(cat_key)
                continue
            all_checked = all(cb.isChecked() for _k, cb in kid_cbs)
            all_cb.blockSignals(True)
            all_cb.setChecked(all_checked)
            all_cb.blockSignals(False)
            if cat_key == 'other' and all_checked:
                checked.append(cat_key)

        all_checked = (all(cb.isChecked() for cb in self._type_cbs.values())
                       and all(cb.isChecked() for cb, kids in self._type_cat_cbs.values() if not kids))
        new_val = '' if all_checked else ', '.join(sorted(checked)) or 'none'
        self._ctl_changed('AUTO_UPGRADE_TYPES', new_val)

    def _upg_sub_army(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g = self._group(lay, 'Army Upgrades')
        row = 0
        self._add_row(g, row, *self._ctl_check('AUTO_UPGRADE_LAB', 'Laboratory research', cfg))
        lay.addStretch(1)
        return page

    def _upg_sub_equipment(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g = self._group(lay, 'Hero Equipment')
        row = 0
        self._add_row(g, row, *self._ctl_check('AUTO_UPGRADE_EQUIPMENT', 'Hero equipment upgrades', cfg))
        lay.addStretch(1)
        return page

    def _upg_sub_pet(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g = self._group(lay, 'Pet')
        row = 0
        self._add_row(g, row, *self._ctl_check('AUTO_UPGRADE_PETS', 'Pet House upgrades', cfg))
        lay.addStretch(1)
        return page

    def _village_sub_builder(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Builder Base battles')
        row = 0
        self._add_row(g1, row, *self._ctl_check('BB_ATTACKS_ENABLED', 'BB battles', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('BB_ATTACKS_PER_VISIT', 'Battles/visit', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('BB_INTERVAL_MINUTES', 'Visit every (min)', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('BB_ONLY', 'BB only', cfg))

        g2 = self._group(lay, 'Builder Base upgrades')
        row = 0
        self._add_row(g2, row, *self._ctl_check('BB_AUTO_UPGRADE', 'BB buildings', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('BB_AUTO_LAB', 'Star lab', cfg))
        self._deps.append(('BB_ATTACKS_ENABLED', ['BB_ATTACKS_PER_VISIT', 'BB_INTERVAL_MINUTES']))
        self._apply_dependencies(cfg)
        return page

    def _village_sub_helpers(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Helper Hut')
        row = 0
        self._add_row(g1, row, *self._ctl_check('HELPER_HUT_ENABLED', 'Use helpers', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('HELPER_APPRENTICE', 'Builder apprentice', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('HELPER_LAB_ASSISTANT', 'Lab assistant', cfg))

        g2 = self._group(lay, 'Super Troops')
        row = 0
        self._add_row(g2, row, *self._ctl_check('SUPER_TROOP_ENABLED', 'Keep boosted', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_text('SUPER_TROOPS', 'Troops', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SUPER_TROOP_USE_POTION', 'Potions first', cfg))
        self._deps.append(('HELPER_HUT_ENABLED', ['HELPER_APPRENTICE', 'HELPER_LAB_ASSISTANT']))
        self._deps.append(('SUPER_TROOP_ENABLED', ['SUPER_TROOPS', 'SUPER_TROOP_USE_POTION']))
        self._apply_dependencies(cfg)
        return page

    # ================================================== TAB 4: clan & schedule
    def _tab_clan(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(1)
        sub = QTabWidget()
        sub.addTab(self._clan_sub_clan(), t('Clan'))
        sub.addTab(self._clan_sub_schedule(), t('Schedule & stops'))
        lay.addWidget(sub)
        return page

    def _clan_sub_clan(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Donations')
        row = 0
        self._add_row(g1, row, *self._ctl_check('REQUEST_DONATIONS', 'Request troops', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('DONATE_ENABLED', 'Donate', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('DONATE_REQUESTED', 'Give what is asked', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('DONATE_TROOPS', 'Donate list', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('DONATE_ONLY', 'Donation-only mode', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('DONATE_ONLY_POLL_SECONDS', 'Poll every (s)', cfg))
        self._deps.append(('DONATE_ENABLED', ['DONATE_REQUESTED', 'DONATE_TROOPS']))
        self._deps.append(('DONATE_ONLY', ['DONATE_ONLY_POLL_SECONDS']))

        g2 = self._group(lay, 'Games & capital')
        row = 0
        self._add_row(g2, row, *self._ctl_check('CLAN_GAMES', 'Clan games', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('CG_TROOP_CHALLENGES', 'Super challenges', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('CAPITAL_RAIDS_ENABLED', 'Capital raids', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('CAPITAL_MAX_RAIDS', 'Raids/visit', cfg))
        self._deps.append(('CLAN_GAMES', ['CG_TROOP_CHALLENGES']))
        self._deps.append(('CAPITAL_RAIDS_ENABLED', ['CAPITAL_MAX_RAIDS']))

        # ---- Clan Games challenge picker (checkbox grid like upgrades) ----
        from cg_tree_gen import CG_CHALLENGE_TREE
        cg_tabs = QTabWidget()
        cg_tabs.setStyleSheet('QTabBar::tab { padding: 3px 6px; font-size: 11px; }')
        self._cg_cbs = {}
        self._cg_cat_cbs = {}
        for cat_key, cat_label, kids in CG_CHALLENGE_TREE:
            cg_tabs.addTab(self._build_cg_cat_page(cat_key, cat_label, kids, cfg), cat_label)
        self.controls['CG_SELECTED_CHALLENGES'] = cg_tabs
        self._deps.append(('CLAN_GAMES', ['CG_SELECTED_CHALLENGES']))
        lay.addWidget(cg_tabs, 1)
        self._sync_cg_cbs_from_cfg(cfg)
        self._apply_dependencies(cfg)
        return page

    def _build_cg_cat_page(self, cat_key, cat_label, kids, cfg):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)

        all_cb = QCheckBox(f'All {cat_label}')
        all_cb.setStyleSheet('font-weight: bold;')
        lay.addWidget(all_cb)

        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(2)

        kid_cbs = []
        for i, (k_key, k_label) in enumerate(kids):
            cb = QCheckBox(k_label)
            self._cg_cbs[k_key] = cb
            kid_cbs.append((k_key, cb))
            grid.addWidget(cb, i // 2, i % 2)
            cb.toggled.connect(self._on_cg_changed)

        lay.addWidget(grid_w)
        lay.addStretch(1)

        def _on_all_toggled(checked):
            for _k, c in kid_cbs:
                c.blockSignals(True)
                c.setChecked(checked)
                c.blockSignals(False)
            self._on_cg_changed()

        all_cb.toggled.connect(_on_all_toggled)
        self._cg_cat_cbs[cat_key] = (all_cb, kid_cbs)
        return page

    def _sync_cg_cbs_from_cfg(self, cfg):
        from cg_tree_gen import CG_CHALLENGE_TREE
        raw = str(cfg.get('CG_SELECTED_CHALLENGES', '') or '').strip().lower()
        if not raw:
            picked = set(self._cg_cbs.keys())
        else:
            p_raw = {x.strip() for x in raw.split(',') if x.strip()}
            picked = set()
            for cat_key, _cl, kids in CG_CHALLENGE_TREE:
                if cat_key in p_raw:
                    picked.update(k for k, _l in kids)
                else:
                    for k, _l in kids:
                        if k in p_raw:
                            picked.add(k)
        for k, cb in self._cg_cbs.items():
            cb.blockSignals(True)
            cb.setChecked(k in picked)
            cb.blockSignals(False)
        for cat_key, (all_cb, kid_cbs) in self._cg_cat_cbs.items():
            all_checked = all(cb.isChecked() for _k, cb in kid_cbs)
            all_cb.blockSignals(True)
            all_cb.setChecked(all_checked)
            all_cb.blockSignals(False)

    def _on_cg_changed(self):
        checked = [k for k, cb in self._cg_cbs.items() if cb.isChecked()]
        for cat_key, (all_cb, kid_cbs) in self._cg_cat_cbs.items():
            all_checked = all(cb.isChecked() for _k, cb in kid_cbs)
            all_cb.blockSignals(True)
            all_cb.setChecked(all_checked)
            all_cb.blockSignals(False)
        new_val = '' if len(checked) == len(self._cg_cbs) else ', '.join(sorted(checked))
        self._ctl_changed('CG_SELECTED_CHALLENGES', new_val)

    def _clan_sub_schedule(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Play hours')
        row = 0
        self._add_row(g1, row, *self._ctl_check('SCHED_ACTIVE_HOURS_ENABLED', 'Only these hours', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SCHED_START_HOUR', 'Start hour', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SCHED_END_HOUR', 'End hour', cfg))
        self._deps.append(('SCHED_ACTIVE_HOURS_ENABLED', ['SCHED_START_HOUR', 'SCHED_END_HOUR']))

        g3 = self._group(lay, 'Stop automatically')
        row = 0
        self._add_row(g3, row, *self._ctl_check('END_CONDITIONS_ENABLED', 'Enabled', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_AFTER_ATTACKS', 'Attacks', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_AFTER_HOURS', 'Hours', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_AFTER_GOLD', 'Gold', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_AFTER_ELIXIR', 'Elixir', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('END_AFTER_DARK', 'Dark elixir', cfg))
        self._deps.append(('END_CONDITIONS_ENABLED', ['END_AFTER_ATTACKS', 'END_AFTER_HOURS',
                                                     'END_AFTER_GOLD', 'END_AFTER_ELIXIR', 'END_AFTER_DARK']))
        self._apply_dependencies(cfg)
        lay.addStretch(1)
        return page

    # ================================================== TAB 5: statistics
    def _tab_stats(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(1)

        g1 = self._group(lay, 'Session')
        self.stat_labels = {}
        rows = (('runtime', 'Run time'), ('attacks', 'Attacks'), ('walls', 'Walls upgraded'),
                ('gold', 'Gold gained'), ('elixir', 'Elixir gained'), ('dark', 'Dark elixir gained'))
        for r, (k, label) in enumerate(rows):
            lbl = QLabel(t(label))
            val = QLabel('0')
            val.setStyleSheet('font-family: Consolas, monospace; font-weight: 700;')
            val.setAlignment(Qt.AlignRight)
            self.stat_labels[k] = val
            g1.addWidget(lbl, r, 0)
            g1.addWidget(val, r, 1)

        g2 = self._group(lay, 'Farm per hour')
        for r, (k, label) in enumerate((('gold_hr', 'Gold'), ('elixir_hr', 'Elixir'), ('dark_hr', 'Dark elixir'))):
            lbl = QLabel(t(label))
            val = QLabel('0')
            val.setStyleSheet('font-family: Consolas, monospace; font-weight: 700;')
            val.setAlignment(Qt.AlignRight)
            self.stat_labels[k] = val
            g2.addWidget(lbl, r, 0)
            g2.addWidget(val, r, 1)

        g3 = self._group(lay, 'Stars')
        for r, n in enumerate(range(4)):
            lbl = QLabel('★' * n or '☆')
            val = QLabel('0')
            val.setStyleSheet('font-family: Consolas, monospace; font-weight: 700;')
            val.setAlignment(Qt.AlignRight)
            self.stat_labels[f'stars_{n}'] = val
            g3.addWidget(lbl, r, 0)
            g3.addWidget(val, r, 1)
        lay.addStretch(1)
        return page

    # ================================================== TAB: smart
    def _tab_smart(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(1)
        sub = QTabWidget()
        sub.addTab(self._smart_sub_auto(), t('Auto & Updates'))
        sub.addTab(self._smart_sub_attacks(), t('Smart Attacks'))
        sub.addTab(self._smart_sub_remote(), t('Remote & Web'))
        lay.addWidget(sub)
        return page

    def _smart_sub_auto(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Game updates')
        row = 0
        self._add_row(g1, row, *self._ctl_check('SMART_SELF_HEAL', 'Self-healing buttons', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_CANARY', 'Canary update check', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_RESCUE', 'Safe rescue home', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('SMART_GOAL', 'Smart goal', cfg))

        g2 = self._group(lay, 'Economy')
        row = 0
        self._add_row(g2, row, *self._ctl_check('SMART_ECON_NEXT', 'Econ Next (skip base)', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('SMART_ECON_DARK_WEIGHT', 'Dark weight', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('SMART_ECON_MAX_SKIPS', 'Max skips', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SMART_ECON_IDLE_WHEN_FULL', 'Idle when full', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('SMART_ECON_IDLE_MINUTES', 'Idle time (min)', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SMART_LEDGER', 'Ledger audit', cfg))
        self._deps.append(('SMART_ECON_NEXT', ['SMART_ECON_DARK_WEIGHT', 'SMART_ECON_MAX_SKIPS']))
        self._deps.append(('SMART_ECON_IDLE_WHEN_FULL', ['SMART_ECON_IDLE_MINUTES']))

        g3 = self._group(lay, 'Upgrade planner')
        row = 0
        self._add_row(g3, row, *self._ctl_check('SMART_NEVER_IDLE', 'Fast upgrade check', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_combo('SMART_UPGRADE_ORDER', 'Upgrade order', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_check('SMART_WAR_AWARE_HEROES', 'War-aware heroes', cfg))
        self._apply_dependencies(cfg)
        lay.addStretch(1)
        return page

    def _smart_sub_attacks(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Smarter attacks')
        row = 0
        self._add_row(g1, row, *self._ctl_check('SMART_SPEND_AWARE', 'Spends aware', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SMART_FULL_MIN_OTHER', 'Min other (k)', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SMART_FULL_MIN_DARK', 'Min dark', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_LEARN_SKIP', 'Learn skip TH', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_LEARN_LOG', 'Learn log', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SMART_LEARN_MIN_SAMPLES', 'Min samples', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SMART_LEARN_MIN_STARS', 'Min stars', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_combo('SMART_BASE_READER', 'Dragon path', cfg))
        self._deps.append(('SMART_SPEND_AWARE', ['SMART_FULL_MIN_OTHER', 'SMART_FULL_MIN_DARK']))
        self._deps.append(('SMART_LEARN_SKIP', ['SMART_LEARN_MIN_SAMPLES', 'SMART_LEARN_MIN_STARS']))
        self._apply_dependencies(cfg)
        lay.addStretch(1)
        return page

    def _smart_sub_remote(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Phone remote')
        row = 0
        self._add_row(g1, row, *self._ctl_check('SMART_TELEGRAM_ENABLED', 'Telegram remote', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('SMART_TELEGRAM_TOKEN', 'Bot token', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('SMART_TELEGRAM_CHAT_ID', 'Chat ID', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_TELEGRAM_NOTIFY_ATTACKS', 'Notify attacks', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_TELEGRAM_DAILY_SUMMARY', 'Daily summary', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_spin('SMART_TELEGRAM_SUMMARY_HOUR', 'Summary hour', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('SMART_DISCORD_WEBHOOK', 'Discord webhook', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_check('SMART_DISCORD_NOTIFY_ATTACKS', 'Notify Discord', cfg))
        self._deps.append(('SMART_TELEGRAM_ENABLED', ['SMART_TELEGRAM_TOKEN', 'SMART_TELEGRAM_CHAT_ID',
                                                      'SMART_TELEGRAM_NOTIFY_ATTACKS', 'SMART_TELEGRAM_DAILY_SUMMARY',
                                                      'SMART_TELEGRAM_SUMMARY_HOUR']))

        g2 = self._group(lay, 'Web dashboard & Farm')
        row = 0
        self._add_row(g2, row, *self._ctl_check('SMART_REPLAY', 'Session replay', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SMART_WEB_ENABLED', 'Web dashboard', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_spin('SMART_WEB_PORT', 'Web port', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SMART_WEB_LAN', 'LAN reachable', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_text('SMART_WEB_PASSWORD', 'Web password', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_text('SMART_FARM_INSTANCES', 'Farm instances', cfg)); row += 1
        self._add_row(g2, row, *self._ctl_check('SMART_FARM_HEADLESS', 'Headless farm', cfg))
        self._deps.append(('SMART_WEB_ENABLED', ['SMART_WEB_PORT', 'SMART_WEB_LAN', 'SMART_WEB_PASSWORD']))
        self._apply_dependencies(cfg)
        lay.addStretch(1)
        return page

    # ================================================== TAB 6: system
    def _tab_system(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea { border: none; background: transparent; }')

        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        cfg = self.store.load()

        g1 = self._group(lay, 'Emulator')
        row = 0
        self._add_row(g1, row, *self._emulator_combo(cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('EMULATOR_IP', 'ADB address', cfg)); row += 1
        self._add_row(g1, row, *self._ctl_text('EMULATOR_PORT', 'ADB port', cfg)); row += 1
        self.display_picker = devices.display_picker(self.store)
        self._add_row(g1, row, _FormRow(t('Display mode'), self.display_picker), 1); row += 1
        self.display_picker.setToolTip(t('Automatic modes apply when you press Start or Test connection.'))
        btns = QHBoxLayout()
        self.btn_find_emulator = QPushButton(t('Find emulators'))
        self.btn_find_emulator.clicked.connect(self._find_devices)
        self.btn_test_emulator = QPushButton(t('Test connection'))
        self.btn_test_emulator.clicked.connect(self._test_connection)
        btns.addWidget(self.btn_find_emulator)
        btns.addWidget(self.btn_test_emulator)
        g1.addLayout(btns, row, 0, 1, 2)
        self.emu_result = QLabel('')
        self.emu_result.setStyleSheet('color: #6E77A3;')
        self.emu_result.setWordWrap(True)
        g1.addWidget(self.emu_result, row + 1, 0, 1, 2)

        g2 = self._group(lay, 'Language')
        lang = QComboBox()
        for value, name in i18n.available():
            lang.addItem(name, value)
        lang.setCurrentIndex(max(0, lang.findData(i18n.get_lang())))
        # activated (not currentIndexChanged): only a real user click switches the language,
        # never a programmatic index change.
        lang.activated.connect(
            lambda idx, c=lang: self._lang_picked(c.itemData(idx)))
        g2.addWidget(lang, 0, 0)

        g3 = self._group(lay, 'Accounts')
        row = 0
        self._add_row(g3, row, *self._ctl_check('MULTI_VILLAGE_ENABLED', 'Switch accounts', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_combo('START_PROFILE', 'Start with', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('VILLAGE_COUNT', 'Accounts', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_spin('VILLAGE_SWITCH_MINUTES', 'Switch every (min)', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_check('SWITCH_ON_LOOT_FULL', 'When loot full', cfg)); row += 1
        self._add_row(g3, row, *self._ctl_check('SWITCH_ON_BUILDERS_BUSY', 'When builders busy', cfg))

        g4 = self._group(lay, 'Shared_prefs (Push / Pull)')
        row = 0
        self.sp_combo = QComboBox()
        self.sp_combo.setEditable(True)
        self.sp_combo.setPlaceholderText(t('Account name (e.g. acc1)'))
        g4.addWidget(QLabel(t('Profile name:')), row, 0)
        g4.addWidget(self.sp_combo, row, 1)
        row += 1

        sp_btns = QHBoxLayout()
        sp_pull = QPushButton('⬇ ' + t('Pull (Save acc)'))
        sp_pull.clicked.connect(self._sp_pull)
        sp_push = QPushButton('⬆ ' + t('Push (Load acc)'))
        sp_push.clicked.connect(self._sp_push)
        sp_check = QPushButton('⚡ ' + t('Check root'))
        sp_check.clicked.connect(self._refresh_sp_profiles)
        for b in (sp_pull, sp_push, sp_check):
            b.setMinimumHeight(24)
            sp_btns.addWidget(b)
        g4.addLayout(sp_btns, row, 0, 1, 2)
        row += 1

        self.sp_status = QLabel(t('Ready'))
        self.sp_status.setStyleSheet('color: #6E77A3; font-size: 11px;')
        g4.addWidget(self.sp_status, row, 0, 1, 2)

        g5 = self._group(lay, 'Random breaks')
        row = 0
        self._add_row(g5, row, *self._ctl_check('SCHED_BREAKS_ENABLED', 'Take breaks', cfg)); row += 1
        self._add_row(g5, row, *self._ctl_spin('SCHED_BREAK_EVERY_MIN', 'Play at least', cfg)); row += 1
        self._add_row(g5, row, *self._ctl_spin('SCHED_BREAK_EVERY_MAX', 'Play at most', cfg)); row += 1
        self._add_row(g5, row, *self._ctl_spin('SCHED_BREAK_LENGTH_MIN', 'Shortest break', cfg)); row += 1
        self._add_row(g5, row, *self._ctl_spin('SCHED_BREAK_LENGTH_MAX', 'Longest break', cfg)); row += 1
        self._add_row(g5, row, *self._ctl_spin('DEVICE_CONFLICT_WAIT_MINUTES', 'Phone clash wait (min)', cfg))

        self._deps.append(('MULTI_VILLAGE_ENABLED', ['START_PROFILE', 'VILLAGE_COUNT',
                                                     'VILLAGE_SWITCH_MINUTES', 'SWITCH_ON_LOOT_FULL',
                                                     'SWITCH_ON_BUILDERS_BUSY']))
        self._deps.append(('SCHED_BREAKS_ENABLED', ['SCHED_BREAK_EVERY_MIN', 'SCHED_BREAK_EVERY_MAX',
                                                    'SCHED_BREAK_LENGTH_MIN', 'SCHED_BREAK_LENGTH_MAX',
                                                    'DEVICE_CONFLICT_WAIT_MINUTES']))
        self._apply_dependencies(cfg)
        QTimer.singleShot(600, self._refresh_sp_profiles)
        lay.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def _sp_pull(self):
        name = self.sp_combo.currentText().strip() or 'account_1'
        self.sp_status.setText(t('Pulling current account...'))

        def work():
            from profiles.shared_prefs import SharedPrefsManager
            sp = SharedPrefsManager()
            sp.pull_profile(name)
            return t('Saved account: {}').format(name)

        def done(res):
            self.sp_status.setText(str(res))
            self._refresh_sp_profiles()
        self._run_in_thread(work, done)

    def _sp_push(self):
        name = self.sp_combo.currentText().strip()
        if not name:
            self.sp_status.setText(t('Please select an account first.'))
            return
        self.sp_status.setText(t('Pushing account into game...'))

        def work():
            from profiles.shared_prefs import SharedPrefsManager
            sp = SharedPrefsManager()
            sp.push_profile(name)
            return t('Loaded account: {}').format(name)

        def done(res):
            self.sp_status.setText(str(res))
        self._run_in_thread(work, done)

    def _refresh_sp_profiles(self):
        try:
            from profiles.shared_prefs import SharedPrefsManager
            sp = SharedPrefsManager()
            saved = sp.list_saved_profiles()
            cur = self.sp_combo.currentText()
            self.sp_combo.clear()
            for s in saved:
                self.sp_combo.addItem(s)
            if cur:
                self.sp_combo.setEditText(cur)

            def work():
                return sp.root_label()

            def done(lbl):
                self.sp_status.setText(f"{lbl} • {len(saved)} acc")

            self._run_in_thread(work, done)
        except Exception as exc:
            self.sp_status.setText(str(exc))

    def _emulator_combo(self, cfg):
        from emulator import startup
        combo = QComboBox()
        for k in startup.get_supported_emulators():
            combo.addItem(t(startup.get_emulator_display_name(k)), k)
        cur = str(cfg.get('EMULATOR_SELECTION') or 'bluestacks').lower()
        i = combo.findData(cur)
        if i >= 0:
            combo.setCurrentIndex(i)

        def picked(idx, c=combo):
            if self.running:
                return
            _k, _ip, port = self.store.set_emulator(c.itemData(idx), reset_port=True)
            self.controls['EMULATOR_PORT'].setText(str(port))
            devices.refresh_display_picker(self.display_picker, self.store)
        combo.currentIndexChanged.connect(picked)
        self.controls['EMULATOR_SELECTION'] = combo
        return _FormRow(t('Emulator'), combo), 1

    def _find_devices(self):
        self.emu_result.setText(t('Looking for running emulators…'))

        def work():
            from emulator import adb
            from emulator import startup
            startup.start_adb()
            return devices.scan(adb._require_adb_path())

        def done(result):
            if self.running or not self.btn_test_emulator.isEnabled():
                return
            if isinstance(result, Exception) or not result:
                self.emu_result.setText(t('No running emulator found. Start your emulator '
                                          '(with ADB enabled) and try again.'))
                return
            serial, guess = result[0]
            key, host, port = devices.preset_for(serial)
            if key and port:
                self.store.set_emulator(key, reset_port=False)
                combo = self.controls['EMULATOR_SELECTION']
                old = combo.blockSignals(True)
                combo.setCurrentIndex(combo.findData(key))
                combo.blockSignals(old)
            if host:
                self.controls['EMULATOR_IP'].setText(host)
                self.store.set('EMULATOR_IP', host)
            if port:
                self.controls['EMULATOR_PORT'].setText(port)
                self.store.set('EMULATOR_PORT', port)
            devices.refresh_display_picker(self.display_picker, self.store)
            self.emu_result.setText(t('Using {}. Press "Test connection" to check it.').format(serial))
        self._run_in_thread(work, done)

    def _test_connection(self):
        if self.running or not self.btn_test_emulator.isEnabled():
            return
        self.store.apply_emulator()
        endpoint, mode = self.store.emulator_display()
        self.btn_test_emulator.setEnabled(False)
        self.btn_find_emulator.setEnabled(False)
        self.btn_start.setEnabled(False)
        self.emu_result.setText(t('Testing… (this can take a few seconds)'))

        def work():
            from emulator import adb
            from emulator import startup
            startup.start_adb()
            if mode:
                return devices.test_managed_display(endpoint, mode)
            adb.connect_emulator()
            size = adb.check_screen_size()
            installed = 'package:com.supercell.clashofclans' in adb.adb_target(
                ['shell', 'pm', 'list', 'packages', 'com.supercell.clashofclans'])
            parts = []
            if size:
                w, h = size
                ok = fp.is_native((w, h))
                parts.append(f'{w}x{h}:' + (t('✓ correct.') if ok else t('✗ set the emulator to 860 × 732 (160 DPI).')))
            parts.append(t('Clash of Clans: ') + (t('✓ installed') if installed else t('✗ not installed.')))
            return ' '.join(parts)

        def done(result):
            self.btn_test_emulator.setEnabled(True)
            self.btn_find_emulator.setEnabled(True)
            self.btn_start.setEnabled(True)
            self.emu_result.setText(str(result))
        self._run_in_thread(work, done)

    def _lang_picked(self, lang):
        if lang == i18n.get_lang() or self.running:
            return
        self.store.save_ui_prefs(lang=lang)
        self.restart_requested = True
        self.close()

    # ================================================== persistent bottom deck
    def _build_deck(self):
        deck = QHBoxLayout()
        deck.setSpacing(2)

        left = QGroupBox(t('Bot control'))
        left.setFixedWidth(172)
        llay = QVBoxLayout(left)
        llay.setContentsMargins(4, 2, 4, 2)
        llay.setSpacing(1)
        self.form_status = QLabel('● ' + t('Idle'))
        self.form_status.setStyleSheet('color: #B8860B; font-weight: 700;')
        llay.addWidget(self.form_status)
        row1 = QHBoxLayout()
        self.btn_start = QPushButton('► ' + t('Start'))
        self.btn_start.setStyleSheet(
            'QPushButton { background: #2E7D32; color: white; font-weight: bold; border-radius: 3px; }'
            'QPushButton:hover { background: #388E3C; }'
            'QPushButton:disabled { background: #C8E6C9; color: #81C784; }')
        self.btn_start.clicked.connect(self.start_bot)
        self.btn_resume = QPushButton('▶ ' + t('Resume'))
        self.btn_resume.clicked.connect(self.toggle_pause)
        for b in (self.btn_start, self.btn_resume):
            b.setMinimumHeight(26)
            row1.addWidget(b)
        llay.addLayout(row1)
        row2 = QHBoxLayout()
        self.btn_stop = QPushButton('■ ' + t('Stop'))
        self.btn_stop.setStyleSheet(
            'QPushButton { background: #C62828; color: white; font-weight: bold; border-radius: 3px; }'
            'QPushButton:hover { background: #D32F2F; }'
            'QPushButton:disabled { background: #FFCDD2; color: #E57373; }')
        self.btn_stop.clicked.connect(self.stop_bot)
        self.btn_shot = QPushButton(t('ADB screenshot'))
        self.btn_shot.clicked.connect(self._adb_screenshot)
        for b in (self.btn_stop, self.btn_shot):
            b.setMinimumHeight(26)
            row2.addWidget(b)
        llay.addLayout(row2)
        self.lock_check = QCheckBox(t('Lock settings while running'))
        self.lock_check.setChecked(bool(self.prefs.get('form_lock', True)))
        self.lock_check.toggled.connect(
            lambda on: self.store.save_ui_prefs(form_lock=bool(on)))
        llay.addWidget(self.lock_check)
        deck.addWidget(left, 0)

        right = QGroupBox(t('Session stats & quick switches'))
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(4, 2, 4, 2)
        rlay.setSpacing(1)
        run_lbl = t('Run')
        att_lbl = 'Trận' if i18n.get_lang() == 'vi' else t('Attacks')
        wall_lbl = t('Walls')
        g_lbl = 'Vàng' if i18n.get_lang() == 'vi' else t('Gold')
        e_lbl = 'Dầu' if i18n.get_lang() == 'vi' else t('Elixir')
        d_lbl = 'DE'
        self.stat_line1 = QLabel(f"{run_lbl}: --:--:-- | {att_lbl}: 0 | {wall_lbl}: 0")
        self.stat_line2 = QLabel(f"{g_lbl}: 0 | {e_lbl}: 0 | {d_lbl}: 0")
        for lbl in (self.stat_line1, self.stat_line2):
            lbl.setStyleSheet('font-family: Consolas, monospace; font-size: 11px;')
            rlay.addWidget(lbl)
        grid = QGridLayout()
        grid.setSpacing(1)
        self.quick = {}
        quick_titles = {
            'LOOTMAX_ENABLED': t('Loot 50%'),
            'COLLECT_RESOURCES': t('Collect resources'),
            'XP_FARMING': t('Farm XP: hit every base'),
            'SCHED_BREAKS_ENABLED': t('Take breaks'),
        }
        for i, key in enumerate(('LOOTMAX_ENABLED', 'COLLECT_RESOURCES',
                                'XP_FARMING', 'SCHED_BREAKS_ENABLED')):
            cb = QCheckBox(quick_titles.get(key, schema.title(key)))
            cfg = self.store.load()
            cb.setChecked(bool(cfg.get(key)))
            cb.toggled.connect(lambda on, k=key: self._quick_changed(k, on))
            self.quick[key] = cb
            grid.addWidget(cb, i // 2, i % 2)
        rlay.addLayout(grid)
        deck.addWidget(right, 1)
        return deck

    def _build_profile_bar(self):
        bar = QHBoxLayout()
        bar.setContentsMargins(4, 2, 4, 2)
        bar.setSpacing(6)

        lbl = QLabel(t('Editing profile:'))
        lbl.setStyleSheet('font-weight: bold; font-size: 11px;')
        bar.addWidget(lbl)

        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(160)
        self.profile_combo.addItem(t('Global / Common'), None)
        for p in self._enabled_profiles():
            self.profile_combo.addItem(p, p)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_picked)
        bar.addWidget(self.profile_combo)

        self.btn_save_config = QPushButton('💾 ' + t('Save config'))
        self.btn_save_config.setStyleSheet(
            'QPushButton { background: #0D6EFD; color: white; font-weight: bold; padding: 3px 10px; border-radius: 3px; }'
            'QPushButton:hover { background: #0B5ED7; }'
            'QPushButton:disabled { background: #B0D4FF; color: #E0EDFF; }'
        )
        self.btn_save_config.clicked.connect(self.save_current_config)
        bar.addWidget(self.btn_save_config)

        self.btn_save_all = QPushButton('📋 ' + t('Apply to all accs'))
        self.btn_save_all.setStyleSheet(
            'QPushButton { background: #4B5563; color: white; font-weight: bold; padding: 3px 8px; border-radius: 3px; }'
            'QPushButton:hover { background: #374151; }'
            'QPushButton:disabled { background: #D1D5DB; color: #9CA3AF; }'
        )
        self.btn_save_all.clicked.connect(self.save_to_all_profiles)
        bar.addWidget(self.btn_save_all)

        self.btn_template_tool = QPushButton('✂️ ' + t('Cắt Template 860x732'))
        self.btn_template_tool.setStyleSheet(
            'QPushButton { background: #198754; color: white; font-weight: bold; padding: 3px 8px; border-radius: 3px; }'
            'QPushButton:hover { background: #157347; }'
        )
        self.btn_template_tool.clicked.connect(self._open_template_tool)
        bar.addWidget(self.btn_template_tool)

        bar.addStretch(1)
        return bar

    def _open_template_tool(self):
        from crb.template_tool import TemplateToolDialog
        dlg = TemplateToolDialog(self)
        dlg.exec()

    def _on_profile_picked(self, idx):
        if self.running:
            return
        p = self.profile_combo.itemData(idx)
        self.store.profile = p
        cfg = self.store.load()
        self.reload_values_from_cfg(cfg)
        self._refresh_status_bar()
        p_name = p if p else t('Global / Common')
        self.status_bar.showMessage(f'Chuyển sang sửa: {p_name}', 3000)

    def reload_values_from_cfg(self, cfg):
        # Temporarily block widget signals to avoid triggers during reload
        for key, w in self.controls.items():
            w.blockSignals(True)
            meta = schema.BY_KEY.get(key, {})
            val = cfg.get(key, meta.get('default'))
            if isinstance(w, QCheckBox):
                w.setChecked(bool(val))
            elif isinstance(w, QSpinBox):
                try:
                    w.setValue(int(val or 0))
                except Exception:
                    pass
            elif isinstance(w, QComboBox):
                i = w.findData(val)
                if i >= 0:
                    w.setCurrentIndex(i)
            elif isinstance(w, QLineEdit):
                w.setText(str(val or ''))
            w.blockSignals(False)

        if hasattr(self, 'quick'):
            for key, cb in self.quick.items():
                cb.blockSignals(True)
                cb.setChecked(bool(cfg.get(key)))
                cb.blockSignals(False)

        if hasattr(self, '_sync_type_cbs_from_cfg'):
            self._sync_type_cbs_from_cfg(cfg)
        if hasattr(self, '_sync_cg_cbs_from_cfg'):
            self._sync_cg_cbs_from_cfg(cfg)

        self._apply_dependencies(cfg)

    def _config_from_controls(self, cfg):
        cfg = cfg.copy()
        for key, w in self.controls.items():
            if isinstance(w, QCheckBox):
                cfg[key] = bool(w.isChecked())
            elif isinstance(w, QSpinBox):
                cfg[key] = int(w.value())
            elif isinstance(w, QComboBox):
                cfg[key] = w.itemData(w.currentIndex())
            elif isinstance(w, QLineEdit):
                cfg[key] = w.text()
        return cfg

    def save_current_config(self):
        p = self.store.profile
        previous = self.store.load()
        cfg = self._config_from_controls(previous)
        self.store.cm.save(cfg, p)
        self._refresh_remote_services(cfg, previous)

        # live update active_config if main is currently running on this profile
        import main
        cur_prof = getattr(main, 'active_profiles', None)
        active_idx = getattr(main, 'current_profile_index', 0)
        bot_cur_name = cur_prof[active_idx] if (cur_prof and active_idx < len(cur_prof)) else None
        if p is None or p == bot_cur_name:
            if hasattr(main, 'active_config') and isinstance(main.active_config, dict):
                main.active_config.update(cfg)
                main.apply_config(main.active_config)
                if hasattr(main, 'GLOBAL_VISION') and main.GLOBAL_VISION:
                    main.GLOBAL_VISION.apply_runtime_config(main.active_config)

        p_name = p if p else t('Global / Common')
        msg = t('Saved config for [{}]').format(p_name)
        self.status_bar.showMessage(msg, 4000)
        print(f'[CFG] {msg}')

    def save_to_all_profiles(self):
        previous = self.store.cm.load()
        cfg = self._config_from_controls(self.store.load())

        self.store.cm.save(cfg, None)
        for p in self._enabled_profiles():
            self.store.cm.save(cfg.copy(), p)
        self._refresh_remote_services(cfg, previous)

        import main
        if hasattr(main, 'active_config') and isinstance(main.active_config, dict):
            main.active_config.update(cfg)
            main.apply_config(main.active_config)

        msg = t('Saved config for all accounts')
        self.status_bar.showMessage(msg, 4000)
        print(f'[CFG] {msg}')

    # ================================================== backend wiring
    def _quick_changed(self, key, on):
        if self.running:
            return
        self.store.set(key, on)

    def start_bot(self):
        if self._stopping or control.BotControl.stop_requested:
            return
        if not self.btn_test_emulator.isEnabled() and not self.worker.isRunning():
            return
        if self.worker.isRunning():
            if self.paused:
                self.toggle_pause()
            return
        self.store.apply_emulator()
        self.user_stop = False
        self.worker.start()
        self._set_running(True)

    def toggle_pause(self):
        if self._stopping or not self.worker.isRunning():
            return
        if control.BotControl.paused:
            self.worker.resume()
        else:
            self.worker.pause()

    def stop_bot(self):
        if not self.worker.isRunning() or self._stopping:
            return
        self._stopping = True
        self.user_stop = True
        self.btn_stop.setEnabled(False)
        self.worker.request_shutdown()
        self._set_status('Stopping')
        threading.Thread(target=self.worker.wait_for_shutdown, name='form-stop', daemon=True).start()

    def _on_shutdown_finished(self):
        self._stopping = False
        self._on_status('Stopped')

    def _adb_screenshot(self):
        def work():
            from emulator import adb
            img = adb.screenshot()
            if img is None:
                return None
            path = resolve_writable_path(
                f"logs/screenshot_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png")
            import cv2
            cv2.imwrite(str(path), img)
            return path

        def done(result):
            self.status_bar.showMessage(
                (t('Saved: {}').format(result) if result else t('Screenshot failed')), 5000)
        self._run_in_thread(work, done)

    def _run_in_thread(self, fn, done):
        holder = {}

        def work():
            try:
                holder['r'] = fn()
            except Exception as exc:
                holder['r'] = exc
        th = threading.Thread(target=work, daemon=True)
        th.start()
        timer = QTimer(self)

        def poll():
            if not th.is_alive():
                timer.stop()
                done(holder.get('r'))
        timer.timeout.connect(poll)
        timer.start(150)

    def _set_running(self, on):
        self.running = on
        self.paused = self.paused and on
        self.btn_start.setEnabled(not on)
        self.btn_resume.setEnabled(on)
        self.btn_stop.setEnabled(on)
        locked = on and bool(self.lock_check.isChecked())
        if hasattr(self, 'profile_combo'):
            self.profile_combo.setEnabled(not on)
        if hasattr(self, 'btn_save_config'):
            self.btn_save_config.setEnabled(not locked)
        if hasattr(self, 'btn_save_all'):
            self.btn_save_all.setEnabled(not locked)
        for cb in self.quick.values():
            cb.setEnabled(not locked)
        for key, w in self.controls.items():
            w.setEnabled(not (on if key.startswith('EMULATOR_') else locked))
        self.display_picker.setEnabled(not on)
        self.btn_find_emulator.setEnabled(not on)
        self.btn_test_emulator.setEnabled(not on)
        if not on:
            self._apply_dependencies(self.store.load())
        self._set_status(on and 'Running' or ('Paused' if self.paused else 'Stopped'))
        self._refresh_status_bar()

    def _set_status(self, state):
        colors = {'Running': '#1F9D55', 'Paused': '#B8860B', 'Stopped': '#8A94A6',
                  'Idle': '#8A94A6', 'Stopping': '#B8860B'}
        self.form_status.setText('● ' + t(state))
        self.form_status.setStyleSheet(
            f'color: {colors.get(state, "#8A94A6")}; font-weight: 700;')

    def _on_status(self, status):
        if self._stopping:
            return
        if status in ('Running', 'Paused'):
            if not self.running:
                self._set_running(True)
            self.paused = status == 'Paused'
            self._set_status(status)
            self.btn_resume.setText('▶ ' + t('Resume' if self.paused else 'Pause'))
        elif status == 'Stopped' and not self.worker.isRunning():
            self._set_running(False)
            if getattr(self, '_close_pending', False):
                self.close()

    def _on_log_line(self, line):
        self._log_lines.append(line)
        if len(self._log_lines) > 20000:
            del self._log_lines[:5000]
        color = LOG_FG
        import re
        m = re.match(r'^\s*(\d{2}:\d{2}:\d{2})\s+\[([A-Z0-9_ ]+)\]', line)
        if m:
            tag = m.group(2).strip()
            c = _TAG_COLORS.get(tag)
            if c:
                self.log_view.append(
                    f'<span style="color:{c};">{_esc(line[:11])}</span>'
                    f'<span style="color:{c};">[{_esc(tag)}]</span>'
                    f'<span style="color:{LOG_FG};">{_esc(line[m.end():])}</span>')
                return
        self.log_view.append(f'<span style="color:{LOG_FG};">{_esc(line)}</span>')
        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _refresh_stats(self):
        import main
        stats = getattr(main, 'GLOBAL_STATS', None) or getattr(self.worker, 'stats', None)
        if not stats:
            return
        try:
            stars = [getattr(stats, f'stars_{n}', 0) for n in range(4)]
            if hasattr(self, 'star_line'):
                self.star_line.setText(
                    f"☆ 0: {stars[0]}   ★ 1: {stars[1]}   ★ 2: {stars[2]}   ★ 3: {stars[3]}")
            g, e = getattr(stats, '_cached_gold_hr', 0), getattr(stats, '_cached_elixir_hr', 0)
            d = getattr(stats, '_cached_dark_hr', 0)
            if hasattr(self, 'rate_line'):
                self.rate_line.setText(
                    f"{t('Gold')}: {g:,} {t(' / hour')} | {t('Elixir')}: {e:,} {t(' / hour')} | "
                    f"{t('Dark elixir')}: {d:,} {t(' / hour')}")

            def _fmt_short(n):
                try:
                    val = int(n or 0)
                except Exception:
                    return str(n)
                if abs(val) >= 1_000_000:
                    return f"{val / 1_000_000:.1f}M"
                if abs(val) >= 1_000:
                    return f"{val / 1_000:.0f}k"
                return f"{val:,}"

            run_lbl = t('Run')
            att_lbl = 'Trận' if i18n.get_lang() == 'vi' else t('Attacks')
            wall_lbl = t('Walls')
            g_lbl = 'Vàng' if i18n.get_lang() == 'vi' else t('Gold')
            e_lbl = 'Dầu' if i18n.get_lang() == 'vi' else t('Elixir')
            d_lbl = 'DE'

            if hasattr(self, 'stat_line1'):
                self.stat_line1.setText(
                    f"{run_lbl}: {stats.elapsed_hhmmss()} | {att_lbl}: {stats.total_attacks:,} | "
                    f"{wall_lbl}: {getattr(stats, 'walls_upgraded', 0):,}")
                self.stat_line1.setToolTip(
                    f"{t('Run')}: {stats.elapsed_hhmmss()} | {t('Attacks')}: {stats.total_attacks:,} | "
                    f"{t('Walls')}: {getattr(stats, 'walls_upgraded', 0):,}")
            if hasattr(self, 'stat_line2'):
                self.stat_line2.setText(
                    f"{g_lbl}: {_fmt_short(stats.gold_gained)} | "
                    f"{e_lbl}: {_fmt_short(stats.elixir_gained)} | "
                    f"{d_lbl}: {_fmt_short(stats.dark_gained)}")
                self.stat_line2.setToolTip(
                    f"{t('Gold')}: {stats.gold_gained:,} | {t('Elixir')}: {stats.elixir_gained:,} | "
                    f"{t('Dark elixir')}: {stats.dark_gained:,}")
            if hasattr(self, 'stat_labels') and self.stat_labels:
                self.stat_labels['runtime'].setText(stats.elapsed_hhmmss())
                self.stat_labels['attacks'].setText(f'{stats.total_attacks:,}')
                self.stat_labels['walls'].setText(f'{getattr(stats, "walls_upgraded", 0):,}')
                self.stat_labels['gold'].setText(f'{stats.gold_gained:,}')
                self.stat_labels['elixir'].setText(f'{stats.elixir_gained:,}')
                self.stat_labels['dark'].setText(f'{stats.dark_gained:,}')
                self.stat_labels['gold_hr'].setText(f'{g:,}')
                self.stat_labels['elixir_hr'].setText(f'{e:,}')
                self.stat_labels['dark_hr'].setText(f'{d:,}')
                for n in range(4):
                    self.stat_labels[f'stars_{n}'].setText(str(getattr(stats, f'stars_{n}', 0)))
        except Exception:
            pass

    def _refresh_status_bar(self):
        try:
            from emulator import startup
            from attack import deploy_zone
            cfg = self.store.cm.load()
            key = str(cfg.get('EMULATOR_SELECTION') or 'bluestacks').lower()
            name = startup.get_emulator_display_name(key) if key in startup.get_supported_emulators() else key
            ready, _why = deploy_zone.onnx_ready()
            onnx = 'deploy_zone.onnx ✓' if ready else 'deploy_zone.onnx ✗'
            self.status_bar.showMessage(
                f"{t(name)} · {cfg.get('EMULATOR_IP') or '127.0.0.1'}:{cfg.get('EMULATOR_PORT')}"
                f" • {onnx} • {t('Ready')}")
        except Exception as exc:
            print(f'[FORM] status bar failed: {exc.__class__.__name__}: {exc}')

    def _tab_debug(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(6)
        from crb.widgets import debug_settings
        debug_settings(self, lay)

        crop_box = QGroupBox(t('Upgrade templates'))
        crop_layout = QHBoxLayout(crop_box)
        crop_button = QPushButton(t('Crop upgrade templates'))
        crop_button.clicked.connect(self._open_upgrade_crop)
        crop_layout.addWidget(crop_button)
        test_button = QPushButton(t('Test upgrade templates'))
        test_button.clicked.connect(lambda: self._open_upgrade_crop(test=True))
        crop_layout.addWidget(test_button)
        lay.addWidget(crop_box)

        box = QGroupBox(t('Debug Attack'))
        b_lay = QVBoxLayout(box)
        b_lay.setContentsMargins(8, 8, 8, 8)
        b_lay.setSpacing(6)

        desc = QLabel(t('1. Tự mở game và bấm tìm trận (màn hình đang thấy căn cứ địch).\n'
                        '2. Bấm "Bắt đầu Debug" -> Bot tự zoom out -> chụp ảnh lưu logs/test_attack -> bấm Next.'))
        desc.setStyleSheet('color: #2563EB; font-weight: bold; font-size: 11px;')
        desc.setWordWrap(True)
        b_lay.addWidget(desc)

        cfg_lay = QHBoxLayout()
        cfg_lay.addWidget(QLabel(t('Số trận tìm:')))
        self.debug_max_bases = QSpinBox()
        self.debug_max_bases.setRange(1, 999)
        self.debug_max_bases.setValue(10)
        self.debug_max_bases.setFixedWidth(65)
        cfg_lay.addWidget(self.debug_max_bases)

        cfg_lay.addSpacing(10)
        cfg_lay.addWidget(QLabel(t('Lưu: logs/test_attack')))
        btn_open_folder = QPushButton(t('Mở thư mục'))
        btn_open_folder.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(resolve_writable_path('logs/test_attack')))))
        cfg_lay.addWidget(btn_open_folder)
        cfg_lay.addStretch(1)
        b_lay.addLayout(cfg_lay)

        btn_row = QHBoxLayout()
        self.btn_debug_start = QPushButton(t('Bắt đầu Debug Attack'))
        self.btn_debug_start.setStyleSheet('background: #2EA043; color: white; font-weight: bold; min-height: 28px;')
        self.btn_debug_stop = QPushButton(t('Dừng'))
        self.btn_debug_stop.setStyleSheet('background: #DA3633; color: white; font-weight: bold; min-height: 28px;')
        self.btn_debug_stop.setEnabled(False)

        self.btn_debug_start.clicked.connect(self._start_debug_attack)
        self.btn_debug_stop.clicked.connect(self._stop_debug_attack)

        btn_row.addWidget(self.btn_debug_start)
        btn_row.addWidget(self.btn_debug_stop)
        b_lay.addLayout(btn_row)
        lay.addWidget(box)

        # Log box
        log_box = QGroupBox(t('Nhật ký Debug Attack'))
        l_lay = QVBoxLayout(log_box)
        l_lay.setContentsMargins(4, 4, 4, 4)
        self.debug_log_view = QTextEdit()
        self.debug_log_view.setReadOnly(True)
        self.debug_log_view.setStyleSheet(f'background: {LOG_BG}; color: {LOG_FG}; font-family: Consolas, monospace; font-size: 11px;')
        l_lay.addWidget(self.debug_log_view)
        lay.addWidget(log_box, 1)

        self._debug_thread = None
        return page

    def _open_upgrade_crop(self, test=False):
        if self.worker.isRunning() or (self._debug_thread and self._debug_thread.isRunning()):
            QMessageBox.information(self, t('Upgrade templates'), t('Stop the bot and Debug Attack before capturing.'))
            return
        self.store.apply_emulator()
        if test:
            from crb.upgrade_debug import UpgradeDebugDialog

            UpgradeDebugDialog(self, self.store.load()).exec()
        else:
            from crb.upgrade_crop import UpgradeCropDialog

            UpgradeCropDialog(self).exec()

    def _start_debug_attack(self):
        if self._debug_thread and self._debug_thread.isRunning():
            return
        self.btn_debug_start.setEnabled(False)
        self.btn_debug_stop.setEnabled(True)
        self.debug_max_bases.setEnabled(False)
        self.debug_log_view.clear()

        max_b = self.debug_max_bases.value()
        self._debug_thread = DebugAttackThread(max_b)
        self._debug_thread.log_signal.connect(lambda msg: self.debug_log_view.append(msg))
        self._debug_thread.finished.connect(self._on_debug_attack_finished)
        self._debug_thread.start()

    def _stop_debug_attack(self):
        if self._debug_thread and self._debug_thread.isRunning():
            self._debug_thread.stop()
            self.debug_log_view.append(t('Đang gửi lệnh dừng...'))
            self.btn_debug_stop.setEnabled(False)

    def _on_debug_attack_finished(self):
        self.btn_debug_start.setEnabled(True)
        self.btn_debug_stop.setEnabled(False)
        self.debug_max_bases.setEnabled(True)
        if getattr(self, '_close_pending', False):
            self.close()

    def closeEvent(self, event):
        self.user_stop = self._close_pending = True
        debug_running = self._debug_thread and self._debug_thread.isRunning()
        if debug_running or self._stopping or self.worker.isRunning():
            event.ignore()
            if debug_running:
                self._debug_thread.stop()
            self.stop_bot()
            return
        sys.stdout = sys.__stdout__
        sys.stderr = sys.__stderr__
        super().closeEvent(event)
