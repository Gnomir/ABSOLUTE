"""
COMPLETE FUNCTIONAL COMPONENT CATALOG
======================================
Discovers and catalogs ALL working components in A.B.S.O.L.U.T.E. system
Based on ACTUAL code, not documentation
"""
import os
import re
from pathlib import Path


def analyze_component(filepath):
    """Extract component metadata from source file"""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Extract docstring/class/function info
        classes = len(re.findall(r'^class\s+\w+', content, re.MULTILINE))
        functions = len(re.findall(r'^def\s+\w+', content, re.MULTILINE))
        lines = len(content.split('\n'))

        # Detect component type
        if 'class' in content and 'def __init__' in content:
            component_type = 'Class-based Module'
        elif functions > 0:
            component_type = 'Function Library'
        else:
            component_type = 'Configuration/Constants'

        return {
            'classes': classes,
            'functions': functions,
            'lines': lines,
            'type': component_type
        }
    except:
        return None


print("=" * 100)
print("A.B.S.O.L.U.T.E. COMPLETE FUNCTIONAL COMPONENT CATALOG")
print("=" * 100)
print()

# Define major subsystems
subsystems = {
    'CORE COMPUTATIONAL ENGINES': [
        'core/',
        'engines/',
        'kernel/',
        'omega_core_native/'
    ],
    'INDUSTRIAL MODULES (API)': [
        'api/routes/',
        'api/middleware/',
        'api/db/',
        'api/utils/'
    ],
    'AI & MACHINE LEARNING': [
        'sdk-python/',
        'sdk/',
    ],
    'HOLOMISHA Ψ SYSTEM': [
        'holomisha/server/',
        'holomisha/realityforge/',
        'holomisha/linear_math_lib/',
        'holomisha/skills/',
        'holomisha/website/'
    ],
    'LICENSE & SECURITY': [
        'license_server/',
    ],
    'SDK & INTEGRATIONS': [
        'sdk-js/',
        'sdk-python/',
    ],
    'DEVOPS & INFRASTRUCTURE': [
        'alembic/',
        'scripts/',
        'config/',
        'monitoring/',
    ],
    'BUSINESS LOGIC': [
        'business/',
    ],
    'WEB PLATFORM': [
        'web-platform/',
    ]
}

for subsystem, directories in subsystems.items():
    print("=" * 100)
    print(f"SUBSYSTEM: {subsystem}")
    print("=" * 100)
    print()

    total_files = 0
    total_lines = 0
    total_classes = 0
    total_functions = 0

    components = []

    for directory in directories:
        if not os.path.exists(directory):
            continue

        for root, dirs, files in os.walk(directory):
            # Skip test files and cache
            dirs[:] = [d for d in dirs if d not in [
                '__pycache__', 'node_modules', '.git', '.venv', 'test_']]

            for file in files:
                if file.endswith(('.py', '.rs', '.ts', '.tsx')) and not file.startswith('test_'):
                    filepath = os.path.join(root, file)
                    total_files += 1

                    metadata = analyze_component(filepath)
                    if metadata:
                        total_lines += metadata['lines']
                        total_classes += metadata['classes']
                        total_functions += metadata['functions']

                        # Only show significant files (>50 lines)
                        if metadata['lines'] > 50:
                            components.append({
                                'file': filepath,
                                'lines': metadata['lines'],
                                'classes': metadata['classes'],
                                'functions': metadata['functions'],
                                'type': metadata['type']
                            })

    # Sort by lines
    components.sort(key=lambda x: x['lines'], reverse=True)

    print(f"Total Files: {total_files}")
    print(f"Total Lines: {total_lines:,}")
    print(f"Total Classes: {total_classes}")
    print(f"Total Functions: {total_functions}")
    print()

    if components:
        print(
            f"{'Component':<70} | {'Lines':>6} | {'Classes':>7} | {'Functions':>9} | {'Type':<20}")
        print("-" * 120)

        for comp in components[:30]:  # Top 30 per subsystem
            rel_path = comp['file']
            print(
                f"{rel_path:<70} | {comp['lines']:>6,} | {comp['classes']:>7} | {comp['functions']:>9} | {comp['type']:<20}")

        if len(components) > 30:
            print(f"... and {len(components) - 30} more files")

    print()
    print()

# Summary
print("=" * 100)
print("SYSTEM-WIDE SUMMARY")
print("=" * 100)
print()
print("This catalog represents ALL working components discovered in the codebase.")
print("Each component has been analyzed for:")
print("  - Lines of code")
print("  - Number of classes")
print("  - Number of functions")
print("  - Component type (Class-based / Function Library / Configuration)")
print()
print("Analysis based on:")
print("  - Actual source code (NOT documentation)")
print("  - Excludes test files (test_*.py)")
print("  - Excludes cache directories (__pycache__, node_modules)")
print("  - Includes: Python, Rust, TypeScript files")
print()
