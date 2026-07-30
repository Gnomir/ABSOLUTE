# RealityForge CLI with Pricing Integration

## Overview
The RealityForge CLI now includes pricing catalog integration, allowing users to query services, get recommendations, and understand the cost of various security and optimization services.

## Commands

### Service Catalog Queries
```bash
# Get pricing information for specific services
python realityforge_cli.py pricing-query --query "security audit"

# Get recommendations for performance optimization
python realityforge_cli.py pricing-query --query "software slow matrices"

# Get AI/ML security services
python realityforge_cli.py pricing-query --query "AI model verification"
```

### Standard Operations (with token accounting)
```bash
# Register device (grants initial $100 credit)
python realityforge_cli.py register

# Verify code ($10 per verification)
python realityforge_cli.py verify --problem-size 1000

# Fix code issues ($10 per fix)
python realityforge_cli.py fix --file code.py

# Refactor code ($15 per refactoring)
python realityforge_cli.py refactor --file app.js

# Security check ($10 per check)
python realityforge_cli.py security-check
```

## Pricing Structure

### Segment 1: Formal Verification (Core Security)
- **Deterministic Logical Audit** ($10/action): SV-001
- **Mathematical Passport Generation** ($25/document): MP-002
- **Matrix Computation Verification** ($30/system): MC-003
- **NIST Post-Quantum Cryptography Audit** ($100/audit): PA-004

### Segment 2: Quantum Optimization (Performance)
- **Fractal Code Refactoring** ($50/block): FR-005
- **Transcendent Mathematical Processing** ($40/request): TM-006
- **RAM Resource Optimization** ($20/session): RO-007

### Segment 3: Digital Specnaz Agents (Autonomous Ops)
- **Mission Sentinel (Anomaly Detection)** ($15/scan): MS-008
- **Autonomous Quantum Patch** ($45/fix): AQ-009
- **Third-Party Dependencies Sanitation** ($5/library): SD-010

### Segment 4: Data Protection & Privacy (DLP)
- **HWID Binding (Hardware Lock)** ($15/device): HB-011
- **Steganographic Water Marking** ($20/file): SW-012
- **Total Seclusion Mode Activation** ($200/month or $50/session): TS-013

### Segment 5: Expert Support (Consulting)
- **Oracle Anomaly Interpretation** ($20/request): IO-014
- **RealityForge Architectural Design** ($150/hour): RA-015

## Token Management
- Each device receives $100 initial credit upon registration
- Costs deducted automatically for each operation
- Balance check available through the web interface
- Bundle discounts available for multiple services

## Example Usage Scenarios

### Scenario 1: Performance Issues
```bash
python realityforge_cli.py pricing-query --query "My software slows down on large matrices"
```
Response: Recommends Fractal Code Refactoring ($50) and Transcendent Processing ($40) with bundle savings.

### Scenario 2: Security Concerns
```bash
python realityforge_cli.py pricing-query --query "Need security audit for my system"
```
Response: Recommends Logical Audit ($10), Sentinel Scan ($15), and PQC Audit ($100) with volume discount.

### Scenario 3: AI/ML Safety
```bash
python realityforge_cli.py pricing-query --query "AI model safety verification"
```
Response: Recommends Adversarial Testing ($110), Bias Detection ($80), and Fairness Verification ($95).

## Mathematical Foundation
All services utilize Linear Mathematics with O(√N) complexity, ensuring:
- Mathematical certainty (100% deterministic verification)
- Post-Quantum Cryptography compliance
- Zero Trust architecture
- Air-Gap readiness
- Digital Specnaz Agents coordination