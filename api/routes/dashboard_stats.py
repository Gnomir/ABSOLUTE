"""
Dashboard Stats API — Aggregated PostgreSQL metrics for the main dashboard.

GET /dashboard/stats  — Platform-wide KPIs + per-module stats + latest benchmark
GET /dashboard/activity — Last N computation events across all modules

Author: Inventor Mironov Mykhailo Viktorovych
"""
import logging
import time
from typing import Dict, List, Optional

from fastapi import APIRouter, Request
from sqlalchemy import func, select, desc, text, Integer

from api.db.database import AsyncSessionLocal
from api.db.models import BenchmarkRun, ModuleResult, SynergyCertificate

logger = logging.getLogger(__name__)
router = APIRouter()

_KNOWN_MODULES = [
    "pharma", "finance", "logistics", "government", "defense",
    "chemistry", "energy", "military", "sovereign", "coalition",
    "optimize", "synergy", "uit", "ai_pipeline", "pharma_discovery",
    "energy_grid", "compliance",
]


def _extract_user(request: Request) -> Optional[str]:
    jwt = getattr(request.state, "jwt_payload", None)
    if jwt:
        return jwt.get("sub")
    return None


@router.get("/dashboard/stats")
async def get_dashboard_stats(request: Request):
    """
    Aggregated platform statistics from PostgreSQL.

    Returns:
    - per_module: computation counts, verified counts, last_computed_at
    - totals: platform-wide sums
    - latest_benchmark: most recent BenchmarkRun record
    - certificates: total synergy certificates
    """
    t0 = time.perf_counter()
    user_id = _extract_user(request)

    per_module: List[Dict] = []
    totals: Dict = {
        "total_computations": 0,
        "total_verified": 0,
        "total_starred": 0,
        "total_certificates": 0,
        "active_modules": 0,
    }
    latest_benchmark: Optional[Dict] = None

    try:
        async with AsyncSessionLocal() as session:
            # ── Per-module stats ──────────────────────────────────────────────
            if user_id:
                q = (
                    select(
                        ModuleResult.module,
                        func.count(ModuleResult.id).label("total"),
                        func.sum(func.cast(ModuleResult.verified, Integer)).label("verified_count"),
                        func.sum(func.cast(ModuleResult.starred, Integer)).label("starred_count"),
                        func.max(ModuleResult.created_at).label("last_computed_at"),
                        func.avg(ModuleResult.compute_ms).label("avg_compute_ms"),
                    )
                    .where(ModuleResult.user_id == user_id)
                    .group_by(ModuleResult.module)
                    .order_by(desc(func.count(ModuleResult.id)))
                )
            else:
                q = (
                    select(
                        ModuleResult.module,
                        func.count(ModuleResult.id).label("total"),
                        func.sum(func.cast(ModuleResult.verified, Integer)).label("verified_count"),
                        func.sum(func.cast(ModuleResult.starred, Integer)).label("starred_count"),
                        func.max(ModuleResult.created_at).label("last_computed_at"),
                        func.avg(ModuleResult.compute_ms).label("avg_compute_ms"),
                    )
                    .group_by(ModuleResult.module)
                    .order_by(desc(func.count(ModuleResult.id)))
                )

            rows = await session.execute(q)
            for row in rows:
                module_data = {
                    "module": row.module,
                    "total": int(row.total or 0),
                    "verified": int(row.verified_count or 0),
                    "starred": int(row.starred_count or 0),
                    "last_computed_at": row.last_computed_at.isoformat() if row.last_computed_at else None,
                    "avg_compute_ms": round(float(row.avg_compute_ms or 0), 2),
                }
                per_module.append(module_data)
                totals["total_computations"] += module_data["total"]
                totals["total_verified"] += module_data["verified"]
                totals["total_starred"] += module_data["starred"]

            totals["active_modules"] = len(per_module)

            # ── Certificates ─────────────────────────────────────────────────
            if user_id:
                cert_q = select(func.count(SynergyCertificate.id)).where(
                    SynergyCertificate.user_id == user_id
                )
            else:
                cert_q = select(func.count(SynergyCertificate.id))
            cert_count = await session.execute(cert_q)
            totals["total_certificates"] = int(cert_count.scalar() or 0)

            # ── Latest benchmark ──────────────────────────────────────────────
            bench_q = (
                select(BenchmarkRun)
                .order_by(desc(BenchmarkRun.created_at))
                .limit(1)
            )
            bench_row = await session.execute(bench_q)
            bench = bench_row.scalars().first()
            if bench:
                latest_benchmark = {
                    "run_type": bench.run_type,
                    "rust_avg_ops": bench.rust_avg_ops,
                    "rust_peak_ops": bench.rust_peak_ops,
                    "wasm_avg_ops": bench.wasm_avg_ops,
                    "wasm_peak_ops": bench.wasm_peak_ops,
                    "speedup_avg": bench.speedup_avg,
                    "unitarity_rust_pass": bench.unitarity_rust_pass,
                    "unitarity_wasm_pass": bench.unitarity_wasm_pass,
                    "created_at": bench.created_at.isoformat() if bench.created_at else None,
                }

    except Exception as e:
        logger.error(f"Dashboard stats query failed: {e}", exc_info=True)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "status": "ok",
        "elapsed_ms": elapsed_ms,
        "user_id": user_id,
        "per_module": per_module,
        "totals": totals,
        "latest_benchmark": latest_benchmark,
        "platform": {
            "name": "A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA",
            "mission": "60% revenue → Come Back Alive Foundation (Ukrainian Armed Forces)",
            "engines": 3,
            "formula": "P = cos²(2εθ)",
            "complexity": "O(1)",
        },
    }


@router.get("/dashboard/activity")
async def get_dashboard_activity(request: Request, limit: int = 15):
    """
    Recent computation events across all modules for the current user.
    Returns up to `limit` most recent records with module, operation, timestamp, engine.
    """
    if limit > 50:
        limit = 50
    user_id = _extract_user(request)

    try:
        async with AsyncSessionLocal() as session:
            if user_id:
                q = (
                    select(ModuleResult)
                    .where(ModuleResult.user_id == user_id)
                    .order_by(desc(ModuleResult.created_at))
                    .limit(limit)
                )
            else:
                q = (
                    select(ModuleResult)
                    .order_by(desc(ModuleResult.created_at))
                    .limit(limit)
                )
            rows = await session.execute(q)
            items = rows.scalars().all()

            activity = []
            for item in items:
                activity.append({
                    "id": str(item.id),
                    "module": item.module,
                    "operation": item.operation,
                    "label": item.label,
                    "engine": item.engine,
                    "qubits": item.qubits,
                    "amplitude": item.amplitude,
                    "certainty": item.certainty,
                    "verified": item.verified,
                    "cert_id": item.cert_id,
                    "compute_ms": item.compute_ms,
                    "starred": item.starred,
                    "created_at": item.created_at.isoformat() if item.created_at else None,
                })

        return {"status": "ok", "count": len(activity), "activity": activity}

    except Exception as e:
        logger.error(f"Dashboard activity query failed: {e}", exc_info=True)
        return {"status": "error", "error": str(e), "activity": []}
