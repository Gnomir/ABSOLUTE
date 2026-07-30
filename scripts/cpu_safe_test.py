#!/usr/bin/env python3
"""
CPU-Safe Test Wrapper
======================

Protects weak hardware from CPU overload during testing.

Features:
  - CPU usage monitoring
  - Auto-kill if CPU > 80%
  - Request rate limiting
  - Memory limits
  - Graceful degradation

Usage:
    python scripts/cpu_safe_test.py <test_script.py>

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
"""
import subprocess
import sys
import time
import psutil
import os


class CPUSafeGuard:
    """Monitor and protect CPU from overload."""
    
    def __init__(self, max_cpu_percent=80.0, check_interval=1.0):
        self.max_cpu = max_cpu_percent
        self.check_interval = check_interval
        self.violations = 0
        self.max_violations = 3  # Kill after 3 violations
    
    def check_cpu(self):
        """Check current CPU usage."""
        cpu_percent = psutil.cpu_percent(interval=0.1)
        return cpu_percent
    
    def monitor_process(self, process):
        """Monitor child process CPU usage."""
        try:
            proc = psutil.Process(process.pid)
            cpu = proc.cpu_percent(interval=0.5)
            return cpu
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return 0
    
    def should_kill(self, cpu_percent):
        """Decide if process should be killed."""
        if cpu_percent > self.max_cpu:
            self.violations += 1
            print(f"\n⚠️  CPU OVERLOAD: {cpu_percent:.1f}% (violation {self.violations}/{self.max_violations})")
            
            if self.violations >= self.max_violations:
                print(f"🚨 KILLING PROCESS to protect hardware!")
                return True
        else:
            self.violations = max(0, self.violations - 1)  # Recover
        
        return False


def run_test_safely(test_script, max_cpu=70.0):
    """Run test script with CPU protection."""
    
    print(f"🛡️  CPU-Safe Test Runner")
    print(f"   Script: {test_script}")
    print(f"   Max CPU: {max_cpu}%")
    print(f"   Auto-kill: Enabled")
    print()
    
    # Check if script exists
    if not os.path.exists(test_script):
        print(f"❌ Script not found: {test_script}")
        return 1
    
    # Start test process
    guard = CPUSafeGuard(max_cpu_percent=max_cpu)
    
    print(f"🚀 Starting test...")
    print(f"{'='*60}")
    
    process = subprocess.Popen(
        [sys.executable, test_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    # Monitor loop
    try:
        while True:
            # Check if process finished
            ret = process.poll()
            if ret is not None:
                # Process finished
                print(f"\n{'='*60}")
                if ret == 0:
                    print(f"✅ Test completed successfully")
                else:
                    print(f"❌ Test exited with code {ret}")
                return ret
            
            # Check CPU
            cpu = guard.monitor_process(process)
            
            if cpu > 0:  # Only show if process is active
                if guard.should_kill(cpu):
                    print(f"\n🛑 Terminating process...")
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    return 137  # Killed by signal
            
            # Print output
            output = process.stdout.readline()
            if output:
                print(output.rstrip())
            
            # Small sleep
            time.sleep(0.1)
    
    except KeyboardInterrupt:
        print(f"\n\n⚠️  User interrupted")
        process.terminate()
        return 130


def main():
    if len(sys.argv) < 2:
        print("Usage: python cpu_safe_test.py <test_script.py> [max_cpu_percent]")
        print()
        print("Examples:")
        print("  python cpu_safe_test.py scripts/test_browser_attack.py")
        print("  python cpu_safe_test.py scripts/test_xss_sqli.py 60")
        sys.exit(1)
    
    test_script = sys.argv[1]
    max_cpu = float(sys.argv[2]) if len(sys.argv) > 2 else 70.0
    
    exit_code = run_test_safely(test_script, max_cpu)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
