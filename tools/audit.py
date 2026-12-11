#!/usr/bin/env python3
"""Engineering Harness - static audit for Clash Rekt Bot.

Stdlib only (Python 3.12). Read-only: it never edits `source/`.

What it produces
  generated/audit/AUDIT_HARNESS.md        Vietnamese summary report
  generated/audit/BLOCK_DUPLICATES.md     Block-level clone candidates & classifications
  generated/audit/STATE_OWNERSHIP.md      State & config ownership report
  generated/audit/audit_index.json        every class/function/method/import with file and line
  generated/audit/audit_findings.json     machine-readable full findings
  generated/audit/block_duplicates.json   machine-readable block clone findings
  reports/audit_baseline.json     Dune baseline (v2), managed explicitly

Usage
  python tools/audit.py                       # audit + compare with baseline (fails if missing/corrupt)
  python tools/audit.py --bootstrap-baseline  # create initial baseline if none exists
  python tools/audit.py --migrate-baseline    # upgrade v1 baseline -> v2 without accepting new debt
  python tools/audit.py --update-baseline     # rewrite baseline (only for accepted debt)
"""

from __future__ import annotations

import argparse
import ast
import builtins
import hashlib
import json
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
REPORTS = ROOT / 'generated' / 'audit'
BASELINE = ROOT / 'reports' / 'audit_baseline.json'

SKIP_DIRS = {'__pycache__', '.git', '.venv', 'build', 'dist'}

# Dune: a module may import from its own layer or a lower one, never a higher one.
# A package may hold modules of different tiers: an exact `pkg.module` key wins over the package
# key (`layer_of()` checks both), so moving a module into a package never relaxes its contract.
LAYERS = {
    0: {'utils'},
    1: {'core', 'vision', 'cg_tree_gen'},
    2: {'emulator', 'emulator.adb', 'emulator.zoomnorm', 'emulator.ui2_zoom',
        'vision.vision', 'actions', 'vision.error_popup_watcher',
        'core.scheduler'},
    3: {'walls', 'upgrades', 'builder_base', 'capital', 'clangames', 'collect',
        'donate', 'helperhut', 'obstacles', 'ranked', 'rewards', 'supertroop', 'war',
        'battle_end', 'new_ui_intro', 'emulator.startup', 'attack', 'smart', 'profiles',
        'updates', 'gen_tree', 'home_core', 'core.recovery'},
    4: {'main', 'ui', 'crb'},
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
# Entry points of the features detached from the native Home Village core (Agent 2 rebuild):
# their only caller was farming.run_farming, deleted with the old loop. The source stays so Agent 3
# or a later phase can re-wire them without a rewrite - see reports/PROJECT_STATUS.md for the current migration status.
DETACHED_ENTRY_POINTS = {
    ('source/attack/attacklogic.py', 'sweep_leftover_troops'),
    ('source/attack/scripted.py', 'strategy_modules'),
    ('source/builder_base.py', 'on_builder_base'),
    ('source/ranked.py', 'handle_battle_menu'),
    ('source/ranked.py', 'run_match'),
    ('source/smart/__init__.py', 'on_search_loot'),
    ('source/smart/__init__.py', 'on_home'),
    ('source/smart/__init__.py', 'on_battle_end'),
}

BRANCH_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler,
                ast.IfExp, ast.Assert, ast.comprehension)
BUILTIN_NAMES = frozenset(dir(builtins))


def _ctx_tag(node: ast.AST) -> str:
    ctx = getattr(node, 'ctx', None)
    return type(ctx).__name__ if ctx is not None else 'None'


class _Scope:
    """Per-scope variable table so nested scopes never pollute outer scopes."""

    def __init__(self, scope_id: int, *, is_class: bool = False,
                 raw_locals: bool = False,
                 params: list[str] | None = None,
                 locals_set: set[str] | None = None,
                 globals_set: set[str] | None = None,
                 nonlocals_set: set[str] | None = None,
                 local_imports: dict[str, str] | None = None):
        self.scope_id = scope_id
        self.is_class = is_class
        self.raw_locals = raw_locals
        self.globals = globals_set or set()
        self.nonlocals = nonlocals_set or set()
        self.local_imports = local_imports or {}
        self.locals = set(locals_set or ())
        self.var_map: dict[str, str] = {}
        for p in (params or ()):
            if p not in self.globals and p not in self.nonlocals and p not in self.local_imports:
                self.locals.add(p)
                if not raw_locals:
                    self.alloc(p)

    def alloc(self, name: str) -> str:
        if self.raw_locals:
            return f'\x01{name}'
        existing = self.var_map.get(name)
        if existing is not None:
            return existing
        prefix = 'V' if self.scope_id == 0 else f'S{self.scope_id}V'
        slot = f'{prefix}{len(self.var_map)}'
        self.var_map[name] = slot
        return slot


def _param_names(args: ast.arguments | None) -> list[str]:
    if args is None:
        return []
    names = [a.arg for a in (*getattr(args, 'posonlyargs', ()), *args.args)]
    if args.vararg:
        names.append(args.vararg.arg)
    names.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg:
        names.append(args.kwarg.arg)
    return names


def _collect_scope_bindings(roots: list[ast.AST], params: list[str] | None = None,
                            *, scope_id: int = 0, is_class: bool = False,
                            raw_locals: bool = False) -> _Scope:
    """Collect bindings belonging strictly to this scope (excluding nested scopes)."""
    bound: set[str] = set()
    globals_set: set[str] = set()
    nonlocals_set: set[str] = set()
    local_imports: dict[str, str] = {}

    def scan_walrus_only(node: ast.AST):
        # Walrus (:=) inside a comprehension binds in the nearest non-comprehension scope.
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(node, ast.NamedExpr):
            bound.add(node.target.id)
        for child in ast.iter_child_nodes(node):
            scan_walrus_only(child)

    def scan(node: ast.AST):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
            for d in node.decorator_list:
                scan(d)
            if isinstance(node, ast.ClassDef):
                for b in node.bases:
                    scan(b)
                for kw in node.keywords:
                    scan(kw)
            else:
                for d in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
                    scan(d)
            return
        if isinstance(node, ast.Lambda):
            for d in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
                scan(d)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            if node.generators:
                scan(node.generators[0].iter)
            for child in ast.iter_child_nodes(node):
                scan_walrus_only(child)
            return
        if isinstance(node, ast.Global):
            globals_set.update(node.names)
        elif isinstance(node, ast.Nonlocal):
            nonlocals_set.update(node.names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                local_imports[(alias.asname or alias.name).split('.')[0]] = alias.name
        elif isinstance(node, ast.ImportFrom):
            base = '.' * node.level + (node.module or '')
            for alias in node.names:
                target = f'{base}.{alias.name}' if base else alias.name
                local_imports[alias.asname or alias.name] = target
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.NamedExpr):
            bound.add(node.target.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bound.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bound.add(node.rest)
        for child in ast.iter_child_nodes(node):
            scan(child)

    for root in roots:
        scan(root)

    locals_set = (bound - globals_set - nonlocals_set - set(local_imports))
    return _Scope(
        scope_id,
        is_class=is_class,
        raw_locals=raw_locals,
        params=params,
        locals_set=locals_set,
        globals_set=globals_set,
        nonlocals_set=nonlocals_set,
        local_imports=local_imports,
    )


def _comp_target_names(comp: ast.AST) -> list[str]:
    names: list[str] = []
    for gen in getattr(comp, 'generators', ()):
        for n in ast.walk(gen.target):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id not in names:
                names.append(n.id)
    return names


def _resolve_name(name: str, scope_stack: list[_Scope],
                  module_imports: dict[str, str] | None = None,
                  module_globals: set[str] | None = None) -> str:
    cur = scope_stack[-1]
    if name in cur.globals:
        return f'G:{name}'
    if name in cur.nonlocals:
        for enc in reversed(scope_stack[:-1]):
            if enc.is_class:
                continue
            if name in enc.locals:
                return f'NL:{enc.alloc(name)}'
        return f'NL:{name}'
    if name in cur.local_imports:
        return f'IMP:{cur.local_imports[name]}'
    if name in cur.locals:
        return cur.alloc(name)

    for enc in reversed(scope_stack[:-1]):
        if enc.is_class:
            continue
        if name in enc.globals:
            return f'G:{name}'
        if name in enc.local_imports:
            return f'IMP:{enc.local_imports[name]}'
        if name in enc.locals:
            return f'CLOSURE:{enc.alloc(name)}'

    if module_imports and name in module_imports:
        return f'IMP:{module_imports[name]}'
    if module_globals and name in module_globals:
        return f'G:{name}'
    if name in BUILTIN_NAMES:
        return f'BI:{name}'
    return f'N:{name}'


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
    imports: list[tuple[str, int]] = field(default_factory=list)        # module-level runtime
    lazy_imports: list[tuple[str, int]] = field(default_factory=list)   # inside a function/lambda
    type_checking_imports: list[tuple[str, int]] = field(default_factory=list)
    conditional_imports: list[dict] = field(default_factory=list)       # module-level if/try
    global_writes: set[str] = field(default_factory=set)
    module_globals: set[str] = field(default_factory=set)
    config_keys: set[str] = field(default_factory=set)
    imported_names: dict[str, int] = field(default_factory=dict)
    module_import_map: dict[str, str] = field(default_factory=dict)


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


def _branch_increment(node: ast.AST) -> int:
    if isinstance(node, BRANCH_NODES):
        return 1
    if isinstance(node, ast.BoolOp):
        return max(0, len(node.values) - 1)
    if isinstance(node, ast.Match):
        return max(0, len(node.cases) - 1)
    return 0


def _count_ast_nodes(roots: list[ast.AST]) -> int:
    """Count AST nodes in roots without descending into nested defs/classes."""
    total = 0
    stack = list(roots)
    while stack:
        node = stack.pop()
        total += 1
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            stack.append(child)
    return total


def cyclomatic(func: ast.AST) -> int:
    return 1 + sum(_branch_increment(node) for node in ast.walk(func))


def count_statements(func: ast.AST) -> int:
    """Count AST nodes of a function body (excluding nested defs/classes)."""
    return _count_ast_nodes(list(getattr(func, 'body', [])))


def structure_tokens(func: ast.AST,
                     module_imports: dict[str, str] | None = None,
                     module_globals: set[str] | None = None) -> list[str]:
    """AST shape with scope-aware variable IDs (V0, V1...) preserving variable relations.

    Local names are normalized deterministically per scope; globals, nonlocals, closures,
    imported names, builtins, attributes, keyword arguments, literals, operators, field
    boundaries and Load/Store/Del contexts are preserved.
    """
    tokens, _, _ = analyze_function(func, module_imports=module_imports,
                                    module_globals=module_globals)
    return tokens


def qualname_stack(node: ast.AST, prefix: str) -> str:
    return f'{prefix}.{node.name}' if prefix else node.name


def _walk_ast_tokens(node: ast.AST, scope_stack: list[_Scope], tokens: list[str],
                     next_scope_id: list[int],
                     module_imports: dict[str, str] | None = None,
                     module_globals: set[str] | None = None,
                     on_node=None, counted: bool = True) -> None:
    """Shared deterministic AST tokenizer respecting Python scoping and field boundaries."""
    if on_node is not None:
        on_node(node, counted)

    if isinstance(node, ast.Name):
        resolved = _resolve_name(node.id, scope_stack, module_imports, module_globals)
        tokens.append(f'{resolved}:{_ctx_tag(node)}')
        if on_node is not None and counted and getattr(node, 'ctx', None) is not None:
            on_node(node.ctx, True)
        return

    if isinstance(node, ast.Attribute):
        tokens.append(f'ATTR:{node.attr}:{_ctx_tag(node)}')
        tokens.append('F:value')
        _walk_ast_tokens(node.value, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        if on_node is not None and counted and getattr(node, 'ctx', None) is not None:
            on_node(node.ctx, True)
        return

    if isinstance(node, ast.Constant):
        tokens.append(f'K:{type(node.value).__name__}:{node.value!r}')
        return

    if isinstance(node, ast.Subscript):
        tokens.append(f'Subscript:{_ctx_tag(node)}')
        tokens.append('F:value')
        _walk_ast_tokens(node.value, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        tokens.append('F:slice')
        _walk_ast_tokens(node.slice, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        if on_node is not None and counted and getattr(node, 'ctx', None) is not None:
            on_node(node.ctx, True)
        return

    if isinstance(node, ast.Call):
        tokens.append('CALL')
        tokens.append('F:func')
        _walk_ast_tokens(node.func, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        if node.args:
            tokens.append(f'F:args:{len(node.args)}')
            for arg in node.args:
                _walk_ast_tokens(arg, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, counted)
        if node.keywords:
            tokens.append(f'F:keywords:{len(node.keywords)}')
            for kw in node.keywords:
                tokens.append(f'KWARG:{kw.arg if kw.arg is not None else "**"}')
                _walk_ast_tokens(kw.value, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, counted)
        return

    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        bound_slot = _resolve_name(node.name, scope_stack, module_imports, module_globals)
        kind = 'ASYNC_DEF' if isinstance(node, ast.AsyncFunctionDef) else 'DEF'
        tokens.append(f'{kind}:{bound_slot}')
        _tokenize_function_parts(node, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node,
                                 inner_counted=False)
        return

    if isinstance(node, ast.ClassDef):
        bound_slot = _resolve_name(node.name, scope_stack, module_imports, module_globals)
        tokens.append(f'CLASS:{bound_slot}')
        if node.decorator_list:
            tokens.append(f'F:decorator_list:{len(node.decorator_list)}')
            for dec in node.decorator_list:
                _walk_ast_tokens(dec, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, False)
        if node.bases:
            tokens.append(f'F:bases:{len(node.bases)}')
            for base in node.bases:
                _walk_ast_tokens(base, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, False)
        if node.keywords:
            tokens.append(f'F:keywords:{len(node.keywords)}')
            for kw in node.keywords:
                tokens.append(f'KWARG:{kw.arg if kw.arg is not None else "**"}')
                _walk_ast_tokens(kw.value, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, False)
        sid = next_scope_id[0]
        next_scope_id[0] += 1
        cls_scope = _collect_scope_bindings(node.body, scope_id=sid, is_class=True)
        scope_stack.append(cls_scope)
        tokens.append(f'F:body:{len(node.body)}')
        for stmt in node.body:
            _walk_ast_tokens(stmt, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, False)
        scope_stack.pop()
        return

    if isinstance(node, ast.Lambda):
        tokens.append('Lambda')
        _emit_sig_tokens(node.args, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        sid = next_scope_id[0]
        next_scope_id[0] += 1
        lam_scope = _Scope(sid, params=_param_names(node.args))
        scope_stack.append(lam_scope)
        tokens.append('F:body')
        _walk_ast_tokens(node.body, scope_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, counted)
        scope_stack.pop()
        return

    if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        tokens.append(type(node).__name__)
        sid = next_scope_id[0]
        next_scope_id[0] += 1
        comp_scope = _Scope(sid, params=_comp_target_names(node))
        # First generator's iter executes in the enclosing scope; rest in comp_scope.
        if node.generators:
            tokens.append('F:gen0_iter')
            _walk_ast_tokens(node.generators[0].iter, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        scope_stack.append(comp_scope)
        for idx, gen in enumerate(node.generators):
            tokens.append(f'COMP_GEN:{idx}:async={gen.is_async}')
            if idx > 0:
                tokens.append('F:iter')
                _walk_ast_tokens(gen.iter, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, counted)
            tokens.append('F:target')
            _walk_ast_tokens(gen.target, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
            if gen.ifs:
                tokens.append(f'F:ifs:{len(gen.ifs)}')
                for if_expr in gen.ifs:
                    _walk_ast_tokens(if_expr, scope_stack, tokens, next_scope_id,
                                     module_imports, module_globals, on_node, counted)
            if on_node is not None:
                on_node(gen, counted)
        for field_name in ('elt', 'key', 'value'):
            sub = getattr(node, field_name, None)
            if sub is not None:
                tokens.append(f'F:{field_name}')
                _walk_ast_tokens(sub, scope_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, counted)
        scope_stack.pop()
        return

    if isinstance(node, ast.ExceptHandler):
        tokens.append('ExceptHandler')
        if node.type is not None:
            tokens.append('F:type')
            _walk_ast_tokens(node.type, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        if node.name is not None:
            tokens.append(f'AS:{_resolve_name(node.name, scope_stack, module_imports, module_globals)}')
        tokens.append(f'F:body:{len(node.body)}')
        for stmt in node.body:
            _walk_ast_tokens(stmt, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        return

    if isinstance(node, ast.MatchAs):
        tokens.append('MatchAs')
        if node.pattern is not None:
            tokens.append('F:pattern')
            _walk_ast_tokens(node.pattern, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        if node.name is not None:
            tokens.append(f'AS:{_resolve_name(node.name, scope_stack, module_imports, module_globals)}')
        return

    if isinstance(node, ast.MatchStar):
        slot = _resolve_name(node.name, scope_stack, module_imports, module_globals) if node.name else '*'
        tokens.append(f'MatchStar:{slot}')
        return

    if isinstance(node, ast.MatchMapping):
        tokens.append('MatchMapping')
        for k, p in zip(node.keys, node.patterns):
            tokens.append('F:key')
            _walk_ast_tokens(k, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
            tokens.append('F:pattern')
            _walk_ast_tokens(p, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        if node.rest is not None:
            tokens.append(f'REST:{_resolve_name(node.rest, scope_stack, module_imports, module_globals)}')
        return

    tokens.append(type(node).__name__)
    for field_name, value in ast.iter_fields(node):
        if field_name == 'type_comment':
            continue
        if field_name == 'ctx':
            if on_node is not None and counted and value is not None:
                on_node(value, True)
            continue
        if isinstance(value, ast.AST):
            tokens.append(f'F:{field_name}')
            _walk_ast_tokens(value, scope_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
        elif isinstance(value, list):
            if value:
                tokens.append(f'F:{field_name}:{len(value)}')
                for item in value:
                    if isinstance(item, ast.AST):
                        _walk_ast_tokens(item, scope_stack, tokens, next_scope_id,
                                         module_imports, module_globals, on_node, counted)
                    else:
                        tokens.append(f'VAL:{field_name}:{item!r}')
        elif value is not None:
            tokens.append(f'VAL:{field_name}:{value!r}')


def _emit_sig_tokens(args: ast.arguments, outer_stack: list[_Scope], tokens: list[str],
                     next_scope_id: list[int],
                     module_imports: dict[str, str] | None,
                     module_globals: set[str] | None,
                     on_node, counted: bool) -> None:
    posonly = len(getattr(args, 'posonlyargs', ()))
    tokens.append(
        f'SIG:posonly={posonly}:args={len(args.args)}'
        f':vararg={1 if args.vararg else 0}:kwarg={1 if args.kwarg else 0}'
    )
    for kw in args.kwonlyargs:
        tokens.append(f'KWONLY_ARG:{kw.arg}')
    if args.defaults:
        tokens.append(f'F:defaults:{len(args.defaults)}')
        for d in args.defaults:
            _walk_ast_tokens(d, outer_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, counted)
    if any(d is not None for d in args.kw_defaults):
        tokens.append(f'F:kw_defaults:{len(args.kw_defaults)}')
        for d in args.kw_defaults:
            if d is None:
                tokens.append('KW_REQUIRED')
            else:
                _walk_ast_tokens(d, outer_stack, tokens, next_scope_id,
                                 module_imports, module_globals, on_node, counted)


def _tokenize_function_parts(func: ast.FunctionDef | ast.AsyncFunctionDef,
                             outer_stack: list[_Scope], tokens: list[str],
                             next_scope_id: list[int],
                             module_imports: dict[str, str] | None,
                             module_globals: set[str] | None,
                             on_node, *, inner_counted: bool) -> None:
    if func.decorator_list:
        tokens.append(f'F:decorators:{len(func.decorator_list)}')
        for dec in func.decorator_list:
            _walk_ast_tokens(dec, outer_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, False)
    _emit_sig_tokens(func.args, outer_stack, tokens, next_scope_id,
                     module_imports, module_globals, on_node, False)
    if func.returns is not None:
        tokens.append('F:returns')
        _walk_ast_tokens(func.returns, outer_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, False)
    sid = next_scope_id[0]
    next_scope_id[0] += 1
    fn_scope = _collect_scope_bindings(func.body, params=_param_names(func.args), scope_id=sid)
    outer_stack.append(fn_scope)
    tokens.append(f'F:body:{len(func.body)}')
    for stmt in func.body:
        _walk_ast_tokens(stmt, outer_stack, tokens, next_scope_id,
                         module_imports, module_globals, on_node, inner_counted)
    outer_stack.pop()


def analyze_function(func: ast.AST,
                     module_imports: dict[str, str] | None = None,
                     module_globals: set[str] | None = None) -> tuple[list[str], int, int]:
    """Normalized tokens, cyclomatic complexity and node count in ONE traversal."""
    tokens: list[str] = [
        'ASYNC_FUNC' if isinstance(func, ast.AsyncFunctionDef) else 'FUNC'
    ]
    complexity = 1
    statements = 0

    def on_node(node: ast.AST, counted: bool) -> None:
        nonlocal complexity, statements
        complexity += _branch_increment(node)
        if counted:
            statements += 1

    outer_stack = [_Scope(-1, is_class=True)]
    next_scope_id = [0]
    _tokenize_function_parts(func, outer_stack, tokens, next_scope_id,
                             module_imports, module_globals, on_node, inner_counted=True)
    return tokens, complexity, statements


# ----------------------------------------------------------------------------- indexing

def _is_type_checking_test(test: ast.AST) -> bool:
    if isinstance(test, ast.Name):
        return test.id == 'TYPE_CHECKING'
    if isinstance(test, ast.Attribute):
        return test.attr == 'TYPE_CHECKING'
    return False


def _is_platform_test(test: ast.AST) -> bool:
    src = ast.unparse(test)
    return any(tok in src for tok in ('sys.platform', 'os.name', 'platform.system'))


def _classify_module_imports(info: ModuleInfo, known: set[str]) -> None:
    """Separate module-initialization imports from function-level lazy imports and TYPE_CHECKING."""
    name = info.name

    def record_import(node: ast.Import | ast.ImportFrom, *, in_fn: bool, cond_kind: str | None) -> None:
        if cond_kind == 'type_checking':
            info.type_checking_imports.extend((m, node.lineno) for m in resolve_import(name, node, known))
            return
        targets = resolve_import(name, node, known)
        bucket = info.lazy_imports if in_fn else info.imports
        bucket.extend((m, node.lineno) for m in targets)
        if not in_fn and cond_kind is not None:
            for alias in node.names:
                info.conditional_imports.append({
                    'kind': cond_kind,
                    'line': node.lineno,
                    'module': alias.name if isinstance(node, ast.Import) else (dotted_base(node) or alias.name),
                    'internal': targets,
                })
        if isinstance(node, ast.ImportFrom) and dotted_base(node) == '__future__':
            return
        if isinstance(node, ast.ImportFrom):
            base = '.' * node.level + dotted_base(node)
            for alias in node.names:
                local_name = alias.asname or alias.name
                info.imported_names[local_name] = node.lineno
                if not in_fn:
                    info.module_import_map[local_name] = f'{base}.{alias.name}' if base else alias.name
        else:
            for alias in node.names:
                local_name = alias.asname or alias.name.split('.')[0]
                info.imported_names[local_name] = node.lineno
                if not in_fn:
                    info.module_import_map[local_name] = alias.name

    def walk(node: ast.AST, *, in_fn: bool, cond_kind: str | None) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for child in ast.iter_child_nodes(node):
                walk(child, in_fn=True, cond_kind=cond_kind)
            return
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            record_import(node, in_fn=in_fn, cond_kind=cond_kind)
            return
        if isinstance(node, ast.Global):
            info.global_writes.update(node.names)
            return
        if isinstance(node, ast.If) and not in_fn:
            if _is_type_checking_test(node.test):
                for ch in node.body:
                    walk(ch, in_fn=False, cond_kind='type_checking')
                for ch in node.orelse:
                    walk(ch, in_fn=False, cond_kind=cond_kind)
                return
            sub_kind = 'platform' if _is_platform_test(node.test) else (cond_kind or 'if')
            for ch in node.body + node.orelse:
                walk(ch, in_fn=False, cond_kind=sub_kind)
            return
        if isinstance(node, (ast.Try, getattr(ast, 'TryStar', ast.Try))) and not in_fn:
            has_imp_handler = any(
                h.type is not None and any(
                    x in ast.unparse(h.type) for x in ('ImportError', 'ModuleNotFoundError', 'Exception')
                )
                for h in node.handlers
            )
            sub_kind = 'optional' if has_imp_handler else (cond_kind or 'try')
            for ch in node.body:
                walk(ch, in_fn=False, cond_kind=sub_kind)
            for h in node.handlers:
                walk(h, in_fn=False, cond_kind=sub_kind)
            for ch in node.orelse + node.finalbody:
                walk(ch, in_fn=False, cond_kind=sub_kind)
            return
        for child in ast.iter_child_nodes(node):
            walk(child, in_fn=in_fn, cond_kind=cond_kind)

    walk(info.tree, in_fn=False, cond_kind=None)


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
        _classify_module_imports(info, known)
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
                    tokens, complexity, statements = analyze_function(
                        child,
                        module_imports=info.module_import_map,
                        module_globals=info.module_globals,
                    )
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
    """Dune tier of a module: an exact `package.module` entry wins over its package entry."""
    if module in LAYER_OF:
        return LAYER_OF[module]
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


def _core_tokens(tokens: list[str]) -> list[str]:
    return [t for t in tokens if not t.startswith(('F:', 'SIG:', 'FUNC', 'ASYNC_FUNC'))]


def _function_text(sym: Symbol, lines_cache: dict[str, list[str]] | None = None) -> str:
    lines = None if lines_cache is None else lines_cache.get(sym.file)
    if lines is None:
        try:
            lines = (ROOT / sym.file).read_text(encoding='utf-8').splitlines()
        except OSError:
            lines = []
        if lines_cache is not None:
            lines_cache[sym.file] = lines
    return '\n'.join(lines[sym.lineno - 1:sym.end_lineno])


def find_duplicates(symbols: list[Symbol], min_similarity: float) -> dict[str, list]:
    funcs = [s for s in symbols if s.kind == 'function' and s.statements >= 4 and s.tokens]
    exact: dict[tuple, list[Symbol]] = defaultdict(list)
    for sym in funcs:
        exact[tuple(sym.tokens)].append(sym)

    exact_groups = [g for g in exact.values() if len(g) > 1]

    # Renamed duplicates are exact groups that are not byte-identical.
    lines_cache: dict[str, list[str]] = {}
    identical = []
    renamed = []
    for group in exact_groups:
        groups_by_text = defaultdict(list)
        for sym in group:
            groups_by_text[_function_text(sym, lines_cache)].append(sym)
        for text_group in groups_by_text.values():
            if len(text_group) > 1:
                identical.append(text_group)
        if len({_function_text(s, lines_cache) for s in group}) > 1:
            renamed.append(group)

    # Near duplicates: compare core tokens with exact length-window and multiset upper bounds
    # (lossless pre-filters; no silent bucket skipping or truncation).
    cands = []
    for sym in funcs:
        core = _core_tokens(sym.tokens)
        if len(core) >= 12:
            cands.append((len(core), core, Counter(core), sym))
    cands.sort(key=lambda item: item[0])

    near = []
    min_len_ratio = min_similarity / (2.0 - min_similarity) if min_similarity < 2.0 else 1.0
    for i in range(len(cands)):
        la, ca, cnt_a, a = cands[i]
        for j in range(i + 1, len(cands)):
            lb, cb, cnt_b, b = cands[j]
            if la < lb * min_len_ratio:
                break
            if tuple(a.tokens) == tuple(b.tokens):
                continue
            overlap = sum((cnt_a & cnt_b).values())
            if (2.0 * overlap) / (la + lb) < min_similarity:
                continue
            ratio = SequenceMatcher(None, ca, cb, autojunk=False).ratio()
            if ratio >= min_similarity:
                left, right = (a, b) if (a.file, a.lineno, a.qualname) <= (b.file, b.lineno, b.qualname) else (b, a)
                near.append((ratio, left, right))
    near.sort(key=lambda item: -item[0])
    return {'identical': identical, 'renamed': renamed, 'near': near}


# ----------------------------------------------------------------------------- block duplicates

_GUI_BOILERPLATE_MARKERS = frozenset({
    'QWidget', 'QVBoxLayout', 'QHBoxLayout', 'QGridLayout', 'QLabel', 'QCheckBox',
    'QPushButton', 'QComboBox', 'QSpinBox', 'QDoubleSpinBox', 'QLineEdit', 'QFrame',
    'QTabWidget', 'QScrollArea', 'QGroupBox', 'QFormLayout', 'QImage', 'QPainter',
    'QPixmap', 'QSvgRenderer', 'setContentsMargins', 'setSpacing', 'setHorizontalSpacing',
    'setVerticalSpacing', 'addWidget', 'addLayout', 'addStretch', 'setStyleSheet',
    'addTab', 'setObjectName', 'blockSignals', 'setChecked', 'setDevicePixelRatio',
})

# Manually verified classifications from Phase 3 code review (keyed by clone_kind + endpoints + min_nodes).
VERIFIED_BLOCK_NOTES: dict[tuple, tuple[str, str]] = {
    ('INTRA_FUNCTION_CLONE', 'source/clangames.py', 'ClanGames._handle_cg_troops', 150): (
        'TRUE_CLONE',
        'Đã xác minh thủ công: vòng lặp tap+HSV 20 lần bị lặp nguyên khối giữa lượt đầu và lượt thử lại.',
    ),
    ('INTRA_FUNCTION_CLONE', 'source/vision/autoit_ocr.py', 'normalize_yellow_loot', 100): (
        'TRUE_CLONE',
        'Đã xác minh thủ công: điều kiện lọc pixel vàng lặp nguyên khối trên cửa sổ và toàn ảnh.',
    ),
    ('EXACT_BLOCK', 'source/clangames.py', 'ClanGames._busy', 'source/clangames.py', 'ClanGames._failed', 100): (
        'TRUE_CLONE',
        'Đã xác minh thủ công: khối cắt ROI màu quanh CLAN_GAMES_COLOR_TEST trùng nhau.',
    ),
    ('EXACT_BLOCK', 'source/crb/form_window.py', 'FormMainWindow._build_cg_cat_page',
     'source/crb/form_window.py', 'FormMainWindow._build_tree_cat_page', 90): (
        'GUI_BOILERPLATE',
        'Đã xác minh thủ công: khuôn dựng trang lưới checkbox Qt lặp lại ở 2 tab.',
    ),
    ('EXACT_BLOCK', 'source/crb/icons.py', 'logo_pixmap', 'source/crb/icons.py', 'pixmap', 55): (
        'GUI_BOILERPLATE',
        'Đã xác minh thủ công: khối render SVG qua QImage/QPainter/QPixmap DPI 2.0 lặp lại.',
    ),
}


def _iter_statement_suites(stmts: list[ast.stmt]):
    """Yield contiguous statement lists without crossing branch/scope boundaries."""
    yield stmts
    for stmt in stmts:
        for attr in ('body', 'orelse', 'finalbody'):
            sub = getattr(stmt, attr, None)
            if isinstance(sub, list) and sub:
                yield from _iter_statement_suites(sub)
        for handler in getattr(stmt, 'handlers', ()) or ():
            if handler.body:
                yield from _iter_statement_suites(handler.body)
        for case in getattr(stmt, 'cases', ()) or ():
            if case.body:
                yield from _iter_statement_suites(case.body)


def _stmt_ast_nodes(stmt: ast.stmt) -> int:
    return _count_ast_nodes([stmt])


def _renumber_block_tokens(raw_stmt_tokens: list[list[str]]) -> list[str]:
    """Renumber function-local sentinel tokens deterministically inside a block slice."""
    bmap: dict[str, str] = {}
    out: list[str] = []
    for toks in raw_stmt_tokens:
        for tok in toks:
            if '\x01' in tok:
                prefix, rest = tok.split('\x01', 1)
                if ':' in rest:
                    vname, suffix = rest.split(':', 1)
                    suffix = ':' + suffix
                else:
                    vname, suffix = rest, ''
                slot = bmap.get(vname)
                if slot is None:
                    slot = f'B{len(bmap)}'
                    bmap[vname] = slot
                out.append(f'{prefix}{slot}{suffix}')
            else:
                out.append(tok)
        out.append('STMT_END')
    return out


def _block_hash(tokens: list[str]) -> str:
    return hashlib.blake2b('\x00'.join(tokens).encode('utf-8'), digest_size=12).hexdigest()


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(getattr(body[0], 'value', None), ast.Constant)
            and isinstance(body[0].value.value, str)):
        return body[1:]
    return body


def _classify_block(clone_kind: str, occs: list[dict], sample_tokens: list[str],
                    similarity: float, core_a: list[str] | None = None,
                    core_b: list[str] | None = None) -> tuple[str, str, bool, str]:
    """Return (classification, confidence, verified, reason). Never auto-assigns TRUE_CLONE."""
    if len(occs) == 2:
        a, b = occs[0], occs[1]
        min_n = min(a['ast_node_count'], b['ast_node_count'])
        for key, (cls, reason) in VERIFIED_BLOCK_NOTES.items():
            if key[0] != clone_kind:
                continue
            if len(key) == 4 and a['file'] == b['file'] and a['qualname'] == b['qualname']:
                if (a['file'], a['qualname']) == (key[1], key[2]) and min_n >= key[3]:
                    return cls, 'high', True, reason
            elif len(key) == 6:
                pair = sorted([(a['file'], a['qualname']), (b['file'], b['qualname'])])
                expected = sorted([(key[1], key[2]), (key[3], key[4])])
                if pair == expected and min_n >= key[5]:
                    return cls, 'high', True, reason

    gui_hits = 0
    for tok in sample_tokens:
        for marker in _GUI_BOILERPLATE_MARKERS:
            if marker in tok:
                gui_hits += 1
                break
    all_ui = all(o['file'].startswith('source/crb/') for o in occs)
    if gui_hits >= 3 or (all_ui and gui_hits >= 1):
        return (
            'GUI_BOILERPLATE',
            'medium',
            False,
            'Khối cấu hình/dựng widget Qt lặp khuôn giao diện; cân nhắc giữ nguyên hoặc tách helper nhỏ nếu thật sự cần.',
        )

    if clone_kind == 'NEAR_BLOCK' and core_a is not None and core_b is not None:
        set_a = {t for t in core_a if t.startswith(('ATTR:', 'G:', 'IMP:', 'N:'))}
        set_b = {t for t in core_b if t.startswith(('ATTR:', 'G:', 'IMP:', 'N:'))}
        sym_diff = len(set_a ^ set_b)
        if similarity < 0.92 and sym_diff >= 3:
            return (
                'DIFFERENT_RESPONSIBILITY',
                'low',
                False,
                f'Khung điều khiển giống nhau ({similarity:.0%}) nhưng gọi {sym_diff} API/thuộc tính khác nhau.',
            )
        return (
            'NEEDS_REVIEW',
            'medium' if similarity >= 0.92 else 'low',
            False,
            f'Khối gần giống ({similarity:.0%}); cần đọc code để xác định trùng logic hay khác trách nhiệm.',
        )

    return (
        'NEEDS_REVIEW',
        'high' if clone_kind in ('EXACT_BLOCK', 'RENAMED_BLOCK', 'INTRA_FUNCTION_CLONE', 'INLINE_FUNCTION_CLONE') else 'medium',
        False,
        f'Ứng viên {clone_kind} (chưa xác minh thủ công); kiểm tra side effect trước khi quyết định.',
    )


def find_block_duplicates(modules: dict[str, ModuleInfo], *,
                          min_stmts: int = 4,
                          min_nodes: int = 30,
                          min_similarity: float = 0.85,
                          max_bucket_pairs: int = 250) -> dict:
    """Detect EXACT_BLOCK, RENAMED_BLOCK, NEAR_BLOCK, INLINE_FUNCTION_CLONE, INTRA_FUNCTION_CLONE."""
    lines_cache: dict[str, list[str]] = {}
    suites: list[dict] = []
    fn_body_hashes: dict[str, list[dict]] = defaultdict(list)

    for _mname, info in sorted(modules.items()):
        mod_imp: dict[str, str] = {}
        for node in info.tree.body:
            if isinstance(node, ast.Import):
                for a in node.names:
                    mod_imp[(a.asname or a.name).split('.')[0]] = a.name
            elif isinstance(node, ast.ImportFrom) and dotted_base(node) != '__future__':
                base = '.' * node.level + dotted_base(node)
                for a in node.names:
                    mod_imp[a.asname or a.name] = f'{base}.{a.name}' if base else a.name
        try:
            file_lines = info.path.read_text(encoding='utf-8').splitlines()
        except OSError:
            file_lines = []
        lines_cache[info.rel] = file_lines

        def walk_fns(node: ast.AST, prefix: str = ''):
            for child in getattr(node, 'body', ()):
                if isinstance(child, ast.ClassDef):
                    walk_fns(child, qualname_stack(child, prefix))
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qn = qualname_stack(child, prefix)
                    fn_scope = _collect_scope_bindings(
                        child.body, params=_param_names(child.args), scope_id=0, raw_locals=True
                    )
                    top_body = _strip_docstring(list(child.body))
                    for st_list in _iter_statement_suites(top_body):
                        if len(st_list) < min_stmts:
                            continue
                        raw_stmts: list[list[str]] = []
                        stmt_nodes: list[int] = []
                        for st in st_list:
                            toks: list[str] = []
                            stack = [_Scope(-1, is_class=True), fn_scope]
                            _walk_ast_tokens(st, stack, toks, [1], mod_imp, info.module_globals, None, False)
                            raw_stmts.append(toks)
                            stmt_nodes.append(_stmt_ast_nodes(st))
                        su = {
                            'file': info.rel,
                            'qualname': qn,
                            'stmts': st_list,
                            'raw_stmts': raw_stmts,
                            'nodes': stmt_nodes,
                            'is_top_body': st_list is top_body,
                        }
                        suites.append(su)
                        if st_list is top_body and sum(stmt_nodes) >= min_nodes:
                            full_toks = _renumber_block_tokens(raw_stmts)
                            fn_body_hashes[_block_hash(full_toks)].append({
                                'file': info.rel,
                                'qualname': qn,
                                'stmts': len(st_list),
                                'nodes': sum(stmt_nodes),
                            })

        walk_fns(info.tree)

    # 1. Exact / Renamed / Intra / Inline via k-shingle anchor hashing + maximal extension
    anchors: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for sid, su in enumerate(suites):
        raw_stmts = su['raw_stmts']
        for i in range(len(raw_stmts) - min_stmts + 1):
            toks = _renumber_block_tokens(raw_stmts[i:i + min_stmts])
            anchors[_block_hash(toks)].append((sid, i))

    raw_matches: list[dict] = []
    covered_anchors: set[tuple[int, int, int, int]] = set()
    for h, occs in anchors.items():
        if len(occs) < 2:
            continue
        for idx_a in range(len(occs)):
            sa, ia = occs[idx_a]
            sua = suites[sa]
            for idx_b in range(idx_a + 1, len(occs)):
                sb, ib = occs[idx_b]
                if sa == sb and abs(ia - ib) < min_stmts:
                    continue
                if (sa, ia, sb, ib) in covered_anchors:
                    continue
                sub = suites[sb]
                k = min_stmts
                while ia + k < len(sua['stmts']) and ib + k < len(sub['stmts']):
                    if sa == sb and ia + k >= ib:
                        break
                    ta = _renumber_block_tokens(sua['raw_stmts'][ia:ia + k + 1])
                    tb = _renumber_block_tokens(sub['raw_stmts'][ib:ib + k + 1])
                    if ta != tb:
                        break
                    k += 1
                for step in range(k - min_stmts + 1):
                    covered_anchors.add((sa, ia + step, sb, ib + step))
                nodes_a = sum(sua['nodes'][ia:ia + k])
                nodes_b = sum(sub['nodes'][ib:ib + k])
                if nodes_a < min_nodes or nodes_b < min_nodes:
                    continue
                norm_toks = _renumber_block_tokens(sua['raw_stmts'][ia:ia + k])
                norm_h = _block_hash(norm_toks)
                sa_start = sua['stmts'][ia].lineno
                sa_end = getattr(sua['stmts'][ia + k - 1], 'end_lineno', sa_start)
                sb_start = sub['stmts'][ib].lineno
                sb_end = getattr(sub['stmts'][ib + k - 1], 'end_lineno', sb_start)
                raw_matches.append({
                    'hash': norm_h,
                    'tokens': norm_toks,
                    'stmts': k,
                    'nodes': nodes_a,
                    'a': {'sid': sa, 'idx': ia, 'end_idx': ia + k, 'file': sua['file'],
                          'qualname': sua['qualname'], 'start': sa_start, 'end': sa_end,
                          'is_full_fn': sua['is_top_body'] and ia == 0 and k == len(sua['stmts'])},
                    'b': {'sid': sb, 'idx': ib, 'end_idx': ib + k, 'file': sub['file'],
                          'qualname': sub['qualname'], 'start': sb_start, 'end': sb_end,
                          'is_full_fn': sub['is_top_body'] and ib == 0 and k == len(sub['stmts'])},
                })

    # Subsume contained matches across nested/outer suites using total AST nodes & line-range containment.
    raw_matches.sort(key=lambda m: (-m['nodes'], -m['stmts'], m['a']['file'], m['a']['start']))
    maximal: list[dict] = []
    for cand in raw_matches:
        ca, cb = cand['a'], cand['b']
        contained = False
        for kept in maximal:
            ka, kb = kept['a'], kept['b']
            if (ca['file'] == ka['file'] and ca['qualname'] == ka['qualname']
                    and cb['file'] == kb['file'] and cb['qualname'] == kb['qualname']
                    and ka['start'] <= ca['start'] and ca['end'] <= ka['end']
                    and kb['start'] <= cb['start'] and cb['end'] <= kb['end']):
                contained = True
                break
            if (ca['file'] == kb['file'] and ca['qualname'] == kb['qualname']
                    and cb['file'] == ka['file'] and cb['qualname'] == ka['qualname']
                    and kb['start'] <= ca['start'] and ca['end'] <= kb['end']
                    and ka['start'] <= cb['start'] and cb['end'] <= kb['end']):
                contained = True
                break
        if not contained:
            maximal.append(cand)

    def _raw_block_text(occ: dict) -> str:
        lines = lines_cache.get(occ['file'], [])
        return '\n'.join(ln.strip() for ln in lines[occ['start'] - 1:occ['end']])

    # Group maximal matches by normalized hash + clone_kind.
    grouped_occ: dict[tuple[str, str], dict[tuple, dict]] = defaultdict(dict)
    grouped_meta: dict[tuple[str, str], dict] = {}
    exact_pair_keys: set[tuple] = set()
    for m in maximal:
        a, b = m['a'], m['b']
        exact_pair_keys.add(tuple(sorted([
            (a['file'], a['qualname'], a['start'], a['end']),
            (b['file'], b['qualname'], b['start'], b['end']),
        ])))
        if a['file'] == b['file'] and a['qualname'] == b['qualname']:
            ckind = 'INTRA_FUNCTION_CLONE'
        elif m['hash'] in fn_body_hashes and (a['is_full_fn'] != b['is_full_fn']):
            ckind = 'INLINE_FUNCTION_CLONE'
        else:
            ckind = 'EXACT_BLOCK' if _raw_block_text(a) == _raw_block_text(b) else 'RENAMED_BLOCK'

        gkey = (m['hash'], ckind)
        for side in (a, b):
            okey = (side['file'], side['qualname'], side['start'], side['end'])
            grouped_occ[gkey][okey] = {
                'file': side['file'],
                'qualname': side['qualname'],
                'start_line': side['start'],
                'end_line': side['end'],
                'statement_count': m['stmts'],
                'ast_node_count': m['nodes'],
                'is_full_fn': side['is_full_fn'],
            }
        grouped_meta[gkey] = {'tokens': m['tokens'], 'stmts': m['stmts'], 'nodes': m['nodes']}

    # 2. Near blocks via rare-token-pair inverted index (sub-quadratic & non-overlapping).
    near_blocks: list[dict] = []
    block_cands: list[dict] = []
    for sid, su in enumerate(suites):
        stmts = su['stmts']
        for i in range(0, len(stmts) - min_stmts + 1, min_stmts):
            nodes = sum(su['nodes'][i:i + min_stmts])
            if nodes < min_nodes:
                continue
            norm_toks = _renumber_block_tokens(su['raw_stmts'][i:i + min_stmts])
            core = [t for t in _core_tokens(norm_toks) if t != 'STMT_END']
            if len(core) < 16:
                continue
            start_ln = stmts[i].lineno
            end_ln = getattr(stmts[i + min_stmts - 1], 'end_lineno', start_ln)
            block_cands.append({
                'sid': sid,
                'file': su['file'],
                'qualname': su['qualname'],
                'start': start_ln,
                'end': end_ln,
                'stmts': min_stmts,
                'nodes': nodes,
                'hash': _block_hash(norm_toks),
                'core': core,
                'counter': Counter(core),
            })

    token_df: Counter = Counter()
    for bc in block_cands:
        sigs = {t for t in bc['core'] if t.startswith(('ATTR:', 'IMP:', 'N:', 'G:'))}
        for s in sigs:
            token_df[s] += 1
    max_df = max(12, int(len(block_cands) * 0.15))
    inv_index: dict[tuple[str, str], list[int]] = defaultdict(list)
    for bidx, bc in enumerate(block_cands):
        # Index by pairs of the rarest 5 API/attribute tokens in the block (selective & complete).
        sigs = sorted(
            (t for t in {t for t in bc['core'] if t.startswith(('ATTR:', 'IMP:', 'N:', 'G:'))}
             if 2 <= token_df[t] <= max_df),
            key=lambda t: (token_df[t], t),
        )[:5]
        for p_i in range(len(sigs)):
            for p_j in range(p_i + 1, len(sigs)):
                inv_index[(sigs[p_i], sigs[p_j])].append(bidx)

    seen_near_pairs: set[tuple[int, int]] = set()
    incomplete = False
    skipped_reasons: list[str] = []
    min_len_ratio = min_similarity / (2.0 - min_similarity)
    for sig_pair, idxs in inv_index.items():
        if len(idxs) > 80:
            incomplete = True
            skipped_reasons.append(f'signature pair {sig_pair} truncated ({len(idxs)} -> 80)')
            idxs = idxs[:80]
        checks = 0
        for p_i in range(len(idxs)):
            ia = idxs[p_i]
            ba = block_cands[ia]
            for p_j in range(p_i + 1, len(idxs)):
                ib = idxs[p_j]
                if checks >= max_bucket_pairs:
                    incomplete = True
                    skipped_reasons.append(f'signature pair {sig_pair} pair cap ({max_bucket_pairs})')
                    break
                pair_id = (min(ia, ib), max(ia, ib))
                if pair_id in seen_near_pairs:
                    continue
                seen_near_pairs.add(pair_id)
                bb = block_cands[ib]
                if ba['hash'] == bb['hash']:
                    continue
                if ba['file'] == bb['file'] and ba['qualname'] == bb['qualname']:
                    if not (ba['end'] < bb['start'] or bb['end'] < ba['start']):
                        continue
                la, lb = len(ba['core']), len(bb['core'])
                if min(la, lb) < max(la, lb) * min_len_ratio:
                    continue
                overlap = sum((ba['counter'] & bb['counter']).values())
                if (2.0 * overlap) / (la + lb) < min_similarity:
                    continue
                checks += 1
                ratio = SequenceMatcher(None, ba['core'], bb['core'], autojunk=False).ratio()
                if ratio >= min_similarity:
                    pkey = tuple(sorted([
                        (ba['file'], ba['qualname'], ba['start'], ba['end']),
                        (bb['file'], bb['qualname'], bb['start'], bb['end']),
                    ]))
                    if pkey in exact_pair_keys:
                        continue
                    covered_by_exact = any(
                        m['a']['file'] == ba['file'] and m['a']['qualname'] == ba['qualname']
                        and m['b']['file'] == bb['file'] and m['b']['qualname'] == bb['qualname']
                        and m['a']['start'] <= ba['start'] and ba['end'] <= m['a']['end']
                        and m['b']['start'] <= bb['start'] and bb['end'] <= m['b']['end']
                        for m in maximal
                    ) or any(
                        m['b']['file'] == ba['file'] and m['b']['qualname'] == ba['qualname']
                        and m['a']['file'] == bb['file'] and m['a']['qualname'] == bb['qualname']
                        and m['b']['start'] <= ba['start'] and ba['end'] <= m['b']['end']
                        and m['a']['start'] <= bb['start'] and bb['end'] <= m['a']['end']
                        for m in maximal
                    )
                    if not covered_by_exact:
                        near_blocks.append({'ratio': ratio, 'a': ba, 'b': bb})

    # Deduplicate overlapping near_blocks across nested suites for the same function pair.
    near_blocks.sort(key=lambda nb: (-nb['ratio'], -min(nb['a']['nodes'], nb['b']['nodes'])))
    dedup_near: list[dict] = []
    for nb in near_blocks:
        ba, bb = nb['a'], nb['b']
        overlaps = False
        for kept in dedup_near:
            ka, kb = kept['a'], kept['b']
            same_dir = (
                ba['file'] == ka['file'] and ba['qualname'] == ka['qualname']
                and bb['file'] == kb['file'] and bb['qualname'] == kb['qualname']
                and not (ba['end'] < ka['start'] or ka['end'] < ba['start'])
                and not (bb['end'] < kb['start'] or kb['end'] < bb['start'])
            )
            swap_dir = (
                ba['file'] == kb['file'] and ba['qualname'] == kb['qualname']
                and bb['file'] == ka['file'] and bb['qualname'] == ka['qualname']
                and not (ba['end'] < kb['start'] or kb['end'] < ba['start'])
                and not (bb['end'] < ka['start'] or ka['end'] < bb['start'])
            )
            if same_dir or swap_dir:
                overlaps = True
                break
        if not overlaps:
            dedup_near.append(nb)
    near_blocks = dedup_near

    groups: list[dict] = []
    findings: list[dict] = []
    seq = 0
    for (_h, ckind), occ_map in sorted(
        grouped_occ.items(),
        key=lambda kv: (-grouped_meta[kv[0]]['stmts'], -grouped_meta[kv[0]]['nodes'], kv[0][1]),
    ):
        occs = sorted(occ_map.values(), key=lambda o: (o['file'], o['start_line'], o['qualname']))
        if len(occs) < 2:
            continue
        seq += 1
        gid = f'BLK-{seq:04d}'
        meta = grouped_meta[(_h, ckind)]
        cls, conf, verified, reason = _classify_block(ckind, occs, meta['tokens'], 1.0)
        group_entry = {
            'group_id': gid,
            'clone_kind': ckind,
            'statement_count': meta['stmts'],
            'ast_node_count': meta['nodes'],
            'similarity': 1.0,
            'confidence': conf,
            'classification': cls,
            'verified': verified,
            'reason': reason,
            'occurrences': occs,
        }
        groups.append(group_entry)
        for idx, occ in enumerate(occs, 1):
            findings.append({
                'finding_id': f'{gid}-{idx:02d}',
                'group_id': gid,
                'clone_kind': ckind,
                'file': occ['file'],
                'qualname': occ['qualname'],
                'start_line': occ['start_line'],
                'end_line': occ['end_line'],
                'statement_count': occ['statement_count'],
                'ast_node_count': occ['ast_node_count'],
                'similarity': 1.0,
                'confidence': conf,
                'classification': cls,
                'verified': verified,
                'reason': reason,
            })

    near_blocks.sort(key=lambda nb: (-nb['ratio'], nb['a']['file'], nb['a']['start']))
    for nb in near_blocks:
        seq += 1
        gid = f'BLK-{seq:04d}'
        ba, bb = nb['a'], nb['b']
        occs = sorted([
            {'file': ba['file'], 'qualname': ba['qualname'],
             'start_line': ba['start'], 'end_line': ba['end'],
             'statement_count': ba['stmts'], 'ast_node_count': ba['nodes']},
            {'file': bb['file'], 'qualname': bb['qualname'],
             'start_line': bb['start'], 'end_line': bb['end'],
             'statement_count': bb['stmts'], 'ast_node_count': bb['nodes']},
        ], key=lambda o: (o['file'], o['start_line'], o['qualname']))
        cls, conf, verified, reason = _classify_block(
            'NEAR_BLOCK', occs, ba['core'], nb['ratio'], ba['core'], bb['core']
        )
        group_entry = {
            'group_id': gid,
            'clone_kind': 'NEAR_BLOCK',
            'statement_count': ba['stmts'],
            'ast_node_count': min(ba['nodes'], bb['nodes']),
            'similarity': round(nb['ratio'], 4),
            'confidence': conf,
            'classification': cls,
            'verified': verified,
            'reason': reason,
            'occurrences': occs,
        }
        groups.append(group_entry)
        for idx, occ in enumerate(occs, 1):
            findings.append({
                'finding_id': f'{gid}-{idx:02d}',
                'group_id': gid,
                'clone_kind': 'NEAR_BLOCK',
                'file': occ['file'],
                'qualname': occ['qualname'],
                'start_line': occ['start_line'],
                'end_line': occ['end_line'],
                'statement_count': occ['statement_count'],
                'ast_node_count': occ['ast_node_count'],
                'similarity': round(nb['ratio'], 4),
                'confidence': conf,
                'classification': cls,
                'verified': verified,
                'reason': reason,
            })

    return {
        'config': {
            'min_stmts': min_stmts,
            'min_nodes': min_nodes,
            'min_similarity': min_similarity,
        },
        'suites_scanned': len(suites),
        'incomplete': incomplete,
        'skipped_reasons': skipped_reasons,
        'groups': groups,
        'findings': findings,
    }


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

    def record(tree):
        loaded_names = set()
        aliases = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                usage[node.id] += 1
                if isinstance(node.ctx, ast.Load):
                    loaded_names.add(node.id)
            elif isinstance(node, ast.Attribute):
                usage[node.attr] += 1
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                usage[node.value] += 1
            elif isinstance(node, ast.ImportFrom):
                aliases.extend(alias for alias in node.names if alias.asname)
        # "from utils import wait_until as _wait" is a call to wait_until only
        # if the importing module actually uses the alias.
        for alias in aliases:
            if alias.asname in loaded_names:
                usage[alias.name] += 1

    for info in modules.values():
        record(info.tree)
    # Tools, benchmarks and the launcher call source functions too; a name used only from
    # there is not dead. Out-of-tree vendor code is not scanned.
    for folder, pattern in (('tools', '**/*.py'), ('benchmarks', '**/*.py'), ('runtime', '*.py')):
        for path in sorted((ROOT / folder).glob(pattern)):
            try:
                tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            except (OSError, SyntaxError):
                continue
            record(tree)
    findings = []
    documented = _documented_names()
    for sym in symbols:
        if sym.kind != 'function' or '.' in sym.qualname:
            continue
        if sym.qualname in DEAD_CODE_EXEMPT_NAMES:
            continue
        if (sym.file, sym.qualname) in DETACHED_ENTRY_POINTS:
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


_STATE_MUTATING_METHODS = frozenset({
    'update', 'clear', 'pop', 'popitem', 'setdefault', 'append', 'extend',
    'insert', 'remove', 'sort', 'reverse', 'add', 'discard',
})


def _extract_attr_chain(expr: ast.AST) -> list[str] | None:
    parts: list[str] = []
    cur = expr
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        parts.reverse()
        return parts
    return None


def analyze_state_ownership(modules: dict[str, ModuleInfo]) -> dict:
    """Trace owners, readers, confirmed/suspected writers across module globals & class attributes."""
    known = set(modules.keys())
    owners: dict[str, str] = {}
    mod_classes: dict[str, set[str]] = {}

    for mname, info in modules.items():
        for g in info.module_globals:
            owners.setdefault(f'{mname}.{g}', mname)
        cls_names: set[str] = set()
        for node in info.tree.body:
            if isinstance(node, ast.ClassDef):
                cls_names.add(node.name)
                for ch in node.body:
                    if isinstance(ch, ast.Assign):
                        for t in ch.targets:
                            if isinstance(t, ast.Name):
                                owners.setdefault(f'{mname}.{node.name}.{t.id}', mname)
                    elif isinstance(ch, ast.AnnAssign) and isinstance(ch.target, ast.Name):
                        owners.setdefault(f'{mname}.{node.name}.{ch.target.id}', mname)
        mod_classes[mname] = cls_names

    confirmed_writers: dict[str, set[str]] = defaultdict(set)
    suspected_writers: dict[str, set[str]] = defaultdict(set)
    readers: dict[str, set[str]] = defaultdict(set)
    write_details: dict[str, list[dict]] = defaultdict(list)

    for mname, info in sorted(modules.items()):
        # Build per-module import alias table (`local_name -> ('mod', target)` or `('sym', target, attr)`).
        aliases: dict[str, tuple] = {}
        for node in ast.walk(info.tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name in known:
                        aliases[a.asname or a.name.split('.')[0]] = ('mod', a.name)
                    else:
                        top = a.name.split('.')[0]
                        if top in known:
                            aliases[a.asname or top] = ('mod', top)
            elif isinstance(node, ast.ImportFrom) and dotted_base(node) != '__future__':
                base = dotted_base(node)
                if node.level:
                    pkg = mname.split('.')[:-1]
                    up = node.level - 1
                    if up:
                        pkg = pkg[:-up] if up <= len(pkg) else []
                    base = '.'.join(pkg + ([base] if base else []))
                for a in node.names:
                    local = a.asname or a.name
                    sub = f'{base}.{a.name}' if base else a.name
                    if sub in known:
                        aliases[local] = ('mod', sub)
                    elif base in known:
                        aliases[local] = ('sym', base, a.name)

        def resolve_chain(expr: ast.AST) -> str | None:
            chain = _extract_attr_chain(expr)
            if not chain:
                return None
            head = chain[0]
            if head in aliases:
                al = aliases[head]
                if al[0] == 'mod':
                    if len(chain) >= 2:
                        rest = '.'.join(chain[1:3])
                        target = f'{al[1]}.{rest}'
                        return target
                elif al[0] == 'sym':
                    if len(chain) == 1:
                        return f'{al[1]}.{al[2]}'
                    return f'{al[1]}.{al[2]}.{chain[1]}'
            if head in mod_classes.get(mname, ()) and len(chain) >= 2:
                return f'{mname}.{head}.{chain[1]}'
            return None

        # Own-module global declarations, `globals()['X'] = ...`, and module-level subscript/method writes
        for node in info.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local_globals: set[str] = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Global):
                        local_globals.update(sub.names)
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Assign):
                        for t in sub.targets:
                            if isinstance(t, ast.Name) and t.id in local_globals:
                                q = f'{mname}.{t.id}'
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': sub.lineno, 'kind': 'global_assign'})
                            elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in info.module_globals:
                                q = f'{mname}.{t.value.id}'
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': sub.lineno, 'kind': 'global_subscript_assign'})
                            elif (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Call)
                                  and isinstance(t.value.func, ast.Name) and t.value.func.id == 'globals'
                                  and isinstance(t.slice, ast.Constant) and isinstance(t.slice.value, str)):
                                q = f'{mname}.{t.slice.value}'
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': sub.lineno, 'kind': 'globals_dict_assign'})
                    elif isinstance(sub, ast.AugAssign):
                        if isinstance(sub.target, ast.Name) and sub.target.id in local_globals:
                            q = f'{mname}.{sub.target.id}'
                            confirmed_writers[q].add(mname)
                            write_details[q].append({'module': mname, 'line': sub.lineno, 'kind': 'global_augassign'})
                    elif isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr in _STATE_MUTATING_METHODS:
                        if isinstance(sub.func.value, ast.Name) and sub.func.value.id in info.module_globals:
                            q = f'{mname}.{sub.func.value.id}'
                            confirmed_writers[q].add(mname)
                            write_details[q].append({'module': mname, 'line': sub.lineno, 'kind': f'method:{sub.func.attr}'})

        # Walk each function/module body separately so `local_aliases` never bleed across functions.
        def scan_block_nodes(nodes: list[ast.AST]) -> None:
            local_aliases: dict[str, str] = {}
            for root in nodes:
                if isinstance(root, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    scan_block_nodes(list(root.body))
                    continue
                for node in ast.walk(root):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not root:
                        scan_block_nodes(list(node.body))
                        continue
                    if isinstance(node, ast.Assign):
                        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                            q_val = resolve_chain(node.value)
                            if q_val:
                                local_aliases[node.targets[0].id] = q_val
                        for t in node.targets:
                            if isinstance(t, ast.Attribute):
                                q = resolve_chain(t)
                                if q:
                                    confirmed_writers[q].add(mname)
                                    write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'attr_assign'})
                            elif isinstance(t, ast.Subscript):
                                q = resolve_chain(t.value)
                                if q:
                                    confirmed_writers[q].add(mname)
                                    write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'subscript_assign'})
                                elif isinstance(t.value, ast.Name) and t.value.id in local_aliases:
                                    q_al = local_aliases[t.value.id]
                                    suspected_writers[q_al].add(mname)
                                    write_details[q_al].append({'module': mname, 'line': node.lineno, 'kind': 'alias_subscript_assign'})
                    elif isinstance(node, ast.AugAssign):
                        if isinstance(node.target, ast.Attribute):
                            q = resolve_chain(node.target)
                            if q:
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'attr_augassign'})
                        elif isinstance(node.target, ast.Subscript):
                            q = resolve_chain(node.target.value)
                            if q:
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'subscript_augassign'})
                    elif isinstance(node, ast.Delete):
                        for t in node.targets:
                            if isinstance(t, ast.Attribute):
                                q = resolve_chain(t)
                                if q:
                                    confirmed_writers[q].add(mname)
                                    write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'attr_delete'})
                            elif isinstance(t, ast.Subscript):
                                q = resolve_chain(t.value)
                                if q:
                                    confirmed_writers[q].add(mname)
                                    write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'subscript_delete'})
                    elif isinstance(node, ast.Call):
                        if isinstance(node.func, ast.Attribute) and node.func.attr in _STATE_MUTATING_METHODS:
                            q = resolve_chain(node.func.value)
                            if q:
                                confirmed_writers[q].add(mname)
                                write_details[q].append({'module': mname, 'line': node.lineno, 'kind': f'method:{node.func.attr}'})
                            elif isinstance(node.func.value, ast.Name) and node.func.value.id in local_aliases:
                                q_al = local_aliases[node.func.value.id]
                                suspected_writers[q_al].add(mname)
                                write_details[q_al].append({'module': mname, 'line': node.lineno, 'kind': f'alias_method:{node.func.attr}'})
                        elif isinstance(node.func, ast.Name) and node.func.id == 'setattr' and node.args:
                            if isinstance(node.args[0], ast.Name) and node.args[0].id in aliases:
                                al = aliases[node.args[0].id]
                                if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                                    if al[0] == 'mod':
                                        q = f'{al[1]}.{node.args[1].value}'
                                        confirmed_writers[q].add(mname)
                                        write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'setattr'})
                                    elif al[0] == 'sym':
                                        q = f'{al[1]}.{al[2]}.{node.args[1].value}'
                                        confirmed_writers[q].add(mname)
                                        write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'setattr'})
                                else:
                                    q = f'{al[1]}.*'
                                    suspected_writers[q].add(mname)
                                    write_details[q].append({'module': mname, 'line': node.lineno, 'kind': 'dynamic_setattr'})
                        elif isinstance(node.func, ast.Name) and node.func.id == 'getattr' and len(node.args) >= 2:
                            if isinstance(node.args[0], ast.Name) and node.args[0].id in aliases:
                                al = aliases[node.args[0].id]
                                if isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                                    q = f'{al[1]}.{node.args[1].value}' if al[0] == 'mod' else f'{al[1]}.{al[2]}.{node.args[1].value}'
                                    readers[q].add(mname)
                    elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                        q = resolve_chain(node)
                        if q:
                            readers[q].add(mname)

        scan_block_nodes(list(info.tree.body))

    # Also treat module-level `cls.attr` writes inside classmethods/staticmethods of owning module.
    for mname, info in modules.items():
        for node in info.tree.body:
            if isinstance(node, ast.ClassDef):
                cls_name = node.name
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Assign):
                        for t in sub.targets:
                            if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                                    and t.value.id in (cls_name, 'cls', 'A')):
                                q = f'{mname}.{cls_name}.{t.attr}'
                                if q in owners:
                                    confirmed_writers[q].add(mname)

    all_states = sorted(set(owners) | set(confirmed_writers) | set(suspected_writers))
    shared_findings: list[dict] = []
    all_records: list[dict] = []
    for q in all_states:
        owner = owners.get(q)
        if owner is None:
            # Infer owner from qualified module prefix
            parts = q.split('.')
            for k in range(len(parts) - 1, 0, -1):
                cand = '.'.join(parts[:k])
                if cand in modules:
                    owner = cand
                    break
            owner = owner or parts[0]

        cw = sorted(confirmed_writers.get(q, set()))
        sw = sorted(suspected_writers.get(q, set()) - set(cw))
        all_w = sorted(set(cw) | set(sw))
        rd = sorted(readers.get(q, set()) - set(all_w) - {owner})
        if not all_w and not rd:
            continue
        # Only states that are defined/known (or mutated externally / multiply written) are reported as shared.
        is_shared = len(all_w) > 1 or any(w != owner for w in all_w)
        # Filter out non-state function calls (e.g. `mod.func` read without attribute assignment).
        if not is_shared and q not in owners:
            continue
        roles = {owner: 'OWNER'}
        for r in rd:
            roles[r] = 'READER'
        for w in sw:
            roles[w] = 'SUSPECTED_WRITER'
        for w in cw:
            roles[w] = 'CONFIRMED_WRITER'
        rec = {
            'state': q,
            'owner': owner,
            'writers': all_w,
            'confirmed_writers': cw,
            'suspected_writers': sw,
            'readers': rd,
            'roles': roles,
            'classification': 'SHARED_MUTABLE_STATE' if is_shared else 'OWNED_STATE',
            'details': write_details.get(q, []),
        }
        all_records.append(rec)
        if is_shared:
            shared_findings.append(rec)

    return {'shared': shared_findings, 'all': all_records}


def state_ownership(modules: dict[str, ModuleInfo]) -> list[dict]:
    """Module-level or shared class mutable state written by multiple modules or outside owner."""
    return analyze_state_ownership(modules)['shared']


def config_ownership_details(modules: dict[str, ModuleInfo]) -> dict:
    """Distinguish multi-module config readers, key writers, and JSON file write paths."""
    readers: dict[str, set[str]] = defaultdict(set)
    writers: dict[str, set[str]] = defaultdict(set)
    json_writers: dict[str, set[str]] = defaultdict(set)
    json_readers: dict[str, set[str]] = defaultdict(set)

    for mname, info in modules.items():
        for key in info.config_keys:
            readers[key].add(mname)
        has_file_write = False
        file_literals: set[str] = set()
        for node in ast.walk(info.tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if (isinstance(t, ast.Subscript)
                            and isinstance(t.slice, ast.Constant)
                            and is_config_key(t.slice.value)):
                        base_name = t.value.id if isinstance(t.value, ast.Name) else ''
                        attr_name = t.value.attr if isinstance(t.value, ast.Attribute) else ''
                        if base_name not in ('environ', 'os') and attr_name != 'environ':
                            writers[t.slice.value].add(mname)
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in ('write_text', 'write_bytes', 'dump'):
                        has_file_write = True
                    elif node.func.attr == 'setdefault' and node.args:
                        first = node.args[0]
                        if isinstance(first, ast.Constant) and is_config_key(first.value):
                            base_name = node.func.value.id if isinstance(node.func.value, ast.Name) else ''
                            if base_name != 'environ':
                                writers[first.value].add(mname)
                elif isinstance(node.func, ast.Name) and node.func.id == 'open' and len(node.args) >= 2:
                    mode = node.args[1]
                    if isinstance(mode, ast.Constant) and isinstance(mode.value, str) and any(
                        m in mode.value for m in ('w', 'a', '+')
                    ):
                        has_file_write = True
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.endswith(('.json', '.config')):
                    file_literals.add(Path(node.value).name)
        for fn in file_literals:
            json_readers[fn].add(mname)
            if has_file_write:
                json_writers[fn].add(mname)

    shared_readers = [{'key': key, 'readers': sorted(names)}
                      for key, names in sorted(readers.items()) if len(names) > 1]
    shared_writers = [{'key': key, 'writers': sorted(names)}
                      for key, names in sorted(writers.items()) if len(names) > 1]
    shared_json_writers = [{'file': fn, 'writers': sorted(names), 'readers': sorted(json_readers[fn])}
                           for fn, names in sorted(json_writers.items()) if len(names) > 1]
    return {
        'shared_readers': shared_readers,
        'total_reads': sum(len(names) for names in readers.values()),
        'key_writers': [{'key': key, 'writers': sorted(names)} for key, names in sorted(writers.items())],
        'shared_key_writers': shared_writers,
        'shared_json_writers': shared_json_writers,
    }


def _rule_item(item_id: str, display: str, *, file: str = '', symbol: str = '',
               kind: str = '', metrics: dict | None = None) -> dict:
    return {
        'id': item_id,
        'display': display,
        'file': file,
        'symbol': symbol,
        'kind': kind,
        'metrics': metrics or {},
    }


def _dup_group_entry(group: list[Symbol], kind: str) -> dict:
    ordered = sorted(group, key=lambda s: (s.file, s.lineno, s.qualname))
    display = ', '.join(f'{s.file}:{s.lineno} {s.qualname}' for s in ordered)
    item_id = ' | '.join(sorted(f'{s.file} {s.qualname}' for s in ordered))
    return _rule_item(
        item_id,
        display,
        file=ordered[0].file,
        symbol=ordered[0].qualname,
        kind=kind,
        metrics={'members': len(ordered)},
    )


def architecture_rules(modules, symbols, duplicates, upward, cycles, dead,
                       block_duplicates: dict | None = None,
                       shared_state: list[dict] | None = None) -> list[dict]:
    """Dune checks with a severity. Blocking NEW/WORSENED items fail the build against baseline."""
    raw_rules = []

    cycle_items = [
        _rule_item(' <-> '.join(sorted(c)), ' <-> '.join(c), kind='import-cycle')
        for c in cycles
    ]
    raw_rules.append({
        'id': 'dune.import-cycle',
        'severity': 'error',
        'summary': 'Vòng import ở cấp module (import trong hàm được báo riêng)',
        'items': cycle_items,
    })

    upward_items = [
        _rule_item(f'{a} -> {b}', f'{a} -> {b}', kind='upward-dependency')
        for a, b in upward
    ]
    raw_rules.append({
        'id': 'dune.upward-dependency',
        'severity': 'error',
        'summary': 'Module tầng thấp import module tầng cao',
        'items': upward_items,
    })

    long_items = [
        _rule_item(
            f'{s.file} {s.qualname}',
            f'{s.file}:{s.lineno} {s.qualname} ({s.line_count} dòng)',
            file=s.file,
            symbol=s.qualname,
            kind='long-function',
            metrics={'line_count': s.line_count},
        )
        for s in symbols if s.kind == 'function' and s.line_count > 120
    ]
    raw_rules.append({
        'id': 'dune.long-function',
        'severity': 'warn',
        'summary': 'Hàm dài hơn 120 dòng',
        'items': long_items,
    })

    cc_items = [
        _rule_item(
            f'{s.file} {s.qualname}',
            f'{s.file}:{s.lineno} {s.qualname} (CC={s.complexity})',
            file=s.file,
            symbol=s.qualname,
            kind='complexity',
            metrics={'complexity': s.complexity},
        )
        for s in symbols if s.kind == 'function' and s.complexity > 25
    ]
    raw_rules.append({
        'id': 'dune.complexity',
        'severity': 'warn',
        'summary': 'Độ phức tạp vòng (cyclomatic) > 25',
        'items': cc_items,
    })

    big_items = []
    for info in modules.values():
        line_count = sum(1 for _ in info.path.open(encoding='utf-8'))
        if line_count > 1500:
            big_items.append(_rule_item(
                info.rel,
                f'{info.rel} ({line_count} dòng)',
                file=info.rel,
                kind='large-file',
                metrics={'line_count': line_count},
            ))
    raw_rules.append({
        'id': 'dune.large-file',
        'severity': 'warn',
        'summary': 'File nguồn dài hơn 1500 dòng',
        'items': big_items,
    })

    raw_rules.append({
        'id': 'dune.exact-duplicate',
        'severity': 'warn',
        'summary': 'Nhóm hàm trùng khít (độ tin cậy cao)',
        'items': [_dup_group_entry(g, 'exact-duplicate') for g in duplicates['identical']],
    })

    raw_rules.append({
        'id': 'dune.renamed-duplicate',
        'severity': 'warn',
        'summary': 'Nhóm hàm cùng cấu trúc, khác tên (độ tin cậy cao)',
        'items': [_dup_group_entry(g, 'renamed-duplicate') for g in duplicates['renamed']],
    })

    near_items = []
    for ratio, a, b in duplicates['near']:
        disp = f'{a.file}:{a.lineno} {a.qualname} <-> {b.file}:{b.lineno} {b.qualname} ({ratio:.0%})'
        near_items.append(_rule_item(
            baseline_key(disp),
            disp,
            file=a.file,
            symbol=f'{a.qualname} <-> {b.qualname}',
            kind='near-duplicate',
            metrics={'duplicate_score': round(ratio, 4)},
        ))
    raw_rules.append({
        'id': 'dune.near-duplicate',
        'severity': 'warn',
        'summary': 'Cặp logic gần giống nhau (ứng viên, chưa hợp nhất)',
        'items': near_items,
    })

    lazy_items = [
        _rule_item(
            f'{name} -> {target}',
            f'{name} -> {target} (dòng {line})',
            file=info.rel,
            symbol=target,
            kind='lazy-import',
        )
        for name, info in sorted(modules.items())
        for target, line in info.lazy_imports
        if target != name
    ]
    raw_rules.append({
        'id': 'dune.lazy-import',
        'severity': 'info',
        'summary': 'Import bên trong hàm (late binding; không tính vào vòng import)',
        'items': lazy_items,
    })

    dead_items = [
        _rule_item(
            f'{v["file"]} {v["name"]}',
            f'{v["file"]}:{v["line"]} {v["name"]}',
            file=v['file'],
            symbol=v['name'],
            kind='dead-code',
            metrics={'confidence': v.get('confidence', 'confirmed')},
        )
        for v in dead
    ]
    raw_rules.append({
        'id': 'dune.dead-code',
        'severity': 'warn',
        'summary': 'Hàm cấp module không được tham chiếu',
        'items': dead_items,
    })

    block_items = []
    if block_duplicates:
        for grp in block_duplicates.get('groups', []):
            occ_desc = ', '.join(
                f"{o['file']}:{o['start_line']}-{o['end_line']} {o['qualname']}"
                for o in grp['occurrences'][:4]
            )
            if len(grp['occurrences']) > 4:
                occ_desc += f" (+{len(grp['occurrences']) - 4})"
            occ_id = ' | '.join(
                f"{o['file']} {o['qualname']}" for o in grp['occurrences']
            )
            block_items.append(_rule_item(
                f"{grp['clone_kind']}:{occ_id}",
                f"[{grp['clone_kind']}/{grp['classification']}] {occ_desc} "
                f"({grp['statement_count']} stmts, {grp['ast_node_count']} nodes, "
                f"{grp['similarity']:.0%})",
                file=grp['occurrences'][0]['file'],
                symbol=grp['occurrences'][0]['qualname'],
                kind='block-duplicate',
                metrics={
                    'clone_kind': grp['clone_kind'],
                    'classification': grp['classification'],
                    'similarity': grp['similarity'],
                },
            ))
    raw_rules.append({
        'id': 'dune.block-duplicate',
        'severity': 'info',
        'summary': 'Ứng viên trùng khối câu lệnh trong hàm (info; chi tiết ở BLOCK_DUPLICATES.md)',
        'items': block_items,
    })

    state_items = [
        _rule_item(
            s['state'],
            f"{s['state']} (owner={s.get('owner', '?')}, writers={', '.join(s['writers'])})",
            file=f"source/{s.get('owner', '').replace('.', '/')}.py" if s.get('owner') else '',
            symbol=s['state'],
            kind='state-ownership',
            metrics={'writers': len(s['writers']), 'readers': len(s.get('readers', []))},
        )
        for s in (shared_state or ())
    ]
    raw_rules.append({
        'id': 'dune.state-ownership',
        'severity': 'warn',
        'summary': 'Trạng thái dùng chung bị ghi từ nhiều module hoặc ngoài module sở hữu',
        'items': state_items,
    })

    # Full findings (never truncated here); display limits are applied only in Markdown/console.
    for rule in raw_rules:
        rule['violations'] = [it['display'] for it in rule['items']]
        rule['count'] = len(rule['items'])
    return raw_rules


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
    add('- Phạm vi chỉ mục: chỉ `source/`. `tools/`, `benchmarks/` và launcher được đọc để kiểm tra hàm có '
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
    add(md_table(['Rule', 'Mức', 'Số vi phạm', 'Mới/Xấu đi (block)'],
                 [[r['id'], r['severity'], r['count'],
                   len(baseline_diff.get(r['id'], []))] for r in rules]))
    add('')
    for rule in rules:
        if not rule['count']:
            continue
        add(f"### {rule['id']} — {rule['summary']}")
        add('')
        display_limit = 30 if rule['id'] == 'dune.lazy-import' else 60
        shown = rule['violations'][:display_limit]
        add('\n'.join(f'- {v}' for v in shown))
        if rule['count'] > len(shown):
            add(f'- … và {rule["count"] - len(shown)} mục nữa (đầy đủ trong '
                '`audit_findings.json`).')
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
        shown_near = duplicates['near'][:60]
        add(md_table(['Mức giống', 'A', 'B', 'Đề xuất'],
                     [[f'{ratio:.0%}', f'{a.file}:{a.lineno} `{a.qualname}`',
                       f'{b.file}:{b.lineno} `{b.qualname}`',
                       'Xem xét hợp nhất' if ratio >= 0.95 else 'Kiểm tra thủ công']
                      for ratio, a, b in shown_near]))
        if len(duplicates['near']) > len(shown_near):
            add(f'\n*Hiển thị {len(shown_near)}/{len(duplicates["near"])} cặp — '
                'đầy đủ trong `audit_findings.json`.*')
    else:
        add('Không có.')
    add('')
    add('*Giới hạn đã kiểm: mục này chỉ so khớp **toàn hàm**. Khối lệnh trùng bên trong hàm '
        'được quét riêng bởi `dune.block-duplicate`; xem `BLOCK_DUPLICATES.md` (kèm đối '
        'chiếu với phép quét 124 cửa sổ của Phase 2) và `block_duplicates.json` để lấy '
        'đầy đủ 428 nhóm, không bị cắt ở 60 cặp.*')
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
    add('`confirmed` = không xuất hiện ở bất kỳ file .py nào (source/tools/benchmarks/runtime); '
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
    add('### 6.1 Trạng thái cấp module / class bị ghi từ nhiều module hoặc ngoài chủ sở hữu')
    add('')
    if shared_state:
        add(md_table(['Trạng thái', 'Chủ sở hữu', 'Module ghi', 'Module đọc'],
                     [[s['state'], s.get('owner', ''), ', '.join(s['writers']),
                       ', '.join(s.get('readers', []))] for s in shared_state]))
        add('')
        add('Đây là các trạng thái dùng chung có nhiều nơi ghi hoặc bị ghi ngoài module sở hữu '
            '(chi tiết phân vai OWNER/READER/CONFIRMED_WRITER/SUSPECTED_WRITER và config JSON '
            'nằm trong `STATE_OWNERSHIP.md`).')
    else:
        add('Không có trạng thái nào bị ghi từ nhiều module.')
    add('')

    add('## 7. Chỉ mục symbol (đầy đủ trong `audit_index.json`)')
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
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('*Sinh bởi `tools/audit.py` (Engineering Harness).*')
    path.write_text('\n'.join(lines), encoding='utf-8')


def write_block_duplicates_report(path: Path, block_dups: dict) -> None:
    cfg = block_dups['config']
    groups = block_dups['groups']
    findings = block_dups['findings']
    by_kind = Counter(g['clone_kind'] for g in groups)
    by_cls = Counter(g['classification'] for g in groups)
    verified_cnt = sum(1 for g in groups if g['verified'])

    lines: list[str] = []
    add = lines.append
    add('# Báo cáo trùng lặp khối lệnh (Block Duplicate Detection)')
    add('')
    add(f'- Ngưỡng: tối thiểu **{cfg["min_stmts"]} câu lệnh**, **{cfg["min_nodes"]} AST nodes**, '
        f'tương đồng gần giống **>= {cfg["min_similarity"]:.0%}**.')
    add(f'- Số suite đã quét: **{block_dups["suites_scanned"]}**. '
        f'Trạng thái quét: **{"INCOMPLETE (đã chạm giới hạn bucket)" if block_dups["incomplete"] else "COMPLETE"}**.')
    add(f'- Tổng nhóm phát hiện: **{len(groups)}** (**{len(findings)}** vị trí; '
        f'đã xác minh thủ công: **{verified_cnt}**).')
    add('')
    add('## 1. Thống kê theo loại và phân loại')
    add('')
    add(md_table(['Loại clone', 'Số nhóm'], [[k, by_kind.get(k, 0)] for k in (
        'EXACT_BLOCK', 'RENAMED_BLOCK', 'NEAR_BLOCK', 'INLINE_FUNCTION_CLONE', 'INTRA_FUNCTION_CLONE'
    )]))
    add('')
    add(md_table(['Phân loại', 'Số nhóm'], [[k, by_cls.get(k, 0)] for k in (
        'TRUE_CLONE', 'GUI_BOILERPLATE', 'INTENTIONAL_DUPLICATION', 'DIFFERENT_RESPONSIBILITY', 'NEEDS_REVIEW'
    )]))
    add('')
    add('### Đối chiếu với phép quét thử nghiệm Phase 2 (124 cặp cửa sổ 4 câu lệnh)')
    add('')
    add('- Phép quét Phase 2 dùng cửa sổ cố định 4 câu lệnh theo từng cặp và so sánh AST thuần không '
        'khử chồng lấn hay kiểm soát ngưỡng AST node (`>= 30`), nên sinh nhiều cửa sổ con chồng lấn.')
    add('- Detector Phase 3 mở rộng khối dài nhất có ý nghĩa (`maximal span`), khử cửa sổ con bị bao phủ, '
        'gom nhóm theo hash chuẩn hoá (`V0, V1...` bảo toàn quan hệ biến), tách ranh giới `if/else/try`, '
        'và phân loại `GUI_BOILERPLATE` / `DIFFERENT_RESPONSIBILITY` / `NEEDS_REVIEW` / `TRUE_CLONE` (chỉ gắn khi đã xác minh thủ công).')
    exact_renamed_groups = [g for g in groups if g['clone_kind'] in ('EXACT_BLOCK', 'RENAMED_BLOCK')]
    exact_renamed_pairs = sum(
        n * (n - 1) // 2 for n in (len(g['occurrences']) for g in exact_renamed_groups))
    near_groups = by_kind.get('NEAR_BLOCK', 0)
    add(f'- Đối chiếu định lượng trên cùng cây nguồn (không đổi từ commit `63def14`): Phase 2 đo '
        f'**124 cặp** cửa sổ exact; detector Phase 3 gộp thành **{len(exact_renamed_groups)} nhóm '
        f'EXACT/RENAMED = {exact_renamed_pairs} cặp** (gồm cả cặp đổi tên và cụm >2 vị trí), cộng '
        f'**{near_groups} nhóm NEAR_BLOCK** (so khớp mờ >= 85%, mỗi nhóm 2 vị trí) mới thành '
        f'**{len(groups)} nhóm**. Con số 428 là tổng số nhóm ở ba mức, không phải 428 cặp mới; '
        'phần tăng thêm so với 124 đến từ lớp so khớp mờ, không phải mã nguồn thay đổi.')
    add('')
    if block_dups['skipped_reasons']:
        add('### Phạm vi bị cắt giảm (incomplete)')
        add('')
        for r in block_dups['skipped_reasons'][:30]:
            add(f'- {r}')
        add('')
    add('## 2. Danh sách nhóm khối trùng lặp (tối đa 80 nhóm hiển thị; đầy đủ trong `block_duplicates.json`)')
    add('')
    rows = []
    for g in groups[:80]:
        locs = '<br>'.join(
            f"`{o['file']}:{o['start_line']}-{o['end_line']}` `{o['qualname']}`"
            for o in g['occurrences'][:4]
        )
        if len(g['occurrences']) > 4:
            locs += f"<br>*(+{len(g['occurrences']) - 4} vị trí nữa)*"
        rows.append([
            g['group_id'],
            g['clone_kind'],
            f"{g['statement_count']} / {g['ast_node_count']}",
            f"{g['similarity']:.0%}",
            f"{g['classification']} ({'verified' if g['verified'] else g['confidence']})",
            locs,
            g['reason'],
        ])
    if rows:
        add(md_table(['Group', 'Loại', 'Stmts / Nodes', 'Sim', 'Phân loại', 'Vị trí', 'Lý do'], rows))
    else:
        add('Không phát hiện nhóm khối nào vượt ngưỡng.')
    add('')
    path.write_text('\n'.join(lines), encoding='utf-8')


def write_state_ownership_report(path: Path, state_analysis: dict, config_details: dict) -> None:
    shared = state_analysis['shared']
    lines: list[str] = []
    add = lines.append
    add('# Báo cáo quyền sở hữu trạng thái và cấu hình (State & Config Ownership)')
    add('')
    add('Phân vai: `OWNER` (module định nghĩa), `READER` (chỉ đọc), '
        '`CONFIRMED_WRITER` (gán/sửa/xoá trực tiếp), `SUSPECTED_WRITER` (sửa qua alias cục bộ hoặc `setattr` động), '
        '`SHARED_MUTABLE_STATE` (nhiều writer hoặc ghi ngoài `OWNER`).')
    add('')
    add('## 1. Trạng thái dùng chung (SHARED_MUTABLE_STATE)')
    add('')
    if shared:
        rows = []
        for s in shared:
            rows.append([
                s['state'],
                s['owner'],
                ', '.join(s['confirmed_writers']) or '—',
                ', '.join(s['suspected_writers']) or '—',
                ', '.join(s['readers']) or '—',
                s['classification'],
            ])
        add(md_table(['Trạng thái', 'OWNER', 'CONFIRMED_WRITER', 'SUSPECTED_WRITER', 'READER', 'Phân loại'], rows))
    else:
        add('Không phát hiện `SHARED_MUTABLE_STATE`.')
    add('')
    add('## 2. Trọng tâm kiểm tra (GUI / Worker / BotControl / ADB / Config)')
    add('')
    focus_prefixes = ('control.BotControl', 'main.GLOBAL_VISION', 'main.profile_loot_status',
                      'main.active_config', 'main.loot_full_confirmed_profiles',
                      'adb.', 'attack.deploy_zone.')
    focus_items = [r for r in state_analysis['all'] if r['state'].startswith(focus_prefixes)]
    if focus_items:
        add(md_table(['Trạng thái', 'OWNER', 'Writers', 'Readers', 'Trạng thái'],
                     [[r['state'], r['owner'], ', '.join(r['writers']) or '—',
                       ', '.join(r['readers']) or '—', r['classification']] for r in focus_items]))
    add('')
    add('## 3. Quyền sở hữu cấu hình & file JSON')
    add('')
    add(f'- Tổng lượt đọc config key: **{config_details["total_reads"]}** '
        f'({len(config_details["shared_readers"])} key có nhiều module đọc — **bình thường, không phải vi phạm**).')
    add(f'- Config key có nhiều module ghi: **{len(config_details["shared_key_writers"])}**.')
    add(f'- File JSON/config có nhiều đường ghi: **{len(config_details["shared_json_writers"])}**.')
    add('')
    if config_details['shared_key_writers']:
        add('### 3.1 Config key bị ghi từ nhiều module')
        add('')
        add(md_table(['Config key', 'Module ghi'],
                     [[w['key'], ', '.join(w['writers'])] for w in config_details['shared_key_writers']]))
        add('')
    if config_details['shared_json_writers']:
        add('### 3.2 File JSON/config có nhiều module ghi')
        add('')
        add(md_table(['File', 'Module ghi', 'Module có tham chiếu'],
                     [[j['file'], ', '.join(j['writers']), ', '.join(j['readers'])]
                      for j in config_details['shared_json_writers']]))
        add('')
    path.write_text('\n'.join(lines), encoding='utf-8')


# ----------------------------------------------------------------------------- baseline & gate

SUPPORTED_BASELINE_VERSIONS = (1, 2)
_METRIC_TAIL = re.compile(r' \([^()]*\)$')
_LINE_NO_RE = re.compile(r':\d+')


class BaselineError(ValueError):
    """Raised when the baseline file is missing, corrupt, or fails schema validation."""


def baseline_key(violation: str) -> str:
    """Stable identity of a violation that survives line shifts and metric changes."""
    cleaned = _METRIC_TAIL.sub('', _LINE_NO_RE.sub('', violation))
    if ' <-> ' in cleaned:
        parts = [p.strip() for p in cleaned.split(' <-> ', 1)]
        return ' <-> '.join(sorted(parts))
    return cleaned


def _items_for_rule(rule: dict) -> list[dict]:
    if 'items' in rule:
        return rule['items']
    return [
        _rule_item(baseline_key(v), v, kind=rule['id'])
        for v in rule.get('violations', [])
    ]


def baseline_ids(rules: list[dict]) -> dict[str, list[str]]:
    return {r['id']: [it['id'] for it in _items_for_rule(r)] for r in rules}


def build_baseline_payload(rules: list[dict], generated: str, *, version: int = 2) -> dict:
    if version == 1:
        return {'version': 1, 'generated': generated, 'rules': baseline_ids(rules)}
    grouped: dict[str, list[dict]] = {}
    for rule in rules:
        by_id: dict[str, dict] = {}
        for it in _items_for_rule(rule):
            eid = it['id']
            if eid not in by_id:
                by_id[eid] = {
                    'id': eid,
                    'file': it.get('file', ''),
                    'symbol': it.get('symbol', ''),
                    'kind': it.get('kind', rule['id']),
                    'metrics': dict(it.get('metrics') or {}),
                    'count': 1,
                }
            else:
                by_id[eid]['count'] += 1
        grouped[rule['id']] = list(by_id.values())
    return {'version': 2, 'generated': generated, 'rules': grouped}


def load_baseline(path: Path) -> dict:
    if not path.exists():
        raise BaselineError(f'missing baseline file: {path}')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise BaselineError(f'corrupt baseline JSON ({path}): {exc}') from exc
    if not isinstance(data, dict):
        raise BaselineError(f'invalid baseline schema ({path}): root must be an object')
    version = data.get('version')
    if version not in SUPPORTED_BASELINE_VERSIONS:
        raise BaselineError(f'invalid baseline version ({path}): {version!r}')
    rules_obj = data.get('rules')
    if not isinstance(rules_obj, dict):
        raise BaselineError(f'invalid baseline schema ({path}): rules must be an object')
    for rule_id, entries in rules_obj.items():
        if not isinstance(rule_id, str) or not isinstance(entries, list):
            raise BaselineError(f'invalid baseline rule {rule_id!r} in {path}')
        if version == 1:
            if not all(isinstance(e, str) for e in entries):
                raise BaselineError(f'invalid v1 entry in rule {rule_id!r}')
        else:
            for e in entries:
                if not isinstance(e, dict) or not isinstance(e.get('id'), str):
                    raise BaselineError(f'invalid v2 entry in rule {rule_id!r}')
                cnt = e.get('count', 1)
                if not isinstance(cnt, int) or isinstance(cnt, bool) or cnt < 1:
                    raise BaselineError(f'invalid v2 count in rule {rule_id!r}')
    return data


def _baseline_rule_records(raw_entries: list) -> tuple[Counter, dict[str, dict]]:
    counts: Counter = Counter()
    metrics_by_id: dict[str, dict] = {}
    for entry in raw_entries:
        if isinstance(entry, str):
            eid = baseline_key(entry)
            counts[eid] += 1
            metrics_by_id.setdefault(eid, {})
        elif isinstance(entry, dict):
            eid = baseline_key(entry['id']) if ' <-> ' in entry['id'] else entry['id']
            cnt = int(entry.get('count', 1))
            counts[eid] += cnt
            metrics_by_id.setdefault(eid, dict(entry.get('metrics') or {}))
    return counts, metrics_by_id


def _compare_item_metrics(curr: dict, base: dict) -> tuple[str, bool, str]:
    """Compare current vs baseline metrics for a matched identity.

    Returns (status, blocking, reason) where status is EXISTING/WORSENED/IMPROVED.
    Policy:
      - complexity increase -> WORSENED + BLOCK
      - line_count increase > 5 -> WORSENED + BLOCK; +1..5 -> WORSENED + WARN
      - duplicate_score increase > 0.02 -> WORSENED + WARN
    """
    if 'complexity' in curr and 'complexity' in base:
        c, b = curr['complexity'], base['complexity']
        if c > b:
            return 'WORSENED', True, f'CC {b} -> {c}'
        if c < b:
            return 'IMPROVED', False, f'CC {b} -> {c}'
    if 'line_count' in curr and 'line_count' in base:
        c, b = curr['line_count'], base['line_count']
        if c > b + 5:
            return 'WORSENED', True, f'lines {b} -> {c}'
        if c > b:
            return 'WORSENED', False, f'lines {b} -> {c}'
        if c < b:
            return 'IMPROVED', False, f'lines {b} -> {c}'
    if 'duplicate_score' in curr and 'duplicate_score' in base:
        c, b = curr['duplicate_score'], base['duplicate_score']
        if c > b + 0.02:
            return 'WORSENED', False, f'score {b:.2f} -> {c:.2f}'
        if c < b - 0.02:
            return 'IMPROVED', False, f'score {b:.2f} -> {c:.2f}'
    return 'EXISTING', False, ''


def evaluate_baseline(rules: list[dict], baseline: dict) -> dict:
    """Evaluate all rules against baseline using multiset identity + metric deltas."""
    known = baseline.get('rules', {})
    report = {
        'new': defaultdict(list),
        'worsened': defaultdict(list),
        'improved': defaultdict(list),
        'resolved': defaultdict(list),
        'existing': defaultdict(int),
        'blocking': defaultdict(list),
        'warnings': defaultdict(list),
    }
    for rule in rules:
        rid = rule['id']
        sev = rule.get('severity', 'warn')
        blocks_allowed = sev in ('error', 'warn')
        base_counts, base_metrics = _baseline_rule_records(known.get(rid, []))
        items = _items_for_rule(rule)

        seen_curr: Counter = Counter()
        matched_ids: set[str] = set()
        for it in items:
            eid = it['id']
            seen_curr[eid] += 1
            if seen_curr[eid] > base_counts.get(eid, 0):
                report['new'][rid].append(it['display'])
                if blocks_allowed:
                    report['blocking'][rid].append(it['display'])
                else:
                    report['warnings'][rid].append(it['display'])
            else:
                if eid not in matched_ids:
                    matched_ids.add(eid)
                    status, is_blocking, reason = _compare_item_metrics(
                        it.get('metrics') or {}, base_metrics.get(eid, {})
                    )
                    if status == 'WORSENED':
                        detail = f'{it["display"]} [{reason}]'
                        report['worsened'][rid].append(detail)
                        if blocks_allowed and is_blocking:
                            report['blocking'][rid].append(detail)
                        else:
                            report['warnings'][rid].append(detail)
                    elif status == 'IMPROVED':
                        report['improved'][rid].append(f'{it["display"]} [{reason}]')
                    else:
                        report['existing'][rid] += 1
                else:
                    report['existing'][rid] += 1

        for eid, bcnt in base_counts.items():
            ccnt = seen_curr.get(eid, 0)
            if ccnt < bcnt:
                for _ in range(bcnt - ccnt):
                    report['resolved'][rid].append(eid)

    return {k: dict(v) for k, v in report.items()}


def compare_baseline(rules: list[dict], baseline: dict) -> dict[str, list[str]]:
    return evaluate_baseline(rules, baseline)['blocking']


def migrate_baseline(old_baseline: dict, rules: list[dict], generated: str) -> dict:
    """Migrate a v1/v2 baseline to v2, enriching ONLY entries already present in old_baseline."""
    known = old_baseline.get('rules', {})
    curr_by_rule = {}
    for rule in rules:
        by_id: dict[str, list[dict]] = defaultdict(list)
        for it in _items_for_rule(rule):
            by_id[it['id']].append(it)
        curr_by_rule[rule['id']] = by_id

    migrated_rules: dict[str, list[dict]] = {}
    for rid, raw_entries in known.items():
        base_counts, base_metrics = _baseline_rule_records(raw_entries)
        curr_map = curr_by_rule.get(rid, {})
        out_entries: list[dict] = []
        for eid, bcnt in base_counts.items():
            matched = curr_map.get(eid, [])
            sample = matched[0] if matched else {}
            metrics = dict(sample.get('metrics') or base_metrics.get(eid, {}))
            out_entries.append({
                'id': eid,
                'file': sample.get('file', ''),
                'symbol': sample.get('symbol', ''),
                'kind': sample.get('kind', rid),
                'metrics': metrics,
                'count': min(bcnt, len(matched)) if matched else bcnt,
            })
        migrated_rules[rid] = out_entries
    return {'version': 2, 'generated': generated, 'rules': migrated_rules}


def _rel_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Clash Rekt Bot static audit (read-only)')
    parser.add_argument('--min-similarity', type=float, default=0.85)
    parser.add_argument('--min-block-stmts', type=int, default=4)
    parser.add_argument('--min-block-nodes', type=int, default=30)
    parser.add_argument('--baseline', default=str(BASELINE))
    parser.add_argument('--update-baseline', action='store_true')
    parser.add_argument('--bootstrap-baseline', action='store_true')
    parser.add_argument('--migrate-baseline', action='store_true')
    parser.add_argument('--reports', default=str(REPORTS))
    args = parser.parse_args(argv)

    reports = Path(args.reports).resolve()
    if reports.is_relative_to(BASELINE.parent):
        parser.error('--reports must be outside the repository reports/ directory')
    reports.mkdir(parents=True, exist_ok=True)
    baseline_path = Path(args.baseline)

    modules, symbols = load_modules()
    cycles = strongly_connected(modules)
    upward = upward_edges(modules)
    duplicates = find_duplicates(symbols, args.min_similarity)
    block_dups = find_block_duplicates(
        modules,
        min_stmts=args.min_block_stmts,
        min_nodes=args.min_block_nodes,
        min_similarity=args.min_similarity,
    )
    unused = unused_imports(modules, symbols)
    dead = dead_code(symbols, modules)
    config_details = config_ownership_details(modules)
    shared_config, config_reads = config_details['shared_readers'], config_details['total_reads']
    state_analysis = analyze_state_ownership(modules)
    shared_state = state_analysis['shared']
    rules = architecture_rules(modules, symbols, duplicates, upward, cycles, dead,
                               block_duplicates=block_dups, shared_state=shared_state)

    generated = datetime.now().isoformat(timespec='seconds')

    if args.bootstrap_baseline:
        if baseline_path.exists():
            print(f'[audit] ERROR: baseline already exists: {_rel_path(baseline_path)}',
                  file=sys.stderr)
            return 2
        payload = build_baseline_payload(rules, generated, version=2)
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[audit] baseline bootstrapped -> {_rel_path(baseline_path)}')
        return 0

    if args.migrate_baseline:
        try:
            old_baseline = load_baseline(baseline_path)
        except BaselineError as exc:
            print(f'[audit] ERROR: {exc}', file=sys.stderr)
            return 2
        payload = migrate_baseline(old_baseline, rules, generated)
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[audit] baseline migrated to v2 -> {_rel_path(baseline_path)}')
        return 0

    baseline = None
    baseline_error = None
    if not args.update_baseline:
        try:
            baseline = load_baseline(baseline_path)
        except BaselineError as exc:
            baseline_error = str(exc)

    eval_report = evaluate_baseline(rules, baseline) if baseline is not None else {
        'new': {}, 'worsened': {}, 'improved': {}, 'resolved': {},
        'existing': {}, 'blocking': {}, 'warnings': {},
    }
    blocking_violations = eval_report['blocking']

    index = {
        'generated': generated,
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
        'config_ownership': config_details,
        'shared_state': shared_state,
        'rules': [
            {'id': r['id'], 'severity': r['severity'], 'count': r['count'],
             'violations': r['violations']}
            for r in rules
        ],
        'baseline_evaluation': {
            'new': eval_report['new'],
            'worsened': eval_report['worsened'],
            'improved': eval_report['improved'],
            'resolved': eval_report['resolved'],
            'warnings': eval_report['warnings'],
        },
        'new_violations_vs_baseline': blocking_violations,
    }
    (reports / 'audit_findings.json').write_text(
        json.dumps(findings, ensure_ascii=False, indent=1), encoding='utf-8')
    (reports / 'block_duplicates.json').write_text(
        json.dumps(block_dups, ensure_ascii=False, indent=1), encoding='utf-8')
    write_block_duplicates_report(reports / 'BLOCK_DUPLICATES.md', block_dups)
    write_state_ownership_report(reports / 'STATE_OWNERSHIP.md', state_analysis, config_details)

    write_report(reports / 'AUDIT_HARNESS.md', modules=modules, symbols=symbols,
                 duplicates=duplicates, cycles=cycles, upward=upward, unused=unused,
                 dead=dead, shared_config=shared_config, config_reads=config_reads,
                 rules=rules, baseline_diff=blocking_violations, similarity=args.min_similarity,
                 shared_state=shared_state)

    if args.update_baseline:
        payload = build_baseline_payload(rules, generated, version=2)
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[audit] baseline -> {_rel_path(baseline_path)}')
        return 0

    documented_dead = sum(1 for d in dead if d.get('confidence') == 'documented')
    print(f'[audit] modules={len(modules)} symbols={len(symbols)} '
          f'cycles={len(cycles)} upward={len(upward)} '
          f'dup(identical/renamed/near)='
          f'{len(duplicates["identical"])}/{len(duplicates["renamed"])}/{len(duplicates["near"])} '
          f'unused={len(unused)} dead={len(dead)}'
          f'{f" ({documented_dead} documented)" if documented_dead else ""}')
    print(f'[audit] report -> {_rel_path(reports / "AUDIT_HARNESS.md")}')

    if baseline_error is not None:
        print(f'[audit] ERROR: {baseline_error}', file=sys.stderr)
        return 2
    if eval_report['warnings']:
        for rid, items in eval_report['warnings'].items():
            for item in items[:10]:
                print(f'[audit] WARN {rid}: {item}')
    if blocking_violations:
        print('[audit] BLOCKING violations vs baseline:')
        for rule_id, items in blocking_violations.items():
            for item in items[:20]:
                print(f'  {rule_id}: {item}')
        return 1
    print('[audit] no new or worsened blocking violations vs baseline')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
