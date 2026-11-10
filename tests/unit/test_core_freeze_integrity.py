"""Core freeze is a machine check, not prose (ISS-036/037).

Fails when a frozen source changes without an approved `--update --reason` amendment,
or when any deployed copy of a compiled core artifact drifts from its canonical build
(the A-09 / ISS-037 class: stale .pyd / .wasm copies shadowing the current one).
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_core_freeze", ROOT / "scripts" / "verify_core_freeze.py")
vcf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vcf)


def test_frozen_sources_and_artifact_copies_match_manifest():
    problems = vcf.check(vcf.load())
    assert not problems, "\n".join(problems) + "\nSee scripts/verify_core_freeze.py --help"


def test_digest_is_line_ending_independent(tmp_path):
    a, b = tmp_path / "a.rs", tmp_path / "b.rs"
    a.write_bytes(b"fn x() {}\r\nfn y() {}\r\n")
    b.write_bytes(b"fn x() {}\nfn y() {}\n")
    assert vcf.digest(a) == vcf.digest(b)


def test_every_amendment_has_a_reason():
    assert all(a.get("reason") for a in vcf.load()["amendments"])
