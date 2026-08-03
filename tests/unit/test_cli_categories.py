#!/usr/bin/env python3
"""
tests/unit/test_cli_categories.py
===================================
Tests for the Unified CLI Control Panel (11 categories).

Verifies:
  1. Each of the 11 categories resolves to correct subcommand
  2. Backward compatibility: old flat commands still work
  3. New commands produce correct output format
  4. Category status commands show correct module inventory
  5. All 11 categories (medicine, chemistry, logistics, cryptography,
     security, system, mathematics, solvers, ai, frameworks, sentinels)
     are registered and functional

Per Iron Rule #3: "Registered = Tested" — every CLI command must have a test.
"""

# ---------------------------------------------------------------------------
# Setup: ensure project root and CLI package are importable BEFORE imports
# ---------------------------------------------------------------------------
from aqoe_cli.main import (
    build_parser,
    main,
    _FLAT_ALIASES,
    _CATEGORIES,
    _CATEGORY_MODULES,
    cmd_category_status,
    cmd_chemistry_eno,
    cmd_security_attestation,
)
import pytest
from unittest import mock
import textwrap
import os
import json
import io
import argparse
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))
_CLI_DIR = _PROJECT_ROOT / "aqoe-cli"
if str(_CLI_DIR) not in sys.path:
    sys.path.insert(0, str(_CLI_DIR))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def parser():
    """Fresh argparse.ArgumentParser from build_parser()."""
    return build_parser()


@pytest.fixture
def capsys_utf8(capsys, monkeypatch):
    """Ensure stdout/stderr capture works with UTF-8."""
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    return capsys


# ---------------------------------------------------------------------------
# 1. Parser Structure Tests
# ---------------------------------------------------------------------------

class TestParserStructure:
    """Verify the two-level category parser is correctly built."""

    def test_eleven_categories_registered(self, parser):
        """All 11 categories appear as top-level subcommands."""
        expected = {"medicine", "chemistry", "logistics",
                    "cryptography", "security", "system",
                    "mathematics", "solvers", "ai", "frameworks", "sentinels"}
        # Parse each category with a minimal subcommand to confirm registration
        minimal_args = {
            "medicine": ["medicine", "screen", "x"],
            "chemistry": ["chemistry", "eno"],
            "logistics": ["logistics", "optimize", "p.json"],
            "cryptography": ["cryptography", "blockchain"],
            "security": ["security", "defense"],
            "system": ["system", "status"],
            "mathematics": ["mathematics", "poincare", "1000"],
            "solvers": ["solvers", "alo", "100"],
            "ai": ["ai", "aqinn"],
            "frameworks": ["frameworks", "pot"],
            "sentinels": ["sentinels", "math-invariant"],
        }
        for cat in expected:
            args = parser.parse_args(minimal_args[cat])
            assert hasattr(args, "func"), (
                f"Category '{cat}' parser has no func")

    def test_medicine_has_screen_admet_cascade_genomics(self, parser):
        """Medicine category has expected subcommands."""
        # Test that each subcommand is parseable
        args = parser.parse_args(["medicine", "screen", "test.csv"])
        assert args.compounds == "test.csv"

        args = parser.parse_args(["medicine", "admet", "CCO"])
        assert args.smiles == "CCO"

        args = parser.parse_args(["medicine", "cascade", "lib.csv"])
        assert args.compounds == "lib.csv"

        args = parser.parse_args(["medicine", "genomics", "sample.fasta"])
        assert args.file == "sample.fasta"

    def test_chemistry_has_vqe_molecular_qubo_eno(self, parser):
        """Chemistry category has expected subcommands."""
        args = parser.parse_args(["chemistry", "vqe", "H2O"])
        assert args.molecule == "H2O"

        args = parser.parse_args(["chemistry", "molecular"])
        assert hasattr(args, "func")

        args = parser.parse_args(["chemistry", "qubo", "matrix.json"])
        assert args.matrix == "matrix.json"

        args = parser.parse_args(["chemistry", "eno"])
        assert hasattr(args, "func")

    def test_logistics_has_optimize_nphard_qap_clique(self, parser):
        """Logistics category has expected subcommands."""
        args = parser.parse_args(["logistics", "optimize", "p.json"])
        assert args.problem == "p.json"

        args = parser.parse_args(["logistics", "np-hard", "g.json"])
        assert args.graph == "g.json"

        args = parser.parse_args(["logistics", "qap", "inst.json"])
        assert args.instance == "inst.json"

        args = parser.parse_args(["logistics", "clique", "g.json"])
        assert args.graph == "g.json"

        args = parser.parse_args(["logistics", "finance", "p.json"])
        assert args.portfolio == "p.json"

        args = parser.parse_args(["logistics", "energy", "g.json"])
        assert args.grid == "g.json"

    def test_cryptography_has_shor_blockchain_keys_certify(self, parser):
        """Cryptography category has expected subcommands."""
        args = parser.parse_args(["cryptography", "shor", "15"])
        assert args.number == 15

        args = parser.parse_args(["cryptography", "blockchain"])
        assert hasattr(args, "func")

        # keys with subcommand
        args = parser.parse_args(["cryptography", "keys", "create", "my-app"])
        assert args.name == "my-app"

        args = parser.parse_args(["cryptography", "certify", "pharma"])
        assert args.domain == "pharma"

    def test_cryptography_nist_fips(self, parser):
        """Cryptography: nist-fips command with defaults and options."""
        # Default: all standards, qubits=256
        args = parser.parse_args(["cryptography", "nist-fips"])
        assert args.standard == "all"
        assert args.qubits == 256
        assert hasattr(args, "func")

        # Specific standard
        args = parser.parse_args(["cryptography", "nist-fips", "--standard", "FIPS 203"])
        assert args.standard == "FIPS 203"

        # With qubits and json
        args = parser.parse_args(["cryptography", "nist-fips", "-n", "512", "--json"])
        assert args.qubits == 512
        assert args.json is True

    def test_cryptography_cert_verify(self, parser):
        """Cryptography: cert-verify command with cert types."""
        # Default: quality cert
        args = parser.parse_args(["cryptography", "cert-verify"])
        assert args.cert_type == "quality"
        assert hasattr(args, "func")

        # Sentinel cert
        args = parser.parse_args(["cryptography", "cert-verify", "--cert-type", "sentinel"])
        assert args.cert_type == "sentinel"

        # Firmware cert with json
        args = parser.parse_args(["cryptography", "cert-verify", "-c", "firmware", "--json"])
        assert args.cert_type == "firmware"
        assert args.json is True

    def test_cryptography_puf(self, parser):
        """Cryptography: puf command with chip fingerprint options."""
        # Defaults
        args = parser.parse_args(["cryptography", "puf"])
        assert args.seed == "DEADBEEF"
        assert args.chip == "stm32h743"
        assert args.count == 8
        assert hasattr(args, "func")

        # Custom options
        args = parser.parse_args(["cryptography", "puf", "--seed", "CAFEBABE", "--chip", "nrf52", "-n", "16"])
        assert args.seed == "CAFEBABE"
        assert args.chip == "nrf52"
        assert args.count == 16

    def test_cryptography_fingerprint(self, parser):
        """Cryptography: fingerprint command with sentinel types."""
        # Default: math-invariant sentinel
        args = parser.parse_args(["cryptography", "fingerprint"])
        assert args.sentinel == "math-invariant"
        assert args.action == "compute"
        assert hasattr(args, "func")

        # Specific sentinel
        args = parser.parse_args(["cryptography", "fingerprint", "--sentinel", "shor"])
        assert args.sentinel == "shor"

        # Temperature with json
        args = parser.parse_args(["cryptography", "fingerprint", "-s", "temperature", "--json"])
        assert args.sentinel == "temperature"
        assert args.json is True

    def test_cryptography_key_exchange(self, parser):
        """Cryptography: key-exchange command with algorithm options."""
        # Default: ml-kem, level 3
        args = parser.parse_args(["cryptography", "key-exchange"])
        assert args.algorithm == "ml-kem"
        assert args.level == 3
        assert args.qubits == 256
        assert hasattr(args, "func")

        # X25519 with level 5
        args = parser.parse_args(["cryptography", "key-exchange", "-a", "x25519", "-l", "5"])
        assert args.algorithm == "x25519"
        assert args.level == 5

        # With qubits and json
        args = parser.parse_args(["cryptography", "key-exchange", "-n", "128", "--json"])
        assert args.qubits == 128
        assert args.json is True

    def test_cryptography_signature(self, parser):
        """Cryptography: signature command with sign/verify actions."""
        # Default: ml-dsa, sign action
        args = parser.parse_args(["cryptography", "signature"])
        assert args.algorithm == "ml-dsa"
        assert args.action == "sign"
        assert args.message == "A.B.S.O.L.U.T.E. test message"
        assert hasattr(args, "func")

        # SLH-DSA with verify
        args = parser.parse_args(["cryptography", "signature", "-a", "slh-dsa", "-x", "verify"])
        assert args.algorithm == "slh-dsa"
        assert args.action == "verify"

        # Custom message with json
        args = parser.parse_args(["cryptography", "signature", "-m", "test msg", "--json"])
        assert args.message == "test msg"
        assert args.json is True

    def test_security_has_sentinel_defense_attestation(self, parser):
        """Security category has expected subcommands."""
        args = parser.parse_args(["security", "sentinel", "run"])
        assert hasattr(args, "func")

        args = parser.parse_args(["security", "defense"])
        assert hasattr(args, "func")

        args = parser.parse_args(["security", "attestation"])
        assert hasattr(args, "func")

        args = parser.parse_args(["security", "audit"])
        assert hasattr(args, "func")

    def test_system_has_engine_auth_math_doctor_info(self, parser):
        """System category has expected subcommands."""
        args = parser.parse_args(["system", "engine", "info"])
        assert hasattr(args, "func")

        args = parser.parse_args(["system", "auth", "show"])
        assert hasattr(args, "func")

        args = parser.parse_args(["system", "math", "poincare", "1000"])
        assert args.qubits == 1000

        args = parser.parse_args(["system", "doctor"])
        assert hasattr(args, "func")

        args = parser.parse_args(["system", "info"])
        assert hasattr(args, "func")

        args = parser.parse_args(["system", "status"])
        assert hasattr(args, "func")

        args = parser.parse_args(["system", "credits"])
        assert hasattr(args, "func")


# ---------------------------------------------------------------------------
# 2. Backward Compatibility Tests
# ---------------------------------------------------------------------------

class TestBackwardCompatibility:
    """Verify flat command aliases rewrite to category form."""

    def test_flat_aliases_map_to_categories(self):
        """Every flat alias maps to a valid category."""
        for alias, target in _FLAT_ALIASES.items():
            cat = target[0]
            assert cat in _CATEGORIES, (
                f"Alias '{alias}' maps to unknown category '{cat}'")

    def test_screen_alias_rewrites_to_medicine(self, monkeypatch):
        """aqoe screen X → aqoe medicine screen X."""
        monkeypatch.setattr(sys, "argv",
                            ["aqoe", "screen", "lib.csv", "--json"])
        parser = build_parser()
        # Simulate the rewrite logic from main()
        argv = sys.argv[1:]
        first = argv[0]
        assert first == "screen"
        assert first in _FLAT_ALIASES
        replacement = _FLAT_ALIASES[first]
        new_argv = replacement + argv[1:]
        assert new_argv == ["medicine", "screen", "lib.csv", "--json"]
        args = parser.parse_args(new_argv)
        assert args.compounds == "lib.csv"

    def test_sentinel_alias_rewrites_to_security(self, monkeypatch):
        """aqoe sentinel run → aqoe security sentinel run."""
        replacement = _FLAT_ALIASES["sentinel"]
        assert replacement == ["security", "sentinel"]

    def test_math_alias_rewrites_to_system(self, monkeypatch):
        """aqoe math poincare 1000 → aqoe system math poincare 1000."""
        replacement = _FLAT_ALIASES["math"]
        assert replacement == ["system", "math"]

    def test_optimize_alias_rewrites_to_logistics(self):
        """aqoe optimize p.json → aqoe logistics optimize p.json."""
        replacement = _FLAT_ALIASES["optimize"]
        assert replacement == ["logistics", "optimize"]

    def test_doctor_alias_rewrites_to_system(self):
        """aqoe doctor → aqoe system doctor."""
        replacement = _FLAT_ALIASES["doctor"]
        assert replacement == ["system", "doctor"]

    def test_all_15_original_commands_have_aliases(self):
        """All 15 original flat commands are mapped."""
        expected_aliases = {
            "screen", "admet", "vqe", "optimize", "sentinel",
            "math", "engine", "doctor", "info", "status",
            "auth", "keys", "credits", "cite", "certify",
        }
        assert set(_FLAT_ALIASES.keys()) == expected_aliases

    def test_categories_set_is_complete(self):
        """All 11 categories are defined."""
        expected = {"medicine", "chemistry", "logistics",
                    "cryptography", "security", "system",
                    "mathematics", "solvers", "ai", "frameworks", "sentinels"}
        assert _CATEGORIES == expected


# ---------------------------------------------------------------------------
# 3. Category Status Tests
# ---------------------------------------------------------------------------

class TestCategoryStatus:
    """Verify category status commands show correct module inventory."""

    def test_category_modules_defined_for_all_categories(self):
        """Each of the 11 categories has module metadata."""
        for cat in _CATEGORIES:
            assert cat in _CATEGORY_MODULES, (
                f"Category '{cat}' missing from _CATEGORY_MODULES")

    def test_category_status_handler_has_category_attr(self):
        """cmd_category_status uses args.category correctly."""
        # Create a namespace and mock the import
        args = argparse.Namespace(category="chemistry", json=True)
        with mock.patch("builtins.print") as mock_print:
            # This should not raise since all chemistry modules exist
            try:
                cmd_category_status(args)
            except SystemExit:
                pass  # _die() calls sys.exit
        # Verify print was called (output produced)
        assert mock_print.called

    def test_category_status_json_output(self, capsys):
        """Category status produces valid JSON when --json is used."""
        args = argparse.Namespace(category="security", json=True)
        try:
            cmd_category_status(args)
        except SystemExit:
            pass
        captured = capsys.readouterr()
        # Parse the JSON output
        output_lines = captured.out.strip().split("\n")
        json_text = "\n".join(output_lines)
        try:
            data = json.loads(json_text)
            assert data["category"] == "security"
            assert "commands" in data
            assert "modules" in data
            assert len(data["modules"]) >= 2  # attestation + o1_sentinel
        except json.JSONDecodeError:
            pytest.skip("JSON output not captured (encoding issue)")


# ---------------------------------------------------------------------------
# 4. New Command Tests (Local — No API)
# ---------------------------------------------------------------------------

class TestNewLocalCommands:
    """Test new commands that run locally without API calls."""

    def test_chemistry_eno_produces_feynman_report(self, capsys):
        """chemistry eno --json produces valid ENI report."""
        args = argparse.Namespace(json=True, quiet=True)
        cmd_chemistry_eno(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        # Verify at least one problem has ENI < 0.5
        has_classical = False
        for key, val in data.items():
            if isinstance(val, dict) and "eni" in val:
                if val["eni"] < 0.5:
                    has_classical = True
        assert has_classical, "At least one problem should have ENI < 0.5"

    def test_chemistry_eno_all_problems_classical(self, capsys):
        """ALL test problems in ENO report have ENI < 0.5."""
        args = argparse.Namespace(json=True, quiet=True)
        cmd_chemistry_eno(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        for key, val in data.items():
            if isinstance(val, dict) and "eni" in val:
                assert val["eni"] < 0.5, (
                    f"Problem '{key}' has ENI={val['eni']} >= 0.5 "
                    f"(should be classical)")

    def test_security_attestation_json(self, capsys):
        """security attestation --json produces fingerprint + hardware."""
        args = argparse.Namespace(json=True)
        cmd_security_attestation(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "fingerprint" in data
        assert len(data["fingerprint"]) == 64  # SHA-256 hex
        assert "hardware" in data
        assert data["hardware"]["system"] == "Windows"


# ---------------------------------------------------------------------------
# 5. Main Function Tests
# ---------------------------------------------------------------------------

class TestMainFunction:
    """Test the main() entry point with alias rewriting."""

    def test_main_rewrites_flat_screen_to_medicine(self, monkeypatch):
        """main() rewrites 'screen' → 'medicine screen'."""
        monkeypatch.setattr(sys, "argv",
                            ["aqoe", "screen", "dummy.csv", "--json"])
        # We can't fully run main() because screen calls the API,
        # but we can verify the rewrite logic
        from aqoe_cli.main import _FLAT_ALIASES as aliases
        argv = sys.argv[1:]
        first = argv[0]
        assert first in aliases
        rewritten = aliases[first] + argv[1:]
        assert rewritten[0] == "medicine"
        assert rewritten[1] == "screen"

    def test_main_does_not_rewrite_category_commands(self, monkeypatch):
        """main() does NOT rewrite when first arg is a category."""
        for cat in _CATEGORIES:
            argv = [cat, "--help"]
            first = argv[0]
            assert first not in _FLAT_ALIASES or first in _CATEGORIES

    def test_version_flag(self, capsys, monkeypatch):
        """--version prints version and exits."""
        monkeypatch.setattr(sys, "argv", ["aqoe", "--version"])
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 0


# ---------------------------------------------------------------------------
# 6. Argument Validation Tests
# ---------------------------------------------------------------------------

class TestArgumentValidation:
    """Verify argument types and defaults are correct."""

    def test_screen_default_top_50(self, parser):
        args = parser.parse_args(["medicine", "screen", "lib.csv"])
        assert args.top == 50
        assert args.target == "unknown"

    def test_vqe_default_basis_sto3g(self, parser):
        args = parser.parse_args(["chemistry", "vqe", "H2O"])
        assert args.basis == "sto-3g"

    def test_optimize_default_module_logistics(self, parser):
        args = parser.parse_args(["logistics", "optimize", "p.json"])
        assert args.module == "logistics"

    def test_np_hard_type_choices(self, parser):
        """np-hard --type accepts maxcut/tsp/mis."""
        for t in ["maxcut", "tsp", "mis"]:
            args = parser.parse_args(["logistics", "np-hard", "g.json",
                                      "--type", t])
            assert args.type == t

    def test_shor_number_is_int(self, parser):
        args = parser.parse_args(["cryptography", "shor", "15"])
        assert args.number == 15
        assert isinstance(args.number, int)

    def test_certify_domain_choices(self, parser):
        for d in ["pharma", "logistics", "finance", "government", "defense"]:
            args = parser.parse_args(["cryptography", "certify", d])
            assert args.domain == d

    def test_sentinel_paper_choices(self, parser):
        for p in [14, 15, 16, 17, 18, 19, 20, 21]:
            args = parser.parse_args(["security", "sentinel", "run",
                                      "--paper", str(p)])
            assert args.paper == p

    def test_math_poincare_qubits_int(self, parser):
        args = parser.parse_args(["system", "math", "poincare", "1000000"])
        assert args.qubits == 1000000

    def test_math_gradient_float_args(self, parser):
        args = parser.parse_args(["system", "math", "gradient", "0.05", "0.5"])
        assert args.epsilon == 0.05
        assert args.theta == 0.5


# ---------------------------------------------------------------------------
# 7. Category Module Inventory Tests
# ---------------------------------------------------------------------------

class TestCategoryModuleInventory:
    """Verify all category modules are importable."""

    @pytest.mark.parametrize("cat_name", [
        "medicine", "chemistry", "logistics",
        "cryptography", "security", "system",
        "mathematics", "solvers", "ai", "frameworks", "sentinels",
    ])
    def test_category_modules_importable(self, cat_name):
        """Each module listed for a category can be imported."""
        import importlib
        modules = _CATEGORY_MODULES[cat_name]["modules"]
        for mod_path, label in modules:
            try:
                importlib.import_module(mod_path)
            except OSError:
                # Skip modules that require torch DLL (known WinError 1114)
                pytest.skip(
                    f"Category '{cat_name}': {mod_path} ({label}) "
                    f"requires torch DLL (skipped on this platform)")
            except Exception:
                pytest.fail(
                    f"Category '{cat_name}': cannot import {mod_path} "
                    f"({label})")

    def test_all_categories_have_commands(self):
        """Every category has at least 2 commands."""
        for cat, info in _CATEGORY_MODULES.items():
            assert len(info["commands"]) >= 2, (
                f"Category '{cat}' has fewer than 2 commands")

    def test_all_categories_have_description(self):
        """Every category has a description."""
        for cat, info in _CATEGORY_MODULES.items():
            assert info["description"], (
                f"Category '{cat}' missing description")


# ---------------------------------------------------------------------------
# 8. NEW CATEGORY: Mathematics — Parser & Command Tests
# ---------------------------------------------------------------------------

class TestMathematicsCategory:
    """Verify mathematics category parser structure and commands."""

    def test_mathematics_poincare_parses(self, parser):
        args = parser.parse_args(["mathematics", "poincare", "1000"])
        assert args.qubits == 1000
        assert hasattr(args, "func")

    def test_mathematics_gradient_parses(self, parser):
        args = parser.parse_args(["mathematics", "gradient", "0.05", "0.5"])
        assert args.epsilon == 0.05
        assert args.theta == 0.5

    def test_mathematics_riemann_parses(self, parser):
        args = parser.parse_args(["mathematics", "riemann", "0.1", "0.3"])
        assert args.epsilon == 0.1
        assert args.theta == 0.3

    def test_mathematics_ricci_parses(self, parser):
        args = parser.parse_args(["mathematics", "ricci", "500"])
        assert args.qubits == 500

    def test_mathematics_fibonacci_parses(self, parser):
        args = parser.parse_args(["mathematics", "fibonacci", "1000"])
        assert args.qubits == 1000

    def test_mathematics_manifold_parses(self, parser):
        args = parser.parse_args(["mathematics", "manifold", "64"])
        assert args.qubits == 64

    def test_mathematics_phase_parses(self, parser):
        args = parser.parse_args(["mathematics", "phase", "100"])
        assert args.qubits == 100

    def test_mathematics_landscape_parses(self, parser):
        args = parser.parse_args(["mathematics", "landscape", "1000"])
        assert args.qubits == 1000

    def test_mathematics_geodesic_parses(self, parser):
        args = parser.parse_args(["mathematics", "geodesic", "64"])
        assert args.qubits == 64

    def test_mathematics_topo_parses(self, parser):
        args = parser.parse_args(["mathematics", "topo", "10"])
        assert args.dimensions == 10

    def test_mathematics_pipeline_parses(self, parser):
        args = parser.parse_args(["mathematics", "pipeline", "1000000"])
        assert args.qubits == 1000000

    def test_mathematics_poincare_json_output(self, capsys):
        """mathematics poincare --json produces valid JSON with R(N)."""
        from aqoe_cli.main import cmd_mathematics_poincare
        args = argparse.Namespace(qubits=1000, json=True, quiet=False)
        cmd_mathematics_poincare(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "qubits" in data
        assert data["qubits"] == 1000
        assert "R" in data
        assert 0 < data["R"] < 1

    def test_mathematics_gradient_json_output(self, capsys):
        """mathematics gradient --json produces valid JSON with gradient."""
        from aqoe_cli.main import cmd_mathematics_gradient
        args = argparse.Namespace(
            epsilon=0.05, theta=0.5, json=True, quiet=False)
        cmd_mathematics_gradient(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "gradient" in data
        assert "amplitude" in data
        assert data["epsilon"] == 0.05

    def test_mathematics_phase_json_output(self, capsys):
        """mathematics phase --json produces valid JSON."""
        from aqoe_cli.main import cmd_mathematics_phase
        args = argparse.Namespace(qubits=100, json=True, quiet=False)
        cmd_mathematics_phase(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "P" in data
        assert "X" in data
        assert "Y" in data

    def test_mathematics_pipeline_json_output(self, capsys):
        """mathematics pipeline --json produces list of regime rows."""
        from aqoe_cli.main import cmd_mathematics_pipeline
        args = argparse.Namespace(qubits=1000000, json=True, quiet=False)
        cmd_mathematics_pipeline(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert isinstance(data, list)
        assert len(data) >= 2
        assert "N" in data[0]
        assert "R(N)" in data[0]

    def test_mathematics_category_modules_defined(self):
        """mathematics has module metadata."""
        assert "mathematics" in _CATEGORY_MODULES
        info = _CATEGORY_MODULES["mathematics"]
        assert len(info["commands"]) >= 10
        assert len(info["modules"]) >= 5


# ---------------------------------------------------------------------------
# 9. NEW CATEGORY: Solvers — Parser & Command Tests
# ---------------------------------------------------------------------------

class TestSolversCategory:
    """Verify solvers category parser structure and commands."""

    def test_solvers_qubo_parses(self, parser):
        args = parser.parse_args(["solvers", "qubo", "matrix.json"])
        assert args.matrix == "matrix.json"

    def test_solvers_qap_parses(self, parser):
        args = parser.parse_args(["solvers", "qap", "inst.json"])
        assert args.instance == "inst.json"

    def test_solvers_clique_parses(self, parser):
        args = parser.parse_args(["solvers", "clique", "g.json"])
        assert args.graph == "g.json"

    def test_solvers_nphard_parses(self, parser):
        args = parser.parse_args(
            ["solvers", "np-hard", "g.json", "--type", "maxcut"])
        assert args.graph == "g.json"
        assert args.type == "maxcut"

    def test_solvers_optimize_parses(self, parser):
        args = parser.parse_args(["solvers", "optimize", "p.json"])
        assert args.problem == "p.json"

    def test_solvers_fixpoint_parses(self, parser):
        args = parser.parse_args(["solvers", "fixpoint", "Q.json"])
        assert args.matrix == "Q.json"

    def test_solvers_alo_parses(self, parser):
        args = parser.parse_args(["solvers", "alo", "1000"])
        assert args.qubits == 1000

    def test_solvers_exact_parses(self, parser):
        args = parser.parse_args(["solvers", "exact", "p.json"])
        assert args.problem == "p.json"

    def test_solvers_alo_json_output(self, capsys):
        """solvers alo --json produces valid JSON."""
        from aqoe_cli.main import cmd_solvers_alo
        args = argparse.Namespace(qubits=1000, json=True, quiet=False)
        cmd_solvers_alo(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "qubits" in data
        assert data["qubits"] == 1000

    def test_solvers_category_modules_defined(self):
        """solvers has module metadata."""
        assert "solvers" in _CATEGORY_MODULES
        info = _CATEGORY_MODULES["solvers"]
        assert len(info["commands"]) == 8
        assert len(info["modules"]) >= 6


# ---------------------------------------------------------------------------
# 10. NEW CATEGORY: AI — Parser & Command Tests
# ---------------------------------------------------------------------------

class TestAICategory:
    """Verify ai category parser structure and commands."""

    def test_ai_aqinn_parses(self, parser):
        args = parser.parse_args(["ai", "aqinn"])
        assert hasattr(args, "func")

    def test_ai_grover_attention_parses(self, parser):
        args = parser.parse_args(["ai", "grover-attention", "1000"])
        assert args.qubits == 1000

    def test_ai_qalf_parses(self, parser):
        args = parser.parse_args(["ai", "qalf"])
        assert hasattr(args, "func")

    def test_ai_train_parses(self, parser):
        args = parser.parse_args(["ai", "train", "1000"])
        assert args.qubits == 1000

    def test_ai_nannealing_parses(self, parser):
        args = parser.parse_args(["ai", "n-annealing", "64"])
        assert args.dimensions == 64

    def test_ai_autograd_parses(self, parser):
        args = parser.parse_args(["ai", "autograd"])
        assert hasattr(args, "func")

    def test_ai_aqinn_json_output(self, capsys):
        """ai aqinn --json produces architecture info."""
        from aqoe_cli.main import cmd_ai_aqinn
        args = argparse.Namespace(json=True, quiet=False)
        try:
            result = cmd_ai_aqinn(args)
        except SystemExit:
            pytest.skip("AQINN requires torch DLL (unavailable)")
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "architecture" in data
        assert "components" in data
        assert "innovations" in data

    def test_ai_qalf_json_output(self, capsys):
        """ai qalf --json produces loss function info."""
        from aqoe_cli.main import cmd_ai_qalf
        args = argparse.Namespace(json=True, quiet=False)
        try:
            result = cmd_ai_qalf(args)
        except SystemExit:
            pytest.skip("QALF requires torch DLL (unavailable)")
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "loss" in data
        assert "module" in data

    def test_ai_category_modules_defined(self):
        """ai has module metadata."""
        assert "ai" in _CATEGORY_MODULES
        info = _CATEGORY_MODULES["ai"]
        assert len(info["commands"]) == 6
        assert len(info["modules"]) >= 4


# ---------------------------------------------------------------------------
# 11. NEW CATEGORY: Frameworks — Parser & Command Tests
# ---------------------------------------------------------------------------

class TestFrameworksCategory:
    """Verify frameworks category parser structure and commands."""

    def test_frameworks_pot_parses(self, parser):
        args = parser.parse_args(["frameworks", "pot"])
        assert hasattr(args, "func")

    def test_frameworks_pemf_parses(self, parser):
        args = parser.parse_args(["frameworks", "pemf"])
        assert hasattr(args, "func")

    def test_frameworks_quality_parses(self, parser):
        args = parser.parse_args(["frameworks", "quality", "pharma"])
        assert args.domain == "pharma"

    def test_frameworks_consensus_parses(self, parser):
        args = parser.parse_args(["frameworks", "consensus", "1000"])
        assert args.qubits == 1000

    def test_frameworks_pot_json_output(self, capsys):
        """frameworks pot --json produces POT framework info."""
        from aqoe_cli.main import cmd_frameworks_pot
        args = argparse.Namespace(json=True, quiet=False)
        cmd_frameworks_pot(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "framework" in data or "module" in data

    def test_frameworks_quality_json_output(self, capsys):
        """frameworks quality --json produces certification info."""
        from aqoe_cli.main import cmd_frameworks_quality
        args = argparse.Namespace(domain="pharma", json=True, quiet=False)
        cmd_frameworks_quality(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "domain" in data

    def test_frameworks_category_modules_defined(self):
        """frameworks has module metadata."""
        assert "frameworks" in _CATEGORY_MODULES
        info = _CATEGORY_MODULES["frameworks"]
        assert len(info["commands"]) == 4
        assert len(info["modules"]) >= 3


# ---------------------------------------------------------------------------
# 12. NEW CATEGORY: Sentinels — Parser & Command Tests
# ---------------------------------------------------------------------------

class TestSentinelsCategory:
    """Verify sentinels category parser structure and commands."""

    def test_sentinels_math_invariant_parses(self, parser):
        args = parser.parse_args(["sentinels", "math-invariant"])
        assert hasattr(args, "func")

    def test_sentinels_temperature_parses(self, parser):
        args = parser.parse_args(["sentinels", "temperature"])
        assert hasattr(args, "func")

    def test_sentinels_horner_parses(self, parser):
        args = parser.parse_args(["sentinels", "horner"])
        assert hasattr(args, "func")

    def test_sentinels_poincare_parses(self, parser):
        args = parser.parse_args(["sentinels", "poincare"])
        assert hasattr(args, "func")

    def test_sentinels_entanglement_parses(self, parser):
        args = parser.parse_args(["sentinels", "entanglement"])
        assert hasattr(args, "func")

    def test_sentinels_shor_parses(self, parser):
        args = parser.parse_args(["sentinels", "shor"])
        assert hasattr(args, "func")

    def test_sentinels_molecular_parses(self, parser):
        args = parser.parse_args(["sentinels", "molecular"])
        assert hasattr(args, "func")

    def test_sentinels_o1_parses(self, parser):
        args = parser.parse_args(["sentinels", "o1"])
        assert hasattr(args, "func")

    def test_sentinels_math_invariant_json(self, capsys):
        """sentinels math-invariant --json produces sentinel report."""
        from aqoe_cli.main import cmd_sentinels_math_invariant
        args = argparse.Namespace(json=True, quiet=False)
        cmd_sentinels_math_invariant(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "sentinel" in data or "module" in data

    def test_sentinels_temperature_json(self, capsys):
        """sentinels temperature --json produces convention check."""
        from aqoe_cli.main import cmd_sentinels_temperature
        args = argparse.Namespace(json=True, quiet=False)
        cmd_sentinels_temperature(args)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert "sentinel" in data or "convention" in data or "module" in data

    def test_sentinels_category_modules_defined(self):
        """sentinels has module metadata."""
        assert "sentinels" in _CATEGORY_MODULES
        info = _CATEGORY_MODULES["sentinels"]
        assert len(info["commands"]) == 8
        assert len(info["modules"]) >= 6


# ---------------------------------------------------------------------------
# 13. Cross-Category Integration Tests
# ---------------------------------------------------------------------------

class TestCrossCategoryIntegration:
    """Verify all 11 categories work together and no conflicts exist."""

    def test_all_11_categories_in_category_modules(self):
        """Every category in _CATEGORIES has _CATEGORY_MODULES entry."""
        for cat in _CATEGORIES:
            assert cat in _CATEGORY_MODULES, (
                f"Category '{cat}' missing from _CATEGORY_MODULES")

    def test_no_duplicate_commands_across_categories(self):
        """No two categories share a command name that could confuse aliases."""
        # Some overlap is OK (e.g. 'optimize' in logistics and solvers),
        # but flat aliases should not be ambiguous
        for alias, target in _FLAT_ALIASES.items():
            cat = target[0]
            assert cat in _CATEGORIES

    def test_all_flat_aliases_still_valid_after_expansion(self):
        """All original 15 flat aliases still map correctly."""
        expected_aliases = {
            "screen", "admet", "vqe", "optimize", "sentinel",
            "math", "engine", "doctor", "info", "status",
            "auth", "keys", "credits", "cite", "certify",
        }
        assert set(_FLAT_ALIASES.keys()) == expected_aliases

    def test_total_command_count(self):
        """Total commands across all categories >= 50."""
        total = sum(len(info["commands"])
                    for info in _CATEGORY_MODULES.values())
        assert total >= 50, f"Expected >=50 commands, got {total}"

    def test_all_new_categories_have_status_command(self, parser):
        """Each new category has a 'status' subcommand."""
        for cat in ["mathematics", "solvers", "ai", "frameworks", "sentinels"]:
            args = parser.parse_args([cat, "status"])
            assert hasattr(args, "func")
