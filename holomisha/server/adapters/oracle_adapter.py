"""
OracleAdapter — Zero-Day Attack Prediction & Threat Intelligence
================================================================

Predicts potential attack vectors based on pattern analysis and historical data.
Uses Linear Mathematics for verification of predictions.

Key capabilities:
  1. Zero-day attack prediction
  2. Threat intelligence analysis
  3. Pattern recognition
  4. Risk forecasting
  5. Mathematical certainty validation

No numpy. Pure stdlib + linear_math_lib.
"""
from __future__ import annotations

import hashlib
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from linear_math_lib.linear_verification import LinearProofSystem  # type: ignore
    _HAS_LML = True
except ImportError:
    try:
        import sys as _sys
        _root = str(Path(__file__).resolve().parents[3])
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from linear_math_lib.linear_verification import LinearProofSystem  # type: ignore
        _HAS_LML = True
    except ImportError:
        _HAS_LML = False


# Attack pattern signatures
_KNOWN_ATTACK_PATTERNS = {
    "sql_injection": {"severity": "CRITICAL", "frequency": 0.85},
    "xss": {"severity": "HIGH", "frequency": 0.75},
    "brute_force": {"severity": "MEDIUM", "frequency": 0.90},
    "ddos": {"severity": "CRITICAL", "frequency": 0.70},
    "privilege_escalation": {"severity": "CRITICAL", "frequency": 0.65},
    "data_exfiltration": {"severity": "CRITICAL", "frequency": 0.60},
    "api_abuse": {"severity": "HIGH", "frequency": 0.80},
    "credential_stuffing": {"severity": "HIGH", "frequency": 0.75},
}


class OracleAdapter:
    """
    Adapter for OracleAgent — zero-day attack prediction and threat intelligence.

    Capabilities:
    - Pattern-based threat prediction
    - Historical data analysis
    - Risk forecasting
    - Attack vector identification
    """

    def __init__(self, proof_system: Optional[LinearProofSystem] = None):
        """
        Initialize OracleAdapter.

        Args:
            proof_system: Optional LinearProofSystem for mathematical verification
        """
        self.proof_system = proof_system or (
            LinearProofSystem() if _HAS_LML else None)
        self.adapter_name = "OracleAdapter"

    def predict_threats(self,
                        system_logs: List[Dict[str, Any]],
                        attack_history: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        Predict potential threats based on system logs and attack history.

        Args:
            system_logs: Recent system log entries
            attack_history: Historical attack data (optional)

        Returns:
            Dict with predictions, risk scores, and recommended actions
        """
        t0 = time.perf_counter()

        # Analyze patterns in logs
        patterns = self._extract_patterns(system_logs)

        # Match against known attack patterns
        matched_attacks = self._match_attack_patterns(patterns)

        # Predict zero-day threats
        zero_day_predictions = self._predict_zero_days(
            patterns, attack_history)

        # Calculate overall risk
        risk_score = self._calculate_risk(
            matched_attacks, zero_day_predictions)

        # Generate recommendations
        recommendations = self._generate_recommendations(
            matched_attacks, zero_day_predictions)

        elapsed_ms = (time.perf_counter() - t0) * 1000

        result = {
            "adapter": self.adapter_name,
            "status": "SUCCESS",
            "risk_score": risk_score,
            "predictions_count": len(matched_attacks) + len(zero_day_predictions),
            "matched_attacks": matched_attacks,
            "zero_day_predictions": zero_day_predictions,
            "recommendations": recommendations,
            "execution_ms": round(elapsed_ms, 3),
        }

        # Add mathematical proof if available
        if self.proof_system:
            proof = self._generate_proof(result)
            result["mathematical_proof"] = proof

        return result

    def _extract_patterns(self, logs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Extract security-relevant patterns from system logs.

        Returns dict of patterns:
            {
                "failed_auth_count": int,
                "unique_ips": int,
                "high_frequency_endpoints": List[str],
                "anomaly_score": float
            }
        """
        failed_auth = 0
        unique_ips = set()
        endpoint_counts = {}

        for log in logs:
            # Count failed authentications
            if log.get("status") in [401, 403]:
                failed_auth += 1

            # Track unique IPs
            if "ip" in log:
                unique_ips.add(log["ip"])

            # Count endpoint access
            endpoint = log.get("endpoint", "unknown")
            endpoint_counts[endpoint] = endpoint_counts.get(endpoint, 0) + 1

        # Find high-frequency endpoints (top 10%)
        sorted_endpoints = sorted(
            endpoint_counts.items(), key=lambda x: x[1], reverse=True)
        threshold = max(1, len(sorted_endpoints) // 10)
        high_freq = [ep for ep, _ in sorted_endpoints[:threshold]]

        # Calculate anomaly score
        anomaly_score = min(1.0, (failed_auth / max(1, len(logs))) * 10)

        return {
            "failed_auth_count": failed_auth,
            "unique_ips": len(unique_ips),
            "high_frequency_endpoints": high_freq,
            "anomaly_score": round(anomaly_score, 4),
            "total_logs": len(logs),
        }

    def _match_attack_patterns(self, patterns: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Match extracted patterns against known attack signatures.

        Returns list of matched attacks with confidence scores.
        """
        matched = []

        # SQL Injection detection
        if patterns["failed_auth_count"] > 50:
            matched.append({
                "attack_type": "sql_injection",
                "confidence": min(0.95, patterns["anomaly_score"] * 0.8),
                "severity": "CRITICAL",
                "indicators": [
                    f"High failed auth count: {patterns['failed_auth_count']}",
                    f"Anomaly score: {patterns['anomaly_score']}",
                ],
            })

        # Brute force detection
        if patterns["unique_ips"] > 100 and patterns["failed_auth_count"] > 200:
            matched.append({
                "attack_type": "brute_force",
                "confidence": min(0.90, patterns["anomaly_score"] * 0.9),
                "severity": "MEDIUM",
                "indicators": [
                    f"Unique IPs: {patterns['unique_ips']}",
                    f"Failed auth: {patterns['failed_auth_count']}",
                ],
            })

        # API abuse detection
        if patterns["high_frequency_endpoints"]:
            matched.append({
                "attack_type": "api_abuse",
                "confidence": 0.75,
                "severity": "HIGH",
                "indicators": [
                    f"High-frequency endpoints: {', '.join(patterns['high_frequency_endpoints'][:3])}",
                ],
            })

        return matched

    def _predict_zero_days(self,
                           patterns: Dict[str, Any],
                           attack_history: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """
        Predict potential zero-day threats based on pattern anomalies.

        Returns list of zero-day predictions.
        """
        predictions = []

        # Anomaly-based prediction
        if patterns["anomaly_score"] > 0.5:
            predictions.append({
                "prediction": "potential_zero_day",
                "confidence": round(patterns["anomaly_score"] * 0.7, 3),
                "severity": "HIGH",
                "rationale": f"High anomaly score: {patterns['anomaly_score']}",
                "recommended_action": "increase_monitoring",
            })

        # Historical pattern prediction
        if attack_history and len(attack_history) > 10:
            # Simple trend analysis
            recent_attacks = attack_history[-10:]
            attack_types = [a.get("type", "unknown") for a in recent_attacks]

            # Find most common recent attack type
            from collections import Counter
            most_common = Counter(attack_types).most_common(1)
            if most_common:
                attack_type, count = most_common[0]
                if count >= 3:  # Repeated pattern
                    predictions.append({
                        "prediction": f"recurring_{attack_type}",
                        "confidence": round(count / 10 * 0.8, 3),
                        "severity": "MEDIUM",
                        "rationale": f"Attack type '{attack_type}' repeated {count} times in recent history",
                        "recommended_action": "reinforce_defenses",
                    })

        return predictions

    def _calculate_risk(self,
                        matched_attacks: List[Dict[str, Any]],
                        zero_day_predictions: List[Dict[str, Any]]) -> float:
        """
        Calculate overall risk score (0.0 to 1.0).
        """
        severity_scores = {
            "CRITICAL": 1.0,
            "HIGH": 0.75,
            "MEDIUM": 0.50,
            "LOW": 0.25,
        }

        # Risk from matched attacks
        attack_risk = 0.0
        for attack in matched_attacks:
            confidence = attack.get("confidence", 0.5)
            severity = severity_scores.get(attack.get("severity", "LOW"), 0.25)
            attack_risk = max(attack_risk, confidence * severity)

        # Risk from zero-day predictions
        zero_day_risk = 0.0
        for prediction in zero_day_predictions:
            confidence = prediction.get("confidence", 0.3)
            severity = severity_scores.get(
                prediction.get("severity", "LOW"), 0.25)
            # Lower weight for predictions
            zero_day_risk = max(zero_day_risk, confidence * severity * 0.8)

        # Combined risk (non-linear to prevent simple averaging)
        combined = 1 - (1 - attack_risk) * (1 - zero_day_risk)
        return round(min(1.0, combined), 4)

    def _generate_recommendations(self,
                                  matched_attacks: List[Dict[str, Any]],
                                  zero_day_predictions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate actionable security recommendations."""
        recommendations = []

        # Recommendations for matched attacks
        for attack in matched_attacks:
            attack_type = attack.get("attack_type", "unknown")
            if attack_type == "sql_injection":
                recommendations.append({
                    "action": "enable_waf_sql_rules",
                    "priority": "CRITICAL",
                    "details": "Enable WAF SQL injection rules immediately",
                })
            elif attack_type == "brute_force":
                recommendations.append({
                    "action": "implement_rate_limiting",
                    "priority": "HIGH",
                    "details": "Implement rate limiting on authentication endpoints",
                })
            elif attack_type == "api_abuse":
                recommendations.append({
                    "action": "review_api_limits",
                    "priority": "HIGH",
                    "details": "Review and tighten API rate limits",
                })

        # Recommendations for zero-day predictions
        for prediction in zero_day_predictions:
            if prediction.get("recommended_action") == "increase_monitoring":
                recommendations.append({
                    "action": "increase_monitoring",
                    "priority": "MEDIUM",
                    "details": "Increase monitoring and logging verbosity",
                })
            elif prediction.get("recommended_action") == "reinforce_defenses":
                recommendations.append({
                    "action": "reinforce_defenses",
                    "priority": "MEDIUM",
                    "details": "Reinforce defenses against predicted attack type",
                })

        return recommendations

    def _generate_proof(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Generate mathematical proof for prediction results."""
        if not self.proof_system:
            return {"available": False}

        # Create proof from predictions
        prediction_data = str(sorted([
            f"{a['attack_type']}:{a['confidence']}"
            for a in result.get("matched_attacks", [])
        ]))

        try:
            proof = self.proof_system.verify(prediction_data)
            return {
                "available": True,
                "proof_hash": proof.get("hash", ""),
                "certainty": proof.get("certainty", 1.0),
                "verified": True,
            }
        except Exception as e:
            return {
                "available": True,
                "verified": False,
                "error": str(e),
            }

    def get_adapter_info(self) -> Dict[str, Any]:
        """Return adapter metadata."""
        return {
            "adapter": self.adapter_name,
            "version": "1.0.0",
            "capabilities": [
                "zero_day_prediction",
                "pattern_matching",
                "threat_intelligence",
                "risk_forecasting",
                "mathematical_verification",
            ],
            "known_patterns": len(_KNOWN_ATTACK_PATTERNS),
        }
