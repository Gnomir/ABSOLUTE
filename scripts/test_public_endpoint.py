import requests

# Test XSS on /docs (SKIP LIST - should NOT be blocked)
print("Test 1: XSS on /docs (SKIP LIST - won't be blocked)...")
r = requests.get(
    'http://localhost:8000/docs',
    params={'callback': '<script>alert(1)</script>'}
)
print(f'Status: {r.status_code}')
print(f'Score: {r.headers.get("X-Specnaz-Threat-Score", "NONE")}')
print()

# Test SQLi on endpoint NOT in skip list
print("Test 2: SQLi on /api/v1/version (not in skip list)...")
r = requests.get(
    'http://localhost:8000/api/v1/version',
    params={'id': "1' OR '1'='1"},
    headers={'User-Agent': 'test'}  # Normal UA
)
print(f'Status: {r.status_code}')
print(f'Score: {r.headers.get("X-Specnaz-Threat-Score", "NONE")}')
