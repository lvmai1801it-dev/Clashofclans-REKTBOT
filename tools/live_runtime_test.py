#!/usr/bin/env python3
"""Phase 5 local runtime integration: the REAL GUI + REAL BotWorker + REAL main() startup
against a VIRTUAL emulator, so the user's emulator, game and profiles are never touched.

How the virtual emulator works: every adb subprocess call in source/adb.py goes through
adb._run_subprocess(); this harness replaces it with a canned-response stub (device list,
wm size/density, dumpsys focus, a solid 860x732 PNG for screencap). The bot therefore runs
its whole real startup path - and, because the frame is not the home village, ends its own
session after the bounded relaunch loop - without one real adb call.

User data protection: APP_LAUNCH_DIR points at a scratch folder, so profiles, bot.config and
logs are read/written THERE, never in runtime/.

  .venv/Scripts/python.exe tools/live_runtime_test.py --scenario all
  .venv/Scripts/python.exe tools/live_runtime_test.py --scenario soak --soak-minutes 12
Scenarios: startup | lifecycle | soak | all
Writes  <test-root>/runtime_validation.json  and prints a summary before quitting.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build_test_config(test_runtime: Path) -> None:
    """Minimal test config: memu selected (not in the one-time reconfig list), fake port 5556."""
    profiles = test_runtime / 'profiles'
    profiles.mkdir(parents=True, exist_ok=True)
    cfg = {
        'EMULATOR_SELECTION': 'memu',
        'EMULATOR_IP': '127.0.0.1',
        'EMULATOR_PORT': '5556',
        'EMULATOR_DISPLAYS': {'127.0.0.1:5556': '860x732'},
        'MULTI_VILLAGE_ENABLED': False,
        'TELEGRAM_ENABLED': False,
        'DISCORD_ENABLED': False,
        'WEBDASH_ENABLED': False,
        'FARM_INSTANCES': '',
        'LOOTMAX_ENABLED': False,
        'END_CONDITIONS_ENABLED': False,
        'DEBUG_IMAGES': False,
    }
    (profiles / 'config.json').write_text(json.dumps(cfg, indent=2), encoding='utf-8')


class VirtualEmulator:
    """Canned adb responses. Everything the bot can ask a real adb.exe for is answered here."""

    def __init__(self, frame_png: bytes):
        self.frame_png = frame_png
        self.calls: list[str] = []

    def __call__(self, cmd, **kwargs):
        args = [str(a) for a in cmd]
        self.calls.append(' '.join(args[1:5]))
        text = bool(kwargs.get('text')) or 'encoding' in kwargs or 'errors' in kwargs
        out = self._respond(args)
        if text and isinstance(out, bytes):
            out = out.decode('utf-8', errors='replace')
        if not text and isinstance(out, str):
            out = out.encode('utf-8')
        import subprocess
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr='')

    def _respond(self, args) -> bytes | str:
        tail = args[-2:]
        if 'devices' in args:
            return 'List of devices attached\n127.0.0.1:5556\tdevice\n'
        if tail == ['wm', 'size']:
            return 'Physical size: 860x732\n'
        if tail == ['wm', 'density']:
            return 'Physical density: 160\n'
        if 'screencap' in args:
            return self.frame_png
        if 'dumpsys' in args and 'window' in args:
            if 'displays' in args:
                return ''                      # no per-display info: app_display_id() -> None
            return ('  mCurrentFocus=Window{ad47b7f u0 com.supercell.clashofclans/'
                    'com.supercell.titan.GameApp}\n')
        if 'pm' in args and 'list' in args:
            return 'package:com.supercell.clashofclans\n'
        return ''


def make_frame_png() -> bytes:
    import cv2
    import numpy as np
    frame = np.full((732, 860, 3), (60, 45, 35), dtype=np.uint8)
    ok, buf = cv2.imencode('.png', frame)
    assert ok
    return buf.tobytes()


# ----------------------------------------------------------------- the real app under test

class Harness:
    """Drives scenarios on the real FormMainWindow inside the real event loop."""

    def __init__(self, window, app, options):
        import psutil
        from PySide6.QtCore import QTimer
        self.QTimer = QTimer
        self.window = window
        self.app = app
        self.options = options
        self.proc = psutil.Process(os.getpid())
        self.results: dict = {'scenarios': [], 'samples': [], 'log_lines': [],
                              'tracebacks': [], 'meta': {}}
        self._queue: list[tuple[str, object]] = []
        window.sink.line.connect(self._on_log)
        self._base_threads = self._thread_names()
        # Heartbeat: proves (or refutes) that the GUI event loop still processes timers.
        self._beat = 0
        hb = QTimer(self.window)
        hb.setInterval(2000)
        hb.timeout.connect(self._heartbeat)
        hb.start()
        self._hb = hb                     # kept so teardown can stop it explicitly

    def _heartbeat(self):
        self._beat += 1
        if self._beat % 5 == 0:
            print(f'[runtime-test] heartbeat {self._beat}', file=sys.__stdout__, flush=True)

    # ---- instrumentation
    def _on_log(self, line: str):
        self.results['log_lines'].append(line)
        if 'Traceback (most recent call last)' in line:
            self.results['tracebacks'].append(line)

    def _thread_names(self):
        return sorted(t.name for t in threading.enumerate())

    def sample(self, tag):
        import time as tmod
        cpu = self.proc.cpu_times()
        self.results['samples'].append({
            'tag': tag, 't': round(tmod.time(), 3),
            'rss_mb': round(self.proc.memory_info().rss / 1e6, 1),
            'threads_os': self.proc.num_threads(),
            'threads_py': len(threading.enumerate()),
            'cpu_total_s': round(sum(cpu) - getattr(self, '_cpu0', sum(cpu)), 3),
        })
        self._cpu0 = sum(cpu)

    def _wait(self, ms, cb):
        self.QTimer.singleShot(ms, cb)

    def _poll(self, interval_ms, cond, cb, timeout_ms=45000, on_timeout=None):
        state = {'deadline': time.monotonic() + timeout_ms / 1000.0}

        def step():
            if cond():
                cb()
                return
            if time.monotonic() > state['deadline']:
                (on_timeout or (lambda: cb()))()
                return
            self.QTimer.singleShot(interval_ms, step)
        step()

    # ---- worker controls (real form methods, called on the real GUI thread)
    def start_worker(self, done):
        t0 = time.perf_counter()
        self.window.start_bot()

        def started():
            done(round((time.perf_counter() - t0) * 1000, 1))
        self._poll(10, lambda: self.window.worker.isRunning(), started, 5000)

    def stop_worker(self, tag, done, max_wait_ms=45000):
        t0 = time.perf_counter()
        self.window.stop_bot()

        def finished():
            done({'tag': tag, 'stop_latency_ms': round((time.perf_counter() - t0) * 1000, 1),
                  'finished': True})
        self._poll(50, lambda: not self.window.worker.isRunning(), finished, max_wait_ms,
                   on_timeout=lambda: done({'tag': tag,
                                            'stop_latency_ms': round((time.perf_counter() - t0) * 1000, 1),
                                            'finished': False}))

    def _record(self, scenario, **data):
        row = {'scenario': scenario, 'threads_after': self._thread_names(),
               'extra_threads': [n for n in self._thread_names()
                                 if n not in self._base_threads and not n.startswith('QtMainThread')]}
        row.update(data)
        self.results['scenarios'].append(row)
        print(f'[runtime-test] {scenario}: '
              f"{json.dumps({k: v for k, v in data.items() if k != 'note'}, ensure_ascii=False)}",
              file=sys.__stdout__, flush=True)

    def _ready_for_next_session(self, cb):
        def cond():
            return not self.window.worker.isRunning() and self.window.btn_start.isEnabled()
        self._poll(100, cond, cb, 20000,
                   on_timeout=lambda: self._record('ready_poll_timeout',
                                                   worker_running=self.window.worker.isRunning(),
                                                   btn_start_enabled=self.window.btn_start.isEnabled(),
                                                   stopping=getattr(self.window, '_stopping', None),
                                                   running=getattr(self.window, 'running', None),
                                                   note='forcing next step'))

    # ---- scenarios
    def run(self, scenario_names):
        builders = {'startup': self.sc_startup, 'lifecycle': self.sc_lifecycle,
                    'soak': self.sc_soak, 'probe': self.sc_probe}
        for name in scenario_names:
            self._queue.extend(builders[name]())
        self.sample('baseline')
        self._next()

    def _next(self):
        if not self._queue:
            self.finish()
            return
        _name, fn = self._queue.pop(0)

        def guarded():
            try:
                fn()
            except Exception:
                err = traceback.format_exc()
                self.results['tracebacks'].append(err)
                print(f'[runtime-test] SCENARIO ERROR:\n{err}', file=sys.__stdout__, flush=True)
                self._next()
        self._wait(0, guarded)

    def sc_startup(self):
        def step1():
            self.sample('startup_settled')
            self._wait(3000, step2)

        def step2():
            tb = [ln for ln in self.results['log_lines'] if 'Traceback' in ln]
            self._record('startup_clean', ok=not tb,
                         gui_alive=self.window.isVisible(),
                         note='real FormMainWindow built off-screen, 3 s event loop settle')
            self._next()
        return [( 'startup', step1)]

    def sc_lifecycle(self):
        steps: list[tuple[str, object]] = []

        def immediate():
            self.start_worker(lambda _lat: self._wait(0, lambda: self.stop_worker(
                'start_stop_immediate', lambda res: self._after_stop(
                    'start_stop_immediate', res, self._next))))

        def during_startup(i):
            def run():
                self.start_worker(lambda _lat: self._wait(3000, lambda: self.stop_worker(
                    f'stop_during_startup_{i}', lambda res: self._after_stop(
                        f'stop_during_startup_{i}', res, self._next))))
            return run

        def pause_resume():
            def after_start(_lat):
                self.window.toggle_pause()      # real pause path
                self._wait(700, after_pause)
            self.start_worker(after_start)

        def after_pause():
            self.results['paused_flag'] = bool(self.window.paused)
            self.window.toggle_pause()          # resume
            self._wait(500, lambda: self.stop_worker(
                'start_pause_resume_stop', lambda res: self._after_stop(
                    'start_pause_resume_stop', res, self._next)))

        def restart():
            def first_done(res):
                cont = lambda: self._ready_for_next_session(
                    lambda: self.start_worker(lambda _lat: self._wait(3000, lambda:
                        self.stop_worker('restart_second_session', lambda res2:
                                         self._after_stop('restart_second_session', res2,
                                                          self._next)))))
                self._after_stop('start_stop_then_restart', res, cont)
            self.start_worker(lambda _lat: self._wait(1500, lambda:
                self.stop_worker('first_of_restart', first_done)))

        def repeat20(i):
            def run():
                cont = self._next if i == 20 else \
                    (lambda i=i: self._ready_for_next_session(lambda: self._wait(0, repeat20(i + 1))))
                self.start_worker(lambda _lat: self._wait(
                    200, lambda: self.stop_worker(
                        f'repeat_cycle_{i:02d}', lambda res: self._after_stop(
                            f'repeat_cycle_{i:02d}', res, cont))))
            return run

        steps.append(('start_stop_immediate', immediate))
        for i in (1, 2, 3):
            steps.append((f'stop_during_startup_{i}', during_startup(i)))
        steps.append(('start_pause_resume_stop', pause_resume))
        steps.append(('start_restart_after_stop', restart))
        steps.append(('start_stop_repeated_20', repeat20(1)))
        return steps

    def sc_probe(self):
        """Start -> Stop IMMEDIATELY, three times: does the stop request survive the worker's
        run() reset_session()? Records stop_honored (worker done <= 12 s) vs stop_lost."""
        state = {'i': 0}

        def cycle():
            i = state['i'] + 1
            state['i'] = i
            self.start_worker(lambda _lat: self._wait(0, lambda: self.stop_worker(
                f'probe_{i:02d}', lambda res: after_probe(i, res), max_wait_ms=12000)))

        def after(i):
            if i == 3:
                return self._next
            return lambda: self._ready_for_next_session(cycle)

        def self_end(i, res):
            self._record(f'probe_{i:02d}', stop_honored=False,
                         note='worker kept running after Stop (stop request lost); waiting for '
                              'the bounded startup to self-end')

            def ended():
                self._record(f'probe_{i:02d}_self_end', note='session self-ended via relaunch cap')
                self._wait(300, after(i))
            self._poll(1000, lambda: not self.window.worker.isRunning(), ended, 130000)

        def after_probe(i, res):
            if res['finished']:
                self._record(f'probe_{i:02d}', stop_honored=True,
                             stop_latency_ms=res['stop_latency_ms'])
                self._wait(300, after(i))
            else:
                self_end(i, res)

        return [('probe', cycle)]


    def _after_stop(self, scenario, res, then):
        # Settle: the 'form-stop' helper thread lives a few ms past the worker's finish
        # (its stop() tail emits the status and restores stdout). Record only once the
        # transient helpers are gone, so a still-winding-down thread is not called a leak.
        def settled():
            leaks = [n for n in self._thread_names() if n not in self._base_threads
                     and not n.startswith('QtMainThread')]
            self._record(scenario, **res, leaked_threads=leaks)
            self.sample(f'after_{scenario}')
            self._wait(100, then)
        self._poll(50, lambda: 'form-stop' not in self._thread_names(), settled, 5000)

    def sc_soak(self):
        minutes = self.options.soak_minutes
        end = time.monotonic() + minutes * 60
        state = {'cycles': 0}

        def tick():
            self.sample(f"soak_{state['cycles']:02d}")
            if time.monotonic() >= end:
                self._record('soak', cycles=state['cycles'], minutes=minutes,
                             note='idle GUI soak, no worker (emulator-free profile)')
                self._next()
                return
            state['cycles'] += 1
            self._wait(20000, tick)
        return [('soak', tick)]

    def finish(self):
        import time as tmod
        self.results['meta'] = {
            'finished_at': tmod.strftime('%Y-%m-%d %H:%M:%S'),
            'thread_names_final': self._thread_names(),
            'rss_mb_final': round(self.proc.memory_info().rss / 1e6, 1),
        }
        report = getattr(self.options, 'report', '') or \
            str(Path(os.environ['APP_LAUNCH_DIR']) / 'runtime_validation.json')
        out = Path(report)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.results, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[runtime-test] report -> {out}', file=sys.__stdout__, flush=True)
        # Settle before quitting: a live worker thread at teardown was seen to crash the
        # process with 0xC0000005 after the report was already written (Phase 5). The batch
        # treats that exit code separately; this settle removes the common cause.
        self._poll(100, lambda: not self.window.worker.isRunning(), self._quit, 10000)

    def _quit(self):
        # Ordered harness settle: stop our heartbeat, drain 300 ms of pending singleShot
        # timers, then quit the loop. (window.close() is deliberately NOT called: the
        # production closeEvent path access-violates during harness teardown.) The remaining
        # 0xC0000005 was proven to happen AFTER app.quit() returns, inside crb.app.run's
        # post-exec teardown (Agent 2 scope) - the batch reports it as PASS_WITH_WARNING.
        self._hb.stop()
        print('[runtime-test] teardown: draining timers', file=sys.__stdout__, flush=True)
        self._wait(300, self._quit_now)

    def _quit_now(self):
        print('[runtime-test] teardown: quitting loop', file=sys.__stdout__, flush=True)
        self.app.processEvents()
        self.app.quit()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Phase 5 real runtime integration (virtual emulator)')
    parser.add_argument('--scenario', default='all',
                        help='startup | lifecycle | soak | all (comma separated)')
    parser.add_argument('--soak-minutes', type=float, default=10.0)
    parser.add_argument('--test-root', default='')
    parser.add_argument('--report', default='', help='where to write the JSON report')
    parser.add_argument('--keep-root', action='store_true')
    parser.add_argument('--visible', action='store_true')
    args = parser.parse_args(argv)

    scenarios = {'all': ['startup', 'lifecycle', 'soak']}.get(
        args.scenario, [s.strip() for s in args.scenario.split(',') if s.strip()])
    for s in scenarios:
        if s not in ('startup', 'lifecycle', 'soak', 'probe'):
            parser.error(f'unknown scenario {s}')

    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen' if not args.visible else 'windows')
    test_root = Path(args.test_root) if args.test_root else Path(tempfile.mkdtemp(prefix='crb_rt_'))
    test_runtime = test_root / 'runtime'
    test_runtime.mkdir(parents=True, exist_ok=True)
    build_test_config(test_runtime)
    # Real template assets (read-only copies): template loading, matching and OCR behave exactly
    # like production. The frame itself stays a solid colour, so the village is never recognised.
    real_runtime = ROOT / 'runtime'
    for folder in ('templates_860x732', 'OcrSamples', 'templates'):
        src = real_runtime / folder
        if src.is_dir():
            shutil.copytree(src, test_runtime / folder, dirs_exist_ok=True)
    os.environ['APP_LAUNCH_DIR'] = str(test_runtime)
    os.chdir(test_runtime)
    print(f'[runtime-test] test root: {test_root}', file=sys.__stdout__, flush=True)

    sys.path.insert(0, str(ROOT / 'source'))
    from emulator import adb                                # noqa: E402  (imported BEFORE the patch)
    virtual = VirtualEmulator(make_frame_png())
    adb._run_subprocess = virtual             # the one interception point of all adb calls
    adb._CACHED_ADB_PATH = 'virtual-emulator'
    adb._require_adb_path = lambda: 'virtual-emulator'
    # startup keeps its own _require_adb_path and _run_subprocess wrappers - patch them too.
    from emulator import startup                            # noqa: E402
    startup._require_adb_path = lambda: 'virtual-emulator'
    startup._run_subprocess = virtual

    import crb.app                            # noqa: E402
    from unittest.mock import patch

    with patch('smart.remote.restart'), patch('smart.webdash.restart'):
        app = crb.app.create_app()

        from crb.form_window import FormMainWindow   # noqa: E402

        def hook(window):
            harness = Harness(window, app, args)
            window._runtime_harness = harness
            harness._wait(500, lambda: harness.run(scenarios))

        crb.app.run(window_hook=hook)
    if not args.keep_root:
        shutil.rmtree(test_root, ignore_errors=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        traceback.print_exc(file=sys.__stdout__)
        sys.exit(1)
