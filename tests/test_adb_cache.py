"""Regression tests for adb target/adb-path cache ownership (Phase 4, Batch 2).

No real ADB: the command runner and device probes are mocked. Locks cache hit/miss,
invalidation on host/port/emulator change, reconnect invalidation, and the new
set_cached_target() registration API.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'tools'))

from emulator import adb                          # noqa: E402
from core import control  # noqa: E402

_ORIGINAL_TARGET = adb._CACHED_TARGET


class _RestoreTarget(unittest.TestCase):
    """Every test gets a known cache state and the process-wide values are restored after."""

    def setUp(self):
        adb._CACHED_TARGET = None
        self._saved = (adb._CACHED_TARGET, adb.EMULATOR_HOST, adb.ADB_PORT, adb.EMULATOR_NAME,
                       adb._CACHED_ADB_PATH)
        self.addCleanup(self._restore)

    def _restore(self):
        (adb._CACHED_TARGET, adb.EMULATOR_HOST, adb.ADB_PORT, adb.EMULATOR_NAME,
         adb._CACHED_ADB_PATH) = self._saved


class TargetCacheTest(_RestoreTarget):
    def test_cache_hit_skips_the_device_probe(self):
        adb._CACHED_TARGET = 'emulator-5554'
        with patch.object(adb, 'get_connected_devices',
                          side_effect=AssertionError('probe must not run on a cache hit')):
            self.assertEqual(adb.get_active_target(), 'emulator-5554')

    def test_cache_miss_resolves_and_caches_the_configured_device(self):
        devices = ['127.0.0.1:5555', 'emulator-9999']
        with patch.object(adb, 'get_connected_devices', return_value=devices):
            serial = adb.get_active_target()
        # get_target_addr() is host:port; '127.0.0.1:5555' matches it exactly.
        self.assertEqual(serial, '127.0.0.1:5555')
        self.assertEqual(adb._CACHED_TARGET, '127.0.0.1:5555')      # cached for later calls

    def test_cache_miss_with_no_devices_returns_the_address_uncached(self):
        with patch.object(adb, 'get_connected_devices', return_value=[]):
            serial = adb.get_active_target()
        self.assertEqual(serial, adb.get_target_addr())
        self.assertIsNone(adb._CACHED_TARGET)

    def test_set_cached_target_registers_a_verified_serial(self):
        adb.set_cached_target('emulator-21506')
        self.assertEqual(adb._CACHED_TARGET, 'emulator-21506')
        with patch.object(adb, 'get_connected_devices',
                          side_effect=AssertionError('registered serial must not be probed')):
            self.assertEqual(adb.get_active_target(), 'emulator-21506')


class CacheInvalidationTest(_RestoreTarget):
    def test_host_change_invalidates(self):
        adb._CACHED_TARGET = 'emulator-5554'
        adb.set_host('192.168.1.20')
        self.assertEqual(adb.EMULATOR_HOST, '192.168.1.20')
        self.assertIsNone(adb._CACHED_TARGET)

    def test_empty_host_falls_back_to_loopback(self):
        adb.set_host('   ')
        self.assertEqual(adb.EMULATOR_HOST, '127.0.0.1')

    def test_port_change_invalidates(self):
        adb._CACHED_TARGET = 'emulator-5554'
        adb.set_port('21503')
        self.assertEqual(adb.ADB_PORT, '21503')
        self.assertIsNone(adb._CACHED_TARGET)

    def test_emulator_change_invalidates_and_normalizes_case(self):
        adb._CACHED_TARGET = 'emulator-5554'
        adb.set_emulator('  LDPlayer ')
        self.assertEqual(adb.EMULATOR_NAME, 'ldplayer')
        self.assertIsNone(adb._CACHED_TARGET)

    def test_reconnect_clears_the_cache_first_and_stops_with_the_bot(self):
        adb._CACHED_TARGET = 'emulator-5554'
        calls = []
        with patch.object(adb, '_bot_running', return_value=False), \
             patch.object(adb, '_run_subprocess',
                          side_effect=lambda *_a, **_k: calls.append(1)):
            serial = adb._reconnect('adb', '127.0.0.1:5556', 'offline')
        self.assertIsNone(serial)                       # bot is stopping: give up at once
        self.assertIsNone(adb._CACHED_TARGET)           # cache invalidated before the loop
        self.assertEqual(calls, [])                     # no adb calls issued while stopping


class AdbPathCandidatesTest(unittest.TestCase):
    def test_windows_and_posix_executable_names(self):
        # The search order and the per-OS executable name must survive the Phase 2 move.
        # Only runtime_paths' own os reference is stubbed: patching os.name globally breaks
        # pathlib's WindowsPath/PosixPath dispatch.
        import types
        import utils.runtime_paths as rp
        real_names = [str(c).replace('\\', '/').rsplit('/', 1)[-1] for c in rp.adb_candidates()]
        if os.name == 'nt':
            self.assertTrue(all(name == 'adb.exe' for name in real_names))
        else:
            self.assertTrue(all(name == 'adb' for name in real_names))
        self.assertTrue(len(real_names) >= 5)
        posix_os = types.SimpleNamespace(name='posix', environ=os.environ)
        with patch.object(rp, 'os', posix_os):
            posix_names = [str(c).replace('\\', '/').rsplit('/', 1)[-1]
                           for c in rp.adb_candidates()]
        self.assertTrue(all(name == 'adb' for name in posix_names))

    def test_cached_adb_path_is_resolved_once(self):
        adb._CACHED_ADB_PATH = 'cached\\adb.exe'
        with patch.object(adb, '_require_adb_path',
                          side_effect=AssertionError('cache hit must not re-resolve')):
            self.assertEqual(adb._get_cached_adb_path(), 'cached\\adb.exe')


class StopCheckContractTest(unittest.TestCase):
    def setUp(self):
        control.BotControl.reset_session()
        self.addCleanup(control.BotControl.reset_session)

    def test_check_stop_raises_botstopped_after_request_stop(self):
        adb.check_stop()                                # clean session: silent
        control.BotControl.request_stop()
        with self.assertRaises(control.BotStopped):
            adb.check_stop()


if __name__ == '__main__':
    unittest.main()
