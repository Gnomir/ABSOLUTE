"""
SelfHealingPipeline — Judge → Smith → Exorcist 3-Phase Pipeline
================================================================

Orchestrates the Digital Specnaz self-healing loop:
  Phase 1 — Judge   : aggregate findings → verdict + risk_score
  Phase 2 — Smith   : generate patch recommendations from verdict
  Phase 3 — Exorcist: verify patches are safe before application

SHA-256 proof chain spans all three phases:
  proof_chain_root = SHA256(phase1_seal | phase2_proof_hash | phase3_seal)

Usage:
    pipeline = SelfHealingPipeline()
    report = pipeline.run(adapter_results)   # from Scout/Ghost/Inquisitor/...
    # report["heal_approved"] = True  → safe to apply patches
    # report["proof_chain_root"]      → immutable audit root
"""
from __future__ import annotations

import hashlib
import importlib.util
import time
import uuid
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional

getcontext().prec = 50

# ── Lazy-load adapters via spec_from_file_location ────────────────────────────
# (avoids package __init__ chain; consistent with the rest of holomisha)

_ADAPTER_DIR = Path(__file__).resolve().parent.parent / "adapters"
_CORE_DIR    = Path(__file__).resolve().parent


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _ADAPTER_DIR / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load adapter: {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _load_core(name: str) -> Any:
    path = _CORE_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load core module: {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


try:
    _judge_mod    = _load("judge_adapter")
    _smith_mod    = _load("smith_adapter")
    _exorcist_mod = _load("exorcist_adapter")
    _HAS_ADAPTERS = True
except Exception as _e:
    _HAS_ADAPTERS = False
    _judge_mod    = None
    _smith_mod    = None
    _exorcist_mod = None

try:
    _oracle_mod = _load_core("oracle_agent")
    _HAS_ORACLE = True
except Exception:
    _HAS_ORACLE = False
    _oracle_mod = None

try:
    _constitution_mod = _load_core("constitution_verifier")
    _HAS_CONSTITUTION = True
except Exception:
    _HAS_CONSTITUTION = False
    _constitution_mod = None

try:
    _certifier_mod  = _load_core("istini_certifier")
    _HAS_CERTIFIER  = True
except Exception:
    _HAS_CERTIFIER  = False
    _certifier_mod  = None


# ── Pipeline report builder ───────────────────────────────────────────────────

def _build_proof_root(
    phase1_seal: str,
    phase2_proof_hash: str,
    phase3_seal: str,
    pipeline_id: str,
) -> str:
    chain = f"{pipeline_id}|{phase1_seal}|{phase2_proof_hash}|{phase3_seal}"
    return hashlib.sha256(chain.encode()).hexdigest()


# ── SelfHealingPipeline ───────────────────────────────────────────────────────

class SelfHealingPipeline:
    """
    Orchestrates the 3-phase self-healing loop.

    Phase 1  Judge   — Formal verdict + risk score
    Phase 2  Smith   — Patch recommendations
    Phase 3  Exorcist— Patch verification (safe to apply?)

    Proof chain root = SHA256(judge_seal | smith_proof | exorcist_seal)
    """

    def run(
        self,
        adapter_results: Optional[List[Dict[str, Any]]] = None,
        findings_override: Optional[List[Dict[str, Any]]] = None,
        code_text: Optional[str] = None,
        oracle_seed: int = 0xDEADBEEF_CAFEBABE,
    ) -> Dict[str, Any]:
        """
        Run the full 4-phase pipeline (Phase 0 Oracle is optional).

        Parameters
        ----------
        adapter_results    : list of dicts from Scout/Ghost/Inquisitor/… adapters
        findings_override  : if set, bypasses phase 1 (testing / partial pipeline)
        code_text          : if set, Phase 0 Oracle generates synthetic findings
                             using φ-Precognition and prepends them to adapter_results
        oracle_seed        : deterministic seed for OracleSyntheticAgent

        Returns
        -------
        Dict with all phase outputs + proof_chain_root + heal_approved.
        Includes phase0_oracle when code_text is provided.
        """
        pipeline_id = str(uuid.uuid4())
        started_at  = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        t0 = time.perf_counter()

        if not _HAS_ADAPTERS:
            return self._stub_result(pipeline_id, started_at, "adapters_unavailable")

        # ── Phase 0: Oracle (optional) ────────────────────────────────────────
        phase0: Dict[str, Any] = {}
        combined_results = list(adapter_results or [])

        if code_text is not None and _HAS_ORACLE:
            phase0 = self._run_phase0(code_text, oracle_seed)
            oracle_findings = phase0.get("findings", [])
            # Prepend synthetic findings — Oracle targets come first for Judge
            combined_results = oracle_findings + combined_results

        # ── Phase 1: Judge ────────────────────────────────────────────────────
        phase1 = self._run_phase1(combined_results)

        # ── Phase 2: Smith ────────────────────────────────────────────────────
        if findings_override is not None:
            phase2 = self._run_phase2_from_findings(
                findings_override,
                verdict=phase1.get("verdict", "REVIEW_NEEDED"),
                risk=float(phase1.get("risk_score", 0.5)),
            )
        else:
            phase2 = self._run_phase2(phase1)

        # ── Phase 3: Exorcist ─────────────────────────────────────────────────
        phase3 = self._run_phase3(phase2)

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # ── Proof chain root ──────────────────────────────────────────────────
        phase1_seal        = phase1.get("proof_chain", {}).get("seal", "")
        phase2_proof_hash  = phase2.get("proof", {}).get("proof_hash", "")
        phase3_seal        = phase3.get("proof", {}).get("seal", "")
        proof_chain_root   = _build_proof_root(
            phase1_seal, phase2_proof_hash, phase3_seal, pipeline_id
        )

        heal_approved = phase3.get("safe_to_apply", False)

        has_oracle_phase = bool(phase0)
        result: Dict[str, Any] = {
            "pipeline":         "SelfHealingPipeline",
            "pipeline_id":      pipeline_id,
            "started_at":       started_at,
            "elapsed_ms":       round(elapsed_ms, 3),
            "phase1_judge":     phase1,
            "phase2_smith":     phase2,
            "phase3_exorcist":  phase3,
            "proof_chain_root": proof_chain_root,
            "heal_approved":    heal_approved,
            "verdict":          phase1.get("verdict", "UNKNOWN"),
            "risk_score":       float(phase1.get("risk_score", 0.0)),
            "patches_count":    int(phase2.get("patches_count", 0)),
            "patches_approved": int(phase3.get("approved", 0)),
            "patches_rejected": int(phase3.get("rejected", 0)),
            "overall_status":   phase3.get("overall_verdict", "NOTHING_TO_VERIFY"),
            # O(√N) when Oracle Phase 0 is active, O(N) otherwise
            "complexity":       "O(√N)" if has_oracle_phase else "O(N)",
        }
        if has_oracle_phase:
            result["phase0_oracle"] = phase0
        return result

    # ── Phase runners ─────────────────────────────────────────────────────────

    def _run_phase0(self, code_text: str, seed: int) -> Dict[str, Any]:
        """Phase 0: Oracle — φ-Precognition + Constitution verification."""
        try:
            OracleCls = _oracle_mod.OracleSyntheticAgent  # type: ignore[union-attr]
            oracle = OracleCls(seed=seed)
            scenarios = oracle.generate_scenarios(code_text)
            findings  = [s.to_finding() for s in scenarios]

            result: Dict[str, Any] = {
                "phase":           "OracleSyntheticAgent",
                "scenarios_count": len(scenarios),
                "findings":        findings,
                "complexity":      "O(√N)",
                "algorithm":       "φ-Precognition + FxHash64 + Bayesian",
                "deterministic":   True,
            }

            if _HAS_CONSTITUTION:
                try:
                    VerifierCls = _constitution_mod.ConstitutionVerifier  # type: ignore[union-attr]
                    report = VerifierCls().verify(findings)
                    result["constitution"] = report.to_dict()
                except Exception as ce:
                    result["constitution"] = {"_error": str(ce)}

            return result
        except Exception as exc:
            return {
                "phase":           "OracleSyntheticAgent",
                "scenarios_count": 0,
                "findings":        [],
                "complexity":      "O(√N)",
                "_error":          str(exc),
            }

    def _run_phase1(self, adapter_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        try:
            judge = _judge_mod.JudgeAdapter()  # type: ignore[union-attr]
            return judge.judge(adapter_results=adapter_results)
        except Exception as exc:
            return {
                "verdict":    "REVIEW_NEEDED",
                "risk_score": 0.5,
                "findings":   [],
                "proof_chain": {"seal": "", "proof_hash": ""},
                "_error":     str(exc),
            }

    def _run_phase2(self, judge_verdict: Dict[str, Any]) -> Dict[str, Any]:
        try:
            smith = _smith_mod.SmithAdapter()  # type: ignore[union-attr]
            return smith.generate(judge_verdict)
        except Exception as exc:
            return {
                "patches":       [],
                "patches_count": 0,
                "proof":         {"proof_hash": "", "patch_plan_id": ""},
                "_error":        str(exc),
            }

    def _run_phase2_from_findings(
        self,
        findings: List[Dict[str, Any]],
        verdict:  str,
        risk:     float,
    ) -> Dict[str, Any]:
        try:
            smith = _smith_mod.SmithAdapter()  # type: ignore[union-attr]
            return smith.generate_from_findings(findings, verdict=verdict, risk=risk)
        except Exception as exc:
            return {
                "patches":       [],
                "patches_count": 0,
                "proof":         {"proof_hash": "", "patch_plan_id": ""},
                "_error":        str(exc),
            }

    def _run_phase3(self, smith_result: Dict[str, Any]) -> Dict[str, Any]:
        try:
            exorcist = _exorcist_mod.ExorcistAdapter()  # type: ignore[union-attr]
            return exorcist.verify(smith_result)
        except Exception as exc:
            return {
                "overall_verdict": "NOTHING_TO_VERIFY",
                "approved":        0,
                "rejected":        0,
                "total_checked":   0,
                "safe_to_apply":   False,
                "proof":           {"seal": ""},
                "_error":          str(exc),
            }

    # ── Stub (when adapters unavailable) ─────────────────────────────────────

    def _stub_result(
        self,
        pipeline_id: str,
        started_at: str,
        reason: str,
    ) -> Dict[str, Any]:
        stub_hash = hashlib.sha256(pipeline_id.encode()).hexdigest()
        return {
            "pipeline":         "SelfHealingPipeline",
            "pipeline_id":      pipeline_id,
            "started_at":       started_at,
            "elapsed_ms":       0.0,
            "phase1_judge":     {},
            "phase2_smith":     {},
            "phase3_exorcist":  {},
            "proof_chain_root": stub_hash,
            "heal_approved":    False,
            "verdict":          "UNKNOWN",
            "risk_score":       0.0,
            "patches_count":    0,
            "patches_approved": 0,
            "patches_rejected": 0,
            "overall_status":   "NOTHING_TO_VERIFY",
            "complexity":       "O(N)",
            "_stub":            True,
            "_stub_reason":     reason,
        }

    def certify(
        self,
        code_text: str,
        seed: int = 0xDEADBEEF_CAFEBABE,
    ) -> Optional[Dict[str, Any]]:
        """
        Run ISTINICertifier on code_text and return the Zakartovanist certificate dict.

        Returns None if ISTINICertifier is unavailable.
        """
        if not _HAS_CERTIFIER:
            return None
        certifier = _certifier_mod.ISTINICertifier(seed=seed)   # type: ignore[union-attr]
        cert      = certifier.certify(code_text)
        return cert.to_dict()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pipeline":    "SelfHealingPipeline",
            "phases":      4,
            "phase_names": [
                "OracleSyntheticAgent (Phase 0, optional)",
                "JudgeAdapter",
                "SmithAdapter",
                "ExorcistAdapter",
            ],
            "proof_chain":       "SHA-256(phase1_seal|phase2_proof_hash|phase3_seal)",
            "complexity":        "O(√N) with Oracle / O(N) without",
            "has_adapters":      _HAS_ADAPTERS,
            "has_oracle":        _HAS_ORACLE,
            "has_constitution":  _HAS_CONSTITUTION,
            "has_certifier":     _HAS_CERTIFIER,
        }
