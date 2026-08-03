"""
Link-16 Gateway — JTIDS/MIDS Terminal Interface
=================================================
Connects A.B.S.O.L.U.T.E. AQPU to a NATO JTIDS/MIDS terminal.

Transport options:
  SimulatedGateway  — in-memory (testing, demo, no hardware)
  UDPGateway        — Ethernet/UDP to MIDS-LVT (JMTI interface, port 4173)
  SerialGateway     — RS-422 serial to legacy JTIDS terminal

AQPU Bridge functions:
  aqpu_iff_to_ppli()       — Convert military.py IFF result → J2.0 PPLI
  aqpu_threat_to_track()   — Convert defense.py threat → J3.0 Surveillance
  aqpu_ew_to_j35()         — Convert defense.py EW result → J3.5 EW Report
  aqpu_route_to_mission()  — Convert military.py SafeRoute → J12.0 Mission

Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET
"""
from __future__ import annotations

import asyncio
import collections
import logging
import socket
import time
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Deque, Dict, List, Optional, Union

from core.link16.j_messages import (
    J00NetworkTime, J20PPLI, J30SurveillanceTrack,
    J35ElectronicWarfare, J70AirspaceControl, J120MissionAssignment,
    JMessageType, PlatformType, EmitterCategory, TrackQuality, NPG,
    _unpack_frame,
)

logger = logging.getLogger(__name__)

_JMTI_UDP_PORT = 4173       # Standard MIDS-LVT JMTI UDP port
_MAX_QUEUE     = 512        # Max messages in receive/send queue
_DEFAULT_STN   = 1          # Our Source Track Number (configurable)


# ── Enumerations ──────────────────────────────────────────────────────────────

class GatewayMode(IntEnum):
    SIMULATED = 0
    UDP       = 1
    SERIAL    = 2


class GatewayStatus(IntEnum):
    DISCONNECTED = 0
    CONNECTING   = 1
    CONNECTED    = 2
    ERROR        = 3


# ── Gateway Statistics ────────────────────────────────────────────────────────

@dataclass
class GatewayStats:
    messages_sent: int = 0
    messages_received: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    crc_errors: int = 0
    send_errors: int = 0
    ppli_sent: int = 0
    tracks_sent: int = 0
    ew_reports_sent: int = 0
    missions_sent: int = 0
    uptime_start: float = field(default_factory=time.time)

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self.uptime_start


# ── Base Gateway ──────────────────────────────────────────────────────────────

class Link16Gateway:
    """Abstract base for all gateway implementations."""

    def __init__(self, our_stn: int = _DEFAULT_STN, npg_mask: int = 0xFFFFFFFF):
        self.our_stn    = our_stn
        self.npg_mask   = npg_mask
        self.status     = GatewayStatus.DISCONNECTED
        self.stats      = GatewayStats()
        self._rx_queue: Deque[bytes] = collections.deque(maxlen=_MAX_QUEUE)
        self._tx_queue: Deque[bytes] = collections.deque(maxlen=_MAX_QUEUE)
        self._track_table: Dict[int, Dict[str, Any]] = {}   # TN → last known state

    # ── Send helpers ──────────────────────────────────────────────────────────

    def send_ppli(self, ppli: J20PPLI) -> bool:
        frame = ppli.encode()
        ok = self._send(frame)
        if ok:
            self.stats.ppli_sent += 1
            self._track_table[ppli.track_number] = {
                "type": "PPLI", "lat": ppli.latitude_deg,
                "lon": ppli.longitude_deg, "ts": ppli.timestamp_ms,
            }
        return ok

    def send_track(self, track: J30SurveillanceTrack) -> bool:
        frame = track.encode()
        ok = self._send(frame)
        if ok:
            self.stats.tracks_sent += 1
            self._track_table[track.track_number] = {
                "type": "TRACK", "lat": track.latitude_deg,
                "lon": track.longitude_deg, "ts": track.timestamp_ms,
                "aqpu_p": track.aqpu_probability,
            }
        return ok

    def send_ew_report(self, ew: J35ElectronicWarfare) -> bool:
        frame = ew.encode()
        ok = self._send(frame)
        if ok:
            self.stats.ew_reports_sent += 1
        return ok

    def send_airspace(self, aco: J70AirspaceControl) -> bool:
        return self._send(aco.encode())

    def send_mission(self, mission: J120MissionAssignment) -> bool:
        frame = mission.encode()
        ok = self._send(frame)
        if ok:
            self.stats.missions_sent += 1
        return ok

    def send_time_ref(self) -> bool:
        return self._send(J00NetworkTime().encode())

    # ── Receive ───────────────────────────────────────────────────────────────

    def receive_all(self) -> List[Dict[str, Any]]:
        """Drain RX queue and return decoded messages."""
        results = []
        while self._rx_queue:
            raw = self._rx_queue.popleft()
            try:
                msg_type, _, seq, payload = _unpack_frame(raw)
                results.append({
                    "msg_type": hex(msg_type),
                    "seq": seq,
                    "size": len(raw),
                    "raw": raw.hex(),
                })
                self.stats.messages_received += 1
            except Exception as exc:
                self.stats.crc_errors += 1
                logger.warning("Link-16 RX parse error: %s", exc)
        return results

    def get_track_table(self) -> Dict[int, Dict[str, Any]]:
        return dict(self._track_table)

    def clear_queues(self) -> None:
        self._rx_queue.clear()
        self._tx_queue.clear()

    # ── Internal ──────────────────────────────────────────────────────────────

    def _send(self, frame: bytes) -> bool:
        raise NotImplementedError

    def connect(self) -> bool:
        raise NotImplementedError

    def disconnect(self) -> None:
        self.status = GatewayStatus.DISCONNECTED


# ── Simulated Gateway (testing / demo / no hardware) ─────────────────────────

class SimulatedGateway(Link16Gateway):
    """
    In-memory gateway — loopbacks every sent frame to its own RX queue.
    Used for: unit tests, Brave1 demo, air-gap environments without MIDS hardware.
    """

    def __init__(self, our_stn: int = _DEFAULT_STN):
        super().__init__(our_stn=our_stn)
        self.mode = GatewayMode.SIMULATED

    def connect(self) -> bool:
        self.status = GatewayStatus.CONNECTED
        logger.info("Link-16 SimulatedGateway connected (STN=%d)", self.our_stn)
        return True

    def disconnect(self) -> None:
        super().disconnect()
        logger.info("Link-16 SimulatedGateway disconnected")

    def _send(self, frame: bytes) -> bool:
        self._tx_queue.append(frame)
        self._rx_queue.append(frame)  # loopback
        self.stats.messages_sent += 1
        self.stats.bytes_sent += len(frame)
        self.stats.bytes_received += len(frame)
        return True


# ── UDP Gateway (MIDS-LVT JMTI Ethernet interface) ───────────────────────────

class UDPGateway(Link16Gateway):
    """
    UDP gateway to a JTIDS/MIDS-LVT terminal via JMTI (MIDS Low Volume Terminal
    Interface over Ethernet, port 4173).

    The MIDS-LVT terminal must be configured to:
      - Accept JMTI messages on UDP port 4173
      - Transmit received J-messages back to our IP:port

    Usage:
      gw = UDPGateway(terminal_host="192.168.1.100", our_stn=42)
      gw.connect()
      gw.send_ppli(ppli_msg)
    """

    def __init__(
        self,
        terminal_host: str,
        terminal_port: int = _JMTI_UDP_PORT,
        listen_port: int = _JMTI_UDP_PORT + 1,
        our_stn: int = _DEFAULT_STN,
        timeout_sec: float = 1.0,
    ):
        super().__init__(our_stn=our_stn)
        self.terminal_host = terminal_host
        self.terminal_port = terminal_port
        self.listen_port   = listen_port
        self.timeout_sec   = timeout_sec
        self.mode = GatewayMode.UDP
        self._sock: Optional[socket.socket] = None

    def connect(self) -> bool:
        try:
            self.status = GatewayStatus.CONNECTING
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.settimeout(self.timeout_sec)
            self._sock.bind(("0.0.0.0", self.listen_port))
            # Send a J0.0 Network Time Reference to announce ourselves
            self._send(J00NetworkTime().encode())
            self.status = GatewayStatus.CONNECTED
            logger.info(
                "Link-16 UDPGateway connected to %s:%d (STN=%d)",
                self.terminal_host, self.terminal_port, self.our_stn,
            )
            return True
        except OSError as exc:
            self.status = GatewayStatus.ERROR
            logger.error("Link-16 UDPGateway connect failed: %s", exc)
            return False

    def disconnect(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        super().disconnect()

    def _send(self, frame: bytes) -> bool:
        if self._sock is None:
            self.stats.send_errors += 1
            return False
        try:
            sent = self._sock.sendto(frame, (self.terminal_host, self.terminal_port))
            self.stats.messages_sent += 1
            self.stats.bytes_sent += sent
            return True
        except OSError as exc:
            self.stats.send_errors += 1
            logger.warning("Link-16 UDP send error: %s", exc)
            return False

    def poll_receive(self, max_msgs: int = 32) -> int:
        """Non-blocking: drain incoming UDP datagrams into RX queue. Returns count."""
        if self._sock is None:
            return 0
        received = 0
        for _ in range(max_msgs):
            try:
                self._sock.settimeout(0.0)
                data, _ = self._sock.recvfrom(4096)
                self._rx_queue.append(data)
                self.stats.bytes_received += len(data)
                received += 1
            except BlockingIOError:
                break
            except OSError:
                break
        self._sock.settimeout(self.timeout_sec)
        return received


# ── Global Singleton ──────────────────────────────────────────────────────────

_gateway: Optional[Link16Gateway] = None


def get_gateway() -> Link16Gateway:
    """Return the active gateway, creating a SimulatedGateway if none exists."""
    global _gateway
    if _gateway is None:
        _gateway = SimulatedGateway()
        _gateway.connect()
    return _gateway


def set_gateway(gw: Link16Gateway) -> None:
    global _gateway
    if _gateway is not None:
        _gateway.disconnect()
    _gateway = gw


def reset_gateway() -> None:
    global _gateway
    if _gateway is not None:
        _gateway.disconnect()
    _gateway = None


# ── AQPU Bridge Functions ──────────────────────────────────────────────────────

def aqpu_iff_to_ppli(
    iff_result: Dict[str, Any],
    track_number: int,
    latitude_deg: float,
    longitude_deg: float,
    altitude_ft: float = 500.0,
    speed_kts: float = 60.0,
    heading_deg: float = 0.0,
) -> J20PPLI:
    """
    Convert AQPU IFF result (from military.py) → J2.0 PPLI message.

    Args:
        iff_result: dict from POST /military/iff — must contain:
                    {status, certainty, unit_id, puf_cert_hash}
        track_number: STN to assign (0–32767)
        latitude_deg / longitude_deg / altitude_ft: current position (WGS-84)

    Returns:
        J20PPLI ready to send via gateway.send_ppli()
    """
    certainty  = float(iff_result.get("certainty", 0.0))
    unit_id    = str(iff_result.get("unit_id", ""))
    puf_cert   = str(iff_result.get("puf_cert_hash", ""))[:16]
    is_friend  = iff_result.get("status", "").upper() in ("FRIEND", "VERIFIED", "СВІЙ")
    iff_m4     = certainty >= 0.95 and is_friend

    if certainty >= 0.95:
        quality = TrackQuality.EXCELLENT
    elif certainty >= 0.80:
        quality = TrackQuality.GOOD
    elif certainty >= 0.60:
        quality = TrackQuality.FAIR
    else:
        quality = TrackQuality.POOR

    return J20PPLI(
        track_number=track_number,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        altitude_ft=altitude_ft,
        speed_kts=speed_kts,
        heading_deg=heading_deg,
        platform_type=PlatformType.UAV,
        emitter_category=EmitterCategory.FRIEND if is_friend else EmitterCategory.HOSTILE,
        iff_mode4_valid=iff_m4,
        quality=quality,
        unit_id=unit_id,
        puf_cert=puf_cert,
        npg=NPG.PPLI_A,
    )


def aqpu_threat_to_track(
    threat_event: Dict[str, Any],
    track_number: int,
    latitude_deg: float,
    longitude_deg: float,
    altitude_ft: float = 300.0,
) -> J30SurveillanceTrack:
    """
    Convert AQPU threat detection result (from defense.py) → J3.0 Surveillance Track.

    Args:
        threat_event: one entry from ThreatResponse.threats —
                      {event_id, threat_score, is_threat, categories, severity}
    """
    score   = float(threat_event.get("threat_score", 0.0))
    sev     = str(threat_event.get("severity", "LOW")).upper()
    cats    = threat_event.get("categories", [])

    if sev == "CRITICAL" or score >= 0.8:
        ec = EmitterCategory.HOSTILE
        quality = TrackQuality.EXCELLENT
    elif sev == "HIGH" or score >= 0.5:
        ec = EmitterCategory.SUSPECT
        quality = TrackQuality.GOOD
    else:
        ec = EmitterCategory.NEUTRAL
        quality = TrackQuality.FAIR

    plt = PlatformType.UAV if "ddos" not in cats else PlatformType.GROUND_STATION

    return J30SurveillanceTrack(
        track_number=track_number,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        altitude_ft=altitude_ft,
        platform_type=plt,
        emitter_category=ec,
        quality=quality,
        aqpu_probability=score,
        threat_score=score,
        npg=NPG.SURV_A,
    )


def aqpu_ew_to_j35(
    ew_result: Dict[str, Any],
    track_number: int,
    latitude_deg: float,
    longitude_deg: float,
) -> J35ElectronicWarfare:
    """
    Convert AQPU EW analysis result (from defense.py POST /defense/ew) → J3.5.
    """
    return J35ElectronicWarfare(
        track_number=track_number,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        frequency_mhz=float(ew_result.get("frequency_mhz", 0.0)),
        bandwidth_mhz=float(ew_result.get("bandwidth_mhz", 0.0)),
        js_ratio_db=float(ew_result.get("js_ratio_db", 0.0)),
        emitter_type=str(ew_result.get("emitter_type", "UNKNOWN"))[:16],
        aqpu_confidence=float(ew_result.get("aqpu_confidence", 0.0)),
        hop_detected=bool(ew_result.get("hop_detected", False)),
        hop_rate_hz=float(ew_result.get("hop_rate_hz", 0.0)),
        npg=NPG.EW,
    )


def aqpu_route_to_mission(
    route_result: Dict[str, Any],
    mission_number: int,
    assigned_tn: int,
) -> J120MissionAssignment:
    """
    Convert AQPU Safe Route result (from military.py) → J12.0 Mission Assignment.
    """
    best = route_result.get("best_route", {})
    return J120MissionAssignment(
        mission_number=mission_number,
        assigned_tn=assigned_tn,
        target_tn=0,
        target_lat_deg=float(best.get("waypoint_lat", 0.0)),
        target_lon_deg=float(best.get("waypoint_lon", 0.0)),
        target_alt_ft=float(best.get("altitude_ft", 500.0)),
        mission_type="PATROL",
        route_score=float(best.get("score", 0.0)),
        aqpu_confidence=float(route_result.get("aqpu_amplitude", 0.0)),
        priority=int(best.get("priority", 5)),
        npg=NPG.MISSION,
    )
