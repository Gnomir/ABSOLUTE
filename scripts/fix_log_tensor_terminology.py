#!/usr/bin/env python3
"""
Batch replace 'Log-Scalar' with 'Log-Scalar' across all documentation files.

Directive: Mathematician-Critique #1 from закінчити.txt
Reason: The formula contains no tensors - it's pure scalar arithmetic in log space.
"""

import os
from pathlib import Path


def replace_in_file(filepath: Path) -> bool:
    """Replace Log-Scalar with Log-Scalar in a single file."""
    try:
        content = filepath.read_text(encoding='utf-8')
        if 'Log-Scalar' in content or 'log-scalar' in content.lower():
            # Case-insensitive replacement preserving case pattern
            new_content = (
                content
                .replace('Log-Scalar', 'Log-Scalar')
                .replace('log-scalar', 'log-scalar')
                .replace('LOG-SCALAR', 'LOG-SCALAR')
            )
            filepath.write_text(new_content, encoding='utf-8')
            return True
        return False
    except Exception as e:
        print(f"  ⚠️  Error: {e}")
        return False


def main():
    docs_dir = Path('docs')
    if not docs_dir.exists():
        print("❌ docs/ directory not found")
        return

    updated_count = 0
    total_count = 0

    print("🔍 Scanning for 'Log-Scalar' occurrences in docs/...\n")

    for md_file in docs_dir.rglob('*.md'):
        total_count += 1
        if replace_in_file(md_file):
            updated_count += 1
            print(f"  ✅ Updated: {md_file.name}")

    print(f"\n📊 Summary:")
    print(f"  Total files scanned: {total_count}")
    print(f"  Files updated: {updated_count}")
    print(f"  Files unchanged: {total_count - updated_count}")

    if updated_count > 0:
        print(f"\n✅ Successfully replaced 'Log-Scalar' → 'Log-Scalar'")
    else:
        print(f"\nℹ️  No 'Log-Scalar' occurrences found")


if __name__ == '__main__':
    main()
