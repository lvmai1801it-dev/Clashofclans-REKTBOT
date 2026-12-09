"""Tests for the audit tool itself: it must actually catch what it claims to catch.

A detector that silently returns nothing is worse than no detector, so these tests feed it
planted duplicates and check it reports them.
"""
import ast
import sys
import unittest
from pathlib import Path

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


if __name__ == '__main__':
    unittest.main()
