"""Regression tests for the BotControl lifecycle (Phase 4 API + Phase 4.1 latch fix).

Locks the state transitions without Qt, ADB or the emulator. The stop request is a LATCH:
it is set by request_stop(), survives every session reset, and is cleared exactly once - in
BotWorker.run()'s finally, the single place that knows a session has ended.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

import control                      # noqa: E402
from control import BotControl, BotStopped   # noqa: E402


def _fresh():
    """A clean control state. Tests clear the latch directly: in production only
    BotWorker.run()'s finally (the single session-end owner) is allowed to clear it."""
    BotControl.stop_requested = False
    BotControl.reset_session()
    return BotControl


class SessionTransitionTest(unittest.TestCase):
    def test_start_after_stop_is_a_clean_session(self):
        ctl = _fresh()
        ctl.request_stop()
        # A normal (non-race) stop unwinds through run()'s finally, which clears the latch:
        ctl.stop_requested = False
        ctl.reset_session()
        self.assertTrue(ctl.running)
        self.assertFalse(ctl.paused)
        self.assertFalse(ctl.stop_requested)
        self.assertEqual(ctl.hold_until, 0.0)

    def test_reset_session_never_erases_a_pending_stop(self):
        # THE LATCH: main.main() and recovery re-entry both call reset_session(); a Stop that
        # lands in between must survive every one of them until it is consumed.
        ctl = _fresh()
        ctl.request_stop()
        ctl.reset_session()                       # run()'s reset, main()'s reset, recovery...
        ctl.reset_session()
        self.assertTrue(ctl.stop_requested)
        self.assertTrue(ctl.hold_until == 0.0)    # session-scoped state still resets
        import adb
        with self.assertRaises(BotStopped):
            adb.check_stop()                      # the next ADB call must still unwind

    def test_end_session_is_graceful_and_keeps_stop_clean(self):
        ctl = _fresh()
        ctl.end_session()
        self.assertFalse(ctl.running)
        self.assertFalse(ctl.stop_requested)          # no BotStopped raise on the way out
        self.assertFalse(ctl.paused)

    def test_request_stop_unpauses_and_marks_stop(self):
        ctl = _fresh()
        ctl.paused = True
        ctl.request_stop()
        self.assertFalse(ctl.running)
        self.assertFalse(ctl.paused)                  # pause_if_needed() loop must exit
        self.assertTrue(ctl.stop_requested)

    def test_stop_while_waiting_for_continue_exits_the_wait(self):
        # wait_for_continue() loops on A.running; Stop must end it without waiting for the GUI.
        ctl = _fresh()
        prompts = []

        class FakeWorker:
            class prompt_continue:                       # Signal stand-in
                @staticmethod
                def emit(title, message):
                    prompts.append((title, message))

        with patch.object(BotControl, 'attach_worker'):
            BotControl.worker = FakeWorker()
        ctl.running = False
        try:
            with patch.object(control.time, 'sleep', side_effect=AssertionError('must not wait')):
                ctl.wait_for_continue('Test', 'message')   # returns immediately
        finally:
            BotControl.attach_worker(None)
        self.assertEqual(prompts, [('Test', 'message')])

    def test_repeated_control_requests_are_idempotent(self):
        ctl = _fresh()
        for _ in range(3):
            ctl.request_stop()
        self.assertFalse(ctl.running)
        self.assertTrue(ctl.stop_requested)
        for _ in range(3):
            ctl.reset_session()
        self.assertTrue(ctl.running)
        self.assertTrue(ctl.stop_requested)          # the latch survives repeated resets


class HoldTest(unittest.TestCase):
    def setUp(self):
        BotControl.clear_hold()
        self.addCleanup(BotControl.clear_hold)
        self.now = [1000.0]
        ctx = patch.object(control.time, 'time', lambda: self.now[0])
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_hold_expires_and_clears_like_the_popup_handler(self):
        BotControl.set_hold(120)
        self.assertAlmostEqual(BotControl.hold_until, 1120.0)
        self.now[0] += 121
        # The error-popup handler: hold is cleared once the deadline passed.
        expired = self.now[0] >= BotControl.hold_until
        if expired:
            BotControl.clear_hold()
        self.assertEqual(BotControl.hold_until, 0.0)

    def test_clear_hold_and_non_positive_set_clear_the_hold(self):
        BotControl.set_hold(60)
        BotControl.set_hold(0)
        self.assertEqual(BotControl.hold_until, 0.0)
        BotControl.set_hold(-5)
        self.assertEqual(BotControl.hold_until, 0.0)
        BotControl.clear_hold()
        self.assertEqual(BotControl.hold_until, 0.0)

    def test_reset_session_also_clears_an_active_hold(self):
        BotControl.set_hold(90)
        BotControl.reset_session()
        self.assertEqual(BotControl.hold_until, 0.0)


class WorkerRegistrationTest(unittest.TestCase):
    def setUp(self):
        _fresh()
        self.addCleanup(BotControl.attach_worker, None)

    def test_attach_worker_makes_emit_config_reach_the_worker(self):
        sent = []

        class FakeWorker:
            def __init__(self):
                self.config_changed = self

            def emit(self, payload):
                sent.append(payload)

        BotControl.attach_worker(FakeWorker())
        BotControl.emit_config({'KEY': 1}, 'alpha')
        self.assertEqual(sent, [{'cfg': {'KEY': 1}, 'profile': 'alpha'}])

    def test_emit_config_without_worker_is_silent(self):
        BotControl.attach_worker(None)
        BotControl.emit_config({'KEY': 1})            # must not raise


class StopPropagationTest(unittest.TestCase):
    def test_stop_requested_flag_is_what_adb_raises_on(self):
        # adb.check_stop raises BotStopped when stop_requested is set; keep that contract here.
        import adb
        ctl = _fresh()
        self.assertFalse(ctl.stop_requested)
        ctl.request_stop()
        self.assertTrue(ctl.stop_requested)
        with self.assertRaises(BotStopped):
            adb.check_stop()
        ctl.stop_requested = False                    # run()'s finally clears the latch
        adb.check_stop()                              # clean session: no raise


class WorkerLifecycleTest(unittest.TestCase):
    """run()-level deterministic tests: the real BotWorker.run() on a plain object, with the
    log folder redirected to a temp dir and main.main() replaced by scripted behaviour."""

    def setUp(self):
        import ui.bot_worker as bw
        self.bw = bw
        ctl = _fresh()
        self.ctl = ctl
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        def _writable(rel):
            p = Path(self.tmp.name) / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            return p
        ctx = patch.object(bw, 'resolve_writable_path', _writable)
        ctx.start()
        self.addCleanup(ctx.stop)
        ctx = patch.object(bw.main, 'stop_error_popup_watchdog_for_cleanup')
        ctx.start()
        self.addCleanup(ctx.stop)
        self.status = []

        def _record(signal_name):
            self.status.append(signal_name)

        class FakeWorker:
            run = bw.BotWorker.run                    # the real run() on a plain object
            stats = None
            log_path = None
            ui_stdout = None
            ui_stderr = None
            _prune_old_logs = lambda _self, keep_days=7: None
            _run_main_with_device_recovery = lambda _self: self.bw.main.main(None)
            status = type('S', (), {'emit': staticmethod(_record)})()

        self.worker = FakeWorker()

    def _capture_status(self):
        self.status.clear()

    def test_early_return_still_runs_the_session_cleanup(self):
        # Deterministic replay of the Phase 5 bug: a stop that landed before the session must
        # be CONSUMED (cleared) by run()'s finally, not left latched for the next Start.
        self._capture_status()
        self.ctl.request_stop()
        self.worker.run()
        self.assertFalse(self.ctl.stop_requested)     # consumed, not leaked into Start #2
        self.assertEqual(self.status, ['Stopped'])    # GUI still gets the Stopped transition

    def test_stop_during_startup_survives_the_second_session_reset(self):
        # main.main() calls reset_session() again at entry. A Stop landing after run()'s own
        # reset but before that second reset must still unwind the bot at the next ADB call.
        self._capture_status()
        seen = []

        def fake_main(stats):
            seen.append('entered')
            self.ctl.request_stop()                   # Stop arrives during startup
            import adb
            adb.check_stop()                          # the next ADB call: must raise
            seen.append('unreachable')

        with patch.object(self.bw.main, 'main', fake_main):
            self.worker.run()
        self.assertEqual(seen, ['entered'])           # unwound exactly at the ADB call
        self.assertFalse(self.ctl.stop_requested)     # finally consumed the latch
        self.assertEqual(self.status, ['Running', 'Stopped'])

    def test_five_consecutive_start_stop_cycles_are_clean(self):
        self._capture_status()
        for cycle in range(5):
            self.ctl.request_stop()
            self.worker.run()                         # stop landed before the session
            self.assertFalse(self.ctl.stop_requested, f'cycle {cycle} leaked the latch')
        self.assertEqual(self.status, ['Stopped'] * 5)

    def test_a_session_that_runs_and_gets_stopped_midway_cleans_up(self):
        self._capture_status()

        def fake_main(stats):
            self.ctl.request_stop()                   # user presses Stop mid-session
            raise BotStopped()

        with patch.object(self.bw.main, 'main', fake_main):
            self.worker.run()
        self.assertEqual(self.ctl.stop_requested, False)
        self.assertEqual(self.status, ['Running', 'Stopped'])
        # Session-scoped state must not leak into the next session:
        self.ctl.reset_session()
        self.assertTrue(self.ctl.running)


if __name__ == '__main__':
    unittest.main()
