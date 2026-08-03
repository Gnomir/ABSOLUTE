#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Project Utilities
Usage: python tools/absolutes.py <command> [args]

Commands:
  test <suite>     — Run tests (core|perf|military|aqoe|all|<pattern>)
  git              — Git status dashboard
  find <pattern>   — Search files by glob pattern
  grep <pattern>   — Search content in files
  count            — Count tests, LOC, files
  session <note>   — Log a session note
  help             — Show this help
"""

import sys
import os
import subprocess
import glob
import json
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = PROJECT_ROOT / "WORKSPACE"
SESSIONS_DIR = WORKSPACE / "sessions"


def run(cmd, cwd=None):
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True,
        cwd=str(cwd or PROJECT_ROOT),
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    )
    return result.stdout.strip(), result.stderr.strip(), result.returncode


def cmd_test(args):
    suite = args[0] if args else "core"
    suites = {
        "core": ("tests/", "-k", "not performance and not wasm"),
        "perf": ("tests/performance/",),
        "military": ("tests/military/tests/",),
        "aqoe": ("tests/", "-k", "aqoe or aqinn or aqua"),
        "all": ("tests/",),
    }
    if suite in suites:
        cmd = f"python -m pytest {suites[suite][0]} -q --tb=short"
        if len(suites[suite]) > 1:
            cmd += " " + " ".join(suites[suite][1:])
        print(f"=== Running: {suite} ===")
    else:
        cmd = f"python -m pytest tests/ -k '{suite}' -q --tb=short"
        print(f"=== Running pattern: {suite} ===")
    os.system(cmd)


def cmd_git(args):
    out, _, _ = run("git branch --show-current")
    print(f"BRANCH: {out}")
    out, _, _ = run("git log --oneline -5")
    print(f"\nRECENT COMMITS:\n{out}")
    out, _, _ = run("git status --short | head -40")
    print(f"\nWORKING TREE:\n{out}")
    out, _, _ = run("git status --short | wc -l")
    print(f"Total changed: {out}")


def cmd_find(args):
    pattern = args[0] if args else "*.py"
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != '__pycache__']
        for f in files:
            if glob.fnmatch.fnmatch(f, pattern):
                print(os.path.join(root, f))


def cmd_grep(args):
    pattern = args[0] if args else ""
    if not pattern:
        print("Usage: absolutes.py grep <pattern>")
        return
    result = subprocess.run(
        ["rg", "-l", pattern, "--type", "py", str(PROJECT_ROOT)],
        capture_output=True, text=True
    )
    if result.stdout:
        print(result.stdout)
    else:
        print(f"No matches for: {pattern}")


def cmd_count(args):
    # Count test files and test functions
    test_files = list(PROJECT_ROOT.glob("tests/**/test_*.py"))
    total_tests = 0
    for tf in test_files:
        content = tf.read_text(encoding="utf-8", errors="replace")
        total_tests += content.count("def test_")
    print(f"Test files: {len(test_files)}")
    print(f"Test functions: {total_tests}")

    # Count LOC
    py_files = list(PROJECT_ROOT.glob("**/*.py"))
    loc = 0
    for pf in py_files:
        try:
            loc += len(pf.read_text(encoding="utf-8", errors="replace").splitlines())
        except:
            pass
    print(f"Python files: {len(py_files)}")
    print(f"Python LOC: {loc:,}")


def cmd_session(args):
    note = " ".join(args) if args else ""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now().strftime("%Y-%m-%d")
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M")
    log_file = SESSIONS_DIR / f"{date_tag}.log"
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {note}\n")
    print(f"Logged: [{ts}] {note}")


COMMANDS = {
    "test": cmd_test,
    "git": cmd_git,
    "find": cmd_find,
    "grep": cmd_grep,
    "count": cmd_count,
    "session": cmd_session,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        print("Available commands:", ", ".join(COMMANDS.keys()))
        sys.exit(1)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
