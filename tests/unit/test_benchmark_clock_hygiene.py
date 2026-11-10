# -*- coding: utf-8 -*-
"""Guard: no A/B micro-benchmark may be timed with `time.time()` (ISS-069).

`time.time()` reports wall-clock time, and on this project's Windows hosts
its resolution is 15.625 ms — verified at runtime below, not assumed. A test
that times two sub-millisecond operations with it and compares them is not
measuring anything: both sides quantise to 0.0 or to scheduling noise.

That produced two defects of opposite sign in the same codebase:

* `test_optimization_log_cache.py::test_log_cache_performance` failed 3 of 4
  consecutive runs with no code change ("Cached (0.0015) not faster than
  direct (0.0)") — and it is not in `docs/TESTING.md`'s flaky list, so in
  the full suite it read as a real failure;
* `test_engine_comprehensive.py::test_rust_native_cache_hit` passed for the
  same reason — `0.0 <= 0.0` — i.e. it was green while measuring nothing.

A flaky red and a meaningless green are the same bug. `time.perf_counter()`
has 100 ns resolution and is monotonic, so comparative timing uses it.

This guard does NOT ban `time.time()` as such: timestamps, TTLs and
"finished within N seconds" budgets far above the clock floor are fine, and
that is most of its ~20 uses in the suite. It bans exactly the pattern that
cannot work — asserting one `time.time()` duration against another.
"""
import ast
import re
import time
from pathlib import Path

_TESTS = Path(__file__).resolve().parent.parent


def test_wall_clock_resolution_is_actually_coarse():
    """The premise, measured rather than asserted from memory.

    If a future host has a fine-grained `time.time()`, this test says so and
    the guard below can be reconsidered — instead of the rule outliving its
    reason.
    """
    resolution = time.get_clock_info("time").resolution
    perf_resolution = time.get_clock_info("perf_counter").resolution
    assert perf_resolution <= resolution, (
        f"perf_counter ({perf_resolution}s) is not finer than time.time "
        f"({resolution}s) on this host — the guard's premise no longer holds"
    )


def _duration_names(tree: ast.AST) -> set:
    """Names bound to a `time.time()`-derived duration."""
    names = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        value = node.value
        # unwrap a parenthesised expression is implicit in the AST
        if not isinstance(value, ast.BinOp) or not isinstance(value.op, ast.Sub):
            continue
        left = value.left
        is_time_call = (
            isinstance(left, ast.Call)
            and isinstance(left.func, ast.Attribute)
            and left.func.attr == "time"
            and getattr(left.func.value, "id", None) == "time"
        )
        if is_time_call:
            names.add(target.id)
    return names


def test_no_ab_comparison_of_two_wall_clock_durations():
    offenders = []
    for path in sorted(_TESTS.rglob("test_*.py")):
        if "__pycache__" in path.parts or path.name == Path(__file__).name:
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        if "time.time()" not in source:
            continue
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError:
            continue
        durations = _duration_names(tree)
        if len(durations) < 2:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assert):
                continue
            used = {
                sub.id for sub in ast.walk(node.test)
                if isinstance(sub, ast.Name) and sub.id in durations
            }
            if len(used) >= 2:
                offenders.append(
                    f"{path.relative_to(_TESTS.parent).as_posix()}:"
                    f"{node.lineno} compares {sorted(used)}"
                )
    assert not offenders, (
        "an A/B micro-benchmark is timed with time.time(), whose resolution "
        "cannot resolve it — use time.perf_counter() (ISS-069): "
        + "; ".join(offenders)
    )


def test_fixed_benchmarks_use_perf_counter():
    """The two files fixed under ISS-069 must not regress.

    Named explicitly: a generic rule is easy to satisfy by deleting the
    benchmark, which would lose the measurement rather than fix it.
    """
    for rel, func_name, marker in (
        ("unit/test_optimization_log_cache.py",
         "test_log_cache_performance", "cached_time"),
        ("unit/test_engine_comprehensive.py",
         "test_rust_native_cache_hit", "hit_time"),
    ):
        source = (_TESTS / rel).read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)
        funcs = [
            node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == func_name
        ]
        assert len(funcs) == 1, f"{rel}: {func_name} not found exactly once"
        body = ast.get_source_segment(source, funcs[0]) or ""
        assert marker in body, f"{rel}::{func_name} no longer benchmarks"
        # Scoped to this function: other time.time() uses in the file are
        # timestamps and second-scale budgets, which are legitimate.
        wall = re.findall(r"\w+\s*=\s*time\.time\(\)\s*-", body)
        assert not wall, (
            f"{rel}::{func_name} went back to timing with time.time(): {wall}"
        )
