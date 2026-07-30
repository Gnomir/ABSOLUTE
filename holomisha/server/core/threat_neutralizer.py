"""
ThreatNeutralizer — Automated Threat Elimination & Forensic Investigation
=========================================================================

Full-cycle threat response system that:
  1. Detects threat (already working)
  2. Neutralizes root cause (DELETE/QUARANTINE/BLOCK)
  3. Investigates how threat entered system
  4. Creates patches for vulnerabilities
  5. Analyzes attack shell for weak points
  6. Generates system healing recommendations

This is the MISSING LINK between detection and actual protection.

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-22
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class ThreatNeutralizer:
    """
    Automated threat neutralization with forensic investigation.

    Goes beyond detection to actually ELIMINATE threats and patch vulnerabilities.
    """

    def __init__(self, quarantine_dir: Optional[Path] = None):
        self.quarantine_dir = quarantine_dir or Path("data/quarantine")
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)

        self.neutralization_log: List[Dict[str, Any]] = []

    def neutralize_threat(
        self,
        threat_id: str,
        threat_type: str,
        source_file: Optional[str] = None,
        source_ip: Optional[str] = None,
        severity: str = "HIGH",
    ) -> Dict[str, Any]:
        """
        Complete threat neutralization pipeline.

        Args:
            threat_id: Unique threat identifier
            threat_type: Type of threat (SQL_INJECTION, BRUTE_FORCE, etc.)
            source_file: Path to malicious file (if applicable)
            source_ip: Attacker IP address (if applicable)
            severity: CRITICAL, HIGH, MEDIUM, LOW

        Returns:
            Neutralization report with actions taken
        """
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + \
            f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z"

        report = {
            "threat_id": threat_id,
            "timestamp": timestamp,
            "threat_type": threat_type,
            "severity": severity,
            "actions_taken": [],
            "investigation": {},
            "patches_created": [],
            "weak_points_found": [],
        }

        # ── STEP 1: Forensic investigation (BEFORE quarantine!) ─────────────
        if source_file:
            investigation = self._investigate_file_entry(source_file)
            report["investigation"] = investigation

        # ── STEP 2: Analyze attack shell (BEFORE quarantine!) ───────────────
        if source_file:
            weak_points = self._analyze_attack_shell(source_file)
            report["weak_points_found"] = weak_points

        # ── STEP 3: Neutralize root cause (AFTER analysis!) ─────────────────
        if source_file:
            neutralization_action = self._neutralize_file(
                source_file, threat_id)
            report["actions_taken"].append(neutralization_action)

        if source_ip:
            block_action = self._block_ip(source_ip, threat_id)
            report["actions_taken"].append(block_action)

        # ── STEP 3: Create patches ────────────────────────────────────────
        patches = self._create_patches(threat_type, source_file)
        report["patches_created"] = patches

        # ── STEP 4: Analyze attack shell ──────────────────────────────────
        if source_file:
            weak_points = self._analyze_attack_shell(source_file)
            report["weak_points_found"] = weak_points

        # ── STEP 5: Generate healing recommendations ──────────────────────
        report["healing_recommendations"] = self._generate_healing_plan(report)

        # Log neutralization
        self.neutralization_log.append(report)

        return report

    def _neutralize_file(self, file_path: str, threat_id: str) -> Dict[str, Any]:
        """
        Neutralize malicious file: quarantine + hash + metadata.
        """
        path = Path(file_path)

        if not path.exists():
            return {
                "action": "FILE_NOT_FOUND",
                "file_path": file_path,
                "status": "SKIPPED",
                "reason": "File does not exist",
            }

        # Calculate hash before moving
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        file_size = path.stat().st_size

        # Quarantine the file
        quarantine_name = f"{threat_id}_{path.name}"
        quarantine_path = self.quarantine_dir / quarantine_name

        try:
            # Move to quarantine (preserves original for investigation)
            shutil.move(str(path), str(quarantine_path))

            # Create quarantine metadata
            metadata = {
                "original_path": str(path),
                "quarantine_path": str(quarantine_path),
                "sha256_hash": file_hash,
                "file_size": file_size,
                "quarantine_timestamp": datetime.now(timezone.utc).isoformat(),
                "threat_id": threat_id,
            }

            metadata_path = quarantine_path.with_suffix('.json')
            metadata_path.write_text(json.dumps(metadata, indent=2))

            return {
                "action": "FILE_QUARANTINED",
                "file_path": file_path,
                "quarantine_path": str(quarantine_path),
                "sha256_hash": file_hash,
                "file_size": file_size,
                "status": "SUCCESS",
            }

        except Exception as e:
            return {
                "action": "FILE_QUARANTINE_FAILED",
                "file_path": file_path,
                "status": "FAILED",
                "error": str(e),
            }

    def _block_ip(self, ip_address: str, threat_id: str) -> Dict[str, Any]:
        """
        Block attacker IP by adding to blocklist.
        """
        blocklist_file = Path("data/ip_blocklist.json")

        # Load existing blocklist
        if blocklist_file.exists():
            blocklist = json.loads(blocklist_file.read_text())
        else:
            blocklist = {"blocked_ips": [], "block_timestamps": {}}

        # Add IP if not already blocked
        if ip_address not in blocklist["blocked_ips"]:
            blocklist["blocked_ips"].append(ip_address)
            blocklist["block_timestamps"][ip_address] = datetime.now(
                timezone.utc).isoformat()
            blocklist_file.write_text(json.dumps(blocklist, indent=2))

            return {
                "action": "IP_BLOCKED",
                "ip_address": ip_address,
                "status": "SUCCESS",
                "total_blocked": len(blocklist["blocked_ips"]),
            }
        else:
            return {
                "action": "IP_ALREADY_BLOCKED",
                "ip_address": ip_address,
                "status": "SKIPPED",
            }

    def _investigate_file_entry(self, file_path: str) -> Dict[str, Any]:
        """
        Forensic investigation: How did this file enter the system?
        """
        path = Path(file_path)

        investigation = {
            "file_path": file_path,
            "creation_time": None,
            "modification_time": None,
            "access_time": None,
            "owner": None,
            "parent_directory": str(path.parent),
            "suspicious_indicators": [],
        }

        try:
            stat = path.stat()
            investigation["creation_time"] = datetime.fromtimestamp(
                stat.st_ctime, tz=timezone.utc
            ).isoformat()
            investigation["modification_time"] = datetime.fromtimestamp(
                stat.st_mtime, tz=timezone.utc
            ).isoformat()
            investigation["access_time"] = datetime.fromtimestamp(
                stat.st_atime, tz=timezone.utc
            ).isoformat()

            # Check for suspicious indicators
            if path.name.startswith('.'):
                investigation["suspicious_indicators"].append("HIDDEN_FILE")

            if path.suffix in ['.exe', '.bat', '.cmd', '.ps1', '.sh']:
                investigation["suspicious_indicators"].append(
                    "EXECUTABLE_SCRIPT")

            # Check if in sensitive directory
            sensitive_dirs = ['scripts/', 'api/', 'config/', 'data/']
            for sensitive in sensitive_dirs:
                if sensitive in str(path):
                    investigation["suspicious_indicators"].append(
                        f"IN_SENSITIVE_DIR:{sensitive}"
                    )

        except Exception as e:
            investigation["error"] = str(e)

        return investigation

    def _create_patches(self, threat_type: str, source_file: Optional[str]) -> List[Dict[str, Any]]:
        """
        Create security patches based on threat type.
        """
        patches = []

        if threat_type == "SQL_INJECTION":
            patches.append({
                "patch_id": "PATCH-SQL-001",
                "type": "INPUT_VALIDATION",
                "description": "Add parameterized queries to prevent SQL injection",
                "target_files": ["api/routes/*.py"],
                "code_pattern": "Replace string concatenation with parameterized queries",
                "priority": "CRITICAL",
            })

        elif threat_type == "BRUTE_FORCE":
            patches.append({
                "patch_id": "PATCH-AUTH-001",
                "type": "RATE_LIMITING",
                "description": "Implement exponential backoff and account lockout",
                "target_files": ["api/middleware/rate_limiter.py"],
                "code_pattern": "Add authentication rate limiting: 5 attempts/minute",
                "priority": "HIGH",
            })

        elif threat_type == "THREAT_SIMULATION_SCRIPT":
            patches.append({
                "patch_id": "PATCH-EXEC-001",
                "type": "SCRIPT_EXECUTION_CONTROL",
                "description": "Restrict execution of unauthorized scripts",
                "target_files": ["scripts/"],
                "code_pattern": "Add script execution whitelist in .env",
                "priority": "HIGH",
            })

        elif threat_type == "DATA_EXFILTRATION":
            patches.append({
                "patch_id": "PATCH-DATA-001",
                "type": "DATA_LOSS_PREVENTION",
                "description": "Implement data transfer monitoring and limits",
                "target_files": ["api/middleware/"],
                "code_pattern": "Add DLP middleware: block transfers >10MB to external IPs",
                "priority": "CRITICAL",
            })

        elif threat_type == "FIRMWARE_BACKDOOR":
            patches.append({
                "patch_id": "PATCH-FW-001",
                "type": "FIRMWARE_VALIDATION",
                "description": "Add firmware signature verification before flashing",
                "target_files": ["firmware/"],
                "code_pattern": "Implement SHA-256 signature check + Zakartovan hardening",
                "priority": "CRITICAL",
            })

        return patches

    def _analyze_attack_shell(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Analyze the attack script to find what vulnerabilities it exploits.
        This reveals WEAK POINTS in the system.
        """
        path = Path(file_path)
        weak_points = []

        try:
            content = path.read_text(encoding='utf-8')

            # Analyze for SQL injection patterns
            if any(pattern in content for pattern in ["' OR '", "DROP TABLE", "UNION SELECT"]):
                weak_points.append({
                    "weakness": "SQL_INJECTION_VULNERABILITY",
                    "severity": "CRITICAL",
                    "description": "Script exploits SQL injection in authentication",
                    "affected_components": ["api/routes/auth.py"],
                    "remediation": "Use parameterized queries",
                })

            # Analyze for brute force patterns
            if "range(500)" in content or "failed login" in content.lower():
                weak_points.append({
                    "weakness": "NO_RATE_LIMITING",
                    "severity": "HIGH",
                    "description": "No rate limiting on authentication endpoints",
                    "affected_components": ["api/middleware/rate_limiter.py"],
                    "remediation": "Implement auth rate limiting",
                })

            # Analyze for data exfiltration
            if "volume" in content and "external" in content:
                weak_points.append({
                    "weakness": "NO_DATA_LOSS_PREVENTION",
                    "severity": "CRITICAL",
                    "description": "No monitoring of large data transfers",
                    "affected_components": ["api/middleware/"],
                    "remediation": "Add DLP monitoring",
                })

            # Analyze for firmware manipulation
            if "firmware" in content.lower() and "backdoor" in content.lower():
                weak_points.append({
                    "weakness": "NO_FIRMWARE_VALIDATION",
                    "severity": "CRITICAL",
                    "description": "Firmware can be flashed without signature verification",
                    "affected_components": ["firmware/"],
                    "remediation": "Implement firmware signature checks",
                })

        except Exception as e:
            weak_points.append({
                "weakness": "ANALYSIS_FAILED",
                "severity": "MEDIUM",
                "description": f"Could not analyze script: {str(e)}",
                "affected_components": [],
                "remediation": "Manual investigation required",
            })

        return weak_points

    def _generate_healing_plan(self, report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate comprehensive system healing recommendations.
        """
        healing_plan = {
            "immediate_actions": [],
            "short_term_fixes": [],
            "long_term_improvements": [],
            "priority_score": 0,
        }

        # Based on weak points found
        for weak_point in report.get("weak_points_found", []):
            severity = weak_point.get("severity", "LOW")

            if severity == "CRITICAL":
                healing_plan["immediate_actions"].append({
                    "action": weak_point["remediation"],
                    "weakness": weak_point["weakness"],
                    "deadline": "24 hours",
                    "priority": "P0",
                })
                healing_plan["priority_score"] += 10

            elif severity == "HIGH":
                healing_plan["short_term_fixes"].append({
                    "action": weak_point["remediation"],
                    "weakness": weak_point["weakness"],
                    "deadline": "1 week",
                    "priority": "P1",
                })
                healing_plan["priority_score"] += 5

            else:
                healing_plan["long_term_improvements"].append({
                    "action": weak_point["remediation"],
                    "weakness": weak_point["weakness"],
                    "deadline": "1 month",
                    "priority": "P2",
                })
                healing_plan["priority_score"] += 1

        return healing_plan

    def save_neutralization_report(self, report: Dict[str, Any]) -> Path:
        """Save neutralization report to file."""
        report_file = self.quarantine_dir / \
            f"{report['threat_id']}_neutralization.json"
        report_file.write_text(json.dumps(
            report, indent=2, ensure_ascii=False))
        return report_file


# ── Convenience Functions ───────────────────────────────────────────────────

_neutralizer: Optional[ThreatNeutralizer] = None


def get_neutralizer() -> ThreatNeutralizer:
    """Get or create global neutralizer instance."""
    global _neutralizer
    if _neutralizer is None:
        _neutralizer = ThreatNeutralizer()
    return _neutralizer


def neutralize_detected_threat(
    threat_id: str,
    threat_type: str,
    source_file: Optional[str] = None,
    source_ip: Optional[str] = None,
    severity: str = "HIGH",
) -> Dict[str, Any]:
    """Convenience function to neutralize a detected threat."""
    neutralizer = get_neutralizer()
    return neutralizer.neutralize_threat(
        threat_id=threat_id,
        threat_type=threat_type,
        source_file=source_file,
        source_ip=source_ip,
        severity=severity,
    )
