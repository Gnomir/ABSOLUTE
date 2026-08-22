"""
A.B.S.O.L.U.T.E. SDK v4.0.0 — Main client
"""

from __future__ import annotations

from typing import Any

from ._http import AsyncTransport, SyncTransport
from .math_tools import MathModule
from .models import AmplitudeResult, BenchmarkResult, HealthResult, SynergyResult
from .modules import (
    ChemistryModule,
    ClimateModule,
    CoalitionModule,
    ComplianceModule,
    CreditsModule,
    CryptographyModule,
    DefenseModule,
    EnergyModule,
    FinanceModule,
    GovernmentModule,
    LabModule,
    LogisticsModule,
    MilitaryModule,
    ModuleConfigModule,
    PharmaModule,
    SecurityModule,
    SovereignModule,
    UITModule,
)


class AbsoluteClient:
    """
    Synchronous A.B.S.O.L.U.T.E. API client v3.0.0.

    Supports both license key and developer API key authentication.

    Usage::

        # License key (production tiers)
        client = AbsoluteClient(
            api_url="http://localhost:8000",
            license_key="ABS-PRO-2026-XXXXXXXX",
        )

        # Developer API key (Open AQOE Platform)
        client = AbsoluteClient(
            api_url="http://localhost:8000",
            developer_key="aqoe_live_abcdef1234567890abcdef1234567890",
        )

        # Core compute
        result = client.compute(qubits=1_000)
        print(result.probability, result.engine)

        # Industry modules
        route      = client.logistics.optimize_route(nodes=500)
        portfolio  = client.finance.optimize_portfolio(assets=200)
        budget     = client.government.optimize_budget(departments=50, total_budget=1e9)
        prediction = client.climate.predict(region="gulf_stream", horizon_hours=72)
        defense    = client.defense.stanag(systems=[...])

        # Pharma v3.0 — 6 submodules
        screen     = client.pharma.screen_compounds(
            compounds=[
                {"id": "Ibuprofen", "molecular_weight": 206.3, "logp": 3.97,
                 "hbd": 1, "hba": 2, "rotatable_bonds": 4}
            ],
            target_protein="COX-2",
            binding_threshold_kcal=-8.0,
            include_pains=True,
            reference_compound={"name": "Celecoxib", "ic50_nm": 40.0, "binding_energy_kcal": -10.5}
        )
        admet      = client.pharma.admet(compounds=[...])
        physchem   = client.pharma.physchem(compounds=[...], ph_target=7.4)
        fold       = client.pharma.fold_protein(sequence="MKTLLILAVLQGSQASATEK")
        vqe        = client.pharma.vqe(molecule="H2O", basis_set="sto-3g")
        export     = client.pharma.export(hits=screen.hits, format="csv", filename="hits")
        export.save_to_file("hits.csv")

        # Finance v3.0 — Monte Carlo VaR
        var_result = client.finance.var(positions=[...], portfolio_value=1_000_000)

        # Government v4.0 — COFOG/DEA/EGDI KPI + EU Dir.2014/24
        kpi        = client.government.kpi_dashboard(agencies=[...])
        proc       = client.government.procurement(tenders=[...])

        # Defense v3.0 — STANAG 4586 / ISR / EW
        stanag     = client.defense.stanag(systems=[...])
        isr        = client.defense.isr_fusion(sensors=[...])
        ew         = client.defense.ew_analysis(emitters=[...])

        # Security audit — holomisha 7-agent Digital Specnaz
        audit      = client.security.audit()

        # P0+P1+P2 Mathematical tools
        regime     = client.math.poincare.get_regime(qubits=2048)
        smoothed   = client.math.ricci.smooth_landscape([20, 20])
        gradient   = client.math.riemann.compute_gradient(epsilon=0.0, theta=0.5)

        # Quantum Credits
        packages   = client.credits.packages()
        balance    = client.credits.balance()

        # Synergy pipeline O(1)→O(√N)→EU AI Act
        cert       = client.synergy(qubits=1024)
    """

    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        license_key: str = "",
        developer_key: str = "",
        timeout: int = 30,
    ) -> None:
        """
        Create a new client.

        Args:
            api_url: Base URL of the A.B.S.O.L.U.T.E. API server.
            license_key: Your ``X-License-Key`` value (production tiers).
            developer_key: Your ``aqoe_live_*`` or ``aqoe_test_*`` API key
                           (Open AQOE Developer Platform). Takes precedence over
                           license_key when both are provided.
            timeout: HTTP request timeout in seconds (default: 30).
        """
        self._transport = SyncTransport(
            api_url, license_key, timeout, developer_key=developer_key
        )

        # Core industry modules
        self.logistics = LogisticsModule(self._transport)
        self.finance = FinanceModule(self._transport)
        self.pharma = PharmaModule(self._transport)
        self.government = GovernmentModule(self._transport)
        self.defense = DefenseModule(self._transport)
        self.climate = ClimateModule(self._transport)

        # Extended industry modules (v2.0+)
        self.chemistry = ChemistryModule(self._transport)
        self.uit = UITModule(self._transport)
        self.military = MilitaryModule(self._transport)
        self.energy = EnergyModule(self._transport)
        self.sovereign = SovereignModule(self._transport)
        self.coalition = CoalitionModule(self._transport)

        # Platform services (v3.0 / v4.0)
        self.security = SecurityModule(self._transport)
        self.lab = LabModule(self._transport)
        self.credits = CreditsModule(self._transport)
        self.module_config = ModuleConfigModule(self._transport)

        # P0+P1+P2 Mathematical tools
        self.math = MathModule(self._transport)

        # Post-quantum cryptography (NIST FIPS 203/204/205, PUF, key exchange)
        self.cryptography = CryptographyModule(self._transport)

        # EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit (Etap 1-6)
        self.compliance = ComplianceModule(self._transport)

    # ─── Core compute ─────────────────────────────────────────────────────────

    def compute(
        self,
        qubits: int,
        targets: list[float] | None = None,
        performance_priority: str = "balanced",
    ) -> AmplitudeResult:
        """
        Compute quantum amplitude amplification for *qubits* search space.

        Engine is selected automatically:
        - ≤ 1,023 qubits → Rust Native (197.8M ops/sec avg, 363.6M peak)
        - 1,024 … 5B   → WASM Log-Scalar (IEEE-754 bypass)
        - > 5B          → WASM Unlimited Sovereign

        Args:
            qubits: Hilbert space size (number of qubits / search states).
            targets: Target amplitudes (default: ``[1.0]``).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`AmplitudeResult`

        Raises:
            :class:`LicenseError`: Tier quota exceeded.
            :class:`RateLimitError`: Too many requests.
            :class:`ConnectionError`: Server unreachable.
        """
        payload: dict[str, Any] = {
            "qubits": qubits,
            "targets": targets or [1.0],
            "performance_priority": performance_priority,
        }
        data = self._transport.post("/api/v1/optimize/compute", payload)
        return AmplitudeResult.from_dict(data)

    def batch_compute(
        self,
        items: list[dict[str, Any]],
    ) -> list[AmplitudeResult]:
        """
        Batch compute multiple amplitude requests in a single API call.

        Args:
            items: List of dicts, each with ``qubits`` and optional
                   ``targets`` / ``performance_priority`` keys.

        Returns:
            List of :class:`AmplitudeResult` in the same order.
        """
        data = self._transport.post("/api/v1/batch/compute", {"items": items})
        return [AmplitudeResult.from_dict(r) for r in data.get("results", [])]

    def dialogue_message(self, tokens: list[int]) -> "DialogueMessageResult":
        from .models import DialogueMessageResult
        payload = {"tokens": tokens}
        data = self._transport.post("/api/v1/dialogue/message", payload)
        return DialogueMessageResult.from_dict(data)

    def dialogue_reply(self, max_new_tokens: int = 50) -> "DialogueReplyResult":
        from .models import DialogueReplyResult
        payload = {"max_new_tokens": max_new_tokens}
        data = self._transport.post("/api/v1/dialogue/reply", payload)
        return DialogueReplyResult.from_dict(data)

    def synergy(
        self,
        qubits: int,
        targets: list[float] | None = None,
        performance_priority: str = "accuracy",
    ) -> SynergyResult:
        """
        Run the full O(1)→O(√N)→EU AI Act certified pipeline.

        Calls A.B.S.O.L.U.T.E. amplitude amplification (O(1)), then verifies
        through holomisha Ψ (O(√N), Decimal(50) certainty), and issues an
        EU AI Act Article 9 certificate with SHA-256 immutable hash.

        Args:
            qubits: Hilbert space size.
            targets: Target amplitudes (default: ``[1.0]``).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`SynergyResult` with ``verified``, ``certainty``, ``certificate_id``.
        """
        payload: dict[str, Any] = {
            "qubits": qubits,
            "targets": targets or [1.0],
            "performance_priority": performance_priority,
        }
        data = self._transport.post(
            "/api/v1/synergy/verify-architecture", payload)
        return SynergyResult.from_dict(data)

    # ─── Diagnostics ──────────────────────────────────────────────────────────

    def health(self) -> HealthResult:
        """
        Check API server health.

        Returns:
            :class:`HealthResult`
        """
        data = self._transport.get("/health")
        return HealthResult.from_dict(data)

    def benchmark(
        self,
        iterations: int = 3,
        qubit_sizes: list[int] | None = None,
    ) -> list[BenchmarkResult]:
        """
        Run three-engine benchmark and return per-engine results.

        Args:
            iterations: Warm-up + measurement iterations per engine.
            qubit_sizes: Qubit counts to benchmark (default: [100, 1024, 10_000_000]).

        Returns:
            List of :class:`BenchmarkResult`.
        """
        payload: dict[str, Any] = {
            "iterations": iterations,
            "qubit_sizes": qubit_sizes or [100, 1_024, 10_000_000],
        }
        data = self._transport.post("/api/v1/benchmark", payload)
        return [BenchmarkResult.from_dict(b) for b in data.get("benchmarks", [])]

    def metrics(self) -> dict[str, Any]:
        """Return raw Prometheus-style metrics dict."""
        return self._transport.get("/metrics")

    # ─── Context manager ──────────────────────────────────────────────────────

    def __enter__(self) -> "AbsoluteClient":
        return self

    def __exit__(self, *_: Any) -> None:
        pass  # urllib needs no cleanup

    def __repr__(self) -> str:
        return f"AbsoluteClient(api_url={self._transport.base_url!r})"


class AsyncAbsoluteClient:
    """
    Async version of :class:`AbsoluteClient` (v3.0.0).

    Requires ``aiohttp`` for best performance (falls back to thread pool)::

        async with AsyncAbsoluteClient(license_key="...", developer_key="...") as client:
            result = await client.compute(qubits=1_000_000)
            cert   = await client.synergy(qubits=1_000)

    Install aiohttp for optimal async performance:
        pip install absolute-sdk[async]
    """

    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        license_key: str = "",
        developer_key: str = "",
        timeout: int = 30,
    ) -> None:
        self._transport = AsyncTransport(
            api_url, license_key, timeout, developer_key=developer_key
        )

    async def compute(
        self,
        qubits: int,
        targets: list[float] | None = None,
        performance_priority: str = "balanced",
    ) -> AmplitudeResult:
        payload: dict[str, Any] = {
            "qubits": qubits,
            "targets": targets or [1.0],
            "performance_priority": performance_priority,
        }
        data = await self._transport.post("/api/v1/optimize/compute", payload)
        return AmplitudeResult.from_dict(data)

    async def dialogue_message(self, tokens: list[int]) -> "DialogueMessageResult":
        from .models import DialogueMessageResult
        payload = {"tokens": tokens}
        data = await self._transport.post("/api/v1/dialogue/message", payload)
        return DialogueMessageResult.from_dict(data)

    async def dialogue_reply(self, max_new_tokens: int = 50) -> "DialogueReplyResult":
        from .models import DialogueReplyResult
        payload = {"max_new_tokens": max_new_tokens}
        data = await self._transport.post("/api/v1/dialogue/reply", payload)
        return DialogueReplyResult.from_dict(data)

    async def synergy(
        self,
        qubits: int,
        targets: list[float] | None = None,
        performance_priority: str = "accuracy",
    ) -> SynergyResult:
        payload: dict[str, Any] = {
            "qubits": qubits,
            "targets": targets or [1.0],
            "performance_priority": performance_priority,
        }
        data = await self._transport.post("/api/v1/synergy/verify-architecture", payload)
        return SynergyResult.from_dict(data)

    async def health(self) -> HealthResult:
        data = await self._transport.get("/health")
        return HealthResult.from_dict(data)

    async def benchmark(
        self,
        iterations: int = 3,
        qubit_sizes: list[int] | None = None,
    ) -> list[BenchmarkResult]:
        payload: dict[str, Any] = {
            "iterations": iterations,
            "qubit_sizes": qubit_sizes or [100, 1_024, 10_000_000],
        }
        data = await self._transport.post("/api/v1/benchmark", payload)
        return [BenchmarkResult.from_dict(b) for b in data.get("benchmarks", [])]

    async def close(self) -> None:
        await self._transport.close()

    async def __aenter__(self) -> "AsyncAbsoluteClient":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()

    def __repr__(self) -> str:
        return f"AsyncAbsoluteClient(api_url={self._transport.base_url!r})"
