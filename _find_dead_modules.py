#!/usr/bin/env python3
"""Find dead core modules — never imported by any other file."""
import os
import re
import sys

core_dir = 'core'
modules = [f[:-3] for f in os.listdir(core_dir)
           if f.endswith('.py') and f != '__init__.py' and not f.startswith('_')]

# Also check subdirectories
for sub in os.listdir(core_dir):
    subpath = os.path.join(core_dir, sub)
    if os.path.isdir(subpath) and os.path.exists(os.path.join(subpath, '__init__.py')):
        modules.append(sub)

dead = []
for mod in sorted(modules):
    found = False
    pattern = re.compile(
        rf'(from core\.{re.escape(mod)}\b|import core\.{re.escape(mod)}\b)')
    for root, dirs, files in os.walk('.'):
        # Skip hidden dirs, venv, .git
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (
            '__pycache__', '.venv', 'ABSOLUTE_COLAB', '.git', 'node_modules', 'holomisha')]
        for f in files:
            if f.endswith('.py') and f != '_find_dead_modules.py':
                fpath = os.path.join(root, f)
                # Skip if this IS the module itself
                if os.path.normpath(fpath).startswith(os.path.normpath(os.path.join(core_dir, mod))):
                    continue
                try:
                    content = open(fpath, encoding='utf-8',
                                   errors='ignore').read()
                    if pattern.search(content):
                        found = True
                        break
                except:
                    pass
        if found:
            break
    if not found:
        dead.append(mod)

print(f"=== DEAD CORE MODULES ({len(dead)}/{len(modules)}) ===")
for m in dead:
    print(f"  DEAD: core/{m}")
print(f"\n=== ALIVE ({len(modules) - len(dead)}) ===")
for m in sorted(modules):
    if m not in dead:
        print(f"  ALIVE: core/{m}")
