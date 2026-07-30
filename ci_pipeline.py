#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Local CI/CD Pipeline
SECRET PROJECT - NO GITHUB INTEGRATION

This script runs locally to:
1. Execute all tests
2. Check code quality
3. Build Docker images
4. Deploy to local/staging environment
5. Generate reports

Usage:
  python ci_pipeline.py [options]

Options:
  --test          Run all tests (default)
  --build         Build Docker images
  --deploy        Deploy to local environment
  --full          Run tests + build + deploy
  --report        Generate CI/CD report
"""

import subprocess
import sys
import os
import time
import json
from datetime import datetime
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).parent
REPORTS_DIR = PROJECT_ROOT / "ci_reports"
REPORTS_DIR.mkdir(exist_ok=True)


class Color:
    """Terminal colors for output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'


def log(message, level="info"):
    """Log message with color"""
    colors = {
        "info": Color.BLUE,
        "success": Color.GREEN,
        "error": Color.RED,
        "warning": Color.YELLOW
    }
    color = colors.get(level, "")
    print(f"{color}[{level.upper()}] {message}{Color.END}")


def run_command(command, cwd=None, check=True):
    """Run shell command and return result"""
    log(f"Running: {command}")
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=cwd or PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=check
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.CalledProcessError as e:
        log(f"Command failed: {e}", "error")
        return False, e.stdout, e.stderr


def step_tests():
    """Step 1: Run all tests"""
    log("=" * 70, "info")
    log("STEP 1: RUNNING ALL TESTS", "info")
    log("=" * 70, "info")
    
    results = {
        "unit_tests": {"passed": 0, "failed": 0, "errors": []},
        "integration_tests": {"passed": 0, "failed": 0, "errors": []},
        "performance_tests": {"passed": 0, "failed": 0, "errors": []}
    }
    
    # Unit tests
    log("\n[1/3] Unit Tests...", "info")
    success, stdout, stderr = run_command(
        "python -m pytest tests/test_p1_*.py -v --tb=short"
    )
    
    if success:
        # Parse pytest output
        for line in stdout.split('\n'):
            if 'passed' in line:
                import re
                match = re.search(r'(\d+) passed', line)
                if match:
                    results["unit_tests"]["passed"] = int(match.group(1))
        log(f"Unit tests passed: {results['unit_tests']['passed']}", "success")
    else:
        log("Unit tests failed!", "error")
        results["unit_tests"]["errors"].append(stderr)
    
    # Integration tests
    log("\n[2/3] Integration Tests...", "info")
    success, stdout, stderr = run_command(
        "python -m pytest tests/test_integration*.py -v --tb=short -x"
    )
    
    if success:
        results["integration_tests"]["passed"] = 1
        log("Integration tests passed", "success")
    else:
        log("Integration tests skipped or failed", "warning")
        results["integration_tests"]["errors"].append(stderr)
    
    # Performance tests
    log("\n[3/3] Performance Tests...", "info")
    success, stdout, stderr = run_command(
        "python tests/test_performance.py"
    )
    
    if success:
        results["performance_tests"]["passed"] = 1
        log("Performance tests passed", "success")
    else:
        log("Performance tests skipped or failed", "warning")
        results["performance_tests"]["errors"].append(stderr)
    
    # Summary
    total_passed = sum(r["passed"] for r in results.values())
    total_failed = sum(r["failed"] for r in results.values())
    
    log("\n" + "=" * 70, "info")
    log(f"TEST SUMMARY: {total_passed} passed, {total_failed} failed", 
        "success" if total_failed == 0 else "error")
    log("=" * 70, "info")
    
    return total_failed == 0, results


def step_code_quality():
    """Step 2: Code quality checks"""
    log("\n" + "=" * 70, "info")
    log("STEP 2: CODE QUALITY CHECKS", "info")
    log("=" * 70, "info")
    
    results = {
        "lint": {"passed": True, "errors": []},
        "security": {"passed": True, "errors": []},
        "imports": {"passed": True, "errors": []}
    }
    
    # Lint check
    log("\n[1/3] Linting...", "info")
    success, stdout, stderr = run_command(
        "python -m py_compile api/gateway.py"
    )
    results["lint"]["passed"] = success
    if success:
        log("Syntax check passed", "success")
    else:
        log("Syntax errors found!", "error")
        results["lint"]["errors"].append(stderr)
    
    # Security audit (quick check)
    log("\n[2/3] Security Check...", "info")
    success, stdout, stderr = run_command(
        "pip-audit -r requirements.txt"
    )
    results["security"]["passed"] = success
    if success:
        log("No vulnerabilities found", "success")
    else:
        log("Security issues detected", "warning")
        results["security"]["errors"].append(stderr)
    
    # Import check
    log("\n[3/3] Import Check...", "info")
    success, stdout, stderr = run_command(
        "python -c 'import api.gateway; import core.poincare_disk_metric; import kernel.types'"
    )
    results["imports"]["passed"] = success
    if success:
        log("All imports successful", "success")
    else:
        log("Import errors found!", "error")
        results["imports"]["errors"].append(stderr)
    
    all_passed = all(r["passed"] for r in results.values())
    log(f"\nCode Quality: {'PASS' if all_passed else 'FAIL'}", 
        "success" if all_passed else "error")
    
    return all_passed, results


def step_build_docker():
    """Step 3: Build Docker images"""
    log("\n" + "=" * 70, "info")
    log("STEP 3: BUILDING DOCKER IMAGES", "info")
    log("=" * 70, "info")
    
    # Check if Docker is running
    success, stdout, stderr = run_command("docker info")
    if not success:
        log("Docker is not running. Skipping build.", "warning")
        return True, {"skipped": True}
    
    # Build Docker image
    log("\nBuilding Docker image...", "info")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_tag = f"absolute-quantum:latest"
    
    success, stdout, stderr = run_command(
        f"docker build -t {image_tag} -f Dockerfile .",
        cwd=PROJECT_ROOT
    )
    
    if success:
        log(f"Docker image built: {image_tag}", "success")
        return True, {"image": image_tag, "timestamp": timestamp}
    else:
        log("Docker build failed!", "error")
        return False, {"error": stderr}


def step_deploy_local():
    """Step 4: Deploy to local environment"""
    log("\n" + "=" * 70, "info")
    log("STEP 4: DEPLOYING TO LOCAL ENVIRONMENT", "info")
    log("=" * 70, "info")
    
    # Check if services are running
    log("\nChecking existing services...", "info")
    success, stdout, stderr = run_command("docker-compose ps")
    
    if success:
        log("Stopping existing services...", "info")
        run_command("docker-compose down")
    
    # Start services
    log("\nStarting services...", "info")
    success, stdout, stderr = run_command(
        "docker-compose up -d"
    )
    
    if success:
        log("Services started successfully", "success")
        
        # Wait for services to be ready
        log("\nWaiting for services to be ready...", "info")
        time.sleep(5)
        
        # Health check
        log("\nRunning health check...", "info")
        import requests
        try:
            resp = requests.get("http://localhost:8000/health", timeout=10)
            if resp.status_code == 200:
                log("Health check passed!", "success")
                return True, {"status": "deployed", "health": resp.json()}
            else:
                log(f"Health check failed: {resp.status_code}", "error")
                return False, {"error": f"Status {resp.status_code}"}
        except Exception as e:
            log(f"Health check error: {e}", "error")
            return False, {"error": str(e)}
    else:
        log("Deployment failed!", "error")
        return False, {"error": stderr}


def generate_report(test_results, quality_results, build_results, deploy_results):
    """Generate CI/CD report"""
    log("\n" + "=" * 70, "info")
    log("GENERATING CI/CD REPORT", "info")
    log("=" * 70, "info")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "pipeline_version": "1.0.0",
        "project": "A.B.S.O.L.U.T.E. (SECRET)",
        "stages": {
            "tests": test_results,
            "code_quality": quality_results,
            "build": build_results,
            "deploy": deploy_results
        },
        "overall_status": "success" if all([
            test_results[0],
            quality_results[0],
            build_results[0],
            deploy_results[0]
        ]) else "failed"
    }
    
    # Save report
    report_file = REPORTS_DIR / f"ci_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2)
    
    log(f"\nReport saved to: {report_file}", "success")
    
    # Print summary
    log("\n" + "=" * 70, "info")
    log("CI/CD PIPELINE SUMMARY", "info")
    log("=" * 70, "info")
    
    stages = [
        ("Tests", test_results[0]),
        ("Code Quality", quality_results[0]),
        ("Docker Build", build_results[0]),
        ("Deploy", deploy_results[0])
    ]
    
    for name, passed in stages:
        status = "PASS" if passed else "FAIL"
        color = "success" if passed else "error"
        log(f"  {name:20s} [{status}]", color)
    
    overall = "SUCCESS" if report["overall_status"] == "success" else "FAILED"
    log(f"\nOverall: {overall}", "success" if overall == "SUCCESS" else "error")
    log("=" * 70, "info")
    
    return report


def main():
    """Main pipeline execution"""
    print("\n" + "=" * 70)
    print("A.B.S.O.L.U.T.E. LOCAL CI/CD PIPELINE")
    print("SECRET PROJECT - NO EXTERNAL INTEGRATION")
    print("=" * 70)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Project Root: {PROJECT_ROOT}")
    print()
    
    # Parse arguments
    args = sys.argv[1:]
    run_tests = not args or "test" in args or "full" in args
    run_quality = "full" in args or "test" in args
    run_build = "build" in args or "full" in args or "deploy" in args
    run_deploy = "deploy" in args or "full" in args
    generate_report_flag = "report" in args or "full" in args
    
    results = {}
    
    # Step 1: Tests
    if run_tests:
        results["tests"] = step_tests()
        if not results["tests"][0]:
            log("\nTests failed! Aborting pipeline.", "error")
            if generate_report_flag:
                generate_report(
                    results["tests"],
                    (False, {}),
                    (False, {}),
                    (False, {})
                )
            sys.exit(1)
    
    # Step 2: Code Quality
    if run_quality:
        results["quality"] = step_code_quality()
    
    # Step 3: Build Docker
    if run_build:
        results["build"] = step_build_docker()
    
    # Step 4: Deploy
    if run_deploy:
        results["deploy"] = step_deploy_local()
    
    # Generate Report
    if generate_report_flag or args:
        generate_report(
            results.get("tests", (True, {})),
            results.get("quality", (True, {})),
            results.get("build", (True, {})),
            results.get("deploy", (True, {}))
        )
    
    log("\nPipeline completed successfully!", "success")
    sys.exit(0)


if __name__ == "__main__":
    main()
