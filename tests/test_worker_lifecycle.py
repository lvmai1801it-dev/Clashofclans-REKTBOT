"""Deterministic lifecycle regression tests. Game, ADB I/O and log path are isolated."""
import io
import sys
import unittest
from threading import Event, Lock, Thread
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tests import test_control as _  # adds source to sys.path
from emulator import adb
from core import control
import main


class LifecycleRegression(unittest.TestCase):
    def setUp(self):
        self.ctl = control.BotControl
        self.enterContext(patch.object(self.ctl, 'stop_requested', False))
        self.enterContext(patch.object(self.ctl, 'continue_event', Event()))
        self.ctl.reset_session()
        self.addCleanup(self.ctl.end_session)
        self.enterContext(patch.object(main, 'GLOBAL_VISION', None, create=True))
        self.enterContext(patch.object(main, 'stop_error_popup_watchdog_for_cleanup'))

    def worker(self):
        from ui.bot_worker import BotWorker

        worker = SimpleNamespace(
            ui_stdout=io.StringIO(), ui_stderr=io.StringIO(),
            status=Mock(), _prune_old_logs=Mock(), log_path=None, stats=None,
            _start_stop_lock=Lock(), _accept_stop=True,
        )
        for name in ('run', '_run_main_with_device_recovery', '_finish_session', 'request_shutdown'):
            setattr(worker, name, getattr(BotWorker, name).__get__(worker))
        self.enterContext(patch.object(sys, 'stdout', worker.ui_stdout))
        self.enterContext(patch.object(sys, 'stderr', worker.ui_stderr))
        self.enterContext(patch('ui.bot_worker.open', create=True, side_effect=lambda *a, **k: io.StringIO()))
        self.enterContext(patch('smart.events.start_session'))
        return worker

    def test_stop_between_start_and_reset(self):
        worker = self.worker()
        reset = self.ctl.reset_session

        def stop_then_reset():
            self.ctl.request_stop()
            return reset()

        with patch.object(self.ctl, 'reset_session', stop_then_reset), patch.object(main, 'main') as start:
            worker.run()
        start.assert_not_called()
        self.assertEqual([call.args for call in worker.status.emit.call_args_list], [('Stopped',)])
        self.assertFalse(self.ctl.stop_requested)

    def test_late_stop_does_not_cancel_next_start(self):
        worker = self.worker()
        with patch.object(main, 'main') as run:
            worker.request_shutdown()
            worker.run()
            worker.request_shutdown()  # run's finally completed, QThread.finished may still be pending
            worker.run()
        run.assert_called_once()
        self.assertFalse(self.ctl.stop_requested)

    def test_stop_before_main_entry_makes_no_startup_calls(self):
        self.ctl.request_stop()
        with patch.object(main, 'get_selected_emulator') as select:
            with self.assertRaises(control.BotStopped):
                main.main(None)
        select.assert_not_called()

    def test_stop_during_startup_does_not_start_adb(self):
        with patch.object(main.ConfigManager, 'load', return_value={}), \
             patch.object(main.adb, 'set_emulator'), \
             patch.object(main, 'ensure_emulator_config_ready', side_effect=lambda *a, **k: self.ctl.request_stop()), \
             patch.object(main.adb, 'ensure_ready', side_effect=adb.check_stop), \
             patch.object(main, 'start_adb') as start:
            with self.assertRaises(control.BotStopped):
                main.main(None)
        start.assert_not_called()

    def test_stop_during_recovery_prevents_reentry(self):
        worker = self.worker()
        with patch.object(main, 'main', side_effect=adb.DeviceLostError('test')) as run, \
             patch('emulator.startup.restart_emulator_for_recovery', side_effect=lambda _: self.ctl.request_stop()), \
             patch('ui.bot_worker.time.sleep') as sleep:
            worker.run()
        run.assert_called_once()
        sleep.assert_not_called()
        self.assertFalse(self.ctl.running)

    def test_stop_during_pause_and_hold_unwinds(self):
        for paused in (True, False):
            with self.subTest(paused=paused), patch.object(main.time, 'sleep', side_effect=lambda _: self.ctl.request_stop()):
                self.ctl.stop_requested = False
                self.ctl.reset_session()
                self.ctl.paused = paused
                self.ctl.set_hold(120)
                with self.assertRaises(control.BotStopped):
                    main.pause_if_needed()

    def test_stop_wakes_continue(self):
        entered = Event()
        finished = Event()
        wake = self.ctl.continue_event
        real_wait = wake.wait
        worker = SimpleNamespace(prompt_continue=Mock())
        self.enterContext(patch.object(self.ctl, 'worker', worker))

        def wait(_timeout):
            entered.set()
            return real_wait(2)

        with patch.object(wake, 'wait', side_effect=wait):
            thread = Thread(target=lambda: (self.ctl.wait_for_continue('test', 'test'), finished.set()))
            thread.start()
            try:
                self.assertTrue(entered.wait(2))
                self.ctl.request_stop()
                self.assertTrue(finished.wait(1))
            finally:
                wake.set()
                thread.join(2)

    def test_exception_cleanup_and_new_session_isolation(self):
        worker = self.worker()
        prior = []

        def fail():
            prior.append(worker.stats)
            self.ctl.set_hold(100)
            self.ctl.paused = True
            self.ctl.continue_clicked()
            raise ValueError('setup/runtime failure')

        with patch.object(worker, '_run_main_with_device_recovery', side_effect=fail):
            with self.assertRaisesRegex(ValueError, 'runtime failure'):
                worker.run()
        self.assertIs(sys.stdout, worker.ui_stdout)
        self.assertFalse(self.ctl.running)
        self.assertFalse(self.ctl.paused)
        self.assertFalse(self.ctl.continue_event.is_set())
        self.assertEqual(self.ctl.hold_until, 0)
        with patch.object(main, 'main', side_effect=lambda stats: prior.append(stats)):
            worker.run()
        self.assertIsNot(prior[0], prior[1])
        self.assertFalse(self.ctl.running)
