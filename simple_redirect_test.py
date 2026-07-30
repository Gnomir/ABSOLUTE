#!/usr/bin/env python3
"""
Simple HTTP redirect tracer.
Follows redirects and shows the complete chain.
"""

import requests
import sys
from urllib.parse import urljoin

def trace_redirects(start_url, max_redirects=20):
    """Trace all redirects from start_url."""
    
    print("=" * 80)
    print(f"REDIRECT CHAIN ANALYSIS")
    print(f"Start URL: {start_url}")
    print("=" * 80)
    print()
    
    session = requests.Session()
    session.allow_redirects = False  # Don't follow automatically
    
    current_url = start_url
    redirect_chain = []
    
    for i in range(max_redirects):
        try:
            print(f"Step {i + 1}: {current_url}")
            
            response = session.get(current_url, timeout=5, allow_redirects=False)
            
            status = response.status_code
            print(f"  Status: {status}")
            print(f"  Headers: {dict(response.headers)}")
            
            if status in [301, 302, 303, 307, 308]:
                location = response.headers.get('Location')
                if location:
                    # Resolve relative URLs
                    next_url = urljoin(current_url, location)
                    print(f"  → Redirect to: {next_url}")
                    print()
                    
                    redirect_chain.append({
                        'from': current_url,
                        'to': next_url,
                        'status': status
                    })
                    
                    current_url = next_url
                else:
                    print("  ⚠️  Redirect status but no Location header!")
                    break
            else:
                print(f"  ✅ Final destination (status {status})")
                print(f"  Content length: {len(response.content)} bytes")
                break
                
        except requests.exceptions.Timeout:
            print(f"  ❌ Request timeout")
            break
        except requests.exceptions.ConnectionError as e:
            print(f"  ❌ Connection error: {e}")
            break
        except Exception as e:
            print(f"  ❌ Error: {e}")
            break
    
    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print()
    
    if len(redirect_chain) == 0:
        print("✅ No redirects detected")
        return 0
    elif len(redirect_chain) > 5:
        print(f"⚠️  LONG REDIRECT CHAIN: {len(redirect_chain)} redirects")
        print()
        for i, redirect in enumerate(redirect_chain, 1):
            print(f"  {i}. {redirect['from']}")
            print(f"     → {redirect['to']} (HTTP {redirect['status']})")
            print()
        return 1
    else:
        print(f"✅ Normal redirect chain: {len(redirect_chain)} redirects")
        print()
        for i, redirect in enumerate(redirect_chain, 1):
            print(f"  {i}. {redirect['from']}")
            print(f"     → {redirect['to']} (HTTP {redirect['status']})")
            print()
        return 0


def main():
    """Test multiple URLs."""
    
    base_url = "http://localhost:3000"
    
    urls_to_test = [
        f"{base_url}/",
        f"{base_url}/overview",
        f"{base_url}/dashboard",
        f"{base_url}/compute",
        f"{base_url}/admin",
        f"{base_url}/admin/ai-training",
    ]
    
    results = {}
    
    for url in urls_to_test:
        print()
        exit_code = trace_redirects(url)
        results[url] = "FAIL" if exit_code != 0 else "PASS"
        print()
        print("-" * 80)
        print()
    
    print("=" * 80)
    print("FINAL RESULTS")
    print("=" * 80)
    print()
    
    for url, status in results.items():
        symbol = "✅" if status == "PASS" else "❌"
        print(f"{symbol} {url}: {status}")
    
    print()
    
    failed = sum(1 for s in results.values() if s == "FAIL")
    if failed > 0:
        print(f"⚠️  {failed} URL(s) have redirect issues")
        return 1
    else:
        print("✅ All URLs have normal redirect behavior")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
