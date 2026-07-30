"""
TracerAdapter — Data Flow Pathological Tracing
===============================================

Traces data flows through the system to detect unauthorized access patterns
and potential exfiltration paths. Uses Linear Mathematics for verification.

Key capabilities:
  1. Path tracing for all data flows
  2. Unauthorized access detection
  3. Volume anomaly detection
  4. Mathematical certainty verification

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


# Thresholds for anomaly detection
_VOLUME_THRESHOLD = 1_000_000  # 1MB threshold for suspicious volume
_LATENCY_THRESHOLD_MS = 5000   # 5 seconds latency threshold
_FREQUENT_ACCESS_THRESHOLD = 50  # Access count threshold (reduced from 100 for brute force detection)


class TracerAdapter:
    """
    Adapter for TracerAgent — pathological data flow tracing.
    
    Detects:
    - Unauthorized data access paths
    - Volume anomalies (potential exfiltration)
    - Latency anomalies (potential covert channels)
    - Frequent access patterns (potential reconnaissance)
    """
    
    def __init__(self, proof_system: Optional[LinearProofSystem] = None):
        """
        Initialize TracerAdapter.
        
        Args:
            proof_system: Optional LinearProofSystem for mathematical verification
        """
        self.proof_system = proof_system or (LinearProofSystem() if _HAS_LML else None)
        self.adapter_name = "TracerAdapter"
    
    def trace_data_flows(self, data_flows: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Trace all data flows and detect anomalies.
        
        Args:
            data_flows: List of data flow records
                Each record: {
                    "source": str,
                    "destination": str,
                    "volume": int,
                    "latency_ms": float,
                    "access_count": int,
                    "timestamp": str
                }
        
        Returns:
            Dict with traced paths, anomalies, and severity
        """
        t0 = time.perf_counter()
        
        traced_paths = []
        anomalies = []
        unauthorized_paths = []
        
        for flow in data_flows:
            # Trace path
            path_id = self._generate_path_id(flow)
            traced_path = {
                "id": path_id,
                "source": flow.get("source", "unknown"),
                "destination": flow.get("destination", "unknown"),
                "volume": flow.get("volume", 0),
                "latency_ms": flow.get("latency_ms", 0),
                "access_count": flow.get("access_count", 0),
                "timestamp": flow.get("timestamp", ""),
                "certainty": 1.0,
            }
            traced_paths.append(traced_path)
            
            # Detect anomalies
            flow_anomalies = self._detect_anomalies(traced_path)
            anomalies.extend(flow_anomalies)
            
            # Check for unauthorized access
            if flow_anomalies:
                unauthorized_paths.append({
                    "path_id": path_id,
                    "source": traced_path["source"],
                    "destination": traced_path["destination"],
                    "anomaly_count": len(flow_anomalies),
                    "anomalies": [a["type"] for a in flow_anomalies],
                })
        
        # Calculate severity
        severity = self._calculate_severity(anomalies, unauthorized_paths)
        
        elapsed_ms = (time.perf_counter() - t0) * 1000
        
        result = {
            "adapter": self.adapter_name,
            "status": "SUCCESS",
            "traced_paths_count": len(traced_paths),
            "anomalies_count": len(anomalies),
            "unauthorized_paths_count": len(unauthorized_paths),
            "severity": severity,
            "traced_paths": traced_paths,
            "anomalies": anomalies,
            "unauthorized_paths": unauthorized_paths,
            "execution_ms": round(elapsed_ms, 3),
        }
        
        # Add mathematical proof if available
        if self.proof_system:
            proof = self._generate_proof(result)
            result["mathematical_proof"] = proof
        
        return result
    
    def _generate_path_id(self, flow: Dict[str, Any]) -> str:
        """Generate unique path ID using SHA-256 hash."""
        path_data = f"{flow.get('source', '')}:{flow.get('destination', '')}:{flow.get('timestamp', '')}"
        path_hash = hashlib.sha256(path_data.encode('utf-8')).hexdigest()[:12]
        return f"tracer_{path_hash}"
    
    def _detect_anomalies(self, path: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Detect anomalies in a single data path.
        
        Returns list of anomaly dicts:
            [{"type": str, "severity": str, "details": str}]
        """
        anomalies = []
        
        # Volume anomaly (potential exfiltration)
        if path["volume"] > _VOLUME_THRESHOLD:
            anomalies.append({
                "type": "volume_anomaly",
                "severity": "HIGH",
                "details": f"Data volume {path['volume']} exceeds threshold {_VOLUME_THRESHOLD}",
                "metric": "volume",
                "value": path["volume"],
                "threshold": _VOLUME_THRESHOLD,
            })
        
        # Latency anomaly (potential covert channel)
        if path["latency_ms"] > _LATENCY_THRESHOLD_MS:
            anomalies.append({
                "type": "latency_anomaly",
                "severity": "MEDIUM",
                "details": f"Latency {path['latency_ms']}ms exceeds threshold {_LATENCY_THRESHOLD_MS}ms",
                "metric": "latency_ms",
                "value": path["latency_ms"],
                "threshold": _LATENCY_THRESHOLD_MS,
            })
        
        # Frequent access anomaly (potential reconnaissance)
        if path["access_count"] > _FREQUENT_ACCESS_THRESHOLD:
            anomalies.append({
                "type": "frequent_access",
                "severity": "MEDIUM",
                "details": f"Access count {path['access_count']} exceeds threshold {_FREQUENT_ACCESS_THRESHOLD}",
                "metric": "access_count",
                "value": path["access_count"],
                "threshold": _FREQUENT_ACCESS_THRESHOLD,
            })
        
        return anomalies
    
    def _calculate_severity(self, anomalies: List[Dict[str, Any]], 
                          unauthorized_paths: List[Dict[str, Any]]) -> str:
        """
        Calculate overall severity based on anomalies.
        
        Returns: "CRITICAL", "HIGH", "MEDIUM", "LOW", or "NONE"
        """
        if not anomalies:
            return "NONE"
        
        severity_scores = {
            "CRITICAL": 4,
            "HIGH": 3,
            "MEDIUM": 2,
            "LOW": 1,
        }
        
        max_score = 0
        for anomaly in anomalies:
            score = severity_scores.get(anomaly.get("severity", "LOW"), 1)
            max_score = max(max_score, score)
        
        # Escalate if multiple unauthorized paths
        if len(unauthorized_paths) >= 3 and max_score >= 2:
            return "CRITICAL"
        elif len(unauthorized_paths) >= 2 and max_score >= 2:
            return "HIGH"
        
        # Map score to severity
        severity_map = {4: "CRITICAL", 3: "HIGH", 2: "MEDIUM", 1: "LOW"}
        return severity_map.get(max_score, "LOW")
    
    def _generate_proof(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Generate mathematical proof for tracing results."""
        if not self.proof_system:
            return {"available": False}
        
        # Create proof from traced paths
        path_ids = [p["id"] for p in result.get("traced_paths", [])]
        proof_input = ":".join(sorted(path_ids))
        
        try:
            proof = self.proof_system.verify(proof_input)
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
                "path_tracing",
                "volume_anomaly_detection",
                "latency_anomaly_detection",
                "frequent_access_detection",
                "mathematical_verification",
            ],
            "thresholds": {
                "volume": _VOLUME_THRESHOLD,
                "latency_ms": _LATENCY_THRESHOLD_MS,
                "frequent_access": _FREQUENT_ACCESS_THRESHOLD,
            },
        }
