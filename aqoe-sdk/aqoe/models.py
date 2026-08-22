"""
A.B.S.O.L.U.T.E. SDK — Response models (dataclasses, no external deps)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AmplitudeResult:
    """Result of a quantum amplitude computation."""

    qubits: int
    probability: float
    amplitude_x: float
    amplitude_y: float
    dominant_amplitude: float
    engine: str
    ops_per_second: int
    complexity: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AmplitudeResult":
        return cls(
            qubits=d.get("qubits", 0),
            probability=d.get("probability", 0.0),
            amplitude_x=d.get("amplitude_x", 0.0),
            amplitude_y=d.get("amplitude_y", 0.0),
            dominant_amplitude=d.get("dominant_amplitude", 0.0),
            engine=d.get("engine", "unknown"),
            ops_per_second=int(d.get("ops_per_second", 0)),
            complexity=d.get("complexity", "O(1)"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )

    def __str__(self) -> str:
        return (
            f"AmplitudeResult(qubits={self.qubits:,}, "
            f"P={self.probability:.6f}, "
            f"amp={self.dominant_amplitude:.4e}, "
            f"engine={self.engine})"
        )


@dataclass
class HealthResult:
    """API server health status."""

    status: str
    engine: str
    uptime_seconds: float
    total_computations: int
    rust_available: bool
    wasm_available: bool
    redis_connected: bool
    version: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "HealthResult":
        return cls(
            status=d.get("status", "unknown"),
            engine=d.get("engine", "unknown"),
            uptime_seconds=d.get("uptime_seconds", 0.0),
            total_computations=int(d.get("total_computations", 0)),
            rust_available=bool(d.get("rust_available", False)),
            wasm_available=bool(d.get("wasm_available", False)),
            redis_connected=bool(d.get("redis_connected", False)),
            version=d.get("version", "unknown"),
            raw=d,
        )

    @property
    def is_healthy(self) -> bool:
        return self.status == "healthy"


@dataclass
class BenchmarkResult:
    """Single engine benchmark measurement."""

    engine: str
    qubits: int
    ops_per_sec: int
    execution_time_ms: float
    complexity: str

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "BenchmarkResult":
        return cls(
            engine=d.get("engine", "unknown"),
            qubits=int(d.get("qubits", 0)),
            ops_per_sec=int(d.get("ops_per_sec", 0)),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            complexity=d.get("complexity", "O(1)"),
        )


# ─── Logistics ────────────────────────────────────────────────────────────────

@dataclass
class LogisticsRouteResult:
    """Result of a logistics route optimization (VRP/VRPTW)."""

    nodes: int
    optimal_route_efficiency: float
    fuel_savings_pct: float
    time_savings_pct: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LogisticsRouteResult":
        return cls(
            nodes=int(d.get("nodes", d.get("qubits", 0))),
            optimal_route_efficiency=d.get("optimal_route_efficiency", 0.0),
            fuel_savings_pct=d.get("fuel_savings_pct", 0.0),
            time_savings_pct=d.get("time_savings_pct", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class LogisticsCostResult:
    """Result of transportation cost calculation (EU Reg. 561/2006)."""

    distance_km: float
    total_cost: float
    cost_per_km: float
    cost_per_delivery: float
    co2_emissions_kg: float
    vehicle_type: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LogisticsCostResult":
        return cls(
            distance_km=d.get("distance_km", 0.0),
            total_cost=d.get("total_cost", 0.0),
            cost_per_km=d.get("cost_per_km", 0.0),
            cost_per_delivery=d.get("cost_per_delivery", 0.0),
            co2_emissions_kg=d.get("co2_emissions_kg", 0.0),
            vehicle_type=d.get("vehicle_type", "truck_7.5t"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class LogisticsMultimodalResult:
    """Result of multi-modal transport analysis (Road/Rail/Sea/Air + IATA DGR)."""

    recommended_mode: str
    mode_comparison: list[dict[str, Any]]
    cost_savings_pct: float
    co2_reduction_pct: float
    reliability_score: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LogisticsMultimodalResult":
        return cls(
            recommended_mode=d.get("recommended_mode", "road"),
            mode_comparison=d.get("mode_comparison", []),
            cost_savings_pct=d.get("cost_savings_pct", 0.0),
            co2_reduction_pct=d.get("co2_reduction_pct", 0.0),
            reliability_score=d.get("reliability_score", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


# ─── Finance ──────────────────────────────────────────────────────────────────

@dataclass
class FinancePortfolioResult:
    """Result of a portfolio optimization."""

    assets: int
    expected_return: float
    sharpe_ratio: float
    risk_score: float
    max_drawdown: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FinancePortfolioResult":
        return cls(
            assets=int(d.get("assets", d.get("qubits", 0))),
            expected_return=d.get("expected_return", 0.0),
            sharpe_ratio=d.get("sharpe_ratio", 0.0),
            risk_score=d.get("risk_score", 0.0),
            max_drawdown=d.get("max_drawdown", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class FinanceBSMResult:
    """Result of Black-Scholes options pricing (BSM closed-form + AQOE vol smile)."""

    option_type: str      # call / put / straddle / strangle
    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
    moneyness: str        # ITM / ATM / OTM
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FinanceBSMResult":
        return cls(
            option_type=d.get("option_type", "call"),
            price=d.get("price", 0.0),
            delta=d.get("delta", 0.0),
            gamma=d.get("gamma", 0.0),
            vega=d.get("vega", 0.0),
            theta=d.get("theta", 0.0),
            rho=d.get("rho", 0.0),
            moneyness=d.get("moneyness", "ATM"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class FinanceFixedIncomeResult:
    """Result of fixed income bond analysis (YTM Newton-Raphson, duration, DV01)."""

    face_value: float
    price: float
    ytm: float
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FinanceFixedIncomeResult":
        return cls(
            face_value=d.get("face_value", 0.0),
            price=d.get("price", 0.0),
            ytm=d.get("ytm", 0.0),
            macaulay_duration=d.get("macaulay_duration", 0.0),
            modified_duration=d.get("modified_duration", 0.0),
            convexity=d.get("convexity", 0.0),
            dv01=d.get("dv01", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class FinanceCreditRiskResult:
    """Result of credit risk assessment (Altman Z' + Basel III PD/LGD/EAD/RWA)."""

    altman_z_score: float
    probability_of_default: float
    lgd: float
    ead: float
    expected_loss: float
    rwa: float
    capital_requirement: float
    credit_rating: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FinanceCreditRiskResult":
        return cls(
            altman_z_score=d.get("altman_z_score", 0.0),
            probability_of_default=d.get("probability_of_default", 0.0),
            lgd=d.get("lgd", 0.0),
            ead=d.get("ead", 0.0),
            expected_loss=d.get("expected_loss", 0.0),
            rwa=d.get("rwa", 0.0),
            capital_requirement=d.get("capital_requirement", 0.0),
            credit_rating=d.get("credit_rating", "BB"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class FinanceVaRResult:
    """Result of Monte Carlo VaR (Cornish-Fisher + Cholesky + antithetic variates)."""

    portfolio_value: float
    var_95: float
    var_99: float
    cvar_95: float
    cvar_99: float
    horizon_days: int
    n_simulations: int
    stress_results: list[dict[str, Any]]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FinanceVaRResult":
        return cls(
            portfolio_value=d.get("portfolio_value", 0.0),
            var_95=d.get("var_95", 0.0),
            var_99=d.get("var_99", 0.0),
            cvar_95=d.get("cvar_95", 0.0),
            cvar_99=d.get("cvar_99", 0.0),
            horizon_days=int(d.get("horizon_days", 1)),
            n_simulations=int(d.get("n_simulations", 10000)),
            stress_results=d.get("stress_results", []),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


# ─── Pharma ───────────────────────────────────────────────────────────────────

@dataclass
class PharmaScreenResult:
    """
    Result of virtual drug screening computation (Pharma v3.0).

    Contains hits with IC50, pIC50, QED, potency classification,
    PAINS alerts, Lipinski compliance, and reference compound comparison.
    """

    target_protein: str
    total_compounds: int
    hits_count: int
    binding_threshold_kcal: float
    # Each hit: id, binding_energy, ic50_nm, pic50, qed, etc.
    hits: list[dict[str, Any]]
    # ΔΔG analysis vs reference compound
    reference_comparison: dict[str, Any] | None
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(
        cls, d: dict[str, Any],
        target_protein: str | None = None,
        binding_threshold_kcal: float | None = None,
    ) -> "PharmaScreenResult":
        # 2026-08-22 fix: ScreenResponse (api/routes/pharma.py) never echoes
        # target_protein or binding_threshold_kcal back -- both are request
        # parameters, not response fields, so d.get(...) always silently
        # fell through to the "unknown"/-7.0 defaults regardless of what was
        # actually requested. Now passed through explicitly from the caller
        # (PharmaModule.screen_compounds(), which already has the real
        # values), with the old d.get() kept only as a forward-compat
        # fallback if the API ever starts echoing them. Also fixed:
        # total_compounds read "total_compounds"/"compounds" (neither is
        # real; real field is "compounds_screened"), and engine/
        # execution_time_ms read "engine"/"execution_time_ms" (real fields
        # are "quantum_engine"/"computation_time_ms").
        return cls(
            target_protein=(
                target_protein if target_protein is not None
                else d.get("target_protein", "unknown")),
            total_compounds=int(d.get("compounds_screened", 0)),
            hits_count=int(d.get("hits_count", len(d.get("hits", [])))),
            binding_threshold_kcal=(
                binding_threshold_kcal if binding_threshold_kcal is not None
                else d.get("binding_threshold_kcal", -7.0)),
            hits=d.get("hits", []),
            reference_comparison=d.get("reference_comparison"),
            engine=d.get("quantum_engine", "unknown"),
            execution_time_ms=d.get("computation_time_ms", 0.0),
            raw=d,
        )

    @property
    def top_hit(self) -> dict[str, Any] | None:
        """Return the best hit by binding energy, or None if no hits."""
        if not self.hits:
            return None
        return min(self.hits, key=lambda h: h.get("binding_energy_kcal_mol", 0))

    def __str__(self) -> str:
        return (
            f"PharmaScreenResult(target={self.target_protein}, "
            f"compounds={self.total_compounds:,}, hits={self.hits_count}, "
            f"threshold={self.binding_threshold_kcal} kcal/mol)"
        )


@dataclass
class PharmaADMETResult:
    """
    Result of ADMET prediction with categorical risk panels (Pharma v3.0).

    Contains Absorption, Distribution, Metabolism, Excretion, Toxicity panels
    with HIGH/MEDIUM/LOW risk levels, overall verdict, and improvement suggestions.
    """

    compounds_analyzed: int
    # Each compound: id, absorption, distribution, metabolism, excretion, toxicity, verdict, suggestions
    results: list[dict[str, Any]]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PharmaADMETResult":
        results = d.get("results", d.get("admet_results", []))
        return cls(
            compounds_analyzed=int(d.get("compounds_analyzed", len(results))),
            results=results,
            # 2026-08-22 fix: real ADMETResponse field is "quantum_engine"/
            # "computation_time_ms", not "engine"/"execution_time_ms".
            engine=d.get("quantum_engine", "unknown"),
            execution_time_ms=d.get("computation_time_ms", 0.0),
            raw=d,
        )

    def get_verdict_summary(self) -> dict[str, int]:
        """Count compounds by verdict (GOOD/FAIR/POOR)."""
        summary = {"GOOD": 0, "FAIR": 0, "POOR": 0}
        for r in self.results:
            verdict = r.get("verdict", "POOR")
            summary[verdict] = summary.get(verdict, 0) + 1
        return summary

    def __str__(self) -> str:
        verdicts = self.get_verdict_summary()
        return (
            f"PharmaADMETResult(compounds={self.compounds_analyzed}, "
            f"GOOD={verdicts['GOOD']}, FAIR={verdicts['FAIR']}, POOR={verdicts['POOR']})"
        )


@dataclass
class PharmaPhysChemResult:
    """
    Result of physicochemistry profiling (Pharma v3.0).

    Contains pKa prediction, ESOL solubility, Henderson-Hasselbalch ionization
    states, BCS classification, and formulation recommendations.
    """

    compounds_analyzed: int
    # Each compound: id, pka_acid, pka_base, logS, ionization_state, bcs_class, formulation_recommendations
    results: list[dict[str, Any]]
    ph_target: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PharmaPhysChemResult":
        results = d.get("results", d.get("physchem_results", []))
        return cls(
            compounds_analyzed=int(d.get("compounds_analyzed", len(results))),
            results=results,
            ph_target=d.get("ph_target", 7.4),
            # 2026-08-22 fix: same engine/execution_time_ms mismatch as
            # PharmaADMETResult -- real fields are quantum_engine/
            # computation_time_ms.
            engine=d.get("quantum_engine", "unknown"),
            execution_time_ms=d.get("computation_time_ms", 0.0),
            raw=d,
        )

    def __str__(self) -> str:
        return (
            f"PharmaPhysChemResult(compounds={self.compounds_analyzed}, "
            f"pH={self.ph_target})"
        )


@dataclass
class PharmaFoldResult:
    """
    Result of protein folding computation (Pharma v3.0).

    Contains minimum energy conformation, secondary structure prediction,
    melting temperature, and pH stability range.

    2026-08-22 fix: live-verified against the real FoldResponse
    (api/routes/pharma.py, confirmed via a real POST /pharma/fold call) --
    6 of the previous 9 fields were wrong. Real field names:
    minimum_energy_kcal_mol (not "minimum_energy"), structure (not
    "secondary_structure" -- that key doesn't exist on the response at
    all), thermal_stability_tm_k (not "melting_temperature_k"/"tm_k"),
    quantum_engine/computation_time_ms (not "engine"/"execution_time_ms").
    radius_of_gyration_A, ph_correction, and temperature_correction never
    existed anywhere in the real response under any name -- removed rather
    than kept as permanently-fake defaults; ph_stability (the real nested
    dict with optimal_ph/stable_range_low/stable_range_high) is exposed
    instead, since it's what the API actually returns for pH information.
    """

    sequence_length: int
    minimum_energy_kcal_mol: float
    secondary_structure: dict[str, float]  # helix, sheet, coil fractions
    thermal_stability_tm_k: float  # Tm in Kelvin
    ph_stability: dict[str, float]  # optimal_ph, stable_range_low/high
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PharmaFoldResult":
        return cls(
            sequence_length=int(d.get("sequence_length", 0)),
            minimum_energy_kcal_mol=d.get("minimum_energy_kcal_mol", 0.0),
            secondary_structure=d.get("structure", {}),
            thermal_stability_tm_k=d.get("thermal_stability_tm_k", 0.0),
            ph_stability=d.get("ph_stability", {}),
            engine=d.get("quantum_engine", "unknown"),
            execution_time_ms=d.get("computation_time_ms", 0.0),
            raw=d,
        )

    def __str__(self) -> str:
        return (
            f"PharmaFoldResult(length={self.sequence_length}, "
            f"E_min={self.minimum_energy_kcal_mol:.2f} kcal/mol, "
            f"Tm={self.thermal_stability_tm_k:.1f}K)"
        )


@dataclass
class PharmaVQEResult:
    """
    Result of Variational Quantum Eigensolver calculation (Pharma v3.0).

    Contains ground-state energy, convergence status, and energy error
    vs. the reference value.

    2026-08-22 fix: live-verified against the real VQEResponse
    (api/routes/pharma.py, confirmed via a real POST /pharma/vqe call).
    homo_energy/lumo_energy/homo_lumo_gap never existed anywhere in the
    real response under any name -- the endpoint returns ground-state
    energy and convergence data, not an orbital energy breakdown. Removed
    rather than kept as permanently-fake 0.0 placeholders; the real
    energy_error_hartree field (a genuine convergence-quality signal) is
    exposed in their place. Also fixed: iterations (real field is
    "iterations_to_converge") and engine/execution_time_ms (real fields
    are "quantum_engine"/"computation_time_ms").
    """

    molecule: str
    basis_set: str
    ground_state_energy_hartree: float
    ground_state_energy_ev: float
    energy_error_hartree: float
    converged: bool
    iterations: int
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PharmaVQEResult":
        return cls(
            molecule=d.get("molecule", "unknown"),
            basis_set=d.get("basis_set", "sto-3g"),
            ground_state_energy_hartree=d.get(
                "ground_state_energy_hartree", 0.0),
            ground_state_energy_ev=d.get("ground_state_energy_ev", 0.0),
            energy_error_hartree=d.get("energy_error_hartree", 0.0),
            converged=d.get("converged", False),
            iterations=int(d.get("iterations_to_converge", 0)),
            engine=d.get("quantum_engine", "unknown"),
            execution_time_ms=d.get("computation_time_ms", 0.0),
            raw=d,
        )

    def __str__(self) -> str:
        return (
            f"PharmaVQEResult(molecule={self.molecule}, "
            f"E_0={self.ground_state_energy_hartree:.6f} Ha, "
            f"error={self.energy_error_hartree:.6f} Ha, converged={self.converged})"
        )


@dataclass
class PharmaExportResult:
    """
    Result of screening hits export (Pharma v3.0).

    Contains exported file content (CSV/TSV), column count, row count,
    and download metadata.

    2026-08-22 fix: POST /pharma/export is a StreamingResponse (real
    text/csv or text/tab-separated-values body) -- there is no JSON
    envelope, so no "engine"/"execution_time_ms" (or any other metadata
    field) is ever returned alongside the file content. Those two fields
    used to be present here always defaulting to "unknown"/0.0 (fabricated,
    since the transport call that fed this class always raised before
    reaching this code anyway -- see PharmaModule.export()). Removed rather
    than kept as permanently-fake placeholders.
    """

    format: str  # csv or tsv
    filename: str
    content: str  # File content as string
    row_count: int
    column_count: int
    columns: list[str]  # Column headers
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PharmaExportResult":
        content = d.get("content", d.get("file_content", ""))
        columns = d.get("columns", [])
        # If no columns provided, parse from content
        if not columns and content:
            first_line = content.split("\n")[0]
            columns = first_line.split(
                ",") if "," in first_line else first_line.split("\t")
        # Real content always ends with a trailing newline (csv.DictWriter,
        # lineterminator="\n") and starts with a header line -- data row
        # count is (non-empty lines) - 1, not a raw newline count (which
        # over-counts by including the header).
        n_lines = len([ln for ln in content.split("\n") if ln]) if content else 0
        default_row_count = max(0, n_lines - 1)
        return cls(
            format=d.get("format", "csv"),
            filename=d.get("filename", "export.csv"),
            content=content,
            row_count=int(d.get("row_count", default_row_count)),
            column_count=int(d.get("column_count", len(columns))),
            columns=columns,
            raw=d,
        )

    def save_to_file(self, filepath: str) -> None:
        """Save exported content to file."""
        with open(filepath, "w") as f:
            f.write(self.content)

    def __str__(self) -> str:
        return (
            f"PharmaExportResult(format={self.format}, "
            f"rows={self.row_count}, cols={self.column_count})"
        )


# ─── Government ───────────────────────────────────────────────────────────────

@dataclass
class GovernmentBudgetResult:
    """Result of a government budget optimization."""

    departments: int
    allocation_efficiency: float
    waste_reduction_pct: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentBudgetResult":
        return cls(
            departments=int(d.get("departments", d.get("qubits", 0))),
            allocation_efficiency=d.get("allocation_efficiency", 0.0),
            waste_reduction_pct=d.get("waste_reduction_pct", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentTaxResult:
    """Result of tax gap analysis (IMF/OECD methodology)."""

    tax_system: str
    theoretical_revenue: float
    actual_revenue: float
    tax_gap_pct: float
    gap_risk_score: float
    risk_level: str          # CRITICAL / HIGH / MEDIUM / LOW
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentTaxResult":
        return cls(
            tax_system=d.get("tax_system", "vat"),
            theoretical_revenue=d.get("theoretical_revenue", 0.0),
            actual_revenue=d.get("actual_revenue", 0.0),
            tax_gap_pct=d.get("tax_gap_pct", 0.0),
            gap_risk_score=d.get("gap_risk_score", 0.0),
            risk_level=d.get("risk_level", "LOW"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentComplianceResult:
    """Result of regulatory compliance assessment (GDPR/AML/ISO27001/EU AI Act/NIST/STANAG)."""

    agency_name: str
    overall_score: float
    compliance_level: str    # COMPLIANT / PARTIAL / NON_COMPLIANT
    domain_scores: dict[str, float]
    recommendations: list[str]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentComplianceResult":
        return cls(
            agency_name=d.get("agency_name", "unknown"),
            overall_score=d.get("overall_score", 0.0),
            compliance_level=d.get("compliance_level", "PARTIAL"),
            domain_scores=d.get("domain_scores", {}),
            recommendations=d.get("recommendations", []),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentDebtResult:
    """Result of sovereign debt portfolio analysis (IMF DSA)."""

    total_debt: float
    debt_gdp_ratio: float
    wam: float               # weighted average maturity (years)
    wac: float               # weighted average coupon (%)
    sustainability_score: float
    risk_level: str          # LOW / MODERATE / HIGH / CRITICAL
    refinancing_risk: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentDebtResult":
        return cls(
            total_debt=d.get("total_debt", 0.0),
            debt_gdp_ratio=d.get("debt_gdp_ratio", 0.0),
            wam=d.get("wam", 0.0),
            wac=d.get("wac", 0.0),
            sustainability_score=d.get("sustainability_score", 0.0),
            risk_level=d.get("risk_level", "MODERATE"),
            refinancing_risk=d.get("refinancing_risk", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentRIAResult:
    """Result of Regulatory Impact Assessment (OECD BCR + EU AI Act)."""

    regulation_title: str
    bcr: float               # benefit-cost ratio
    ria_score: float
    net_benefit: float
    total_cost: float
    total_benefit: float
    implementation_risk: str  # LOW / MEDIUM / HIGH
    eu_ai_act_applies: bool
    ai_risk_classification: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentRIAResult":
        return cls(
            regulation_title=d.get("regulation_title", "unknown"),
            bcr=d.get("bcr", 0.0),
            ria_score=d.get("ria_score", 0.0),
            net_benefit=d.get("net_benefit_b", d.get("net_benefit", 0.0)),
            total_cost=d.get("total_compliance_cost_b",
                             d.get("total_cost", 0.0)),
            total_benefit=d.get("total_benefit_b",
                                d.get("total_benefit", 0.0)),
            implementation_risk=d.get("implementation_risk", "MEDIUM"),
            eu_ai_act_applies=bool(d.get("eu_ai_act_applies", False)),
            ai_risk_classification=d.get("ai_risk_classification", "MINIMAL"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentKPIResult:
    """Result of e-Government KPI dashboard (UNDESA EGDI 2024 + DEA + COFOG)."""

    n_agencies: int
    avg_egdi_index: float
    avg_dea_efficiency: float
    top_performers: list[dict[str, Any]]
    cofog_breakdown: dict[str, Any]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentKPIResult":
        return cls(
            n_agencies=int(d.get("n_agencies", d.get("agencies_analyzed", 0))),
            avg_egdi_index=d.get("avg_egdi_index", 0.0),
            avg_dea_efficiency=d.get("avg_dea_efficiency", 0.0),
            top_performers=d.get("top_performers", []),
            cofog_breakdown=d.get("cofog_breakdown", {}),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class GovernmentProcurementResult:
    """Result of EU procurement analytics (Directive 2014/24/EU + MEAT + Alcatel standstill)."""

    n_tenders: int
    avg_meat_score: float
    competition_index: float
    risk_breakdown: dict[str, int]  # CRITICAL/HIGH/MEDIUM/LOW counts
    eu_threshold_violations: int
    avg_tenderers: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GovernmentProcurementResult":
        return cls(
            n_tenders=int(d.get("n_tenders", d.get("tenders_analyzed", 0))),
            avg_meat_score=d.get("avg_meat_score", 0.0),
            competition_index=d.get("competition_index", 0.0),
            risk_breakdown=d.get("risk_breakdown", {}),
            eu_threshold_violations=int(d.get("eu_threshold_violations", 0)),
            avg_tenderers=d.get("avg_tenderers", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


# ─── Defense ──────────────────────────────────────────────────────────────────

@dataclass
class DefensePUFResult:
    """Result of PUF IFF authentication (STANAG 4774, NIST SP 800-193, FIPS 140-3)."""

    challenge_bits: int
    iff_result: str          # FRIEND / UNKNOWN / FOE
    authenticated: bool
    certainty: float
    intra_hd: float          # intra-device Hamming distance (<10% = genuine)
    inter_hd: float          # inter-device Hamming distance (~50% = unique)
    entropy_bits: float
    classification: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DefensePUFResult":
        return cls(
            challenge_bits=int(d.get("challenge_bits", 128)),
            iff_result=d.get("iff_result", "UNKNOWN"),
            authenticated=bool(
                d.get("authenticated", d.get("verified", False))),
            certainty=d.get("certainty", 0.0),
            intra_hd=d.get("intra_hd", 0.0),
            inter_hd=d.get("inter_hd", 0.0),
            entropy_bits=d.get("entropy_bits", 0.0),
            classification=d.get("classification", "UNCLASSIFIED"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class DefenseSitRepResult:
    """Result of Force Readiness SitRep (NATO ATP-3.2, FM 6-0, STANAG 2014)."""

    overall_readiness_pct: float
    combat_effectiveness: float
    logistics_score: float
    comms_reliability_pct: float
    feasibility: str         # GO / CONDITIONAL / NO_GO
    mission_duration_h: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DefenseSitRepResult":
        return cls(
            overall_readiness_pct=d.get("overall_readiness_pct", 0.0),
            combat_effectiveness=d.get("combat_effectiveness", 0.0),
            logistics_score=d.get("logistics_score", 0.0),
            comms_reliability_pct=d.get("comms_reliability_pct", 0.0),
            feasibility=d.get("feasibility", "CONDITIONAL"),
            mission_duration_h=d.get("mission_duration_h", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class DefenseSTANAGResult:
    """Result of STANAG 4586 Ed.4 UCS LOI compliance assessment."""

    n_systems: int
    interoperability_index: float
    nato_certified_count: int    # LOI score ≥ 0.85
    nato_qualified_count: int    # ≥ 0.70
    nato_conditional_count: int  # ≥ 0.50
    non_compliant_count: int     # < 0.50
    recommendations: list[str]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DefenseSTANAGResult":
        return cls(
            n_systems=int(d.get("n_systems", 0)),
            interoperability_index=d.get("interoperability_index", 0.0),
            nato_certified_count=int(d.get("nato_certified_count", 0)),
            nato_qualified_count=int(d.get("nato_qualified_count", 0)),
            nato_conditional_count=int(d.get("nato_conditional_count", 0)),
            non_compliant_count=int(d.get("non_compliant_count", 0)),
            recommendations=d.get("recommendations", []),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class DefenseISRResult:
    """Result of ISR Bayesian multi-sensor fusion (8 sensor types, 6 environments)."""

    n_sensors: int
    # fused probability of detection (Bayesian independence)
    fused_pd: float
    fused_far: float         # fused false alarm rate
    snr_estimate: float
    environment: str
    sensor_contributions: list[dict[str, Any]]
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DefenseISRResult":
        return cls(
            n_sensors=int(d.get("n_sensors", 0)),
            fused_pd=d.get("fused_pd", 0.0),
            fused_far=d.get("fused_far", 0.0),
            snr_estimate=d.get("snr_estimate", 0.0),
            environment=d.get("environment", "clear"),
            sensor_contributions=d.get("sensor_contributions", []),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class DefenseEWResult:
    """Result of Electronic Warfare spectrum analysis (J/S sigmoid, ELINT value, ATP-3.2)."""

    n_emitters: int
    spectrum_congestion: float
    hostile_count: int
    avg_jamming_effectiveness: float
    elint_value: float
    ew_effectiveness: str    # HIGH / MEDIUM / LOW
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DefenseEWResult":
        return cls(
            n_emitters=int(d.get("n_emitters", 0)),
            spectrum_congestion=d.get("spectrum_congestion", 0.0),
            hostile_count=int(d.get("hostile_count", 0)),
            avg_jamming_effectiveness=d.get("avg_jamming_effectiveness", 0.0),
            elint_value=d.get("elint_value", 0.0),
            ew_effectiveness=d.get("ew_effectiveness", "MEDIUM"),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


# ─── Climate ──────────────────────────────────────────────────────────────────

@dataclass
class ClimatePredictionResult:
    """Result of a climate prediction and early warning assessment."""

    region: str
    horizon_hours: int
    disaster_types: list[str]
    predictions: list[dict[str, Any]]
    confidence_score: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ClimatePredictionResult":
        return cls(
            region=d.get("region", "unknown"),
            horizon_hours=int(d.get("horizon_hours", 0)),
            disaster_types=d.get("disaster_types", []),
            predictions=d.get("predictions", []),
            confidence_score=d.get("confidence_score", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class OceanTurbulenceResult:
    """Result of an ocean turbulence analysis."""

    latitude: float
    longitude: float
    depth_m: float
    turbulence_index: float
    wave_height_m: float
    current_velocity_ms: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "OceanTurbulenceResult":
        coords = d.get("coordinates", {})
        return cls(
            latitude=coords.get("latitude", 0.0),
            longitude=coords.get("longitude", 0.0),
            depth_m=d.get("depth_m", 0.0),
            turbulence_index=d.get("turbulence_index", 0.0),
            wave_height_m=d.get("wave_height_m", 0.0),
            current_velocity_ms=d.get("current_velocity_ms", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class UrbanHeatResult:
    """Result of an urban heat island analysis."""

    latitude: float
    longitude: float
    city_area_km2: float
    heat_intensity_c: float
    mitigation_strategies: list[str]
    temperature_reduction_c: float
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "UrbanHeatResult":
        coords = d.get("city_coordinates", {})
        return cls(
            latitude=coords.get("latitude", 0.0),
            longitude=coords.get("longitude", 0.0),
            city_area_km2=d.get("city_area_km2", 0.0),
            heat_intensity_c=d.get("heat_intensity_c", 0.0),
            mitigation_strategies=d.get("mitigation_strategies", []),
            temperature_reduction_c=d.get("temperature_reduction_c", 0.0),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


# ─── Synergy / Security ───────────────────────────────────────────────────────

@dataclass
class SynergyResult:
    """Result of O(1)→O(√N)→EU AI Act synergy certified pipeline."""

    verified: bool
    certainty: float
    complexity: str          # O(√N)
    transport: str           # http / direct / stub
    certificate_id: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SynergyResult":
        return cls(
            verified=bool(d.get("verified", False)),
            certainty=d.get("certainty", 0.0),
            complexity=d.get("complexity", "O(√N)"),
            transport=d.get("transport", "stub"),
            certificate_id=d.get(
                "certificate_id", d.get("immutable_hash", "")),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )


@dataclass
class SecurityAuditResult:
    """Result of holomisha 7-agent Digital Specnaz security audit."""

    verdict: str             # SECURE / HARDENED / REVIEW_NEEDED / CRITICAL
    aggregate_score: float
    agent_findings: list[dict[str, Any]]
    sha256_proof: str
    engine: str
    execution_time_ms: float
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SecurityAuditResult":
        return cls(
            verdict=d.get("verdict", "REVIEW_NEEDED"),
            aggregate_score=d.get("aggregate_score", 0.0),
            agent_findings=d.get("agent_findings", []),
            sha256_proof=d.get("sha256_proof", ""),
            engine=d.get("engine", "unknown"),
            execution_time_ms=d.get("execution_time_ms", 0.0),
            raw=d,
        )

@dataclass
class DialogueMessageResult:
    status: str
    evicted_blocks: int
    active_tokens: int
    message: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DialogueMessageResult":
        return cls(
            status=d.get("status", "error"),
            evicted_blocks=d.get("evicted_blocks", 0),
            active_tokens=d.get("active_tokens", 0),
            message=d.get("message", ""),
            raw=d,
        )

@dataclass
class DialogueReplyResult:
    status: str
    reply_tokens: list[int]
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DialogueReplyResult":
        return cls(
            status=d.get("status", "error"),
            reply_tokens=d.get("reply_tokens", []),
            raw=d,
        )
