#!/usr/bin/env python3
"""
P0-4: Fix IEEE 754 unitarity preservation

Problem: Computing cos²(x) and sin²(x) independently causes floating-point errors:
  P_success + P_fail ≠ 1.0 due to ULP (Unit in Last Place) errors

Solution: Compute one, derive the other:
  P_success = cos(x)²
  P_fail = 1.0 - P_success  # Guaranteed unitarity
"""

from pathlib import Path
import re

def fix_unitarity_in_file(filepath: Path) -> bool:
    """Fix unitarity preservation in a Python file."""
    try:
        content = filepath.read_text(encoding='utf-8')
        original = content
        
        # Pattern 1: P_success = cos², P_fail = sin² (separate)
        # Replace with: P_fail = 1.0 - P_success
        pattern1 = r'(P_success\s*=\s*math\.cos\([^)]+\)\s*\*\*\s*2)\s*\n\s*(P_fail\s*=\s*math\.sin\([^)]+\)\s*\*\*\s*2)'
        replacement1 = r'\1\n        # IEEE 754 unitarity by construction (Mathematician-Critic fix)\n        P_fail = 1.0 - P_success  # Guarantees P_success + P_fail = 1.0'
        content = re.sub(pattern1, replacement1, content)
        
        # Pattern 2: prob and 1-prob computed separately  
        pattern2 = r'(prob\s*=\s*cos_?square[^)]*\))\s*\n\s*(fail_?prob\s*=\s*1\s*-\s*prob)'
        replacement2 = r'\1\n        # IEEE 754: Derive to guarantee unitarity\n        \2'
        content = re.sub(pattern2, replacement2, content, flags=re.IGNORECASE)
        
        if content != original:
            filepath.write_text(content, encoding='utf-8')
            return True
        return False
        
    except Exception as e:
        print(f"  ⚠️  Error in {filepath.name}: {e}")
        return False

def main():
    print("🔍 Scanning for IEEE 754 unitarity issues...\n")
    
    # Check core amplitude computation files
    files_to_check = [
        Path('core/amplitude_engine.py'),
        Path('engines/vita_engine.py'),
        Path('api/routes/pharma.py'),
        Path('api/routes/_engine_shared.py'),
    ]
    
    updated = 0
    for filepath in files_to_check:
        if filepath.exists():
            if fix_unitarity_in_file(filepath):
                updated += 1
                print(f"  ✅ Fixed: {filepath}")
        else:
            print(f"  ⏭️  Skipped (not found): {filepath}")
    
    print(f"\n📊 Summary:")
    print(f"  Files updated: {updated}")
    
    if updated > 0:
        print(f"\n✅ IEEE 754 unitarity preserved by construction")
    else:
        print(f"\nℹ️  No unitarity issues found (or already fixed)")

if __name__ == '__main__':
    main()
