"""
A.B.S.O.L.U.T.E. API Gateway - FastAPI Application

Copied and refactored from: api_gateway.py
Purpose: Production-ready REST API for optimization services
Performance: <500ms response time, 100 req/sec

Author: Inventor Mironov Mykhailo Viktorovych
"""

# CRITICAL (2026-08-19, session 242 finding, left unfixed until now): configure
# the root logger BEFORE any other import. logging.basicConfig() is a no-op on
# every call after the first — several deep modules (core/ai_training_engine.py,
# core/molecular_screening_sentinel.py, core/o1_sentinel.py, and others) already
# call it themselves at import time, so whichever one happened to be imported
# first (an accident of import order, not a deliberate choice) silently won the
# race for the entire process. Live-confirmed the actual production symptom:
# `docker logs absolute-api` showed ONLY uvicorn's own request-access lines
# ("INFO:     <ip> - \"POST ... HTTP/1.1\" 200 OK") — every application-level
# logger.info()/warning()/error() call anywhere in api/ or core/ (e.g.
# core/ricci_flow.py's own "Starting Ricci flow"/"Ricci flow error at..."
# messages, which fired live during this session's testing) was invisible in
# production logs, not because logging calls were missing, but because no
# handler was ever attached to the root logger that scattered getLogger(__name__)
# calls propagate to. force=True guarantees this call wins even if a
# transitively-imported module already ran its own basicConfig() first.
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    force=True,
)

# CRITICAL: Load .env BEFORE importing anything under api./core./config. —
# api/db/database.py reads DB_PASSWORD etc. at MODULE IMPORT TIME to decide
# between PostgreSQL and the SQLite dev fallback. This used to run after
# those imports (see git history), which silently locked every process to
# SQLite even when a real .env with DB_PASSWORD was present — jwt_auth.py's
# _pg_connect() re-reads os.environ per-call so it worked, while every
# AsyncSessionLocal-based write (verify-phone, change-password, delete-
# account, /auth/2fa/*) silently landed in the disconnected SQLite file.
from dotenv import load_dotenv
load_dotenv()

from config.validate_env import validate_environment
from kernel import CoreProcessor
from core.amplitude_engine import AmplitudeEngine
from api.middleware.rate_limiter import rate_limiter  # FIX #8
from api.middleware.performance_monitor import (
    PerformanceMonitoringMiddleware,
    performance_metrics
)
from api.middleware.security_headers import SecurityHeadersMiddleware
from api.middleware.csrf_protection import csrf_protection_middleware
from api.middleware.license_checker import license_validator
from api.middleware.engine_pref import engine_preference_middleware
from api.websocket import ws_manager
from api.routes.prometheus_metrics import (
    prometheus_metrics_middleware,
    metrics_endpoint,
)
from api.db.database import (
    test_connection as test_db_connection,
    close_database,
)
from api.db.redis_cache import (
    initialize_redis,
    close_redis,
)
from api.routes import identity
from api.routes import federated as federated_routes
from api.routes import admin_ai_stats
from api.routes import knowledge_base as kb_routes
from api.routes import ai_train
from api.routes import ai_school, ai_collaborative
from api.routes import coalition
from api.routes import ai_pipeline, pharma_discovery, energy_grid, pharma_cascade
from api.routes import reproducibility as reproducibility_routes
from api.routes import sufficiency as sufficiency_routes
from api.routes import uit
from api.routes import ai_training, synergy, compliance, marketplace, credits
from api.routes import roi
from api.routes import license as license_routes
from api.routes import publication_pack as publication_pack_routes
from api.routes import auth, compute, subscriptions, admin, admin_contracts
from api.routes import pharma, government
from api.routes import kernel_route, demo
from api.routes import optimize, chemistry, benchmark, batch, blockchain
from api.routes import climate  # Climate Prediction & Optimization Module
from api.routes import math_tools
from api.routes import compute_history as history_routes
from api.routes import pharma_chem as pharma_chem_routes
from api.routes import pharma_chem_validate as pharma_chem_validate_routes
from api.routes import universal_cascade as universal_cascade_routes
from api.routes import genomics_pipeline as genomics_pipeline_routes
from api.routes import lab_assistant as lab_routes
from api.routes import organizations as organizations_routes
from api.routes import engine_settings as engine_settings_routes
from api.routes import preferences as preferences_routes
from api.routes import industrial_dashboard as industrial_routes
from api.routes import dashboard_stats as dashboard_routes
from api.routes import developer as developer_routes
from api.routes import aqoe_marketplace as aqoe_marketplace_routes
from api.routes import aqoe_certified as aqoe_certified_routes
from api.routes import holomisha_certify as holomisha_certify_routes
from api.routes import stripe_connect as stripe_connect_routes
from api.routes import pharma_library as pharma_library_routes
from api.routes import pharma_vqe_universal as pharma_vqe_universal_routes
from api.routes import synthesis as synthesis_routes
from api.routes import pharma_sdf as pharma_sdf_routes
from api.routes import pharma_prefilter as pharma_prefilter_routes
from api.routes import pharma_unified_pipeline as pharma_unified_pipeline_routes
from api.routes import security as security_routes
from api.routes import admin_ecosystem as admin_ecosystem_routes
from api.routes import module_config as module_config_routes
from api.routes import sovereign as sovereign_routes
from api.routes import crypto as crypto_routes
from api.routes import dialogue as dialogue_routes
from api.routes import architecture_monitor as architecture_monitor_routes
from api.routes import support as support_routes
# NEW: Hybrid Pipeline API
from api.routes import hybrid_pipeline as hybrid_pipeline_routes
from api.db.param_schema_loader import seed_parameter_schemas
from api.db.database import AsyncSessionLocal
from api.middleware.developer_key_auth import developer_key_middleware
from api.middleware.specnaz_guard import specnaz_guard
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, WebSocket, Request, Query
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import asyncio
import os
import time
import json
from typing import Optional
from contextlib import asynccontextmanager

try:
    from api.routes import telemetry as telemetry_routes
    _has_telemetry = True
except ImportError:
    _has_telemetry = False


# Application configuration
class APIConfig:
    """API Gateway configuration"""

    HOST: str = os.getenv("API_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("API_PORT", "8000"))
    RATE_LIMIT: str = os.getenv("API_RATE_LIMIT", "100/minute")
    MAX_BATCH_SIZE: int = int(os.getenv("API_MAX_BATCH", "1000000"))
    DEFAULT_QUBITS: int = int(os.getenv("API_DEFAULT_QUBITS", "1000"))


config = APIConfig()


# Global instances
engine: Optional[AmplitudeEngine] = None
kernel_processor: Optional[CoreProcessor] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager

    Initializes core engine and KERNEL on startup
    Cleans up resources on shutdown
    """
    global engine, kernel_processor

    # Startup: Initialize components
    print("\n" + "="*60)
    print("🚀 A.B.S.O.L.U.T.E. API Gateway Initializing...")
    print("="*60)

    # Validate environment variables before any service starts
    is_production = os.getenv("ABSOLUTE_ENV", "").lower() == "production"
    validate_environment(strict=is_production)

    # Initialize legacy engine (for backward compatibility)
    print("\n[1/2] Initializing AmplitudeEngine...")
    engine = AmplitudeEngine(
        qubit_count=config.DEFAULT_QUBITS,
        enable_simd=True
    )
    print(f"✅ Engine initialized: {config.DEFAULT_QUBITS} qubits")

    # Initialize KERNEL orchestration layer
    print("\n[2/2] Initializing KERNEL...")
    kernel_processor = CoreProcessor()
    await kernel_processor.initialize()
    app.state.kernel_processor = kernel_processor
    print("✅ KERNEL FULLY INITIALIZED")

    print("\n" + "="*60)
    print("✨ A.B.S.O.L.U.T.E. System READY")
    print("="*60 + "\n")

    # Initialize Redis cache (Phase 7.0)
    print("[3/3] Initializing Redis cache...")
    await initialize_redis()
    print("✅ Redis cache initialized")

    # Test PostgreSQL connection (Phase 7.0)
    print("\n[4/4] Testing PostgreSQL connection...")
    db_ok = await test_db_connection()
    if db_ok:
        print("✅ PostgreSQL connection successful")
    else:
        print("⚠️  PostgreSQL unavailable (using fallback)")

    # Seed parameter schema registry into DB
    if db_ok:
        print("\n[5/5] Seeding parameter schema registry...")
        try:
            async with AsyncSessionLocal() as _seed_session:
                inserted, skipped = await seed_parameter_schemas(_seed_session)
            print(
                f"✅ Parameter schemas: {inserted} inserted, {skipped} already present")
        except Exception as _e:
            print(f"⚠️  Parameter schema seed failed (non-fatal): {_e}")

    # Scheduled notifications (low-balance / subscription-expiry emails).
    # Guarded like _engine_shared.py's WASM pre-warm: create_app() is called
    # by hundreds of tests via TestClient — without this guard, every one of
    # them would spin up a real background scheduler with an immediate first
    # run (next_run_time=now) against the real DB.
    if os.environ.get("TEST_MODE", "").lower() != "true":
        try:
            from api.utils.notification_scheduler import start_scheduler
            start_scheduler()
        except Exception as _e:
            print(f"⚠️  Notification scheduler failed to start (non-fatal): {_e}")

        # K-328 (19.09.2026, audit/findings/K.md): daily warm-mirror export
        # (Postgres -> local SQLite) for the HA failover fallback -- same
        # guard as the notification scheduler above (hundreds of TestClient
        # instances must not each spin up a real background export).
        try:
            from api.db.failover import start_failover_export_scheduler
            start_failover_export_scheduler()
        except Exception as _e:
            print(f"⚠️  Failover export scheduler failed to start (non-fatal): {_e}")

        # K-113: the ADMET/DILI/hERG RandomForest models (core/ml_models/
        # *.joblib) were only ever loaded lazily on first request --
        # sentinel probes and real users alike paid a real, one-off
        # joblib.load cost (live-measured 3-4s) on whichever request
        # happened to be first. The models themselves already cache
        # correctly after that (double-checked-locking singleton, no bug
        # there) -- this just moves the one-time cost to startup, before
        # any real traffic arrives, instead of onto an unlucky user.
        # Guarded like the scheduler above: hundreds of tests construct a
        # fresh app via TestClient and don't need this ~4-8s load.
        try:
            import core.cns_penetration_predictor as _cns_predictor
            import core.dili_herg_predictor as _dili_herg_predictor
            import core.prediction_uncertainty  # noqa: F401 -- shares the two modules above, nothing extra to warm
            await asyncio.to_thread(_cns_predictor._load_models)
            await asyncio.to_thread(_dili_herg_predictor._load_models)
            print("✅ ADMET/DILI/hERG RandomForest models pre-warmed")
        except Exception as _e:
            print(f"⚠️  ADMET model pre-warm failed (non-fatal, lazy-loads on first request): {_e}")

        # K-119 follow-up: same lazy-singleton pattern (_load_attempted
        # guard, joblib.load), a different resource -- the target-
        # similarity reference-ligand dataset used by pharma.py's
        # ligand-based 2D Tanimoto screening. Smaller cold cost (~380ms
        # measured, a 143KB file, vs. the ADMET models' 3-4s) but the
        # same fix at negligible extra startup cost.
        try:
            import core.target_reference_screening as _target_ref
            await asyncio.to_thread(_target_ref._load)
            print("✅ Target-reference-ligand dataset pre-warmed")
        except Exception as _e:
            print(f"⚠️  Target-reference-ligand pre-warm failed (non-fatal, lazy-loads on first request): {_e}")

    yield

    # Shutdown: Cleanup
    print("\n" + "="*60)
    print("🛑 A.B.S.O.L.U.T.E. API Gateway Shutting down...")
    print("="*60)

    if os.environ.get("TEST_MODE", "").lower() != "true":
        try:
            from api.utils.notification_scheduler import shutdown_scheduler
            shutdown_scheduler()
        except Exception:
            pass

        try:
            from api.db.failover import shutdown_failover_export_scheduler
            shutdown_failover_export_scheduler()
        except Exception:
            pass

    # Get final KERNEL stats
    if kernel_processor:
        stats = kernel_processor.get_kernel_status()
        print("\n📊 Final KERNEL Statistics:")
        print(f"   Total Computations: "
              f"{stats['monitor']['total_computations']}")
        print(f"   Active Sessions: "
              f"{stats['session_manager']['active_sessions']}")
        print(f"   Error Rate: "
              f"{stats['monitor']['error_rate']:.2f}%")

    # Close Redis connection (Phase 7.0)
    print("\n🔌 Closing Redis connection...")
    await close_redis()

    # Close database connections (Phase 7.0)
    print("🔌 Closing database connections...")
    await close_database()

    engine = None
    kernel_processor = None
    app.state.kernel_processor = None

    print("\n✅ Shutdown complete\n")


def create_app() -> FastAPI:
    """
    Create and configure FastAPI application

    Returns:
        FastAPI: Configured application instance
    """
    app = FastAPI(
        title="A.B.S.O.L.U.T.E. API",
        description=(
            "RealityForge Ω-7 MAXIMA - "
            "O(1) Quantum Amplitude Amplification\n\n"
            "Analytical Binary System for Optimized "
            "Log-Scalar Unified Transcendental Execution"
        ),
        version="1.0.0",
        lifespan=lifespan
    )

    # CORS middleware
    # SECURITY FIX #4: Restrict to trusted domains only (was ["*"])
    # PRODUCTION: Must set ALLOWED_ORIGINS in .env file
    allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "")

    if not allowed_origins_env:
        # Check if running in development mode
        app_env = os.getenv("APP_ENV", "development")
        if app_env.lower() == "development":
            # Development defaults for easier local testing
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                "ALLOWED_ORIGINS not set — using development defaults. "
                "Set ALLOWED_ORIGINS in .env for production."
            )
            allowed_origins = [
                "http://localhost:3000",  # Next.js frontend
                "http://localhost:8000",  # API docs
                "http://127.0.0.1:3000",
                "http://127.0.0.1:8000"
            ]
        else:
            # Production: reject all origins if not configured
            import logging
            logger = logging.getLogger(__name__)
            logger.error(
                "ALLOWED_ORIGINS not set - CORS will reject all requests. "
                "Set ALLOWED_ORIGINS=https://your-domain.com in .env"
            )
            allowed_origins = []
    else:
        allowed_origins = allowed_origins_env.split(",")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,  # ✅ Only trusted domains
        allow_credentials=True,
        # PUT for engine-settings
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization",
                       "X-License-Key"],  # ✅ Restrict headers
    )

    # =========================================================================
    # Middleware Registration
    # =========================================================================
    # FastAPI executes middleware in REVERSE order of registration.
    #
    # Execution order (request flows top-to-bottom):
    #   1. limit_payload_size    (DoS protection)
    #   2. prometheus_metrics    (instrumentation)
    #   3. license_validator     (X-License-Key, sets request.state.license)
    #   4. engine_preference     (reads Redis/PG → sets _engine_override_cv)
    #   5. rate_limiter          (throttle by IP/tier, needs license tier)
    #   6. csrf_protection       (Origin/Bearer check)
    #   7. Endpoint handler
    # =========================================================================

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(PerformanceMonitoringMiddleware, slow_threshold_ms=1000)

    # ========================================================================
    # MIDDLEWARE STACK - SECURITY ORDER MATTERS!
    # ========================================================================
    # IMPORTANT: FastAPI middleware executes in REVERSE order of registration!
    # LAST registered = FIRST executed (outermost layer)
    #
    # Execution order (outer to inner):
    # 1. Prometheus Metrics (outermost)
    # 2. Developer API Key
    # 3. SpecnazGuard <-- FIRST LINE OF DEFENSE!
    # 4. License Validator
    # 5. Engine Preference
    # 6. Rate Limiter
    # 7. CSRF Protection
    # 8. Security Headers
    # 9. Performance Monitoring (innermost)
    # ========================================================================

    # MIDDLEWARE 7 (executes 3rd): SpecnazGuard — FIRST LINE OF DEFENSE
    # Non-blocking threat detection + holomisha coalition dispatch
    # CRITICAL: Must run BEFORE license_validator to catch attacks early!
    # Dispatches GUARDIAN_SITE (score >= 0.4) or SINGULARITY_GUARD (score >= 0.8)
    app.middleware("http")(specnaz_guard)

    # MIDDLEWARE 6 (executes 4th): License Validator
    # Must execute AFTER SpecnazGuard (security first!)
    # but BEFORE rate_limiter and CSRF (they read request.state.license)
    app.middleware("http")(license_validator)

    # MIDDLEWARE 5 (executes 5th): Engine Preference
    # Runs after license_validator (reads request.state.license)
    # and before rate_limiter (contextvar must be set before compute happens)
    app.middleware("http")(engine_preference_middleware)

    # MIDDLEWARE 4 (executes 6th): Rate Limiter
    # Non-blocking, per-IP token bucket with Redis persistence
    app.middleware("http")(rate_limiter)

    # MIDDLEWARE 3 (executes 7th): CSRF Protection
    app.middleware("http")(csrf_protection_middleware)

    # Developer API key auth — runs early, injects state for /developer/sandbox/*
    app.middleware("http")(developer_key_middleware)

    app.middleware("http")(prometheus_metrics_middleware)

    # Payload size limit middleware (DoS protection)
    MAX_PAYLOAD_SIZE = 10_000_000  # 10MB

    # K-288 (15.09.2026, audit/findings/K.md K-281/K-288): this blanket
    # 10MB cap silently made api/routes/pharma_prefilter.py's own
    # documented _MAX_UPLOAD_BYTES=500MB check dead code for any upload
    # between 10MB and 500MB -- the route's own check never got a chance
    # to run, since this middleware (which runs first) already rejected
    # the request with a 413. Found live 14.09.2026 building a ~51MB test
    # CSV for K-281's Precognition work. Fixed with a real, narrow,
    # documented per-path exception (not a blanket raise of the global
    # limit, which would reopen the DoS concern this middleware exists
    # for) -- only the one route that has its own real, already-enforced
    # larger limit gets a larger ceiling here; every other route keeps
    # the original 10MB protection unchanged.
    _PATH_PAYLOAD_LIMITS = {
        "/api/v1/pharma/prefilter/upload": 500 * 1024 * 1024,  # matches pharma_prefilter.py::_MAX_UPLOAD_BYTES
        # K-294 (15.09.2026): unified pipeline's upload reuses the same
        # _parse_prefilter_csv/_MAX_UPLOAD_BYTES as pharma_prefilter.py --
        # same reasoning, same limit.
        "/api/v1/pharma/discovery/unified/upload": 500 * 1024 * 1024,
    }

    @app.middleware("http")
    async def limit_payload_size(
        request: Request,
        call_next
    ):
        """Reject requests with payload > 10MB (or a documented per-path
        override) to prevent DoS."""
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                size = int(content_length)
            except (ValueError, TypeError):
                # Malformed content-length — let it through; the
                # body parser will reject it if the body is huge.
                size = 0
            limit = _PATH_PAYLOAD_LIMITS.get(request.url.path, MAX_PAYLOAD_SIZE)
            if size > limit:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": "Payload too large",
                        "message": (
                            f"Request payload exceeds maximum size ({round(limit / 1_048_576)} MB)."
                        )
                    }
                )
        return await call_next(request)

    # ISS-091 (10.11.2026): a request body carrying a non-finite float
    # literal -- JSON permits none of NaN/Infinity/-Infinity, but Python's
    # json.loads accepts all three, so Starlette parses them happily --
    # produced a 500 instead of a 422 on EVERY endpoint that validates its
    # input. FastAPI's RequestValidationError echoes the offending value back
    # in each error's "input" (and the raised ValueError in "ctx"), and the
    # strict JSON encoder then refuses to serialise the error response
    # itself: "Out of range float values are not JSON compliant". The failure
    # is in rendering the 422, so it happens after the route and after every
    # validator -- no amount of per-field checking in a route module can
    # prevent it. Measured before this handler existed: POST /api/v1/optimize
    # with {"targets": [NaN]} -> 500, POST /api/v1/sufficiency/screen with
    # {"matrix": [[NaN]]} -> 500 (Infinity likewise), while the same bodies
    # with finite values but a wrong shape correctly gave 422.
    # Guard: tests/unit/test_non_finite_body_returns_422.py
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        """Render a 422 whose body is always JSON-serialisable."""
        def _safe(value, depth: int = 0):
            # Replaces anything the strict JSON encoder would reject with a
            # readable string, so the client still learns which value was
            # rejected and why, rather than receiving an opaque 500.
            if depth > 6:
                return "<nested>"
            if isinstance(value, float):
                if value != value:
                    return "NaN"
                if value == float("inf"):
                    return "Infinity"
                if value == float("-inf"):
                    return "-Infinity"
                return value
            if isinstance(value, (str, int, bool)) or value is None:
                return value
            if isinstance(value, dict):
                return {str(k): _safe(v, depth + 1) for k, v in value.items()}
            if isinstance(value, (list, tuple, set)):
                return [_safe(v, depth + 1) for v in value]
            return str(value)

        return JSONResponse(status_code=422,
                            content={"detail": _safe(exc.errors())})

    # Global exception handler - catches ALL unhandled exceptions
    # and logs them with full traceback instead of returning generic 500
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """Log unhandled exceptions with full traceback."""
        import logging as _log
        _logger = _log.getLogger(__name__)
        _logger.error(
            "UNHANDLED EXCEPTION %s %s: %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
            exc,
            exc_info=True,
        )
        from fastapi.responses import JSONResponse as _JR
        return _JR(
            status_code=500,
            content={
                "detail": "Internal server error",
            },
        )

    # Register routes
    app.include_router(
        optimize.router, prefix="/api/v1", tags=["optimization"]
    )
    app.include_router(
        chemistry.router, prefix="/api/v1", tags=["chemistry"]
    )
    app.include_router(
        benchmark.router, prefix="/api/v1", tags=["benchmark"]
    )
    app.include_router(
        batch.router, prefix="/api/v1", tags=["batch"]
    )
    if blockchain is not None:
        app.include_router(
            blockchain.router, prefix="/api/v1/blockchain", tags=["blockchain"]
        )
    app.include_router(
        kernel_route.router, prefix="/api/v1", tags=["kernel"]
    )
    app.include_router(
        demo.router, prefix="/api/v1", tags=["demo"]
    )
    app.include_router(
        climate.router, prefix="/api/v1", tags=["climate"]
    )
    app.include_router(
        pharma.router, prefix="/api/v1", tags=["pharma"]
    )
    app.include_router(
        government.router, prefix="/api/v1", tags=["government"]
    )
    app.include_router(
        auth.router, prefix="/api/v1", tags=["auth"]
    )
    app.include_router(
        compute.router, prefix="/api/v1", tags=["compute"]
    )
    app.include_router(
        subscriptions.router, prefix="/api/v1", tags=["billing"]
    )
    app.include_router(
        admin.router, prefix="/api/v1", tags=["admin"]
    )
    app.include_router(
        admin_contracts.router, prefix="/api/v1", tags=["admin", "contracts"]
    )
    app.include_router(
        license_routes.router, prefix="/api/v1", tags=["license"]
    )
    app.include_router(
        publication_pack_routes.router, prefix="/api/v1/publish", tags=["Publication Pack"]
    )
    app.include_router(
        roi.router, tags=["ROI Calculator"]
    )
    app.include_router(
        ai_training.router, prefix="/api/v1", tags=["ai_training"]
    )
    app.include_router(
        synergy.router, prefix="/api/v1", tags=["synergy"]
    )
    app.include_router(
        compliance.router, prefix="/api/v1", tags=["compliance"]
    )
    app.include_router(
        marketplace.router, prefix="/api/v1", tags=["marketplace"]
    )
    app.include_router(
        credits.router, prefix="/api/v1", tags=["credits"]
    )
    app.include_router(
        ai_pipeline.router, prefix="/api/v1", tags=["ai_pipeline"]
    )
    app.include_router(
        pharma_discovery.router, prefix="/api/v1", tags=["pharma_discovery"]
    )
    app.include_router(
        reproducibility_routes.router, prefix="/api/v1", tags=["reproducibility"]
    )
    app.include_router(
        sufficiency_routes.router, prefix="/api/v1", tags=["sufficiency"]
    )
    app.include_router(
        pharma_cascade.router, prefix="/api/v1", tags=["pharma_cascade"]
    )
    app.include_router(
        energy_grid.router, prefix="/api/v1", tags=["energy_grid"]
    )
    app.include_router(
        uit.router, prefix="/api/v1", tags=["uit"]
    )
    app.include_router(
        coalition.router, prefix="/api/v1", tags=["coalition"]
    )
    if _has_telemetry:
        app.include_router(
            telemetry_routes.router, prefix="/api/v1", tags=["SDK Telemetry"]
        )
    app.include_router(
        ai_train.router, prefix="/api/v1", tags=["ai_train_o1"]
    )
    app.include_router(
        ai_school.router, prefix="/api/v1", tags=["ai_school"]
    )
    app.include_router(
        ai_collaborative.router, prefix="/api/v1", tags=["ai_collaborative"]
    )
    # NEW: Hybrid Pipeline API (Silicon Monolith + Method A SGD)
    app.include_router(
        hybrid_pipeline_routes.router, prefix="/api/v1", tags=["hybrid_pipeline"]
    )
    app.include_router(
        kb_routes.router, prefix="/api/v1", tags=["knowledge_base"]
    )
    app.include_router(
        admin_ai_stats.router, prefix="/api/v1", tags=["admin_ai_stats"]
    )
    app.include_router(
        identity.router, prefix="/api/v1", tags=["identity"]
    )
    app.include_router(
        federated_routes.router, prefix="/api/v1", tags=["federated_aqpu"]
    )
    app.include_router(
        math_tools.router, prefix="/api/v1", tags=["math_tools"]
    )
    app.include_router(
        history_routes.router, prefix="/api/v1/history", tags=["history"]
    )
    app.include_router(
        pharma_chem_routes.router, prefix="/api/v1", tags=["pharma_chem"]
    )
    app.include_router(
        pharma_chem_validate_routes.router, prefix="/api/v1", tags=["pharma_chem_validate"]
    )
    app.include_router(
        universal_cascade_routes.router, prefix="/api/v1", tags=["universal_cascade"]
    )
    app.include_router(
        genomics_pipeline_routes.router, prefix="/api/v1", tags=["genomics_pipeline"]
    )
    app.include_router(
        lab_routes.router, prefix="/api/v1", tags=["lab_assistant"]
    )
    app.include_router(
        organizations_routes.router, prefix="/api/v1", tags=["organizations"]
    )
    app.include_router(
        engine_settings_routes.router, prefix="/api/v1", tags=["engine_settings"]
    )
    app.include_router(
        preferences_routes.router, prefix="/api/v1", tags=["preferences"]
    )
    app.include_router(
        industrial_routes.router, prefix="/api/v1", tags=["industrial_dashboard"]
    )
    app.include_router(
        dashboard_routes.router, prefix="/api/v1", tags=["dashboard"]
    )
    app.include_router(
        pharma_library_routes.router, prefix="/api/v1", tags=["pharma_library"]
    )
    app.include_router(
        pharma_vqe_universal_routes.router, prefix="/api/v1", tags=["pharma_vqe_universal"]
    )
    app.include_router(
        synthesis_routes.router, prefix="/api/v1", tags=["synthesis"]
    )
    app.include_router(
        pharma_sdf_routes.router, prefix="/api/v1", tags=["pharma-sdf"]
    )
    app.include_router(
        pharma_prefilter_routes.router, prefix="/api/v1", tags=["pharma-prefilter"]
    )
    app.include_router(
        pharma_unified_pipeline_routes.router, prefix="/api/v1", tags=["pharma-unified-pipeline"]
    )
    app.include_router(
        security_routes.router, prefix="/api/v1", tags=["security_audit"]
    )
    app.include_router(
        developer_routes.router, prefix="/api/v1", tags=["developer_platform"]
    )
    app.include_router(
        aqoe_marketplace_routes.router, prefix="/api/v1", tags=["aqoe_marketplace"]
    )
    app.include_router(
        aqoe_certified_routes.router, prefix="/api/v1", tags=["aqoe_certified"]
    )
    app.include_router(
        holomisha_certify_routes.router, prefix="/api/v1", tags=["holomisha_certify"]
    )
    app.include_router(
        stripe_connect_routes.router, prefix="/api/v1", tags=["stripe_connect"]
    )
    app.include_router(
        admin_ecosystem_routes.router, prefix="/api/v1", tags=["admin_ecosystem"]
    )
    app.include_router(
        module_config_routes.router,
        prefix="/api/v1/module-config",
        tags=["module_config"],
    )
    app.include_router(
        sovereign_routes.router, prefix="/api/v1", tags=["sovereign"]
    )
    app.include_router(
        crypto_routes.router, prefix="/api/v1/crypto", tags=["crypto"]
    )
    app.include_router(
        dialogue_routes.router, prefix="/api/v1", tags=["dialogue"]
    )
    app.include_router(
        architecture_monitor_routes.router, prefix="/api/v1",
        tags=["architecture-monitor"],
    )
    app.include_router(
        support_routes.router, prefix="/api/v1", tags=["support"],
    )

    # Prometheus metrics endpoint
    @app.get("/metrics")
    async def prometheus_metrics():
        """Prometheus metrics endpoint for monitoring."""
        return await metrics_endpoint()

    # Health endpoint
    @app.get("/health")
    async def health_check():
        """
        Health check endpoint with KERNEL and Redis status.

        Returns explicit JSONResponse to ensure complete serialization
        through middleware stack (avoids BaseHTTPMiddleware streaming issues).
        """
        # AQOE System Identity (Step 4 Roadmap)
        from config.constants import (
            AQOE_VERSION, AQOE_FORMULA, AQOE_COMPLEXITY,
            AQOE_PEAK_OPS, AQPU_ISA_VERSION, ENGINE_VERSIONS
        )

        health_data = {
            "status": "healthy",
            "system": "AQOE",  # Analytical Quantum Oracle Emulator
            "aqoe_version": AQOE_VERSION,
            "formula": AQOE_FORMULA,
            "complexity": AQOE_COMPLEXITY,
            "peak_ops_per_sec": AQOE_PEAK_OPS,
            "aqpu_isa_version": AQPU_ISA_VERSION,
            "engine_versions": ENGINE_VERSIONS,
            "version": "1.0.0",
            "engine": "initialized" if engine else "not_initialized",
            "kernel": "initialized" if kernel_processor else "not_initialized",
            "websocket_connections": ws_manager.get_active_connections(),
            "timestamp": time.time()
        }

        # Check Redis status with defense-in-depth error handling
        try:
            from core.redis_cache import get_cache
            cache = get_cache()

            # Use existing health_check() method (handles sync/async correctly)
            redis_health = cache.health_check()

            health_data["redis"] = {
                "status": redis_health["status"],
                "mode": redis_health["mode"],
                "fallback_enabled": cache._fallback_enabled
            }

            # Add Redis-specific metrics when healthy
            if redis_health["status"] == "healthy":
                health_data["redis"]["connected_clients"] = redis_health["connected_clients"]
                health_data["redis"]["used_memory"] = redis_health["used_memory_human"]
                health_data["redis"]["total_keys"] = redis_health["total_keys"]

        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Redis health check failed: {e}", exc_info=True)
            health_data["redis"] = {
                "status": "error",
                "error": str(e)
            }

        # Add KERNEL stats if available
        if kernel_processor:
            try:
                kernel_status = kernel_processor.get_kernel_status()
                health_data["kernel_stats"] = {
                    "total_computations": (
                        kernel_status['monitor']['total_computations']
                    ),
                }
            except Exception as e:
                health_data["kernel_stats"] = {"error": str(e)}

        # Cross-Engine Consensus (Paper #16, MIS I8) — verifies THIS specific
        # server's Rust/WASM/Python engines agree bit-for-bit (<1e-12) on the
        # same inputs. Exists precisely for fleet deployment: different
        # machines can have different engine availability (a compiled Rust
        # .pyd is platform/arch-specific) or subtle numerical divergence
        # (float32 vs float64, differing branch choices), and neither would
        # be visible from a single-engine health check. ~70ms with all 3
        # engines present — cheap enough for this admin-only, low-frequency
        # endpoint. Never blocks health: a probe failure is reported, not raised.
        try:
            from core.cross_engine_consensus import probe_cross_engine_consensus
            consensus = probe_cross_engine_consensus()
            health_data["cross_engine_consensus"] = {
                "passed": consensus.passed,
                "engines_available": consensus.engines_available,
                "max_divergence": consensus.max_divergence,
                "n_tested": consensus.n_tested,
                "fingerprint": consensus.fingerprint[:16],
            }
        except Exception as e:
            health_data["cross_engine_consensus"] = {"error": str(e)}

        # Mathematical Invariant Sentinel (MIS, core/math_invariant_sentinel.py)
        # — found orphaned 2026-08-01 alongside 7 other tested-but-unwired
        # sentinels (o1/temperature_convention/poincare_metric/shor_period/
        # substrate_independence/amplitude_crypto/two_stage_amplitude_crypto).
        # Verifies 7 core amplitude-engine invariants (unitarity, mantissa
        # horizon, gradient symmetry/bound, regime boundaries, formula
        # identity, amplitude range) on THIS process — same fleet-deployment
        # rationale as Cross-Engine Consensus above, and ~200x cheaper
        # (<1ms measured) since it probes one engine analytically rather than
        # comparing three. Never blocks health: a probe failure is reported,
        # not raised. The other 7 orphaned sentinels are a separate, larger
        # decision (which ones belong here vs a lower-frequency endpoint) —
        # not wired in this pass.
        try:
            from core.math_invariant_sentinel import compute_fingerprint
            mis = compute_fingerprint()
            health_data["math_invariant_sentinel"] = {
                "all_passed": mis.all_passed,
                "fingerprint": mis.fingerprint[:16],
                "n_probes": len(mis.probes),
            }
        except Exception as e:
            health_data["math_invariant_sentinel"] = {"error": str(e)}

        return JSONResponse(content=health_data)

    # AQOE System Info Endpoint (Step 4 Roadmap)
    @app.get("/aqoe/info")
    async def aqoe_info():
        """
        AQOE System Information Endpoint.

        Returns complete system identity, architecture, and performance metrics.
        Added: May 2026 (Roadmap Step 4)
        """
        from config.constants import (
            AQOE_VERSION, AQOE_FORMULA, AQOE_COMPLEXITY,
            AQOE_PEAK_OPS, AQOE_MATH_CORE,
            AQPU_ISA_VERSION, AQPU_INSTRUCTIONS, AQPU_CYCLE_COUNTS,
            ENGINE_VERSIONS, ENGINE_PERFORMANCE, ACCURACY_TIERS
        )

        return JSONResponse(content={
            "system": "AQOE",
            "full_name": "Analytical Quantum Oracle Emulator",
            "version": AQOE_VERSION,
            "formula": AQOE_FORMULA,
            "complexity": AQOE_COMPLEXITY,
            "peak_ops_per_sec": AQOE_PEAK_OPS,
            "math_core": AQOE_MATH_CORE,
            "aqpu_isa": {
                "version": AQPU_ISA_VERSION,
                "instructions": AQPU_INSTRUCTIONS,
                "cycle_counts": AQPU_CYCLE_COUNTS,
            },
            "engines": {
                "versions": ENGINE_VERSIONS,
                "performance": ENGINE_PERFORMANCE,
                "accuracy_tiers": ACCURACY_TIERS,
            },
            "architecture": {
                "tiers": 4,
                # 2026-08-19 fix: previously "L1_Rust_Native"/"L2_WASM_SIMD128"/
                # "L3_BigDecimal"/"L0_Python_Fallback" -- didn't match
                # kernel/types.py::EngineType's real canonical values,
                # flagged in a 2026-07-16 audit (13.04-20.04/Виявлені
                # неточності.txt). Aligned to the actual routing enum;
                # Python fallback is a separate backup path, not one of
                # the 4 production tiers, so it's noted rather than listed.
                "tier_labels": [
                    "rust_native", "asymptotic_crossover",
                    "wasm_log_tensor", "wasm_unlimited_sovereign",
                ],
                "fallback": "python (Decimal, backup for all 4 tiers, not a separate tier)",
                "routing": "Poincaré Disk Metric R(N) = tanh(log₂(N+1)/10)",
            },
            "mathematical_foundation": {
                "grover_formula": "P = cos²(2εθ)",
                "epsilon": "ε = k - round(π/(4θ) - 0.5)",
                "theta": "θ = arcsin(1/√(2^N))",
                "horner_polynomials": "8/9-term FMA for x86_64",
                "range_reduction": "Quadrant-based reconstruction",
            },
        })

    # Performance metrics endpoint (JSON format for dashboards)
    @app.get("/metrics/performance")
    async def performance_metrics_endpoint():
        """
        Performance metrics endpoint for monitoring dashboards.

        Returns JSON format (distinct from Prometheus /metrics).

        Returns:
        - Request counts per endpoint
        - Error rates
        - Response time statistics (avg, min, max, p95)
        """
        return {
            "timestamp": time.time(),
            "metrics": performance_metrics.get_metrics()
        }

    # WebSocket endpoint with authentication
    @app.websocket("/ws/stream")
    async def websocket_endpoint(
        websocket: WebSocket,
        client_id: str = Query(...),
        token: Optional[str] = Query(None),
        license_key: Optional[str] = Query(None)
    ):
        """
        WebSocket endpoint for real-time streaming

        SECURITY: Requires authentication token AND license key (MANDATORY)

        Authentication methods (both supported):
        1. Authorization header / X-License-Key header (preferred, more secure)
        2. Query parameter (backward compatible)

        Example:
        - Header: ws.connect with Authorization: Bearer <token>, X-License-Key: <key>
        - Query: /ws/stream?client_id=xxx&token=yyy&license_key=zzz

        CRITICAL FIX: No unauthenticated connections allowed
        All WebSocket connections MUST provide valid JWT token

        2026-08-25 (K-116): this endpoint never actually read a license
        key from the incoming request at all -- neither header nor query
        param existed on the signature -- yet `ws_manager.connect()`
        (api/websocket.py::_validate_client_authenticated) unconditionally
        requires one outside TEST_MODE. Every real client, not just a
        malformed one, was rejected with 403 "Connection attempt without
        license key" before ever reaching the app's echo loop -- live-
        confirmed via docker logs against a real JWT-authenticated
        request. Added the missing `license_key` query param + header
        fallback, mirroring the existing JWT token pattern.
        """
        if not license_key:
            license_key = websocket.headers.get("x-license-key")
        # SECURITY: Validate Origin header to prevent CSRF
        origin = websocket.headers.get("origin")
        if origin:
            allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "")
            if allowed_origins_env:
                allowed_origins = allowed_origins_env.split(",")
                if origin not in allowed_origins:
                    await websocket.close(
                        code=4003,
                        reason=f"Origin {origin} not allowed"
                    )
                    return

        # MANDATORY: Validate authentication token
        # Support both Authorization header and query parameter
        if not token:
            # Try to get token from Authorization header
            auth_header = websocket.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header[7:]  # Remove "Bearer " prefix

        if not token:
            # Reject connection - no token provided
            await websocket.close(
                code=4003,
                reason="Authentication token required"
            )
            return

        try:
            # HIGH-004 FIX: Use shared auth manager singleton instead of creating new instance
            # Previously: auth = JWTAuthManager() created new instance per connection
            from api.middleware.jwt_auth import get_auth_manager
            auth = get_auth_manager()
            auth.verify_token(token)
        except Exception as e:
            # HIGH-006 FIX: Sanitize error - don't expose internals
            logger.error(f"WebSocket auth failed: {e}", exc_info=True)
            await websocket.close(
                code=4001,
                reason="Invalid authentication token"
            )
            return

        # Validate client_id format (UUID or alphanumeric)
        import re
        if not re.match(r'^[a-zA-Z0-9_-]+$', client_id):
            await websocket.close(
                code=4002,
                reason="Invalid client_id format"
            )
            return

        await ws_manager.connect(websocket, client_id, jwt_token=token, license_key=license_key)
        try:
            while True:
                # Keep connection alive, wait for messages
                data = await websocket.receive_text()
                # Echo back for now (can be extended)
                await ws_manager.send_message(
                    client_id,
                    {"type": "echo", "message": data}
                )
        except Exception:
            ws_manager.disconnect(client_id)

    # Root endpoint
    @app.get("/")
    async def root():
        """Root endpoint with API information"""
        return {
            "name": "A.B.S.O.L.U.T.E. API",
            "version": "1.0.0",
            "documentation": "/docs",
            "health": "/health"
        }

    return app


# Create app instance for uvicorn
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api.gateway:app",
        host=config.HOST,
        port=config.PORT,
        reload=True,
        log_level="info"
    )
