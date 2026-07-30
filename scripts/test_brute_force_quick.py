#!/usr/bin/env python3
"""
Quick Brute Force Detection Test
=================================

Tests that TracerAdapter detects brute force patterns correctly.
"""
from holomisha.server.adapters.tracer_adapter import TracerAdapter
import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


print("Testing Brute Force Detection...")
print("=" * 60)

tracer = TracerAdapter()

# Simulate REAL brute force: many requests from SAME IPs
data_flows = []
for ip_idx in range(10):  # 10 attacking IPs
    for req_idx in range(100):  # 100 requests per IP (total 1000 requests)
        data_flows.append({
            "source": f"attacker_{ip_idx}",
            "destination": "auth_server",
            "volume": 512,  # Small requests
            "latency_ms": 20,  # Fast requests
            "access_count": 100,  # HIGH frequency!
            "timestamp": time.time(),
        })

print(f"Total data flows: {len(data_flows)}")
print(f"Unique IPs: 10")
print(f"Requests per IP: 100")
print(f"Expected detection: HIGH frequency access")
print()

result = tracer.trace_data_flows(data_flows)

print(f"Severity: {result['severity']}")
print(f"Anomalies Detected: {result['anomalies_count']}")
print(f"Unauthorized Paths: {result['unauthorized_paths_count']}")
print()

if result['anomalies']:
    print("Sample anomalies:")
    for anomaly in result['anomalies'][:3]:
        print(f"  Type: {anomaly['type']}")
        print(f"  Severity: {anomaly['severity']}")
        print(f"  Details: {anomaly['details']}")
        print()
else:
    print("WARNING: No anomalies detected!")
    print(f"Frequent access threshold: 50")
    print(f"Actual access_count in test: 100")
    print("This should have been detected...")

print()
print("=" * 60)
if result['severity'] in ['HIGH', 'CRITICAL']:
    print("✓ Brute Force DETECTED!")
else:
    print("✗ Brute Force NOT detected")
