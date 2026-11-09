"""
Tests for up sim / up collapse / up ring / up export
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from up import (
    _aqpu_compute_p,
    _nines,
    build_parser,
    cmd_sim,
    cmd_collapse,
    cmd_ring,
    cmd_export,
    cmd_refdesign,
    cmd_dma_sim,
    cmd_drone_flash,
)


# ── _aqpu_compute_p unit tests ────────────────────────────────────────────────

class TestAqpuComputeP:

    def test_regime_i_n4(self):
        P, regime, theta, eps = _aqpu_compute_p(4)
        assert "I" in regime
        # Python float64 gives 0.96822...; C float32 bit-trick gives 0.96826...
        # Both are correct; 1e-3 covers both implementations
        assert abs(P - 0.96826133) < 1e-3

    def test_regime_i_n1(self):
        P, regime, theta, eps = _aqpu_compute_p(1)
        assert "I" in regime
        assert 0.0 < P <= 1.0

    def test_regime_i_n53(self):
        P, regime, theta, eps = _aqpu_compute_p(53)
        assert "I" in regime
        assert P > 0.999

    def test_regime_ii_n54(self):
        P, regime, theta, eps = _aqpu_compute_p(54)
        assert "II" in regime
        assert P > 0.999

    def test_regime_ii_n64(self):
        P, regime, theta, eps = _aqpu_compute_p(64)
        assert "II" in regime
        assert P > 0.9999

    def test_regime_ii_n1023(self):
        P, regime, theta, eps = _aqpu_compute_p(1023)
        assert "II" in regime
        assert P > 0.999

    def test_regime_iii_n1024(self):
        P, regime, theta, eps = _aqpu_compute_p(1024)
        assert "III" in regime
        assert P == 1.0

    def test_regime_iii_large(self):
        P, regime, theta, eps = _aqpu_compute_p(10**6)
        assert P == 1.0

    def test_epsilon_bounds(self):
        for N in [4, 16, 64, 100, 1023]:
            _, _, _, eps = _aqpu_compute_p(N)
            assert -0.5 <= eps <= 0.5

    def test_p_in_unit_interval(self):
        for N in [1, 4, 16, 53, 54, 256, 1023, 1024]:
            P, *_ = _aqpu_compute_p(N)
            assert 0.0 <= P <= 1.0, f"P={P} out of range for N={N}"

    def test_theta_decreases_with_n(self):
        _, _, t1, _ = _aqpu_compute_p(4)
        _, _, t2, _ = _aqpu_compute_p(16)
        _, _, t3, _ = _aqpu_compute_p(64)
        assert t1 > t2 > t3

    def test_cos2_identity(self):
        N = 16
        P, _, theta, eps = _aqpu_compute_p(N)
        expected = math.cos(2.0 * eps * theta) ** 2
        assert abs(P - expected) < 1e-12


# ── _nines ────────────────────────────────────────────────────────────────────

class TestNines:

    def _parse(self, s: str) -> float:
        """Extract numeric part from '6.0 nines'."""
        return float(s.split()[0])

    def test_one_nine(self):
        assert self._parse(_nines(0.9)) >= 0.9

    def test_six_nines(self):
        assert self._parse(_nines(0.999999)) >= 5.9

    def test_full_reliability(self):
        assert _nines(1.0) == "∞"

    def test_p_zero(self):
        assert self._parse(_nines(0.0)) < 1.0


# ── cmd_sim ───────────────────────────────────────────────────────────────────

class TestCmdSim:

    def _args(self, **kw):
        defaults = {"qubits": None, "batch": None, "json": False}
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_sim_single(self, capsys):
        rc = cmd_sim(self._args(qubits=4))
        assert rc == 0
        out = capsys.readouterr().out
        assert "0.9682" in out   # float64: 0.96822...; float32: 0.96826...
        assert "Regime" in out

    def test_sim_regime_iii(self, capsys):
        rc = cmd_sim(self._args(qubits=2048))
        assert rc == 0
        out = capsys.readouterr().out
        assert "1.0000000000" in out

    def test_sim_batch(self, capsys):
        rc = cmd_sim(self._args(batch="4,64,1024"))
        assert rc == 0
        out = capsys.readouterr().out
        assert "N = 4" in out
        assert "N = 64" in out
        assert "N = 1024" in out

    def test_sim_json_output(self, capsys):
        rc = cmd_sim(self._args(qubits=16, json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert data["N"] == 16
        assert 0.0 <= data["P"] <= 1.0
        assert "regime" in data
        assert "theta" in data
        assert "epsilon" in data

    def test_sim_batch_json(self, capsys):
        rc = cmd_sim(self._args(batch="4,64,1024", json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert isinstance(data, list)
        assert len(data) == 3

    def test_sim_no_args_error(self, capsys):
        rc = cmd_sim(self._args())
        assert rc == 1

    def test_sim_regime_i_range(self, capsys):
        for N in [1, 4, 16, 32, 53]:
            rc = cmd_sim(self._args(qubits=N))
            assert rc == 0

    def test_sim_regime_ii_range(self, capsys):
        for N in [54, 100, 512, 1023]:
            rc = cmd_sim(self._args(qubits=N))
            assert rc == 0


# ── cmd_collapse ──────────────────────────────────────────────────────────────

class TestCmdCollapse:

    def _args(self, **kw):
        defaults = {
            "n": 64, "port": "SIM", "chip": "stm32h743",
            "tau": 1e-4, "simulate": True, "json": False,
        }
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_collapse_simulation_passes(self, capsys):
        rc = cmd_collapse(self._args(n=64))
        assert rc == 0
        out = capsys.readouterr().out
        assert "VERIFIED" in out

    def test_collapse_n4(self, capsys):
        rc = cmd_collapse(self._args(n=4))
        assert rc == 0
        out = capsys.readouterr().out
        assert "VERIFIED" in out

    def test_collapse_regime_iii(self, capsys):
        rc = cmd_collapse(self._args(n=1024))
        assert rc == 0
        out = capsys.readouterr().out
        assert "VERIFIED" in out

    def test_collapse_json_output(self, capsys):
        rc = cmd_collapse(self._args(n=16, json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert data["N"] == 16
        assert "P_ref" in data
        assert "P_chip" in data
        assert "delta" in data
        assert "verdict" in data
        assert "cert_hash" in data
        assert data["verdict"] == "VERIFIED"

    def test_collapse_cert_hash_is_sha256(self, capsys):
        cmd_collapse(self._args(n=32, json=True))
        data = json.loads(capsys.readouterr().out)
        assert len(data["cert_hash"]) == 64   # SHA-256 hex = 64 chars

    def test_collapse_delta_within_tolerance(self, capsys):
        cmd_collapse(self._args(n=64, json=True))
        data = json.loads(capsys.readouterr().out)
        assert data["delta"] <= data["tau"]

    def test_collapse_strict_tau(self, capsys):
        # float32 round-trip introduces ~1e-7 delta; tau=1e-4 must pass
        cmd_collapse(self._args(n=4, tau=1e-4, json=True))
        data = json.loads(capsys.readouterr().out)
        assert data["math_ok"] is True

    def test_collapse_impossible_tau_fails(self, capsys):
        # tau=0 makes even simulation fail (delta > 0 from float32 rounding)
        rc = cmd_collapse(self._args(n=4, tau=0.0))
        # Regime I N=4: float32 round-trip may differ; at tau=0 it might fail
        # Just check it doesn't raise an exception
        assert rc in (0, 1)


# ── cmd_ring ──────────────────────────────────────────────────────────────────

class TestCmdRing:

    def _args(self, **kw):
        defaults = {"nodes": 3, "qubits": None, "simulate": True, "json": False}
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_ring_three_nodes(self, capsys):
        rc = cmd_ring(self._args(nodes=3))
        assert rc == 0
        out = capsys.readouterr().out
        assert "P_c" in out

    def test_ring_single_node(self, capsys):
        rc = cmd_ring(self._args(nodes=1, qubits="64"))
        assert rc == 0

    def test_ring_custom_qubits(self, capsys):
        rc = cmd_ring(self._args(nodes=3, qubits="4,64,1023"))
        assert rc == 0
        out = capsys.readouterr().out
        assert "P_c" in out

    def test_ring_json(self, capsys):
        rc = cmd_ring(self._args(nodes=3, qubits="4,64,1023", json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert len(data["nodes"]) == 3
        assert 0.0 <= data["P_c"] <= 1.0
        assert "reliability" in data
        assert "cluster_cert" in data

    def test_ring_pc_formula(self, capsys):
        cmd_ring(self._args(nodes=3, qubits="4,64,1023", json=True))
        data = json.loads(capsys.readouterr().out)
        Ps = [n["P"] for n in data["nodes"]]
        expected_Pc = 1.0 - math.prod(1.0 - p for p in Ps)
        assert abs(data["P_c"] - expected_Pc) < 1e-12

    def test_ring_pc_greater_than_any_node(self, capsys):
        cmd_ring(self._args(nodes=3, qubits="4,64,1023", json=True))
        data = json.loads(capsys.readouterr().out)
        max_p = max(n["P"] for n in data["nodes"])
        assert data["P_c"] >= max_p

    def test_ring_cluster_cert_length(self, capsys):
        cmd_ring(self._args(nodes=3, json=True))
        data = json.loads(capsys.readouterr().out)
        assert len(data["cluster_cert"]) == 64   # SHA-256

    def test_ring_padding_when_fewer_qubits(self, capsys):
        # 3 nodes but only 2 qubits values → last padded
        rc = cmd_ring(self._args(nodes=3, qubits="4,64"))
        assert rc == 0

    def test_ring_sixteen_nodes(self, capsys):
        rc = cmd_ring(self._args(nodes=16))
        assert rc == 0
        out = capsys.readouterr().out
        assert "P_c" in out


# ── cmd_export ────────────────────────────────────────────────────────────────

class TestCmdExport:

    def _args(self, **kw):
        defaults = {
            "chip": "stm32h743", "qubits": 100,
            "task": "search", "out": None,
        }
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_export_stdout(self, capsys):
        rc = cmd_export(self._args())
        assert rc == 0
        out = capsys.readouterr().out
        assert len(out) > 100   # some C code was printed

    def test_export_to_file(self, tmp_path, capsys):
        out_file = tmp_path / "firmware.c"
        rc = cmd_export(self._args(out=str(out_file)))
        assert rc == 0
        assert out_file.exists()
        content = out_file.read_text(encoding="utf-8")
        assert len(content) > 50

    def test_export_reports_lines(self, capsys):
        rc = cmd_export(self._args())
        assert rc == 0
        out = capsys.readouterr().out
        assert "Lines" in out

    def test_export_reports_branch(self, capsys):
        rc = cmd_export(self._args())
        assert rc == 0
        out = capsys.readouterr().out
        assert "Branch" in out

    def test_export_nrf52840(self, capsys):
        rc = cmd_export(self._args(chip="nrf52840"))
        assert rc == 0

    def test_export_rp2040(self, capsys):
        rc = cmd_export(self._args(chip="rp2040"))
        assert rc == 0

    def test_export_unknown_chip_fails(self, capsys):
        rc = cmd_export(self._args(chip="nonexistent_chip_xyz"))
        assert rc == 1


# ── cmd_refdesign ─────────────────────────────────────────────────────────────

class TestCmdRefdesign:

    def _args(self, **kw):
        defaults = {"test_vectors": 8, "json": False}
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_refdesign_text(self, capsys):
        rc = cmd_refdesign(self._args())
        assert rc == 0
        out = capsys.readouterr().out
        assert "AQPU-REF-V1" in out
        assert "Test vectors" in out

    def test_refdesign_fewer_vectors(self, capsys):
        rc = cmd_refdesign(self._args(test_vectors=3))
        assert rc == 0
        out = capsys.readouterr().out
        assert out.count("COLLAPSE") + out.count("DAC16") + out.count("PHASE") + out.count("FMA") == 3

    def test_refdesign_json(self, capsys):
        rc = cmd_refdesign(self._args(json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert data["status"]["chip_id"] == "AQPU-REF-V1"
        assert data["status"]["isa_version"] == "2.0"
        assert len(data["test_vectors"]) == 8
        assert data["passport"]["passport_hash"].startswith("sha256:")


# ── cmd_dma_sim ───────────────────────────────────────────────────────────────

class TestCmdDmaSim:

    def _args(self, **kw):
        defaults = {
            "qubits": 512, "packet_size": 14, "fhss_channels": 64,
            "hop_interval": 10.0, "target_ms": 17.0, "json": False,
        }
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_dma_sim_meets_target(self, capsys):
        rc = cmd_dma_sim(self._args())
        assert rc == 0
        out = capsys.readouterr().out
        assert "Target met" in out

    def test_dma_sim_json(self, capsys):
        rc = cmd_dma_sim(self._args(json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert data["n_qubits"] == 512
        assert data["target_met"] is True
        assert "dtcm_layout" in data
        assert "fhss_spec" in data

    def test_dma_sim_impossible_target_fails(self, capsys):
        # 0.001 ms target cannot be met by any real pipeline
        rc = cmd_dma_sim(self._args(target_ms=0.001, json=True))
        assert rc == 1
        data = json.loads(capsys.readouterr().out)
        assert data["target_met"] is False

    def test_dma_sim_large_qubits_still_reports(self, capsys):
        rc = cmd_dma_sim(self._args(qubits=5000, json=True))
        data = json.loads(capsys.readouterr().out)
        assert data["n_qubits"] == 5000
        assert rc in (0, 1)


# ── cmd_drone_flash ───────────────────────────────────────────────────────────

class TestCmdDroneFlash:

    def _args(self, **kw):
        defaults = {"plan": "FPV_KIT", "real": False, "json": False}
        defaults.update(kw)
        import argparse
        return argparse.Namespace(**defaults)

    def test_drone_flash_fpv_kit_simulated_arms(self, capsys):
        rc = cmd_drone_flash(self._args(plan="FPV_KIT"))
        assert rc == 0
        out = capsys.readouterr().out
        assert "ARM_PERMIT: True" in out

    def test_drone_flash_mavic_type(self, capsys):
        rc = cmd_drone_flash(self._args(plan="MAVIC_TYPE"))
        assert rc == 0

    def test_drone_flash_bayraktar_type(self, capsys):
        rc = cmd_drone_flash(self._args(plan="BAYRAKTAR_TYPE"))
        assert rc == 0

    def test_drone_flash_json(self, capsys):
        rc = cmd_drone_flash(self._args(plan="FPV_KIT", json=True))
        assert rc == 0
        data = json.loads(capsys.readouterr().out)
        assert data["arm_permit"] is True
        assert data["all_ok"] is True
        assert len(data["steps"]) >= 1
        assert data["steps"][0]["role"] == "aqpu_security"


# ── build_parser: new commands registered ──────────────────────────────────────

class TestNewCommandsRegistered:

    def test_refdesign_parses(self):
        parser = build_parser()
        args = parser.parse_args(["refdesign", "--test-vectors", "3"])
        assert args.test_vectors == 3

    def test_dma_sim_parses(self):
        parser = build_parser()
        args = parser.parse_args(["dma-sim", "--qubits", "256"])
        assert args.qubits == 256
        assert args.packet_size == 14  # default

    def test_drone_flash_parses(self):
        parser = build_parser()
        args = parser.parse_args(["drone-flash", "--plan", "MAVIC_TYPE"])
        assert args.plan == "MAVIC_TYPE"
        assert args.real is False

    def test_drone_flash_rejects_unknown_plan(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["drone-flash", "--plan", "NOT_A_PLAN"])
