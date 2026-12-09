"""GUI/worker boundary tests (Phase 4, Batch 6) — TeeStream logging contract.

Characterizes the CURRENT behavior, including the deliberate lock-timeout fallback: a print()
must never hang on a lock left behind by a killed thread, so a failed acquire still writes
(unlocked). Full-form off-screen smoke lives in tools/ci_smoke.py.
"""
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'source') + '/ui')

from ui.bot_worker import TeeStream   # noqa: E402


class TeeStreamTest(unittest.TestCase):
    def test_write_and_flush_reach_both_streams(self):
        out, log = [], []
        tee = TeeStream(_ListStream(out), _ListStream(log))
        tee.write('hello')
        tee.flush()
        self.assertEqual(out, ['hello'])
        self.assertEqual(log, ['hello'])

    def test_a_broken_stream_does_not_break_the_others(self):
        out = []

        class Broken:
            def write(self, _data):
                raise OSError('closed log file')

            def flush(self):
                pass

        tee = TeeStream(_ListStream(out), Broken())
        tee.write('still logged')
        self.assertEqual(out, ['still logged'])

    def test_lock_timeout_still_writes(self):
        # Current contract: acquire(timeout=1.0) failing (lock held elsewhere) must not drop
        # the print and must not hang the bot thread. It writes unlocked instead.
        out = []
        tee = TeeStream(_ListStream(out))
        with tee._lock:
            done = threading.Event()
            result = []

            def write_while_locked():
                result.append(tee.write('unlocked path'))
                done.set()

            t = threading.Thread(target=write_while_locked)
            t.start()
            self.assertTrue(done.wait(3.0))
            t.join(1.0)
        self.assertEqual(result, [None])              # write() returns nothing (current contract)
        self.assertEqual(out, ['unlocked path'])

    def test_encoding_passthrough(self):
        class Encoded:
            encoding = 'cp1252'

        self.assertEqual(TeeStream(Encoded()).encoding, 'cp1252')
        self.assertEqual(TeeStream(_ListStream([])).encoding, 'utf-8')


class _ListStream:
    """A stream that appends to a target list (flush is a no-op)."""

    def __init__(self, target):
        self.target = target

    def write(self, data):
        self.target.append(data)
        return len(data)

    def flush(self):
        pass


if __name__ == '__main__':
    unittest.main()
