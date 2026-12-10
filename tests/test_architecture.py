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

    def test_dotted_module_tier_beats_its_package_tier(self):
        # A package may hold modules of different tiers (core.scheduler is tier 2 while
        # core.fixed_points is tier 1). An exact `pkg.module` entry must win over the package.
        saved = dict(audit.LAYER_OF)
        try:
            audit.LAYER_OF.update({'probe': 1, 'probe.heavy': 3})
            self.assertEqual(audit.layer_of('probe.light'), 1)     # inherits the package tier
            self.assertEqual(audit.layer_of('probe.heavy'), 3)     # exact module wins
            self.assertEqual(audit.layer_of('probe'), 1)
            self.assertIsNone(audit.layer_of('nowhere.at.all'))
        finally:
            audit.LAYER_OF.clear()
            audit.LAYER_OF.update(saved)

    def test_core_package_keeps_the_tiers_of_its_modules(self):
        # Migrated into source/core/, but each module keeps the Dune tier it had before.
        self.assertEqual(audit.layer_of('core'), 1)
        self.assertEqual(audit.layer_of('core.fixed_points'), 1)
        self.assertEqual(audit.layer_of('core.control'), 1)
        self.assertEqual(audit.layer_of('core.scheduler'), 2)
        self.assertEqual(audit.layer_of('core.recovery'), 3)

    def test_vision_package_keeps_the_tiers_of_its_modules(self):
        # The package itself is the lightest member; the two screen readers stay at tier 2.
        self.assertEqual(audit.layer_of('vision'), 1)
        self.assertEqual(audit.layer_of('vision.ocr_regions'), 1)
        self.assertEqual(audit.layer_of('vision.pixel_checks'), 1)
        self.assertEqual(audit.layer_of('vision.autoit_ocr'), 1)
        self.assertEqual(audit.layer_of('vision.vision'), 2)
        self.assertEqual(audit.layer_of('vision.error_popup_watcher'), 2)

    def test_emulator_package_keeps_the_tiers_of_its_modules(self):
        # M2: emulator package = tier 2 (its lightest members); startup stays tier 3.
        self.assertEqual(audit.layer_of('emulator'), 2)
        self.assertEqual(audit.layer_of('emulator.adb'), 2)
        self.assertEqual(audit.layer_of('emulator.zoomnorm'), 2)
        self.assertEqual(audit.layer_of('emulator.ui2_zoom'), 2)
        self.assertEqual(audit.layer_of('emulator.startup'), 3)

    def test_shared_vision_state_is_documented_not_multiply_written(self):
        # Phase 4 ownership contract: BotControl.running / hold_until / worker are written ONLY
        # through the BotControl API (control.py), so they must never appear as shared again.
        # The set below is the remaining shared mutable state accepted by review
        # (reports/STATE_OWNERSHIP_PLAN.md); any NEW shared state fails immediately.
        known_shared_states = {
            'emulator.adb.DEBUG_VISION',
            'emulator.adb._CACHED_TARGET',
            'attack.deploy_zone.ENABLED',
            'core.control.BotControl.paused',
            'core.control.BotControl.stop_requested',
            'main.active_config',
            'main.active_profiles',
            'main.last_profile_switch',
            'main.profile_loot_status',
        }
        findings = audit.state_ownership(MODULES)
        unexpected = [f for f in findings if f['state'] not in known_shared_states]
        self.assertEqual(unexpected, [],
                         f'new shared mutable state written across modules: {unexpected}')


if __name__ == '__main__':
    unittest.main()
