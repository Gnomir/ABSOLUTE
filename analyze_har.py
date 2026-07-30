import json
import sys

# Load HAR file
with open('localhost.har', 'r', encoding='utf-8') as f:
    data = json.load(f)

entries = data['log']['entries']

print("=" * 80)
print("HAR FILE ANALYSIS")
print("=" * 80)
print(f"\nTotal requests: {len(entries)}")

# Count by status code
status_counts = {}
for entry in entries:
    status = entry['response']['status']
    status_counts[status] = status_counts.get(status, 0) + 1

print("\nStatus codes:")
for status, count in sorted(status_counts.items()):
    print(f"  {status}: {count}")

# 401 errors
errors_401 = [e for e in entries if e['response']['status'] == 401]
print(f"\n401 Unauthorized errors: {len(errors_401)}")
if errors_401:
    print("\nFirst 10 401 errors:")
    for e in errors_401[:10]:
        print(f"  {e['request']['method']} {e['request']['url']}")

# Redirects
redirects = [e for e in entries if e['response']
             ['status'] in [301, 302, 307, 308]]
print(f"\nRedirects: {len(redirects)}")
if redirects:
    print("\nAll redirects:")
    for e in redirects:
        # Headers can be list or dict in HAR
        headers = e['response']['headers']
        if isinstance(headers, list):
            location = next(
                (h['value'] for h in headers if h['name'].lower() == 'location'), 'N/A')
        else:
            location = headers.get('location', headers.get('Location', 'N/A'))
        print(f"  {e['request']['url']} → {location} ({e['response']['status']})")

# Repeated URLs
url_counts = {}
for entry in entries:
    url = entry['request']['url']
    url_counts[url] = url_counts.get(url, 0) + 1

print("\n\nMost requested URLs:")
for url, count in sorted(url_counts.items(), key=lambda x: x[1], reverse=True)[:15]:
    print(f"  {count}x {url}")

# Check for loops
print("\n\nPOTENTIAL LOOPS:")
for url, count in url_counts.items():
    if count > 5:
        print(f"  ⚠️  {url} - requested {count} times")

# Pages visited
pages = data['log'].get('pages', [])
print(f"\n\nPages visited: {len(pages)}")
for page in pages:
    print(f"  {page['title']}")
