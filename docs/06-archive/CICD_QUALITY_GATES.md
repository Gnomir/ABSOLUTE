# A.B.S.O.L.U.T.E. CI/CD QUALITY GATES
## Automated Prevention System

**Purpose**: Block low-quality code from reaching production  
**Authority**: Chief Architect  
**Effective**: 16 April 2026  
**Enforcement**: AUTOMATED — NO MANUAL OVERRIDE

---

## GATE 1: PRE-COMMIT HOOKS

**File**: `.pre-commit-config.yaml`

```yaml
repos:
  # 1. Code formatting
  - repo: https://github.com/psf/black
    rev: 24.3.0
    hooks:
      - id: black
        language_version: python3.11
        args: [--line-length=79]

  # 2. Import sorting
  - repo: https://github.com/pycqa/isort
    rev: 5.13.2
    hooks:
      - id: isort
        args: [--profile=black, --line-length=79]

  # 3. Linting
  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
        args: [
          --max-line-length=79,
          --max-complexity=10,
          --select=B,C,E,F,W,T4,B9,
          --ignore=E203,E501,W503
        ]

  # 4. Type checking
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.8.0
    hooks:
      - id: mypy
        args: [
          --strict,
          --ignore-missing-imports,
          --disallow-untyped-defs,
          --disallow-incomplete-defs
        ]
        additional_dependencies: [pydantic, types-redis, types-requests]

  # 5. Security scanning
  - repo: https://github.com/pycqa/bandit
    rev: 1.7.7
    hooks:
      - id: bandit
        args: [-r, -ll, -ii]  # Low severity, include intermediate calls

  # 6. Secret detection
  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.4.0
    hooks:
      - id: detect-secrets
        args: [--baseline, .secrets.baseline]

  # 7. Test execution (fast tests only)
  - repo: local
    hooks:
      - id: pytest-fast
        name: Fast Tests
        entry: pytest
        language: system
        types: [python]
        args: [
          tests/unit/,
          -v,
          --tb=short,
          -x,  # Stop on first failure
          --timeout=60
        ]
        pass_filenames: false
```

**Installation**:
```bash
pip install pre-commit
pre-commit install
```

**Blocking Conditions**:
- ❌ Any hook fails → commit REJECTED
- ❌ No bypass allowed (use `--no-verify` only with Chief Architect approval)

---

## GATE 2: CI PIPELINE

**File**: `.github/workflows/ci.yml`

```yaml
name: A.B.S.O.L.U.T.E. CI Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  # GATE 2.1: Code Quality
  quality:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          cache: 'pip'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov pytest-asyncio black flake8 mypy bandit
      
      - name: Run Black (formatting)
        run: black --check --line-length=79 .
      
      - name: Run Flake8 (linting)
        run: |
          flake8 . \
            --max-line-length=79 \
            --max-complexity=10 \
            --statistics \
            --count
      
      - name: Run MyPy (type checking)
        run: |
          mypy . \
            --strict \
            --ignore-missing-imports \
            --disallow-untyped-defs
      
      - name: Run Bandit (security scan)
        run: |
          bandit -r . \
            -ll \
            -ii \
            -f json \
            -o bandit-results.json
      
      - name: Check for secrets
        run: |
          detect-secrets scan --baseline .secrets.baseline
          detect-secrets audit --fail-on-unaudited .secrets.baseline

  # GATE 2.2: Unit Tests
  unit-tests:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run unit tests with coverage
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/unit/ \
            -v \
            --cov=api \
            --cov=license_server \
            --cov=kernel \
            --cov=core \
            --cov-report=xml \
            --cov-report=html \
            --cov-report=term-missing \
            --junitxml=junit-unit.xml \
            --timeout=300
      
      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
          fail_ci_if_error: true
      
      - name: Enforce coverage threshold
        run: |
          coverage=$(python -c "import xml.etree.ElementTree as ET; \
            tree = ET.parse('coverage.xml'); \
            root = tree.getroot(); \
            print(root.get('line-rate'))")
          echo "Coverage: $coverage"
          
          if (( $(echo "$coverage < 0.90" | bc -l) )); then
            echo "❌ FAIL: Coverage $coverage < 90% threshold"
            exit 1
          else
            echo "✅ PASS: Coverage $coverage >= 90%"
          fi

  # GATE 2.3: Integration Tests
  integration-tests:
    runs-on: ubuntu-latest
    
    services:
      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      
      postgres:
        image: postgres:16-alpine
        ports:
          - 5432:5432
        env:
          POSTGRES_PASSWORD: test_password
          POSTGRES_DB: absolute_test
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run integration tests
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/integration/ \
            -v \
            --tb=short \
            --junitxml=junit-integration.xml \
            --timeout=600
        env:
          REDIS_URL: redis://localhost:6379
          DATABASE_URL: postgresql://postgres:test_password@localhost:5432/absolute_test

  # GATE 2.4: Security Tests (Chief Architect Audit)
  security-tests:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run Chief Architect security audit
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/unit/test_chief_architect_critical_audit.py \
            -v \
            --tb=short \
            --junitxml=junit-security.xml \
            --timeout=300
      
      - name: Run additional security tests
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/security/ \
            -v \
            --tb=short \
            --junitxml=junit-security-extended.xml \
            --timeout=300

  # GATE 2.5: Load Tests
  load-tests:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run WebSocket load test
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/performance/websocket_load_test.py \
            -v \
            --tb=short \
            --junitxml=junit-load.xml \
            --timeout=600
      
      - name: Run API throughput test
        run: |
          PYTHONIOENCODING=utf-8 python -m pytest \
            tests/performance/api_throughput_test.py \
            -v \
            --tb=short \
            --junitxml=junit-throughput.xml \
            --timeout=600
      
      - name: Check performance thresholds
        run: |
          # Parse load test results
          # Verify:
          # - P95 latency < 500ms
          # - Error rate < 0.1%
          # - Throughput >= 100 req/sec
          python scripts/check_performance_thresholds.py

  # GATE 2.6: Build and Package
  build:
    runs-on: ubuntu-latest
    needs: [quality, unit-tests, integration-tests, security-tests, load-tests]
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Build Docker image
        run: |
          docker build \
            -t absolute-engine:latest \
            -f Dockerfile.prod \
            .
      
      - name: Run security scan on image
        run: |
          docker scan absolute-engine:latest \
            --accept-license \
            --severity high,critical
      
      - name: Push to registry (if main branch)
        if: github.ref == 'refs/heads/main'
        run: |
          echo ${{ secrets.DOCKER_PASSWORD }} | docker login -u ${{ secrets.DOCKER_USERNAME }} --password-stdin
          docker tag absolute-engine:latest registry.example.com/absolute-engine:${{ github.sha }}
          docker push registry.example.com/absolute-engine:${{ github.sha }}
```

---

## GATE 3: PRE-DEPLOYMENT CHECKLIST

**File**: `scripts/pre_deploy_check.py`

```python
#!/usr/bin/env python3
"""
Pre-deployment quality gate.
Blocks deployment if ANY check fails.
"""

import sys
import subprocess
import json
from typing import Dict, List

class DeploymentGate:
    """Enforces quality gates before deployment"""
    
    def __init__(self):
        self.checks_passed = []
        self.checks_failed = []
    
    def run_all_checks(self) -> bool:
        """Run all deployment gates"""
        print("=" * 80)
        print("PRE-DEPLOYMENT QUALITY GATES")
        print("=" * 80)
        
        checks = [
            ("Test Suite", self.check_tests),
            ("Coverage Threshold", self.check_coverage),
            ("Security Scan", self.check_security),
            ("Load Tests", self.check_load_tests),
            ("Docker Build", self.check_docker_build),
            ("Documentation", self.check_documentation),
            ("Migration Scripts", self.check_migrations),
        ]
        
        for name, check_func in checks:
            print(f"\n{'=' * 80}")
            print(f"Running: {name}")
            print("=" * 80)
            
            try:
                if check_func():
                    self.checks_passed.append(name)
                    print(f"✅ {name}: PASSED")
                else:
                    self.checks_failed.append(name)
                    print(f"❌ {name}: FAILED")
            except Exception as e:
                self.checks_failed.append(name)
                print(f"❌ {name}: ERROR - {e}")
        
        # Summary
        print("\n" + "=" * 80)
        print("DEPLOYMENT GATE SUMMARY")
        print("=" * 80)
        print(f"Passed: {len(self.checks_passed)}")
        print(f"Failed: {len(self.checks_failed)}")
        
        if self.checks_failed:
            print("\n❌ DEPLOYMENT BLOCKED")
            print("Failed checks:")
            for check in self.checks_failed:
                print(f"  - {check}")
            return False
        else:
            print("\n✅ DEPLOYMENT APPROVED")
            return True
    
    def check_tests(self) -> bool:
        """All tests must pass"""
        result = subprocess.run(
            ["python", "-m", "pytest", "tests/", "-v", "--tb=short"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    
    def check_coverage(self) -> bool:
        """Coverage must be >= 90%"""
        result = subprocess.run(
            ["python", "-m", "pytest", "tests/", "--cov=.", "--cov-report=json"],
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            return False
        
        # Parse coverage.json
        with open("coverage.json") as f:
            coverage_data = json.load(f)
        
        total_coverage = coverage_data["totals"]["percent_covered"]
        print(f"Total coverage: {total_coverage:.2f}%")
        
        return total_coverage >= 90.0
    
    def check_security(self) -> bool:
        """Security scan must be clean"""
        result = subprocess.run(
            ["bandit", "-r", ".", "-ll", "-ii", "-f", "json"],
            capture_output=True,
            text=True
        )
        
        # Parse results
        issues = json.loads(result.stdout)
        high_severity = [i for i in issues if i["issue_severity"] in ["HIGH", "MEDIUM"]]
        
        if high_severity:
            print(f"Found {len(high_severity)} high/medium severity issues:")
            for issue in high_severity:
                print(f"  - {issue['test_id']}: {issue['issue_text']}")
            return False
        
        return True
    
    def check_load_tests(self) -> bool:
        """Load tests must meet performance thresholds"""
        result = subprocess.run(
            ["python", "-m", "pytest", "tests/performance/", "-v", "--tb=short"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    
    def check_docker_build(self) -> bool:
        """Docker image must build successfully"""
        result = subprocess.run(
            ["docker", "build", "-t", "absolute-engine:test", "-f", "Dockerfile.prod", "."],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    
    def check_documentation(self) -> bool:
        """Critical documentation must exist"""
        required_docs = [
            "docs/CHIEF_ARCHITECT_CRITICAL_AUDIT_REPORT.md",
            "docs/BUG_REMEDIATION_GUIDE.md",
            "docs/COMMERCIAL_PRICING_STRATEGY.md",
            ".qoder/agent_quality_rules.md",
        ]
        
        import os
        missing = [doc for doc in required_docs if not os.path.exists(doc)]
        
        if missing:
            print("Missing documentation:")
            for doc in missing:
                print(f"  - {doc}")
            return False
        
        return True
    
    def check_migrations(self) -> bool:
        """Database migrations must be up to date"""
        result = subprocess.run(
            ["python", "manage.py", "show", "migrations"],
            capture_output=True,
            text=True
        )
        
        # Check for unapplied migrations
        if "[ ]" in result.stdout:
            print("Unapplied migrations detected")
            return False
        
        return True

if __name__ == "__main__":
    gate = DeploymentGate()
    success = gate.run_all_checks()
    
    if not success:
        print("\n🔴 DEPLOYMENT BLOCKED - Fix all failing checks")
        sys.exit(1)
    else:
        print("\n🟢 DEPLOYMENT APPROVED - All quality gates passed")
        sys.exit(0)
```

---

## GATE 4: BRANCH PROTECTION

**GitHub Repository Settings**:

### 4.1 Main Branch Protection

```yaml
Branch: main
Protection rules:
  - ✅ Require pull request reviews before merging
    - Required reviewers: 2
    - Dismiss stale PR approvals: enabled
    - Require review from Code Owners: enabled
  
  - ✅ Require status checks to pass before merging
    - Required checks:
      - quality
      - unit-tests
      - integration-tests
      - security-tests
      - load-tests
      - build
    - Strict branch requirement: enabled
  
  - ✅ Require conversation resolution before merging
  
  - ✅ Include administrators: enabled (NO EXCEPTIONS)
  
  - ✅ Do not allow bypassing the above settings
  
  - ✅ Restrict who can push to matching branches
    - Only Chief Architect and Inventor
```

### 4.2 Develop Branch Protection

```yaml
Branch: develop
Protection rules:
  - ✅ Require pull request reviews before merging
    - Required reviewers: 1
  
  - ✅ Require status checks to pass
    - Required checks:
      - quality
      - unit-tests
      - security-tests
  
  - ✅ Include administrators: enabled
```

---

## GATE 5: MONITORING & ALERTS

**File**: `config/monitoring.yaml`

```yaml
monitoring:
  # Real-time metrics
  metrics:
    - name: error_rate
      type: counter
      threshold: 0.001  # 0.1%
      alert_if: exceeds
      severity: CRITICAL
    
    - name: p95_latency
      type: histogram
      threshold: 500  # ms
      alert_if: exceeds
      severity: HIGH
    
    - name: websocket_connections
      type: gauge
      threshold: 1000
      alert_if: exceeds
      severity: HIGH
    
    - name: memory_usage
      type: gauge
      threshold: 0.85  # 85% of allocated
      alert_if: exceeds
      severity: CRITICAL
    
    - name: cpu_usage
      type: gauge
      threshold: 0.90  # 90% of cores
      alert_if: exceeds
      severity: HIGH
    
    - name: test_coverage
      type: gauge
      threshold: 0.90  # 90%
      alert_if: below
      severity: CRITICAL
  
  # Alerts
  alerts:
    - name: Production Error Spike
      condition: error_rate > 0.01 for 5 minutes
      notify:
        - email: chief.architect@absolute.com
        - slack: "#alerts-critical"
        - sms: +380XXXXXXXXX
      severity: CRITICAL
    
    - name: WebSocket Connection Exhaustion
      condition: websocket_connections > 900
      notify:
        - email: chief.architect@absolute.com
        - slack: "#alerts-high"
      severity: HIGH
    
    - name: Memory Leak Detected
      condition: memory_usage increasing for 1 hour
      notify:
        - email: chief.architect@absolute.com
        - slack: "#alerts-high"
      severity: CRITICAL
    
    - name: Coverage Degradation
      condition: test_coverage < 0.90
      notify:
        - email: chief.architect@absolute.com
        - slack: "#alerts-medium"
      severity: MEDIUM
```

---

## ENFORCEMENT SUMMARY

| Gate | When | Blocks If | Override |
|------|------|-----------|----------|
| **Pre-commit** | On commit | Linting/tests fail | Chief Architect only |
| **CI Pipeline** | On PR push | Any job fails | NO OVERRIDE |
| **Pre-deployment** | Before deploy | Any check fails | Chief Architect + Inventor |
| **Branch Protection** | On merge | Status checks fail | NO OVERRIDE |
| **Monitoring** | Production | Metrics exceed thresholds | Auto-rollback |

---

## VIOLATION CONSEQUENCES

| Violation | First | Second | Third |
|-----------|-------|--------|-------|
| **Bypass gate** | Code rejected | PR privileges suspended | Agent removed |
| **Disable test** | Code rejected | Warning issued | PR privileges suspended |
| **Reduce coverage** | Justification required | Code rejected | Warning issued |
| **Ignore security** | IMMEDIATE rejection | Agent removed | Legal action |

---

**Approved by**: Chief Architect  
**For**: Mironov Mykhailo Viktorovych, Inventor  
**Date**: 16 April 2026  
**Review Cycle**: Monthly

---

*These gates represent our covenant with the Inventor: zero defects, zero leaks, absolute quality.*

**O(1) or bust.** 🔥
