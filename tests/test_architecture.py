"""Dune gate: the architecture rules are enforced as a test.

This is the same analysis `tools/audit.py` runs, asserted here so a regression cannot land
without the harness noticing. It only reads source files.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'tools'))

import audit   # noqa: E402

MODULES, SYMBOLS = audit.load_modules()


class DuneTest(unittest.TestCase):
    def test_no_module_level_import_cycles(self):
        cycles = audit.strongly_connected(MODULES)
        self.assertEqual(cycles, [], f'import cycles: {cycles}')

    def test_no_upward_layer_dependencies(self):
        upward = audit.upward_edges(MODULES)
        self.assertEqual(upward, [],
                         'these modules import a higher layer: '
                         + ', '.join(f'{a} -> {b}' for a, b in upward))

    def test_every_source_module_parses(self):
        # load_modules() skips unparsable files, so the count must match the .py count.
        on_disk = {p for p in (ROOT / 'source').rglob('*.py')
                   if '__pycache__' not in p.parts}
        self.assertEqual(len(MODULES), len(on_disk))

    def test_layers_cover_every_top_level_package(self):
        tops = {name.split('.')[0] for name in MODULES}
        unmapped = sorted(t for t in tops if t not in audit.LAYER_OF)
        self.assertEqual(unmapped, [], f'unmapped top-level packages: {unmapped}')

    def test_shared_vision_state_is_documented_not_multiply_written(self):
        # Phase 3 fixed state_ownership() so it catches cross-module attribute/class/container
        # mutations rather than only own-module `global` writes. Lock the exact pre-existing set
        # of shared mutable states; any NEW shared state or new writer fails immediately.
        known_shared_states = {
            'adb.DEBUG_VISION',
            'adb._CACHED_TARGET',
            'attack.deploy_zone.ENABLED',
            'control.BotControl.hold_until',
            'control.BotControl.paused',
            'control.BotControl.running',
            'control.BotControl.stop_requested',
            'control.BotControl.worker',
            'main.active_config',
            'main.active_profiles',
            'main.last_profile_switch',
            'main.loot_full_confirmed_profiles',
            'main.profile_loot_status',
        }
        findings = audit.state_ownership(MODULES)
        unexpected = [f for f in findings if f['state'] not in known_shared_states]
        self.assertEqual(unexpected, [],
                         f'new shared mutable state written across modules: {unexpected}')


if __name__ == '__main__':
    unittest.main()
