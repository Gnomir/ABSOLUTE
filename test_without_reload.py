"""
Test WITHOUT --reload mode to eliminate file-watching interference
"""
import subprocess
import time
import requests
import json
import sys

print("Starting server WITHOUT --reload mode...")
print("=" * 80)

# Start server without reload
proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "api.gateway:app", "--host", "0.0.0.0", "--port", "8001"],
    cwd="d:/A.B.S.O.L.U.T.E",
    env={**{"APP_ENV": "staging"}, **{k: v for k, v in __import__('os').environ.items()}}
)

# Wait for server to start
print("Waiting for server to start...")
time.sleep(10)

try:
    print("\nMaking HTTP request to /health...")
    response = requests.get("http://localhost:8001/health")
    
    print(f"\nStatus: {response.status_code}")
    print(f"Content-Length header: {response.headers.get('content-length')}")
    print(f"Actual body length: {len(response.text)}")
    
    data = response.json()
    print(f"\nResponse keys: {list(data.keys())}")
    print(f"Has 'redis' key: {'redis' in data}")
    
    if 'redis' in data:
        print(f"\n✅ SUCCESS: Redis key IS present!")
        print(f"Redis status: {data['redis']}")
    else:
        print(f"\n❌ FAILURE: Redis key is MISSING!")
        print(f"\nFull response:")
        print(json.dumps(data, indent=2))
        
finally:
    print("\n\nStopping server...")
    proc.terminate()
    proc.wait(timeout=5)
    print("Server stopped.")
