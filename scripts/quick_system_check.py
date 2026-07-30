#!/usr/bin/env python3
"""Quick system status check."""
import psutil
import os
from pathlib import Path

print("=" * 60)
print("SYSTEM STATUS REPORT")
print("=" * 60)

# CPU
print(f"\n📊 CPU Usage: {psutil.cpu_percent(interval=1)}%")
print(f"   Cores: {psutil.cpu_count(logical=False)} physical / {psutil.cpu_count(logical=True)} logical")

# Memory
mem = psutil.virtual_memory()
print(f"\n💾 RAM Usage: {mem.percent}%")
print(f"   Total: {mem.total / 1024**3:.1f} GB")
print(f"   Available: {mem.available / 1024**3:.1f} GB")
print(f"   Used: {mem.used / 1024**3:.1f} GB")

# Disk
disk = psutil.disk_usage('C:\\')
print(f"\n💿 Disk C:\\ Usage: {disk.percent}%")
print(f"   Total: {disk.total / 1024**3:.1f} GB")
print(f"   Free: {disk.free / 1024**3:.1f} GB")

# Python processes
print(f"\n🐍 Python Processes:")
for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
    if 'python' in proc.info['name'].lower():
        print(f"   PID {proc.info['pid']}: CPU {proc.info['cpu_percent']:.1f}%, RAM {proc.info['memory_percent']:.1f}%")

# Project files
project_root = Path(__file__).parent
print(f"\n📁 Project Statistics:")
print(f"   Root: {project_root}")

py_files = list(project_root.rglob("*.py"))
print(f"   Python files: {len(py_files)}")

pycache = list(project_root.rglob("__pycache__"))
print(f"   __pycache__ dirs: {len(pycache)}")

# Check key directories
for dir_name in ['api', 'core', 'holomisha', 'scripts', 'tests']:
    dir_path = project_root / dir_name
    if dir_path.exists():
        count = len(list(dir_path.rglob("*.py")))
        print(f"   {dir_name}/: {count} Python files")

print("\n" + "=" * 60)
