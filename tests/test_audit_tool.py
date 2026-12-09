"""Tests for the audit tool itself: it must actually catch what it claims to catch.

A detector that silently returns nothing is worse than no detector, so these tests feed it
planted duplicates and check it reports them.
"""
import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import audit   # noqa: E402


def first_function(source: str) -> ast.FunctionDef:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            return node
    raise AssertionError('no function in the snippet')


class StructureTokensTest(unittest.TestCase):
    def test_renamed_variables_give_the_same_shape(self):
        a = first_function('def f(alpha, beta):\n'
                           '    total = alpha + beta\n'
                           '    return total * 2\n')
        b = first_function('def g(first, second):\n'
                           '    result = first + second\n'
                           '    return result * 2\n')
        self.assertEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_a_different_constant_is_kept(self):
        a = first_function('def f(x):\n    return x * 2\n')
        b = first_function('def f(x):\n    return x * 3\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_a_different_api_call_is_kept(self):
        a = first_function('def f(v):\n    return v.match_template(1)\n')
        b = first_function('def f(v):\n    return v.match_template_region(1)\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_a_different_operator_is_kept(self):
        a = first_function('def f(a, b):\n    return a + b\n')
        b = first_function('def f(a, b):\n    return a - b\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_renamed_function_keeps_same_structure(self):
        a = first_function('def alpha_fn(x):\n    return x + 1\n')
        b = first_function('def beta_fn(y):\n    return y + 1\n')
        self.assertEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_operand_order_a_minus_b_vs_b_minus_a_differs(self):
        a = first_function('def f(a, b):\n    return a - b\n')
        b = first_function('def g(x, y):\n    return y - x\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_repeated_vs_distinct_variable_a_plus_a_vs_a_plus_b_differs(self):
        a = first_function('def f(a, b):\n    return a + a\n')
        b = first_function('def g(a, b):\n    return a + b\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_swapped_variable_usage_order_differs(self):
        a = first_function('def f(a, b):\n    x = a + 1\n    y = b + 2\n    return x, y\n')
        b = first_function('def g(a, b):\n    x = b + 1\n    y = a + 2\n    return x, y\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_keyword_argument_name_is_kept(self):
        a = first_function('def f(fn):\n    return fn(timeout=1)\n')
        b = first_function('def f(fn):\n    return fn(delay=1)\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_different_global_variable_differs(self):
        a = first_function('def f():\n    global STATE_A\n    STATE_A = 1\n    return STATE_A\n')
        b = first_function('def f():\n    global STATE_B\n    STATE_B = 1\n    return STATE_B\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_different_module_globals_differ(self):
        a = first_function('def f():\n    return FLAG_ONE\n')
        b = first_function('def f():\n    return FLAG_TWO\n')
        self.assertNotEqual(
            audit.structure_tokens(a, module_globals={'FLAG_ONE', 'FLAG_TWO'}),
            audit.structure_tokens(b, module_globals={'FLAG_ONE', 'FLAG_TWO'}),
        )

    def test_different_closures_are_not_equated(self):
        a = first_function('def outer(a, b):\n    return lambda: a\n')
        b = first_function('def outer(a, b):\n    return lambda: b\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

        c = first_function('def outer(a):\n    return lambda: a\n')
        d = first_function('def outer(a):\n    return lambda: GLOBAL_X\n')
        self.assertNotEqual(audit.structure_tokens(c), audit.structure_tokens(d))

    def test_nested_scope_does_not_pollute_parent_scope(self):
        a = first_function(
            'def outer():\n'
            '    def inner():\n'
            '        SECRET = 1\n'
            '        return SECRET\n'
            '    return SECRET + inner()\n'
        )
        b = first_function(
            'def outer():\n'
            '    def inner():\n'
            '        tmp = 1\n'
            '        return tmp\n'
            '    return OTHER_GLOBAL + inner()\n'
        )
        # In both, outer references an unresolved/global name (SECRET vs OTHER_GLOBAL)
        # that must NOT be misclassified as local because inner bound SECRET.
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))
        self.assertIn('N:SECRET:Load', audit.structure_tokens(a))

    def test_assignment_target_relations_differ(self):
        a = first_function('def f(a, b):\n    a, b = b, a\n    return a, b\n')
        b = first_function('def f(a, b):\n    a, b = a, b\n    return a, b\n')
        self.assertNotEqual(audit.structure_tokens(a), audit.structure_tokens(b))

    def test_signature_variants_and_decorators_are_preserved(self):
        posonly = first_function('def f(a, /, b):\n    return a + b\n')
        regular = first_function('def f(a, b):\n    return a + b\n')
        self.assertNotEqual(audit.structure_tokens(posonly), audit.structure_tokens(regular))

        kw1 = first_function('def f(*, flag=1):\n    return flag\n')
        kw2 = first_function('def f(*, mode=1):\n    return mode\n')
        self.assertNotEqual(audit.structure_tokens(kw1), audit.structure_tokens(kw2))

        def1 = first_function('def f(a=1):\n    return a\n')
        def2 = first_function('def f(a=2):\n    return a\n')
        self.assertNotEqual(audit.structure_tokens(def1), audit.structure_tokens(def2))

        dec1 = first_function('@dec_a\ndef f(a):\n    return a\n')
        dec2 = first_function('@dec_b\ndef f(a):\n    return a\n')
        self.assertNotEqual(audit.structure_tokens(dec1), audit.structure_tokens(dec2))

    def test_comprehension_and_local_vs_builtin_and_imported(self):
        c1 = first_function('def f(items):\n    return [x + 1 for x in items]\n')
        c2 = first_function('def g(seq):\n    return [y + 1 for y in seq]\n')
        self.assertEqual(audit.structure_tokens(c1), audit.structure_tokens(c2))

        bi = first_function('def f(x):\n    return len(x)\n')
        loc = first_function('def f(x):\n    len = lambda z: 0\n    return len(x)\n')
        self.assertNotEqual(audit.structure_tokens(bi), audit.structure_tokens(loc))

        imp1 = first_function('def f():\n    import os as m\n    return m.getcwd()\n')
        imp2 = first_function('def f():\n    import sys as m\n    return m.getcwd()\n')
        self.assertNotEqual(audit.structure_tokens(imp1), audit.structure_tokens(imp2))

    def test_analyze_function_and_structure_tokens_are_consistent(self):
        fn = first_function(
            '@dec\n'
            'def f(a, /, b=1, *, kw=2):\n'
            '    c = [i * a for i in range(b)]\n'
            '    return c, kw\n'
        )
        tokens, cc, stmts = audit.analyze_function(fn)
        self.assertEqual(tokens, audit.structure_tokens(fn))
        self.assertEqual(cc, audit.cyclomatic(fn))
        self.assertEqual(stmts, audit.count_statements(fn))


class ComplexityTest(unittest.TestCase):
    def test_straight_line_code_scores_one(self):
        fn = first_function('def f():\n    return 1\n')
        self.assertEqual(audit.cyclomatic(fn), 1)

    def test_each_branch_adds_one(self):
        fn = first_function('def f(x):\n'
                            '    if x:\n        return 1\n'
                            '    for i in x:\n        pass\n'
                            '    return 0\n')
        self.assertEqual(audit.cyclomatic(fn), 3)


class DuplicateDetectionTest(unittest.TestCase):
    def test_identical_functions_are_grouped(self):
        body = ('import numpy as np\n'
                'def a():\n'
                '    x = np.zeros(3)\n'
                '    y = x + 1\n'
                '    if y.any():\n        return y\n'
                '    return x\n'
                'def b():\n'
                '    x = np.zeros(3)\n'
                '    y = x + 1\n'
                '    if y.any():\n        return y\n'
                '    return x\n')
        tree = ast.parse(body)
        symbols = [audit.Symbol(file='synthetic', module='synthetic',
                                qualname=fn.name, kind='function', lineno=fn.lineno,
                                end_lineno=fn.end_lineno, statements=audit.count_statements(fn),
                                tokens=audit.structure_tokens(fn))
                   for fn in tree.body if isinstance(fn, ast.FunctionDef)]
        found = audit.find_duplicates(symbols, 0.9)
        self.assertGreaterEqual(len(found['identical']), 1)


class ModuleGraphTest(unittest.TestCase):
    def test_project_graph_is_acyclic_at_module_level(self):
        modules, _ = audit.load_modules()
        self.assertEqual(audit.strongly_connected(modules), [])

    def test_import_resolution_sees_project_modules_only(self):
        modules, _ = audit.load_modules()
        external = [m for info in modules.values() for m, _l in info.imports
                    if m not in modules]
        self.assertEqual(external, [], f'resolved to unknown modules: {set(external)}')

    def test_lazy_imports_are_not_module_level_edges(self):
        modules, _ = audit.load_modules()
        for info in modules.values():
            lazy = {(target, line) for target, line in info.lazy_imports}
            module_level = {(target, line) for target, line in info.imports}
            self.assertFalse(lazy & module_level)


class DeadCodeClassificationTest(unittest.TestCase):
    def test_launcher_usage_keeps_a_function_alive(self):
        # runtime/run_bot.py calls updates.client.report_started; the audit used to call it dead.
        modules, symbols = audit.load_modules()
        self.assertNotIn('report_started', {d['name'] for d in audit.dead_code(symbols, modules)})

    def test_findings_carry_a_confidence_level(self):
        modules, symbols = audit.load_modules()
        for finding in audit.dead_code(symbols, modules):
            self.assertIn(finding['confidence'], ('confirmed', 'documented'))

    def test_documented_names_come_from_docs(self):
        self.assertIn('read_' + 'attackbar', audit._documented_names())
        self.assertNotIn('zzz_not_a_real_name', audit._documented_names())


class BaselineIdentityTest(unittest.TestCase):
    """The baseline must survive line shifts, or every edit dirties the whole report."""

    def test_a_shifted_line_is_the_same_violation(self):
        self.assertEqual(audit.baseline_key('source/walls.py:444 upgrade_walls (117 dòng)'),
                         audit.baseline_key('source/walls.py:450 upgrade_walls (120 dòng)'))

    def test_duplicate_pairs_ignore_lines_and_percentage(self):
        a = 'source/a.py:10 due <-> source/b.py:20 due (96%)'
        b = 'source/a.py:14 due <-> source/b.py:24 due (92%)'
        self.assertEqual(audit.baseline_key(a), audit.baseline_key(b))

    def test_a_different_function_is_still_new(self):
        old = {'dune.dead-code': ['source/walls.py:10 cost_region_from_add_button']}
        rules = [{'id': 'dune.dead-code',
                  'violations': ['source/walls.py:99 some_new_function']}]
        self.assertEqual(audit.compare_baseline(rules, {'rules': old}),
                         {'dune.dead-code': ['source/walls.py:99 some_new_function']})

    def test_symmetric_duplicate_pairs_match_either_order(self):
        a = 'source/a.py:10 fn_a <-> source/b.py:20 fn_b (95%)'
        b = 'source/b.py:25 fn_b <-> source/a.py:15 fn_a (91%)'
        self.assertEqual(audit.baseline_key(a), audit.baseline_key(b))

    def test_multiset_occurrence_increase_is_caught(self):
        base = {'version': 1, 'rules': {'dune.complex-check': ['a -> b', 'a -> b']}}
        rules = [{
            'id': 'dune.complex-check',
            'severity': 'warn',
            'violations': ['a -> b', 'a -> b', 'a -> b'],
        }]
        ev = audit.evaluate_baseline(rules, base)
        self.assertEqual(ev['new']['dune.complex-check'], ['a -> b'])
        self.assertEqual(ev['blocking']['dune.complex-check'], ['a -> b'])

    def test_worsened_complexity_blocks_while_improved_passes(self):
        base = {
            'version': 2,
            'rules': {
                'dune.complexity': [
                    {'id': 'source/x.py f', 'metrics': {'complexity': 28}, 'count': 1},
                    {'id': 'source/x.py g', 'metrics': {'complexity': 35}, 'count': 1},
                ],
            },
        }
        rules = [{
            'id': 'dune.complexity',
            'severity': 'warn',
            'items': [
                audit._rule_item('source/x.py f', 'source/x.py:10 f (CC=45)',
                                 metrics={'complexity': 45}),
                audit._rule_item('source/x.py g', 'source/x.py:50 g (CC=30)',
                                 metrics={'complexity': 30}),
            ],
            'violations': ['source/x.py:10 f (CC=45)', 'source/x.py:50 g (CC=30)'],
        }]
        ev = audit.evaluate_baseline(rules, base)
        self.assertEqual(len(ev['blocking']['dune.complexity']), 1)
        self.assertIn('CC 28 -> 45', ev['blocking']['dune.complexity'][0])
        self.assertEqual(len(ev['improved']['dune.complexity']), 1)

    def test_info_severity_never_blocks(self):
        base = {'version': 2, 'rules': {'dune.lazy-import': []}}
        rules = [{
            'id': 'dune.lazy-import',
            'severity': 'info',
            'items': [audit._rule_item('a -> b', 'a -> b (dòng 10)')],
            'violations': ['a -> b (dòng 10)'],
        }]
        ev = audit.evaluate_baseline(rules, base)
        self.assertEqual(ev['blocking'], {})
        self.assertEqual(ev['new']['dune.lazy-import'], ['a -> b (dòng 10)'])


class BaselineIntegrityAndTruncationTest(unittest.TestCase):
    def test_missing_corrupt_and_invalid_schema_baselines_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            reports = tmp_path / 'reports'
            missing = tmp_path / 'missing.json'
            corrupt = tmp_path / 'corrupt.json'
            corrupt.write_text('{bad json', encoding='utf-8')
            bad_ver = tmp_path / 'bad_ver.json'
            bad_ver.write_text(json.dumps({'version': 99, 'rules': {}}), encoding='utf-8')
            bad_rules = tmp_path / 'bad_rules.json'
            bad_rules.write_text(json.dumps({'version': 2, 'rules': []}), encoding='utf-8')

            with patch.object(audit, 'load_modules', return_value=({}, [])), \
                 patch.object(audit, '_documented_names', return_value=set()):
                self.assertNotEqual(
                    audit.main(['--baseline', str(missing), '--reports', str(reports)]), 0)
                self.assertFalse(missing.exists())
                self.assertNotEqual(
                    audit.main(['--baseline', str(corrupt), '--reports', str(reports)]), 0)
                self.assertNotEqual(
                    audit.main(['--baseline', str(bad_ver), '--reports', str(reports)]), 0)
                self.assertNotEqual(
                    audit.main(['--baseline', str(bad_rules), '--reports', str(reports)]), 0)

    def test_findings_beyond_display_caps_are_not_truncated_in_gate_or_json(self):
        # > 200 complexity violations and > 65 near-duplicate pairs must all reach JSON & gate.
        syms = []
        for idx in range(210):
            syms.append(audit.Symbol(
                file='source/synth.py', module='synth', qualname=f'fn_{idx}',
                kind='function', lineno=idx + 1, end_lineno=idx + 2,
                complexity=30, statements=16,
                tokens=[f'T{k}' for k in range(15)] + [f'U{idx % 75}'],
            ))
        # Build 70 distinct near-duplicate pairs by creating 12 functions sharing base tokens
        # with >= 12/15 = 80%... use 19 shared + 1 unique -> 19/20 = 95% (C(12,2) = 66 pairs!).
        near_syms = []
        for idx in range(12):
            near_syms.append(audit.Symbol(
                file='source/near_synth.py', module='near_synth', qualname=f'nfn_{idx}',
                kind='function', lineno=idx + 1, end_lineno=idx + 20,
                complexity=1, statements=20,
                tokens=[f'CORE_{k}' for k in range(19)] + [f'UNIQ_{idx}'],
            ))
        dups = audit.find_duplicates(near_syms, 0.85)
        self.assertEqual(len(dups['near']), 66)  # > old 60 cap

        rules = audit.architecture_rules({}, syms, dups, [], [], [])
        cc_rule = next(r for r in rules if r['id'] == 'dune.complexity')
        self.assertEqual(cc_rule['count'], 210)
        self.assertEqual(len(cc_rule['violations']), 210)  # > old 200 cap

        base = {'version': 2, 'rules': {'dune.complexity': [], 'dune.near-duplicate': []}}
        blocking = audit.compare_baseline(rules, base)
        self.assertEqual(len(blocking['dune.complexity']), 210)
        self.assertEqual(len(blocking['dune.near-duplicate']), 66)

    def test_exact_and_renamed_duplicates_are_gated(self):
        body = (
            'def fn_one(a, b):\n    x = a + 1\n    y = x * b\n    return y + 2\n'
            'def fn_two(p, q):\n    m = p + 1\n    n = m * q\n    return n + 2\n'
        )
        tree = ast.parse(body)
        syms = [audit.Symbol(file='source/s.py', module='s', qualname=fn.name,
                             kind='function', lineno=fn.lineno, end_lineno=fn.end_lineno,
                             statements=audit.count_statements(fn),
                             tokens=audit.structure_tokens(fn))
                for fn in tree.body if isinstance(fn, ast.FunctionDef)]
        with patch.object(audit, '_function_text',
                          side_effect=lambda s, *_a: ast.unparse(tree.body[0 if s.qualname == 'fn_one' else 1])):
            dups = audit.find_duplicates(syms, 0.85)
        self.assertEqual(len(dups['renamed']), 1)
        rules = audit.architecture_rules({}, syms, dups, [], [], [])
        blocking = audit.compare_baseline(rules, {'version': 2, 'rules': {}})
        self.assertIn('dune.renamed-duplicate', blocking)


class BlockDuplicateDetectionTest(unittest.TestCase):
    def _modules_from_code(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mods = {}
            for rel, code in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding='utf-8')
                tree = ast.parse(code, filename=str(p))
                mname = rel.replace('/', '.').removesuffix('.py')
                info = audit.ModuleInfo(name=mname, path=p, rel=rel, tree=tree)
                mods[mname] = info
            return audit.find_block_duplicates(mods, min_stmts=4, min_nodes=25, min_similarity=0.85)

    def test_detects_exact_renamed_intra_and_inline_clones(self):
        code = (
            'def fn_alpha(x, y):\n'
            '    a = x * 2 + 1\n'
            '    b = y * 3 + 2\n'
            '    c = (a + b) * 5\n'
            '    d = c + 7\n'
            '    return d\n'
            '\n'
            'def fn_beta(p, q):\n'
            '    u = p * 2 + 1\n'
            '    v = q * 3 + 2\n'
            '    w = (u + v) * 5\n'
            '    z = w + 7\n'
            '    return z * 10\n'
        )
        res = self._modules_from_code({'source/synth_blk.py': code})
        self.assertIn('RENAMED_BLOCK', {g['clone_kind'] for g in res['groups']})

        code_exact = (
            'def fn_one(x, y):\n'
            '    a = x * 2 + 1\n'
            '    b = y * 3 + 2\n'
            '    c = (a + b) * 5\n'
            '    d = c + 7\n'
            '    return d\n'
            '\n'
            'def fn_two(x, y):\n'
            '    a = x * 2 + 1\n'
            '    b = y * 3 + 2\n'
            '    c = (a + b) * 5\n'
            '    d = c + 7\n'
            '    return d * 9\n'
        )
        res_exact = self._modules_from_code({'source/synth_exact.py': code_exact})
        self.assertIn('EXACT_BLOCK', {g['clone_kind'] for g in res_exact['groups']})

        code_inline = (
            'def helper_fn(x, y):\n'
            '    a = x * 2 + 1\n'
            '    b = y * 3 + 2\n'
            '    c = (a + b) * 5\n'
            '    return c + 7\n'
            '\n'
            'def big_fn(p, q, flag):\n'
            '    if flag:\n'
            '        p = p + 1\n'
            '    u = p * 2 + 1\n'
            '    v = q * 3 + 2\n'
            '    w = (u + v) * 5\n'
            '    return w + 7\n'
        )
        res_inline = self._modules_from_code({'source/synth_inl.py': code_inline})
        self.assertIn('INLINE_FUNCTION_CLONE', {g['clone_kind'] for g in res_inline['groups']})

        code_intra = (
            'def repeated(buf):\n'
            '    val = buf.read(4) + 10\n'
            '    scaled = val * 3 - 2\n'
            '    buf.write(scaled + 5)\n'
            '    buf.flush()\n'
            '    other = buf.read(4) + 10\n'
            '    scaled2 = other * 3 - 2\n'
            '    buf.write(scaled2 + 5)\n'
            '    buf.flush()\n'
            '    return buf\n'
        )
        res_intra = self._modules_from_code({'source/synth_intra.py': code_intra})
        self.assertIn('INTRA_FUNCTION_CLONE', {g['clone_kind'] for g in res_intra['groups']})

    def test_if_else_branches_are_not_stitched_together(self):
        code = (
            'def branched(flag, x):\n'
            '    if flag:\n'
            '        a = x + 1\n'
            '        b = a * 2\n'
            '    else:\n'
            '        c = x + 3\n'
            '        d = c * 4\n'
            '    return x\n'
            '\n'
            'def copy_branched(flag, y):\n'
            '    a = y + 1\n'
            '    b = a * 2\n'
            '    c = y + 3\n'
            '    d = c * 4\n'
            '    return y\n'
        )
        res = self._modules_from_code({'source/synth_branch.py': code})
        self.assertEqual(res['groups'], [])

    def test_near_block_and_gui_boilerplate_classification(self):
        code = (
            'def build_a(parent):\n'
            '    w = QWidget(parent)\n'
            '    lay = QVBoxLayout(w)\n'
            '    lay.setContentsMargins(4, 4, 4, 4)\n'
            '    lay.addWidget(QLabel("A"))\n'
            '    return w\n'
            '\n'
            'def build_b(parent):\n'
            '    w = QWidget(parent)\n'
            '    lay = QVBoxLayout(w)\n'
            '    lay.setContentsMargins(4, 4, 4, 4)\n'
            '    lay.addWidget(QLabel("B"))\n'
            '    return w\n'
        )
        res = self._modules_from_code({'source/crb/synth_ui.py': code})
        self.assertTrue(any(g['classification'] == 'GUI_BOILERPLATE' for g in res['groups']))
        self.assertFalse(any(g['classification'] == 'TRUE_CLONE' for g in res['groups']))


class StateOwnershipDetectionTest(unittest.TestCase):
    def _mods(self, files: dict[str, str]) -> dict[str, audit.ModuleInfo]:
        mods = {}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parsed = []
            for mname, code in files.items():
                p = root / (mname.replace('.', '/') + '.py')
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding='utf-8')
                tree = ast.parse(code, filename=str(p))
                parsed.append((p, mname, tree))
            known = set(files.keys()) | {''}
            for p, mname, tree in parsed:
                info = audit.ModuleInfo(name=mname, path=p, rel=mname + '.py', tree=tree)
                audit._classify_module_imports(info, known)
                for node in tree.body:
                    if isinstance(node, (ast.Assign, ast.AnnAssign)):
                        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                        for t in targets:
                            if isinstance(t, ast.Name):
                                info.module_globals.add(t.id)
                mods[mname] = info
        return mods

    def test_detects_two_modules_writing_same_state_across_mutation_patterns(self):
        mods = self._mods({
            'owner_mod': (
                'COUNTER = 0\n'
                'CACHE = {}\n'
                'ITEMS = []\n'
                'SEEN = set()\n'
                'class SharedCfg:\n'
                '    flag = False\n'
                'def bump():\n'
                '    global COUNTER\n'
                '    COUNTER += 1\n'
            ),
            'writer_attr': (
                'import owner_mod as om\n'
                'def mutate():\n'
                '    om.COUNTER += 1\n'
                '    om.CACHE["k"] = 1\n'
                '    del om.CACHE["k"]\n'
                '    om.CACHE.update({"a": 2})\n'
                '    om.ITEMS.append(10)\n'
                '    om.SEEN.add("x")\n'
                '    om.SharedCfg.flag = True\n'
            ),
            'reader_mod': (
                'from owner_mod import SharedCfg\n'
                'import owner_mod\n'
                'def read_only():\n'
                '    return owner_mod.COUNTER, SharedCfg.flag\n'
            ),
        })
        res = audit.analyze_state_ownership(mods)
        by_state = {r['state']: r for r in res['shared']}
        self.assertIn('owner_mod.COUNTER', by_state)
        self.assertEqual(by_state['owner_mod.COUNTER']['confirmed_writers'], ['owner_mod', 'writer_attr'])
        self.assertEqual(by_state['owner_mod.COUNTER']['readers'], ['reader_mod'])
        for expected_state in ('owner_mod.CACHE', 'owner_mod.ITEMS', 'owner_mod.SEEN',
                               'owner_mod.SharedCfg.flag'):
            self.assertIn(expected_state, by_state)
            self.assertIn('writer_attr', by_state[expected_state]['confirmed_writers'])

    def test_config_ownership_distinguishes_readers_from_key_and_json_writers(self):
        mods = self._mods({
            'cfg_a': (
                'def f(cfg):\n'
                '    x = cfg.get("MY_KEY")\n'
                '    cfg["WRITE_KEY"] = 1\n'
                '    open("config.json", "w").write("{}")\n'
                '    return x\n'
            ),
            'cfg_b': (
                'def g(cfg):\n'
                '    y = cfg.get("MY_KEY")\n'
                '    cfg["WRITE_KEY"] = 2\n'
                '    open("config.json", "w").write("{}")\n'
                '    return y\n'
            ),
        })
        for m in mods.values():
            m.config_keys = audit.collect_config_keys(m.tree)
        details = audit.config_ownership_details(mods)
        self.assertEqual(details['shared_readers'], [{'key': 'MY_KEY', 'readers': ['cfg_a', 'cfg_b']}])
        self.assertEqual(details['shared_key_writers'], [{'key': 'WRITE_KEY', 'writers': ['cfg_a', 'cfg_b']}])
        self.assertEqual(details['shared_json_writers'][0]['file'], 'config.json')
        self.assertEqual(details['shared_json_writers'][0]['writers'], ['cfg_a', 'cfg_b'])


class DependencyGraphClassificationTest(unittest.TestCase):
    def test_classifies_if_try_type_checking_relative_alias_platform_and_lazy_imports(self):
        files = {
            'pkg': '',
            'pkg.helper': 'X = 1\n',
            'pkg.opt': 'Y = 2\n',
            'pkg.win': 'Z = 3\n',
            'pkg.typed': 'T = int\n',
            'pkg.late': 'L = 4\n',
            'pkg.main': (
                'import sys\n'
                'from typing import TYPE_CHECKING\n'
                'from . import helper as h\n'
                'if TYPE_CHECKING:\n'
                '    from pkg import typed\n'
                'if sys.platform == "win32":\n'
                '    import pkg.win as win_mod\n'
                'try:\n'
                '    import pkg.opt\n'
                'except ImportError:\n'
                '    pass\n'
                'def run():\n'
                '    from . import late\n'
                '    return h.X, late.L\n'
            ),
        }
        mods = {}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parsed = []
            for mname, code in files.items():
                p = root / (mname.replace('.', '/') + '.py')
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding='utf-8')
                parsed.append((p, mname, ast.parse(code, filename=str(p))))
            known = set(files.keys()) | {''}
            for p, mname, tree in parsed:
                info = audit.ModuleInfo(name=mname, path=p, rel=mname + '.py', tree=tree)
                audit._classify_module_imports(info, known)
                mods[mname] = info

        main_info = mods['pkg.main']
        mod_targets = {m for m, _ in main_info.imports}
        lazy_targets = {m for m, _ in main_info.lazy_imports}
        tc_targets = {m for m, _ in main_info.type_checking_imports}
        self.assertEqual(mod_targets, {'pkg', 'pkg.helper', 'pkg.win', 'pkg.opt'})
        self.assertEqual(lazy_targets, {'pkg', 'pkg.late'})
        self.assertEqual(tc_targets, {'pkg', 'pkg.typed'})
        cond_kinds = {c['kind'] for c in main_info.conditional_imports}
        self.assertEqual(cond_kinds, {'platform', 'optional'})


if __name__ == '__main__':
    unittest.main()
