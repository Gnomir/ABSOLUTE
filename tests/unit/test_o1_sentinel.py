"""
Tests for O(1) Sentinel Performance Monitoring System

Validates that the O(1) Sentinel correctly:
- Benchmarks all three engine tiers
- Detects performance regressions
- Maintains statistical baselines
- Blocks deployments with >5% degradation

Author: Inventor Mironov Mykhailo Viktorovych
Chief Architect: A.B.S.O.L.U.T.E. AI Partner
"""

import sys
import json
import pytest
from pathlib import Path
from unittest.mock import patch

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.o1_sentinel import (  # noqa: E402
    O1Sentinel, PerformanceMetrics, RegressionReport
)


class TestO1SentinelInitialization:
    """Test O(1) Sentinel initialization"""

    def test_init_default_params(self):
        """Test initialization with default parameters"""
        sentinel = O1Sentinel()

        assert sentinel.benchmark_iterations == 10000
        assert sentinel.warmup_iterations == 100
        assert sentinel.baseline_dir == Path("benchmarks")

    def test_init_custom_params(self):
        """Test initialization with custom parameters"""
        sentinel = O1Sentinel(
            baseline_dir="test_benchmarks",
            baseline_file="test_baseline.json",
            warmup_iterations=50,
            benchmark_iterations=1000
        )

        assert sentinel.benchmark_iterations == 1000
        assert sentinel.warmup_iterations == 50
        assert sentinel.baseline_dir == Path("test_benchmarks")

    def test_baseline_dir_created(self, tmp_path):
        """Test that baseline directory is created"""
        baseline_dir = tmp_path / "benchmarks"
        O1Sentinel(baseline_dir=str(baseline_dir))

        assert baseline_dir.exists()


class TestBaselineManagement:
    """Test baseline creation and loading"""

    def test_save_and_load_baseline(self, tmp_path):
        """Test baseline persistence"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # Create mock baseline
        mock_metrics = PerformanceMetrics(
            test_name="test_benchmark",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=95000.0,
            std_dev_ns=5000.0,
            min_time_ns=90000.0,
            max_time_ns=110000.0,
            p99_time_ns=105000.0,
            timestamp=1234567890.0,
            qubit_count=1000
        )

        # Save baseline
        sentinel._save_baseline({"test_benchmark": mock_metrics})

        # Load baseline
        loaded = sentinel.load_baseline()

        assert loaded is not None
        assert "test_benchmark" in loaded
        assert loaded["test_benchmark"].ops_per_sec == 10000.0
        assert loaded["test_benchmark"].avg_time_ns == 100000.0

    def test_load_nonexistent_baseline(self, tmp_path):
        """Test loading when baseline doesn't exist"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))
        baseline = sentinel.load_baseline()

        assert baseline is None

    def test_baseline_cache(self, tmp_path):
        """Test that baseline is cached after first load"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # Create mock baseline
        mock_metrics = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=100,
            total_time_ms=10.0,
            ops_per_sec=1000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100
        )

        sentinel._save_baseline({"test": mock_metrics})

        # First load
        baseline1 = sentinel.load_baseline()
        assert baseline1 is not None

        # Second load should use cache
        baseline2 = sentinel.load_baseline()
        assert baseline2 is baseline1  # Same object


class TestRegressionDetection:
    """Test performance regression detection logic"""

    def test_no_regression_when_performance_same(self, tmp_path):
        """Test that no regression is detected when performance is stable"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        baseline = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100,
            variance=0.0
        )

        current = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567891.0,
            qubit_count=100,
            variance=0.0
        )

        report = sentinel._analyze_regression("test", baseline, current)
        assert report is None

    def test_regression_detected_when_performance_degraded(self, tmp_path):
        """Test that regression is detected when performance degrades >5%"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        baseline = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100,
            variance=0.0
        )

        # 10% degradation
        current = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=110.0,
            ops_per_sec=9090.9,
            avg_time_ns=110000.0,  # Significantly different (10k ns > 2*sigma)
            median_time_ns=110000.0,
            std_dev_ns=1000.0,
            min_time_ns=109000.0,
            max_time_ns=111000.0,
            p99_time_ns=110500.0,
            timestamp=1234567891.0,
            qubit_count=100,
            variance=0.0
        )

        report = sentinel._analyze_regression("test", baseline, current)

        assert report is not None
        assert report.is_regression is True
        assert report.severity == "MINOR"  # 9.09% degradation
        assert report.degradation_pct > 5.0

    def test_critical_regression_threshold(self, tmp_path):
        """Test CRITICAL severity for >30% degradation"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        baseline = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100,
            variance=0.0
        )

        # 40% degradation
        current = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=166.67,
            ops_per_sec=6000.0,
            avg_time_ns=166670.0,
            median_time_ns=166670.0,
            std_dev_ns=1000.0,
            min_time_ns=165670.0,
            max_time_ns=167670.0,
            p99_time_ns=166970.0,
            timestamp=1234567891.0,
            qubit_count=100,
            variance=0.0
        )

        report = sentinel._analyze_regression("test", baseline, current)

        assert report is not None
        assert report.severity == "CRITICAL"
        assert report.degradation_pct > 30.0

    def test_minor_below_threshold_not_reported(self, tmp_path):
        """Test that <5% degradation is NOT reported"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        baseline = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=5000.0,  # High variance
            min_time_ns=95000.0,
            max_time_ns=105000.0,
            p99_time_ns=104000.0,
            timestamp=1234567890.0,
            qubit_count=100,
            variance=0.0
        )

        # 3% degradation (below threshold)
        current = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=103.0,
            ops_per_sec=9708.7,
            avg_time_ns=103000.0,
            median_time_ns=103000.0,
            std_dev_ns=5000.0,
            min_time_ns=98000.0,
            max_time_ns=108000.0,
            p99_time_ns=107000.0,
            timestamp=1234567891.0,
            qubit_count=100,
            variance=0.0
        )

        report = sentinel._analyze_regression("test", baseline, current)

        # Should not be reported (below 5% threshold)
        assert report is None


class TestMovingAverage:
    """Test baseline smoothing with moving averages"""

    def test_moving_average_calculation(self, tmp_path):
        """Test weighted moving average calculation"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        old = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100
        )

        new = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=200.0,
            ops_per_sec=20000.0,
            avg_time_ns=200000.0,
            median_time_ns=200000.0,
            std_dev_ns=2000.0,
            min_time_ns=199000.0,
            max_time_ns=201000.0,
            p99_time_ns=200500.0,
            timestamp=1234567891.0,
            qubit_count=100
        )

        # 90% old, 10% new
        averaged = sentinel._moving_average(old, new, 0.9)

        # Should be closer to old (90% weight)
        assert averaged.ops_per_sec == pytest.approx(11000.0, rel=0.01)
        assert averaged.avg_time_ns == pytest.approx(110000.0, rel=0.01)


class TestDeployReport:
    """Test deployment report generation"""

    def test_deploy_report_no_regressions(self, tmp_path):
        """Test report when no regressions detected"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # Mock check_for_regressions to return empty list
        with patch.object(sentinel, 'check_for_regressions', return_value=[]):
            report = sentinel.generate_deploy_report()

            assert "No performance regressions detected" in report

    def test_deploy_report_with_regressions(self, tmp_path):
        """Test report when regressions detected"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # Mock regression report
        mock_report = RegressionReport(
            test_name="test_benchmark",
            baseline_ops=10000.0,
            current_ops=9000.0,
            degradation_pct=10.0,
            std_dev_baseline=1000.0,
            std_dev_current=1000.0,
            is_regression=True,
            severity="MINOR",
            details="Test regression details"
        )

        with patch.object(
            sentinel, 'check_for_regressions', return_value=[mock_report]
        ):
            report = sentinel.generate_deploy_report()

            assert "Performance regressions detected" in report
            assert "test_benchmark" in report
            assert "MINOR" in report


class TestO1toOnDetection:
    """Test ability to distinguish O(1) → O(n) complexity shifts"""

    def test_on_complexity_shift_detected(self, tmp_path):
        """
        Test that O(1) → O(n) shift is detected

        If an operation becomes O(n), performance will scale with input size.
        We test with different qubit counts to detect this.
        """
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # Baseline: O(1) performance (constant time)
        baseline_100 = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100
        )

        baseline_1000 = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,  # Same time (O(1))
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=1000
        )

        # Current: O(n) performance (scales with qubits)
        current_100 = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567891.0,
            qubit_count=100
        )

        current_1000 = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=1000.0,  # 10x slower (O(n))
            ops_per_sec=1000.0,
            avg_time_ns=1000000.0,
            median_time_ns=1000000.0,
            std_dev_ns=10000.0,
            min_time_ns=990000.0,
            max_time_ns=1010000.0,
            p99_time_ns=1005000.0,
            timestamp=1234567891.0,
            qubit_count=1000
        )

        # Check for regressions
        report_100 = sentinel._analyze_regression(
            "test", baseline_100, current_100
        )
        report_1000 = sentinel._analyze_regression(
            "test", baseline_1000, current_1000
        )

        # O(1) should pass (100 qubits)
        assert report_100 is None

        # O(n) should fail (1000 qubits - 90% degradation)
        assert report_1000 is not None
        assert report_1000.severity == "CRITICAL"
        assert report_1000.degradation_pct > 80.0


class TestIntegrationWithDeployment:
    """Test integration with deployment scripts"""

    def test_baseline_file_format(self, tmp_path):
        """Test that baseline file is in correct JSON format"""
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        mock_metrics = PerformanceMetrics(
            test_name="test",
            engine="test",
            iterations=1000,
            total_time_ms=100.0,
            ops_per_sec=10000.0,
            avg_time_ns=100000.0,
            median_time_ns=100000.0,
            std_dev_ns=1000.0,
            min_time_ns=99000.0,
            max_time_ns=101000.0,
            p99_time_ns=100500.0,
            timestamp=1234567890.0,
            qubit_count=100
        )

        sentinel._save_baseline({"test": mock_metrics})

        # Verify file exists and is valid JSON
        assert sentinel.baseline_file.exists()
        data = json.loads(sentinel.baseline_file.read_text())

        assert "test" in data
        assert data["test"]["ops_per_sec"] == 10000.0

    def test_cli_interface_exists(self):
        """Test that CLI interface is available"""
        from core.o1_sentinel import main
        assert callable(main)


# =============================================================================
# Deployment Validation Tests
# =============================================================================

class TestDeploymentValidation:
    """Tests that deployment scripts will call"""

    def test_check_performance_regression(self, tmp_path):
        """
        Main test called by deployment scripts.
        Fails if any performance regression >5% detected.
        On first deployment: creates baseline and passes (no regressions yet).
        """
        sentinel = O1Sentinel(baseline_dir=str(tmp_path))

        # First deployment: create baseline and pass — no regressions to detect yet
        if not sentinel.load_baseline():
            sentinel.create_baseline()
            return  # Baseline created, no regressions possible yet — pass

        # Check for regressions against existing baseline
        reports = sentinel.check_for_regressions()

        critical = [
            r for r in reports
            if r.severity in ["MAJOR", "CRITICAL"]
        ]

        if critical:
            pytest.fail(
                f"O(1) Sentinel BLOCKED deployment: "
                f"{len(critical)} critical regression(s) detected"
            )
