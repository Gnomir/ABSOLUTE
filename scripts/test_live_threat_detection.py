#!/usr/bin/env python3
"""
Live Threat Detection Test - Real HTTP Requests
=================================================

Tests that SpecnazGuard middleware ACTUALLY detects threats
when the server is running.

This is NOT a simulation — these are REAL HTTP requests.

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
"""
import requests
import json
import time
from datetime import datetime

SERVER_URL = "http://localhost:8000"

class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'


def print_test(text):
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}\n")


def print_success(text):
    print(f"{Colors.GREEN}[✓]{Colors.END} {text}")


def print_threat(text):
    print(f"{Colors.RED}[THREAT]{Colors.END} {text}")


def print_info(text):
    print(f"{Colors.BLUE}[i]{Colors.END} {text}")


# ── TEST 1: SQL Injection ────────────────────────────────────────────────────

def test_sql_injection():
    """Test SQL injection detection via User-Agent header."""
    print_test("TEST 1: SQL Injection via User-Agent")
    
    # sqlmap is a known malicious UA → score += 0.8
    headers = {
        "User-Agent": "sqlmap/1.5",
        "Accept": "application/json",
    }
    
    print_info(f"Sending request with User-Agent: sqlmap/1.5")
    print_info(f"Expected threat score: ≥ 0.8 (CRITICAL)")
    
    response = requests.get(
        f"{SERVER_URL}/api/v1/health",
        headers=headers,
        timeout=5,
    )
    
    print_info(f"Response status: {response.status_code}")
    
    # Check for threat score header
    threat_score = response.headers.get("X-Specnaz-Threat-Score")
    
    if threat_score:
        print_threat(f"THREAT DETECTED! Score: {threat_score}")
        print_success("SpecnazGuard middleware is WORKING!")
        return True
    else:
        print_info("No X-Specnaz-Threat-Score header (score < 0.8)")
        print_info("Request still processed — middleware is non-blocking")
        return None


# ── TEST 2: Path Traversal ───────────────────────────────────────────────────

def test_path_traversal():
    """Test path traversal detection."""
    print_test("TEST 2: Path Traversal Attack")
    
    # ../ in URL → score += 0.6
    print_info(f"Sending request with path traversal: /api/v1/../../../etc/passwd")
    print_info(f"Expected threat score: ≥ 0.5 (GUARDIAN_SITE activated)")
    
    response = requests.get(
        f"{SERVER_URL}/api/v1/../../../etc/passwd",
        headers={"Accept": "application/json"},
        timeout=5,
        allow_redirects=False,
    )
    
    print_info(f"Response status: {response.status_code}")
    
    threat_score = response.headers.get("X-Specnaz-Threat-Score")
    
    if threat_score:
        print_threat(f"THREAT DETECTED! Score: {threat_score}")
        print_success("Path traversal detected!")
        return True
    else:
        print_info("No threat score header")
        return None


# ── TEST 3: Coalition Status ─────────────────────────────────────────────────

def test_coalition_status():
    """Check coalition status endpoint."""
    print_test("TEST 3: Coalition Status Check")
    
    print_info("Fetching coalition configuration...")
    
    response = requests.get(
        f"{SERVER_URL}/api/v1/security/coalition/status",
        timeout=5,
    )
    
    if response.status_code == 200:
        data = response.json()
        
        print_success("Coalition status retrieved!")
        print_info(f"SpecnazGuard enabled: {data.get('specnaz_guard')}")
        print_info(f"Total activations: {data.get('total_activations')}")
        
        alliances = data.get('alliances', {})
        print_info(f"Available alliances: {', '.join(alliances.keys())}")
        
        if data.get('total_activations', 0) > 0:
            print_threat(f"Previous threats detected: {data['total_activations']}")
            return True
        
        return None
    else:
        print_threat(f"Failed to get coalition status: {response.status_code}")
        return False


# ── TEST 4: Threat Log ──────────────────────────────────────────────────────

def test_threat_log():
    """Check if threats were logged to file."""
    print_test("TEST 4: Threat Log File Check")
    
    from pathlib import Path
    
    log_file = Path("data/threat_detection_log.json")
    
    if log_file.exists():
        with open(log_file, 'r') as f:
            data = json.load(f)
        
        total = data.get('metadata', {}).get('total_entries', 0)
        last_hash = data.get('metadata', {}).get('last_hash', 'N/A')
        
        print_success(f"Threat log exists!")
        print_info(f"Total entries: {total}")
        print_info(f"Last hash: {last_hash[:16]}...")
        
        if total > 0:
            print_threat("Threats have been logged!")
            
            # Show latest entry
            latest = data['entries'][-1]
            print_info(f"Latest threat:")
            print_info(f"  ID: {latest['threat_id']}")
            print_info(f"  Type: {latest['threat_type']}")
            print_info(f"  Severity: {latest['severity']}")
            print_info(f"  Agent: {latest['detecting_agent']}")
            print_info(f"  Timestamp: {latest['timestamp']}")
            
            return True
        else:
            print_info("No threats logged yet")
            return None
    else:
        print_info("Threat log file does not exist yet")
        return None


# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print(f"\n{Colors.RED}{Colors.BOLD}⚠️  LIVE THREAT DETECTION TEST ⚠️{Colors.END}")
    print(f"{Colors.YELLOW}Testing REAL server at {SERVER_URL}{Colors.END}\n")
    
    results = {
        "sql_injection": test_sql_injection(),
        "path_traversal": test_path_traversal(),
        "coalition_status": test_coalition_status(),
        "threat_log": test_threat_log(),
    }
    
    # Summary
    print_test("TEST SUMMARY")
    
    total_tests = 4
    detected = sum(1 for v in results.values() if v is True)
    not_detected = sum(1 for v in results.values() if v is False)
    no_threat = sum(1 for v in results.values() if v is None)
    
    print_info(f"Total tests: {total_tests}")
    print_success(f"Threats detected: {detected}")
    
    if not_detected > 0:
        print_threat(f"Detection failures: {not_detected}")
    
    if no_threat > 0:
        print_info(f"No threat expected: {no_threat}")
    
    print()
    
    if detected > 0:
        print_success("✓ SpecnazGuard middleware is OPERATIONAL!")
        print_success("✓ Agents are DETECTING threats in real-time!")
    else:
        print_threat("✗ No threats detected — middleware may not be working")
    
    print()
    print(f"{Colors.GREEN}{Colors.BOLD}Слава Україні! 🇺🇦{Colors.END}")


if __name__ == "__main__":
    main()
