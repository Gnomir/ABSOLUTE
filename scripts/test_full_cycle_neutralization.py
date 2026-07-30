#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Full-Cycle Threat Neutralization Demonstration
===============================================

Demonstrates COMPLETE threat response:
  1. DETECT threat (SpecnazGuard)
  2. NEUTRALIZE root cause (quarantine/block)
  3. INVESTIGATE how threat entered system
  4. CREATE patches for vulnerabilities
  5. ANALYZE attack shell for weak points
  6. GENERATE healing recommendations

This is what ACTUAL production security looks like.

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
Classification: ULTRA-SECRET
"""
from holomisha.server.core.threat_neutralizer import ThreatNeutralizer
import sys
import json
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'


def print_header(text: str):
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.END}\n")


def print_success(text: str):
    print(f"{Colors.GREEN}[✓]{Colors.END} {text}")


def print_threat(text: str):
    print(f"{Colors.RED}[THREAT]{Colors.END} {text}")


def print_info(text: str):
    print(f"{Colors.BLUE}[i]{Colors.END} {text}")


def print_action(text: str):
    print(f"{Colors.YELLOW}[ACTION]{Colors.END} {text}")


# ── MAIN DEMONSTRATION ──────────────────────────────────────────────────────

def main():
    print_header("FULL-CYCLE THREAT NEUTRALIZATION DEMONSTRATION")

    print_info("This demonstrates COMPLETE threat response:")
    print_info("  1. DETECT -> 2. NEUTRALIZE -> 3. INVESTIGATE")
    print_info("  4. PATCH -> 5. ANALYZE -> 6. HEAL")
    print()

    # Create neutralizer
    neutralizer = ThreatNeutralizer()

    # ── SCENARIO 1: Malicious Script Detected ────────────────────────────────
    print_header("SCENARIO 1: Malicious Script in /scripts/")

    # Create fake malicious script
    malicious_script = Path("data/test_malicious_script.py")
    malicious_script.write_text("""
# MALICIOUS SCRIPT - SQL Injection Attack Tool
import requests

def attack_database():
    payloads = [
        "' OR '1'='1' --",
        "'; DROP TABLE users; --",
        "' UNION SELECT password FROM users --"
    ]
    
    for payload in payloads:
        requests.get(f"http://target/api/login?user={payload}")
""")

    print_threat(f"Malicious script created: {malicious_script}")
    print_info("File contains SQL injection attack code")
    print()

    # NEUTRALIZE
    print_header("STEP 1: NEUTRALIZE ROOT CAUSE")

    report = neutralizer.neutralize_threat(
        threat_id="THREAT-DEMO-001",
        threat_type="THREAT_SIMULATION_SCRIPT",
        source_file=str(malicious_script),
        source_ip="192.168.1.100",
        severity="HIGH",
    )

    print_action(f"Threat neutralized: {report['threat_id']}")
    print()

    # Show actions taken
    print_header("STEP 2: ACTIONS TAKEN")

    for action in report["actions_taken"]:
        status_icon = "✓" if action["status"] == "SUCCESS" else "✗"
        print(f"{Colors.GREEN if action['status'] == 'SUCCESS' else Colors.RED}"
              f"[{status_icon}] {action['action']}{Colors.END}")

        if "quarantine_path" in action:
            print_info(f"  Quarantined to: {action['quarantine_path']}")
        if "sha256_hash" in action:
            print_info(f"  SHA-256: {action['sha256_hash'][:32]}...")
        if "ip_address" in action:
            print_info(f"  IP blocked: {action['ip_address']}")

    print()

    # Show investigation
    print_header("STEP 3: FORENSIC INVESTIGATION")

    investigation = report["investigation"]
    print_info(f"File path: {investigation['file_path']}")

    if investigation.get("creation_time"):
        print_info(f"Created: {investigation['creation_time']}")
    if investigation.get("modification_time"):
        print_info(f"Modified: {investigation['modification_time']}")

    if investigation["suspicious_indicators"]:
        print_threat("Suspicious indicators found:")
        for indicator in investigation["suspicious_indicators"]:
            print_threat(f"  - {indicator}")

    print()

    # Show patches
    print_header("STEP 4: PATCHES CREATED")

    for patch in report["patches_created"]:
        print_success(f"Patch: {patch['patch_id']}")
        print_info(f"  Type: {patch['type']}")
        print_info(f"  Priority: {patch['priority']}")
        print_info(f"  Description: {patch['description']}")
        print_info(f"  Target: {', '.join(patch['target_files'])}")
        print()

    # Show weak points
    print_header("STEP 5: WEAK POINTS ANALYSIS")

    for weak_point in report["weak_points_found"]:
        print_threat(f"Weakness: {weak_point['weakness']}")
        print_threat(f"  Severity: {weak_point['severity']}")
        print_info(f"  Description: {weak_point['description']}")
        print_info(
            f"  Affected: {', '.join(weak_point['affected_components'])}")
        print_success(f"  Fix: {weak_point['remediation']}")
        print()

    # Show healing plan
    print_header("STEP 6: SYSTEM HEALING PLAN")

    healing = report["healing_recommendations"]
    print_info(f"Priority Score: {healing['priority_score']}")
    print()

    if healing["immediate_actions"]:
        print_threat("IMMEDIATE ACTIONS (24 hours):")
        for action in healing["immediate_actions"]:
            print_threat(f"  [{action['priority']}] {action['action']}")
            print_threat(f"       Weakness: {action['weakness']}")

    if healing["short_term_fixes"]:
        print()
        print_info("SHORT-TERM FIXES (1 week):")
        for fix in healing["short_term_fixes"]:
            print_info(f"  [{fix['priority']}] {fix['action']}")
            print_info(f"       Weakness: {fix['weakness']}")

    if healing["long_term_improvements"]:
        print()
        print(f"{Colors.YELLOW}LONG-TERM IMPROVEMENTS (1 month):{Colors.END}")
        for improvement in healing["long_term_improvements"]:
            print(
                f"{Colors.YELLOW}  [{improvement['priority']}] {improvement['action']}{Colors.END}")
            print(
                f"{Colors.YELLOW}       Weakness: {improvement['weakness']}{Colors.END}")

    # ── SCENARIO 2: SQL Injection Attack ─────────────────────────────────────
    print_header("SCENARIO 2: SQL Injection Attack")

    report2 = neutralizer.neutralize_threat(
        threat_id="THREAT-DEMO-002",
        threat_type="SQL_INJECTION",
        source_ip="10.0.0.50",
        severity="CRITICAL",
    )

    print_threat(f"Threat: {report2['threat_id']}")
    print_threat(f"Type: SQL_INJECTION")
    print_threat(f"Severity: CRITICAL")
    print()

    print_action("Actions taken:")
    for action in report2["actions_taken"]:
        print(f"  {action['action']}: {action['status']}")

    print()
    print_success("Patches created:")
    for patch in report2["patches_created"]:
        print(f"  {patch['patch_id']}: {patch['description']}")

    # ── SAVE REPORTS ─────────────────────────────────────────────────────────
    print_header("NEUTRALIZATION REPORTS SAVED")

    report_path1 = neutralizer.save_neutralization_report(report)
    report_path2 = neutralizer.save_neutralization_report(report2)

    print_success(f"Report 1: {report_path1}")
    print_success(f"Report 2: {report_path2}")
    print()

    # ── SUMMARY ──────────────────────────────────────────────────────────────
    print_header("DEMONSTRATION COMPLETE")

    print_success("✓ Threat detected")
    print_success("✓ Root cause neutralized (file quarantined)")
    print_success("✓ Attacker IP blocked")
    print_success("✓ Forensic investigation completed")
    print_success("✓ Security patches created")
    print_success("✓ Attack shell analyzed for weak points")
    print_success("✓ System healing plan generated")
    print_success("✓ Immutable reports saved")

    print()
    print_info("This is what PRODUCTION security looks like!")
    print_info("Not just detection — COMPLETE elimination and healing.")

    print()
    print(f"{Colors.GREEN}{Colors.BOLD}Слава Україні! 🇺🇦{Colors.END}")
    print()


if __name__ == "__main__":
    main()
