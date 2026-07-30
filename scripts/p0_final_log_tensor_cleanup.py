#!/usr/bin/env python3
"""
P0 Final Cleanup: Replace remaining 'Log-Scalar' with 'Log-Scalar'

This script handles all remaining occurrences in:
- Whitepapers (.tex files)
- Technical documentation (.md files outside docs/)
- Source code comments (.py files)

Chief Architect Decision: Full consistency across ALL files.
"""

from pathlib import Path


def replace_in_file(filepath: Path) -> bool:
    """Replace Log-Scalar with Log-Scalar in a file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')

        # Check if file contains Log-Scalar (case-insensitive)
        if 'Log-Scalar' not in content and 'log-scalar' not in content.lower():
            return False

        # Replace all case variations
        new_content = (
            content
            .replace('Log-Scalar', 'Log-Scalar')
            .replace('log-scalar', 'log-scalar')
            .replace('LOG-SCALAR', 'LOG-SCALAR')
            .replace('Log-scalar', 'Log-scalar')
        )

        if new_content != content:
            filepath.write_text(new_content, encoding='utf-8')
            return True
        return False

    except Exception as e:
        print(f"  ⚠️  Error in {filepath}: {e}")
        return False


def main():
    print("🔍 P0 Final Cleanup: Replacing remaining 'Log-Scalar' → 'Log-Scalar'\n")

    # Scan all relevant file types
    extensions = ['*.md', '*.tex', '*.py', '*.rst', '*.txt']
    files_updated = 0
    total_scanned = 0

    for ext in extensions:
        for filepath in Path('.').rglob(ext):
            # Skip hidden directories and build artifacts
            if any(part.startswith('.') for part in filepath.parts):
                continue
            if 'node_modules' in filepath.parts or '__pycache__' in filepath.parts:
                continue

            total_scanned += 1
            if replace_in_file(filepath):
                files_updated += 1
                print(f"  ✅ Updated: {filepath}")

    print(f"\n📊 Summary:")
    print(f"  Total files scanned: {total_scanned}")
    print(f"  Files updated: {files_updated}")

    if files_updated > 0:
        print(f"\n✅ P0 terminology cleanup complete across entire codebase")
    else:
        print(f"\nℹ️  No remaining 'Log-Scalar' occurrences found")


if __name__ == '__main__':
    main()
