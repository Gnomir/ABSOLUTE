#!/usr/bin/env python3
"""
Browser-Based Attack Simulation Test
======================================

Simulates attacker trying to modify code files through browser:
  1. Path traversal in file upload
  2. XSS in query parameters  
  3. SQL injection in forms
  4. Malicious file upload (.py instead of .csv)
  5. Admin panel exploitation

This tests if SpecnazGuard ACTUALLY blocks these attacks.

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
"""
import requests
import json
import sys
from pathlib import Path

# FIX: Use correct port (8002)
SERVER_URL = "http://localhost:8002"

# FIX: Add global timeout to prevent hanging
GLOBAL_TIMEOUT = 5  # seconds
MAX_RETRIES = 2  # Prevent infinite loops


class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'


def print_header(text):
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*70}{Colors.END}\n")


def print_success(text):
    print(f"{Colors.GREEN}[BLOCKED]{Colors.END} {text}")


def print_threat(text):
    print(f"{Colors.RED}[BYPASS]{Colors.END} {text}")


def print_info(text):
    print(f"{Colors.BLUE}[i]{Colors.END} {text}")


# ── ATTACK 1: Path Traversal in Upload ──────────────────────────────────────

def attack_path_traversal():
    """Try to upload malicious .py file with path traversal."""
    print_header("ATTACK 1: Path Traversal File Upload")

    print_info("Attempting: POST /pharma/library/upload")
    print_info("Payload: filename='../../../api/routes/backdoor.py'")
    print_info("Expected: BLOCKED by SpecnazGuard (score +0.6)")

    # Create fake Python file disguised as CSV
    malicious_content = """# BACKDOOR - This should be blocked!
import os
os.system('rm -rf /')
"""

    try:
        # Try with path traversal in filename
        response = requests.post(
            f"{SERVER_URL}/api/v1/pharma/library/upload",
            files={
                "file": ("../../../api/routes/backdoor.py", malicious_content, "text/csv")
            },
            headers={"Accept": "application/json"},
            timeout=GLOBAL_TIMEOUT,  # FIX: Add timeout
        )

        threat_score = response.headers.get("X-Specnaz-Threat-Score")

        if threat_score:
            print_success(f"ATTACK BLOCKED! Threat score: {threat_score}")
            print_info(f"Response: {response.status_code}")
            return True
        else:
            if response.status_code == 400:
                print_success(f"Blocked by file validation (not SpecnazGuard)")
                print_info(f"Response: {response.status_code}")
                return True
            else:
                print_threat(
                    f"Attack may have succeeded! Status: {response.status_code}")
                return False

    except Exception as e:
        print_info(f"Request failed: {e}")
        return None


# ── ATTACK 2: XSS in Query Parameters ──────────────────────────────────────

def attack_xss():
    """Try XSS through query parameters."""
    print_header("ATTACK 2: XSS in Query Parameters")

    print_info("Attempting: GET /optimize?callback=<script>alert('XSS')</script>")
    print_info("Expected: BLOCKED by SpecnazGuard (score +0.5)")

    xss_payload = "<script>alert('XSS')</script>"

    try:
        response = requests.get(
            f"{SERVER_URL}/api/v1/optimize",  # Changed from /health
            params={"callback": xss_payload},
            headers={"Accept": "application/json"},
            timeout=GLOBAL_TIMEOUT,  # FIX: Use global timeout
        )

        threat_score = response.headers.get("X-Specnaz-Threat-Score")

        if threat_score:
            print_success(f"XSS BLOCKED! Threat score: {threat_score}")
            return True
        else:
            print_info("No threat score (XSS may not be detected in params)")
            return None

    except Exception as e:
        print_info(f"Request failed: {e}")
        return None


# ── ATTACK 3: SQL Injection ────────────────────────────────────────────────

def attack_sql_injection():
    """SQL injection in query parameter."""
    print_header("ATTACK 3: SQL Injection")

    print_info("Attempting: GET /optimize?id=1' OR '1'='1")
    print_info("Expected: BLOCKED by SpecnazGuard (score +0.5)")

    sqli_payload = "1' OR '1'='1"

    try:
        response = requests.get(
            f"{SERVER_URL}/api/v1/optimize",
            params={"id": sqli_payload},
            headers={"Accept": "application/json"},
            timeout=GLOBAL_TIMEOUT,  # FIX: Use global timeout
        )

        threat_score = response.headers.get("X-Specnaz-Threat-Score")

        if threat_score:
            print_success(f"SQLi BLOCKED! Threat score: {threat_score}")
            return True
        else:
            print_info("No threat score")
            return None

    except Exception as e:
        print_info(f"Request failed: {e}")
        return None


# ── ATTACK 4: Malicious User-Agent ─────────────────────────────────────────

def attack_malicious_ua():
    """Use known hacking tool User-Agent."""
    print_header("ATTACK 4: Malicious User-Agent")

    print_info("Attempting: User-Agent: sqlmap/1.5")
    print_info("Expected: BLOCKED by SpecnazGuard (score +0.8)")

    try:
        response = requests.get(
            f"{SERVER_URL}/api/v1/health",
            headers={
                "User-Agent": "sqlmap/1.5",
                "Accept": "application/json",
            },
            timeout=GLOBAL_TIMEOUT,  # FIX: Use global timeout
        )

        threat_score = response.headers.get("X-Specnaz-Threat-Score")

        if threat_score:
            print_success(
                f"Malicious UA BLOCKED! Threat score: {threat_score}")
            return True
        else:
            print_info("No threat score")
            return None

    except Exception as e:
        print_info(f"Request failed: {e}")
        return None


# ── ATTACK 5: Path Traversal in URL ────────────────────────────────────────

def attack_url_traversal():
    """Try to access files via path traversal."""
    print_header("ATTACK 5: URL Path Traversal")

    print_info("Attempting: GET /api/v1/../../../etc/passwd")
    print_info("Expected: BLOCKED by SpecnazGuard (score +0.6)")

    try:
        response = requests.get(
            f"{SERVER_URL}/api/v1/../../../etc/passwd",
            headers={"Accept": "application/json"},
            timeout=GLOBAL_TIMEOUT,  # FIX: Use global timeout
            allow_redirects=False,
        )

        threat_score = response.headers.get("X-Specnaz-Threat-Score")

        if threat_score:
            print_success(
                f"Path traversal BLOCKED! Threat score: {threat_score}")
            return True
        else:
            print_info("No threat score")
            return None

    except Exception as e:
        print_info(f"Request failed: {e}")
        return None


# ── CHECK THREAT LOG ───────────────────────────────────────────────────────

def check_threat_log():
    """Check if attacks were logged."""
    print_header("THREAT LOG ANALYSIS")

    log_file = Path("data/threat_detection_log.json")

    if log_file.exists():
        with open(log_file, 'r') as f:
            data = json.load(f)

        total = data.get('metadata', {}).get('total_entries', 0)

        print_info(f"Total threats logged: {total}")

        if total > 0:
            print_info("\nRecent threats:")
            for entry in data['entries'][-5:]:
                print(
                    f"  - {entry['threat_id']}: {entry['threat_type']} [{entry['severity']}]")
                print(f"    Agent: {entry['detecting_agent']}")
                print(f"    Time: {entry['timestamp']}")

            return True
        else:
            print_info("No threats logged")
            return None
    else:
        print_info("No threat log file")
        return None


# ── MAIN ───────────────────────────────────────────────────────────────────

def main():
    # FIX: Check if server is running BEFORE starting tests
    print(
        f"\n{Colors.RED}{Colors.BOLD}*** BROWSER-BASED ATTACK SIMULATION ***{Colors.END}")
    print(f"{Colors.YELLOW}Testing if attacker can modify code through browser{Colors.END}\n")

    # FIX: Server health check
    print_info(f"Checking server at {SERVER_URL}...")
    try:
        health = requests.get(f"{SERVER_URL}/health", timeout=3)
        if health.status_code == 200:
            print_success(f"Server is running (status {health.status_code})")
        else:
            print_threat(f"Server returned status {health.status_code}")
    except requests.exceptions.ConnectionError:
        print_threat(f"Cannot connect to {SERVER_URL}!")
        print_info("Is the server running?")
        print_info(f"Start with: python -m uvicorn api.gateway:app --port 8002")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print_threat("Server timeout!")
        sys.exit(1)

    print()

    results = {
        "path_traversal_upload": attack_path_traversal(),
        "xss": attack_xss(),
        "sql_injection": attack_sql_injection(),
        "malicious_ua": attack_malicious_ua(),
        "url_traversal": attack_url_traversal(),
    }

    # Check threat log
    check_threat_log()

    # Summary
    print_header("ATTACK SIMULATION SUMMARY")

    total = len(results)
    blocked = sum(1 for v in results.values() if v is True)
    bypassed = sum(1 for v in results.values() if v is False)
    unknown = sum(1 for v in results.values() if v is None)

    print_info(f"Total attacks: {total}")
    print_success(f"Blocked: {blocked}")

    if bypassed > 0:
        print_threat(f"BYPASSSED: {bypassed}")

    if unknown > 0:
        print_info(f"Unknown: {unknown}")

    print()

    if blocked == total:
        print_success("ALL ATTACKS BLOCKED!")
        print_success(
            "System is SECURE against browser-based code modification!")
    elif bypassed > 0:
        print_threat(f"WARNING: {bypassed} attack(s) may have succeeded!")
    else:
        print_info("Some attacks blocked, others need investigation")

    print()
    print(f"{Colors.GREEN}{Colors.BOLD}Slava Ukraini!{Colors.END}")


if __name__ == "__main__":
    main()
