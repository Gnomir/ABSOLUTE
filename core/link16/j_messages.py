"""
Link-16 J-Message Structures and Encoding
==========================================
NATO STANAG 5516 / MIL-STD-6016 application-layer encoding.

Implements:
  J0.0  — Network Time Reference
  J2.0  — PPLI (Precise Participant Location and Identification)
  J3.0  — Surveillance Track
  J3.5  — Electronic Warfare Report
  J7.0  — Airspace Control Order (simplified)
  J12.0 — Mission Assignment

Coordinate encoding:
  Latitude  → DMA int16:  range [-32768, 32767] = [-90°, +90°]
  Longitude → DMA int16:  range [-32768, 32767] = [-180°, +180°]

Altitude encoding:
  int16, unit = 25 feet, offset = 1000 ft
  stored = (altitude_ft + 1000) // 25  → range [-40, 4040] → feet [-1000, +100000]

Speed encoding:
  uint16, unit = 0.5 knots  → max 32767 = 16383.5 knots

Heading encoding:
  uint8, unit = 360/256 ≈ 1.406°/LSB  → 0..255

Track number encoding:
  5 octal digits (0..77777 octal = 0..32767 decimal), stored as uint16.

Message wire format (our TDI frame):
  [0:2]  msg_type (uint16, big-endian)
  [2:4]  frame_len (uint16, total bytes including header+checksum)
  [4:6]  seq_num (uint16, rolls over at 65535)
  [6:N]  payload (message-specific)
  [N:N+2] crc16 (CRC-CCITT over bytes [0:N])

Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET
"""
from __future__ import annotations

import math
import struct
import time
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional


# ── Enumerations ──────────────────────────────────────────────────────────────

class JMessageType(IntEnum):
    NETWORK_TIME     = 0x0000  # J0.0
    PPLI             = 0x0200  # J2.0
    SURVEILLANCE     = 0x0300  # J3.0
    ELECTRONIC_WAR   = 0x0305  # J3.5
    AIRSPACE         = 0x0700  # J7.0
    MISSION          = 0x0C00  # J12.0


class PlatformType(IntEnum):
    UNKNOWN          = 0
    FIGHTER          = 1
    BOMBER           = 2
    TRANSPORT        = 3
    HELICOPTER       = 4
    GROUND_VEHICLE   = 5
    SHIP             = 6
    UAV              = 7
    ROTARY_WING      = 8
    MISSILE          = 9
    SATELLITE        = 10
    SUBMARINE        = 11
    FIXED_WING       = 12
    GROUND_STATION   = 13


class EmitterCategory(IntEnum):
    UNKNOWN          = 0
    FRIEND           = 1
    ASSUMED_FRIEND   = 2
    NEUTRAL          = 3
    SUSPECT          = 4
    HOSTILE          = 5
    PENDING          = 6


class TrackQuality(IntEnum):
    """0=worst, 15=best (Link-16 standard scale)."""
    NO_TRACK         = 0
    POOR             = 3
    FAIR             = 7
    GOOD             = 11
    EXCELLENT        = 15


class NPG(IntEnum):
    """Network Participation Groups (common NPGs)."""
    PPLI_A           = 2    # Air platform PPLI
    PPLI_G           = 5    # Ground platform PPLI
    SURV_A           = 8    # Air surveillance
    SURV_G           = 9    # Ground surveillance
    EW               = 16   # Electronic warfare
    MISSION          = 27   # Mission assignment
    AIRSPACE         = 29   # Airspace control
    TIME_REF         = 1    # Network time reference


# ── Coordinate Helpers ────────────────────────────────────────────────────────

_LAT_SCALE  = 32767.0 / 90.0   # int16 units per degree latitude
_LON_SCALE  = 32767.0 / 180.0  # int16 units per degree longitude
_HEAD_SCALE = 256.0 / 360.0    # uint8 units per degree heading


def lat_to_dma(lat_deg: float) -> int:
    """Convert latitude degrees to DMA int16. Range: -90..+90 → -32767..+32767."""
    clamped = max(-90.0, min(90.0, lat_deg))
    return int(round(clamped * _LAT_SCALE))


def dma_to_lat(dma: int) -> float:
    """Convert DMA int16 back to latitude degrees."""
    return round(dma / _LAT_SCALE, 6)


def lon_to_dma(lon_deg: float) -> int:
    """Convert longitude degrees to DMA int16. Range: -180..+180 → -32767..+32767."""
    clamped = max(-180.0, min(180.0, lon_deg))
    return int(round(clamped * _LON_SCALE))


def dma_to_lon(dma: int) -> float:
    """Convert DMA int16 back to longitude degrees."""
    return round(dma / _LON_SCALE, 6)


def alt_to_link16(altitude_ft: float) -> int:
    """Altitude feet → Link-16 int16 (unit=25ft, offset=1000ft)."""
    clamped = max(-1000.0, min(100000.0, altitude_ft))
    return int(round((clamped + 1000.0) / 25.0))


def link16_to_alt(encoded: int) -> float:
    """Link-16 int16 → altitude feet."""
    return float(encoded * 25 - 1000)


def speed_to_link16(speed_kts: float) -> int:
    """Speed knots → uint16 (unit=0.5 kts)."""
    return int(round(max(0.0, min(16383.0, speed_kts)) * 2.0))


def link16_to_speed(encoded: int) -> float:
    """uint16 → speed knots."""
    return encoded * 0.5


def heading_to_link16(heading_deg: float) -> int:
    """Heading degrees → uint8 (unit≈1.406°)."""
    normalized = heading_deg % 360.0
    return int(round(normalized * _HEAD_SCALE)) & 0xFF


def link16_to_heading(encoded: int) -> float:
    """uint8 → heading degrees."""
    return round(encoded / _HEAD_SCALE, 1)


def encode_track_number(tn: int) -> int:
    """Validate and return track number (0–32767, 5 octal digits)."""
    if not 0 <= tn <= 32767:
        raise ValueError(f"Track number {tn} out of range 0–32767 (0–77777 octal)")
    return tn


def decode_track_number(raw: int) -> int:
    return raw & 0x7FFF


# ── CRC-CCITT ─────────────────────────────────────────────────────────────────

def _crc16(data: bytes) -> int:
    """CRC-CCITT (0xFFFF initial, 0x1021 poly) used in TDI frames."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


# ── Sequence counter (module-level, thread-safe enough for single process) ────

_seq = 0


def _next_seq() -> int:
    global _seq
    _seq = (_seq + 1) & 0xFFFF
    return _seq


def _pack_frame(msg_type: JMessageType, payload: bytes) -> bytes:
    """Pack payload into TDI wire frame."""
    header = struct.pack(">HHH", int(msg_type), 8 + len(payload), _next_seq())
    body = header + payload
    crc = _crc16(body)
    return body + struct.pack(">H", crc)


def _unpack_frame(data: bytes) -> tuple[int, int, int, bytes]:
    """Unpack TDI frame → (msg_type, frame_len, seq_num, payload)."""
    if len(data) < 8:
        raise ValueError("Frame too short")
    msg_type, frame_len, seq_num = struct.unpack_from(">HHH", data, 0)
    payload = data[6:frame_len - 2]
    recv_crc = struct.unpack_from(">H", data, frame_len - 2)[0]
    calc_crc = _crc16(data[:frame_len - 2])
    if recv_crc != calc_crc:
        raise ValueError(f"CRC mismatch: got {recv_crc:#06x}, expected {calc_crc:#06x}")
    return msg_type, frame_len, seq_num, payload


# ── J0.0 — Network Time Reference ─────────────────────────────────────────────

@dataclass
class J00NetworkTime:
    """
    J0.0 Network Time Reference.
    Synchronizes all network participants to a common time base.
    """
    j_time_ms: int = field(default_factory=lambda: int(time.time() * 1000) & 0xFFFFFFFF)
    epoch_seconds: float = field(default_factory=time.time)
    npg: int = NPG.TIME_REF

    _PAYLOAD_FMT = ">IId"  # j_time_ms (uint32) + epoch_seconds (double)
    _PAYLOAD_SIZE = struct.calcsize(_PAYLOAD_FMT)

    def encode(self) -> bytes:
        payload = struct.pack(self._PAYLOAD_FMT, self.j_time_ms, 0, self.epoch_seconds)
        return _pack_frame(JMessageType.NETWORK_TIME, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J00NetworkTime":
        _, _, _, payload = _unpack_frame(data)
        j_time_ms, _, epoch_sec = struct.unpack_from(cls._PAYLOAD_FMT, payload)
        return cls(j_time_ms=j_time_ms, epoch_seconds=epoch_sec)


# ── J2.0 — PPLI (Precise Participant Location and Identification) ─────────────

@dataclass
class J20PPLI:
    """
    J2.0 PPLI — Blue Force position and identification broadcast.
    Sent by each participant to announce its position to the network.
    Integration point: AQPU IFF output → J2.0 for NATO BFT.
    """
    track_number: int           # Source Track Number (STN), 0–32767
    latitude_deg: float         # WGS-84 latitude, -90..+90
    longitude_deg: float        # WGS-84 longitude, -180..+180
    altitude_ft: float          # Altitude in feet MSL
    speed_kts: float = 0.0      # Ground speed in knots
    heading_deg: float = 0.0    # True heading in degrees
    platform_type: PlatformType = PlatformType.UAV
    emitter_category: EmitterCategory = EmitterCategory.FRIEND
    iff_mode1: int = 0          # IFF Mode 1 code (octal 2-digit)
    iff_mode2: int = 0          # IFF Mode 2 code (octal 4-digit)
    iff_mode4_valid: bool = True # Mode 4 crypto validated
    quality: TrackQuality = TrackQuality.EXCELLENT
    npg: int = NPG.PPLI_A
    unit_id: str = ""           # Friendly unit identifier (for AQPU bridge)
    puf_cert: str = ""          # AQPU PUF certificate hash (first 16 chars)
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    # Wire format: big-endian
    # [0:2]  track_number (uint16)
    # [2:4]  lat_dma (int16)
    # [4:6]  lon_dma (int16)
    # [6:8]  alt_encoded (int16)
    # [8:10] speed_encoded (uint16)
    # [10]   heading_encoded (uint8)
    # [11]   platform_type (uint8)
    # [12]   emitter_category (uint8)
    # [13]   iff_mode1 (uint8)
    # [14:16] iff_mode2 (uint16)
    # [16]   flags: bit0=mode4_valid, bit1..7=quality
    # [17]   npg (uint8)
    # [18:22] timestamp_ms (uint32)
    # [22:38] unit_id (16 bytes UTF-8, zero-padded)
    # [38:54] puf_cert (16 bytes ASCII, zero-padded)
    _PAYLOAD_FMT = ">HhhhHBBBBHBBI"
    _PAYLOAD_SIZE = struct.calcsize(_PAYLOAD_FMT)

    def encode(self) -> bytes:
        flags = (int(self.iff_mode4_valid) & 0x01) | ((int(self.quality) & 0x0F) << 1)
        core = struct.pack(
            self._PAYLOAD_FMT,
            encode_track_number(self.track_number),
            lat_to_dma(self.latitude_deg),
            lon_to_dma(self.longitude_deg),
            alt_to_link16(self.altitude_ft),
            speed_to_link16(self.speed_kts),
            heading_to_link16(self.heading_deg),
            int(self.platform_type),
            int(self.emitter_category),
            self.iff_mode1 & 0xFF,
            self.iff_mode2 & 0xFFFF,
            flags,
            self.npg & 0xFF,
            self.timestamp_ms & 0xFFFFFFFF,
        )
        uid_bytes = self.unit_id.encode("utf-8")[:16].ljust(16, b"\x00")
        puf_bytes = self.puf_cert.encode("ascii")[:16].ljust(16, b"\x00")
        payload = core + uid_bytes + puf_bytes
        return _pack_frame(JMessageType.PPLI, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J20PPLI":
        _, _, _, payload = _unpack_frame(data)
        tn, lat_d, lon_d, alt_d, spd_d, hdg_d, plt, ec, m1, m2, flags, npg, ts = \
            struct.unpack_from(cls._PAYLOAD_FMT, payload, 0)
        off = struct.calcsize(cls._PAYLOAD_FMT)
        uid = payload[off:off + 16].rstrip(b"\x00").decode("utf-8", errors="replace")
        puf = payload[off + 16:off + 32].rstrip(b"\x00").decode("ascii", errors="replace")
        return cls(
            track_number=decode_track_number(tn),
            latitude_deg=dma_to_lat(lat_d),
            longitude_deg=dma_to_lon(lon_d),
            altitude_ft=link16_to_alt(alt_d),
            speed_kts=link16_to_speed(spd_d),
            heading_deg=link16_to_heading(hdg_d),
            platform_type=PlatformType(plt),
            emitter_category=EmitterCategory(ec),
            iff_mode1=m1,
            iff_mode2=m2,
            iff_mode4_valid=bool(flags & 0x01),
            quality=TrackQuality((flags >> 1) & 0x0F),
            npg=npg,
            timestamp_ms=ts,
            unit_id=uid,
            puf_cert=puf,
        )


# ── J3.0 — Surveillance Track ─────────────────────────────────────────────────

@dataclass
class J30SurveillanceTrack:
    """
    J3.0 Surveillance Track — reports detected air/ground/surface targets.
    Integration point: AQPU ISR / C-UAS output → J3.0 for NATO COP.
    """
    track_number: int           # Track number assigned to the contact
    latitude_deg: float
    longitude_deg: float
    altitude_ft: float
    speed_kts: float = 0.0
    heading_deg: float = 0.0
    platform_type: PlatformType = PlatformType.UAV
    emitter_category: EmitterCategory = EmitterCategory.HOSTILE
    quality: TrackQuality = TrackQuality.GOOD
    npg: int = NPG.SURV_A
    aqpu_probability: float = 0.0   # AQPU P=cos²(2εθ) confidence
    threat_score: float = 0.0       # 0..1 from AQPU threat detection
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    _PAYLOAD_FMT = ">HhhhhHBBBBId"
    _PAYLOAD_SIZE = struct.calcsize(_PAYLOAD_FMT)

    def encode(self) -> bytes:
        aqpu_enc = int(round(max(0.0, min(1.0, self.aqpu_probability)) * 65535))
        threat_enc = int(round(max(0.0, min(1.0, self.threat_score)) * 65535))
        payload = struct.pack(
            self._PAYLOAD_FMT,
            encode_track_number(self.track_number),
            lat_to_dma(self.latitude_deg),
            lon_to_dma(self.longitude_deg),
            alt_to_link16(self.altitude_ft),
            speed_to_link16(self.speed_kts),
            heading_to_link16(self.heading_deg),
            int(self.platform_type),
            int(self.emitter_category),
            int(self.quality),
            self.npg & 0xFF,
            self.timestamp_ms & 0xFFFFFFFF,
            self.aqpu_probability,
        ) + struct.pack(">H", threat_enc)
        return _pack_frame(JMessageType.SURVEILLANCE, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J30SurveillanceTrack":
        _, _, _, payload = _unpack_frame(data)
        tn, lat_d, lon_d, alt_d, spd_d, hdg_d, plt, ec, q, npg, ts, aqpu_p = \
            struct.unpack_from(cls._PAYLOAD_FMT, payload, 0)
        off = struct.calcsize(cls._PAYLOAD_FMT)
        threat_enc = struct.unpack_from(">H", payload, off)[0]
        return cls(
            track_number=decode_track_number(tn),
            latitude_deg=dma_to_lat(lat_d),
            longitude_deg=dma_to_lon(lon_d),
            altitude_ft=link16_to_alt(alt_d),
            speed_kts=link16_to_speed(spd_d),
            heading_deg=link16_to_heading(hdg_d),
            platform_type=PlatformType(plt),
            emitter_category=EmitterCategory(ec),
            quality=TrackQuality(q),
            npg=npg,
            timestamp_ms=ts,
            aqpu_probability=round(aqpu_p, 8),
            threat_score=round(threat_enc / 65535.0, 6),
        )


# ── J3.5 — Electronic Warfare Report ──────────────────────────────────────────

@dataclass
class J35ElectronicWarfare:
    """
    J3.5 EW Report — emitter detection, jamming, frequency hopping intel.
    Integration point: AQPU ECM / EW output, Deinterleaver → J3.5 for NATO EW picture.
    """
    track_number: int
    latitude_deg: float
    longitude_deg: float
    frequency_mhz: float        # Detected/jammed frequency in MHz
    bandwidth_mhz: float = 0.0  # Signal bandwidth
    js_ratio_db: float = 0.0    # Jamming-to-Signal ratio in dB
    emitter_type: str = "UNKNOWN"   # e.g. "ORLAN_10", "ZALA", "GPS_JAMMER"
    aqpu_confidence: float = 0.0    # AQPU detection confidence
    hop_detected: bool = False       # Frequency hopping detected
    hop_rate_hz: float = 0.0        # Hops per second (if detected)
    npg: int = NPG.EW
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    _EMITTER_LEN = 16
    _CORE_FMT = ">HhhddddBdI"

    def encode(self) -> bytes:
        emitter_bytes = self.emitter_type.encode("ascii")[:self._EMITTER_LEN].ljust(
            self._EMITTER_LEN, b"\x00"
        )
        flags = int(self.hop_detected) & 0x01
        core = struct.pack(
            self._CORE_FMT,
            encode_track_number(self.track_number),
            lat_to_dma(self.latitude_deg),
            lon_to_dma(self.longitude_deg),
            self.frequency_mhz,
            self.bandwidth_mhz,
            self.js_ratio_db,
            self.aqpu_confidence,
            flags,
            self.hop_rate_hz,
            self.timestamp_ms & 0xFFFFFFFF,
        )
        payload = core + emitter_bytes
        return _pack_frame(JMessageType.ELECTRONIC_WAR, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J35ElectronicWarfare":
        _, _, _, payload = _unpack_frame(data)
        core_size = struct.calcsize(cls._CORE_FMT)
        tn, lat_d, lon_d, freq, bw, js, conf, flags, hop_rate, ts = \
            struct.unpack_from(cls._CORE_FMT, payload, 0)
        emitter = payload[core_size:core_size + cls._EMITTER_LEN].rstrip(b"\x00").decode(
            "ascii", errors="replace"
        )
        return cls(
            track_number=decode_track_number(tn),
            latitude_deg=dma_to_lat(lat_d),
            longitude_deg=dma_to_lon(lon_d),
            frequency_mhz=freq,
            bandwidth_mhz=bw,
            js_ratio_db=js,
            aqpu_confidence=conf,
            hop_detected=bool(flags & 0x01),
            hop_rate_hz=hop_rate,
            timestamp_ms=ts,
            emitter_type=emitter,
        )


# ── J7.0 — Airspace Control Order ─────────────────────────────────────────────

@dataclass
class J70AirspaceControl:
    """
    J7.0 ACO — Airspace Control Order (simplified).
    Defines ROZ (Restricted Operating Zones) for UAV/drone operations.
    Integration point: AQPU Swarm Coordination → airspace deconfliction.
    """
    control_number: int         # ACO serial number
    latitude_deg: float         # Center of controlled airspace
    longitude_deg: float
    radius_km: float            # Radius of zone
    alt_floor_ft: float         # Altitude floor
    alt_ceiling_ft: float       # Altitude ceiling
    zone_type: str = "ROZ"      # ROZ / CFL / MEA / ADIZ
    controlling_unit: str = ""  # Unit controlling this airspace
    valid_from_ms: int = field(default_factory=lambda: int(time.time() * 1000))
    valid_to_ms: int = 0
    npg: int = NPG.AIRSPACE

    _ZONE_LEN = 8
    _UNIT_LEN = 16
    _CORE_FMT = ">HhhdddII"

    def encode(self) -> bytes:
        zone_bytes = self.zone_type.encode("ascii")[:self._ZONE_LEN].ljust(
            self._ZONE_LEN, b"\x00"
        )
        unit_bytes = self.controlling_unit.encode("utf-8")[:self._UNIT_LEN].ljust(
            self._UNIT_LEN, b"\x00"
        )
        core = struct.pack(
            self._CORE_FMT,
            self.control_number & 0xFFFF,
            lat_to_dma(self.latitude_deg),
            lon_to_dma(self.longitude_deg),
            self.radius_km,
            self.alt_floor_ft,
            self.alt_ceiling_ft,
            self.valid_from_ms & 0xFFFFFFFF,
            self.valid_to_ms & 0xFFFFFFFF,
        )
        payload = core + zone_bytes + unit_bytes
        return _pack_frame(JMessageType.AIRSPACE, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J70AirspaceControl":
        _, _, _, payload = _unpack_frame(data)
        core_size = struct.calcsize(cls._CORE_FMT)
        cn, lat_d, lon_d, radius, floor_ft, ceil_ft, valid_from, valid_to = \
            struct.unpack_from(cls._CORE_FMT, payload, 0)
        zone = payload[core_size:core_size + cls._ZONE_LEN].rstrip(b"\x00").decode("ascii")
        unit = payload[core_size + cls._ZONE_LEN:core_size + cls._ZONE_LEN + cls._UNIT_LEN
                       ].rstrip(b"\x00").decode("utf-8", errors="replace")
        return cls(
            control_number=cn,
            latitude_deg=dma_to_lat(lat_d),
            longitude_deg=dma_to_lon(lon_d),
            radius_km=radius,
            alt_floor_ft=floor_ft,
            alt_ceiling_ft=ceil_ft,
            zone_type=zone,
            controlling_unit=unit,
            valid_from_ms=valid_from,
            valid_to_ms=valid_to,
        )


# ── J12.0 — Mission Assignment ────────────────────────────────────────────────

@dataclass
class J120MissionAssignment:
    """
    J12.0 Mission Assignment — tactical mission tasking.
    Integration point: AQPU Safe Route Optimizer → mission broadcast.
    """
    mission_number: int         # Unique mission serial
    assigned_tn: int            # Track number of assigned unit
    target_tn: int              # Track number of target (if applicable)
    target_lat_deg: float       # Target position
    target_lon_deg: float
    target_alt_ft: float = 0.0
    mission_type: str = "PATROL"    # PATROL / STRIKE / RECON / ESCORT / INTERCEPT
    route_score: float = 0.0    # AQPU safe route amplitude score
    aqpu_confidence: float = 0.0
    priority: int = 5           # 1=highest, 15=lowest
    npg: int = NPG.MISSION
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    _MISSION_LEN = 12
    _CORE_FMT = ">HHHhhhddBI"

    def encode(self) -> bytes:
        mission_bytes = self.mission_type.encode("ascii")[:self._MISSION_LEN].ljust(
            self._MISSION_LEN, b"\x00"
        )
        core = struct.pack(
            self._CORE_FMT,
            self.mission_number & 0xFFFF,
            encode_track_number(self.assigned_tn),
            encode_track_number(self.target_tn) if self.target_tn else 0,
            lat_to_dma(self.target_lat_deg),
            lon_to_dma(self.target_lon_deg),
            alt_to_link16(self.target_alt_ft),
            self.route_score,
            self.aqpu_confidence,
            self.priority & 0x0F,
            self.timestamp_ms & 0xFFFFFFFF,
        )
        payload = core + mission_bytes
        return _pack_frame(JMessageType.MISSION, payload)

    @classmethod
    def decode(cls, data: bytes) -> "J120MissionAssignment":
        _, _, _, payload = _unpack_frame(data)
        core_size = struct.calcsize(cls._CORE_FMT)
        mn, atn, ttn, tlat, tlon, talt, rs, conf, pri, ts = \
            struct.unpack_from(cls._CORE_FMT, payload, 0)
        mtype = payload[core_size:core_size + cls._MISSION_LEN].rstrip(b"\x00").decode(
            "ascii", errors="replace"
        )
        return cls(
            mission_number=mn,
            assigned_tn=decode_track_number(atn),
            target_tn=decode_track_number(ttn),
            target_lat_deg=dma_to_lat(tlat),
            target_lon_deg=dma_to_lon(tlon),
            target_alt_ft=link16_to_alt(talt),
            route_score=rs,
            aqpu_confidence=conf,
            priority=pri,
            timestamp_ms=ts,
            mission_type=mtype,
        )
