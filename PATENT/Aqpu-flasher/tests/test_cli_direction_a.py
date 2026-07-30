"""
Direction A — CLI commands: --export-proof / --ring-simulate / --iff-classify

Tests:
  §1  --export-proof  (14 tests)
  §2  --ring-simulate (13 tests)
  §3  --iff-classify  (12 tests)

Run:
  cd E:\\A.B.S.O.L.U.T.E\\PATENT\\Aqpu-flasher
  python -m pytest tests/test_cli_direction_a.py -v
"""
import json
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for _mod in ("tkinter", "tkinter.ttk", "tkinter.filedialog",
             "tkinter.messagebox", "tkinter.simpledialog"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

if "serial" not in sys.modules:
    sys.modules["serial"] = MagicMock()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _run_export_proof_json(tmp_path, output=None) -> dict:
    from flasher import _cli_export_proof
    out = str(tmp_path / "proof.json") if output is None else output
    buf = StringIO()
    with patch("sys.stdout", buf):
        _cli_export_proof(out, as_json=True)
    return json.loads(buf.getvalue())


def _run_ring_simulate_json(n_values_str: str) -> dict:
    from flasher import _cli_ring_simulate
    buf = StringIO()
    with patch("sys.stdout", buf):
        _cli_ring_simulate(n_values_str, as_json=True)
    return json.loads(buf.getvalue())


def _run_iff_classify_json(n: int, spoofed_p=None, hop: int = 0, seed: int = 0) -> dict:
    from flasher import _cli_iff_classify
    buf = StringIO()
    with patch("sys.stdout", buf):
        _cli_iff_classify(n, spoofed_p, hop, seed, as_json=True)
    return json.loads(buf.getvalue())


# ══════════════════════════════════════════════════════════════════════════════
# §1  --export-proof
# ══════════════════════════════════════════════════════════════════════════════

class TestExportProofStructure:

    @pytest.fixture(autouse=True)
    def _data(self, tmp_path):
        self.tmp = tmp_path
        self.data = _run_export_proof_json(tmp_path)

    def test_has_proof_path(self):
        assert "proof_path" in self.data

    def test_has_chain_root(self):
        assert "chain_root" in self.data

    def test_has_all_pass(self):
        assert "all_pass" in self.data

    def test_all_pass_is_true(self):
        assert self.data["all_pass"] is True

    def test_vectors_count_is_20(self):
        assert self.data["vectors"] == 20

    def test_has_elapsed_ms(self):
        assert "elapsed_ms" in self.data

    def test_elapsed_ms_positive(self):
        assert self.data["elapsed_ms"] > 0

    def test_chain_root_is_64_hex(self):
        root = self.data["chain_root"]
        assert len(root) == 64
        assert all(c in "0123456789abcdef" for c in root)


class TestExportProofFileContent:

    @pytest.fixture(autouse=True)
    def _file(self, tmp_path):
        self.out_path = tmp_path / "proof.json"
        _run_export_proof_json(tmp_path, output=str(self.out_path))
        with open(self.out_path, encoding="utf-8") as fh:
            self.payload = json.load(fh)

    def test_file_created(self):
        assert self.out_path.exists()

    def test_proof_version_is_1_0(self):
        assert self.payload["proof_version"] == "1.0"

    def test_chain_has_20_entries(self):
        assert len(self.payload["chain"]) == 20

    def test_chain_root_matches_last_hash(self):
        last_hash = self.payload["chain"][-1]["sha256"]
        assert self.payload["chain_root"] == last_hash

    def test_sha256_integrity_present(self):
        assert "sha256_integrity" in self.payload
        assert len(self.payload["sha256_integrity"]) == 64

    def test_all_chain_entries_have_passed_true(self):
        for entry in self.payload["chain"]:
            assert entry["passed"] is True, f"N={entry['N']} failed"


# ══════════════════════════════════════════════════════════════════════════════
# §2  --ring-simulate
# ══════════════════════════════════════════════════════════════════════════════

class TestRingSimulateStructure:

    @pytest.fixture(autouse=True)
    def _data(self):
        self.data = _run_ring_simulate_json("64,128,256")

    def test_has_ring_nodes(self):
        assert "ring_nodes" in self.data

    def test_has_aggregate_p(self):
        assert "aggregate_P" in self.data

    def test_has_consensus(self):
        assert "consensus" in self.data

    def test_has_total_nodes(self):
        assert "total_nodes" in self.data

    def test_has_verified_nodes(self):
        assert "verified_nodes" in self.data

    def test_has_sha256_seal(self):
        assert "sha256_seal" in self.data

    def test_sha256_seal_is_64_hex(self):
        seal = self.data["sha256_seal"]
        assert len(seal) == 64
        assert all(c in "0123456789abcdef" for c in seal)

    def test_has_elapsed_ms(self):
        assert "elapsed_ms" in self.data


class TestRingSimulateValues:

    def test_three_nodes_from_three_inputs(self):
        data = _run_ring_simulate_json("64,128,256")
        assert data["total_nodes"] == 3

    def test_single_node_ring(self):
        data = _run_ring_simulate_json("64")
        assert data["total_nodes"] == 1

    def test_aggregate_p_in_unit_interval(self):
        data = _run_ring_simulate_json("64,128,256")
        P = data["aggregate_P"]
        assert 0.0 <= P <= 1.0

    def test_nodes_have_required_keys(self):
        data = _run_ring_simulate_json("64,128,256")
        for nd in data["ring_nodes"]:
            assert "node_id" in nd
            assert "N" in nd
            assert "P" in nd
            assert "verified" in nd


# ══════════════════════════════════════════════════════════════════════════════
# §3  --iff-classify
# ══════════════════════════════════════════════════════════════════════════════

class TestIFFClassifyStructure:

    @pytest.fixture(autouse=True)
    def _data(self):
        self.data = _run_iff_classify_json(128)

    def test_has_n(self):
        assert "N" in self.data

    def test_n_matches_input(self):
        assert self.data["N"] == 128

    def test_has_classification(self):
        assert "classification" in self.data

    def test_classification_is_valid(self):
        assert self.data["classification"] in ("FRIENDLY", "HOSTILE", "UNKNOWN")

    def test_has_p_amplitude(self):
        assert "P_amplitude" in self.data

    def test_p_amplitude_in_unit_interval(self):
        P = self.data["P_amplitude"]
        assert 0.0 <= P <= 1.0

    def test_has_confidence_pct(self):
        assert "confidence_pct" in self.data

    def test_has_channel_mhz(self):
        assert "channel_MHz" in self.data

    def test_has_hop_index(self):
        assert "hop_index" in self.data

    def test_has_elapsed_ms(self):
        assert "elapsed_ms" in self.data


class TestIFFClassifyValues:

    def test_large_n_is_friendly(self):
        data = _run_iff_classify_json(512)
        assert data["classification"] == "FRIENDLY"

    def test_spoofed_low_p_is_hostile(self):
        data = _run_iff_classify_json(128, spoofed_p=0.05)
        assert data["classification"] == "HOSTILE"
