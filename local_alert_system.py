# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Local Alert System
SECRET PROJECT - 100% LOCAL MONITORING

Monitors system health and sends alerts via:
- Console output
- Log files
- Local file notifications
- Optional: Windows notifications

NO external services (no email, no Slack, no PagerDuty)
"""

import time
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import requests

# Project root
PROJECT_ROOT = Path(__file__).parent
ALERTS_DIR = PROJECT_ROOT / "alerts"
ALERTS_DIR.mkdir(exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(ALERTS_DIR / "alerts.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("LocalAlertSystem")


class AlertLevel:
    """Alert severity levels"""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertRule:
    """Monitoring rule with threshold"""

    def __init__(self, name: str, metric: str, threshold: float,
                 operator: str = ">", level: str = AlertLevel.WARNING):
        self.name = name
        self.metric = metric
        self.threshold = threshold
        self.operator = operator
        self.level = level
        self.triggered = False
        self.trigger_count = 0

    def check(self, value: float) -> bool:
        """Check if rule is violated"""
        if self.operator == ">" and value > self.threshold:
            return True
        elif self.operator == "<" and value < self.threshold:
            return True
        elif self.operator == ">=" and value >= self.threshold:
            return True
        elif self.operator == "<=" and value <= self.threshold:
            return True
        return False


class LocalAlertSystem:
    """Local monitoring and alerting system"""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.rules = []
        self.alert_history = []
        self.monitoring = False

        # Default rules
        self._setup_default_rules()

    def _setup_default_rules(self):
        """Setup default monitoring rules"""
        self.rules = [
            # Performance rules
            AlertRule(
                "high_response_time",
                "http_request_duration_seconds",
                threshold=5.0,
                operator=">",
                level=AlertLevel.WARNING
            ),
            AlertRule(
                "critical_response_time",
                "http_request_duration_seconds",
                threshold=10.0,
                operator=">",
                level=AlertLevel.CRITICAL
            ),

            # Error rate rules
            AlertRule(
                "high_error_rate",
                "errors_total",
                threshold=100,
                operator=">",
                level=AlertLevel.WARNING
            ),

            # System rules
            AlertRule(
                "high_memory_usage",
                "process_resident_memory_bytes",
                threshold=6_000_000_000,  # 6 GB
                operator=">",
                level=AlertLevel.CRITICAL
            ),

            # Rate limiting
            AlertRule(
                "rate_limit_violations",
                "rate_limit_violations_total",
                threshold=50,
                operator=">",
                level=AlertLevel.WARNING
            ),

            # Authentication
            AlertRule(
                "auth_failures",
                "auth_attempts_total{result='failure'}",
                threshold=20,
                operator=">",
                level=AlertLevel.WARNING
            ),
        ]

    def fetch_metrics(self) -> Dict[str, Any]:
        """Fetch metrics from Prometheus endpoint"""
        try:
            resp = requests.get(f"{self.base_url}/metrics", timeout=5)
            if resp.status_code == 200:
                return self._parse_prometheus_metrics(resp.text)
            else:
                logger.error(f"Failed to fetch metrics: {resp.status_code}")
                return {}
        except Exception as e:
            logger.error(f"Error fetching metrics: {e}")
            return {}

    def _parse_prometheus_metrics(self, text: str) -> Dict[str, float]:
        """Parse Prometheus text format to dict"""
        metrics = {}
        for line in text.split('\n'):
            if line.startswith('#') or not line.strip():
                continue

            parts = line.split()
            if len(parts) >= 2:
                metric_name = parts[0]
                try:
                    value = float(parts[1])
                    metrics[metric_name] = value
                except ValueError:
                    continue

        return metrics

    def check_health(self) -> Dict[str, Any]:
        """Check system health"""
        try:
            resp = requests.get(f"{self.base_url}/health", timeout=5)
            if resp.status_code == 200:
                return {"status": "healthy", "data": resp.json()}
            else:
                return {"status": "unhealthy", "status_code": resp.status_code}
        except Exception as e:
            return {"status": "unreachable", "error": str(e)}

    def evaluate_rules(self, metrics: Dict[str, float]) -> list:
        """Evaluate all alert rules"""
        triggered_alerts = []

        for rule in self.rules:
            # Find matching metric
            value = metrics.get(rule.metric)
            if value is not None:
                if rule.check(value):
                    rule.triggered = True
                    rule.trigger_count += 1

                    alert = {
                        "timestamp": datetime.now().isoformat(),
                        "rule": rule.name,
                        "metric": rule.metric,
                        "value": value,
                        "threshold": rule.threshold,
                        "operator": rule.operator,
                        "level": rule.level,
                        "trigger_count": rule.trigger_count
                    }

                    triggered_alerts.append(alert)
                    self.alert_history.append(alert)

                    # Send alert
                    self._send_alert(alert)

        return triggered_alerts

    def _send_alert(self, alert: Dict[str, Any]):
        """Send alert (local only)"""
        level = alert["level"]
        rule = alert["rule"]
        value = alert["value"]
        threshold = alert["threshold"]

        # Console output with colors
        if level == AlertLevel.CRITICAL:
            logger.critical(
                f"[CRITICAL ALERT] {rule}: {value} (threshold: {threshold})"
            )
        elif level == AlertLevel.WARNING:
            logger.warning(
                f"[WARNING] {rule}: {value} (threshold: {threshold})"
            )
        else:
            logger.info(
                f"[INFO] {rule}: {value} (threshold: {threshold})"
            )

        # Save to file
        self._save_alert_to_file(alert)

    def _save_alert_to_file(self, alert: Dict[str, Any]):
        """Save alert to JSON file"""
        alert_file = ALERTS_DIR / \
            f"alert_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(alert_file, 'w') as f:
            json.dump(alert, f, indent=2)

        logger.info(f"Alert saved to: {alert_file}")

    def generate_status_report(self) -> Dict[str, Any]:
        """Generate comprehensive status report"""
        metrics = self.fetch_metrics()
        health = self.check_health()

        # Count alerts by level
        alert_counts = {
            AlertLevel.INFO: 0,
            AlertLevel.WARNING: 0,
            AlertLevel.CRITICAL: 0
        }

        for alert in self.alert_history:
            alert_counts[alert["level"]] = alert_counts.get(
                alert["level"], 0) + 1

        report = {
            "timestamp": datetime.now().isoformat(),
            "health": health,
            "metrics_count": len(metrics),
            "alerts": {
                "total": len(self.alert_history),
                "by_level": alert_counts,
                "recent": self.alert_history[-10:] if self.alert_history else []
            },
            "rules": {
                "total": len(self.rules),
                "triggered": sum(1 for r in self.rules if r.triggered)
            }
        }

        return report

    def start_monitoring(self, interval_seconds: int = 60):
        """Start continuous monitoring"""
        logger.info(f"Starting monitoring (interval: {interval_seconds}s)")
        self.monitoring = True

        try:
            while self.monitoring:
                # Fetch metrics
                metrics = self.fetch_metrics()

                # Check health
                health = self.check_health()

                if health["status"] != "healthy":
                    logger.warning(f"Health check failed: {health}")

                # Evaluate rules
                alerts = self.evaluate_rules(metrics)

                if alerts:
                    logger.info(f"Triggered {len(alerts)} alert(s)")

                # Wait for next check
                time.sleep(interval_seconds)

        except KeyboardInterrupt:
            logger.info("Monitoring stopped by user")
            self.monitoring = False

    def stop_monitoring(self):
        """Stop monitoring"""
        self.monitoring = False
        logger.info("Monitoring stopped")


def main():
    """Main monitoring loop"""
    print("\n" + "="*70)
    print("A.B.S.O.L.U.T.E. LOCAL ALERT SYSTEM")
    print("SECRET PROJECT - 100% LOCAL MONITORING")
    print("="*70)

    # Create alert system
    alert_system = LocalAlertSystem()

    # Initial health check
    print("\n[1/3] Running health check...")
    health = alert_system.check_health()
    print(f"Health: {health['status']}")

    # Fetch metrics
    print("\n[2/3] Fetching metrics...")
    metrics = alert_system.fetch_metrics()
    print(f"Metrics collected: {len(metrics)}")

    # Evaluate rules
    print("\n[3/3] Evaluating alert rules...")
    alerts = alert_system.evaluate_rules(metrics)

    if alerts:
        print(f"\n[WARNING] {len(alerts)} alert(s) triggered:")
        for alert in alerts:
            print(
                f"  - {alert['rule']}: {alert['value']} (threshold: {alert['threshold']})")
    else:
        print("\n[OK] All rules passed - No alerts")

    # Generate report
    print("\n" + "="*70)
    print("STATUS REPORT")
    print("="*70)

    report = alert_system.generate_status_report()
    print(f"Health: {report['health']['status']}")
    print(f"Metrics: {report['metrics_count']}")
    print(f"Total Alerts: {report['alerts']['total']}")
    print(
        f"Rules Triggered: {report['rules']['triggered']}/{report['rules']['total']}")

    # Save report
    report_file = ALERTS_DIR / \
        f"status_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nReport saved to: {report_file}")
    print("\n" + "="*70)

    # Ask if user wants continuous monitoring
    print("\nOptions:")
    print("  1. Run continuous monitoring (Ctrl+C to stop)")
    print("  2. Exit")

    choice = input("\nYour choice (1/2): ").strip()

    if choice == "1":
        interval = int(
            input("Check interval in seconds (default 60): ").strip() or "60")
        alert_system.start_monitoring(interval)
    else:
        print("\nMonitoring complete!")


if __name__ == "__main__":
    main()
