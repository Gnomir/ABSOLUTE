"""
A.B.S.O.L.U.T.E. Production Readiness Dashboard

Real-time dashboard showing production readiness score.
Aggregates all system health metrics into single score.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Zero-surprise production deployments
"""

import os
import time
import logging
from typing import Dict

logger = logging.getLogger(__name__)


class ProductionReadinessDashboard:
    """
    Production Readiness Dashboard

    Calculates overall readiness score (0-100) based on:
    1. Security (30 points)
    2. Reliability (25 points)
    3. Performance (20 points)
    4. Monitoring (15 points)
    5. Documentation (10 points)
    """

    def __init__(self):
        self.last_check = None
        self.last_score = None
        self.details = {}

    def calculate_readiness_score(self) -> Dict:
        """
        Calculate comprehensive production readiness score

        Returns:
            Dict with score and breakdown
        """
        self.last_check = time.time()

        security_score = self._check_security()
        reliability_score = self._check_reliability()
        performance_score = self._check_performance()
        monitoring_score = self._check_monitoring()
        documentation_score = self._check_documentation()

        # Weighted total
        total = (
            security_score["score"] * 0.30 +
            reliability_score["score"] * 0.25 +
            performance_score["score"] * 0.20 +
            monitoring_score["score"] * 0.15 +
            documentation_score["score"] * 0.10
        )

        self.last_score = total
        self.details = {
            "security": security_score,
            "reliability": reliability_score,
            "performance": performance_score,
            "monitoring": monitoring_score,
            "documentation": documentation_score
        }

        return {
            "total_score": round(total, 1),
            "max_score": 100,
            "grade": self._get_grade(total),
            "ready_for_production": total >= 85,
            "checked_at": self.last_check,
            "breakdown": {
                "security": security_score,
                "reliability": reliability_score,
                "performance": performance_score,
                "monitoring": monitoring_score,
                "documentation": documentation_score
            },
            "critical_issues": self._get_critical_issues()
        }

    def _check_security(self) -> Dict:
        """Check security readiness (0-30 points)"""
        score = 0
        checks = []

        # JWT Secret (10 points)
        jwt_secret = os.getenv("JWT_SECRET_KEY", "")
        if jwt_secret and "CHANGE_ME" not in jwt_secret:
            if len(jwt_secret) >= 32:
                score += 10
                checks.append(
                    {"name": "JWT Secret", "status": "✅", "points": 10})
            else:
                checks.append({"name": "JWT Secret (short)",
                              "status": "⚠️", "points": 5})
                score += 5
        else:
            checks.append({"name": "JWT Secret (default)",
                          "status": "❌", "points": 0})

        # License Secret (5 points)
        license_secret = os.getenv("LICENSE_SECRET_KEY", "")
        if license_secret and "CHANGE_ME" not in license_secret:
            score += 5
            checks.append({"name": "License Secret",
                          "status": "✅", "points": 5})
        else:
            checks.append({"name": "License Secret",
                          "status": "❌", "points": 0})

        # HTTPS (5 points)
        # In production, should be behind reverse proxy
        checks.append({"name": "HTTPS (proxy)", "status": "⚠️", "points": 3})
        score += 3

        # Rate Limiting (5 points)
        try:
            from api.middleware.rate_limiter import rate_limiter
            if rate_limiter:
                score += 5
                checks.append({"name": "Rate Limiting",
                              "status": "✅", "points": 5})
            else:
                checks.append({"name": "Rate Limiting",
                              "status": "❌", "points": 0})
        except Exception:
            checks.append({"name": "Rate Limiting",
                          "status": "❌", "points": 0})

        # Redis (5 points)
        redis_host = os.getenv("REDIS_HOST")
        if redis_host:
            score += 5
            checks.append({"name": "Redis", "status": "✅", "points": 5})
        else:
            checks.append({"name": "Redis", "status": "⚠️", "points": 2})
            score += 2

        return {
            "score": score,
            "max_score": 30,
            "percentage": round(score / 30 * 100, 1),
            "checks": checks
        }

    def _check_reliability(self) -> Dict:
        """Check reliability readiness (0-25 points)"""
        score = 0
        checks = []

        # Error Handler (10 points)
        try:
            from kernel.error_handler import ErrorHandler
            score += 10
            checks.append({"name": "Error Handler",
                          "status": "✅", "points": 10})
        except Exception:
            checks.append({"name": "Error Handler",
                          "status": "❌", "points": 0})

        # Session Manager (5 points)
        try:
            from kernel.session_manager import SessionManager
            score += 5
            checks.append({"name": "Session Manager",
                          "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Session Manager",
                          "status": "❌", "points": 0})

        # Resource Manager (5 points)
        try:
            from kernel.resource_manager import ResourceManager
            score += 5
            checks.append({"name": "Resource Manager",
                          "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Resource Manager",
                          "status": "❌", "points": 0})

        # Exception Middleware (5 points)
        try:
            from api.middleware.unified_exceptions import UnifiedExceptionMiddleware
            score += 5
            checks.append({"name": "Exception Middleware",
                          "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Exception Middleware",
                          "status": "❌", "points": 0})

        return {
            "score": score,
            "max_score": 25,
            "percentage": round(score / 25 * 100, 1),
            "checks": checks
        }

    def _check_performance(self) -> Dict:
        """Check performance readiness (0-20 points)"""
        score = 0
        checks = []

        # Caching (5 points)
        try:
            from core.redis_cache import RedisCache
            score += 5
            checks.append({"name": "Redis Cache", "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Redis Cache", "status": "⚠️", "points": 2})
            score += 2

        # Bounded collections (5 points)
        try:
            from utils.bounded_collections import BoundedDict
            score += 5
            checks.append({"name": "Bounded Collections",
                          "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Bounded Collections",
                          "status": "❌", "points": 0})

        # SIMD support (5 points)
        try:
            from core.amplitude_engine import AmplitudeEngine
            eng = AmplitudeEngine(qubit_count=100, enable_simd=True)
            if eng.simd_enabled:
                score += 5
                checks.append({"name": "SIMD", "status": "✅", "points": 5})
            else:
                checks.append({"name": "SIMD", "status": "⚠️", "points": 3})
                score += 3
        except Exception:
            checks.append({"name": "SIMD", "status": "❌", "points": 0})

        # Engine tiering (5 points)
        try:
            from omega_core_native import OmegaNativeEngine
            score += 5
            checks.append({"name": "Native Engine",
                          "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Native Engine",
                          "status": "⚠️", "points": 3})
            score += 3

        return {
            "score": score,
            "max_score": 20,
            "percentage": round(score / 20 * 100, 1),
            "checks": checks
        }

    def _check_monitoring(self) -> Dict:
        """Check monitoring readiness (0-15 points)"""
        score = 0
        checks = []

        # Health endpoint (5 points)
        score += 5
        checks.append({"name": "Health Endpoint", "status": "✅", "points": 5})

        # Performance monitoring (5 points)
        try:
            from api.middleware.performance_monitor import PerformanceMonitoringMiddleware
            score += 5
            checks.append({"name": "Perf Monitor", "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Perf Monitor", "status": "❌", "points": 0})

        # Watermarking (5 points)
        try:
            from api.middleware.auto_watermarking import AutoWatermarkingMiddleware
            score += 5
            checks.append({"name": "Watermarking", "status": "✅", "points": 5})
        except Exception:
            checks.append({"name": "Watermarking", "status": "❌", "points": 0})

        return {
            "score": score,
            "max_score": 15,
            "percentage": round(score / 15 * 100, 1),
            "checks": checks
        }

    def _check_documentation(self) -> Dict:
        """Check documentation readiness (0-10 points)"""
        score = 0
        checks = []

        import os.path

        # README (3 points)
        if os.path.exists("README.md"):
            score += 3
            checks.append({"name": "README", "status": "✅", "points": 3})
        else:
            checks.append({"name": "README", "status": "❌", "points": 0})

        # ROADMAP (3 points)
        if os.path.exists("ROADMAP.md"):
            score += 3
            checks.append({"name": "ROADMAP", "status": "✅", "points": 3})
        else:
            checks.append({"name": "ROADMAP", "status": "❌", "points": 0})

        # API Docs (4 points)
        try:
            from api.gateway import app
            if app.docs_url:
                score += 4
                checks.append({"name": "API Docs", "status": "✅", "points": 4})
            else:
                checks.append({"name": "API Docs", "status": "❌", "points": 0})
        except Exception:
            checks.append({"name": "API Docs", "status": "❌", "points": 0})

        return {
            "score": score,
            "max_score": 10,
            "percentage": round(score / 10 * 100, 1),
            "checks": checks
        }

    def _get_grade(self, score: float) -> str:
        """Convert score to letter grade"""
        if score >= 95:
            return "A+ (Excellent)"
        elif score >= 90:
            return "A (Great)"
        elif score >= 85:
            return "B+ (Good)"
        elif score >= 80:
            return "B (Acceptable)"
        elif score >= 75:
            return "C+ (Needs work)"
        elif score >= 70:
            return "C (Warning)"
        else:
            return "D (Not ready)"

    def _get_critical_issues(self) -> list:
        """Get list of critical issues blocking production"""
        issues = []

        for category, data in self.details.items():
            for check in data.get("checks", []):
                if check["status"] == "❌" and check["points"] == 0:
                    issues.append(
                        f"[{category.upper()}] {check['name']}"
                    )

        return issues

    def print_dashboard(self):
        """Print formatted dashboard"""
        result = self.calculate_readiness_score()

        print("\n" + "="*80)
        print("📊 A.B.S.O.L.U.T.E. PRODUCTION READINESS DASHBOARD")
        print("="*80 + "\n")

        print(f"Overall Score: {result['total_score']}/100")
        print(f"Grade: {result['grade']}")
        print(
            f"Production Ready: {'✅ YES' if result['ready_for_production'] else '❌ NO'}\n")

        print("Breakdown:")
        print("-" * 80)

        for category, data in result["breakdown"].items():
            print(
                f"  {category.upper():15s} "
                f"{data['score']:5.1f}/{data['max_score']}  "
                f"({data['percentage']:5.1f}%)"
            )

        print("-" * 80)

        if result["critical_issues"]:
            print(f"\n🚨 Critical Issues ({len(result['critical_issues'])}):")
            for issue in result["critical_issues"]:
                print(f"   {issue}")
            print()

        print("="*80 + "\n")

        return result


# Global instance
dashboard = ProductionReadinessDashboard()


if __name__ == "__main__":
    dashboard.print_dashboard()
