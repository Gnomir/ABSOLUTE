"""A.B.S.O.L.U.T.E. SDK v4.0.0 - Industry module sub-clients

Each module mirrors one API route group:
  client.logistics      → LogisticsModule      (route/fleet/cost/multimodal)
  client.finance        → FinanceModule        (portfolio/fraud/blackscholes/fixed-income/credit-risk/var)
  client.pharma         → PharmaModule         (screen/admet/physchem/fold/vqe/export) v3.0
  client.government     → GovernmentModule     (budget/audit/urban/emergency/tax/compliance/debt/ria/kpi/procurement)
  client.defense        → DefenseModule        (threat/intel/crypto/puf/sitrep/stanag/isr/ew)
  client.climate        → ClimateModule        (predict/ocean-turbulence/urban-heat)
  client.chemistry      → ChemistryModule      (vqe/bond/mol-properties/kinetics/enthalpy)
  client.uit            → UITModule            (synthesize/benchmark)
  client.military       → MilitaryModule       (iff-verify/frequency-hop/safe-route)
  client.energy         → EnergyModule         (optimize/benchmark)
  client.sovereign      → SovereignModule      (assess/provision/ring)
  client.coalition      → CoalitionModule      (alliance-execute/custom-execute)
  client.security       → SecurityModule       (audit/status/scan/hardening/heal/coalition/audit-log) v4.0
  client.lab            → LabModule            (session/ask/auto-run)
  client.credits        → CreditsModule        (packages/balance/estimate)
  client.module_config  → ModuleConfigModule   (schema/profiles/platform-defaults/validate) PCS v1.0
  client.compliance     → ComplianceModule     (EU AI Act article9 assess/certify + Pre-Compliance Dry Run Toolkit)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .models import (
    # Logistics
    LogisticsRouteResult,
    LogisticsCostResult,
    LogisticsMultimodalResult,
    # Finance
    FinancePortfolioResult,
    FinanceBSMResult,
    FinanceFixedIncomeResult,
    FinanceCreditRiskResult,
    FinanceVaRResult,
    # Pharma v3.0
    PharmaScreenResult,
    PharmaADMETResult,
    PharmaPhysChemResult,
    PharmaFoldResult,
    PharmaVQEResult,
    PharmaExportResult,
    # Government
    GovernmentBudgetResult,
    GovernmentTaxResult,
    GovernmentComplianceResult,
    GovernmentDebtResult,
    GovernmentRIAResult,
    GovernmentKPIResult,
    GovernmentProcurementResult,
    # Defense
    DefensePUFResult,
    DefenseSitRepResult,
    DefenseSTANAGResult,
    DefenseISRResult,
    DefenseEWResult,
    # Climate
    ClimatePredictionResult,
    OceanTurbulenceResult,
    UrbanHeatResult,
    # Cross-cutting
    SynergyResult,
    SecurityAuditResult,
    # Cryptography
    NISTFIPSResult,
    CertVerifyResult,
    CryptoPUFResult,
    CryptoFingerprintResult,
    KeyExchangeResult,
    CryptoSignatureResult,
)

if TYPE_CHECKING:
    from ._http import SyncTransport


# ─── Logistics ────────────────────────────────────────────────────────────────

class LogisticsModule:
    """
    Quantum route, fleet, cost, and multi-modal optimization.

    Solves VRP/VRPTW in O(1) using amplitude amplification.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def optimize_route(
        self,
        nodes: int,
        vehicle_count: int | None = None,
        performance_priority: str = "balanced",
    ) -> LogisticsRouteResult:
        """
        Optimize delivery routes for *nodes* delivery points (VRPTW).

        Args:
            nodes: Number of delivery nodes (= qubit count).
            vehicle_count: Fleet size (default: nodes // 10).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`LogisticsRouteResult`
        """
        payload: dict[str, Any] = {
            "nodes": nodes,
            "qubits": nodes,
            "vehicle_count": vehicle_count or max(1, nodes // 10),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/logistics/route", payload)
        return LogisticsRouteResult.from_dict(data)

    def optimize_fleet(
        self,
        vehicles: int,
        performance_priority: str = "balanced",
    ) -> dict[str, Any]:
        """Raw fleet optimization — returns API dict directly."""
        return self._t.post(
            "/api/v1/logistics/fleet",
            {"vehicles": vehicles, "qubits": vehicles,
                "performance_priority": performance_priority},
        )

    def cost(
        self,
        distance_km: float,
        vehicle_type: str = "truck_7.5t",
        toll_zone: str = "EU",
        num_deliveries: int = 1,
        cargo_weight_kg: float = 1000.0,
        performance_priority: str = "balanced",
    ) -> LogisticsCostResult:
        """
        Calculate full transport cost breakdown (fuel + driver + toll + maintenance
        + depreciation + insurance) per EU Reg. 561/2006 HoS compliance.

        Args:
            distance_km: Route distance in kilometers.
            vehicle_type: ``"van"`` | ``"electric_van"`` | ``"truck_7.5t"`` |
                          ``"truck_18t"`` | ``"truck_40t"``.
            toll_zone: ``"EU"`` | ``"UK"`` | ``"US"`` | ``"no_toll"``.
            num_deliveries: Number of stops on the route.
            cargo_weight_kg: Total cargo weight.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`LogisticsCostResult`
        """
        payload: dict[str, Any] = {
            "distance_km": distance_km,
            "vehicle_type": vehicle_type,
            "toll_zone": toll_zone,
            "num_deliveries": num_deliveries,
            "cargo_weight_kg": cargo_weight_kg,
            "qubits": max(1, int(distance_km)),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/logistics/cost", payload)
        return LogisticsCostResult.from_dict(data)

    def multimodal(
        self,
        cargo_type: str = "general",
        weight_kg: float = 5000.0,
        distance_km: float = 1000.0,
        urgency: str = "normal",
        performance_priority: str = "balanced",
    ) -> LogisticsMultimodalResult:
        """
        Compare Road / Rail / Sea / Air with IATA DGR restrictions and
        urgency-aware AQOE scoring.

        Args:
            cargo_type: ``"general"`` | ``"refrigerated"`` | ``"hazmat"`` |
                        ``"bulk"`` | ``"oversized"`` | ``"automotive"``.
            weight_kg: Cargo weight in kilograms.
            distance_km: Total route distance.
            urgency: ``"normal"`` | ``"express"`` | ``"critical"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`LogisticsMultimodalResult`
        """
        payload: dict[str, Any] = {
            "cargo_type": cargo_type,
            "weight_kg": weight_kg,
            "distance_km": distance_km,
            "urgency": urgency,
            "qubits": max(1, int(weight_kg)),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/logistics/multimodal", payload)
        return LogisticsMultimodalResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        """Return logistics module capabilities."""
        return self._t.get("/api/v1/logistics/capabilities")


# ─── Finance ──────────────────────────────────────────────────────────────────

class FinanceModule:
    """
    Quantum portfolio optimization, fraud detection, options pricing,
    fixed income analysis, credit risk, and Monte Carlo VaR.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def optimize_portfolio(
        self,
        assets: int,
        risk_tolerance: float = 0.5,
        performance_priority: str = "balanced",
    ) -> FinancePortfolioResult:
        """
        Optimize portfolio allocation for *assets* financial instruments.

        Args:
            assets: Number of assets (= qubit count).
            risk_tolerance: 0.0 (min risk) … 1.0 (max return).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`FinancePortfolioResult`
        """
        payload: dict[str, Any] = {
            "assets": assets,
            "qubits": assets,
            "risk_tolerance": risk_tolerance,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/finance/portfolio", payload)
        return FinancePortfolioResult.from_dict(data)

    def detect_fraud(
        self,
        transactions: int,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """Raw fraud detection — returns API dict directly."""
        return self._t.post(
            "/api/v1/finance/fraud",
            {"transactions": transactions, "qubits": transactions,
                "performance_priority": performance_priority},
        )

    def blackscholes(
        self,
        spot: float,
        strike: float,
        expiry: float,
        volatility: float,
        risk_free_rate: float = 0.05,
        option_type: str = "call",
        dividend_yield: float = 0.0,
        performance_priority: str = "accuracy",
    ) -> FinanceBSMResult:
        """
        Price options using Black-Scholes-Merton closed-form formula with
        AQOE vol smile correction (+5%).

        Args:
            spot: Current underlying price (S).
            strike: Strike price (K).
            expiry: Time to expiry in years (T).
            volatility: Implied volatility (σ), e.g. 0.25 = 25%.
            risk_free_rate: Risk-free rate (r), e.g. 0.05 = 5%.
            option_type: ``"call"`` | ``"put"`` | ``"straddle"`` | ``"strangle"``.
            dividend_yield: Continuous dividend yield (q).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`FinanceBSMResult` with price + Greeks (Δ Γ ν Θ ρ).
        """
        payload: dict[str, Any] = {
            "spot": spot,
            "strike": strike,
            "expiry": expiry,
            "volatility": volatility,
            "risk_free_rate": risk_free_rate,
            "option_type": option_type,
            "dividend_yield": dividend_yield,
            "qubits": max(1, int(spot)),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/finance/blackscholes", payload)
        return FinanceBSMResult.from_dict(data)

    def fixed_income(
        self,
        face_value: float,
        coupon_rate: float,
        maturity_years: float,
        market_price: float | None = None,
        frequency: int = 2,
        performance_priority: str = "accuracy",
    ) -> FinanceFixedIncomeResult:
        """
        Analyze a fixed income bond (YTM Newton-Raphson solver, Macaulay/Modified
        duration, convexity, DV01, ±100bps sensitivity).

        Args:
            face_value: Bond face value (par).
            coupon_rate: Annual coupon rate, e.g. 0.05 = 5%.
            maturity_years: Years to maturity.
            market_price: Current market price (default: face_value).
            frequency: Coupon payments per year (default: 2 = semi-annual).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`FinanceFixedIncomeResult`
        """
        payload: dict[str, Any] = {
            "face_value": face_value,
            "coupon_rate": coupon_rate,
            "maturity_years": maturity_years,
            "market_price": market_price if market_price is not None else face_value,
            "frequency": frequency,
            "qubits": max(1, int(face_value / 1000)),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/finance/fixed-income", payload)
        return FinanceFixedIncomeResult.from_dict(data)

    def credit_risk(
        self,
        assets: float,
        liabilities: float,
        revenue: float,
        ebit: float,
        retained_earnings: float,
        market_cap: float,
        total_debt: float,
        collateral_type: str = "real_estate",
        performance_priority: str = "accuracy",
    ) -> FinanceCreditRiskResult:
        """
        Score credit risk using Altman Z' model → logistic PD, and Basel III
        LGD/EAD/RWA/Capital calculation.

        Args:
            assets: Total assets.
            liabilities: Total liabilities.
            revenue: Annual revenue.
            ebit: Earnings before interest and taxes.
            retained_earnings: Cumulative retained earnings.
            market_cap: Market capitalization.
            total_debt: Total debt (book value).
            collateral_type: ``"real_estate"`` | ``"equipment"`` | ``"inventory"`` |
                             ``"receivables"`` | ``"unsecured"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`FinanceCreditRiskResult`
        """
        payload: dict[str, Any] = {
            "assets": assets,
            "liabilities": liabilities,
            "revenue": revenue,
            "ebit": ebit,
            "retained_earnings": retained_earnings,
            "market_cap": market_cap,
            "total_debt": total_debt,
            "collateral_type": collateral_type,
            "qubits": max(1, int(assets / 1_000_000)),
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/finance/credit-risk", payload)
        return FinanceCreditRiskResult.from_dict(data)

    def var(
        self,
        positions: list[dict[str, Any]],
        portfolio_value: float = 1_000_000.0,
        horizon_days: int = 1,
        confidence_levels: list[float] | None = None,
        n_simulations: int = 10_000,
        correlation_matrix: list[list[float]] | None = None,
        include_stress_test: bool = True,
        seed: int = 42,
        performance_priority: str = "accuracy",
    ) -> FinanceVaRResult:
        """
        Compute Monte Carlo Value at Risk with Cornish-Fisher expansion,
        Cholesky correlation decomposition, and antithetic variates.

        Args:
            positions: List of dicts with keys:
                ``symbol`` (str), ``weight_pct`` (float),
                ``annual_vol_pct`` (float), ``skewness`` (float, optional),
                ``excess_kurtosis`` (float, optional).
            portfolio_value: Total portfolio value in currency units.
            horizon_days: VaR horizon (1 = daily).
            confidence_levels: List of CL values (default: [0.95, 0.99]).
            n_simulations: Monte Carlo paths (default: 10,000).
            correlation_matrix: N×N correlation matrix for Cholesky decomp.
            include_stress_test: Run 2008 GFC / 2020 COVID / 2022 rate shock.
            seed: Deterministic seed for reproducibility.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`FinanceVaRResult`
        """
        payload: dict[str, Any] = {
            "positions": positions,
            "portfolio_value": portfolio_value,
            "horizon_days": horizon_days,
            "confidence_levels": confidence_levels or [0.95, 0.99],
            "n_simulations": n_simulations,
            "include_stress_test": include_stress_test,
            "seed": seed,
            "qubits": len(positions) * 8,
            "performance_priority": performance_priority,
        }
        if correlation_matrix is not None:
            payload["correlation_matrix"] = correlation_matrix
        data = self._t.post("/api/v1/finance/var", payload)
        return FinanceVaRResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/finance/capabilities")


# ─── Pharma v3.0 ──────────────────────────────────────────────────────────────

class PharmaModule:
    """
    Quantum drug discovery platform with 6 submodules (Pharma v3.0):
    - Screen: Virtual screening with IC50/pIC50/QED/PAINS/reference comparison
    - ADMET: Categorical risk panels (A/D/M/E/T) with verdicts & suggestions
    - PhysChem: pKa, LogS (ESOL), Henderson-Hasselbalch ionization, BCS class
    - Fold: Protein folding with minimum energy & secondary structure
    - VQE: Variational Quantum Eigensolver for ground-state energy
    - Export: CSV/TSV export of screening hits
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def screen_compounds(
        self,
        compounds: list[dict[str, Any]],
        target_protein: str = "ACE2",
        binding_threshold_kcal: float = -7.0,
        include_pains: bool = True,
        reference_compound: dict[str, Any] | None = None,
        performance_priority: str = "accuracy",
    ) -> PharmaScreenResult:
        """
        Screen compound library against target protein using O(1) amplitude amplification.

        Returns hits with IC50, pIC50, QED, potency classification, PAINS alerts,
        Lipinski compliance, and optional reference compound comparison (ΔΔG analysis).

        Args:
            compounds: List of compound dicts with keys:
                ``id`` (str), ``molecular_weight`` (float), ``logp`` (float),
                ``hbd`` (int), ``hba`` (int), ``rotatable_bonds`` (int).
            target_protein: Target protein identifier (e.g., "ACE2", "EGFR", "COX-2").
            binding_threshold_kcal: Binding energy threshold for hits (default: -7.0 kcal/mol).
                More negative = stricter (e.g., -9.0 for high-affinity hits).
            include_pains: Whether to run PAINS alert detection (default: True).
            reference_compound: Optional dict with keys:
                ``name`` (str), ``ic50_nm`` (float), ``binding_energy_kcal`` (float)
                for relative potency comparison.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaScreenResult` with hits list and reference comparison.

        Example:
            >>> result = client.pharma.screen_compounds(
            ...     compounds=[
            ...         {"id": "Ibuprofen", "molecular_weight": 206.3, "logp": 3.97,
            ...          "hbd": 1, "hba": 2, "rotatable_bonds": 4}
            ...     ],
            ...     target_protein="COX-2",
            ...     binding_threshold_kcal=-8.0,
            ...     include_pains=True,
            ...     reference_compound={"name": "Celecoxib", "ic50_nm": 40.0, "binding_energy_kcal": -10.5}
            ... )
            >>> print(f"Found {result.hits_count} hits")
            >>> if result.top_hit:
            ...     print(f"Best: {result.top_hit['id']} (IC50={result.top_hit['ic50_nm']} nM)")
        """
        payload: dict[str, Any] = {
            "compounds": compounds,
            "target_protein": target_protein,
            "binding_threshold_kcal": binding_threshold_kcal,
            "include_pains": include_pains,
            "performance_priority": performance_priority,
        }
        if reference_compound:
            payload["reference_compound"] = reference_compound

        data = self._t.post("/api/v1/pharma/screen", payload)
        return PharmaScreenResult.from_dict(data)

    def admet(
        self,
        compounds: list[dict[str, Any]],
        performance_priority: str = "accuracy",
    ) -> PharmaADMETResult:
        """
        Predict ADMET profile with categorical risk panels for multiple compounds.

        Returns Absorption, Distribution, Metabolism, Excretion, Toxicity panels
        with HIGH/MEDIUM/LOW risk levels, overall verdict (GOOD/FAIR/POOR),
        and actionable improvement suggestions.

        Args:
            compounds: List of compound dicts with keys:
                ``id`` (str), ``molecular_weight`` (float), ``logp`` (float),
                ``hbd`` (int), ``hba`` (int), ``rotatable_bonds`` (int).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaADMETResult` with per-compound ADMET panels.

        Example:
            >>> result = client.pharma.admet(compounds=[
            ...     {"id": "Ibuprofen", "molecular_weight": 206.3, "logp": 3.97,
            ...      "hbd": 1, "hba": 2, "rotatable_bonds": 4},
            ...     {"id": "Aspirin", "molecular_weight": 180.2, "logp": 1.19,
            ...      "hbd": 1, "hba": 4, "rotatable_bonds": 2}
            ... ])
            >>> print(result.get_verdict_summary())  # {'GOOD': 1, 'FAIR': 1, 'POOR': 0}
        """
        payload: dict[str, Any] = {
            "compounds": compounds,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/pharma/admet", payload)
        return PharmaADMETResult.from_dict(data)

    def physchem(
        self,
        compounds: list[dict[str, Any]],
        ph_target: float = 7.4,
        performance_priority: str = "accuracy",
    ) -> PharmaPhysChemResult:
        """
        Profile physicochemical properties: pKa, LogS, ionization states, BCS class.

        Uses QSAR-based pKa prediction, ESOL solubility (Delaney 2004),
        Henderson-Hasselbalch ionization calculations, and BCS classification
        (FDA, Amidon 1995). Includes formulation recommendations.

        Args:
            compounds: List of compound dicts with keys:
                ``id`` (str), ``molecular_weight`` (float), ``logp`` (float),
                ``hbd`` (int), ``hba`` (int), ``rotatable_bonds`` (int).
            ph_target: Target pH for ionization calculations (default: 7.4, physiological).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaPhysChemResult` with pKa, LogS, ionization states.

        Example:
            >>> result = client.pharma.physchem(compounds=[
            ...     {"id": "Aspirin", "molecular_weight": 180.2, "logp": 1.19,
            ...      "hbd": 1, "hba": 4, "rotatable_bonds": 2}
            ... ], ph_target=7.4)
            >>> for r in result.results:
            ...     print(f"{r['id']}: pKa={r['pka_acid']}, LogS={r['logS']}, BCS={r['bcs_class']}")
        """
        payload: dict[str, Any] = {
            "compounds": compounds,
            "ph_target": ph_target,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/pharma/physicochemistry", payload)
        return PharmaPhysChemResult.from_dict(data)

    def fold_protein(
        self,
        sequence: str,
        ph: float = 7.4,
        temperature_k: float = 310.15,
        include_dynamics: bool = False,
        performance_priority: str = "accuracy",
    ) -> PharmaFoldResult:
        """
        Predict protein folding conformation using quantum-inspired optimization.

        Returns minimum energy structure, secondary structure fractions (helix/sheet/coil),
        melting temperature (Tm), radius of gyration (Rg), and pH/temperature corrections.

        Args:
            sequence: Amino acid sequence (1-letter code, e.g., "ACDEFGHIKLMNPQRSTVWY").
                Supports up to 5,000 residues.
            ph: pH for Henderson-Hasselbalch corrections (default: 7.4).
            temperature_k: Temperature in Kelvin (default: 310.15 = 37°C).
            include_dynamics: Whether to run molecular dynamics simulation (slower, default: False).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaFoldResult` with folding metrics.

        Example:
            >>> result = client.pharma.fold_protein(
            ...     sequence="MKTLLILAVLQGSQASATEK",
            ...     ph=7.4,
            ...     temperature_k=310.15
            ... )
            >>> print(f"E_min={result.minimum_energy} kcal/mol, Tm={result.melting_temperature_k}K")
            >>> print(f"Secondary structure: {result.secondary_structure}")
        """
        payload: dict[str, Any] = {
            "sequence": sequence,
            "ph": ph,
            "temperature_k": temperature_k,
            "include_dynamics": include_dynamics,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/pharma/fold", payload)
        return PharmaFoldResult.from_dict(data)

    def vqe(
        self,
        molecule: str,
        basis_set: str = "sto-3g",
        max_iterations: int = 100,
        convergence_threshold: float = 1e-6,
        performance_priority: str = "accuracy",
    ) -> PharmaVQEResult:
        """
        Calculate molecular ground-state energy using Variational Quantum Eigensolver.

        Returns ground-state energy (Hartree/eV), HOMO-LUMO gap, convergence status,
        and molecular orbital analysis. Supports 24 molecules and 3 basis sets.

        Args:
            molecule: Molecule identifier (e.g., "H2O", "CH4", "CO2", "Caffeine").
            basis_set: Quantum chemistry basis set:
                ``"sto-3g"`` (minimal, fastest),
                ``"6-31g"`` (split-valence, balanced),
                ``"cc-pvdz"`` (correlation-consistent, most accurate).
            max_iterations: Maximum VQE optimization iterations (default: 100).
            convergence_threshold: Energy convergence threshold (default: 1e-6 Ha).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaVQEResult` with energy and orbital data.

        Example:
            >>> result = client.pharma.vqe(
            ...     molecule="H2O",
            ...     basis_set="sto-3g",
            ...     max_iterations=100
            ... )
            >>> print(f"E_0={result.ground_state_energy_hartree} Ha")
            >>> print(f"HOMO-LUMO gap={result.homo_lumo_gap} Ha")
            >>> print(f"Converged: {result.converged} in {result.iterations} iterations")
        """
        payload: dict[str, Any] = {
            "molecule": molecule,
            "basis_set": basis_set,
            "max_iterations": max_iterations,
            "convergence_threshold": convergence_threshold,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/pharma/vqe", payload)
        return PharmaVQEResult.from_dict(data)

    def export(
        self,
        hits: list[dict[str, Any]],
        format: str = "csv",
        filename: str = "screening_hits",
        performance_priority: str = "balanced",
    ) -> PharmaExportResult:
        """
        Export screening hits to CSV/TSV format for spreadsheet analysis.

        Contains all 14 columns: ID, binding energy, IC50, pIC50, QED, potency class,
        Lipinski compliance, drug size, oral bioavailability, selectivity index,
        hERG risk, CYP3A4 risk, TPSA, PAINS alerts.

        Args:
            hits: List of hit dicts from screening results (each hit should contain:
                ``id``, ``binding_energy_kcal_mol``, ``ic50_nm``, ``pic50``,
                ``drug_potency_class``, ``qed_score``, ``lipinski_compliant``, etc.).
            format: Export format: ``"csv"`` (comma-separated) or ``"tsv"`` (tab-separated).
            filename: Base filename for export (without extension).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`PharmaExportResult` with file content and metadata.
            Use ``result.save_to_file("output.csv")`` to save to disk.

        Example:
            >>> # After screening
            >>> screen_result = client.pharma.screen_compounds(compounds=[...], target="EGFR")
            >>> export_result = client.pharma.export(
            ...     hits=screen_result.hits,
            ...     format="csv",
            ...     filename="egfr_screening"
            ... )
            >>> export_result.save_to_file("egfr_screening.csv")
            >>> print(f"Exported {export_result.row_count} hits to {export_result.filename}")
        """
        payload: dict[str, Any] = {
            "hits": hits,
            "format": format,
            "filename": filename,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/pharma/export", payload)
        return PharmaExportResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        """Return pharma module capabilities and supported features."""
        return self._t.get("/api/v1/pharma/capabilities")


# ─── Government ───────────────────────────────────────────────────────────────

class GovernmentModule:
    """
    Quantum budget allocation, audit, urban planning, emergency dispatch,
    tax gap analysis, compliance assessment, debt portfolio, RIA, KPI, and procurement.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def optimize_budget(
        self,
        departments: int,
        total_budget: float,
        performance_priority: str = "balanced",
    ) -> GovernmentBudgetResult:
        """Optimize budget allocation across *departments*."""
        payload: dict[str, Any] = {
            "departments": departments,
            "qubits": departments,
            "total_budget": total_budget,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/budget", payload)
        return GovernmentBudgetResult.from_dict(data)

    def emergency_dispatch(
        self,
        units: int,
        incidents: int,
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """Raw emergency dispatch optimization."""
        return self._t.post(
            "/api/v1/government/emergency",
            {"units": units, "incidents": incidents, "qubits": max(units, incidents),
             "performance_priority": performance_priority},
        )

    def tax_gap(
        self,
        n_sectors: int,
        gdp: float,
        tax_system: str = "vat",
        tax_rate: float = 0.20,
        performance_priority: str = "balanced",
    ) -> GovernmentTaxResult:
        """
        Analyze tax revenue gap (IMF/OECD methodology).

        Args:
            n_sectors: Number of economic sectors.
            gdp: Gross domestic product (same currency unit as reporting).
            tax_system: ``"vat"`` | ``"income"`` | ``"corporate"`` |
                        ``"mixed"`` | ``"wealth"``.
            tax_rate: Statutory tax rate (e.g. 0.20 = 20%).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentTaxResult`
        """
        payload: dict[str, Any] = {
            "n_sectors": n_sectors,
            "gdp": gdp,
            "tax_system": tax_system,
            "tax_rate": tax_rate,
            "qubits": n_sectors * 4,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/tax", payload)
        return GovernmentTaxResult.from_dict(data)

    def compliance(
        self,
        agency_name: str,
        jurisdiction: str = "EU",
        agency_type: str = "ministry",
        compliance_level: int = 3,
        performance_priority: str = "accuracy",
    ) -> GovernmentComplianceResult:
        """
        Assess regulatory compliance across GDPR/AML/ISO27001/EU AI Act/NIST/STANAG.

        Args:
            agency_name: Name of the agency or organization.
            jurisdiction: ``"EU"`` | ``"UA"`` | ``"US"`` | ``"UK"`` | etc.
            agency_type: ``"ministry"`` | ``"regulator"`` | ``"municipality"`` |
                         ``"ngo"`` | ``"military"`` | ``"healthcare"``.
            compliance_level: Self-assessed maturity 1-5.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentComplianceResult`
        """
        payload: dict[str, Any] = {
            "agency_name": agency_name,
            "jurisdiction": jurisdiction,
            "agency_type": agency_type,
            "compliance_level": compliance_level,
            "qubits": 6 * 5,  # 6 domains × level
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/compliance", payload)
        return GovernmentComplianceResult.from_dict(data)

    def debt_portfolio(
        self,
        bonds: list[dict[str, Any]],
        gdp: float,
        performance_priority: str = "balanced",
    ) -> GovernmentDebtResult:
        """
        Analyze sovereign debt portfolio (IMF DSA: WAM, WAC, sustainability score).

        Args:
            bonds: List of bond dicts with keys:
                ``face_value``, ``maturity`` (years), ``coupon`` (%),
                ``currency`` (ISO code), ``holder_type``
                (``"domestic"``/``"foreign"``/``"central_bank"``/``"multilateral"``).
            gdp: Country GDP for debt/GDP ratio.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentDebtResult`
        """
        payload: dict[str, Any] = {
            "bonds": bonds,
            "gdp": gdp,
            "qubits": len(bonds) * 4,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/debt", payload)
        return GovernmentDebtResult.from_dict(data)

    def ria(
        self,
        regulation_title: str,
        regulation_type: str,
        impacts: list[dict[str, Any]],
        timeline_years: int = 5,
        discount_rate: float = 0.035,
        ai_systems_affected: bool = False,
        performance_priority: str = "balanced",
    ) -> GovernmentRIAResult:
        """
        Regulatory Impact Assessment (OECD BCR + EU AI Act classification).

        Args:
            regulation_title: Name of the regulation or policy.
            regulation_type: ``"digital"`` | ``"financial"`` | ``"health"`` |
                             ``"security"`` | ``"environmental"`` | ``"social"`` |
                             ``"infrastructure"`` | ``"competition"``.
            impacts: List of sector impact dicts with keys:
                ``sector`` (str), ``affected_entities`` (int),
                ``compliance_cost_m`` (float), ``benefit_estimate_m`` (float).
            timeline_years: Implementation horizon for NPV annuity.
            discount_rate: Social discount rate.
            ai_systems_affected: Whether AI systems are covered (triggers EU AI Act check).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentRIAResult`
        """
        payload: dict[str, Any] = {
            "regulation_title": regulation_title,
            "regulation_type": regulation_type,
            "impacts": impacts,
            "timeline_years": timeline_years,
            "discount_rate": discount_rate,
            "ai_systems_affected": ai_systems_affected,
            "qubits": len(impacts) * 3,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/ria", payload)
        return GovernmentRIAResult.from_dict(data)

    def kpi_dashboard(
        self,
        agencies: list[dict[str, Any]],
        country: str = "Ukraine",
        egdi_target: float = 0.75,
        performance_priority: str = "balanced",
    ) -> GovernmentKPIResult:
        """
        Compute e-Government KPI dashboard (UNDESA EGDI 2024 + DEA efficiency + COFOG).

        Args:
            agencies: List of agency dicts with keys:
                ``name``, ``cofog_code`` (``"01"``–``"10"``),
                ``budget_m``, ``staff_count``, ``services_count``,
                ``avg_processing_days``, ``open_data_score`` (0-100),
                ``services_digital_pct``, ``citizen_satisfaction_0_100``.
            country: Country name for reporting context.
            egdi_target: EGDI index target (UNDESA scale 0-1).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentKPIResult`
        """
        payload: dict[str, Any] = {
            "agencies": agencies,
            "country": country,
            "egdi_target": egdi_target,
            "qubits": len(agencies) * 6,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/kpi", payload)
        return GovernmentKPIResult.from_dict(data)

    def procurement(
        self,
        tenders: list[dict[str, Any]],
        authority: str = "Central Government",
        contract_type: str = "supplies",
        performance_priority: str = "balanced",
    ) -> GovernmentProcurementResult:
        """
        EU Procurement Analytics per Directive 2014/24/EU (MEAT + Alcatel standstill).

        Args:
            tenders: List of tender dicts with keys:
                ``title`` (str), ``value_eur`` (float), ``tenderers`` (int),
                ``publication_in_ojeu`` (bool), ``sole_source`` (bool),
                ``standstill_days`` (int), ``meat_weights`` (dict).
            authority: Contracting authority name.
            contract_type: ``"supplies"`` | ``"services"`` | ``"works"`` |
                           ``"light_services"`` | ``"defence"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`GovernmentProcurementResult`
        """
        payload: dict[str, Any] = {
            "tenders": tenders,
            "authority": authority,
            "contract_type": contract_type,
            "qubits": len(tenders) * 5,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/government/procurement", payload)
        return GovernmentProcurementResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/government/capabilities")


# ─── Defense ──────────────────────────────────────────────────────────────────

class DefenseModule:
    """
    Quantum threat assessment, intelligence analysis, crypto verification,
    PUF authentication, force readiness, STANAG 4586 UCS, ISR fusion, and EW analysis.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def assess_threat(
        self,
        targets: int,
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """Raw threat assessment — returns API dict directly."""
        return self._t.post(
            "/api/v1/defense/threat",
            {"targets": targets, "qubits": targets,
                "performance_priority": performance_priority},
        )

    def puf_auth(
        self,
        challenge_bits: int = 128,
        environment: str = "field",
        classification: str = "SECRET",
        crps: int = 100,
        performance_priority: str = "speed",
    ) -> DefensePUFResult:
        """
        Authenticate via Physical Unclonable Function (STANAG 4774, NIST SP 800-193,
        FIPS 140-3). Returns IFF: FRIEND / UNKNOWN / FOE.

        Args:
            challenge_bits: PUF challenge length in bits (32–256).
            environment: ``"field"`` | ``"garrison"`` | ``"exercise"`` |
                         ``"maritime"`` | ``"arctic"`` | ``"urban"``.
            classification: ``"UNCLASSIFIED"`` | ``"CONFIDENTIAL"`` |
                            ``"SECRET"`` | ``"TOP_SECRET"``.
            crps: Number of challenge-response pairs enrolled.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`DefensePUFResult`
        """
        payload: dict[str, Any] = {
            "challenge_bits": challenge_bits,
            "environment": environment,
            "classification": classification,
            "crps": crps,
            "qubits": challenge_bits * crps,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/defense/puf", payload)
        return DefensePUFResult.from_dict(data)

    def sitrep(
        self,
        units: list[dict[str, Any]],
        threat_level: str = "MEDIUM",
        environment: str = "open",
        performance_priority: str = "speed",
    ) -> DefenseSitRepResult:
        """
        Assess force readiness and mission feasibility (NATO ATP-3.2, FM 6-0, STANAG 2014).

        Args:
            units: List of unit dicts with keys:
                ``name``, ``strength_pct``, ``ammo_pct``, ``fuel_pct``,
                ``comms_pct``, ``medical_pct``.
            threat_level: ``"LOW"`` | ``"MEDIUM"`` | ``"HIGH"`` | ``"CRITICAL"``.
            environment: ``"open"`` | ``"urban"`` | ``"mountain"`` | ``"arctic"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`DefenseSitRepResult`
        """
        payload: dict[str, Any] = {
            "units": units,
            "threat_level": threat_level,
            "environment": environment,
            "qubits": len(units) * 5,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/defense/sitrep", payload)
        return DefenseSitRepResult.from_dict(data)

    def stanag(
        self,
        systems: list[dict[str, Any]],
        performance_priority: str = "accuracy",
    ) -> DefenseSTANAGResult:
        """
        Assess STANAG 4586 Ed.4 UCS LOI (Level of Interoperability) compliance.

        LOI score formula:
            ``loi_norm×0.50 + enc×0.25 + iface×0.25 + iff_bonus − lat_penalty``

        Args:
            systems: List of UCS system dicts with keys:
                ``platform_type``, ``loi_required`` (1-5), ``loi_achieved`` (1-5),
                ``encryption_level`` (``"none"``/``"confidential"``/``"secret"``/``"top_secret"``),
                ``interface_type`` (``"cdl"``/``"link16"``/``"sadl"``/``"ethernet"``/``"serial"``),
                ``latency_ms`` (float), ``iff_certified`` (bool),
                ``proprietary_waveforms`` (bool).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`DefenseSTANAGResult`
        """
        payload: dict[str, Any] = {
            "systems": systems,
            "qubits": len(systems) * 7,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/defense/stanag", payload)
        return DefenseSTANAGResult.from_dict(data)

    def isr_fusion(
        self,
        sensors: list[dict[str, Any]],
        environment: str = "clear",
        performance_priority: str = "accuracy",
    ) -> DefenseISRResult:
        """
        Fuse multi-sensor ISR data via Bayesian independence model.

        Fused P_d = ``1 − Π(1 − Pd_i × env_correction)``
        Env corrections: clear=1.00, urban=0.85, jungle=0.75, night=0.70,
        adverse_weather=0.60, arctic=0.80.

        Args:
            sensors: List of sensor dicts with keys:
                ``sensor_type`` (``"radar"``/``"eo_ir"``/``"sar"``/``"sigint"``/
                ``"humint"``/``"acoustic"``/``"lidar"``/``"hyperspectral"``),
                ``pd`` (probability of detection 0-1),
                ``false_alarm_rate`` (0-1), ``coverage_km2`` (float),
                ``weight`` (relative weight 0-1).
            environment: ``"clear"`` | ``"urban"`` | ``"jungle"`` |
                         ``"night"`` | ``"adverse_weather"`` | ``"arctic"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`DefenseISRResult`
        """
        payload: dict[str, Any] = {
            "sensors": sensors,
            "environment": environment,
            "qubits": len(sensors) * 4,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/defense/isr", payload)
        return DefenseISRResult.from_dict(data)

    def ew_analysis(
        self,
        emitters: list[dict[str, Any]],
        jammer_power_dbm: float = 30.0,
        mission: str = "jamming",
        performance_priority: str = "accuracy",
    ) -> DefenseEWResult:
        """
        Analyze EW spectrum (J/S sigmoid, ELINT value, band classification).

        J/S formula: ``J/S_dB = 10×log₁₀(P_jammer/P_emitter)``
        Effectiveness: ``eff = σ(J/S_dB / 5)`` (LPI/FHSS/DSSS → ×0.50)

        Args:
            emitters: List of emitter signal dicts with keys:
                ``freq_mhz`` (float), ``power_dbm`` (float),
                ``modulation`` (``"am"``/``"fm"``/``"fhss"``/``"dsss"``/``"lpi"``/
                ``"ofdm"``/``"pulse"``),
                ``bandwidth_mhz`` (float), ``is_hostile`` (bool).
            jammer_power_dbm: Jammer power in dBm.
            mission: ``"jamming"`` | ``"elint"`` | ``"deception"`` |
                     ``"direction_finding"`` | ``"cyber_ew"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`DefenseEWResult`
        """
        payload: dict[str, Any] = {
            "emitters": emitters,
            "jammer_power_dbm": jammer_power_dbm,
            "mission": mission,
            "qubits": len(emitters) * 5,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/defense/ew", payload)
        return DefenseEWResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/defense/capabilities")


# ─── Climate ──────────────────────────────────────────────────────────────────

class ClimateModule:
    """
    Climate prediction, ocean turbulence analysis, and urban heat island modeling.
    EU AI Act Article 9 compliance for high-risk early warning systems.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def predict(
        self,
        region: str,
        horizon_hours: int = 72,
        disaster_types: list[str] | None = None,
        resolution_km: float = 5.0,
        confidence_threshold: float = 0.97,
        performance_priority: str = "accuracy",
    ) -> ClimatePredictionResult:
        """
        Run climate prediction and early warning assessment.

        Args:
            region: Geographic region (e.g., ``"gulf_stream"``, ``"caribbean"``).
            horizon_hours: Prediction horizon in hours (1-168).
            disaster_types: List of disaster types (default: hurricane/flood/wildfire).
            resolution_km: Spatial resolution in kilometers.
            confidence_threshold: Confidence threshold (0.0-1.0).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`ClimatePredictionResult`
        """
        if disaster_types is None:
            disaster_types = ["hurricane", "flood", "wildfire"]

        payload: dict[str, Any] = {
            "region": region,
            "horizon_hours": horizon_hours,
            "disaster_types": disaster_types,
            "resolution_km": resolution_km,
            "confidence_threshold": confidence_threshold,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/climate/predict", payload)
        return ClimatePredictionResult.from_dict(data)

    def analyze_ocean_turbulence(
        self,
        latitude: float,
        longitude: float,
        depth_m: float = 100.0,
        time_window_hours: int = 24,
        performance_priority: str = "accuracy",
    ) -> OceanTurbulenceResult:
        """Analyze ocean turbulence for maritime safety and climate modeling."""
        payload: dict[str, Any] = {
            "coordinates": {"latitude": latitude, "longitude": longitude},
            "depth_m": depth_m,
            "time_window_hours": time_window_hours,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/climate/ocean-turbulence", payload)
        return OceanTurbulenceResult.from_dict(data)

    def analyze_urban_heat(
        self,
        latitude: float,
        longitude: float,
        city_area_km2: float = 100.0,
        building_density: float = 0.6,
        vegetation_fraction: float = 0.25,
        performance_priority: str = "balanced",
    ) -> UrbanHeatResult:
        """Model urban heat island effect and propose mitigation strategies."""
        payload: dict[str, Any] = {
            "city_coordinates": {"latitude": latitude, "longitude": longitude},
            "city_area_km2": city_area_km2,
            "building_density": building_density,
            "vegetation_fraction": vegetation_fraction,
            "performance_priority": performance_priority,
        }
        data = self._t.post("/api/v1/climate/urban-heat", payload)
        return UrbanHeatResult.from_dict(data)

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/climate/capabilities")


# ─── Chemistry ────────────────────────────────────────────────────────────────

class ChemistryModule:
    """
    Quantum chemistry: VQE ground-state energy, bond analysis, molecular
    properties, reaction kinetics, and reaction enthalpy.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def vqe(
        self,
        molecule: str,
        basis_set: str = "sto-3g",
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """VQE ground-state energy + HOMO-LUMO gap (24 molecules, 3 basis sets)."""
        return self._t.post("/api/v1/chemistry", {
            "operation": "vqe_compute",
            "molecule": molecule,
            "basis_set": basis_set,
            "performance_priority": performance_priority,
        })

    def bond_analysis(
        self,
        molecule: str,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """Bond length (Å), dissociation energy, bond order, type, hybridization."""
        return self._t.post("/api/v1/chemistry", {
            "operation": "bond_analysis",
            "molecule": molecule,
            "performance_priority": performance_priority,
        })

    def mol_properties(
        self,
        molecule: str,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """Combined EN + VQE → formula, MW, electrons, EN mean, HOMO-LUMO gap."""
        return self._t.post("/api/v1/chemistry", {
            "operation": "mol_properties",
            "molecule": molecule,
            "performance_priority": performance_priority,
        })

    def reaction_kinetics(
        self,
        reactant: str,
        product: str,
        temperature_k: float = 298.15,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """Arrhenius rate constant, half-life, ΔG, activation energy."""
        return self._t.post("/api/v1/chemistry", {
            "operation": "reaction_kinetics",
            "molecule": reactant,
            "product": product,
            "temperature_k": temperature_k,
            "performance_priority": performance_priority,
        })

    def reaction_enthalpy(
        self,
        reactant: str,
        product: str,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """Hess's Law ΔH + ZPE + Gibbs free energy + spontaneity."""
        return self._t.post("/api/v1/chemistry", {
            "operation": "reaction_enthalpy",
            "molecule": reactant,
            "product": product,
            "performance_priority": performance_priority,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/chemistry/capabilities")


# ─── UIT ──────────────────────────────────────────────────────────────────────

class UITModule:
    """
    Universal Inverse Transducer — quantum-inspired inverse design
    for pharma, materials, chemical, defense, and energy domains.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def synthesize(
        self,
        domain: str,
        n_variables: int = 10,
        constraints: list[dict[str, Any]] | None = None,
        performance_priority: str = "accuracy",
    ) -> dict[str, Any]:
        """
        Inverse-design synthesis using G_q = 2ε·cos²(2εθ) gradient.

        Args:
            domain: ``"pharma"`` | ``"materials"`` | ``"chemical"`` |
                    ``"defense"`` | ``"energy"``.
            n_variables: Dimension of the property space.
            constraints: Box constraints ``[{"name":str,"min":float,"max":float}]``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.
        """
        return self._t.post("/api/v1/uit/synthesize", {
            "domain": domain,
            "n_variables": n_variables,
            "constraints": constraints or [],
            "qubits": n_variables * 8,
            "performance_priority": performance_priority,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/uit/capabilities")


# ─── Military ─────────────────────────────────────────────────────────────────

class MilitaryModule:
    """
    Quantum military intelligence: IFF verification, frequency hopping,
    safe route planning, swarm coordination, ECM, and battle damage assessment.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def iff_verify(
        self,
        unit_id: str,
        environment: str = "field",
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """IFF (Identification Friend or Foe) verification."""
        return self._t.post("/api/v1/military/iff/verify", {
            "unit_id": unit_id,
            "environment": environment,
            "performance_priority": performance_priority,
        })

    def safe_route(
        self,
        waypoints: list[dict[str, Any]],
        threat_zones: list[dict[str, Any]] | None = None,
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """Compute threat-avoiding safe route through waypoints."""
        return self._t.post("/api/v1/military/route/safe", {
            "waypoints": waypoints,
            "threat_zones": threat_zones or [],
            "qubits": len(waypoints) * 3,
            "performance_priority": performance_priority,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/military/capabilities")


# ─── Energy ───────────────────────────────────────────────────────────────────

class EnergyModule:
    """
    Quantum energy grid optimization: load balancing, renewable integration,
    fault detection, and frequency monitoring.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def optimize_grid(
        self,
        nodes: int,
        renewable_fraction: float = 0.70,
        performance_priority: str = "balanced",
    ) -> dict[str, Any]:
        """
        Optimize energy grid for *nodes* substations/generators.

        Args:
            nodes: Number of grid nodes (= qubit count).
            renewable_fraction: Target renewable energy share (0.0-1.0).
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.
        """
        return self._t.post("/api/v1/energy/optimize", {
            "nodes": nodes,
            "qubits": nodes,
            "renewable_fraction": renewable_fraction,
            "performance_priority": performance_priority,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/energy/capabilities")


# ─── Sovereign ────────────────────────────────────────────────────────────────

class SovereignModule:
    """
    Sovereign Kit: air-gap threat assessment, hardware provisioning,
    and SPI ring simulation for defense/critical infrastructure.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def assess(
        self,
        threat_level: float = 0.5,
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """O(1) sovereign threat assessment with 4D Lattice det=φx²+y²+z²-w."""
        return self._t.post("/api/v1/sovereign/assess", {
            "threat_level": threat_level,
            "performance_priority": performance_priority,
        })

    def provision(
        self,
        kit_type: str = "field",
        performance_priority: str = "balanced",
    ) -> dict[str, Any]:
        """Provision Sovereign Kit (PUF+AQPU+Ring+Coalition)."""
        return self._t.post("/api/v1/sovereign/kit/provision", {
            "kit_type": kit_type,
            "performance_priority": performance_priority,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/sovereign/capabilities")


# ─── Coalition ────────────────────────────────────────────────────────────────

class CoalitionModule:
    """
    15-agent Digital Specnaz Coalition Orchestrator for multi-domain missions.
    Zero role overlap, SHA-256 chain seal, auto-dissolve after mission.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def execute_alliance(
        self,
        alliance_id: str,
        mission_params: dict[str, Any] | None = None,
        performance_priority: str = "speed",
    ) -> dict[str, Any]:
        """Execute a pre-defined coalition alliance mission."""
        return self._t.post("/api/v1/coalition/alliance/execute", {
            "alliance_id": alliance_id,
            "mission_params": mission_params or {},
            "performance_priority": performance_priority,
        })

    def alliances(self) -> dict[str, Any]:
        """List all available coalition alliances."""
        return self._t.get("/api/v1/coalition/alliances")

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/coalition/capabilities")


# ─── Security ─────────────────────────────────────────────────────────────────

class SecurityModule:
    """
    holomisha 7-agent Digital Specnaz security audit pipeline.
    Agents: SCOUT / GHOST-HUNTER / AEGIS / SENTINEL / INQUISITOR / JUDGE / VALIDATOR.
    Verdicts: SECURE / HARDENED / REVIEW_NEEDED / CRITICAL.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def audit(
        self,
        target_url: str | None = None,
        scan_depth: str = "standard",
        performance_priority: str = "accuracy",
    ) -> SecurityAuditResult:
        """
        Run the 7-agent security audit pipeline.

        Args:
            target_url: API endpoint to audit (default: self-audit of the platform).
            scan_depth: ``"quick"`` | ``"standard"`` | ``"deep"``.
            performance_priority: ``"speed"`` | ``"balanced"`` | ``"accuracy"``.

        Returns:
            :class:`SecurityAuditResult` with verdict + agent findings + SHA-256 proof.
        """
        payload: dict[str, Any] = {
            "scan_depth": scan_depth,
            "performance_priority": performance_priority,
        }
        if target_url:
            payload["target_url"] = target_url
        data = self._t.post("/api/v1/security/audit", payload)
        return SecurityAuditResult.from_dict(data)

    def status(self) -> dict[str, Any]:
        """Return latest security audit status."""
        return self._t.get("/api/v1/security/status")

    # ── Session 55: SpecnazGuard coalition ────────────────────────────────────

    def coalition_status(self) -> dict[str, Any]:
        """
        Get SpecnazGuard coalition status — alliance config, threat patterns,
        thresholds, and recent activations (public endpoint).
        """
        return self._t.get("/api/v1/security/coalition/status")

    def coalition_activate(
        self,
        alliance_id: str = "GUARDIAN_SITE",
        threat_score: float = 0.6,
    ) -> dict[str, Any]:
        """
        Manually activate a SpecnazGuard coalition alliance (requires admin JWT).

        Args:
            alliance_id: ``"GUARDIAN_SITE"`` (threshold 0.5) or
                         ``"SINGULARITY_GUARD"`` (threshold 0.8).
            threat_score: Threat score that triggered the activation [0.0-1.0].
        """
        return self._t.post("/api/v1/security/coalition/activate", {
            "alliance_id": alliance_id,
            "threat_score": threat_score,
        })

    # ── Session 57: Digital Specnaz Intelligence Layer ────────────────────────

    def scan(
        self,
        scan_path: str = ".",
        task_description: str = "Full security audit",
        level: int = 7,
    ) -> dict[str, Any]:
        """
        Run full security scan: NL TeamSelector → TemperHardening → ProofGenerator.

        Args:
            scan_path: Filesystem path to scan.
            task_description: Natural language task description for TeamSelector.
            level: Hardening level 1-8 (7=full TemperHardening, 8=SINGULARITY + PROOF.md).

        Returns:
            Dict with verdict, hardening_report, proof_hash, team, coordination_strength.
        """
        return self._t.post("/api/v1/security/scan", {
            "scan_path": scan_path,
            "task_description": task_description,
            "level": level,
        })

    def hardening_levels(self) -> dict[str, Any]:
        """
        Get all 8 hardening level descriptions (public endpoint).

        Returns dict with levels 1-8: BASIC → SINGULARITY, description, adapters, capabilities.
        """
        return self._t.get("/api/v1/security/hardening/levels")

    def hardening_run(
        self,
        scan_path: str = ".",
        level: int = 5,
    ) -> dict[str, Any]:
        """
        Run TemperHardening pipeline to a specific level.

        Args:
            scan_path: Filesystem path to scan.
            level: Target hardening level 1-8.

        Returns:
            HardeningReport with verdict, proof_hash, level_results, elapsed_ms.
        """
        return self._t.post("/api/v1/security/hardening/run", {
            "scan_path": scan_path,
            "level": level,
        })

    # ── Session 64: Self-Healing API ──────────────────────────────────────────

    def heal(
        self,
        heal_id: str | None = None,
        findings_override: list[dict[str, Any]] | None = None,
        adapter_results: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Run the Self-Healing Pipeline: Judge → Smith → Exorcist via holomisha Ψ.

        Args:
            heal_id: Optional unique ID for this heal session.
            findings_override: Override findings list instead of running live scan.
            adapter_results: Raw adapter scan results to feed to the pipeline.

        Returns:
            Dict with verdict, heal_approved, patches_count, patches_approved,
            patches_rejected, overall_status, proof_chain_root, transport.
        """
        payload: dict[str, Any] = {}
        if heal_id:
            payload["heal_id"] = heal_id
        if findings_override is not None:
            payload["findings_override"] = findings_override
        if adapter_results is not None:
            payload["adapter_results"] = adapter_results
        return self._t.post("/api/v1/security/heal", payload)

    # ── Session 65: INNO-003 Immutable Audit Ledger ───────────────────────────

    def audit_log(
        self,
        limit: int = 50,
        offset: int = 0,
        event_type: str | None = None,
        severity: str | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve entries from the SHA-256 chained immutable audit ledger.

        Args:
            limit: Max entries to return (default 50).
            offset: Pagination offset.
            event_type: Filter by event type (e.g. ``"THREAT_DETECTED"``).
            severity: Filter by severity (``"CRITICAL"``, ``"HIGH"``, ``"MEDIUM"``, ``"LOW"``).

        Returns:
            Dict with entries list, total_count, chain_length.
        """
        params = f"?limit={limit}&offset={offset}"
        if event_type:
            params += f"&event_type={event_type}"
        if severity:
            params += f"&severity={severity}"
        return self._t.get(f"/api/v1/security/audit-log{params}")

    def audit_log_verify(self) -> dict[str, Any]:
        """
        Verify integrity of the entire audit ledger chain (SHA-256 re-derivation).

        Returns:
            Dict with valid (bool), chain_length, broken_at_index (None if valid),
            merkle_root.
        """
        return self._t.get("/api/v1/security/audit-log/verify")

    def audit_log_export(self) -> bytes:
        """
        Export the full audit ledger as NDJSON stream (newline-delimited JSON).

        Returns:
            Raw bytes of NDJSON content for writing to a file.
        """
        return self._t.get_raw("/api/v1/security/audit-log/export")


# ─── Lab ──────────────────────────────────────────────────────────────────────

class LabModule:
    """
    LabAssistant AI agent: NL→API pipeline with 3 modes
    (manual / semi_auto / auto) and PubChem + AlphaFold integration.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def start_session(
        self,
        mode: str = "manual",
        user_level: str = "professional",
    ) -> dict[str, Any]:
        """
        Start a LabAssistant session.

        Args:
            mode: ``"manual"`` (silent expert) | ``"semi_auto"`` (partner) |
                  ``"auto"`` (fully autonomous NL→report).
            user_level: ``"professional"`` | ``"beginner"``.
        """
        return self._t.post("/api/v1/lab/session/start", {
            "mode": mode,
            "user_level": user_level,
        })

    def ask(
        self,
        session_id: str,
        message: str,
    ) -> dict[str, Any]:
        """Send a message to an active LabAssistant session."""
        return self._t.post("/api/v1/lab/ask", {
            "session_id": session_id,
            "message": message,
        })

    def auto_run(
        self,
        goal: str,
        user_level: str = "professional",
    ) -> dict[str, Any]:
        """
        Fully autonomous pipeline: NL goal → PubChem → AQOE → EU AI Act cert → report.

        Args:
            goal: Natural language research goal.
            user_level: ``"professional"`` | ``"beginner"``.
        """
        return self._t.post("/api/v1/lab/auto/run", {
            "goal": goal,
            "user_level": user_level,
        })

    def capabilities(self) -> dict[str, Any]:
        return self._t.get("/api/v1/lab/capabilities")


# ─── Credits ──────────────────────────────────────────────────────────────────

class CreditsModule:
    """
    Quantum Credits pay-as-you-go billing.
    Operations: search ($0.09) / verify ($0.14) / certificate ($49).
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def packages(self) -> dict[str, Any]:
        """List available credit packages (public endpoint, no auth required)."""
        return self._t.get("/api/v1/billing/credits/packages")

    def balance(self) -> dict[str, Any]:
        """Get current credit balance (requires JWT auth)."""
        return self._t.get("/api/v1/billing/credits/balance")

    def estimate(
        self,
        operation: str = "compute",
        count: int = 1,
    ) -> dict[str, Any]:
        """
        Estimate credit cost for an operation.

        Args:
            operation: ``"compute"`` | ``"search"`` | ``"verify"`` | ``"certificate"``.
            count: Number of operations.
        """
        return self._t.get(
            f"/api/v1/billing/credits/estimate?operation={operation}&count={count}"
        )

    def history(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated credit transaction history."""
        return self._t.get(
            f"/api/v1/billing/credits/history?limit={limit}&offset={offset}"
        )


# ─── Module Configuration (PCS) ───────────────────────────────────────────────

class ModuleConfigModule:
    """
    Parameter Configuration System (PCS) — per-user parameter profiles.

    Allows users to save, activate, and manage named parameter sets for each
    industrial module. Admins can also manage platform-wide defaults.

    14 API endpoints under /api/v1/module-config/*

    Priority chain (highest to lowest):
        user profile values → platform defaults → schema defaults

    Supported modules: pharma, logistics, finance, defense, government, chemistry, uit
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    # ── Schema (public, no auth required) ────────────────────────────────────

    def schema_all(self) -> dict[str, Any]:
        """
        Get all ~160 configurable parameters across all 7 modules (public).

        Returns:
            Dict keyed by module name, each containing list of parameter schemas.
        """
        return self._t.get("/api/v1/module-config/schema/all")

    def schema(self, module: str, tier: str | None = None) -> dict[str, Any]:
        """
        Get configurable parameters for a specific module (public).

        Args:
            module: Module name (``"pharma"``, ``"logistics"``, ``"finance"``,
                    ``"defense"``, ``"government"``, ``"chemistry"``, ``"uit"``).
            tier: Optional tier filter (free/starter/professional/enterprise/unlimited).

        Returns:
            List of parameter schemas with type, bounds, allowed_values, is_fixed.
        """
        params = f"?tier={tier}" if tier else ""
        return self._t.get(f"/api/v1/module-config/schema/{module}{params}")

    def schema_endpoint(self, module: str, endpoint: str) -> dict[str, Any]:
        """
        Get parameters for a specific module endpoint (public).

        Args:
            module: Module name.
            endpoint: Endpoint name (e.g. ``"screen"`` for pharma).
        """
        return self._t.get(
            f"/api/v1/module-config/schema/{module}/{endpoint}"
        )

    # ── Profiles (requires JWT auth) ─────────────────────────────────────────

    def list_profiles(self, module: str | None = None) -> dict[str, Any]:
        """
        List all user parameter profiles, optionally filtered by module.

        Args:
            module: Optional module filter.
        """
        if module:
            return self._t.get(f"/api/v1/module-config/profiles/{module}")
        return self._t.get("/api/v1/module-config/profiles")

    def create_profile(
        self,
        module: str,
        name: str,
        description: str = "",
        base_values: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Create a new parameter profile for a module.

        Args:
            module: Module name.
            name: Profile name (e.g. ``"High-sensitivity screen"``).
            description: Optional description.
            base_values: Initial parameter values dict.

        Returns:
            Created profile dict (201).
        """
        return self._t.post(f"/api/v1/module-config/profiles/{module}", {
            "name": name,
            "description": description,
            "base_values": base_values or {},
        })

    def get_profile(self, module: str, profile_id: str) -> dict[str, Any]:
        """Get a specific profile including all its saved values."""
        return self._t.get(
            f"/api/v1/module-config/profiles/{module}/{profile_id}"
        )

    def update_profile(
        self,
        module: str,
        profile_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Update profile metadata (name / description)."""
        payload: dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        return self._t.put(
            f"/api/v1/module-config/profiles/{module}/{profile_id}", payload
        )

    def delete_profile(self, module: str, profile_id: str) -> None:
        """Delete a parameter profile (204 No Content)."""
        self._t.delete(
            f"/api/v1/module-config/profiles/{module}/{profile_id}"
        )

    def activate_profile(
        self, module: str, profile_id: str
    ) -> dict[str, Any]:
        """
        Set a profile as the active default for a module.

        The resolver will use this profile's values in priority tier 1.
        """
        return self._t.post(
            f"/api/v1/module-config/profiles/{module}/{profile_id}/activate",
            {},
        )

    def update_values(
        self,
        module: str,
        profile_id: str,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Save parameter values into a profile.

        Values are validated against schema (type, bounds, allowed_values, is_fixed).
        Returns validation_errors dict if any values are invalid.

        Args:
            module: Module name.
            profile_id: Profile UUID.
            values: Dict of ``{param_key: value}`` (e.g. ``{"pharma.screen.binding_threshold_kcal": -8.0}``).
        """
        return self._t.put(
            f"/api/v1/module-config/profiles/{module}/{profile_id}/values",
            {"values": values},
        )

    # ── Platform defaults (admin) ─────────────────────────────────────────────

    def platform_defaults(self, module: str) -> dict[str, Any]:
        """
        Get platform-wide default overrides for a module (public read).

        Returns admin-configured values that override schema defaults for all users.
        """
        return self._t.get(
            f"/api/v1/module-config/platform-defaults/{module}"
        )

    def set_platform_defaults(
        self,
        module: str,
        overrides: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Set platform-wide parameter defaults for a module (admin JWT required).

        Args:
            module: Module name.
            overrides: Dict of ``{param_key: value}`` to apply platform-wide.
        """
        return self._t.put(
            f"/api/v1/module-config/platform-defaults/{module}",
            {"overrides": overrides},
        )

    def reset_platform_defaults(self, module: str) -> dict[str, Any]:
        """Reset all platform defaults for a module back to schema defaults (admin)."""
        return self._t.post(
            f"/api/v1/module-config/platform-defaults/{module}/reset", {}
        )

    # ── Validation ────────────────────────────────────────────────────────────

    def validate(
        self,
        module: str,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate a set of parameter values against the module schema.

        Args:
            module: Module name.
            values: Dict of ``{param_key: value}`` to validate.

        Returns:
            Dict with ``valid`` (bool), ``validation_errors`` ({param_key: error_msg}),
            ``warnings`` list.
        """
        return self._t.post(
            f"/api/v1/module-config/validate/{module}",
            {"values": values},
        )


# ─── Cryptography ───────────────────────────────────────────────────────────

class CryptographyModule:
    """
    Post-quantum cryptography: NIST FIPS 203/204/205 analysis, certificate
    chain verification, PUF chip fingerprinting, key exchange, and digital
    signatures — all backed by O(1) amplitude computation.
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    def nist_fips_analysis(
        self,
        standard: str = "all",
        qubits: int = 256,
    ) -> NISTFIPSResult:
        """
        Analyze NIST FIPS 203 (ML-KEM), 204 (ML-DSA), 205 (SLH-DSA) standards.

        Args:
            standard: ``"all"``, ``"FIPS 203"``, ``"FIPS 204"``, or ``"FIPS 205"``.
            qubits: Dimensionality parameter N for the amplitude context.

        Returns:
            :class:`NISTFIPSResult` with standards info and classical-vs-PQC comparison.
        """
        payload = {"standard": standard, "qubits": qubits}
        data = self._t.post("/api/v1/crypto/nist-fips", payload)
        return NISTFIPSResult.from_dict(data)

    def cert_verify(self, cert_type: str = "quality") -> CertVerifyResult:
        """
        Verify SHA-256 certificate chain integrity.

        Args:
            cert_type: ``"quality"``, ``"sentinel"``, or ``"firmware"``.

        Returns:
            :class:`CertVerifyResult` with verification status and chain depth.
        """
        data = self._t.post("/api/v1/crypto/cert-verify", {"cert_type": cert_type})
        return CertVerifyResult.from_dict(data)

    def puf_generate(
        self,
        seed: str = "DEADBEEF",
        chip_id: str = "stm32h743",
        count: int = 8,
    ) -> CryptoPUFResult:
        """
        Generate a Physical Unclonable Function (PUF) chip fingerprint.

        Returns:
            :class:`CryptoPUFResult` with the PUF map for hardware authentication.
        """
        payload = {"seed": seed, "chip_id": chip_id, "count": count}
        data = self._t.post("/api/v1/crypto/puf", payload)
        return CryptoPUFResult.from_dict(data)

    def fingerprint_compute(
        self,
        sentinel: str = "math-invariant",
        action: str = "compute",
    ) -> CryptoFingerprintResult:
        """
        Compute a Sentinel SHA-256 fingerprint (Papers #14-#21).

        Args:
            sentinel: ``"math-invariant"``, ``"temperature"``, ``"horner"``,
                ``"poincare"``, or ``"shor"``.

        Returns:
            :class:`CryptoFingerprintResult` with the deterministic fingerprint.
        """
        payload = {"sentinel": sentinel, "action": action}
        data = self._t.post("/api/v1/crypto/fingerprint", payload)
        return CryptoFingerprintResult.from_dict(data)

    def key_exchange(
        self,
        algorithm: str = "ml-kem",
        security_level: int = 3,
        qubits: int = 256,
    ) -> KeyExchangeResult:
        """
        Simulate a post-quantum key exchange (ML-KEM / X25519).

        Returns:
            :class:`KeyExchangeResult` with the derived shared secret.
        """
        payload = {
            "algorithm": algorithm,
            "security_level": security_level,
            "qubits": qubits,
        }
        data = self._t.post("/api/v1/crypto/key-exchange", payload)
        return KeyExchangeResult.from_dict(data)

    def signature_sign(
        self,
        message: str = "A.B.S.O.L.U.T.E. integrity check",
        algorithm: str = "ml-dsa",
        qubits: int = 256,
        level: int = 3,
    ) -> CryptoSignatureResult:
        """
        Sign a message with a post-quantum digital signature (ML-DSA / SLH-DSA).

        Returns:
            :class:`CryptoSignatureResult` with the generated signature.
        """
        payload = {
            "action": "sign",
            "message": message,
            "algorithm": algorithm,
            "qubits": qubits,
            "level": level,
        }
        data = self._t.post("/api/v1/crypto/signature", payload)
        return CryptoSignatureResult.from_dict(data)

    def signature_verify(
        self,
        message: str,
        signature: str,
        algorithm: str = "ml-dsa",
        qubits: int = 256,
        level: int = 3,
        timestamp: str | None = None,
    ) -> CryptoSignatureResult:
        """
        Verify a post-quantum digital signature.

        Returns:
            :class:`CryptoSignatureResult` with ``verified`` set accordingly.
        """
        payload = {
            "action": "verify",
            "message": message,
            "signature": signature,
            "algorithm": algorithm,
            "qubits": qubits,
            "level": level,
        }
        if timestamp:
            payload["timestamp"] = timestamp
        data = self._t.post("/api/v1/crypto/signature", payload)
        return CryptoSignatureResult.from_dict(data)

    def status(self) -> dict[str, Any]:
        """Return cryptography module capabilities and status."""
        return self._t.get("/api/v1/crypto/status")


class ComplianceModule:
    """
    EU AI Act Article 9 assessment/certification (Etap 1-3) plus the
    Pre-Compliance Dry Run Toolkit (Etap 6) — 9 self-audit dry-run checks
    for pharma/biotech/MedTech clients, and Pipeline Drift Audit +
    Engine Consensus. Assistive tooling only: none of these issue an
    official EU AI Act certificate (only a Notified Body may, Article 43)
    or certify GDPR/GxP/robustness compliance -- every response carries
    an explicit legal_note/methodology_note saying so. Mirrors
    ``api/routes/compliance.py`` 1:1 (added 2026-08-22, first SDK to wire
    this router in at all -- see audit/findings/K.md K-69..K-80).
    """

    def __init__(self, transport: "SyncTransport") -> None:
        self._t = transport

    # ─── Etap 1-3: Article 9 assessment/certification ──────────────────────

    def assess(
        self,
        system_id: str,
        domain: str,
        qubits: int = 1023,
        has_logging: bool = True,
        has_human_oversight: bool = True,
        energy_kwh: float = 0.0001,
        description: str | None = None,
    ) -> dict[str, Any]:
        """
        Run an EU AI Act Article 9 risk assessment for an AI system.

        Args:
            system_id: Your system's identifier (1-128 chars).
            domain: AI system domain -- see :meth:`domains` for valid values
                (e.g. ``"pharma"``, ``"finance"``, ``"defense"``).
            qubits: Dimensionality parameter for the amplitude context.
            has_logging: Whether the system logs its decisions.
            has_human_oversight: Whether a human can review/override outputs.
            energy_kwh: Energy consumption estimate for Article 72 reporting.
            description: Optional free-text system description (max 500 chars).

        Returns:
            Assessment result dict with ``assessment_id``, ``risk_level``,
            ``overall_score``, ``compliant``, and per-check breakdown.

        Example:
            >>> result = client.compliance.assess(
            ...     system_id="pharma-screen-v1", domain="pharma")
            >>> print(result["assessment_id"], result["compliant"])
        """
        payload: dict[str, Any] = {
            "system_id": system_id,
            "domain": domain,
            "qubits": qubits,
            "has_logging": has_logging,
            "has_human_oversight": has_human_oversight,
            "energy_kwh": energy_kwh,
        }
        if description:
            payload["description"] = description
        return self._t.post("/api/v1/compliance/article9/assess", payload)

    def report(self, assessment_id: str) -> dict[str, Any]:
        """Retrieve the full Article 9 report for a completed assessment."""
        return self._t.get(f"/api/v1/compliance/article9/report/{assessment_id}")

    def gap_analysis(self, assessment_id: str) -> dict[str, Any]:
        """
        Inventory real coverage against Annex IV (technical documentation,
        Article 11(1)) -- 9 sections, each ``covered``/``partial``/
        ``requires_manufacturer_input``. Requires a prior :meth:`assess` call.
        """
        return self._t.get(f"/api/v1/compliance/article9/gap-analysis/{assessment_id}")

    def certify(
        self,
        system_id: str,
        assessment_id: str,
        include_evidence_package: bool = False,
        include_ai_components: bool = False,
        include_declaration_template: bool = False,
    ) -> dict[str, Any]:
        """
        Issue a compliance certificate (NOT an official EU AI Act
        certificate -- only a Notified Body may issue one, Article 43;
        this is the platform's own internal-control assessment result).

        Args:
            system_id: Same system_id used in :meth:`assess`.
            assessment_id: ID returned from :meth:`assess`.
            include_evidence_package: Attach a structured evidence document
                with an explicit ``legalStatus.isOfficialCertificate: false``.
            include_ai_components: With ``include_evidence_package=True``,
                also attach real held-out accuracy/ROC-AUC for the pharma
                domain's ADMET models (BBB/P-gp/hERG/DILI). Only meaningful
                for ``domain="pharma"``.
            include_declaration_template: Attach a fill-in-the-real-parts
                Annex V declaration-of-conformity template; fields the
                platform can't determine are ``requires_manufacturer_input``,
                never fabricated.
        """
        payload = {
            "system_id": system_id,
            "assessment_id": assessment_id,
            "include_evidence_package": include_evidence_package,
            "include_ai_components": include_ai_components,
            "include_declaration_template": include_declaration_template,
        }
        return self._t.post("/api/v1/compliance/article9/certify", payload)

    def full_package(
        self,
        system_id: str,
        domain: str,
        qubits: int = 1023,
        has_logging: bool = True,
        has_human_oversight: bool = True,
        energy_kwh: float = 0.0001,
        description: str | None = None,
        include_ai_components: bool = False,
    ) -> dict[str, Any]:
        """
        One call instead of three: assess -> gap-analysis -> evidence
        package -> declaration template. 0 new methodology -- composes
        the already-real :meth:`assess`/:meth:`gap_analysis`/:meth:`certify`
        pipeline. Certificate/evidence/declaration fields are ``null`` for
        a non-compliant system; the full Annex IV gap analysis is always
        returned regardless of compliance status.
        """
        payload: dict[str, Any] = {
            "system_id": system_id,
            "domain": domain,
            "qubits": qubits,
            "has_logging": has_logging,
            "has_human_oversight": has_human_oversight,
            "energy_kwh": energy_kwh,
            "include_ai_components": include_ai_components,
        }
        if description:
            payload["description"] = description
        return self._t.post("/api/v1/compliance/article9/full-package", payload)

    def standards(self) -> dict[str, Any]:
        """List all supported compliance standards."""
        return self._t.get("/api/v1/compliance/standards")

    def domains(self) -> dict[str, Any]:
        """List all supported AI system domains for :meth:`assess`."""
        return self._t.get("/api/v1/compliance/domains")

    # ─── Etap 6: Pre-Compliance Dry Run Toolkit ─────────────────────────────

    def pipeline_drift_scan(
        self,
        source_code: str,
        filename: str = "client_pipeline",
        hit_variable_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Static-text scan (never executed/imported) for the "reads a field
        the real AQOE response never has" bug class -- generalizes the
        internal sentinel that already caught this bug 4 times in this
        platform's own integrations (K-55/K-56/K-59/K-65).

        Args:
            source_code: Your pipeline's source, as plain text.
            filename: Descriptive filename for the report.
            hit_variable_names: Variable names to scan for ``<var>.get("field")``
                calls (default: ``["hit", "item", "h"]``).
        """
        payload: dict[str, Any] = {"source_code": source_code, "filename": filename}
        if hit_variable_names:
            payload["hit_variable_names"] = hit_variable_names
        return self._t.post("/api/v1/compliance/pipeline-drift/scan", payload)

    def data_provenance_check(
        self,
        dataset_id: str,
        domain: str,
        design_choices: str | None = None,
        collection_origin_and_purpose: str | None = None,
        preparation_operations: str | None = None,
        data_assumptions: str | None = None,
        availability_quantity_suitability: str | None = None,
        bias_examination: str | None = None,
        bias_mitigation_measures: str | None = None,
        data_gaps_and_solutions: str | None = None,
        quality_attestation: bool | None = None,
        context_characteristics: bool | None = None,
    ) -> dict[str, Any]:
        """
        Structural checklist against the real text of Article 10(2)(a)-(h)
        (free-text sub-points, each an ``Optional[str]`` argument above)
        plus 10(3)/10(4) self-attestation (``quality_attestation``/
        ``context_characteristics``). Flags what's documented vs. missing
        -- does NOT verify truthfulness or legal sufficiency of your answers.

        Args:
            dataset_id: Your identifier for this dataset.
            domain: AI system domain -- see :meth:`domains`.
            design_choices ... data_gaps_and_solutions: free-text answers
                for Article 10(2)(a)-(h); leave ``None`` for "not documented".
            quality_attestation: Article 10(3) self-attestation.
            context_characteristics: Article 10(4) self-attestation.
        """
        payload: dict[str, Any] = {"dataset_id": dataset_id, "domain": domain}
        for key, value in (
            ("design_choices", design_choices),
            ("collection_origin_and_purpose", collection_origin_and_purpose),
            ("preparation_operations", preparation_operations),
            ("data_assumptions", data_assumptions),
            ("availability_quantity_suitability", availability_quantity_suitability),
            ("bias_examination", bias_examination),
            ("bias_mitigation_measures", bias_mitigation_measures),
            ("data_gaps_and_solutions", data_gaps_and_solutions),
            ("quality_attestation", quality_attestation),
            ("context_characteristics", context_characteristics),
        ):
            if value is not None:
                payload[key] = value
        return self._t.post("/api/v1/compliance/data-provenance/check", payload)

    def human_oversight_check(
        self,
        system_id: str,
        domain: str,
        involves_biometric_identification: bool = False,
        monitoring_and_anomaly_detection: str | None = None,
        automation_bias_awareness: str | None = None,
        output_interpretation_capability: str | None = None,
        override_mechanism: str | None = None,
        stop_mechanism: str | None = None,
        two_person_biometric_verification: str | None = None,
    ) -> dict[str, Any]:
        """
        "Sign-off Gates" checklist against the real text of Article 14(4)-(5)
        (Human oversight) -- 6 sub-points, free-text 14(4)(a)-(e) (the
        ``monitoring_and_anomaly_detection`` ... ``stop_mechanism`` args)
        plus conditional 14(5) (``two_person_biometric_verification``),
        marked ``not_applicable`` unless
        ``involves_biometric_identification=True``.

        Args:
            system_id: Your system's identifier.
            domain: AI system domain -- see :meth:`domains`.
            involves_biometric_identification: Set True only if this system
                performs remote biometric identification (Article 14(5)).
        """
        payload: dict[str, Any] = {
            "system_id": system_id,
            "domain": domain,
            "involves_biometric_identification": involves_biometric_identification,
        }
        for key, value in (
            ("monitoring_and_anomaly_detection", monitoring_and_anomaly_detection),
            ("automation_bias_awareness", automation_bias_awareness),
            ("output_interpretation_capability", output_interpretation_capability),
            ("override_mechanism", override_mechanism),
            ("stop_mechanism", stop_mechanism),
            ("two_person_biometric_verification", two_person_biometric_verification),
        ):
            if value is not None:
                payload[key] = value
        return self._t.post("/api/v1/compliance/human-oversight/check", payload)

    def data_bias_check(self, dataset_id: str, smiles: list[str]) -> dict[str, Any]:
        """
        Structural imbalance pre-check for a SMILES dataset (Article
        10(2)(f)): descriptor-distribution outliers (Isolation Forest,
        reused unmodified from ``/pharma/screen-smiles``) + Bemis-Murcko
        scaffold concentration (RDKit). Quantitative signals only -- never
        a verdict on whether the dataset is actually biased.
        """
        payload = {"dataset_id": dataset_id, "smiles": smiles}
        return self._t.post("/api/v1/compliance/data-bias/check", payload)

    def uncertainty_quantification_check(
        self, smiles: str, model: str
    ) -> dict[str, Any]:
        """
        Per-prediction uncertainty for one of the 4 real ADMET RandomForest
        models. Adds ``tree_vote_agreement_pct`` (real % of the ensemble's
        300 trees agreeing with the majority class) + a calibrated
        ``confidence_band`` on top of the ensemble std-dev signal already
        live in ``/pharma/admet-smiles``.

        Args:
            smiles: The compound to check.
            model: One of ``"bbb"``, ``"pgp"``, ``"herg"``, ``"dili"``.
        """
        payload = {"smiles": smiles, "model": model}
        return self._t.post("/api/v1/compliance/uncertainty-quantification/check", payload)

    def audit_trail_check(self, sample_records: list[dict[str, Any]]) -> dict[str, Any]:
        """
        ALCOA+ audit-trail structural pre-check against the real text of
        21 CFR Part 11 Section 11.10(e). Submit a SAMPLE of your log-record
        format (never real production data) -- checks for 4 structural
        markers (attributable/timestamp/action/append-only signal) via
        token-based key-name matching. Known-pattern-only, not a guarantee.
        """
        payload = {"sample_records": sample_records}
        return self._t.post("/api/v1/compliance/audit-trail/check", payload)

    def genomic_sanitizer_check(self, text: str) -> dict[str, Any]:
        """
        Known-pattern residual-identifier pre-check (GDPR Article 9) for a
        genomic/clinical text SAMPLE (FASTA header, CSV row -- never real
        patient data). Scans for email/US-SSN-format/dates/labeled-MRN/
        labeled-name via token-based regex. *** NOT a de-identification
        guarantee *** -- a clean result means no KNOWN pattern was found,
        not that the text is free of identifying information.
        """
        payload = {"text": text}
        return self._t.post("/api/v1/compliance/genomic-sanitizer/check", payload)

    def representation_robustness_check(
        self, smiles: str, model: str, n_variants: int = 10
    ) -> dict[str, Any]:
        """
        Representation-invariance robustness check (real SMILES-enumeration
        methodology, Bjerrum 2017) -- generates N alternate, chemically-
        identical SMILES rewrites of your molecule and reports the spread
        of the model's prediction across them. *** NOT an adversarial
        attack test *** -- tests invariance to how the molecule is spelled
        as text, not robustness to a deliberately crafted perturbation.

        Args:
            smiles: The compound to check.
            model: One of ``"bbb"``, ``"pgp"``, ``"herg"``, ``"dili"``.
            n_variants: Number of alternate SMILES to generate (1-50).
        """
        payload = {"smiles": smiles, "model": model, "n_variants": n_variants}
        return self._t.post("/api/v1/compliance/representation-robustness/check", payload)

    def feature_attribution_check(
        self, smiles: str, model: str, top_k: int = 10
    ) -> dict[str, Any]:
        """
        Global-Importance-Weighted Atom Highlighting (no SHAP dependency):
        takes the Morgan fingerprint bits actually ON in your molecule,
        ranks them by the model's real ``feature_importances_``, maps the
        top-K to real atom/radius environments via RDKit. *** NOT SHAP,
        NOT a true local explanation *** -- reports an explicit
        ``descriptor_importance_residual_pct`` for the part of the model's
        importance that never maps to a specific atom.

        Args:
            smiles: The compound to check.
            model: One of ``"bbb"``, ``"pgp"``, ``"herg"``, ``"dili"``.
            top_k: Number of top-ranked atom highlights to return (1-50).
        """
        payload = {"smiles": smiles, "model": model, "top_k": top_k}
        return self._t.post("/api/v1/compliance/feature-attribution/check", payload)

    def engine_consensus_check(self, n_qubits: int) -> dict[str, Any]:
        """
        Cross-Engine Consensus check: verifies the platform's 3 independent
        O(1) amplitude-engine implementations (Rust Native, WASM Log-Scalar,
        Python fallback) agree within 1e-12 for your specific n_qubits.
        Wraps the platform's own internal, PRODUCTION READY consensus
        probe (already gates this platform's own deployments) -- a
        different kind of Article 15 signal than the ADMET-model checks
        above: tests the core engine's own numerical consistency, not a
        downstream classifier.

        Args:
            n_qubits: The dimensionality your own screening/VQE job uses
                (1 to 5,000,000,000).
        """
        payload = {"n_qubits": n_qubits}
        return self._t.post("/api/v1/compliance/engine-consensus/check", payload)
