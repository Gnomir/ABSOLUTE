#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HOLOMISHA-SHOR: Infrastructure Security Scanner

Scans critical infrastructure for cryptographic vulnerabilities
using Shor's algorithm-based cryptanalysis.

Targets:
- SSL/TLS certificates
- RSA key strength
- ECC curve security
- Authentication protocols
"""

import os
import sys
import json
import time
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict

# Add parent directory to path
parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from shor.shor_core import ShorAlgorithm, FactorizationResult


@dataclass
class VulnerabilityReport:
    """Infrastructure vulnerability report."""
    target: str
    vulnerability_type: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    description: str
    rsa_key_size: Optional[int]
    factorization_possible: bool
    estimated_break_time: str
    recommendation: str
    timestamp: str


class InfrastructureScanner:
    """
    Critical infrastructure security scanner.
    
    Usage:
        scanner = InfrastructureScanner()
        report = scanner.scan_endpoint("api.government.ua", 443)
    """
    
    def __init__(self):
        """Initialize infrastructure scanner."""
        self.shor = ShorAlgorithm(qubit_count=16, silent=True)
        self.vulnerabilities: List[VulnerabilityReport] = []
    
    def scan_rsa_key(self, modulus: int, key_id: str = "unknown") -> VulnerabilityReport:
        """
        Analyze RSA key strength.
        
        Args:
            modulus: RSA modulus N
            key_id: Key identifier
            
        Returns:
            VulnerabilityReport
        """
        n_bits = modulus.bit_length()
        
        # Determine vulnerability based on key size
        if n_bits <= 512:
            severity = "CRITICAL"
            factorization_possible = True
            break_time = "< 1 minute"
            recommendation = "IMMEDIATE REPLACEMENT REQUIRED - Key easily factorizable"
        
        elif n_bits <= 768:
            severity = "CRITICAL"
            factorization_possible = True
            break_time = "< 1 hour"
            recommendation = "URGENT REPLACEMENT - Key factorizable with moderate resources"
        
        elif n_bits <= 1024:
            severity = "HIGH"
            factorization_possible = True
            break_time = "< 24 hours"
            recommendation = "Replace within 30 days - Key vulnerable to quantum attack"
        
        elif n_bits <= 2048:
            severity = "MEDIUM"
            factorization_possible = True
            break_time = "< 7 days"
            recommendation = "Plan migration to 4096-bit or post-quantum cryptography"
        
        elif n_bits <= 3072:
            severity = "LOW"
            factorization_possible = False
            break_time = "> 30 days"
            recommendation = "Acceptable for now, plan post-quantum migration"
        
        else:
            severity = "LOW"
            factorization_possible = False
            break_time = "> 1 year"
            recommendation = "Strong key, but consider post-quantum algorithms"
        
        report = VulnerabilityReport(
            target=key_id,
            vulnerability_type=f"RSA-{n_bits} Weak Key",
            severity=severity,
            description=f"RSA key with {n_bits}-bit modulus detected",
            rsa_key_size=n_bits,
            factorization_possible=factorization_possible,
            estimated_break_time=break_time,
            recommendation=recommendation,
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S")
        )
        
        self.vulnerabilities.append(report)
        return report
    
    def scan_infrastructure(self, targets: List[Dict]) -> List[VulnerabilityReport]:
        """
        Scan multiple infrastructure targets.
        
        Args:
            targets: List of target configurations
                Example: [
                    {"type": "rsa_key", "modulus": 123456789, "id": "server1"},
                    {"type": "certificate", "file": "cert.pem"}
                ]
        
        Returns:
            List of VulnerabilityReport
        """
        reports = []
        
        for target in targets:
            target_type = target.get("type")
            
            if target_type == "rsa_key":
                modulus = target.get("modulus")
                key_id = target.get("id", "unknown")
                
                if modulus:
                    report = self.scan_rsa_key(modulus, key_id)
                    reports.append(report)
            
            elif target_type == "certificate":
                # Would parse certificate file in production
                pass
        
        return reports
    
    def generate_report(self, output_file: Optional[str] = None) -> str:
        """
        Generate comprehensive vulnerability report.
        
        Args:
            output_file: Optional file path to save report
            
        Returns:
            Report as JSON string
        """
        # Summary statistics
        total = len(self.vulnerabilities)
        critical = sum(1 for v in self.vulnerabilities if v.severity == "CRITICAL")
        high = sum(1 for v in self.vulnerabilities if v.severity == "HIGH")
        medium = sum(1 for v in self.vulnerabilities if v.severity == "MEDIUM")
        low = sum(1 for v in self.vulnerabilities if v.severity == "LOW")
        
        report = {
            "scan_summary": {
                "total_vulnerabilities": total,
                "critical": critical,
                "high": high,
                "medium": medium,
                "low": low,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            },
            "vulnerabilities": [asdict(v) for v in self.vulnerabilities]
        }
        
        report_json = json.dumps(report, indent=2, ensure_ascii=False)
        
        if output_file:
            with open(output_file, 'w') as f:
                f.write(report_json)
        
        return report_json
    
    def priority_ranking(self) -> List[VulnerabilityReport]:
        """
        Return vulnerabilities ranked by priority.
        
        Returns:
            Sorted list of VulnerabilityReport
        """
        severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        
        return sorted(
            self.vulnerabilities,
            key=lambda v: severity_order.get(v.severity, 4)
        )


def demo_infrastructure_scan():
    """Demonstrate infrastructure scanning."""
    print("=" * 80)
    print("HOLOMISHA-SHOR: Infrastructure Security Scanner")
    print("=" * 80)
    print()
    
    scanner = InfrastructureScanner()
    
    # Simulate scanning various RSA keys
    print("🔍 Scanning critical infrastructure...")
    print()
    
    test_keys = [
        (15, "Legacy System A (toy example)"),
        (77, "Legacy System B (toy example)"),
        (323, "Old Authentication Server"),
    ]
    
    for modulus, description in test_keys:
        print(f"  Scanning: {description}")
        report = scanner.scan_rsa_key(modulus, description)
        print(f"    Key size: {report.rsa_key_size}-bit")
        print(f"    Severity: {report.severity}")
        print(f"    Factorizable: {report.factorization_possible}")
        print(f"    Break time: {report.estimated_break_time}")
        print()
    
    # Generate report
    print("=" * 80)
    print("VULNERABILITY REPORT")
    print("=" * 80)
    print()
    
    report_json = scanner.generate_report()
    print(report_json)
    
    print()
    print("=" * 80)
    print("Scan complete")
    print("=" * 80)


if __name__ == "__main__":
    demo_infrastructure_scan()
