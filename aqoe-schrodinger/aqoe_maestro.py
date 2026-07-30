"""
AQOE Maestro HTTP Service adapter for Schrödinger Suite.

Interfaces with the Schrödinger Maestro REST API (port 52999 by default) to:
- Submit Glide SP/XP docking jobs programmatically
- Submit FEP+ free-energy perturbation jobs
- Poll job status and retrieve results (ΔΔG, GScore)

Requires Schrödinger Suite 2022-4+ with Maestro HTTP Service enabled:
    $SCHRODINGER/maestro -httpport 52999 -batch
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import HttpFunc, default_http

_API = "/api/v1"
_DEFAULT_URL = "http://localhost:52999"
_TERMINAL = frozenset({"completed", "failed", "canceled"})


class MaestroClient:
    """
    REST client for the Schrödinger Maestro HTTP Service.

    Args:
        base_url:   Maestro service URL (default: http://localhost:52999)
        auth_token: Bearer token (env: MAESTRO_API_TOKEN)
        http_fn:    Injectable HTTP transport for testing
    """

    def __init__(
        self,
        base_url: str = _DEFAULT_URL,
        auth_token: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._token = auth_token or os.environ.get("MAESTRO_API_TOKEN", "")
        self._http = http_fn or default_http

    # ── helpers ───────────────────────────────────────────────────────────────

    def _url(self, path: str) -> str:
        return f"{self._base}{_API}{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    # ── public API ────────────────────────────────────────────────────────────

    def health(self) -> bool:
        """Return True if the Maestro HTTP Service is reachable and healthy."""
        try:
            status, body = self._http("GET", self._url("/health"), self._headers(), "")
            if status != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def list_jobs(self) -> List[Dict[str, Any]]:
        """Return list of all jobs known to this Maestro session."""
        status, body = self._http("GET", self._url("/jobs"), self._headers(), "")
        if status != 200:
            return []
        return json.loads(body).get("jobs", [])

    def submit_glide_job(
        self,
        input_sdf: str,
        grid_file: str,
        precision: str = "SP",
        job_name: str = "aqoe_glide",
    ) -> str:
        """
        Submit a Glide docking job via Maestro HTTP Service.

        Args:
            input_sdf:  Path to input SDF ligand library
            grid_file:  Path to Glide receptor grid (.zip)
            precision:  "SP", "XP", or "HTVS"
            job_name:   Label for the job
        Returns:
            job_id string
        Raises:
            RuntimeError if submission fails (non-2xx)
        """
        payload = {
            "type": "glide",
            "name": job_name,
            "input_sdf": input_sdf,
            "grid_file": grid_file,
            "precision": precision,
        }
        status, body = self._http(
            "POST", self._url("/jobs"), self._headers(), json.dumps(payload)
        )
        if status not in (200, 201):
            raise RuntimeError(
                f"Glide job submission failed: HTTP {status} — {body[:300]}"
            )
        return json.loads(body).get("job_id", "")

    def submit_fep_job(
        self,
        fep_map: Dict[str, Any],
        job_name: str = "aqoe_fep",
    ) -> str:
        """
        Submit an FEP+ perturbation map job.

        Args:
            fep_map:  Serialised FEP map (reference_smiles + perturbations list)
            job_name: Label for the job
        Returns:
            job_id string
        Raises:
            RuntimeError if submission fails (non-2xx)
        """
        payload = {"type": "fep", "name": job_name, "fep_map": fep_map}
        status, body = self._http(
            "POST", self._url("/jobs"), self._headers(), json.dumps(payload)
        )
        if status not in (200, 201):
            raise RuntimeError(
                f"FEP+ job submission failed: HTTP {status} — {body[:300]}"
            )
        return json.loads(body).get("job_id", "")

    def poll_job(
        self,
        job_id: str,
        timeout_s: float = 3600.0,
        poll_interval_s: float = 30.0,
        log_fn=None,
    ) -> str:
        """
        Block until job reaches a terminal state or timeout expires.

        Returns:
            Final status string: "completed" | "failed" | "canceled"
        Raises:
            RuntimeError on HTTP error
            TimeoutError if timeout_s is exceeded
        """
        if log_fn is None:
            log_fn = lambda m: None

        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            status, body = self._http(
                "GET", self._url(f"/jobs/{job_id}"), self._headers(), ""
            )
            if status != 200:
                raise RuntimeError(f"Job status check failed: HTTP {status}")
            data = json.loads(body)
            job_status = data.get("status", "")
            progress = data.get("progress", 0)
            log_fn(f"[maestro] job {job_id}: {job_status} ({progress}%)")
            if job_status in _TERMINAL:
                return job_status
            time.sleep(poll_interval_s)

        raise TimeoutError(f"Job {job_id} did not finish within {timeout_s}s")

    def get_results(self, job_id: str) -> List[Dict[str, Any]]:
        """
        Retrieve completed job results.

        For Glide jobs: [{name, smiles, gscore, emodel, docking_score, ...}]
        For FEP+ jobs:  [{edge_name, ddg_kcal, ddg_err, convergence, ...}]
        Raises:
            RuntimeError if fetch fails
        """
        status, body = self._http(
            "GET", self._url(f"/jobs/{job_id}/results"), self._headers(), ""
        )
        if status != 200:
            raise RuntimeError(
                f"Results fetch failed for job {job_id}: HTTP {status} — {body[:300]}"
            )
        return json.loads(body).get("results", [])

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a queued or running job. Returns True on success."""
        status, _ = self._http(
            "DELETE", self._url(f"/jobs/{job_id}"), self._headers(), ""
        )
        return status in (200, 204)
