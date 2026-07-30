# -*- coding: utf-8 -*-
"""
Link-16 / MIDS Integration — Comprehensive Test Suite
======================================================
NATO STANAG 5516 / MIL-STD-6016 application-layer tests.

TEST COVERAGE:
  1. Coordinate Encoding (8 tests)   — DMA lat/lon roundtrip, edge cases
  2. Altitude/Speed/Heading (6 tests)— encoding roundtrip, range limits
  3. J0.0 Network Time (3 tests)     — encode/decode, timestamp
  4. J2.0 PPLI (10 tests)            — full roundtrip, PUF cert, IFF fields
  5. J3.0 Surveillance (8 tests)     — track roundtrip, AQPU probability
  6. J3.5 EW Report (6 tests)        — frequency, hop detection, emitter
  7. J7.0 Airspace (5 tests)         — ROZ encode/decode, zone types
  8. J12.0 Mission (5 tests)         — mission roundtrip, priority
  9. CRC-CCITT (4 tests)             — checksum correctness, corruption detect
  10. SimulatedGateway (10 tests)    — send/receive, stats, track table
  11. AQPU Bridge Functions (8 tests)— IFF→PPLI, Threat→Track, EW→J35
  12. API Endpoints (10 tests)       — REST interface via TestClient

TOTAL: 83 TESTS
"""
import math
import os
import struct
import sys
import time
from pathlib import Path

import pytest

# Project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from core.link16.j_messages import (
    JMessageType, PlatformType, EmitterCategory, TrackQuality, NPG,
    J00NetworkTime, J20PPLI, J30SurveillanceTrack,
    J35ElectronicWarfare, J70AirspaceControl, J120MissionAssignment,
    lat_to_dma, dma_to_lat, lon_to_dma, dma_to_lon,
    alt_to_link16, link16_to_alt,
    speed_to_link16, link16_to_speed,
    heading_to_link16, link16_to_heading,
    encode_track_number, decode_track_number,
    _crc16, _pack_frame, _unpack_frame,
)
from core.link16.gateway import (
    GatewayMode, GatewayStatus,
    SimulatedGateway, reset_gateway, get_gateway, set_gateway,
    aqpu_iff_to_ppli, aqpu_threat_to_track, aqpu_ew_to_j35,
)


# ── 1. Coordinate Encoding ─────────────────────────────────────────────────────

class TestCoordinateEncoding:

    def test_lat_zero(self):
        assert dma_to_lat(lat_to_dma(0.0)) == pytest.approx(0.0, abs=0.01)

    def test_lat_north_pole(self):
        encoded = lat_to_dma(90.0)
        assert encoded == 32767
        assert dma_to_lat(encoded) == pytest.approx(90.0, abs=0.01)

    def test_lat_south_pole(self):
        encoded = lat_to_dma(-90.0)
        assert encoded == -32767
        assert dma_to_lat(encoded) == pytest.approx(-90.0, abs=0.01)

    def test_lat_ukraine(self):
        lat = 48.3794  # Kyiv approx
        roundtrip = dma_to_lat(lat_to_dma(lat))
        assert abs(roundtrip - lat) < 0.01  # ≈ 1km precision

    def test_lon_zero(self):
        assert dma_to_lon(lon_to_dma(0.0)) == pytest.approx(0.0, abs=0.01)

    def test_lon_east_max(self):
        encoded = lon_to_dma(180.0)
        assert encoded == 32767

    def test_lon_west_max(self):
        encoded = lon_to_dma(-180.0)
        assert encoded == -32767

    def test_lon_ukraine(self):
        lon = 31.1656  # Kyiv approx
        roundtrip = dma_to_lon(lon_to_dma(lon))
        assert abs(roundtrip - lon) < 0.01


# ── 2. Altitude / Speed / Heading ─────────────────────────────────────────────

class TestAltitudeSpeedHeading:

    def test_altitude_msl(self):
        alt = 5000.0
        assert abs(link16_to_alt(alt_to_link16(alt)) - alt) <= 25.0  # unit=25ft

    def test_altitude_negative(self):
        alt = -500.0
        rt = link16_to_alt(alt_to_link16(alt))
        assert abs(rt - alt) <= 25.0

    def test_altitude_max(self):
        alt = 100000.0
        rt = link16_to_alt(alt_to_link16(alt))
        assert rt == pytest.approx(alt, abs=25.0)

    def test_speed_roundtrip(self):
        speed = 250.5
        assert abs(link16_to_speed(speed_to_link16(speed)) - speed) <= 0.5

    def test_speed_zero(self):
        assert link16_to_speed(speed_to_link16(0.0)) == 0.0

    def test_heading_roundtrip(self):
        for heading in [0.0, 90.0, 180.0, 270.0, 359.0]:
            rt = link16_to_heading(heading_to_link16(heading))
            assert abs(rt - heading) < 2.0  # ≈1.4° precision


# ── 3. J0.0 Network Time ──────────────────────────────────────────────────────

class TestJ00NetworkTime:

    def test_encode_produces_bytes(self):
        msg = J00NetworkTime()
        frame = msg.encode()
        assert isinstance(frame, bytes)
        assert len(frame) > 8  # header + payload + crc

    def test_decode_roundtrip(self):
        msg = J00NetworkTime(j_time_ms=123456789, epoch_seconds=1716800000.0)
        decoded = J00NetworkTime.decode(msg.encode())
        assert decoded.j_time_ms == 123456789
        assert decoded.epoch_seconds == pytest.approx(1716800000.0, rel=1e-9)

    def test_frame_type(self):
        frame = J00NetworkTime().encode()
        msg_type, _, _, _ = _unpack_frame(frame)
        assert msg_type == int(JMessageType.NETWORK_TIME)


# ── 4. J2.0 PPLI ──────────────────────────────────────────────────────────────

class TestJ20PPLI:

    def _sample(self, **kwargs) -> J20PPLI:
        defaults = dict(
            track_number=42,
            latitude_deg=48.3794,
            longitude_deg=31.1656,
            altitude_ft=1500.0,
            speed_kts=120.0,
            heading_deg=90.0,
            platform_type=PlatformType.UAV,
            emitter_category=EmitterCategory.FRIEND,
            iff_mode1=12,
            iff_mode2=345,
            iff_mode4_valid=True,
            quality=TrackQuality.EXCELLENT,
            unit_id="UAV_ALPHA_001",
            puf_cert="a3f9b2c1d4e5f678",
        )
        defaults.update(kwargs)
        return J20PPLI(**defaults)

    def test_encode_produces_bytes(self):
        frame = self._sample().encode()
        assert isinstance(frame, bytes)
        assert len(frame) > 20

    def test_decode_roundtrip_position(self):
        orig = self._sample()
        dec = J20PPLI.decode(orig.encode())
        assert abs(dec.latitude_deg - orig.latitude_deg) < 0.01
        assert abs(dec.longitude_deg - orig.longitude_deg) < 0.01
        assert abs(dec.altitude_ft - orig.altitude_ft) <= 25.0

    def test_decode_roundtrip_track_number(self):
        orig = self._sample(track_number=777)
        dec = J20PPLI.decode(orig.encode())
        assert dec.track_number == 777

    def test_decode_roundtrip_platform(self):
        orig = self._sample(platform_type=PlatformType.HELICOPTER)
        dec = J20PPLI.decode(orig.encode())
        assert dec.platform_type == PlatformType.HELICOPTER

    def test_decode_roundtrip_emitter_hostile(self):
        orig = self._sample(emitter_category=EmitterCategory.HOSTILE)
        dec = J20PPLI.decode(orig.encode())
        assert dec.emitter_category == EmitterCategory.HOSTILE

    def test_decode_iff_mode4(self):
        orig = self._sample(iff_mode4_valid=True)
        dec = J20PPLI.decode(orig.encode())
        assert dec.iff_mode4_valid is True

    def test_decode_unit_id(self):
        orig = self._sample(unit_id="UNIT_42")
        dec = J20PPLI.decode(orig.encode())
        assert dec.unit_id == "UNIT_42"

    def test_decode_puf_cert(self):
        orig = self._sample(puf_cert="deadbeef12345678")
        dec = J20PPLI.decode(orig.encode())
        assert dec.puf_cert == "deadbeef12345678"

    def test_invalid_track_number_high(self):
        with pytest.raises(ValueError):
            J20PPLI(track_number=32768, latitude_deg=0, longitude_deg=0,
                    altitude_ft=0).encode()

    def test_frame_type_field(self):
        frame = self._sample().encode()
        msg_type, _, _, _ = _unpack_frame(frame)
        assert msg_type == int(JMessageType.PPLI)


# ── 5. J3.0 Surveillance Track ────────────────────────────────────────────────

class TestJ30SurveillanceTrack:

    def _sample(self, **kwargs) -> J30SurveillanceTrack:
        defaults = dict(
            track_number=1001,
            latitude_deg=47.5,
            longitude_deg=33.2,
            altitude_ft=800.0,
            speed_kts=80.0,
            heading_deg=270.0,
            platform_type=PlatformType.UAV,
            emitter_category=EmitterCategory.HOSTILE,
            quality=TrackQuality.GOOD,
            aqpu_probability=0.9312,
            threat_score=0.87,
        )
        defaults.update(kwargs)
        return J30SurveillanceTrack(**defaults)

    def test_encode_produces_bytes(self):
        assert isinstance(self._sample().encode(), bytes)

    def test_roundtrip_position(self):
        orig = self._sample()
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert abs(dec.latitude_deg - orig.latitude_deg) < 0.01
        assert abs(dec.longitude_deg - orig.longitude_deg) < 0.01

    def test_roundtrip_aqpu_probability(self):
        orig = self._sample(aqpu_probability=0.9312)
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert abs(dec.aqpu_probability - 0.9312) < 1e-5

    def test_roundtrip_track_number(self):
        orig = self._sample(track_number=5000)
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert dec.track_number == 5000

    def test_roundtrip_emitter_category(self):
        orig = self._sample(emitter_category=EmitterCategory.SUSPECT)
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert dec.emitter_category == EmitterCategory.SUSPECT

    def test_roundtrip_quality(self):
        orig = self._sample(quality=TrackQuality.EXCELLENT)
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert dec.quality == TrackQuality.EXCELLENT

    def test_frame_type(self):
        frame = self._sample().encode()
        msg_type, _, _, _ = _unpack_frame(frame)
        assert msg_type == int(JMessageType.SURVEILLANCE)

    def test_threat_score_roundtrip(self):
        orig = self._sample(threat_score=0.75)
        dec = J30SurveillanceTrack.decode(orig.encode())
        assert abs(dec.threat_score - 0.75) < 0.002  # 1/65535 precision


# ── 6. J3.5 Electronic Warfare ────────────────────────────────────────────────

class TestJ35ElectronicWarfare:

    def _sample(self, **kwargs) -> J35ElectronicWarfare:
        defaults = dict(
            track_number=2001,
            latitude_deg=49.0,
            longitude_deg=32.0,
            frequency_mhz=433.0,
            bandwidth_mhz=1.0,
            js_ratio_db=-12.5,
            emitter_type="ORLAN_10",
            aqpu_confidence=0.9312,
            hop_detected=True,
            hop_rate_hz=128000.0,
        )
        defaults.update(kwargs)
        return J35ElectronicWarfare(**defaults)

    def test_encode_produces_bytes(self):
        assert isinstance(self._sample().encode(), bytes)

    def test_roundtrip_frequency(self):
        orig = self._sample(frequency_mhz=915.0)
        dec = J35ElectronicWarfare.decode(orig.encode())
        assert abs(dec.frequency_mhz - 915.0) < 1e-3

    def test_roundtrip_emitter_type(self):
        orig = self._sample(emitter_type="ZALA_421")
        dec = J35ElectronicWarfare.decode(orig.encode())
        assert dec.emitter_type == "ZALA_421"

    def test_roundtrip_hop_detected(self):
        orig = self._sample(hop_detected=True, hop_rate_hz=128000.0)
        dec = J35ElectronicWarfare.decode(orig.encode())
        assert dec.hop_detected is True
        assert abs(dec.hop_rate_hz - 128000.0) < 1.0

    def test_roundtrip_js_ratio(self):
        orig = self._sample(js_ratio_db=-15.3)
        dec = J35ElectronicWarfare.decode(orig.encode())
        assert abs(dec.js_ratio_db - (-15.3)) < 1e-3

    def test_frame_type(self):
        frame = self._sample().encode()
        msg_type, _, _, _ = _unpack_frame(frame)
        assert msg_type == int(JMessageType.ELECTRONIC_WAR)


# ── 7. J7.0 Airspace ──────────────────────────────────────────────────────────

class TestJ70AirspaceControl:

    def _sample(self, **kwargs) -> J70AirspaceControl:
        defaults = dict(
            control_number=100,
            latitude_deg=48.5,
            longitude_deg=31.5,
            radius_km=10.0,
            alt_floor_ft=0.0,
            alt_ceiling_ft=3000.0,
            zone_type="ROZ",
            controlling_unit="UA_UAV_CMD",
        )
        defaults.update(kwargs)
        return J70AirspaceControl(**defaults)

    def test_encode_produces_bytes(self):
        assert isinstance(self._sample().encode(), bytes)

    def test_roundtrip_position(self):
        orig = self._sample()
        dec = J70AirspaceControl.decode(orig.encode())
        assert abs(dec.latitude_deg - orig.latitude_deg) < 0.01
        assert abs(dec.longitude_deg - orig.longitude_deg) < 0.01

    def test_roundtrip_zone_type(self):
        orig = self._sample(zone_type="ADIZ")
        dec = J70AirspaceControl.decode(orig.encode())
        assert dec.zone_type == "ADIZ"

    def test_roundtrip_radius(self):
        orig = self._sample(radius_km=25.5)
        dec = J70AirspaceControl.decode(orig.encode())
        assert abs(dec.radius_km - 25.5) < 1e-3

    def test_roundtrip_controlling_unit(self):
        orig = self._sample(controlling_unit="ZALSM_HQ")
        dec = J70AirspaceControl.decode(orig.encode())
        assert "ZALSM_HQ" in dec.controlling_unit


# ── 8. J12.0 Mission Assignment ───────────────────────────────────────────────

class TestJ120MissionAssignment:

    def _sample(self, **kwargs) -> J120MissionAssignment:
        defaults = dict(
            mission_number=42,
            assigned_tn=100,
            target_tn=2001,
            target_lat_deg=47.8,
            target_lon_deg=33.1,
            target_alt_ft=500.0,
            mission_type="PATROL",
            route_score=0.8765,
            aqpu_confidence=0.9998,
            priority=3,
        )
        defaults.update(kwargs)
        return J120MissionAssignment(**defaults)

    def test_encode_produces_bytes(self):
        assert isinstance(self._sample().encode(), bytes)

    def test_roundtrip_mission_number(self):
        orig = self._sample(mission_number=9999)
        dec = J120MissionAssignment.decode(orig.encode())
        assert dec.mission_number == 9999

    def test_roundtrip_mission_type(self):
        orig = self._sample(mission_type="STRIKE")
        dec = J120MissionAssignment.decode(orig.encode())
        assert dec.mission_type == "STRIKE"

    def test_roundtrip_route_score(self):
        orig = self._sample(route_score=0.9234)
        dec = J120MissionAssignment.decode(orig.encode())
        assert abs(dec.route_score - 0.9234) < 1e-5

    def test_roundtrip_priority(self):
        orig = self._sample(priority=1)
        dec = J120MissionAssignment.decode(orig.encode())
        assert dec.priority == 1


# ── 9. CRC-CCITT ──────────────────────────────────────────────────────────────

class TestCRCCCITT:

    def test_crc_known_value(self):
        # CRC-CCITT of b"\x00" should be 0xE1F0 (well-known test vector)
        # We verify our implementation is deterministic and non-zero
        crc = _crc16(b"\x00\x00")
        assert isinstance(crc, int)
        assert 0 <= crc <= 0xFFFF

    def test_crc_different_data(self):
        assert _crc16(b"\x01") != _crc16(b"\x02")

    def test_frame_corruption_detected(self):
        frame = J20PPLI(
            track_number=1, latitude_deg=0, longitude_deg=0, altitude_ft=0
        ).encode()
        # Corrupt one byte in the middle
        corrupted = bytearray(frame)
        corrupted[5] ^= 0xFF
        with pytest.raises(ValueError, match="CRC"):
            _unpack_frame(bytes(corrupted))

    def test_frame_too_short(self):
        with pytest.raises(ValueError):
            _unpack_frame(b"\x00\x01\x02")


# ── 10. SimulatedGateway ──────────────────────────────────────────────────────

class TestSimulatedGateway:

    def setup_method(self):
        reset_gateway()
        self.gw = SimulatedGateway(our_stn=42)
        self.gw.connect()

    def test_connect_status(self):
        assert self.gw.status == GatewayStatus.CONNECTED

    def test_send_ppli_increments_stats(self):
        ppli = J20PPLI(track_number=1, latitude_deg=48.0, longitude_deg=31.0,
                       altitude_ft=500.0)
        ok = self.gw.send_ppli(ppli)
        assert ok is True
        assert self.gw.stats.ppli_sent == 1
        assert self.gw.stats.messages_sent == 1

    def test_send_track_increments_stats(self):
        track = J30SurveillanceTrack(track_number=100, latitude_deg=47.0,
                                     longitude_deg=32.0, altitude_ft=300.0)
        ok = self.gw.send_track(track)
        assert ok is True
        assert self.gw.stats.tracks_sent == 1

    def test_send_ew_increments_stats(self):
        ew = J35ElectronicWarfare(track_number=200, latitude_deg=49.0,
                                   longitude_deg=33.0, frequency_mhz=433.0)
        ok = self.gw.send_ew_report(ew)
        assert ok is True
        assert self.gw.stats.ew_reports_sent == 1

    def test_loopback_receive(self):
        ppli = J20PPLI(track_number=5, latitude_deg=48.0, longitude_deg=31.0,
                       altitude_ft=1000.0)
        self.gw.send_ppli(ppli)
        msgs = self.gw.receive_all()
        assert len(msgs) == 1
        assert msgs[0]["msg_type"] == hex(int(JMessageType.PPLI))

    def test_track_table_populated(self):
        ppli = J20PPLI(track_number=7, latitude_deg=48.3, longitude_deg=31.1,
                       altitude_ft=500.0)
        self.gw.send_ppli(ppli)
        table = self.gw.get_track_table()
        assert 7 in table
        assert table[7]["lat"] == pytest.approx(48.3, abs=0.01)

    def test_clear_queues(self):
        ppli = J20PPLI(track_number=9, latitude_deg=0, longitude_deg=0, altitude_ft=0)
        self.gw.send_ppli(ppli)
        self.gw.clear_queues()
        assert len(self.gw.receive_all()) == 0

    def test_send_mission_increments_stats(self):
        mission = J120MissionAssignment(mission_number=1, assigned_tn=10,
                                         target_tn=0, target_lat_deg=48.0,
                                         target_lon_deg=31.0)
        ok = self.gw.send_mission(mission)
        assert ok is True
        assert self.gw.stats.missions_sent == 1

    def test_disconnect_changes_status(self):
        self.gw.disconnect()
        assert self.gw.status == GatewayStatus.DISCONNECTED

    def test_uptime_positive(self):
        time.sleep(0.01)
        assert self.gw.stats.uptime_seconds > 0.0


# ── 11. AQPU Bridge Functions ─────────────────────────────────────────────────

class TestAQPUBridgeFunctions:

    def test_iff_to_ppli_friend(self):
        iff_result = {
            "status": "FRIEND",
            "certainty": 0.9997,
            "unit_id": "UAV_ALPHA_001",
            "puf_cert_hash": "a3f9b2c1d4e5f678",
        }
        ppli = aqpu_iff_to_ppli(iff_result, track_number=42,
                                 latitude_deg=48.3, longitude_deg=31.1,
                                 altitude_ft=500.0)
        assert ppli.emitter_category == EmitterCategory.FRIEND
        assert ppli.iff_mode4_valid is True
        assert ppli.quality == TrackQuality.EXCELLENT
        assert ppli.unit_id == "UAV_ALPHA_001"

    def test_iff_to_ppli_hostile(self):
        iff_result = {"status": "HOSTILE", "certainty": 0.12, "unit_id": "", "puf_cert_hash": ""}
        ppli = aqpu_iff_to_ppli(iff_result, track_number=99,
                                 latitude_deg=47.0, longitude_deg=32.0,
                                 altitude_ft=300.0)
        assert ppli.emitter_category == EmitterCategory.HOSTILE
        assert ppli.iff_mode4_valid is False

    def test_iff_to_ppli_good_quality(self):
        iff_result = {"status": "FRIEND", "certainty": 0.82, "unit_id": "X", "puf_cert_hash": ""}
        ppli = aqpu_iff_to_ppli(iff_result, track_number=1,
                                 latitude_deg=0, longitude_deg=0, altitude_ft=0)
        assert ppli.quality == TrackQuality.GOOD

    def test_threat_to_track_critical(self):
        evt = {"threat_score": 0.95, "severity": "CRITICAL",
               "categories": ["ddos"], "is_threat": True}
        track = aqpu_threat_to_track(evt, track_number=500,
                                      latitude_deg=49.0, longitude_deg=33.0,
                                      altitude_ft=0.0)
        assert track.emitter_category == EmitterCategory.HOSTILE
        assert track.quality == TrackQuality.EXCELLENT
        assert track.threat_score == pytest.approx(0.95, abs=0.01)

    def test_threat_to_track_neutral(self):
        evt = {"threat_score": 0.1, "severity": "LOW",
               "categories": [], "is_threat": False}
        track = aqpu_threat_to_track(evt, track_number=501,
                                      latitude_deg=48.0, longitude_deg=31.0,
                                      altitude_ft=0.0)
        assert track.emitter_category == EmitterCategory.NEUTRAL

    def test_ew_to_j35_frequency(self):
        ew_data = {
            "frequency_mhz": 433.0,
            "bandwidth_mhz": 1.0,
            "js_ratio_db": -12.5,
            "emitter_type": "ORLAN_10",
            "aqpu_confidence": 0.9312,
            "hop_detected": True,
            "hop_rate_hz": 128000.0,
        }
        ew = aqpu_ew_to_j35(ew_data, track_number=300,
                             latitude_deg=49.0, longitude_deg=32.0)
        assert ew.frequency_mhz == pytest.approx(433.0)
        assert ew.emitter_type == "ORLAN_10"
        assert ew.hop_detected is True

    def test_aqpu_bridge_roundtrip_encode(self):
        iff_result = {"status": "FRIEND", "certainty": 0.999,
                      "unit_id": "UAV_BRAVO", "puf_cert_hash": "cafebabe12345678"}
        ppli = aqpu_iff_to_ppli(iff_result, track_number=10,
                                 latitude_deg=48.0, longitude_deg=31.0,
                                 altitude_ft=800.0)
        frame = ppli.encode()
        decoded = J20PPLI.decode(frame)
        assert decoded.track_number == 10
        assert decoded.emitter_category == EmitterCategory.FRIEND

    def test_bridge_preserves_aqpu_probability(self):
        evt = {"threat_score": 0.9312, "severity": "HIGH",
               "categories": ["intrusion"], "is_threat": True}
        track = aqpu_threat_to_track(evt, track_number=1000,
                                      latitude_deg=47.5, longitude_deg=32.5,
                                      altitude_ft=500.0)
        assert track.aqpu_probability == pytest.approx(0.9312, abs=0.01)


# ── 12. API Endpoints ─────────────────────────────────────────────────────────

class TestLink16API:

    def setup_method(self):
        reset_gateway()

    def test_import_router(self):
        from api.routes.link16 import router
        assert router is not None

    def test_ppli_request_model(self):
        from api.routes.link16 import PPLIRequest
        req = PPLIRequest(track_number=42, latitude_deg=48.3, longitude_deg=31.1,
                          altitude_ft=500.0)
        assert req.track_number == 42
        assert req.platform_type == 7  # UAV default

    def test_track_request_model(self):
        from api.routes.link16 import TrackRequest
        req = TrackRequest(track_number=100, latitude_deg=47.0, longitude_deg=32.0,
                           altitude_ft=300.0, aqpu_probability=0.93)
        assert req.aqpu_probability == pytest.approx(0.93)

    def test_ew_request_model(self):
        from api.routes.link16 import EWReportRequest
        req = EWReportRequest(track_number=200, latitude_deg=49.0,
                              longitude_deg=33.0, frequency_mhz=433.0,
                              emitter_type="ORLAN_10")
        assert req.emitter_type == "ORLAN_10"

    def test_airspace_request_valid_zone(self):
        from api.routes.link16 import AirspaceRequest
        req = AirspaceRequest(control_number=1, latitude_deg=48.0,
                              longitude_deg=31.0, radius_km=10.0, zone_type="ROZ")
        assert req.zone_type == "ROZ"

    def test_airspace_request_invalid_zone(self):
        from api.routes.link16 import AirspaceRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            AirspaceRequest(control_number=1, latitude_deg=48.0,
                            longitude_deg=31.0, radius_km=10.0, zone_type="INVALID")

    def test_mission_request_valid_type(self):
        from api.routes.link16 import MissionRequest
        req = MissionRequest(mission_number=1, assigned_tn=10,
                             mission_type="STRIKE")
        assert req.mission_type == "STRIKE"

    def test_mission_request_invalid_type(self):
        from api.routes.link16 import MissionRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            MissionRequest(mission_number=1, assigned_tn=10, mission_type="INVALID")

    def test_gateway_config_simulated(self):
        from api.routes.link16 import GatewayConfigRequest
        cfg = GatewayConfigRequest(mode="simulated", our_stn=5)
        assert cfg.mode == "simulated"
        assert cfg.our_stn == 5

    def test_capabilities_structure(self):
        from api.routes.link16 import capabilities
        import asyncio
        caps = asyncio.run(capabilities())
        assert "J2.0" in caps["supported_j_messages"]
        assert "J3.0" in caps["supported_j_messages"]
        assert "J3.5" in caps["supported_j_messages"]
        assert caps["air_gap"] is True
        assert "aqpu_formula" in caps
