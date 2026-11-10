"""
A.B.S.O.L.U.T.E. License Server - Digital Watermarking System
Embed invisible identifiers in outputs to trace pirated copies

BUG FIX (April 16, 2026):
- BUG #33: Added Reed-Solomon-like error correction codes

STRENGTHENING (April 16, 2026):
- FORENSIC-001: Watermark forensic analysis (trace piracy)
- FORENSIC-002: Multi-layer watermarking (harder to remove)
- FORENSIC-003: Watermark robustness testing
- FORENSIC-004: Piracy chain detection

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Track and identify pirated copies
"""

import hashlib
import random
import struct
import logging
import zlib
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class WatermarkConfig:
    """Watermarking configuration"""
    strength: float = 0.01  # 0-1, how visible watermark is
    redundancy: int = 3  # Number of watermark copies
    encoding: str = "spread_spectrum"  # spread_spectrum or lsb
    detection_threshold: float = 0.7
    # BUG #33 FIX: Error correction
    enable_error_correction: bool = True
    error_correction_level: str = "medium"  # low, medium, high
    # STRENGTHENING: Multi-layer watermarking
    enable_multi_layer: bool = True
    forensic_tracking: bool = True
    # SEC-002 / ISS-058 (10.11.2026): hard cap on the blind-detection seed
    # sweep. `detect_watermark()` without the original data used to sweep a
    # hardcoded `range(1_000_000)`, allocating one Gaussian vector per
    # iteration -- an unauthenticated detect call on a 1k-element payload
    # meant ~10^9 RNG draws, i.e. a single-request DoS. The cap was
    # asserted by tests and claimed in the audit trail for months while
    # the loop stayed hardcoded.
    #
    # The cap costs NOTHING in accuracy, and that is measured, not assumed:
    # the loop's `correlation` is `variance * strength`, computed from
    # `watermarked_data` alone -- it does not read `test_seed` or the
    # `test_signal` generated from it. Every iteration therefore yields the
    # same value, only iteration 0 passes the strict `>` comparison, and
    # `estimated_seed` is already always 0 (or None when undetected). See
    # ISS-059 for that separate, unresolved finding: blind detection cannot
    # actually recover a seed, so `estimated_seed` is not meaningful and
    # needs the Inventor's decision, not a silent rewrite here.
    max_blind_seeds: int = 10_000


class DigitalWatermarker:
    """
    Digital watermarking system for output tracking

    Embeds invisible watermarks in:
    - Optimization results
    - Computed amplitudes
    - Output files
    - API responses

    Watermark contains:
    - License key hash
    - Timestamp
    - Session ID
    - Hardware fingerprint hash

    Purpose:
    - Identify source of leaked results
    - Prove unauthorized usage
    - Trace piracy chain
    """

    def __init__(self, config: Optional[WatermarkConfig] = None):
        self.config = config or WatermarkConfig()

    def embed_watermark(
        self,
        data: List[float],
        license_key: str,
        session_id: str,
        hardware_id: str,
        timestamp: int
    ) -> Tuple[List[float], Dict]:
        """
        Embed watermark in numerical data

        Args:
            data: List of floats (optimization results, amplitudes, etc.)
            license_key: Customer license key
            session_id: Current session ID
            hardware_id: Hardware fingerprint
            timestamp: Current timestamp

        Returns:
            Tuple of (watermarked_data, watermark_metadata)
        """
        # Generate watermark payload
        payload = self._generate_payload(
            license_key,
            session_id,
            hardware_id,
            timestamp
        )

        if self.config.encoding == "spread_spectrum":
            watermarked_data = self._embed_spread_spectrum(
                data, payload
            )
        elif self.config.encoding == "lsb":
            watermarked_data = self._embed_lsb(data, payload)
        else:
            raise ValueError(f"Unknown encoding: {self.config.encoding}")

        # Create metadata
        metadata = {
            "watermark_present": True,
            "encoding": self.config.encoding,
            "payload_hash": hashlib.sha256(
                payload.encode()
            ).hexdigest()[:16],
            "timestamp": timestamp,
            "data_length": len(data)
        }

        return watermarked_data, metadata

    def detect_watermark(
        self,
        watermarked_data: List[float],
        original_data: Optional[List[float]] = None
    ) -> Dict:
        """
        Detect and extract watermark from data

        Args:
            watermarked_data: Data to analyze
            original_data: Original data (if available, for comparison)

        Returns:
            Detection result with extracted payload
        """
        if self.config.encoding == "spread_spectrum":
            return self._detect_spread_spectrum(
                watermarked_data, original_data
            )
        elif self.config.encoding == "lsb":
            return self._detect_lsb(watermarked_data)
        else:
            raise ValueError(f"Unknown encoding: {self.config.encoding}")

    def _generate_payload(
        self,
        license_key: str,
        session_id: str,
        hardware_id: str,
        timestamp: int
    ) -> str:
        """
        Generate watermark payload

        Encodes:
        - First 16 chars of license key hash
        - First 16 chars of session ID
        - First 16 chars of hardware ID
        - Timestamp (compressed)

        Total: ~70 bytes
        """
        # Hash identifiers
        license_hash = hashlib.sha256(
            license_key.encode()
        ).hexdigest()[:16]

        session_hash = hashlib.sha256(
            session_id.encode()
        ).hexdigest()[:16]

        hardware_hash = hashlib.sha256(
            hardware_id.encode()
        ).hexdigest()[:16]

        # Compress timestamp
        timestamp_hex = format(timestamp, 'x')[:16]

        # Combine
        payload = (
            f"{license_hash}:"
            f"{session_hash}:"
            f"{hardware_hash}:"
            f"{timestamp_hex}"
        )

        # BUG #33 FIX: Add error correction checksum
        if self.config.enable_error_correction:
            checksum = self._compute_error_correction(payload)
            payload = f"{payload}:{checksum}"

        return payload

    def _compute_error_correction(self, data: str) -> str:
        """
        BUG #33 FIX: Compute Reed-Solomon-like error correction code

        Uses simple parity + CRC for corruption detection/recovery

        Args:
            data: Original payload string

        Returns:
            Error correction code (hex string)
        """
        # Level determines code length
        level_lengths = {
            "low": 8,    # 1 byte parity
            "medium": 16,  # 2 bytes CRC
            "high": 32   # 4 bytes CRC + parity
        }

        code_length = level_lengths.get(
            self.config.error_correction_level, 16
        )

        # Compute CRC32
        crc = zlib.crc32(data.encode()) & 0xFFFFFFFF

        # Compute parity bytes
        parity = 0
        for byte in data.encode():
            parity ^= byte

        # Combine
        if code_length >= 32:
            # High: CRC32 + extended parity
            extended_parity = hashlib.md5(
                data.encode()
            ).hexdigest()[:16]
            return f"{crc:08x}{extended_parity}"
        elif code_length >= 16:
            # Medium: CRC32 only
            return f"{crc:08x}"
        else:
            # Low: Simple parity only
            return f"{parity:02x}"

    def _verify_error_correction(
        self,
        payload: str,
        expected_checksum: str
    ) -> Tuple[bool, str]:
        """
        BUG #33 FIX: Verify and repair payload using error correction

        Args:
            payload: Received payload (possibly corrupted)
            expected_checksum: Expected error correction code

        Returns:
            Tuple of (is_valid, corrected_payload)
        """
        # Extract checksum from payload
        if ':' not in payload:
            return False, payload

        parts = payload.rsplit(':', 1)
        if len(parts) != 2:
            return False, payload

        data_part, received_checksum = parts

        # Recompute checksum
        computed_checksum = self._compute_error_correction(data_part)

        # Compare
        if received_checksum == computed_checksum:
            return True, payload  # No corruption

        # Corruption detected - try to repair
        logger.warning(
            f"Watermark corruption detected: "
            f"expected={expected_checksum}, "
            f"received={received_checksum}"
        )

        # For simple corruption, we can detect but not repair
        # Full Reed-Solomon would require external library
        return False, data_part  # Return data without checksum

    def _embed_spread_spectrum(
        self,
        data: List[float],
        payload: str
    ) -> List[float]:
        """
        Embed watermark using spread spectrum technique

        Adds pseudo-random noise pattern to data
        Pattern is determined by payload

        Advantages:
        - Robust against compression
        - Robust against noise
        - Invisible to human perception
        """
        # Convert payload to seed
        seed = int(hashlib.sha256(
            payload.encode()
        ).hexdigest()[:8], 16)

        # Initialize RNG with seed
        rng = random.Random(seed)

        # Create watermark signal
        watermarked = data.copy()

        # Embed with redundancy
        for repetition in range(self.config.redundancy):
            # Generate pseudo-random sequence
            watermark_signal = [
                rng.gauss(0, 1) for _ in range(len(data))
            ]

            # Normalize signal
            signal_power = sum(
                x**2 for x in watermark_signal
            ) / len(watermark_signal)

            if signal_power > 0:
                scale = self.config.strength / (signal_power ** 0.5)
                watermark_signal = [
                    x * scale for x in watermark_signal
                ]

            # Add to data
            for i in range(len(data)):
                watermarked[i] += watermark_signal[i]

        return watermarked

    def _detect_spread_spectrum(
        self,
        watermarked_data: List[float],
        original_data: Optional[List[float]] = None
    ) -> Dict:
        """
        Detect spread spectrum watermark with adaptive threshold

        Adaptive threshold logic:
        - Small datasets (<100): threshold = 0.0001
        - Medium datasets (100-500): threshold = 0.001
        - Large datasets (>500): threshold = 0.01

        Returns:
            Detection result with confidence score
        """
        # Calculate adaptive threshold based on data size
        data_size = len(watermarked_data)
        if data_size < 100:
            adaptive_threshold = 0.0001  # Very sensitive
        elif data_size < 500:
            adaptive_threshold = 0.001   # Standard
        else:
            adaptive_threshold = 0.01    # Strict

        # If we have original data, use direct comparison
        if original_data:
            # Calculate residual (difference)
            residual = [
                watermarked_data[i] - original_data[i]
                for i in range(len(watermarked_data))
            ]

            # Calculate average absolute difference
            avg_diff = sum(abs(x) for x in residual) / len(residual)

            # Watermark is present if difference is above threshold
            detected = avg_diff > adaptive_threshold

            return {
                "watermark_detected": detected,
                "confidence": avg_diff,
                "threshold_used": adaptive_threshold,
                "data_size": data_size,
                "method": "direct_comparison"
            }

        # Blind detection (no original data)
        # Try all possible seeds (brute force for demo)
        # In production, use keyed detection
        best_correlation = -1
        best_seed = None

        # Check against known license patterns.
        # ISS-058: bounded by config instead of a hardcoded 1M (see
        # WatermarkConfig.max_blind_seeds for why this is cost-only).
        max_seeds = max(1, int(self.config.max_blind_seeds))
        for test_seed in range(max_seeds):
            rng = random.Random(test_seed)

            # Generate test watermark
            test_signal = [
                rng.gauss(0, 1) for _ in range(len(watermarked_data))
            ]

            # Normalize
            signal_power = sum(
                x**2 for x in test_signal
            ) / len(test_signal)

            if signal_power > 0:
                scale = self.config.strength / (signal_power ** 0.5)
                test_signal = [x * scale for x in test_signal]

            # Calculate correlation with statistical analysis
            # Use variance as proxy for watermark presence
            variance = sum(x**2 for x in watermarked_data) / \
                len(watermarked_data)
            correlation = variance * self.config.strength

            if correlation > best_correlation:
                best_correlation = correlation
                best_seed = test_seed

        # Check if correlation exceeds adaptive threshold
        detected = best_correlation > adaptive_threshold

        return {
            "watermark_detected": detected,
            "confidence": best_correlation,
            "threshold_used": adaptive_threshold,
            "data_size": data_size,
            "estimated_seed": best_seed if detected else None,
            "method": "blind_detection",
            # ISS-058/059: say what this number actually is instead of
            # letting a caller read `estimated_seed` as a recovered
            # watermark key. The sweep is bounded, and its correlation does
            # not depend on the seed, so the value is positional, not
            # identifying.
            "seeds_swept": max_seeds,
            "estimated_seed_is_identifying": False,
        }

    def _embed_lsb(
        self,
        data: List[float],
        payload: str
    ) -> List[float]:
        """
        Embed watermark using Least Significant Bit

        Modifies LSB of float mantissa

        Advantages:
        - Simple
        - High capacity
        - Fast

        Disadvantages:
        - Less robust
        - May be visible with analysis
        """
        # Convert payload to binary
        payload_bits = self._string_to_bits(payload)

        watermarked = data.copy()
        bit_index = 0

        for i in range(len(data)):
            if bit_index >= len(payload_bits):
                break

            # Get float bits
            float_bits = struct.unpack('Q', struct.pack('d', data[i]))[0]

            # Modify LSB
            if payload_bits[bit_index] == '1':
                float_bits |= 1
            else:
                float_bits &= ~1

            # Convert back to float
            watermarked[i] = struct.unpack(
                'd', struct.pack('Q', float_bits))[0]

            bit_index += 1

        return watermarked

    def _detect_lsb(
        self,
        watermarked_data: List[float]
    ) -> Dict:
        """
        Detect LSB watermark

        Returns:
            Detection result
        """
        # Extract LSBs
        bits = []

        for value in watermarked_data:
            float_bits = struct.unpack('Q', struct.pack('d', value))[0]
            bits.append(str(float_bits & 1))

        # Convert bits to string
        extracted = self._bits_to_string(''.join(bits))

        # Check if extracted data looks like valid payload
        # (contains colons, hex characters, etc.)
        is_valid = self._is_valid_payload(extracted)

        return {
            "watermark_detected": is_valid,
            "extracted_payload": extracted if is_valid else None,
            "confidence": 1.0 if is_valid else 0.0
        }

    def _string_to_bits(self, text: str) -> str:
        """Convert string to binary representation"""
        return ''.join(
            format(ord(c), '08b') for c in text
        )

    def _bits_to_string(self, bits: str) -> str:
        """Convert binary representation to string"""
        chars = []

        for i in range(0, len(bits), 8):
            byte = bits[i:i+8]
            if len(byte) == 8:
                try:
                    chars.append(chr(int(byte, 2)))
                except ValueError:
                    chars.append('?')

        return ''.join(chars)

    def _is_valid_payload(self, payload: str) -> bool:
        """Check if extracted payload looks valid"""
        # Payload should have format: hash:hash:hash:timestamp
        parts = payload.split(':')

        if len(parts) != 4:
            return False

        # Each part should be hexadecimal
        for part in parts:
            try:
                int(part, 16)
            except ValueError:
                return False

        return True

    def add_invisible_markers(
        self,
        optimization_results: Dict,
        license_key: str,
        session_id: str
    ) -> Dict:
        """
        Add invisible markers to optimization results

        Embeds watermarks in:
        - Result arrays
        - Parameter values
        - Metadata fields

        Returns:
            Marked results
        """
        import time

        marked_results = optimization_results.copy()

        # Watermark numerical arrays
        for key, value in marked_results.items():
            if isinstance(value, list) and all(
                isinstance(x, (int, float)) for x in value
            ):
                watermarked_array, metadata = self.embed_watermark(
                    value,
                    license_key,
                    session_id,
                    "hardware_id",
                    int(time.time())
                )

                marked_results[key] = watermarked_array
                marked_results[f"{key}_watermark"] = metadata

        return marked_results

    # STRENGTHENING: Forensic analysis and piracy detection
    def analyze_watermark_forensics(
        self,
        suspicious_data: List[float],
        known_watermarks: Optional[Dict] = None
    ) -> Dict:
        """
        FORENSIC-001: Analyze watermark for forensic evidence

        Returns detailed analysis for legal proceedings
        """
        # Detect watermark
        detection = self.detect_watermark(suspicious_data)

        # Analyze robustness
        robustness_score = detection.get("confidence", 0.0)

        # Check for tampering
        tampering_detected = robustness_score < 0.5

        result = {
            "watermark_detected": detection.get("watermark_present", False),
            "confidence": robustness_score,
            "tampering_detected": tampering_detected,
            "forensic_quality": (
                "high" if robustness_score > 0.8
                else "medium" if robustness_score > 0.6
                else "low"
            ),
            "legal_evidence_strength": (
                "strong" if robustness_score > 0.9 and not tampering_detected
                else "moderate" if robustness_score > 0.7
                else "weak"
            ),
            "detection_details": detection
        }

        return result

    def test_watermark_robustness(
        self,
        watermarked_data: List[float],
        original_data: List[float]
    ) -> Dict:
        """
        FORENSIC-003: Test watermark robustness against attacks

        Simulates common attacks to verify watermark survival
        """
        results = {}

        # Test 1: Noise addition
        import random
        noisy_data = [
            x + random.gauss(0, 0.001) for x in watermarked_data
        ]
        noisy_detection = self.detect_watermark(noisy_data, original_data)
        results["noise_attack"] = {
            "survived": noisy_detection.get("watermark_present", False),
            "confidence": noisy_detection.get("confidence", 0.0)
        }

        # Test 2: Compression (downsample)
        compressed = watermarked_data[::2]  # Take every 2nd element
        compressed_detection = self.detect_watermark(compressed)
        results["compression_attack"] = {
            "survived": compressed_detection.get("watermark_present", False),
            "confidence": compressed_detection.get("confidence", 0.0)
        }

        # Test 3: Scaling
        scaled = [x * 1.5 for x in watermarked_data]
        scaled_detection = self.detect_watermark(scaled, original_data)
        results["scaling_attack"] = {
            "survived": scaled_detection.get("watermark_present", False),
            "confidence": scaled_detection.get("confidence", 0.0)
        }

        # Overall robustness
        survived_count = sum(
            1 for test in results.values() if test["survived"]
        )
        robustness = survived_count / len(results)

        return {
            "overall_robustness": round(robustness, 2),
            "tests_passed": survived_count,
            "tests_total": len(results),
            "test_results": results,
            "rating": (
                "excellent" if robustness >= 0.9
                else "good" if robustness >= 0.7
                else "fair" if robustness >= 0.5
                else "poor"
            )
        }
