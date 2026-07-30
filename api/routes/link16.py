"""
Link-16 / MIDS Gateway API — NATO STANAG 5516 / MIL-STD-6016
=============================================================
REST interface for Link-16 J-message exchange with JTIDS/MIDS terminals.

Endpoints:
  POST /link16/ppli              — Broadcast PPLI (Blue Force position)
  POST /link16/track             — Report surveillance track (enemy/neutral)
  POST /link16/ew-report         — Report EW emitter detection
  POST /link16/airspace          — Issue Airspace Control Order (ACO)
  POST /link16/mission           — Assign mission to a track unit
  POST /link16/aqpu/iff-bridge   — Convert AQPU IFF result → PPLI + send
  POST /link16/aqpu/threat-bridge— Convert AQPU threat → Surveillance + send
  POST /link16/aqpu/ew-bridge    — Convert AQPU EW → J3.5 + send
  GET  /link16/receive           — Drain RX queue (incoming J-messages)
  GET  /link16/tracks            — Current track table (known contacts)
  GET  /link16/status            — Gateway connection status + statistics
  POST /link16/configure         — Reconfigure gateway (STN, mode, host)
  POST /link16/connect           — Connect/reconnect gateway
  POST /link16/disconnect        — Disconnect gateway
  GET  /link16/capabilities      — Supported J-messages and features

Classification: ULTRA-SECRET | Author: Mironov Mykhailo Viktorovych
"""
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from core.link16.j_messages import (
    J20PPLI, J30SurveillanceTrack, J35ElectronicWarfare,
    J70AirspaceControl, J120MissionAssignment,
    PlatformType, EmitterCategory, TrackQuality, NPG,
    encode_track_number,
)
from core.link16.gateway import (
    GatewayMode, GatewayStatus,
    SimulatedGateway, UDPGateway,
    get_gateway, set_gateway, reset_gateway,
    aqpu_iff_to_ppli, aqpu_threat_to_track,
    aqpu_ew_to_j35, aqpu_route_to_mission,
)

router = APIRouter()


# ── Pydantic Request Models ────────────────────────────────────────────────────

class PPLIRequest(BaseModel):
    track_number: int = Field(..., ge=0, le=32767, description="STN 0–32767")
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    altitude_ft: float = Field(0.0, ge=-1000.0, le=100000.0)
    speed_kts: float = Field(0.0, ge=0.0, le=16383.0)
    heading_deg: float = Field(0.0, ge=0.0, lt=360.0)
    platform_type: int = Field(7, ge=0, le=13, description="PlatformType enum")
    emitter_category: int = Field(1, ge=0, le=6, description="EmitterCategory enum")
    iff_mode1: int = Field(0, ge=0, le=63)
    iff_mode2: int = Field(0, ge=0, le=4095)
    iff_mode4_valid: bool = True
    unit_id: str = Field("", max_length=16)
    puf_cert: str = Field("", max_length=16)


class TrackRequest(BaseModel):
    track_number: int = Field(..., ge=0, le=32767)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    altitude_ft: float = Field(0.0, ge=-1000.0, le=100000.0)
    speed_kts: float = Field(0.0, ge=0.0, le=16383.0)
    heading_deg: float = Field(0.0, ge=0.0, lt=360.0)
    platform_type: int = Field(7, ge=0, le=13)
    emitter_category: int = Field(5, ge=0, le=6)
    quality: int = Field(11, ge=0, le=15)
    aqpu_probability: float = Field(0.0, ge=0.0, le=1.0)
    threat_score: float = Field(0.0, ge=0.0, le=1.0)


class EWReportRequest(BaseModel):
    track_number: int = Field(..., ge=0, le=32767)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    frequency_mhz: float = Field(..., ge=0.0, le=40000.0)
    bandwidth_mhz: float = Field(0.0, ge=0.0, le=1000.0)
    js_ratio_db: float = Field(0.0)
    emitter_type: str = Field("UNKNOWN", max_length=16)
    aqpu_confidence: float = Field(0.0, ge=0.0, le=1.0)
    hop_detected: bool = False
    hop_rate_hz: float = Field(0.0, ge=0.0)


class AirspaceRequest(BaseModel):
    control_number: int = Field(..., ge=0, le=65535)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    radius_km: float = Field(..., ge=0.1, le=500.0)
    alt_floor_ft: float = Field(0.0, ge=-1000.0, le=100000.0)
    alt_ceiling_ft: float = Field(5000.0, ge=0.0, le=100000.0)
    zone_type: str = Field("ROZ", max_length=8)
    controlling_unit: str = Field("", max_length=16)
    valid_duration_sec: int = Field(3600, ge=0, le=86400)

    @field_validator("zone_type")
    @classmethod
    def valid_zone(cls, v: str) -> str:
        if v not in ("ROZ", "CFL", "MEA", "ADIZ", "FLOT", "FSCL"):
            raise ValueError("zone_type must be ROZ/CFL/MEA/ADIZ/FLOT/FSCL")
        return v


class MissionRequest(BaseModel):
    mission_number: int = Field(..., ge=0, le=65535)
    assigned_tn: int = Field(..., ge=0, le=32767)
    target_tn: int = Field(0, ge=0, le=32767)
    target_lat_deg: float = Field(0.0, ge=-90.0, le=90.0)
    target_lon_deg: float = Field(0.0, ge=-180.0, le=180.0)
    target_alt_ft: float = Field(0.0, ge=-1000.0, le=100000.0)
    mission_type: str = Field("PATROL", max_length=12)
    route_score: float = Field(0.0, ge=0.0, le=1.0)
    aqpu_confidence: float = Field(0.0, ge=0.0, le=1.0)
    priority: int = Field(5, ge=1, le=15)

    @field_validator("mission_type")
    @classmethod
    def valid_mission(cls, v: str) -> str:
        if v not in ("PATROL", "STRIKE", "RECON", "ESCORT", "INTERCEPT", "CAS", "SAR"):
            raise ValueError("mission_type must be PATROL/STRIKE/RECON/ESCORT/INTERCEPT/CAS/SAR")
        return v


class AQPUIFFBridgeRequest(BaseModel):
    """Bridge: AQPU IFF result → J2.0 PPLI auto-broadcast."""
    iff_result: Dict[str, Any] = Field(..., description="Output of POST /military/iff")
    track_number: int = Field(..., ge=0, le=32767)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    altitude_ft: float = Field(500.0, ge=-1000.0, le=100000.0)
    speed_kts: float = Field(60.0, ge=0.0, le=16383.0)
    heading_deg: float = Field(0.0, ge=0.0, lt=360.0)


class AQPUThreatBridgeRequest(BaseModel):
    """Bridge: AQPU threat event → J3.0 Surveillance Track auto-broadcast."""
    threat_event: Dict[str, Any] = Field(
        ..., description="One entry from ThreatResponse.threats"
    )
    track_number: int = Field(..., ge=0, le=32767)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    altitude_ft: float = Field(300.0, ge=-1000.0, le=100000.0)


class AQPUEWBridgeRequest(BaseModel):
    """Bridge: AQPU EW analysis → J3.5 EW Report auto-broadcast."""
    ew_result: Dict[str, Any] = Field(..., description="Output of POST /defense/ew")
    track_number: int = Field(..., ge=0, le=32767)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)


class GatewayConfigRequest(BaseModel):
    mode: str = Field("simulated", description="simulated | udp")
    our_stn: int = Field(1, ge=0, le=32767, description="Our Source Track Number")
    terminal_host: Optional[str] = Field(None, description="MIDS-LVT IP (UDP mode)")
    terminal_port: int = Field(4173, ge=1024, le=65535)
    listen_port: int = Field(4174, ge=1024, le=65535)
    timeout_sec: float = Field(1.0, ge=0.1, le=10.0)

    @field_validator("mode")
    @classmethod
    def valid_mode(cls, v: str) -> str:
        if v not in ("simulated", "udp"):
            raise ValueError("mode must be 'simulated' or 'udp'")
        return v


# ── Response Models ────────────────────────────────────────────────────────────

class SendResponse(BaseModel):
    status: str
    message_type: str
    track_number: int
    frame_bytes: int
    timestamp_ms: int
    gateway_mode: str
    gateway_status: str


class StatusResponse(BaseModel):
    gateway_mode: str
    gateway_status: str
    our_stn: int
    uptime_seconds: float
    messages_sent: int
    messages_received: int
    bytes_sent: int
    bytes_received: int
    crc_errors: int
    send_errors: int
    ppli_sent: int
    tracks_sent: int
    ew_reports_sent: int
    missions_sent: int
    track_table_size: int
    aqpu_integration: str


# ── Helper ────────────────────────────────────────────────────────────────────

def _ok_response(msg_type: str, tn: int, frame_size: int) -> SendResponse:
    gw = get_gateway()
    return SendResponse(
        status="sent",
        message_type=msg_type,
        track_number=tn,
        frame_bytes=frame_size,
        timestamp_ms=int(time.time() * 1000),
        gateway_mode=GatewayMode(gw.mode).name.lower()
        if hasattr(gw, "mode") else "simulated",
        gateway_status=GatewayStatus(gw.status).name.lower(),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/link16/ppli", response_model=SendResponse)
async def send_ppli(body: PPLIRequest):
    """
    Broadcast J2.0 PPLI — announce our position as a Blue Force participant.
    Received by all NATO platforms in the same NPG (PPLI_A or PPLI_G).
    """
    ppli = J20PPLI(
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        altitude_ft=body.altitude_ft,
        speed_kts=body.speed_kts,
        heading_deg=body.heading_deg,
        platform_type=PlatformType(body.platform_type),
        emitter_category=EmitterCategory(body.emitter_category),
        iff_mode1=body.iff_mode1,
        iff_mode2=body.iff_mode2,
        iff_mode4_valid=body.iff_mode4_valid,
        unit_id=body.unit_id,
        puf_cert=body.puf_cert,
    )
    frame = ppli.encode()
    gw = get_gateway()
    if not gw.send_ppli(ppli):
        raise HTTPException(status_code=503, detail="Gateway send failed")
    return _ok_response("J2.0 PPLI", body.track_number, len(frame))


@router.post("/link16/track", response_model=SendResponse)
async def send_track(body: TrackRequest):
    """
    Report J3.0 Surveillance Track — enemy/neutral contact detected.
    AQPU ISR/C-UAS output is bridged here automatically.
    """
    track = J30SurveillanceTrack(
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        altitude_ft=body.altitude_ft,
        speed_kts=body.speed_kts,
        heading_deg=body.heading_deg,
        platform_type=PlatformType(body.platform_type),
        emitter_category=EmitterCategory(body.emitter_category),
        quality=TrackQuality(body.quality),
        aqpu_probability=body.aqpu_probability,
        threat_score=body.threat_score,
    )
    frame = track.encode()
    gw = get_gateway()
    if not gw.send_track(track):
        raise HTTPException(status_code=503, detail="Gateway send failed")
    return _ok_response("J3.0 Surveillance", body.track_number, len(frame))


@router.post("/link16/ew-report", response_model=SendResponse)
async def send_ew_report(body: EWReportRequest):
    """
    Report J3.5 EW emitter — jamming source, hostile radio, frequency hop detection.
    AQPU Deinterleaver / ECM output bridges here.
    """
    ew = J35ElectronicWarfare(
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        frequency_mhz=body.frequency_mhz,
        bandwidth_mhz=body.bandwidth_mhz,
        js_ratio_db=body.js_ratio_db,
        emitter_type=body.emitter_type,
        aqpu_confidence=body.aqpu_confidence,
        hop_detected=body.hop_detected,
        hop_rate_hz=body.hop_rate_hz,
    )
    frame = ew.encode()
    gw = get_gateway()
    if not gw.send_ew_report(ew):
        raise HTTPException(status_code=503, detail="Gateway send failed")
    return _ok_response("J3.5 EW", body.track_number, len(frame))


@router.post("/link16/airspace", response_model=SendResponse)
async def send_airspace(body: AirspaceRequest):
    """
    Issue J7.0 ACO — Airspace Control Order (ROZ definition for UAV swarms).
    AQPU Swarm Coordinator uses this for airspace deconfliction.
    """
    now_ms = int(time.time() * 1000)
    aco = J70AirspaceControl(
        control_number=body.control_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        radius_km=body.radius_km,
        alt_floor_ft=body.alt_floor_ft,
        alt_ceiling_ft=body.alt_ceiling_ft,
        zone_type=body.zone_type,
        controlling_unit=body.controlling_unit,
        valid_from_ms=now_ms,
        valid_to_ms=now_ms + body.valid_duration_sec * 1000,
    )
    frame = aco.encode()
    gw = get_gateway()
    if not gw.send_airspace(aco):
        raise HTTPException(status_code=503, detail="Gateway send failed")
    return _ok_response("J7.0 ACO", body.control_number, len(frame))


@router.post("/link16/mission", response_model=SendResponse)
async def send_mission(body: MissionRequest):
    """
    Assign J12.0 Mission — task a Blue Force unit to a specific mission.
    AQPU Safe Route Optimizer output bridges here.
    """
    mission = J120MissionAssignment(
        mission_number=body.mission_number,
        assigned_tn=body.assigned_tn,
        target_tn=body.target_tn,
        target_lat_deg=body.target_lat_deg,
        target_lon_deg=body.target_lon_deg,
        target_alt_ft=body.target_alt_ft,
        mission_type=body.mission_type,
        route_score=body.route_score,
        aqpu_confidence=body.aqpu_confidence,
        priority=body.priority,
    )
    frame = mission.encode()
    gw = get_gateway()
    if not gw.send_mission(mission):
        raise HTTPException(status_code=503, detail="Gateway send failed")
    return _ok_response("J12.0 Mission", body.assigned_tn, len(frame))


# ── AQPU Bridge Endpoints ──────────────────────────────────────────────────────

@router.post("/link16/aqpu/iff-bridge")
async def aqpu_iff_bridge(body: AQPUIFFBridgeRequest):
    """
    One-click bridge: POST /military/iff result → J2.0 PPLI → NATO network.
    Closes the gap between AQPU IFF and Link-16 Blue Force Tracking.
    """
    ppli = aqpu_iff_to_ppli(
        iff_result=body.iff_result,
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        altitude_ft=body.altitude_ft,
        speed_kts=body.speed_kts,
        heading_deg=body.heading_deg,
    )
    frame = ppli.encode()
    gw = get_gateway()
    ok = gw.send_ppli(ppli)
    return {
        "status": "sent" if ok else "failed",
        "message_type": "J2.0 PPLI",
        "track_number": body.track_number,
        "emitter_category": ppli.emitter_category.name,
        "iff_mode4_valid": ppli.iff_mode4_valid,
        "quality": ppli.quality.name,
        "frame_bytes": len(frame),
        "unit_id": ppli.unit_id,
        "puf_cert": ppli.puf_cert,
        "aqpu_certainty": body.iff_result.get("certainty", 0.0),
        "gateway_status": GatewayStatus(gw.status).name,
    }


@router.post("/link16/aqpu/threat-bridge")
async def aqpu_threat_bridge(body: AQPUThreatBridgeRequest):
    """
    One-click bridge: AQPU threat detection → J3.0 Surveillance Track → NATO network.
    Enables NATO COP (Common Operational Picture) from AQPU sensor data.
    """
    track = aqpu_threat_to_track(
        threat_event=body.threat_event,
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
        altitude_ft=body.altitude_ft,
    )
    frame = track.encode()
    gw = get_gateway()
    ok = gw.send_track(track)
    return {
        "status": "sent" if ok else "failed",
        "message_type": "J3.0 Surveillance",
        "track_number": body.track_number,
        "emitter_category": track.emitter_category.name,
        "quality": track.quality.name,
        "aqpu_probability": track.aqpu_probability,
        "threat_score": track.threat_score,
        "frame_bytes": len(frame),
        "gateway_status": GatewayStatus(gw.status).name,
    }


@router.post("/link16/aqpu/ew-bridge")
async def aqpu_ew_bridge(body: AQPUEWBridgeRequest):
    """
    One-click bridge: AQPU EW analysis → J3.5 EW Report → NATO network.
    AQPU Deinterleaver / ECM outputs flow into NATO EW picture.
    """
    ew = aqpu_ew_to_j35(
        ew_result=body.ew_result,
        track_number=body.track_number,
        latitude_deg=body.latitude_deg,
        longitude_deg=body.longitude_deg,
    )
    frame = ew.encode()
    gw = get_gateway()
    ok = gw.send_ew_report(ew)
    return {
        "status": "sent" if ok else "failed",
        "message_type": "J3.5 EW",
        "track_number": body.track_number,
        "frequency_mhz": ew.frequency_mhz,
        "emitter_type": ew.emitter_type,
        "aqpu_confidence": ew.aqpu_confidence,
        "hop_detected": ew.hop_detected,
        "frame_bytes": len(frame),
        "gateway_status": GatewayStatus(gw.status).name,
    }


# ── Status and Management ──────────────────────────────────────────────────────

@router.get("/link16/receive")
async def receive_messages():
    """Drain the RX queue — returns all J-messages received from the network."""
    gw = get_gateway()
    if hasattr(gw, "poll_receive"):
        gw.poll_receive()
    msgs = gw.receive_all()
    return {"status": "ok", "count": len(msgs), "messages": msgs}


@router.get("/link16/tracks")
async def get_tracks():
    """Current track table — all known contacts (Blue Force + surveillance)."""
    gw = get_gateway()
    table = gw.get_track_table()
    return {
        "status": "ok",
        "track_count": len(table),
        "tracks": [
            {"track_number": tn, "octal": oct(tn), **info}
            for tn, info in table.items()
        ],
    }


@router.get("/link16/status", response_model=StatusResponse)
async def gateway_status():
    """Gateway connection status and transmission statistics."""
    gw = get_gateway()
    s = gw.stats
    mode_name = GatewayMode(gw.mode).name.lower() if hasattr(gw, "mode") else "simulated"
    return StatusResponse(
        gateway_mode=mode_name,
        gateway_status=GatewayStatus(gw.status).name.lower(),
        our_stn=gw.our_stn,
        uptime_seconds=round(s.uptime_seconds, 1),
        messages_sent=s.messages_sent,
        messages_received=s.messages_received,
        bytes_sent=s.bytes_sent,
        bytes_received=s.bytes_received,
        crc_errors=s.crc_errors,
        send_errors=s.send_errors,
        ppli_sent=s.ppli_sent,
        tracks_sent=s.tracks_sent,
        ew_reports_sent=s.ew_reports_sent,
        missions_sent=s.missions_sent,
        track_table_size=len(gw.get_track_table()),
        aqpu_integration="J2.0+J3.0+J3.5+J7.0+J12.0",
    )


@router.post("/link16/configure")
async def configure_gateway(body: GatewayConfigRequest):
    """Reconfigure gateway. Disconnects current and creates new one."""
    if body.mode == "simulated":
        gw = SimulatedGateway(our_stn=body.our_stn)
    else:  # udp
        if not body.terminal_host:
            raise HTTPException(status_code=400, detail="terminal_host required for UDP mode")
        gw = UDPGateway(
            terminal_host=body.terminal_host,
            terminal_port=body.terminal_port,
            listen_port=body.listen_port,
            our_stn=body.our_stn,
            timeout_sec=body.timeout_sec,
        )
    set_gateway(gw)
    ok = gw.connect()
    return {
        "status": "connected" if ok else "error",
        "mode": body.mode,
        "our_stn": body.our_stn,
        "gateway_status": GatewayStatus(gw.status).name,
    }


@router.post("/link16/connect")
async def connect_gateway():
    """(Re)connect the current gateway."""
    gw = get_gateway()
    ok = gw.connect()
    return {"status": "connected" if ok else "error",
            "gateway_status": GatewayStatus(gw.status).name}


@router.post("/link16/disconnect")
async def disconnect_gateway():
    """Gracefully disconnect the gateway."""
    gw = get_gateway()
    gw.disconnect()
    return {"status": "disconnected"}


@router.get("/link16/capabilities")
async def capabilities():
    """Supported J-messages, transport modes, and AQPU integration points."""
    return {
        "standard": "NATO STANAG 5516 / MIL-STD-6016 (application layer)",
        "supported_j_messages": {
            "J0.0": "Network Time Reference — time synchronization",
            "J2.0": "PPLI — Precise Participant Location & Identification (Blue Force)",
            "J3.0": "Surveillance Track — air/ground contact reporting",
            "J3.5": "EW Report — electronic warfare emitter detection",
            "J7.0": "ACO — Airspace Control Order (ROZ/UAV deconfliction)",
            "J12.0": "Mission Assignment — tactical mission tasking",
        },
        "transport_modes": {
            "simulated": "In-memory loopback — testing, air-gap, no hardware needed",
            "udp": "Ethernet UDP to JTIDS/MIDS-LVT terminal (port 4173 JMTI)",
        },
        "aqpu_bridges": {
            "/aqpu/iff-bridge": "military.py IFF → J2.0 PPLI (Blue Force Tracking)",
            "/aqpu/threat-bridge": "defense.py threat → J3.0 Surveillance (COP)",
            "/aqpu/ew-bridge": "defense.py EW → J3.5 (NATO EW picture)",
        },
        "aqpu_formula": "P = cos²(2εθ) — encoded in aqpu_probability field of J3.0",
        "air_gap": True,
        "puf_iff": "Mode 4 validated via AQPU PUF certainty ≥ 0.95",
        "max_tracks": 32767,
        "coordinate_precision": "DMA int16 ≈ ±0.003° (≈330m at equator)",
        "nato_compatibility": {
            "stanag_4586": "Partial (application layer only, physical TDMA via terminal)",
            "stanag_5516": "J-message format compatible",
            "link16_physical": "Requires JTIDS/MIDS-LVT terminal hardware",
        },
    }
