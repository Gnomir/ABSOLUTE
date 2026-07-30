"""Test to see the actual raw response from /health endpoint."""
import sys
import requests

# Test via HTTP (like curl does)
print("Testing via HTTP request (like curl)...")
response = requests.get("http://localhost:8000/health")
print(f"Status: {response.status_code}")
print(f"Content-Length header: {response.headers.get('content-length')}")
print(f"Response body length: {len(response.text)}")
print(f"\nFull response:")
print(response.text)

if '"redis"' in response.text:
    print("\n✓ REDIS KEY IS PRESENT IN HTTP RESPONSE!")
else:
    print("\n✗ REDIS KEY IS MISSING FROM HTTP RESPONSE!")
