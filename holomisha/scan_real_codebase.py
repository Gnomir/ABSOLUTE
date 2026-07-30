#!/usr/bin/env python3
"""Scan real codebase (excluding .qoder) for remaining hardening issues."""
import hashlib
import logging
import os


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

GARBLED = "\u0432\u20ac\u0459"
SKIP_DIRS = {".venv_new", ".venv", "__pycache__", ".git", "target", "node_modules", ".qoder"}
ROOT = os.path.dirname(os.path.abspath(__file__))

hash_issues = []
garbled_issues = []
print_issues = []
scanned = 0

for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    for fn in filenames:
        if not fn.endswith(".py"):
            continue
        fp = os.path.join(dirpath, fn)
        rel = os.path.relpath(fp, ROOT)
        try:
            with open(fp, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            continue
        scanned += 1
        for i, ln in enumerate(lines):
            st = ln.lstrip()
            if st.startswith("#"):
                continue
            # Active hash() builtins (not hashlib)
            if (" hash(" in ln or "= hash(" in ln or "(hash(" in ln):
                if '"hash(' not in ln and "'hash(" not in ln and "# " not in ln:
                    if "hashlib" not in ln and "not Python" not in ln:
                        hash_issues.append(f"{rel}:{i+1}: {ln.rstrip()[:100]}")
            # Garbled
            if GARBLED in ln and "_GARBLED_STR" not in ln and "GARBLED =" not in ln:
                garbled_issues.append(f"{rel}:{i+1}: {ln.rstrip()[:100]}")
            # Active print()
            if ("print(" in ln and "print_help" not in ln
                    and '"print(' not in ln and "'print(" not in ln
                    and "instead of print(" not in ln):
                print_issues.append(f"{rel}:{i+1}: {ln.rstrip()[:100]}")

print(f"Scanned: {scanned} files (real codebase, .qoder excluded)")
print()
print(f"=== hash() builtins: {len(hash_issues)} ===")
for x in hash_issues[:20]:
    print(f"  {x}")

print()
print(f"=== Garbled O(√N): {len(garbled_issues)} ===")
for x in garbled_issues[:20]:
    print(f"  {x}")

print()
print(f"=== Active print(): {len(print_issues)} ===")
for x in print_issues[:30]:
    print(f"  {x}")
