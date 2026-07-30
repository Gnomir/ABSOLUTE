#!/usr/bin/env python3
"""
Helper script to demonstrate the Linear Mathematics CLI capabilities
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
    print("🔬 LINEAR MATHEMATICS CLI UTILITY DEMONSTRATION")
    print("=" * 80)
    print()
    
    # Show help
    print("📋 1. SHOWING GENERAL HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli --help")
    
    # Show verify command help
    print("📋 2. SHOWING VERIFY COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli verify --help")
    
    # Show operator command help
    print("📋 3. SHOWING OPERATOR COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli operator --help")
    
    # Show matrix command help
    print("📋 4. SHOWING MATRIX COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli matrix --help")
    
    # Show oracle command help
    print("📋 5. SHOWING ORACLE COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli oracle --help")
    
    # Show benchmark command help
    print("📋 6. SHOWING BENCHMARK COMMAND HELP")
    print("-" * 60)
    run_command("python -m cli_utils.linear_math_cli benchmark --help")
    
    print("🎉 CLI UTILITY DOCUMENTATION COMPLETED!")
    print()
    print("🔧 AVAILABLE COMMANDS:")
    print("   python -m cli_utils.linear_math_cli verify --problem-size 1000")
    print("   python -m cli_utils.linear_math_cli operator --type fractal --value 42")
    print("   python -m cli_utils.linear_math_cli matrix --rows 100 --cols 100 --constrained")
    print("   python -m cli_utils.linear_math_cli oracle --file myfile.py")
    print("   python -m cli_utils.linear_math_cli benchmark --test-type verification")
    print()
    print("🚀 READY TO USE THE LINEAR MATHEMATICS CLI UTILITY!")

if __name__ == "__main__":
    main()