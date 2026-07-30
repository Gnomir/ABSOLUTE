#!/usr/bin/env python3
"""Get system information for benchmark documentation."""
import platform
import psutil
import subprocess

print("=" * 80)
print("SYSTEM INFORMATION FOR BENCHMARK DOCUMENTATION")
print("=" * 80)
print()

# OS
print("OPERATING SYSTEM:")
print(f"  OS: {platform.system()} {platform.release()}")
print(f"  Version: {platform.version()}")
print(f"  Architecture: {platform.machine()}")
print()

# CPU (using wmic on Windows)
print("PROCESSOR:")
try:
    result = subprocess.run(['wmic', 'cpu', 'get', 'Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed'],
                            capture_output=True, text=True)
    lines = result.stdout.strip().split('\n')
    if len(lines) > 1:
        cpu_info = lines[1].strip()
        print(f"  CPU: {cpu_info}")
    print(f"  Physical Cores: {psutil.cpu_count(logical=False)}")
    print(f"  Logical Cores: {psutil.cpu_count(logical=True)}")
    freq = psutil.cpu_freq()
    if freq:
        print(f"  Current Frequency: {freq.current:.0f} MHz")
except:
    print("  CPU info unavailable")
print()

# Memory
print("MEMORY:")
mem = psutil.virtual_memory()
print(f"  Total: {mem.total / (1024**3):.1f} GB")
print(f"  Available: {mem.available / (1024**3):.1f} GB")
print(f"  Used: {mem.percent}%")
print()

# Python
print("PYTHON ENVIRONMENT:")
print(f"  Version: {platform.python_version()}")
print(f"  Implementation: {platform.python_implementation()}")
print(f"  Compiler: {platform.python_compiler()}")
print()

print("=" * 80)
