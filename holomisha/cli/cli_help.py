#!/usr/bin/env python3
"""
Helper script to demonstrate the updated Linear Mathematics CLI capabilities
"""

import hashlib
import logging
import subprocess
import sys
import os


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

def run_command(cmd: str) -> None:
    """Run a command and print the output"""
    print(f"$ {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    print("-" * 60)

def main():
    """Demonstrate CLI capabilities"""
    print("🔬 UPDATED LINEAR MATHEMATICS CLI UTILITY DEMONSTRATION")
    print("=" * 80)
    print()
    
    # Show help
    print("📋 1. SHOWING GENERAL HELP")
    print("-" * 60)
    run_command("python -m cli --help")
    
    # Show verify command help
    print("📋 2. SHOWING VERIFY COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli verify --help")
    
    # Show fix command help
    print("📋 3. SHOWING FIX COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli fix --help")
    
    # Show refactor command help
    print("📋 4. SHOWING REFACTOR COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli refactor --help")
    
    # Show security analysis command help
    print("📋 5. SHOWING SECURITY ANALYSIS COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli analyze-security --help")
    
    # Show benchmark command help
    print("📋 6. SHOWING BENCHMARK COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli benchmark --help")
    
    print("🎉 CLI UTILITY DOCUMENTATION COMPLETED!")
    print()
    print("🔧 AVAILABLE COMMANDS:")
    print("   python -m cli verify --problem-size 1000")
    print("   python -m cli fix --file problematic_code.py")
    print("   python -m cli refactor --file legacy_code.py")
    print("   python -m cli analyze-security --file app.py --full-audit")
    print("   python -m cli operator --type fractal --value 42")
    print("   python -m cli matrix --rows 100 --cols 100 --constrained")
    print("   python -m cli oracle --file myfile.py")
    print("   python -m cli benchmark --test-type code-fix")
    print()
    print("🚀 READY TO USE THE ENHANCED LINEAR MATHEMATICS CLI UTILITY!")

if __name__ == "__main__":
    main()