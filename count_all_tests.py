#!/usr/bin/env python
"""
Quick test file counter for A.B.S.O.L.U.T.E. project
"""
import os
from pathlib import Path

root = Path(__file__).parent

# Count Python test files
py_test_files = list(root.rglob("test_*.py"))
py_test_files = [f for f in py_test_files if "node_modules" not in str(f)]

# Count TypeScript test files
ts_test_files = list(root.rglob("*.test.ts"))
ts_test_files = [f for f in ts_test_files if "node_modules" not in str(f)]

# Count Jest spec files
spec_files = list(root.rglob("*.spec.ts"))
spec_files = [f for f in spec_files if "node_modules" not in str(f)]

print("=" * 60)
print("  A.B.S.O.L.U.T.E. TEST DISCOVERY REPORT")
print("=" * 60)
print()
print(f"Python Test Files:      {len(py_test_files):,}")
print(f"TypeScript Test Files:  {len(ts_test_files):,}")
print(f"TypeScript Spec Files:  {len(spec_files):,}")
print(
    f"TOTAL TEST FILES:       {len(py_test_files) + len(ts_test_files) + len(spec_files):,}")
print()

# Estimate test functions (average 5 tests per file)
estimated_tests = (len(py_test_files) +
                   len(ts_test_files) + len(spec_files)) * 5
print(f"Estimated Test Functions: ~{estimated_tests:,}+")
print()

# Top test directories
print("Top Test Directories:")
dir_counts = {}
for f in py_test_files + ts_test_files:
    parts = f.parts
    if len(parts) > 2:
        top_dir = parts[1] if parts[0] == '.' else parts[0]
        dir_counts[top_dir] = dir_counts.get(top_dir, 0) + 1

for dir_name, count in sorted(dir_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
    print(f"  {dir_name:30s} {count:5d} files")

print()
print("=" * 60)
