"""Quick test of the /solve endpoint."""
import urllib.request
import urllib.error
import json

payload = {
    "Q": [[2,-1,-1,0],[-1,2,0,-1],[-1,0,2,-1],[0,-1,-1,2]],
    "n": 4,
    "solver": "OmegaUltimate",
    "timeout_seconds": 5.0,
}

req = urllib.request.Request(
    "http://localhost:8080/solve",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)

try:
    r = urllib.request.urlopen(req, timeout=30)
    data = json.loads(r.read().decode())
    print("SUCCESS:")
    print(json.dumps(data, indent=2))
except urllib.error.HTTPError as e:
    print(f"HTTP Error {e.code}:")
    body = e.read().decode()
    print(body)
