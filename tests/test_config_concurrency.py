"""Config concurrency regression tests (Hardening Agent 3).

bot.config is one JSON file mutated by three whole-file read-modify-writers and read by three
readers. These tests lock the contract:

- every RMW (and every reader that must not observe a half-written file) holds the ONE
  shared BOT_CONFIG_LOCK;
- concurrent section writers never lose each other's section or unknown keys;
- the lock is released when a write raises (no deadlock);
- the RLock is re-entrant (nested acquire in the same thread is legal).

All state lives in a temp directory; nothing touches the user's runtime/.
"""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from utils.runtime_paths import BOT_CONFIG_LOCK   # noqa: E402


class BotConfigFixture(unittest.TestCase):
    """Redirect every bot.config path the three modules use to one temp file."""

    def setUp(self):
        import crb.store as store
        from emulator import startup
        import updates.client as client
        from utils import runtime_paths
        self.store = store
        self.startup = startup
        self.client = client
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'bot.config'

        for module, attr in ((store, 'resolve_writable_path'),
                             (runtime_paths, 'resolve_writable_path')):
            ctx = patch.object(module, attr, lambda rel, _p=self.path: _p)
            ctx.start()
            self.addCleanup(ctx.stop)
        # updates.client resolves the path inside _config_path() via the shared module.
        ctx = patch.object(client, '_config_path', lambda: self.path)
        ctx.start()
        self.addCleanup(ctx.stop)
        ctx = patch.object(startup, 'BOT_CONFIG_PATH', self.path)
        ctx.start()
        self.addCleanup(ctx.stop)

    # ---- helpers
    def write(self, data):
        self.path.write_text(json.dumps(data), encoding='utf-8')

    def read(self):
        return json.loads(self.path.read_text(encoding='utf-8'))


class _CountingLock:
    """Stand-in that records acquire/release while delegating to a real RLock."""

    def __init__(self):
        self._real = threading.RLock()
        self.acquires = 0
        self.releases = 0

    def acquire(self, *args):
        self.acquires += 1
        return self._real.acquire(*args)

    def release(self):
        self.releases += 1
        return self._real.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()
        return False


class ReaderWriterConsistencyTest(BotConfigFixture):
    """Readers must hold the same lock as writers (no torn reads of a mid-write file)."""

    def setUp(self):
        super().setUp()
        self.probe = _CountingLock()

    def _swap_lock(self):
        """Replace the lock object in all three modules with the counting probe."""
        ctxs = [patch.object(self.store, 'BOT_CONFIG_LOCK', self.probe),
                patch.object(self.client, 'BOT_CONFIG_LOCK', self.probe),
                patch.object(self.startup, 'BOT_CONFIG_LOCK', self.probe)]
        for ctx in ctxs:
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_all_three_writers_share_one_lock(self):
        self.assertIs(self.store.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)
        self.assertIs(self.client.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)
        self.assertIs(self.startup.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)

    def test_ui_prefs_reader_holds_the_lock(self):
        self._swap_lock()
        self.store.SettingsStore().ui_prefs()
        self.assertEqual(self.probe.acquires, 1)
        self.assertEqual(self.probe.releases, 1)

    def test_load_prefs_reader_holds_the_lock(self):
        self._swap_lock()
        self.client.load_prefs()
        self.assertEqual(self.probe.acquires, 1)
        self.assertEqual(self.probe.releases, 1)

    def test_startup_reader_holds_the_lock(self):
        self._swap_lock()
        self.write({'crb_ui': {'scheme': 'day'}, 'updates': {'check': True}})
        data = self.startup._load_bot_config()
        self.assertEqual(self.probe.acquires, 1)
        self.assertEqual(self.probe.releases, 1)
        self.assertIn('crb_ui', data)                 # unknown keys survive a read
        self.assertIn('updates', data)

    def test_startup_writer_holds_the_lock(self):
        self._swap_lock()
        self.write({'crb_ui': {'scheme': 'day'}})
        self.startup._set_emulator_config_applied('memu', True)
        # Re-entrant RMW: outer with-lock + inner _load_bot_config() + inner _save_bot_config()
        # all run in the same thread, so the RLock is taken 3 times and released 3 times.
        self.assertEqual(self.probe.acquires, 3)
        self.assertEqual(self.probe.releases, 3)
        self.assertEqual(self.probe.acquires, self.probe.releases, 'lock left held')
        final = self.read()
        self.assertTrue(final['emulator_config_state']['memu'])
        self.assertEqual(final['crb_ui'], {'scheme': 'day'})   # section not lost


class ConcurrentWritersTest(BotConfigFixture):
    """Three RMW writers racing on one file: every section and unknown key must survive."""

    def test_three_sections_concurrent_writes_keep_everything(self):
        self.write({'crb_ui': {'scheme': 'night'},
                    'updates': {'check': True},
                    'emulator_config_state': {},
                    'UNKNOWN_BUT_KEEP_ME': {'note': 'third party'}})
        barrier = threading.Barrier(3, timeout=30)
        errors = []

        def writer(fn):
            try:
                barrier.wait()
                for i in range(20):
                    fn(i)
            except Exception as exc:      # pragma: no cover
                errors.append(repr(exc))

        def ui(i):
            self.store.SettingsStore().save_ui_prefs(scheme=f'day{i}', text_scale=1.0 + i / 10)

        def updates(i):
            self.client.save_prefs(check=bool(i % 2), last_check=float(i))

        def emulator(i):
            self.startup._set_emulator_config_applied('memu', bool(i % 2))

        threads = [threading.Thread(target=writer, args=(ui,)),
                   threading.Thread(target=writer, args=(updates,)),
                   threading.Thread(target=writer, args=(emulator,))]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        self.assertFalse(any(t.is_alive() for t in threads), 'deadlock: a writer never finished')
        self.assertEqual(errors, [])

        final = self.read()
        self.assertIn('crb_ui', final)
        self.assertIn('updates', final)
        self.assertIn('emulator_config_state', final)
        self.assertIn('UNKNOWN_BUT_KEEP_ME', final)          # unknown keys survive
        self.assertTrue(final['crb_ui'].get('scheme', '').startswith('day'))
        self.assertIn('last_check', final['updates'])
        self.assertIn('memu', final['emulator_config_state'])

    def test_reader_never_sees_a_torn_file_while_writers_race(self):
        # A torn read would raise JSONDecodeError; with the lock held across read AND write
        # the reader always sees a complete previous or next state. Tolerated: the file not
        # existing yet (first write creates it) is also a valid complete state.
        self.write({'crb_ui': {'scheme': 'night'}, 'updates': {'check': True}})
        stop = threading.Event()
        torn = []

        def reader():
            while not stop.is_set():
                try:
                    data = self.client.load_prefs()
                except ValueError as exc:
                    torn.append(repr(exc))
                    return

        def ui_writer():
            for i in range(40):
                self.store.SettingsStore().save_ui_prefs(scheme=f'day{i}')

        readers = [threading.Thread(target=reader) for _ in range(3)]
        for t in readers:
            t.start()
        ui_writer()
        stop.set()
        for t in readers:
            t.join(30)
        self.assertEqual(torn, [], 'a reader observed a torn (half-written) file')


class LockBehaviourTest(BotConfigFixture):
    """The lock must survive a failing write and re-enter cleanly."""

    def setUp(self):
        super().setUp()
        self.probe = _CountingLock()
        ctxs = [patch.object(self.store, 'BOT_CONFIG_LOCK', self.probe),
                patch.object(self.client, 'BOT_CONFIG_LOCK', self.probe),
                patch.object(self.startup, 'BOT_CONFIG_LOCK', self.probe)]
        for ctx in ctxs:
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_lock_released_when_write_raises(self):
        self.write({'crb_ui': {}})
        original = self.path.read_text(encoding='utf-8')

        def explode(_obj, **_kw):
            raise RuntimeError('disk full simulation')

        with patch.object(self.store.json, 'dumps', side_effect=explode):
            with self.assertRaises(RuntimeError):
                self.store.SettingsStore().save_ui_prefs(scheme='day')
        self.assertEqual(self.probe.acquires, self.probe.releases,
                         'the lock was left held by the failed writer')
        # The failed RMW never reached write_text: the file is unchanged at this point.
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), {'crb_ui': {}})
        # A second writer completes without hanging and persists its own change.
        self.store.SettingsStore().save_ui_prefs(scheme='day2')
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')),
                         {'crb_ui': {'scheme': 'day2'}})

    def test_nested_rlock_in_the_same_thread_is_legal(self):
        # startup._set_emulator_config_applied() takes the lock and then reads via
        # _load_bot_config(), which (after this hardening) takes the lock again.
        self.write({'crb_ui': {'scheme': 'day'}})
        done = []

        def nested():
            with BOT_CONFIG_LOCK:
                self.startup._load_bot_config()
                done.append(True)

        t = threading.Thread(target=nested)
        t.start()
        t.join(30)
        self.assertFalse(t.is_alive(), 'nested RLock acquire deadlocked')
        self.assertEqual(done, [True])

    def test_lock_is_reentrant_rlock(self):
        self.assertIsInstance(BOT_CONFIG_LOCK, type(threading.RLock()))


if __name__ == '__main__':
    unittest.main()
