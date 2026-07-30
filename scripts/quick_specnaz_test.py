#!/usr/bin/env python3
"""Quick test to see what SpecnazGuard actually sees."""
import requests

SERVER_URL = "http://localhost:8000"

# Test 1: Check if query params reach middleware
print("Test 1: Direct URL with query params")
response = requests.get(
    f"{SERVER_URL}/api/v1/optimize?id=1%27+OR+%271%27%3D%271",
    headers={"Accept": "application/json", "User-Agent": "test"},
)
print(f"Status: {response.status_code}")
print(f"Threat Score: {response.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
print()

# Test 2: Using params dict
print("Test 2: Using params dict")
response = requests.get(
    f"{SERVER_URL}/api/v1/optimize",
    params={"id": "1' OR '1'='1"},
    headers={"Accept": "application/json", "User-Agent": "test"},
)
print(f"Status: {response.status_code}")
print(f"Threat Score: {response.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
print()

# Test 3: Malicious UA (should work)
print("Test 3: Malicious UA")
response = requests.get(
    f"{SERVER_URL}/api/v1/optimize",
    headers={"Accept": "application/json", "User-Agent": "sqlmap/1.5"},
)
print(f"Status: {response.status_code}")
print(f"Threat Score: {response.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
