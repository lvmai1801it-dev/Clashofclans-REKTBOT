"""Regression tests for the BotControl ownership API (Phase 4, Batch 1).

Locks the state transitions without Qt, ADB or the emulator. Uses a mock clock so hold
expiration is tested instantly.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

import control                      # noqa: E402
from control import BotControl, BotStopped   # noqa: E402


def _fresh():
    """A clean control state before each scenario, like a bot that was just started."""
    BotControl.reset_session()
    return BotControl


class SessionTransitionTest(unittest.TestCase):
    def test_start_after_stop_is_a_clean_session(self):
        ctl = _fresh()
        ctl.request_stop()
        ctl.reset_session()
        self.assertTrue(ctl.running)
        self.assertFalse(ctl.paused)
        self.assertFalse(ctl.stop_requested)
        self.assertEqual(ctl.hold_until, 0.0)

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
        self.assertFalse(ctl.stop_requested)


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
        BotControl.reset_session()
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
        ctl.reset_session()
        adb.check_stop()                              # clean session: no raise

    def test_worker_run_honours_a_stop_that_landed_before_the_session(self):
        # BUG FOUND by the Phase 5 runtime probe: Stop pressed in the milliseconds between
        # QThread.start() and run()'s reset_session() was erased, so the bot ran a whole
        # unwanted session and stop() ended in terminate(). run() must bail out instead.
        import ui.bot_worker as bw
        ctl = _fresh()
        ctl.request_stop()                            # Stop clicked right after Start
        finished = []

        class FakeWorker:
            run = bw.BotWorker.run                    # the real run() on a plain object
            status = type('S', (), {'emit': staticmethod(lambda *_a: finished.append('status'))})()
            stats = None
            log_path = None

        w = FakeWorker()
        with patch.object(bw.main, 'stop_error_popup_watchdog_for_cleanup'), \
             patch.object(bw.control.BotControl, 'stop_requested', True, create=True):
            w.run()                                   # must return immediately, no session
        self.assertEqual(finished, [])                # no 'Running' was emitted
        self.assertTrue(ctl.stop_requested)           # the request was not erased


if __name__ == '__main__':
    unittest.main()
