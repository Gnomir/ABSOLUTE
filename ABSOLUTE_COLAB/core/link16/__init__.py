"""
core/link16 — Link-16 / MIDS Tactical Data Link Integration
============================================================
NATO STANAG 5516 / MIL-STD-6016 compatible J-message adapter.

Architecture:
  J-Messages (j_messages.py)   — J0.0 / J2.0 / J3.0 / J3.5 / J7.0 / J12.0
  Gateway    (gateway.py)      — Simulated / UDP (JMTI) / Serial (RS-422)
  AQPU Bridge                  — Converts AQPU IFF/ISR/EW outputs → J-messages

Classification: ULTRA-SECRET | Author: Mironov Mykhailo Viktorovych
"""
from core.link16.j_messages import (
    JMessageType,
    PlatformType,
    EmitterCategory,
    TrackQuality,
    J00NetworkTime,
    J20PPLI,
    J30SurveillanceTrack,
    J35ElectronicWarfare,
    J70AirspaceControl,
    J120MissionAssignment,
    encode_track_number,
    decode_track_number,
    lat_to_dma,
    lon_to_dma,
    dma_to_lat,
    dma_to_lon,
)
from core.link16.gateway import (
    GatewayMode,
    GatewayStatus,
    Link16Gateway,
    SimulatedGateway,
    UDPGateway,
    get_gateway,
    reset_gateway,
)

__all__ = [
    "JMessageType", "PlatformType", "EmitterCategory", "TrackQuality",
    "J00NetworkTime", "J20PPLI", "J30SurveillanceTrack",
    "J35ElectronicWarfare", "J70AirspaceControl", "J120MissionAssignment",
    "encode_track_number", "decode_track_number",
    "lat_to_dma", "lon_to_dma", "dma_to_lat", "dma_to_lon",
    "GatewayMode", "GatewayStatus", "Link16Gateway",
    "SimulatedGateway", "UDPGateway",
    "get_gateway", "reset_gateway",
]
