#!/usr/bin/env python3
"""Fix remaining /overview references to /dashboard"""
import os

files_to_fix = [
    r"e:\A.B.S.O.L.U.T.E\web-platform\app\(auth)\2fa\verify\page.tsx",
    r"e:\A.B.S.O.L.U.T.E\web-platform\app\(dashboard)\onboarding\page.tsx",
]

for filepath in files_to_fix:
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        if '/overview' in content:
            content = content.replace('/overview', '/dashboard')
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✅ Updated: {filepath}")
        else:
            print(f"✓ Already updated: {filepath}")
    else:
        print(f"❌ Not found: {filepath}")

print("\nDone!")
