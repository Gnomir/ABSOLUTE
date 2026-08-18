"""
Direct comparison: TestClient vs HTTP requests to /health endpoint
"""
import sys
sys.path.insert(0, 'd:/A.B.S.O.L.U.T.E')

import requests
import json
from fastapi.testclient import TestClient
from api.gateway import app

print("=" * 80)
print("TESTCLIENT vs HTTP COMPARISON TEST")
print("=" * 80)

# Test 1: TestClient (bypasses HTTP stack)
print("\n[TEST 1] TestClient Request")
print("-" * 80)
client = TestClient(app)
tc_response = client.get("/health")
tc_json = tc_response.json()
tc_text = tc_response.text

print(f"Status: {tc_response.status_code}")
print(f"Content-Length header: {tc_response.headers.get('content-length')}")
print(f"Actual body length: {len(tc_text)}")
print(f"Has 'redis' key: {'redis' in tc_json}")
if 'redis' in tc_json:
    print(f"Redis value: {tc_json['redis']}")

# Test 2: HTTP request (full HTTP stack)
print("\n[TEST 2] HTTP Request (via requests library)")
print("-" * 80)
# Note: Server must be running on port 8000
try:
    http_response = requests.get("http://localhost:8000/health")
    http_json = http_response.json()
    http_text = http_response.text
    
    print(f"Status: {http_response.status_code}")
    print(f"Content-Length header: {http_response.headers.get('content-length')}")
    print(f"Actual body length: {len(http_text)}")
    print(f"Has 'redis' key: {'redis' in http_json}")
    if 'redis' in http_json:
        print(f"Redis value: {http_json['redis']}")
    else:
        print(f"\nFull response body:")
        print(json.dumps(http_json, indent=2))
except requests.exceptions.ConnectionError:
    print("ERROR: Cannot connect to http://localhost:8000")
    print("Please ensure the server is running: uvicorn api.gateway:app --port 8000")

# Comparison
print("\n" + "=" * 80)
print("COMPARISON")
print("=" * 80)
print(f"TestClient body length: {len(tc_text)} bytes")
print(f"TestClient has redis:   {'redis' in tc_json}")
if 'redis' in tc_json:
    print(f"TestClient redis status: {tc_json['redis'].get('status', 'N/A')}")

try:
    print(f"\nHTTP body length:       {len(http_text)} bytes")
    print(f"HTTP has redis:         {'redis' in http_json}")
    if 'redis' in http_json:
        print(f"HTTP redis status:      {http_json['redis'].get('status', 'N/A')}")
    
    if len(tc_text) != len(http_text):
        print(f"\n⚠️  BODY LENGTH MISMATCH: {len(tc_text)} vs {len(http_text)} bytes")
        print("   This indicates middleware or HTTP stack is modifying the response!")
except:
    pass

print("\n" + "=" * 80)
