import requests

SERVER = "http://localhost:8002"

print("Test 1: XSS on /health")
r = requests.get(f"{SERVER}/health", params={'callback': '<script>alert(1)</script>'}, headers={'User-Agent': 'test'})
print(f"Status: {r.status_code}")
print(f"Score: {r.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
print()

print("Test 2: SQLi on /health")
r = requests.get(f"{SERVER}/health", params={'id': "1' OR '1'='1"}, headers={'User-Agent': 'test'})
print(f"Status: {r.status_code}")
print(f"Score: {r.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
print()

print("Test 3: Malicious UA")
r = requests.get(f"{SERVER}/health", headers={'User-Agent': 'sqlmap/1.5'})
print(f"Status: {r.status_code}")
print(f"Score: {r.headers.get('X-Specnaz-Threat-Score', 'NONE')}")
