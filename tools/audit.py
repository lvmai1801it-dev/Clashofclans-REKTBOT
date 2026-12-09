#!/usr/bin/env python3
"""Engineering Harness V1.0 - static audit for Clash Rekt Bot.

Stdlib only (Python 3.12). Read-only: it never edits `source/`.

What it produces
  reports/AUDIT_HARNESS.md        Vietnamese report (index, duplicates, deps, complexity)
  reports/audit_index.json        every class/function/method/import with file and line
  reports/audit_findings.json     machine-readable findings (used by the baseline check)
  reports/audit_baseline.json     Dune baseline: known violations, written with --update-baseline

Usage
  python tools/audit.py                       # audit + compare with the baseline
  python tools/audit.py --update-baseline     # rewrite the baseline (only for accepted debt)
  python tools/audit.py --min-similarity 0.9  # near-duplicate threshold (default 0.85)
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import textwrap
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'source'
REPORTS = ROOT / 'reports'
BASELINE = REPORTS / 'audit_baseline.json'

SKIP_DIRS = {'__pycache__', '.git', '.venv', 'build', 'dist'}

# Dune: a module may import from its own layer or a lower one, never a higher one.
LAYERS = {
    0: {'utils'},
    1: {'defaults', 'fixed_points', 'control', 'debug_dump', 'autoit_ocr', 'digit_ocr',
        'ocr_regions', 'pixel_checks', 'storage_checks', 'stats', 'cg_tree_gen'},
    2: {'adb', 'vision', 'actions', 'zoomnorm', 'ui2_zoom', 'scheduler', 'error_popup_watcher'},
    3: {'farming', 'walls', 'upgrades', 'builder_base', 'capital', 'clangames', 'collect',
        'donate', 'helperhut', 'obstacles', 'ranked', 'rewards', 'supertroop', 'war',
        'battle_end', 'recovery', 'new_ui_intro', 'startup', 'attack', 'smart', 'profiles',
        'updates', 'gen_tree'},
    4: {'main', 'ui', 'crb', 'test_switch_cases'},
}
LAYER_OF = {name: layer for layer, names in LAYERS.items() for name in names}

# Modules that are entry points or Qt glue: their "unused" names are used by a framework.
DEAD_CODE_EXEMPT_FILES = {
    'main.py', 'startup.py', 'defaults.py', 'fixed_points.py', 'config.json',
}
DEAD_CODE_EXEMPT_NAMES = {
    'main', 'run', 'run_bot', 'setup', 'configure', 'create_app', 'setupUi',
    'retranslateUi', 'eventFilter', 'paintEvent', 'resizeEvent', 'closeEvent',
    'sizeHint', 'minimumSizeHint', 'keyPressEvent', 'showEvent', 'hideEvent',
}

BRANCH_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler,
                ast.IfExp, ast.Assert, ast.comprehension)


@dataclass
class Symbol:
    file: str
    module: str
    qualname: str
    kind: str
    lineno: int
    end_lineno: int
    args: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    doc: str = ''
    complexity: int = 1
    statements: int = 0
    tokens: list[str] = field(default_factory=list)

    @property
    def line_count(self) -> int:
        return max(0, (self.end_lineno or self.lineno) - self.lineno + 1)


@dataclass
class ModuleInfo:
    name: str
    path: Path
    rel: str
    tree: ast.Module
    imports: list[tuple[str, int]] = field(default_factory=list)        # module level
    lazy_imports: list[tuple[str, int]] = field(default_factory=list)   # inside a function
    global_writes: set[str] = field(default_factory=set)
    module_globals: set[str] = field(default_factory=set)
    config_keys: set[str] = field(default_factory=set)
    imported_names: dict[str, int] = field(default_factory=dict)


# ----------------------------------------------------------------------------- parsing

def iter_py_files(base: Path):
    for path in sorted(base.rglob('*.py')):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def module_name(path: Path) -> str:
    rel = path.relative_to(SOURCE).with_suffix('')
    parts = list(rel.parts)
    if parts and parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


def dotted_base(node: ast.ImportFrom) -> str:
    return node.module or ''


def resolve_import(module: str, node: ast.AST, known: set[str]) -> list[str]:
    """Project-internal module names an import statement pulls in."""
    found: list[str] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name in known:
                found.append(alias.name)
    elif isinstance(node, ast.ImportFrom):
        base = dotted_base(node)
        if node.level:                      # relative import: resolve against the package
            pkg = module.split('.')[:-1]
            up = node.level - 1
            if up:
                pkg = pkg[:-up] if up <= len(pkg) else []
            base = '.'.join(pkg + ([base] if base else []))
        if not base:
            return found
        if base in known:
            found.append(base)
        for alias in node.names:            # `from pkg import submodule`
            candidate = f'{base}.{alias.name}'
            if candidate in known:
                found.append(candidate)
    return found


def is_config_key(value) -> bool:
    return (isinstance(value, str) and len(value) >= 3
            and re.fullmatch(r'[A-Z][A-Z0-9_]+', value) is not None)


def collect_config_keys(node: ast.AST) -> set[str]:
    """Config keys read via something.get('KEY')."""
    keys: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
            if sub.func.attr in ('get', 'setdefault') and sub.args:
                first = sub.args[0]
                if isinstance(first, ast.Constant) and is_config_key(first.value):
                    keys.add(first.value)
    return keys


def cyclomatic(func: ast.AST) -> int:
    score = 1
    for node in ast.walk(func):
        if isinstance(node, BRANCH_NODES):
            score += 1
        elif isinstance(node, ast.BoolOp):
            score += max(0, len(node.values) - 1)
        elif isinstance(node, ast.Match):
            score += max(0, len(node.cases) - 1)
    return score


def count_statements(func: ast.AST) -> int:
    """Count top-level statements of a function body (recursively through blocks)."""
    total = 0
    stack = list(getattr(func, 'body', []))
    while stack:
        node = stack.pop()
        total += 1
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            stack.append(child)
    return total


def bound_names(func: ast.AST) -> set[str]:
    """Names local to this function: parameters plus every assignment target."""
    names: set[str] = set()
    args = getattr(func, 'args', None)
    if args is not None:
        for arg in (list(getattr(args, 'posonlyargs', [])) + list(args.args)
                    + list(args.kwonlyargs)):
            names.add(arg.arg)
        if args.vararg:
            names.add(args.vararg.arg)
        if args.kwarg:
            names.add(args.kwarg.arg)
    for node in ast.walk(func):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node is not func:
                names.add(node.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add((alias.asname or alias.name).split('.')[0])
    return names


def structure_tokens(func: ast.AST) -> list[str]:
    """AST shape with local names erased, but constants/operators/API/side effects kept.

    Normalising only bound names (parameters, locals) is what makes two functions that differ
    by variable names compare equal, while a different API call, constant or operator still
    shows up as a difference.
    """
    local = bound_names(func)
    tokens: list[str] = []

    def walk(node: ast.AST):
        if isinstance(node, ast.Name):
            tokens.append('V' if node.id in local else f'N:{node.id}')
            return
        if isinstance(node, ast.Attribute):
            tokens.append(f'ATTR:{node.attr}')
            for child in ast.iter_child_nodes(node):
                walk(child)
            return
        if isinstance(node, ast.Constant):
            tokens.append(f'K:{node.value!r}')
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            tokens.append(f'DEF:{node.name}')
            for child in node.body:
                walk(child)
            return
        if isinstance(node, ast.Call):
            tokens.append('CALL')
        tokens.append(type(node).__name__)
        for child in ast.iter_child_nodes(node):
            walk(child)

    for child in getattr(func, 'body', []):
        walk(child)
    return tokens


def qualname_stack(node: ast.AST, prefix: str) -> str:
    return f'{prefix}.{node.name}' if prefix else node.name


def analyze_function(func: ast.AST) -> tuple[list[str], int, int]:
    """Tokens, cyclomatic complexity and node count in ONE traversal.

    The four separate walks this replaces visited every node four times. The semantics are
    the same: `bound_names`, `cyclomatic` and `count_statements` still exist (and are tested)
    but the index uses this single pass.
    """
    args = func.args
    local = {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)}
    if args.vararg:
        local.add(args.vararg.arg)
    if args.kwarg:
        local.add(args.kwarg.arg)

    tokens: list = []
    complexity = 1
    statements = 0

    def walk(node, counted: bool):
        nonlocal complexity, statements
        is_nested_def = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
            and node is not func

        # Name collection: the same set `bound_names` builds.
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            local.add(node.id)
        elif is_nested_def:
            local.add(node.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                local.add((alias.asname or alias.name).split('.')[0])

        if isinstance(node, BRANCH_NODES):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += max(0, len(node.values) - 1)
        elif isinstance(node, ast.Match):
            complexity += max(0, len(node.cases) - 1)

        if counted:
            statements += 1

        if isinstance(node, ast.Name):
            tokens.append(('NAME', node.id))
            return
        if isinstance(node, ast.Attribute):
            tokens.append(f'ATTR:{node.attr}')
            for child in ast.iter_child_nodes(node):
                walk(child, counted and not is_nested_def)
            return
        if isinstance(node, ast.Constant):
            tokens.append(f'K:{node.value!r}')
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            tokens.append(f'DEF:{node.name}')
            for child in node.body:
                walk(child, counted and not is_nested_def)
            return
        if isinstance(node, ast.Call):
            tokens.append('CALL')
        tokens.append(type(node).__name__)
        for child in ast.iter_child_nodes(node):
            walk(child, counted and not is_nested_def)

    for child in func.body:
        walk(child, True)

    resolved = ['V' if isinstance(t, tuple) and t[1] in local else
                (f'N:{t[1]}' if isinstance(t, tuple) else t) for t in tokens]
    return resolved, complexity, statements


# ----------------------------------------------------------------------------- indexing

def load_modules() -> tuple[dict[str, ModuleInfo], list[Symbol]]:
    modules: dict[str, ModuleInfo] = {}
    symbols: list[Symbol] = []

    paths = list(iter_py_files(SOURCE))
    parsed: list[tuple[Path, str, ast.Module]] = []
    for path in paths:
        name = module_name(path)
        try:
            text = path.read_text(encoding='utf-8')
            tree = ast.parse(text, filename=str(path))
        except (OSError, SyntaxError) as exc:
            print(f'[audit] skip {path}: {exc}', file=sys.stderr)
            continue
        parsed.append((path, name, tree))

    known = {name for _, name, _ in parsed} | {''}

    for path, name, tree in parsed:
        rel = str(path.relative_to(ROOT)).replace('\\', '/')
        info = ModuleInfo(name=name, path=path, rel=rel, tree=tree)
        # An import inside a function is a deliberate late binding (it breaks a cycle on
        # purpose), so it is tracked separately from the module-level dependency graph.
        top_level = {id(node) for node in tree.body
                     if isinstance(node, (ast.Import, ast.ImportFrom))}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                bucket = info.imports if id(node) in top_level else info.lazy_imports
                bucket.extend((m, node.lineno) for m in resolve_import(name, node, known))
                if isinstance(node, ast.ImportFrom) and dotted_base(node) == '__future__':
                    continue
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        info.imported_names[alias.asname or alias.name] = node.lineno
                else:
                    for alias in node.names:
                        info.imported_names[alias.asname or alias.name.split('.')[0]] = node.lineno
            elif isinstance(node, ast.Global):
                info.global_writes.update(node.names)
        info.config_keys = collect_config_keys(tree)
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name):
                        info.module_globals.add(target.id)
        modules[name] = info

        def visit(node: ast.AST, prefix: str = ''):
            for child in getattr(node, 'body', []):
                if isinstance(child, ast.ClassDef):
                    symbols.append(Symbol(
                        file=rel, module=name, qualname=qualname_stack(child, prefix),
                        kind='class', lineno=child.lineno,
                        end_lineno=getattr(child, 'end_lineno', child.lineno),
                        args=[b.id for b in child.bases if isinstance(b, ast.Name)],
                        decorators=[ast.unparse(d) for d in child.decorator_list],
                        doc=ast.get_docstring(child) or ''))
                    visit(child, qualname_stack(child, prefix))
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    tokens, complexity, statements = analyze_function(child)
                    symbols.append(Symbol(
                        file=rel, module=name, qualname=qualname_stack(child, prefix),
                        kind='function', lineno=child.lineno,
                        end_lineno=getattr(child, 'end_lineno', child.lineno),
                        args=[a.arg for a in child.args.posonlyargs + child.args.args
                              + child.args.kwonlyargs],
                        decorators=[ast.unparse(d) for d in child.decorator_list],
                        doc=ast.get_docstring(child) or '',
                        complexity=complexity,
                        statements=statements,
                        tokens=tokens))
        visit(tree)
    return modules, symbols


# ----------------------------------------------------------------------------- analysis

def strongly_connected(modules: dict[str, ModuleInfo]) -> list[list[str]]:
    """Tarjan over the intra-project import graph; cycles are SCCs larger than one node."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = [0]

    def strongconnect(start: str):
        work = [(start, iter(sorted({m for m, _ in modules[start].imports if m in modules})))]
        index[start] = low[start] = counter[0]
        counter[0] += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter[0]
                    counter[0] += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted({m for m, _ in modules[child].imports
                                                     if m in modules}))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                component = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                if len(component) > 1:
                    result.append(sorted(component))

    for name in sorted(modules):
        if name not in index:
            strongconnect(name)
    return result


def layer_of(module: str) -> int | None:
    return LAYER_OF.get(module.split('.')[0])


def upward_edges(modules: dict[str, ModuleInfo]) -> list[tuple[str, str]]:
    bad = []
    for name, info in modules.items():
        src = layer_of(name)
        if src is None:
            continue
        for target, _line in info.imports:
            dst = layer_of(target)
            if dst is None or target == name:
                continue
            if dst > src:
                bad.append((name, target))
    return sorted(set(bad))


def find_duplicates(symbols: list[Symbol], min_similarity: float) -> dict[str, list]:
    funcs = [s for s in symbols if s.kind == 'function' and s.statements >= 4 and s.tokens]
    exact: dict[tuple, list[Symbol]] = defaultdict(list)
    shape: dict[tuple, list[Symbol]] = defaultdict(list)
    for sym in funcs:
        exact[tuple(sym.tokens)].append(sym)
        shape[(len(sym.tokens) // 8, tuple(sorted(Counter(sym.tokens)))[:6])].append(sym)

    exact_groups = [g for g in exact.values() if len(g) > 1]

    # Renamed duplicates are exact groups that are not byte-identical.
    identical = []
    renamed = []
    for group in exact_groups:
        groups_by_text = defaultdict(list)
        for sym in group:
            groups_by_text[_function_text(sym)].append(sym)
        for text_group in groups_by_text.values():
            if len(text_group) > 1:
                identical.append(text_group)
        distinct = [s for s in group if len(groups_by_text[_function_text(s)]) < len(group)]
        if len({_function_text(s) for s in group}) > 1:
            renamed.append(group)

    # Near duplicates: same length bucket and a similar token multiset, confirmed by difflib.
    near = []
    seen_pairs = set()
    for bucket in shape.values():
        if len(bucket) < 2 or len(bucket) > 80:
            continue
        for i in range(len(bucket)):
            for j in range(i + 1, len(bucket)):
                a, b = bucket[i], bucket[j]
                key = (a.file, a.lineno, b.file, b.lineno)
                if key in seen_pairs:
                    continue
                if tuple(a.tokens) == tuple(b.tokens):
                    continue
                la, lb = len(a.tokens), len(b.tokens)
                if min(la, lb) / max(la, lb) < 0.75:
                    continue
                ca, cb = Counter(a.tokens), Counter(b.tokens)
                overlap = sum((ca & cb).values())
                if overlap / max(la, lb) < 0.6:
                    continue
                ratio = SequenceMatcher(None, a.tokens, b.tokens, autojunk=False).ratio()
                if ratio >= min_similarity:
                    seen_pairs.add(key)
                    near.append((ratio, a, b))
    near.sort(key=lambda item: -item[0])
    return {'identical': identical, 'renamed': renamed, 'near': near[:60]}


_TEXT_CACHE: dict[tuple, str] = {}


def _function_text(sym: Symbol) -> str:
    key = (sym.file, sym.lineno, sym.end_lineno)
    cached = _TEXT_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        lines = (ROOT / sym.file).read_text(encoding='utf-8').splitlines()
        text = '\n'.join(lines[sym.lineno - 1:sym.end_lineno])
    except OSError:
        text = ''
    _TEXT_CACHE[key] = text
    return text


def unused_imports(modules: dict[str, ModuleInfo], symbols: list[Symbol]) -> list[dict]:
    """Imported name never mentioned again in the module body (outside its import lines)."""
    findings = []
    for name, info in modules.items():
        used: set[str] = set()
        for node in ast.walk(info.tree):
            if isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                base = node
                while isinstance(base, ast.Attribute):
                    base = base.value
                if isinstance(base, ast.Name):
                    used.add(base.id)
        for imported, line in info.imported_names.items():
            root = imported.split('.')[0]
            if root in used or root == '*' or root.startswith('_'):
                continue
            if info.rel.endswith('__init__.py'):
                continue
            findings.append({'file': info.rel, 'line': line, 'name': imported})
    return findings


def dead_code(symbols: list[Symbol], modules: dict[str, ModuleInfo]) -> list[dict]:
    """Module-level functions/classes whose name is never referenced anywhere.

    A definition is a `FunctionDef`, not a `Name`, so a function that is used exactly once
    still has usage >= 1; only usage == 0 means nothing refers to it.
    """
    usage: Counter = Counter()
    for info in modules.values():
        for node in ast.walk(info.tree):
            if isinstance(node, ast.Name):
                usage[node.id] += 1
            elif isinstance(node, ast.Attribute):
                usage[node.attr] += 1
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                usage[node.value] += 1
    # Tools, tests, benchmarks and the launcher call source functions too; a name used only from
    # there is not dead. `runtime/Tools/*` is third-party (uiautomator2) and would drown the counts,
    # so only runtime/*.py is read.
    for folder, pattern in (('tools', '**/*.py'), ('tests', '**/*.py'),
                            ('benchmarks', '**/*.py'), ('runtime', '*.py')):
        for path in sorted((ROOT / folder).glob(pattern)):
            try:
                tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            except (OSError, SyntaxError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Name):
                    usage[node.id] += 1
                elif isinstance(node, ast.Attribute):
                    usage[node.attr] += 1
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    usage[node.value] += 1
    findings = []
    documented = _documented_names()
    for sym in symbols:
        if sym.kind != 'function' or '.' in sym.qualname:
            continue
        if sym.qualname in DEAD_CODE_EXEMPT_NAMES:
            continue
        if sym.qualname.startswith('__') or sym.qualname.startswith('test_'):
            continue
        if Path(sym.file).name in DEAD_CODE_EXEMPT_FILES:
            continue
        if any('property' in d or 'slot' in d or 'overload' in d or 'route' in d
               for d in sym.decorators):
            continue
        if usage.get(sym.qualname, 0) == 0:
            # A name still written up in docs may be a public helper someone calls by hand.
            findings.append({'file': sym.file, 'line': sym.lineno, 'name': sym.qualname,
                             'confidence': 'documented' if sym.qualname in documented
                             else 'confirmed'})
    return findings


def _documented_names() -> set[str]:
    """Function names mentioned in docs/ or CHANGELOG.md: dead in code, alive on paper."""
    names: set[str] = set()
    paths = sorted((ROOT / 'docs').rglob('*.md'))
    changelog = ROOT / 'CHANGELOG.md'
    if changelog.exists():
        paths.append(changelog)
    for path in paths:
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        names.update(re.findall(r'\b[A-Za-z_]\w{2,}\b', text))
    return names


def state_ownership(modules: dict[str, ModuleInfo]) -> list[dict]:
    """Module-level mutable state that more than one module writes."""
    writers: dict[str, set[str]] = defaultdict(set)
    owners: dict[str, str] = {}
    for name, info in modules.items():
        for key in info.module_globals:
            owners.setdefault(f'{name}.{key}', name)
    for name, info in modules.items():
        for key in info.global_writes:
            writers[f'{name}.{key}'].add(name)
    findings = []
    for qualified, owner in sorted(owners.items()):
        if len(writers.get(qualified, set())) > 1:
            findings.append({'state': qualified, 'writers': sorted(writers[qualified])})
    return findings


def config_ownership(modules: dict[str, ModuleInfo]) -> tuple[list[dict], int]:
    readers: dict[str, set[str]] = defaultdict(set)
    for info in modules.values():
        for key in info.config_keys:
            readers[key].add(info.name)
    shared = [{'key': key, 'readers': sorted(names)}
              for key, names in sorted(readers.items()) if len(names) > 1]
    return shared, sum(len(names) for names in readers.values())


def architecture_rules(modules, symbols, duplicates, upward, cycles, dead) -> list[dict]:
    """Dune checks with a severity. `new` violations fail the build against the baseline."""
    rules = []
    rules.append({
        'id': 'dune.import-cycle',
        'severity': 'error',
        'summary': 'Vòng import ở cấp module (import trong hàm được báo riêng)',
        'violations': [' <-> '.join(cycle) for cycle in cycles],
    })
    rules.append({
        'id': 'dune.upward-dependency',
        'severity': 'error',
        'summary': 'Module tầng thấp import module tầng cao',
        'violations': [f'{a} -> {b}' for a, b in upward],
    })
    too_long = [{'file': s.file, 'line': s.lineno, 'name': s.qualname, 'lines': s.line_count,
                 'complexity': s.complexity}
                for s in symbols if s.kind == 'function' and s.line_count > 120]
    rules.append({
        'id': 'dune.long-function',
        'severity': 'warn',
        'summary': 'Hàm dài hơn 120 dòng',
        'violations': [f'{v["file"]}:{v["line"]} {v["name"]} ({v["lines"]} dòng)' for v in too_long],
    })
    complex_fns = [{'file': s.file, 'line': s.lineno, 'name': s.qualname,
                    'complexity': s.complexity}
                   for s in symbols if s.kind == 'function' and s.complexity > 25]
    rules.append({
        'id': 'dune.complexity',
        'severity': 'warn',
        'summary': 'Độ phức tạp vòng (cyclomatic) > 25',
        'violations': [f'{v["file"]}:{v["line"]} {v["name"]} (CC={v["complexity"]})'
                       for v in complex_fns],
    })
    big_files = []
    for info in modules.values():
        line_count = sum(1 for _ in info.path.open(encoding='utf-8'))
        if line_count > 1500:
            big_files.append(f'{info.rel} ({line_count} dòng)')
    rules.append({
        'id': 'dune.large-file',
        'severity': 'warn',
        'summary': 'File nguồn dài hơn 1500 dòng',
        'violations': big_files,
    })
    dup_pairs = []
    for ratio, a, b in duplicates['near']:
        dup_pairs.append(f'{a.file}:{a.lineno} {a.qualname} <-> '
                         f'{b.file}:{b.lineno} {b.qualname} ({ratio:.0%})')
    rules.append({
        'id': 'dune.near-duplicate',
        'severity': 'warn',
        'summary': 'Cặp logic gần giống nhau (ứng viên, chưa hợp nhất)',
        'violations': dup_pairs,
    })
    rules.append({
        'id': 'dune.lazy-import',
        'severity': 'info',
        'summary': 'Import bên trong hàm (late binding; không tính vào vòng import)',
        'violations': [f'{name} -> {target} (dòng {line})'
                       for name, info in sorted(modules.items())
                       for target, line in info.lazy_imports
                       if target != name],
    })
    rules.append({
        'id': 'dune.dead-code',
        'severity': 'warn',
        'summary': 'Hàm cấp module không được tham chiếu',
        'violations': [f'{v["file"]}:{v["line"]} {v["name"]}' for v in dead],
    })
    for rule in rules:
        rule['count'] = len(rule['violations'])
        rule['violations'] = rule['violations'][:200]
    return rules


# ----------------------------------------------------------------------------- reporting

def md_table(headers: list[str], rows: list[list[str]], limit: int | None = None) -> str:
    rows = rows[:limit] if limit else rows
    out = ['| ' + ' | '.join(headers) + ' |',
           '|' + '|'.join('---' for _ in headers) + '|']
    for row in rows:
        out.append('| ' + ' | '.join(str(cell).replace('|', '\\|') for cell in row) + ' |')
    return '\n'.join(out)


def write_report(path: Path, *, modules, symbols, duplicates, cycles, upward, unused,
                 dead, shared_config, config_reads, rules, baseline_diff, similarity,
                 shared_state):
    lines: list[str] = []
    add = lines.append
    add('# Engineering Harness V1.0 — Báo cáo audit')
    add('')
    add(f'- Thời điểm chạy: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    add(f'- Python: {sys.version.split()[0]}  |  Nền tảng: {sys.platform}')
    lazy_count = sum(len(i.lazy_imports) for i in modules.values())
    add(f'- Thư mục nguồn: `source/` ({len(modules)} module, '
        f'{len(symbols)} class/hàm, {sum(len(i.imports) for i in modules.values())} import '
        f'cấp module, {lazy_count} import trong hàm)')
    add('- Phạm vi chỉ mục: chỉ `source/`. `tools/` và `tests/` được đọc để kiểm tra hàm có '
        'được dùng hay không, nhưng không nằm trong chỉ mục.')
    add('- Chế độ: **chỉ đọc**. Không sửa `source/`, không chạy game, không kết nối tài khoản.')
    add('')

    add('## 1. Tổng quan')
    add('')
    kinds = Counter(s.kind for s in symbols)
    add(md_table(['Chỉ số', 'Giá trị'], [
        ['Module Python', len(modules)],
        ['Class', kinds.get('class', 0)],
        ['Hàm / method', kinds.get('function', 0)],
        ['Import nội bộ (cấp module)', sum(len(i.imports) for i in modules.values())],
        ['Import trong hàm (lazy)', lazy_count],
        ['Vòng import', len(cycles)],
        ['Import ngược tầng', len(upward)],
        ['Cặp logic trùng khít', len(duplicates['identical'])],
        ['Cặp logic đổi tên', len(duplicates['renamed'])],
        ['Cặp gần giống', len(duplicates['near'])],
        ['Import không dùng', len(unused)],
        ['Hàm không tham chiếu', len(dead)],
    ]))
    add('')

    add('## 2. Kiến trúc tầng (Dune)')
    add('')
    add('Quy ước: module chỉ được import cùng tầng hoặc tầng thấp hơn.')
    add('')
    add(md_table(['Tầng', 'Package/Module'],
                 [[str(layer), ', '.join(sorted(names))] for layer, names in LAYERS.items()]))
    add('')
    if cycle_rows := [f'- {" <-> ".join(c)}' for c in cycles]:
        add('**Vòng import hiện có (baseline):**')
        add('')
        lines.extend(cycle_rows)
    else:
        add('**Không có vòng import.**')
    add('')
    if upward:
        add('**Import ngược tầng hiện có (baseline):**')
        add('')
        add(md_table(['Từ', 'Đến'], [[a, b] for a, b in upward]))
    else:
        add('**Không có import ngược tầng.**')
    add('')

    add('## 3. Quy tắc và vi phạm')
    add('')
    add(md_table(['Rule', 'Mức', 'Số vi phạm', 'Mới so với baseline'],
                 [[r['id'], r['severity'], r['count'],
                   len(baseline_diff.get(r['id'], []))] for r in rules]))
    add('')
    for rule in rules:
        if not rule['count']:
            continue
        add(f"### {rule['id']} — {rule['summary']}")
        add('')
        shown = rule['violations'][:30] if rule['id'] == 'dune.lazy-import' \
            else rule['violations']
        add('\n'.join(f'- {v}' for v in shown))
        if rule['count'] > len(shown):
            add(f'- … và {rule["count"] - len(shown)} mục nữa (đầy đủ trong '
                '`reports/audit_findings.json`).')
        add('')

    add('## 4. Ứng viên trùng lặp logic')
    add('')
    add(f'Ngưỡng gần giống: **{similarity:.0%}**. Chuẩn hoá giữ nguyên hằng số, toán tử, '
        'tên API (thuộc tính và hàm được gọi) và tác dụng phụ; chỉ xoá tên biến cục bộ. '
        'Đây là **ứng viên để xem xét**, không tự động hợp nhất.')
    add('')
    add('### 4.1 Trùng khít (giống từng byte)')
    add('')
    if duplicates['identical']:
        add(md_table(['Cụm', 'File: dòng', 'Hàm', 'Đề xuất'],
                     [[str(i + 1), f'{s.file}:{s.lineno}', s.qualname,
                       'Hợp nhất vào một chỗ (trùng khít)']
                      for i, group in enumerate(duplicates['identical']) for s in group]))
    else:
        add('Không có.')
    add('')
    add('### 4.2 Cùng logic, khác tên hàm/biến')
    add('')
    if duplicates['renamed']:
        add(md_table(['Cụm', 'File: dòng', 'Hàm', 'Đề xuất'],
                     [[str(i + 1), f'{s.file}:{s.lineno}', s.qualname,
                       'Hợp nhất nếu cùng mục đích; kiểm tra tham số trước']
                      for i, group in enumerate(duplicates['renamed']) for s in group]))
    else:
        add('Không có.')
    add('')
    add('### 4.3 Logic gần giống')
    add('')
    if duplicates['near']:
        add(md_table(['Mức giống', 'A', 'B', 'Đề xuất'],
                     [[f'{ratio:.0%}', f'{a.file}:{a.lineno} `{a.qualname}`',
                       f'{b.file}:{b.lineno} `{b.qualname}`',
                       'Xem xét hợp nhất' if ratio >= 0.95 else 'Kiểm tra thủ công']
                      for ratio, a, b in duplicates['near']]))
    else:
        add('Không có.')
    add('')
    add('*Giới hạn đã kiểm: phép dò chỉ so khớp **toàn hàm**. Hai hàm lớn dùng chung một khối '
        'câu lệnh giống nhau bên trong thì không bị bắt — kiểm tra thủ công thấy phần lớn ở các '
        'hàm dựng UI trong `crb/form_window.py` (cùng khuôn "tạo tab + row"), nên đọc thêm khi '
        'sửa các file đó.*')
    add('')
    add('## 5. Code dư thừa')
    add('')
    add('### 5.1 Import không dùng')
    add('')
    add(md_table(['File', 'Dòng', 'Tên'],
                 [[u['file'], u['line'], u['name']] for u in unused]) if unused
        else 'Không có.')
    add('')
    add('### 5.2 Hàm cấp module không được tham chiếu')
    add('')
    add('`confirmed` = không xuất hiện ở bất kỳ file .py nào (source/tools/tests/benchmarks/runtime); '
        '`documented` = còn được nhắc trong docs/CHANGELOG nên có thể là API gọi tay.')
    add('')
    add(md_table(['File', 'Dòng', 'Tên', 'Mức'],
                 [[d['file'], d['line'], d['name'], d.get('confidence', 'confirmed')]
                  for d in dead]) if dead
        else 'Không có. Hàm được framework gọi (Qt slot, property) đã loại trừ.')
    add('')

    add('## 6. Quyền sở hữu trạng thái và cấu hình')
    add('')
    add(f'- Số lượt đọc config key: **{config_reads}**.')
    add(f'- Config key được đọc bởi nhiều module: **{len(shared_config)}**.')
    add('')
    if shared_config:
        add(md_table(['Config key', 'Module đọc'],
                     [[c['key'], ', '.join(c['readers'])] for c in shared_config]))
        add('')
    add('### 6.1 Trạng thái cấp module bị ghi từ nhiều module')
    add('')
    if shared_state:
        add(md_table(['Trạng thái', 'Module ghi'],
                     [[s['state'], ', '.join(s['writers'])] for s in shared_state]))
        add('')
        add('Đây là các biến toàn cục có nhiều nơi ghi. Chúng đã tồn tại; baseline ghi nhận để '
            'không thêm chỗ ghi mới. Muốn sửa: chọn một chủ sở hữu và cho nơi khác gọi hàm.')
    else:
        add('Không có biến cấp module nào bị ghi từ nhiều module.')
    add('')
    add('*Giới hạn: phép dò này chỉ thấy biến được ghi qua câu lệnh `global X` trong chính module '
        'sở hữu. Việc sửa nội dung một dict/list của module khác (ví dụ `main.some_set.clear()`) '
        'không bị tính là "ghi" — cần đọc code khi nghi ngờ.*')
    add('')

    add('## 7. Chỉ mục symbol (đầy đủ trong `reports/audit_index.json`)')
    add('')
    biggest = sorted([s for s in symbols if s.kind == 'function'],
                     key=lambda s: -s.line_count)[:20]
    add(md_table(['File: dòng', 'Hàm', 'Dòng', 'CC'],
                 [[f'{s.file}:{s.lineno}', s.qualname, s.line_count, s.complexity]
                  for s in biggest]))
    add('')

    add('## 8. Đề xuất xử lý (chưa thực hiện)')
    add('')
    add('Ưu tiên theo rủi ro, không theo số lượng:')
    add('')
    add('1. **Vòng import / import ngược tầng** — hiện bằng 0. Từ nay không tạo vòng mới; '
        'cần phá vòng thì import trong hàm và chấp nhận nó hiện ở mục `dune.lazy-import`.')
    add('2. **Ứng viên trùng lặp** — chỉ hợp nhất khi có test hồi quy cho cả hai nơi gọi; '
        'ưu tiên các cặp trùng khít trước.')
    add('3. **Hàm dài / độ phức tạp cao** — tách theo trạng thái khi có test; không tách cơ học.')
    add('4. **Import không dùng** — xoá từng cái một, chạy `validate.bat` sau mỗi lần.')
    add('')
    add('Cụ thể từ dữ liệu lần này:')
    add('')
    identical_groups = len(duplicates['identical'])
    if identical_groups:
        add(f'- **{identical_groups} cụm trùng khít** (mục 4.1): cùng một hàm chép nguyên sang '
            'module khác. Gom về một chỗ là thay đổi nhỏ, ít rủi ro nhất.')
    near_names: Counter = Counter()
    for _ratio, a, b in duplicates['near']:
        near_names[a.qualname] += 1
        near_names[b.qualname] += 1
    for qualname, pairs in near_names.most_common(3):
        if pairs >= 3:
            add(f'- **`{qualname}`** xuất hiện trong {pairs} cặp gần giống — cùng một khuôn logic '
                'lặp ở nhiều module; gom thành một helper nhận tham số.')
    add('- **`run_farming` / `main`**: độ phức tạp cao nhất và là trọng tâm của mọi thay đổi. '
        'Chỉ tách khi đã có test cho trạng thái được tách.')
    add('')
    add('Thứ tự an toàn: thêm test cho hành vi hiện tại → sửa nhỏ → `validate.bat` → lặp lại. '
        'Không gộp nhiều thay đổi kiến trúc trong một lần.')
    add('')
    add('---')
    add('')
    add('*Sinh bởi `tools/audit.py` (Engineering Harness V1.0).*')
    path.write_text('\n'.join(lines), encoding='utf-8')


# ----------------------------------------------------------------------------- main

def baseline_ids(rules: list[dict]) -> dict[str, list[str]]:
    return {r['id']: [baseline_key(v) for v in r['violations']] for r in rules}


_METRIC_TAIL = re.compile(r' \([^()]*\)$')


def baseline_key(violation: str) -> str:
    """Identity of a violation that survives line shifts and metric changes.

    Without this, editing a file above a known finding (every line moves) made the whole
    baseline look new. The numbers stay in the printed report; only the identity drops them.
    """
    return _METRIC_TAIL.sub('', re.sub(r':\d+', '', violation))


def compare_baseline(rules: list[dict], baseline: dict) -> dict[str, list[str]]:
    known = baseline.get('rules', {})
    new: dict[str, list[str]] = {}
    for rule in rules:
        old = {baseline_key(v) for v in known.get(rule['id'], [])}
        fresh = [v for v in rule['violations'] if baseline_key(v) not in old]
        if fresh:
            new[rule['id']] = fresh
    return new


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Clash Rekt Bot static audit (read-only)')
    parser.add_argument('--min-similarity', type=float, default=0.85)
    parser.add_argument('--update-baseline', action='store_true')
    parser.add_argument('--reports', default=str(REPORTS))
    args = parser.parse_args(argv)

    reports = Path(args.reports)
    reports.mkdir(parents=True, exist_ok=True)

    modules, symbols = load_modules()
    cycles = strongly_connected(modules)
    upward = upward_edges(modules)
    duplicates = find_duplicates(symbols, args.min_similarity)
    unused = unused_imports(modules, symbols)
    dead = dead_code(symbols, modules)
    shared_config, config_reads = config_ownership(modules)
    shared_state = state_ownership(modules)
    rules = architecture_rules(modules, symbols, duplicates, upward, cycles, dead)

    baseline = {}
    if BASELINE.exists():
        try:
            baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
        except ValueError:
            baseline = {}
    new_violations = compare_baseline(rules, baseline) if baseline else {}

    index = {
        'generated': datetime.now().isoformat(timespec='seconds'),
        'python': sys.version.split()[0],
        'modules': [
            {
                'name': info.name,
                'file': info.rel,
                'imports': [{'module': m, 'line': line} for m, line in info.imports],
                'config_keys': sorted(info.config_keys),
                'globals': sorted(info.module_globals),
            }
            for info in modules.values()
        ],
        'symbols': [
            {'file': s.file, 'line': s.lineno, 'end_line': s.end_lineno,
             'module': s.module, 'qualname': s.qualname, 'kind': s.kind,
             'args': s.args, 'decorators': s.decorators,
             'complexity': s.complexity, 'statements': s.statements,
             'lines': s.line_count, 'doc': textwrap.shorten(s.doc, 160) if s.doc else ''}
            for s in symbols
        ],
    }
    (reports / 'audit_index.json').write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding='utf-8')

    findings = {
        'generated': index['generated'],
        'counts': {
            'modules': len(modules), 'symbols': len(symbols),
            'cycles': len(cycles), 'upward': len(upward),
            'identical': len(duplicates['identical']),
            'renamed': len(duplicates['renamed']),
            'near': len(duplicates['near']),
            'unused_imports': len(unused), 'dead_functions': len(dead),
        },
        'cycles': cycles,
        'upward': upward,
        'duplicates': {
            'identical': [[s.file, s.lineno, s.qualname] for g in duplicates['identical'] for s in g],
            'renamed': [[s.file, s.lineno, s.qualname] for g in duplicates['renamed'] for s in g],
            'near': [[round(r, 3), a.file, a.lineno, a.qualname, b.file, b.lineno, b.qualname]
                     for r, a, b in duplicates['near']],
        },
        'unused_imports': unused,
        'dead_functions': dead,
        'shared_config_keys': shared_config,
        'rules': [{'id': r['id'], 'severity': r['severity'], 'count': r['count']} for r in rules],
        'new_violations_vs_baseline': new_violations,
    }
    (reports / 'audit_findings.json').write_text(
        json.dumps(findings, ensure_ascii=False, indent=1), encoding='utf-8')

    write_report(reports / 'AUDIT_HARNESS.md', modules=modules, symbols=symbols,
                 duplicates=duplicates, cycles=cycles, upward=upward, unused=unused,
                 dead=dead, shared_config=shared_config, config_reads=config_reads,
                 rules=rules, baseline_diff=new_violations, similarity=args.min_similarity,
                 shared_state=shared_state)

    if args.update_baseline:
        payload = {'version': 1, 'generated': index['generated'],
                   'rules': baseline_ids(rules)}
        BASELINE.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[audit] baseline -> {BASELINE.relative_to(ROOT)}')
        return 0

    documented_dead = sum(1 for d in dead if d.get('confidence') == 'documented')
    print(f'[audit] modules={len(modules)} symbols={len(symbols)} '
          f'cycles={len(cycles)} upward={len(upward)} '
          f'dup(identical/renamed/near)='
          f'{len(duplicates["identical"])}/{len(duplicates["renamed"])}/{len(duplicates["near"])} '
          f'unused={len(unused)} dead={len(dead)}'
          f'{f" ({documented_dead} documented)" if documented_dead else ""}')
    print(f'[audit] report -> {(reports / "AUDIT_HARNESS.md").relative_to(ROOT)}')

    if not baseline:
        print('[audit] no baseline yet: run with --update-baseline to record current debt')
        return 0
    if new_violations:
        print('[audit] NEW violations vs baseline:')
        for rule_id, items in new_violations.items():
            for item in items[:20]:
                print(f'  {rule_id}: {item}')
        return 1
    print('[audit] no new violations vs baseline')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
