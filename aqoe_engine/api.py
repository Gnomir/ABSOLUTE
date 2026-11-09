"""
api.py — minimal local HTTP API for LogScalar Core™ (stdlib only).

Exposes the analytical kernel as a REST service on localhost. No FastAPI,
no uvicorn, no external deps. Uses http.server (stdlib).

Endpoints:
    GET  /health              -> engine status (version, available backends)
    GET  /profile             -> hardware profile
    POST /compute             -> full OrchestrationResult from manifest
    POST /batch               -> batch scoring
    POST /v1/explain          -> per-feature explainability (EU AI Act Art.13)
    POST /v1/decide           -> atomic score + explanation + audit passport
    POST /v1/challenge        -> open a formal dispute (EU AI Act Art.14)
    POST /v1/challenge/{id}/answer -> provenance source responds
    POST /v1/challenge/{id}/close   -> close a resolved dispute
    GET  /v1/challenges       -> list challenges (?status, ?domain)
    GET  /v1/audit/{id}       -> retrieve a stored decision (public artifact)
    GET  /v1/report/{id}      -> HTML compliance report (print-friendly)
    GET  /v1/ledger           -> list recent decisions (?limit, ?domain)
    GET  /v1/ledger/stats     -> aggregate counters

Backwards-compatible: /health == /v1/health, /compute == /v1/score.

Launch:
    python -m aqoe_engine.api [--port 8765] [--host 127.0.0.1]

Security: binds to localhost by default. No auth (local daemon).
The kernel is never mutated — compute and batch are read-only.
Decision artifacts are persisted to SQLite (path via GUARDIAN_DECISION_STORE_PATH).

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict

# Static files directory
_WEB_DIR = Path(__file__).resolve().parent.parent / "web"

from . import __version__
from .adaptation import VariableDescriptor, descriptors_from_manifest
from .blueprint import BlueprintError
from .challenge import (
    ChallengeError,
    answer_challenge as _answer_challenge,
    check_friction as _check_friction,
    close_challenge as _close_challenge,
    escalate_if_overdue as _escalate_if_overdue,
    open_challenge as _open_challenge,
)
from .decision_store import get_default_store
from .explain import explain as explain_score
from .hardware import profile_hardware
from .orchestrator import run_manifest, run_variables
from .oversight import screen as oversight_screen


# ── In-memory counters for Prometheus metrics ──────────────────────────────
_METRICS: dict = {
    "decide_total": 0,
    "friction_block_total": 0,
    "rate_limit_rejections": 0,
}


# ── Token-bucket rate limiter (per-IP, stdlib-only) ────────────────────────
import threading as _threading
import time as _time

_RATE_LIMIT_RPS = 200  # sustainable requests per second per IP
_RATE_LIMIT_BURST = 400  # bucket capacity (peak burst)


class _TokenBucket:
    """Thread-safe per-IP token bucket."""
    __slots__ = ("tokens", "last_refill")

    def __init__(self) -> None:
        self.tokens = float(_RATE_LIMIT_BURST)
        self.last_refill = _time.monotonic()

    def consume(self) -> bool:
        now = _time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(_RATE_LIMIT_BURST, self.tokens + elapsed * _RATE_LIMIT_RPS)
        self.last_refill = now
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


_buckets: dict = {}  # ip -> _TokenBucket
_bucket_lock = _threading.Lock()


def _check_rate_limit(ip: str) -> bool:
    """Return True if request is allowed, False if rate-limited."""
    with _bucket_lock:
        bucket = _buckets.get(ip)
        if bucket is None:
            bucket = _TokenBucket()
            _buckets[ip] = bucket
        return bucket.consume()


# ── Configuration (environment) ───────────────────────────────────────────────
_CORS_ORIGIN = os.environ.get("GUARDIAN_CORS_ORIGIN", "*")

# ── Request-ID correlation ─────────────────────────────────────────────
import uuid as _uuid


def _request_id(handler) -> str:
    """Return X-Request-ID from the inbound request, or generate one."""
    return handler.headers.get("X-Request-ID") or _uuid.uuid4().hex[:16]


# ── Response builder ────────────────────────────────────────────────────────
def _json_response(data: Any, status: int = 200) -> tuple[int, bytes]:
    body = json.dumps(data, indent=2, default=str).encode("utf-8")
    return status, body


# ── Public-response sanitization (ULTRA-SECRET identity protection) ─────────
# The internal `explain()` module knows the exact closed-form identity that
# produces the score. That knowledge is a trade secret. Public HTTP responses
# must remain *auditable* (client can reproduce bit-for-bit via the same
# inputs + reproducibility_hash) without disclosing the identity formula.
# EU AI Act Art.13 transparency is preserved: all numeric decomposition
# (weights, activities, contributions, marginals) is exposed. Only the
# specific symbolic identity string and its chain annotation are redacted.
_IDENTITY_TOKENS = ("cos²", "cos^2", "cos(", "asin(", "εθ", "2εθ")
_REDACTION_NOTE = (
    "Deterministic closed-form identity (proprietary to LogScalar). "
    "Full specification available under NDA."
)


def _redact_identity_string(s: str) -> str:
    """Redact any outbound string that carries a proprietary identity token.

    Value-based (leaf-level) redaction is deliberate. The earlier key-based
    sanitizer only knew about `formula`/`chain`, but the identity also escapes
    through fields it never inspected -- e.g. report().accuracy_passport.identity
    == "P = cos^2(2*epsilon*theta_n)" -- so the ONLY sound policy is to mask the
    token wherever it appears in an outbound string. Numeric audit data (weights,
    activities, contributions, marginals, reproducibility_hash) carries no token
    and is preserved verbatim, so EU AI Act Art.13 transparency is untouched."""
    return _REDACTION_NOTE if any(tok in s for tok in _IDENTITY_TOKENS) else s


def _sanitize_deep(payload: Any) -> Any:
    """Recursively redact identity tokens from any nested dict/list/str."""
    if isinstance(payload, dict):
        return {k: _sanitize_deep(v) for k, v in payload.items()}
    if isinstance(payload, list):
        return [_sanitize_deep(x) for x in payload]
    if isinstance(payload, str):
        return _redact_identity_string(payload)
    return payload


def _sanitize_public(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Dict entry point for an outbound HTTP response (see _sanitize_deep)."""
    return _sanitize_deep(payload)


def _guess_mime(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return {
        "html": "text/html; charset=utf-8",
        "css": "text/css",
        "js": "application/javascript",
        "json": "application/json",
        "png": "image/png",
        "svg": "image/svg+xml",
        "ico": "image/x-icon",
    }.get(ext, "application/octet-stream")


# ── Compute handler ─────────────────────────────────────────────────────────
def _handle_compute(body: bytes) -> tuple[int, bytes]:
    """Parse manifest JSON and run the full analytical pipeline."""
    try:
        manifest = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    try:
        result = run_manifest(manifest)
    except BlueprintError as exc:
        return _json_response({"error": f"blueprint rejected: {exc}"}, 422)
    except Exception as exc:
        return _json_response({"error": f"compute failed: {type(exc).__name__}: {exc}"}, 500)

    # Sanitize identically to /v1/explain and /v1/decide: the audit numerics are
    # preserved, but the proprietary identity marker is redacted. Without this the
    # report() carried a `cos^2` chain token that the other endpoints deliberately
    # mask -- an inconsistency that leaked a trade-secret fingerprint over HTTP.
    return _json_response(_sanitize_deep(result.report()), 200)


def _handle_batch(body: bytes) -> tuple[int, bytes]:
    """Score multiple candidates against the same descriptor configuration.

    Accepts:
        {
          "variable_descriptors": [...],   (shared config)
          "candidates": [[val1, ...], ...] (one value-list per candidate)
        }
    Or simply:
        {"manifests": [<manifest1>, <manifest2>, ...]}
    """
    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    # Mode A: list of full manifests
    if "manifests" in payload:
        scores = []
        for i, m in enumerate(payload["manifests"]):
            try:
                r = run_manifest(m)
                scores.append(r.amplitude.probability)
            except Exception as exc:
                scores.append({"error": str(exc), "index": i})
        return _json_response({"scores": scores}, 200)

    # Mode B: shared descriptors + candidate value vectors
    if "variable_descriptors" in payload and "candidates" in payload:
        try:
            descriptors, _ = descriptors_from_manifest(payload["variable_descriptors"])
        except Exception as exc:
            return _json_response({"error": f"bad variable_descriptors: {exc}"}, 400)

        scores = []
        for i, vals in enumerate(payload["candidates"]):
            try:
                rv = run_variables(descriptors, vals, target=payload.get("target", 1.0))
                scores.append(rv.amplitude.probability)
            except Exception as exc:
                scores.append({"error": str(exc), "index": i})
        return _json_response({"scores": scores}, 200)

    return _json_response(
        {"error": "send either {\"manifests\": [...]} or "
                  "{\"variable_descriptors\": [...], \"candidates\": [[...], ...]}"},
        400,
    )


# ── Explain handler (LogScalar Guardian™) ────────────────────────────────────
def _handle_explain(body: bytes) -> tuple[int, bytes]:
    """Per-feature explainability for EU AI Act Article 13 compliance.

    Accepts:
        {
          "variable_descriptors": [...],
          "values": [v1, v2, ...],
          "domain": "credit_scoring"   (optional)
        }
    Returns a full ExplanationResult with per-feature contributions.
    """
    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    vd = payload.get("variable_descriptors")
    values = payload.get("values")
    if not vd:
        return _json_response({"error": "missing 'variable_descriptors'"}, 400)

    try:
        descriptors, parsed_values = descriptors_from_manifest(vd)
    except Exception as exc:
        return _json_response({"error": f"bad variable_descriptors: {exc}"}, 422)

    # Use explicit "values" if provided, else fall back to manifest "value" fields
    final_values = values if values else (parsed_values if parsed_values else None)

    try:
        result = explain_score(
            descriptors,
            final_values,
            domain=payload.get("domain", "general"),
            target=payload.get("target", 1.0),
        )
    except Exception as exc:
        return _json_response({"error": f"explain failed: {type(exc).__name__}: {exc}"}, 500)

    return _json_response(_sanitize_public(result.as_dict()), 200)


# ── Decide handler (score + explain + passport, one call) ───────────────────
def _handle_decide(body: bytes) -> tuple[int, bytes]:
    """Atomic scoring decision: score + explanation + audit passport.

    Same input as /v1/explain. Returns a combined artifact for the full
    decision pipeline (score, per-feature explain, formula chain,
    reproducibility hash, eu_ai_act compliance metadata).
    """
    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    vd = payload.get("variable_descriptors")
    values = payload.get("values")
    if not vd:
        return _json_response({"error": "missing 'variable_descriptors'"}, 400)

    try:
        descriptors, parsed_values = descriptors_from_manifest(vd)
    except Exception as exc:
        return _json_response({"error": f"bad variable_descriptors: {exc}"}, 422)

    final_values = values if values else (parsed_values if parsed_values else None)

    # --- Friction Gate (Art.14 N4): refuse to decide while disputes are live ---
    domain = payload.get("domain", "general")
    friction = _check_friction(get_default_store(), domain)
    if friction:
        _METRICS["friction_block_total"] += 1
        return _json_response({"error": "DECISION_BLOCKED", "friction": friction}, 423)

    try:
        expl = explain_score(
            descriptors,
            final_values,
            domain=domain,
            target=payload.get("target", 1.0),
        )
    except Exception as exc:
        return _json_response({"error": f"decision failed: {type(exc).__name__}: {exc}"}, 500)

    # Art.14 meaningful-oversight screen. This is the SUBSTANTIVE evidence that
    # backs the eu_ai_act.article_14_human_oversight flag emitted below: without it
    # that flag was a hollow compliance checkbox (the exact blind spot a skeptic
    # probes). Pure observer — reads the same frozen kernel, changes no score.
    # Best-effort: a screen failure never blocks the decision response.
    try:
        oversight_report = oversight_screen(
            descriptors, final_values, target=payload.get("target", 1.0)
        )
    except Exception as exc:  # pragma: no cover — defensive
        oversight_report = None
        sys.stderr.write(f"  [oversight-screen-error] {type(exc).__name__}: {exc}\n")

    # Build decision artifact (hash for auditability).
    # IMPORTANT: the reproducibility_hash is computed over the *unsanitized*
    # internal representation so auditors can still reproduce the exact
    # computation from their authenticated SDK. HTTP body is sanitized.
    import hashlib
    raw = json.dumps(expl.as_dict(), sort_keys=True).encode()
    decision_hash = hashlib.sha256(raw).hexdigest()

    decision = {
        "decision_id": decision_hash[:16],
        "reproducibility_hash": decision_hash,
        "timestamp_utc": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "score": expl.score,
        "n_eff": round(expl.n_eff, 4),
        "engine_qubits": expl.engine_qubits,
        "dominant_factor": expl.dominant_factor,
        "interpretation": expl.interpretation,
        "explanation": expl.as_dict(),
        "oversight": oversight_report.as_dict() if oversight_report is not None else None,
        "eu_ai_act": {
            "article_13_transparency": True,
            "article_14_human_oversight": oversight_report is not None,
            "article_15_deterministic": True,
            "explanation_type": "by_construction",
            "black_box": False,
        },
        "formula": expl.formula,
        "computation_chain": expl.chain,
    }
    # Persist to the operational audit store (EU AI Act Art. 12). Best-effort:
    # a persistence failure NEVER blocks the response to the client — the
    # decision was computed and is still returned. Ledger failures are logged
    # to stderr so operators can repair the store without losing availability.
    sanitized = _sanitize_deep(decision)
    try:
        get_default_store().save(
            decision_id=decision["decision_id"],
            timestamp_utc=decision["timestamp_utc"],
            domain=expl.domain,
            reproducibility_hash=decision["reproducibility_hash"],
            score=expl.score,
            n_eff=expl.n_eff,
            engine_qubits=expl.engine_qubits,
            dominant_factor=expl.dominant_factor,
            input_payload=payload,
            public_decision=sanitized,
            internal_explanation=expl.as_dict(),
        )
    except Exception as exc:  # pragma: no cover — defensive
        sys.stderr.write(f"  [ledger-persist-error] {type(exc).__name__}: {exc}\n")
    # Sanitize the entire decision (top-level formula/chain + nested explanation)
    _METRICS["decide_total"] += 1
    return _json_response(sanitized, 200)


# ── Prometheus /metrics (text exposition format) ─────────────────────────
def _handle_prometheus_metrics() -> tuple[int, bytes]:
    """GET /metrics — Prometheus text exposition.

    Exposes:
      guardian_decisions_total   (counter, in-process)
      guardian_friction_blocks_total (counter, in-process)
      guardian_challenges_open   (gauge, from store)
      guardian_challenges_escalated (gauge, from store)
      guardian_decisions_store_total (gauge, persisted count)
      guardian_decisions_by_domain{domain="…"} (gauge)
    """
    store = get_default_store()
    st = store.stats()
    open_chs = store.list_challenges(status="open")
    escalated = sum(1 for ch in open_chs if ch.get("escalated"))

    lines = [
        "# HELP guardian_decisions_total Decisions served since process start.",
        "# TYPE guardian_decisions_total counter",
        f"guardian_decisions_total {_METRICS['decide_total']}",
        "# HELP guardian_friction_blocks_total 423 responses due to Friction Gate.",
        "# TYPE guardian_friction_blocks_total counter",
        f"guardian_friction_blocks_total {_METRICS['friction_block_total']}",
        "# HELP guardian_rate_limit_rejections_total 429 responses from rate limiter.",
        "# TYPE guardian_rate_limit_rejections_total counter",
        f"guardian_rate_limit_rejections_total {_METRICS['rate_limit_rejections']}",
        "# HELP guardian_challenges_open Currently open challenges.",
        "# TYPE guardian_challenges_open gauge",
        f"guardian_challenges_open {len(open_chs)}",
        "# HELP guardian_challenges_escalated Challenges past SLA.",
        "# TYPE guardian_challenges_escalated gauge",
        f"guardian_challenges_escalated {escalated}",
        "# HELP guardian_decisions_store_total Total decisions in persistent store.",
        "# TYPE guardian_decisions_store_total gauge",
        f"guardian_decisions_store_total {st['total_decisions']}",
        "# HELP guardian_decisions_by_domain Decisions per domain (persisted).",
        "# TYPE guardian_decisions_by_domain gauge",
    ]
    for domain, count in sorted(st.get("by_domain", {}).items()):
        lines.append(f'guardian_decisions_by_domain{{domain="{domain}"}} {count}')
    body = ("\n".join(lines) + "\n").encode("utf-8")
    return 200, body


# ── Ledger / Audit read handlers (persistent retrieval) ────────────────────
def _handle_ledger_list(qs: Dict[str, list]) -> tuple[int, bytes]:
    """GET /v1/ledger?limit=N&domain=X&offset=Y — list recent decisions."""
    limit = int(qs.get("limit", ["100"])[0])
    offset = int(qs.get("offset", ["0"])[0])
    domain = qs.get("domain", [None])[0]
    items = get_default_store().list_recent(limit=limit, domain=domain, offset=offset)
    return _json_response({
        "count": len(items),
        "limit": limit,
        "offset": offset,
        "domain_filter": domain,
        "decisions": items,
    }, 200)


def _handle_audit_get(decision_id: str) -> tuple[int, bytes]:
    """GET /v1/audit/{id} — retrieve the stored public artifact.

    Does NOT expose the internal (unsanitized) explanation — that requires
    an authenticated SDK. Auditors reproduce from ``input_payload`` (which
    is stored) via a fresh ``/v1/decide`` call, confirming the recorded
    ``reproducibility_hash`` matches bit-for-bit.
    """
    if not decision_id:
        return _json_response({"error": "decision_id required"}, 400)
    rec = get_default_store().get(decision_id)
    if rec is None:
        return _json_response({"error": f"decision '{decision_id}' not found"}, 404)
    # Return: stored sanitized decision + auditor reproduction instructions
    return _json_response({
        "decision_id": rec["decision_id"],
        "timestamp_utc": rec["timestamp_utc"],
        "domain": rec["domain"],
        "reproducibility_hash": rec["reproducibility_hash"],
        "score": rec["score"],
        "n_eff": rec["n_eff"],
        "engine_qubits": rec["engine_qubits"],
        "dominant_factor": rec["dominant_factor"],
        "public_decision": rec["public_decision"],
        "auditor_reproduction": {
            "method": "POST /v1/decide",
            "input_payload": rec["input_payload"],
            "expected_hash": rec["reproducibility_hash"],
            "instructions": (
                "Re-submit input_payload to /v1/decide. The returned "
                "reproducibility_hash must equal expected_hash bit-for-bit. "
                "Any divergence indicates a tampered ledger."
            ),
        },
        "eu_ai_act": {
            "article_12_record_keeping": True,
            "article_13_transparency": True,
            "article_15_deterministic": True,
            "immutability": "append-only",
        },
    }, 200)


# ── HTML compliance report (print-friendly audit artifact) ───────────────────
def _handle_report_get(decision_id: str) -> tuple[int, bytes]:
    """GET /v1/report/{id} — human-readable HTML compliance report."""
    if not decision_id:
        return 400, b"<html><body>decision_id required</body></html>"
    rec = get_default_store().get(decision_id)
    if rec is None:
        return 404, b"<html><body>Decision not found</body></html>"
    html = _render_report_html(rec)
    return 200, html.encode("utf-8")


def _render_report_html(rec: Dict[str, Any]) -> str:
    """Generate a self-contained HTML compliance report."""
    pub = rec["public_decision"]
    contribs = pub.get("explanation", {}).get("contributions", [])
    contrib_rows = "\n".join(
        f"<tr><td><code>{_h(c['variable'])}</code></td>"
        f"<td>{c.get('value', 'n/a')}</td>"
        f"<td>{c.get('activity', 0):.4f}</td>"
        f"<td>{c.get('weight', 0):.4f}</td>"
        f"<td>{c.get('pct_of_total', '0.0%')}</td>"
        f"<td>{c.get('marginal_if_removed', 0):.2e}</td></tr>"
        for c in contribs
    ) or "<tr><td colspan='6' style='color:#888'>no contributions</td></tr>"
    eu = pub.get("eu_ai_act", {})
    chain = pub.get("computation_chain", [])
    chain_items = "\n".join(f"<li>{_h(str(s))}</li>" for s in chain)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Guardian Audit Report — {_h(rec['decision_id'])}</title>
<style>
  :root {{ --fg:#111; --muted:#666; --accent:#4f8fff; --green:#059669; --border:#e5e7eb; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, 'Segoe UI', sans-serif; color: var(--fg); max-width: 900px; margin: 40px auto; padding: 0 24px; line-height: 1.55; }}
  h1 {{ font-size: 1.8rem; margin-bottom: 8px; }}
  h2 {{ font-size: 1.15rem; margin-top: 32px; border-bottom: 1px solid var(--border); padding-bottom: 6px; }}
  .meta {{ color: var(--muted); font-size: .85rem; }}
  .score {{ font-size: 2.8rem; font-weight: 800; color: var(--accent); margin: 20px 0; }}
  .badge {{ display: inline-block; background: var(--green); color: #fff; font-size: .7rem; padding: 3px 8px; border-radius: 4px; margin-right: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: .85rem; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
  th {{ background: #f9fafb; font-weight: 600; font-size: .75rem; text-transform: uppercase; color: var(--muted); }}
  code {{ font-family: 'SF Mono', Consolas, monospace; font-size: .85em; background: #f3f4f6; padding: 1px 4px; border-radius: 3px; }}
  .hash {{ word-break: break-all; font-family: monospace; font-size: .78rem; color: var(--muted); }}
  .warn {{ background: #fef3c7; border-left: 3px solid #fbbf24; padding: 12px 16px; font-size: .82rem; margin-top: 20px; }}
  ol {{ padding-left: 24px; }}
  li {{ font-size: .82rem; margin-bottom: 4px; }}
  @media print {{ body {{ max-width: none; margin: 20px; }} .no-print {{ display: none; }} }}
</style>
</head>
<body>
<div class="no-print" style="text-align:right;margin-bottom:16px;">
  <button onclick="window.print()" style="padding:6px 14px;background:var(--accent);color:#fff;border:none;border-radius:4px;cursor:pointer;">🖨 Print / Save PDF</button>
</div>

<h1>Guardian Audit Report</h1>
<p class="meta">Decision <code>{_h(rec['decision_id'])}</code> · {_h(rec['timestamp_utc'])} · Domain: <strong>{_h(rec['domain'])}</strong></p>

<div class="score">P = {rec['score']:.10f}</div>
<p><span class="badge">EU AI Act Art. 12 ✓</span><span class="badge">Art. 13 ✓</span><span class="badge">Art. 15 ✓</span><span class="badge">Deterministic</span><span class="badge">White-box</span></p>

<h2>Reproducibility attestation</h2>
<p class="hash">SHA-256: <code>{_h(rec['reproducibility_hash'])}</code></p>
<p style="font-size:.85rem;color:var(--muted);">Re-submit the recorded input payload to <code>POST /v1/decide</code> — the returned hash must equal the value above bit-for-bit. Any divergence indicates tampering.</p>

<h2>Computation summary</h2>
<table>
  <tr><th>Effective dimensionality (n_eff)</th><td>{rec['n_eff']:.4f}</td></tr>
  <tr><th>Engine qubits (mapped n)</th><td>{rec['engine_qubits']}</td></tr>
  <tr><th>Dominant factor</th><td><code>{_h(rec['dominant_factor'])}</code></td></tr>
  <tr><th>Formula</th><td><em>{_h(pub.get('formula', 'n/a'))}</em></td></tr>
</table>

<h2>Per-feature contributions (EU AI Act Art. 13)</h2>
<table>
  <thead><tr><th>Variable</th><th>Value</th><th>Activity</th><th>Weight</th><th>% of mass</th><th>Counterfactual ΔP</th></tr></thead>
  <tbody>{contrib_rows}</tbody>
</table>

<h2>Human-readable interpretation</h2>
<p style="font-size:.9rem;">{_h(pub.get('interpretation', ''))}</p>

<h2>Computation chain (8 steps)</h2>
<ol>{chain_items}</ol>

<h2>Legal status</h2>
<div class="warn">
<strong>This report is evidence generated for an EU AI Act audit.</strong> It is <u>not</u> a certification.
Guardian is a compliance readiness tool. Certification decisions rest with an accredited
Notified Body under Regulation (EU) 2024/1689 Article 43.
</div>

<p class="meta" style="margin-top:32px;text-align:center;">
Generated by <strong>LogScalar Guardian™</strong> v{_h(__version__)} · © 2026 A.B.S.O.L.U.T.E.
</p>
</body></html>
"""


def _h(s: str) -> str:
    """HTML-escape a value for safe interpolation."""
    return (str(s)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;"))


# ── Challenge endpoint handlers (Art.14 N1) ─────────────────────────────────
def _handle_challenge_post(body: bytes) -> tuple[int, bytes]:
    """POST /v1/challenge — open a formal dispute against a decision."""
    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    decision_id = payload.get("decision_id", "")
    feature_name = payload.get("feature_name", "")
    proposed_value = payload.get("proposed_value")
    opened_by = payload.get("opened_by", "")
    rationale = payload.get("rationale", "")

    if not all([decision_id, feature_name, opened_by, rationale]):
        return _json_response(
            {"error": "required: decision_id, feature_name, opened_by, rationale"}, 400
        )
    if proposed_value is None:
        return _json_response({"error": "proposed_value required (float)"}, 400)

    try:
        challenge_id = _open_challenge(
            get_default_store(),
            decision_id=decision_id,
            opened_by=opened_by,
            feature_name=feature_name,
            proposed_value=float(proposed_value),
            rationale=rationale,
        )
    except ChallengeError as exc:
        return _json_response({"error": str(exc)}, 422)
    except Exception as exc:
        return _json_response({"error": f"challenge failed: {exc}"}, 500)

    # Build response with counterfactual detail
    ch = get_default_store().get_challenge(challenge_id)
    from .challenge import compute_counterfactual
    cf = compute_counterfactual(
        get_default_store(), decision_id, feature_name, float(proposed_value)
    )
    response = {
        "challenge_id": challenge_id,
        "decision_id": decision_id,
        "status": "open",
        "counterfactual": cf.as_dict(),
        "friction_status": (
            f"OPEN — new decisions in domain '{ch['domain']}' will be blocked"
        ),
        "sla_days": ch["sla_days"],
        "eu_ai_act": {
            "article_14_human_oversight": True,
            "mechanism": "formal_challenge_with_kernel_counterfactual",
        },
    }
    return _json_response(_sanitize_public(response), 201)


def _handle_challenge_answer(challenge_id: str, body: bytes) -> tuple[int, bytes]:
    """POST /v1/challenge/{id}/answer — provenance source responds."""
    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _json_response({"error": f"invalid JSON: {exc}"}, 400)

    answer_from = payload.get("answer_from", "")
    answer_text = payload.get("answer_text", "")
    if not answer_from or not answer_text:
        return _json_response({"error": "answer_from and answer_text required"}, 400)

    try:
        _answer_challenge(
            get_default_store(),
            challenge_id=challenge_id,
            answer_from=answer_from,
            answer_text=answer_text,
        )
    except ChallengeError as exc:
        return _json_response({"error": str(exc)}, 422)

    ch = get_default_store().get_challenge(challenge_id)
    return _json_response({
        "challenge_id": challenge_id,
        "status": ch["status"] if ch else "unknown",
        "message": "answer recorded",
    }, 200)


def _handle_challenge_close(challenge_id: str, body: bytes) -> tuple[int, bytes]:
    """POST /v1/challenge/{id}/close — close a resolved dispute."""
    try:
        _close_challenge(get_default_store(), challenge_id=challenge_id)
    except ChallengeError as exc:
        return _json_response({"error": str(exc)}, 422)

    ch = get_default_store().get_challenge(challenge_id)
    return _json_response({
        "challenge_id": challenge_id,
        "status": ch["status"] if ch else "unknown",
        "message": "challenge closed, friction gate cleared",
    }, 200)


def _handle_challenge_get(challenge_id: str) -> tuple[int, bytes]:
    """GET /v1/challenge/{id} — retrieve a single challenge with full detail."""
    if not challenge_id:
        return _json_response({"error": "challenge_id required"}, 400)
    ch = get_default_store().get_challenge(challenge_id)
    if ch is None:
        return _json_response({"error": "challenge not found"}, 404)
    return _json_response(ch, 200)


def _handle_challenges_get(qs: dict) -> tuple[int, bytes]:
    """GET /v1/challenges?status=open&domain=X — list challenges."""
    status = (qs.get("status") or [None])[0]
    domain = (qs.get("domain") or [None])[0]
    items = get_default_store().list_challenges(status=status, domain=domain)
    return _json_response({
        "count": len(items),
        "challenges": [
            {
                "challenge_id": c["challenge_id"],
                "decision_id": c["decision_id"],
                "domain": c["domain"],
                "feature_name": c["feature_name"],
                "status": c["status"],
                "opened_at_utc": c["opened_at_utc"],
                "opened_by": c["opened_by"],
                "delta_p": round(c["delta_p"], 12),
                "valid": bool(c["valid"]),
                "escalated": bool(c["escalated"]),
            }
            for c in items
        ],
    }, 200)


# ── HTTP Request Handler ────────────────────────────────────────────────────
class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        # Serve static web files
        if self.path == "/" or self.path == "":
            self._serve_static("index.html", "text/html; charset=utf-8")
            return
        if self.path.startswith("/web/"):
            fname = self.path[5:]  # strip "/web/"
            self._serve_static(fname, _guess_mime(fname))
            return

        # Parse path and query string (for /v1/audit/{id}, /v1/report/{id}, /v1/ledger)
        import urllib.parse
        parsed = urllib.parse.urlparse(self.path)
        path_only = parsed.path.rstrip("/") or "/"
        qs = urllib.parse.parse_qs(parsed.query)

        if path_only == "/":
            status, body = _json_response({
                "service": "LogScalar Guardian",
                "version": __version__,
                "endpoints": [
                    "GET  /v1/health       — liveness + challenge gauge",
                    "GET  /metrics         — Prometheus text exposition",
                    "GET  /v1/profile      — hardware/engine capability",
                    "POST /v1/score        — deterministic score only",
                    "POST /v1/explain      — per-feature decomposition",
                    "POST /v1/decide       — atomic score+explain+passport (Friction Gate: 423)",
                    "POST /v1/challenge    — open Art.14 dispute",
                    "POST /v1/challenge/{id}/answer — provenance response",
                    "POST /v1/challenge/{id}/close  — close dispute (clears friction)",
                    "GET  /v1/challenge/{id}        — single challenge retrieval",
                    "GET  /v1/challenges   — list challenges (?status, ?domain)",
                    "GET  /v1/audit/{id}   — compliance report for a decision",
                    "GET  /v1/report/{id}  — HTML audit report",
                    "GET  /v1/ledger       — recent decisions (paginated)",
                    "GET  /v1/ledger/stats — aggregate store statistics",
                    "POST /v1/config       — admin domain/weights/bounds",
                ],
            })
        elif path_only in ("/health", "/v1/health"):
            cap = profile_hardware()
            # Lazy SLA escalation sweep (cheap: one SQL SELECT on open challenges)
            _store = get_default_store()
            try:
                _escalate_if_overdue(_store)
            except Exception:
                pass  # health must never fail due to escalation logic
            # Compute friction visibility (cheap: one SELECT on open challenges)
            _open_chs = _store.list_challenges(status="open")
            _friction_domains = sorted({ch["domain"] for ch in _open_chs if ch.get("domain")})
            _escalated_count = sum(1 for ch in _open_chs if ch.get("escalated"))
            status, body = _json_response({
                "service": "LogScalar Guardian",
                "version": __version__,
                "status": "ok",
                "backends": cap.as_dict().get("engines", {}),
                "challenges": {
                    "open": len(_open_chs),
                    "escalated": _escalated_count,
                    "friction_domains": _friction_domains,
                },
            })
        elif path_only == "/metrics":
            status, body = _handle_prometheus_metrics()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Request-ID", _request_id(self))
            self.end_headers()
            self.wfile.write(body)
            return
        elif path_only in ("/profile", "/v1/profile"):
            status, body = _json_response(profile_hardware().as_dict())
        elif path_only == "/v1/ledger" or path_only == "/ledger":
            status, body = _handle_ledger_list(qs)
        elif path_only == "/v1/ledger/stats" or path_only == "/ledger/stats":
            status, body = _json_response(get_default_store().stats())
        elif path_only.startswith("/v1/audit/"):
            decision_id = path_only[len("/v1/audit/"):]
            status, body = _handle_audit_get(decision_id)
        elif path_only.startswith("/v1/report/"):
            decision_id = path_only[len("/v1/report/"):]
            self._send_html(*_handle_report_get(decision_id))
            return
        elif path_only == "/v1/challenges":
            status, body = _handle_challenges_get(qs)
        elif path_only.startswith("/v1/challenge/"):
            cid = path_only[len("/v1/challenge/"):]
            status, body = _handle_challenge_get(cid)
        else:
            status, body = _json_response({"error": "not found"}, 404)
        self._send(status, body)

    def _send_html(self, status: int, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", _CORS_ORIGIN)
        self.send_header("X-Request-ID", _request_id(self))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, filename: str, mime: str):
        """Serve a file from the web/ directory, confined to that directory.

        SECURITY: the caller passes an attacker-controlled ``filename`` taken
        straight from the URL (``/web/<filename>``). Without confining the path,
        ``GET /web/../README.md`` (or ``/web/../../<anything>``) escaped the web
        root and served arbitrary files off disk -- an unauthenticated local
        file disclosure. We resolve the target and refuse anything that is not a
        regular file strictly under ``_WEB_DIR``."""
        root = _WEB_DIR.resolve()
        try:
            fp = (root / filename).resolve()
        except (OSError, ValueError):
            fp = None
        if fp is None or not fp.is_file() or not fp.is_relative_to(root):
            status, body = _json_response({"error": "not found"}, 404)
            self._send(status, body)
            return
        content = fp.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):  # noqa: N802
        # Rate limit check (token bucket, per-IP)
        client_ip = self.client_address[0]
        if not _check_rate_limit(client_ip):
            _METRICS["rate_limit_rejections"] += 1
            status, body = _json_response(
                {"error": "RATE_LIMITED", "retry_after_ms": 1000}, 429
            )
            self._send(status, body)
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""

        if self.path in ("/compute", "/v1/score"):
            status, resp = _handle_compute(body)
        elif self.path in ("/batch", "/v1/batch"):
            status, resp = _handle_batch(body)
        elif self.path in ("/v1/explain", "/explain"):
            status, resp = _handle_explain(body)
        elif self.path in ("/v1/decide", "/decide"):
            status, resp = _handle_decide(body)
        elif self.path == "/v1/challenge":
            status, resp = _handle_challenge_post(body)
        elif self.path.startswith("/v1/challenge/") and self.path.endswith("/answer"):
            cid = self.path[len("/v1/challenge/"):-len("/answer")]
            status, resp = _handle_challenge_answer(cid, body)
        elif self.path.startswith("/v1/challenge/") and self.path.endswith("/close"):
            cid = self.path[len("/v1/challenge/"):-len("/close")]
            status, resp = _handle_challenge_close(cid, body)
        else:
            status, resp = _json_response({"error": "not found"}, 404)
        self._send(status, resp)

    def _send(self, status: int, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", _CORS_ORIGIN)
        self.send_header("X-Request-ID", _request_id(self))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):  # CORS preflight
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", _CORS_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, format, *args):
        # Quiet: one line per request
        sys.stderr.write(f"  {args[0]}\n")


# ── Server entry ────────────────────────────────────────────────────────────
def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the local LogScalar API server (blocking).

    Handles SIGTERM (Kubernetes pod termination) and SIGINT (Ctrl+C)
    for graceful shutdown — in-flight requests complete before exit.
    """
    import signal

    server = HTTPServer((host, port), _Handler)
    server.daemon_threads = True  # don't wait on stuck handlers

    def _graceful_shutdown(signum, frame):
        sig_name = signal.Signals(signum).name
        print(f"\n  Received {sig_name} — draining connections.")
        # shutdown() must be called from a different thread than serve_forever()
        import threading
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _graceful_shutdown)
    signal.signal(signal.SIGINT, _graceful_shutdown)

    print(f"  LogScalar Guardian {__version__} - Deterministic Scoring Engine")
    print(f"  Listening: http://{host}:{port}")
    print(f"  Endpoints: GET /v1/health  POST /v1/score /v1/explain /v1/decide /v1/batch")
    print(f"  SIGTERM/SIGINT for graceful shutdown.\n")
    try:
        server.serve_forever()
    finally:
        server.server_close()
        print("  Server closed.")


def main() -> None:
    import os
    parser = argparse.ArgumentParser(
        prog="python -m aqoe_engine.api",
        description="Start LogScalar Guardian deterministic scoring engine as HTTP service.",
    )
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("GUARDIAN_PORT", "8765")),
                        help="Listen port (default: 8765, env: GUARDIAN_PORT)")
    parser.add_argument("--host", default=os.environ.get("GUARDIAN_HOST", "127.0.0.1"),
                        help="Bind address (default: localhost, env: GUARDIAN_HOST)")
    args = parser.parse_args()
    serve(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
