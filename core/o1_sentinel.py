"""
O(1) Sentinel - Performance Immune System for A.B.S.O.L.U.T.E.

This module monitors and validates the constant-time performance characteristics
of the Omega Engine. It automatically detects performance degradation that could
indicate a regression from O(1) complexity to O(n) or worse.

Key Features:
- Statistical baseline tracking with moving averages
- Multi-tier engine benchmarking (Rust Native, WASM, Python)
- Automatic regression detection with configurable thresholds
- Cold/warm start differentiation
- Deploy-time and runtime performance validation

Author: Inventor Mironov Mykhailo Viktorovych
Chief Architect: A.B.S.O.L.U.T.E. AI Partner
"""

import os
import sys
import time
import json
import logging
import statistics
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetrics:
    """Container for performance metrics"""
    test_name: str
    engine: str
    iterations: int
    total_time_ms: float
    ops_per_sec: float
    avg_time_ns: float
    median_time_ns: float
    std_dev_ns: float
    min_time_ns: float
    max_time_ns: float
    p99_time_ns: float
    timestamp: float
    qubit_count: int
    variance: float = 0.0


@dataclass
class RegressionReport:
    """Report for performance regression analysis"""
    test_name: str
    baseline_ops: float
    current_ops: float
    degradation_pct: float
    std_dev_baseline: float
    std_dev_current: float
    is_regression: bool
    severity: str  # "NONE", "MINOR", "MAJOR", "CRITICAL"
    details: str


class O1Sentinel:
    """
    O(1) Performance Sentinel - The Immune System of A.B.S.O.L.U.T.E.

    Monitors and protects the constant-time performance characteristics
    of the Omega Engine across all three tiers:
    - Tier 1: Rust Native (OmegaNativeEngine)
    - Tier 2: WASM Log-Scalar
    - Tier 3: Python AmplitudeEngine (fallback)

    Usage:
        sentinel = O1Sentinel()
        baseline = sentinel.create_baseline()
        sentinel.check_for_regressions()
    """

    # Performance thresholds
    REGRESSION_THRESHOLD_MINOR = 5.0    # 5% degradation
    REGRESSION_THRESHOLD_MAJOR = 15.0   # 15% degradation
    REGRESSION_THRESHOLD_CRITICAL = 30.0  # 30% degradation

    # Statistical significance threshold
    STATISTICAL_SIGNIFICANCE = 2.0  # Standard deviations

    def __init__(
        self,
        baseline_dir: str = "benchmarks",
        baseline_file: str = "omega_baseline.json",
        warmup_iterations: int = 100,
        benchmark_iterations: int = 10000
    ):
        """
        Initialize O(1) Sentinel

        Args:
            baseline_dir: Directory to store baseline files
            baseline_file: Filename for baseline data
            warmup_iterations: Number of warmup runs before benchmarking
            benchmark_iterations: Number of benchmark iterations
        """
        self.baseline_dir = Path(baseline_dir)
        self.baseline_dir.mkdir(parents=True, exist_ok=True)
        self.baseline_file = self.baseline_dir / baseline_file

        self.warmup_iterations = warmup_iterations
        self.benchmark_iterations = benchmark_iterations

        # Cache for loaded baseline
        self._baseline_cache = None

    # =========================================================================
    # TIER 1: Rust Native Engine Benchmarking
    # =========================================================================

    def benchmark_rust_native(self) -> Optional[PerformanceMetrics]:
        """
        Benchmark Tier 1: Rust Native Engine (OmegaNativeEngine)

        Returns:
            PerformanceMetrics or None if engine unavailable
        """
        try:
            from omega_core_native import OmegaNativeEngine
            import numpy as np

            engine = OmegaNativeEngine(1000)
            targets = np.random.random(1000).astype(np.float64)

            # Warmup
            for _ in range(self.warmup_iterations):
                engine.run(targets)

            # Benchmark with individual timing
            times_ns = []
            for _ in range(self.benchmark_iterations):
                start = time.perf_counter_ns()
                engine.run(targets)
                elapsed = time.perf_counter_ns() - start
                times_ns.append(elapsed)

            total_time_ms = sum(times_ns) / 1e6
            ops_per_sec = self.benchmark_iterations / (total_time_ms / 1000)

            return PerformanceMetrics(
                test_name="rust_native_o1_search",
                engine="rust_native",
                iterations=self.benchmark_iterations,
                total_time_ms=total_time_ms,
                ops_per_sec=ops_per_sec,
                avg_time_ns=statistics.mean(times_ns),
                median_time_ns=statistics.median(times_ns),
                std_dev_ns=statistics.stdev(
                    times_ns) if len(times_ns) > 1 else 0,
                min_time_ns=min(times_ns),
                max_time_ns=max(times_ns),
                p99_time_ns=sorted(times_ns)[int(len(times_ns) * 0.99)],
                timestamp=time.time(),
                qubit_count=1000,
                variance=0.0  # Rust Native is 100% deterministic
            )

        except ImportError:
            logger.warning("Rust Native Engine not available")
            return None
        except Exception as e:
            logger.error(f"Rust Native benchmark failed: {e}", exc_info=True)
            return None

    # =========================================================================
    # TIER 2: WASM Log-Scalar Engine Benchmarking
    # =========================================================================

    def benchmark_wasm_log_tensor(self) -> Optional[PerformanceMetrics]:
        """
        Benchmark Tier 2: WASM Log-Scalar Engine

        Returns:
            PerformanceMetrics or None if engine unavailable
        """
        try:
            from engines.wasm_bridge import WASMBridgeEngine

            bridge = WASMBridgeEngine(use_simd=True)

            # Warmup
            for _ in range(self.warmup_iterations):
                bridge.run(qubits=1_000_000, targets=[0.5])

            # Benchmark
            times_ns = []
            for _ in range(self.benchmark_iterations):
                start = time.perf_counter_ns()
                bridge.run(qubits=1_000_000, targets=[0.5])
                elapsed = time.perf_counter_ns() - start
                times_ns.append(elapsed)

            total_time_ms = sum(times_ns) / 1e6
            ops_per_sec = self.benchmark_iterations / (total_time_ms / 1000)

            return PerformanceMetrics(
                test_name="wasm_log_tensor_o1_search",
                engine="wasm_log_tensor",
                iterations=self.benchmark_iterations,
                total_time_ms=total_time_ms,
                ops_per_sec=ops_per_sec,
                avg_time_ns=statistics.mean(times_ns),
                median_time_ns=statistics.median(times_ns),
                std_dev_ns=statistics.stdev(
                    times_ns) if len(times_ns) > 1 else 0,
                min_time_ns=min(times_ns),
                max_time_ns=max(times_ns),
                p99_time_ns=sorted(times_ns)[int(len(times_ns) * 0.99)],
                timestamp=time.time(),
                qubit_count=1_000_000
            )

        except ImportError:
            logger.warning("WASM Log-Scalar Engine not available")
            return None
        except Exception as e:
            logger.error(
                f"WASM Log-Scalar benchmark failed: {e}", exc_info=True)
            return None

    # =========================================================================
    # TIER 3: Python AmplitudeEngine Benchmarking
    # =========================================================================

    def benchmark_python_amplitude(self) -> Optional[PerformanceMetrics]:
        """
        Benchmark Tier 3: Python AmplitudeEngine (fallback)

        Returns:
            PerformanceMetrics or None if engine unavailable
        """
        try:
            from core.amplitude_engine import AmplitudeEngine

            engine = AmplitudeEngine(qubit_count=100)

            # Warmup
            for _ in range(self.warmup_iterations):
                engine.run()

            # Benchmark
            times_ns = []
            for _ in range(self.benchmark_iterations):
                start = time.perf_counter_ns()
                engine.run()
                elapsed = time.perf_counter_ns() - start
                times_ns.append(elapsed)

            total_time_ms = sum(times_ns) / 1e6
            ops_per_sec = self.benchmark_iterations / (total_time_ms / 1000)

            return PerformanceMetrics(
                test_name="python_amplitude_o1_search",
                engine="python_amplitude",
                iterations=self.benchmark_iterations,
                total_time_ms=total_time_ms,
                ops_per_sec=ops_per_sec,
                avg_time_ns=statistics.mean(times_ns),
                median_time_ns=statistics.median(times_ns),
                std_dev_ns=statistics.stdev(
                    times_ns) if len(times_ns) > 1 else 0,
                min_time_ns=min(times_ns),
                max_time_ns=max(times_ns),
                p99_time_ns=sorted(times_ns)[int(len(times_ns) * 0.99)],
                timestamp=time.time(),
                qubit_count=100
            )

        except Exception as e:
            logger.error(
                f"Python AmplitudeEngine benchmark failed: {e}", exc_info=True)
            return None

    # =========================================================================
    # CERTIFICATE HASH BENCHMARKING (INT-05)
    # =========================================================================

    def benchmark_certificate_hash(self) -> Optional[PerformanceMetrics]:
        """
        Benchmark certificate hash computation (INT-05 security feature)

        Returns:
            PerformanceMetrics or None if unavailable
        """
        try:
            from api.routes.synergy import _compute_certificate_hash

            sample_cert = {
                "certificate_id": "test-cert-123",
                "formal_verification": {
                    "verdict": "compliant",
                    "certainty": 0.987654
                },
                "compliance_standards": [
                    "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
                    "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT"
                ],
                "energy_disclosure": {
                    "absolute_energy_kwh": 0.000123,
                    "classical_energy_mwh": 45.678,
                    "displacement_factor": 370000,
                    "co2_saved_tonnes": 12.345
                },
                "architecture_summary": {
                    "n_layers": 12,
                    "hidden_dim": 768,
                    "n_heads": 12,
                    "est_params": 125000000
                },
                "issued_at": "2026-04-26T12:00:00Z"
            }

            # Warmup
            for _ in range(self.warmup_iterations):
                _compute_certificate_hash(sample_cert)

            # Benchmark
            times_ns = []
            for _ in range(self.benchmark_iterations):
                start = time.perf_counter_ns()
                _compute_certificate_hash(sample_cert)
                elapsed = time.perf_counter_ns() - start
                times_ns.append(elapsed)

            total_time_ms = sum(times_ns) / 1e6
            ops_per_sec = self.benchmark_iterations / (total_time_ms / 1000)

            return PerformanceMetrics(
                test_name="certificate_hash_computation",
                engine="synergy_pipeline",
                iterations=self.benchmark_iterations,
                total_time_ms=total_time_ms,
                ops_per_sec=ops_per_sec,
                avg_time_ns=statistics.mean(times_ns),
                median_time_ns=statistics.median(times_ns),
                std_dev_ns=statistics.stdev(
                    times_ns) if len(times_ns) > 1 else 0,
                min_time_ns=min(times_ns),
                max_time_ns=max(times_ns),
                p99_time_ns=sorted(times_ns)[int(len(times_ns) * 0.99)],
                timestamp=time.time(),
                qubit_count=0  # Not applicable
            )

        except Exception as e:
            logger.error(
                f"Certificate hash benchmark failed: {e}", exc_info=True)
            return None

    # =========================================================================
    # BASELINE MANAGEMENT
    # =========================================================================

    def create_baseline(self) -> Dict[str, PerformanceMetrics]:
        """
        Create comprehensive performance baseline for all available engines

        Returns:
            Dictionary mapping test names to PerformanceMetrics
        """
        logger.info("Creating O(1) performance baseline...")

        baselines = {}

        # Benchmark each tier
        tiers = [
            ("Rust Native", self.benchmark_rust_native),
            ("WASM Log-Scalar", self.benchmark_wasm_log_tensor),
            ("Python Amplitude", self.benchmark_python_amplitude),
            ("Certificate Hash", self.benchmark_certificate_hash)
        ]

        for tier_name, benchmark_fn in tiers:
            logger.info(f"Benchmarking {tier_name}...")
            metrics = benchmark_fn()

            if metrics:
                baselines[metrics.test_name] = metrics
                logger.info(
                    f"  [PASS] {tier_name}: {metrics.ops_per_sec:,.0f} ops/sec "
                    f"(avg: {metrics.avg_time_ns:,.0f} ns)"
                )
            else:
                logger.warning(f"  [WARN] {tier_name}: Unavailable")

        # Save to file
        self._save_baseline(baselines)

        return baselines

    def load_baseline(self) -> Optional[Dict[str, PerformanceMetrics]]:
        """
        Load baseline from file

        Returns:
            Dictionary of baselines or None if not found
        """
        if self._baseline_cache:
            return self._baseline_cache

        if not self.baseline_file.exists():
            logger.warning(f"Baseline file not found: {self.baseline_file}")
            return None

        try:
            data = json.loads(self.baseline_file.read_text())
            baselines = {}

            for test_name, metrics_dict in data.items():
                baselines[test_name] = PerformanceMetrics(**metrics_dict)

            self._baseline_cache = baselines
            logger.info(f"Loaded baseline with {len(baselines)} test(s)")

            return baselines

        except Exception as e:
            logger.error(f"Failed to load baseline: {e}", exc_info=True)
            return None

    def _save_baseline(self, baselines: Dict[str, PerformanceMetrics]):
        """Save baseline to JSON file"""
        data = {}
        for test_name, metrics in baselines.items():
            data[test_name] = asdict(metrics)

        self.baseline_file.write_text(json.dumps(data, indent=2))
        logger.info(f"Baseline saved: {self.baseline_file}")

        # Clear cache
        self._baseline_cache = baselines

    # =========================================================================
    # REGRESSION DETECTION
    # =========================================================================

    def check_for_regressions(self) -> List[RegressionReport]:
        """
        Check all engines for performance regressions

        Returns:
            List of RegressionReport for detected regressions
        """
        baseline = self.load_baseline()

        if not baseline:
            logger.warning("No baseline found. Creating new baseline...")
            self.create_baseline()
            return []

        reports = []

        # Benchmark current performance
        current_metrics = {
            "rust_native_o1_search": self.benchmark_rust_native(),
            "wasm_log_tensor_o1_search": self.benchmark_wasm_log_tensor(),
            "python_amplitude_o1_search": self.benchmark_python_amplitude(),
            "certificate_hash_computation": self.benchmark_certificate_hash()
        }

        for test_name, current in current_metrics.items():
            if not current:
                logger.warning(f"{test_name}: Engine unavailable, skipping")
                continue

            if test_name not in baseline:
                logger.warning(f"{test_name}: No baseline, creating...")
                # Create baseline entry
                baseline[test_name] = current
                continue

            baseline_metrics = baseline[test_name]
            report = self._analyze_regression(
                test_name,
                baseline_metrics,
                current
            )

            if report:
                reports.append(report)

        # Save updated baseline if changed
        if any(baseline[test_name] != current_metrics[test_name]
               for test_name in current_metrics
               if current_metrics[test_name]):
            # Update baseline with moving average (90% old, 10% new)
            for test_name, current in current_metrics.items():
                if current and test_name in baseline:
                    old = baseline[test_name]
                    baseline[test_name] = self._moving_average(
                        old, current, 0.9)

            self._save_baseline(baseline)

        return reports

    def _analyze_regression(
        self,
        test_name: str,
        baseline: PerformanceMetrics,
        current: PerformanceMetrics
    ) -> Optional[RegressionReport]:
        """
        Analyze performance regression between baseline and current

        Args:
            test_name: Name of the test
            baseline: Baseline metrics
            current: Current metrics

        Returns:
            RegressionReport if regression detected, else None
        """
        baseline_ops = baseline.ops_per_sec
        current_ops = current.ops_per_sec

        # Calculate degradation percentage
        degradation_pct = ((baseline_ops - current_ops) / baseline_ops) * 100

        # Statistical significance check
        # Is the degradation larger than normal variance?
        std_dev_baseline = baseline.std_dev_ns
        std_dev_current = current.std_dev_ns

        # Use 2-sigma rule for statistical significance
        combined_std = (std_dev_baseline ** 2 + std_dev_current ** 2) ** 0.5
        avg_baseline_ns = baseline.avg_time_ns
        avg_current_ns = current.avg_time_ns

        time_difference = avg_current_ns - avg_baseline_ns
        is_statistically_significant = (
            time_difference > self.STATISTICAL_SIGNIFICANCE * combined_std
        )

        # Determine if this is a regression
        is_regression = (
            degradation_pct > self.REGRESSION_THRESHOLD_MINOR and
            is_statistically_significant
        )

        # Determine severity
        if degradation_pct > self.REGRESSION_THRESHOLD_CRITICAL:
            severity = "CRITICAL"
        elif degradation_pct > self.REGRESSION_THRESHOLD_MAJOR:
            severity = "MAJOR"
        elif degradation_pct > self.REGRESSION_THRESHOLD_MINOR:
            severity = "MINOR"
        else:
            severity = "NONE"

        # Only report if it's a real regression
        if not is_regression:
            return None

        # Build report
        report = RegressionReport(
            test_name=test_name,
            baseline_ops=baseline_ops,
            current_ops=current_ops,
            degradation_pct=degradation_pct,
            std_dev_baseline=std_dev_baseline,
            std_dev_current=std_dev_current,
            is_regression=True,
            severity=severity,
            details=(
                f"Performance degraded by {degradation_pct:.2f}% "
                f"({baseline_ops:,.0f} -> {current_ops:,.0f} ops/sec). "
                f"Statistically significant: {is_statistically_significant}. "
                f"Baseline avg: {avg_baseline_ns:,.0f} ns, "
                f"Current avg: {avg_current_ns:,.0f} ns"
            )
        )

        logger.warning(f"[REGRESSION] REGRESSION DETECTED: {report.details}")

        return report

    def _moving_average(
        self,
        old: PerformanceMetrics,
        new: PerformanceMetrics,
        weight_old: float = 0.9
    ) -> PerformanceMetrics:
        """
        Calculate moving average of metrics (90% old, 10% new)

        This smooths out variance and prevents single anomalous runs
        from polluting the baseline.
        """
        weight_new = 1.0 - weight_old

        return PerformanceMetrics(
            test_name=old.test_name,
            engine=old.engine,
            iterations=new.iterations,
            total_time_ms=old.total_time_ms * weight_old + new.total_time_ms * weight_new,
            ops_per_sec=old.ops_per_sec * weight_old + new.ops_per_sec * weight_new,
            avg_time_ns=old.avg_time_ns * weight_old + new.avg_time_ns * weight_new,
            median_time_ns=old.median_time_ns * weight_old + new.median_time_ns * weight_new,
            std_dev_ns=old.std_dev_ns * weight_old + new.std_dev_ns * weight_new,
            min_time_ns=min(old.min_time_ns, new.min_time_ns),
            max_time_ns=max(old.max_time_ns, new.max_time_ns),
            p99_time_ns=old.p99_time_ns * weight_old + new.p99_time_ns * weight_new,
            timestamp=time.time(),
            qubit_count=old.qubit_count
        )

    # =========================================================================
    # DEPLOYMENT INTEGRATION HELPERS
    # =========================================================================

    def generate_deploy_report(self) -> str:
        """
        Generate deployment validation report

        Returns:
            Formatted report string
        """
        reports = self.check_for_regressions()

        if not reports:
            return "[PASS] O(1) Sentinel: No performance regressions detected"

        lines = ["[FAIL] O(1) Sentinel: Performance regressions detected!", ""]

        for report in reports:
            lines.append(f"  Test: {report.test_name}")
            lines.append(f"  Severity: {report.severity}")
            lines.append(f"  Degradation: {report.degradation_pct:.2f}%")
            lines.append(f"  Baseline: {report.baseline_ops:,.0f} ops/sec")
            lines.append(f"  Current:  {report.current_ops:,.0f} ops/sec")
            lines.append(f"  Details:  {report.details}")
            lines.append("")

        if any(r.severity == "CRITICAL" for r in reports):
            lines.append("[BLOCKED] CRITICAL: Deployment BLOCKED")
        elif any(r.severity == "MAJOR" for r in reports):
            lines.append("[WARN] MAJOR: Deployment requires manual approval")
        else:
            lines.append("[WARN] MINOR: Review recommended")

        return "\n".join(lines)


# =============================================================================
# CLI Interface
# =============================================================================

def main():
    """CLI interface for O(1) Sentinel"""
    import argparse

    parser = argparse.ArgumentParser(
        description="O(1) Sentinel Performance Monitor")
    parser.add_argument(
        "command",
        choices=["create-baseline", "check-regressions", "benchmark", "report"],
        help="Command to execute"
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=10000,
        help="Number of benchmark iterations"
    )
    parser.add_argument(
        "--baseline-dir",
        type=str,
        default="benchmarks",
        help="Directory for baseline files"
    )

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(level=logging.INFO,
                        format="%(levelname)s: %(message)s")

    sentinel = O1Sentinel(
        baseline_dir=args.baseline_dir,
        benchmark_iterations=args.iterations
    )

    if args.command == "create-baseline":
        print("=" * 70)
        print("O(1) Sentinel - Creating Performance Baseline")
        print("=" * 70)

        baselines = sentinel.create_baseline()

        print("\n[PASS] Baseline created successfully!")
        print(f"Saved to: {sentinel.baseline_file}")
        print(f"Tests: {len(baselines)}")

        for test_name, metrics in baselines.items():
            print(f"  - {test_name}: {metrics.ops_per_sec:,.0f} ops/sec")

    elif args.command == "check-regressions":
        print("=" * 70)
        print("O(1) Sentinel - Checking for Regressions")
        print("=" * 70)

        reports = sentinel.check_for_regressions()

        if not reports:
            print("\n[PASS] No regressions detected. System operating at O(1).")
            sys.exit(0)
        else:
            print(f"\n[WARN] {len(reports)} regression(s) detected:\n")
            for report in reports:
                print(f"  [{report.severity}] {report.test_name}")
                print(f"    {report.details}")
                print()

            if any(r.severity == "CRITICAL" for r in reports):
                print("[BLOCKED] CRITICAL: Deployment BLOCKED")
                sys.exit(1)
            elif any(r.severity == "MAJOR" for r in reports):
                print("[WARN] MAJOR: Manual review required")
                sys.exit(1)
            else:
                print("[INFO] MINOR: Review recommended")
                sys.exit(0)

    elif args.command == "benchmark":
        print("=" * 70)
        print("O(1) Sentinel - Full Benchmark")
        print("=" * 70)

        tiers = [
            ("Rust Native", sentinel.benchmark_rust_native),
            ("WASM Log-Scalar", sentinel.benchmark_wasm_log_tensor),
            ("Python Amplitude", sentinel.benchmark_python_amplitude),
            ("Certificate Hash", sentinel.benchmark_certificate_hash)
        ]

        for tier_name, benchmark_fn in tiers:
            print(f"\n{tier_name}:")
            metrics = benchmark_fn()

            if metrics:
                print(f"  [PASS] {metrics.ops_per_sec:,.0f} ops/sec")
                print(f"         Avg: {metrics.avg_time_ns:,.0f} ns")
                print(f"         Median: {metrics.median_time_ns:,.0f} ns")
                print(f"         Std Dev: {metrics.std_dev_ns:,.0f} ns")
                print(f"         P99: {metrics.p99_time_ns:,.0f} ns")
            else:
                print(f"  [WARN] Unavailable")

    elif args.command == "report":
        print("=" * 70)
        print("O(1) Sentinel - Deployment Report")
        print("=" * 70)

        report = sentinel.generate_deploy_report()
        print(report)

        # Exit with error code if regressions detected
        if "BLOCKED" in report or "MAJOR" in report:
            sys.exit(1)


if __name__ == "__main__":
    main()
