"""
aqoe — O(1) Molecular Intelligence Engine
==========================================

pip install aqoe

Simple, scientist-first API. One import, one function call.

    import aqoe

    hits = aqoe.screen("library.csv", target="COX2", top=50)
    admet = aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")
    result = aqoe.optimize(problem)

    print(hits.cite())   # BibTeX for your paper

Author: Mironov Mykhailo Viktorovych — RealityForge Omega-7 MAXIMA
"""

from aqoe.client import AqoeClient
from aqoe.result import AqoeResult
from aqoe.auth import save_api_key
from aqoe.exceptions import (
    AqoeError,
    AuthenticationError,
    RateLimitError,
    QuotaExceededError,
    AqoeConnectionError,
    InvalidInputError,
)

__version__ = "1.0.0"
__author__ = "Mironov Mykhailo Viktorovych"

# Module-level default client (created on first use)
_default_client: "AqoeClient | None" = None


def _get_client() -> "AqoeClient":
    global _default_client
    if _default_client is None:
        _default_client = AqoeClient()
    return _default_client


def configure(api_key: str, base_url: str | None = None) -> None:
    """Set the default API key (and optionally base URL) for all subsequent calls.

    Args:
        api_key:  Your AQOE API key (aqoe_live_... or aqoe_test_...)
        base_url: Custom API base URL for on-premise deployments

    Example:
        import aqoe
        aqoe.configure("aqoe_live_abc123...")
        hits = aqoe.screen("library.csv", target="COX2")
    """
    global _default_client
    _default_client = AqoeClient(api_key=api_key, base_url=base_url)


def Client(api_key: str | None = None, base_url: str | None = None) -> "AqoeClient":
    """Create a named client for multi-key or multi-environment use.

    Args:
        api_key: Your AQOE API key. Defaults to AQOE_API_KEY environment variable.
        base_url: API base URL. Defaults to https://api.realityforge.io

    Returns:
        AqoeClient instance

    Example:
        client = aqoe.Client(api_key="aqoe_live_...")
        hits = client.screen("library.csv", target="COX2")
    """
    return AqoeClient(api_key=api_key, base_url=base_url)


# ---------------------------------------------------------------------------
# Top-level convenience functions — the main API scientists use
# ---------------------------------------------------------------------------

def screen(
    compounds,
    *,
    target: str = "unknown",
    top: int = 50,
    lipinski: bool = True,
    api_key: str | None = None,
) -> "AqoeResult":
    """Screen a compound library against a protein target.

    Args:
        compounds: SMILES list, pandas DataFrame with 'smiles' column,
                   or path to .csv / .sdf file
        target:    Protein target name (e.g. "COX2", "EGFR", "ACE2")
        top:       Maximum number of hits to return (default 50)
        lipinski:  Pre-filter by Lipinski's Rule of Five (default True)
        api_key:   Override the default API key for this call

    Returns:
        AqoeResult — pandas DataFrame with columns:
            smiles, ic50_nm, pic50, qed_score, herg_risk, cyp3a4_risk,
            drug_size_class, selectivity_index, oral_bioavailability_class
            + .certificate (SHA-256) + .cite() (BibTeX)

    Example:
        hits = aqoe.screen("library.csv", target="COX2", top=50)
        hits.to_csv("hits.csv")
        print(hits.cite())
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.screen(compounds, target=target, top=top, lipinski=lipinski)


def admet(
    smiles: str,
    *,
    api_key: str | None = None,
) -> "AqoeResult":
    """Full classified ADMET profile for a single molecule.

    Args:
        smiles:  SMILES string of the molecule
        api_key: Override the default API key for this call

    Returns:
        AqoeResult with attributes:
            .caco2_class (HIGH/MEDIUM/LOW)
            .bcs_class (I/II/III/IV)
            .bbb_class (CNS+/CNS-)
            .plasma_protein_binding_pct
            .vd_l_kg
            .cyp3a4_risk (LOW/MEDIUM/HIGH)
            .metabolic_stability (HIGH/MEDIUM/LOW)
            .estimated_half_life_h
            .excretion_route (RENAL/HEPATIC/MIXED)
            .herg_risk (LOW/MEDIUM/HIGH)
            .ames_mutagenicity_risk (LOW/MEDIUM/HIGH)
            .hepatotoxicity_risk (LOW/MEDIUM/HIGH)
            .suggestions (list of improvement recommendations)

    Example:
        profile = aqoe.admet("CC(=O)OC1=CC=CC=C1C(=O)O")
        print(profile.bcs_class, profile.half_life_h)
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.admet(smiles)


def vqe(
    molecule: str,
    *,
    basis: str = "sto-3g",
    api_key: str | None = None,
) -> "AqoeResult":
    """Variational Quantum Eigensolver — ground-state energy and HOMO-LUMO gap.

    Args:
        molecule: Molecule name or SMILES (e.g. "H2O", "CH4", "CC(=O)O")
        basis:    Basis set: "sto-3g" | "6-31g" | "cc-pvdz"
        api_key:  Override the default API key for this call

    Returns:
        AqoeResult with:
            .ground_state_energy_hartree
            .homo_lumo_gap_ev
            .num_electrons
            .quantum_engine

    Example:
        e = aqoe.vqe("H2O")
        print(f"H2O HOMO-LUMO gap: {e.homo_lumo_gap_ev:.3f} eV")
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.vqe(molecule, basis=basis)


def optimize(
    problem: dict,
    *,
    module: str = "logistics",
    api_key: str | None = None,
) -> "AqoeResult":
    """O(1) amplitude optimization for any parameter space.

    Args:
        problem: Problem dict (module-specific, see docs)
        module:  "logistics" | "finance" | "government" | "energy"
        api_key: Override the default API key for this call

    Returns:
        AqoeResult with optimization results + .certificate + .cite()

    Example:
        result = aqoe.optimize({
            "locations": [...],
            "n_vehicles": 5,
        }, module="logistics")
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.optimize(problem, module=module)


def health(api_key: str | None = None) -> dict:
    """Check API connectivity and engine status.

    Returns:
        dict with keys: status, engine, version, latency_ms

    Example:
        print(aqoe.health())
        # {"status": "ok", "engine": "rust_native", "version": "1.0.0", "latency_ms": 12}
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.health()


def credits(api_key: str | None = None) -> dict:
    """Check your credit balance and usage.

    Returns:
        dict with keys: balance, used_today, plan, reset_date

    Example:
        print(aqoe.credits())
        # {"balance": 4820, "used_today": 180, "plan": "Lab-Research"}
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.credits()


def route(
    locations: list,
    *,
    n_vehicles: int = 1,
    api_key: str | None = None,
    **kwargs,
) -> "AqoeResult":
    """Vehicle route optimization (VRP/VRPTW).

    Args:
        locations:  List of location dicts with lat/lon (and optionally
                    earliest_min, latest_min, demand_kg, service_time_min)
        n_vehicles: Number of vehicles
        api_key:    Override the default API key
        **kwargs:   Extra fields forwarded to the API (e.g. avg_speed_kmh)

    Returns:
        AqoeResult with routes, schedule, time_window_compliance_pct,
        driver_hos_compliant, capacity_utilisation_pct

    Example:
        result = aqoe.route([
            {"name": "Depot",  "lat": 50.45, "lon": 30.52},
            {"name": "Stop A", "lat": 50.46, "lon": 30.55},
        ], n_vehicles=2)
        print(result.certificate)
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.route(locations, n_vehicles=n_vehicles, **kwargs)


def var(
    positions: list,
    *,
    portfolio_value: float,
    confidence_levels: list | None = None,
    horizon_days: int = 1,
    api_key: str | None = None,
    **kwargs,
) -> "AqoeResult":
    """Monte Carlo Value at Risk with Cornish-Fisher correction.

    Args:
        positions:         List of position dicts (symbol, weight_pct, annual_vol_pct)
        portfolio_value:   Total portfolio value in USD
        confidence_levels: Confidence levels, e.g. [0.95, 0.99] (default)
        horizon_days:      Holding period in days (default 1)
        api_key:           Override the default API key

    Returns:
        AqoeResult with var_95, var_99, cvar_95, cvar_99, stress_scenarios

    Example:
        result = aqoe.var(
            [{"symbol": "AAPL", "weight_pct": 60, "annual_vol_pct": 28}],
            portfolio_value=100_000,
        )
        print(f"VaR 99%: ${result.var_99_usd:,.0f}")
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.var(
        positions,
        portfolio_value=portfolio_value,
        confidence_levels=confidence_levels,
        horizon_days=horizon_days,
        **kwargs,
    )


def bond_analysis(molecule: str, *, api_key: str | None = None) -> "AqoeResult":
    """Bond length, dissociation energy, bond order, and hybridization.

    Args:
        molecule: Molecule name or SMILES (e.g. "H2O", "CH4", "HF")
        api_key:  Override the default API key

    Returns:
        AqoeResult with bond_length_angstrom, bond_energy_kj_mol,
        bond_order, bond_type, hybridization

    Example:
        r = aqoe.bond_analysis("H2O")
        print(r.bond_length_angstrom, r.bond_type)
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.bond_analysis(molecule)


def mol_properties(molecule: str, *, api_key: str | None = None) -> "AqoeResult":
    """Molecular properties: formula, MW, electronegativity, HOMO-LUMO.

    Args:
        molecule: Molecule name or SMILES
        api_key:  Override the default API key

    Returns:
        AqoeResult with formula, molecular_weight, num_electrons,
        electronegativity_mean, homo_lumo_gap_ev, ground_state_energy_hartree

    Example:
        r = aqoe.mol_properties("CH4")
        print(r.formula, r.molecular_weight)
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.mol_properties(molecule)


def benchmark(api_key: str | None = None) -> "AqoeResult":
    """Run a quick benchmark to verify connectivity and engine performance.

    Returns:
        AqoeResult with throughput_ops_sec, latency_ms, engine, complexity

    Example:
        b = aqoe.benchmark()
        print(f"Engine: {b.engine} — {b.throughput_ops_sec:,.0f} ops/sec")
    """
    client = AqoeClient(api_key=api_key) if api_key else _get_client()
    return client.benchmark()


__all__ = [
    # Configuration
    "configure",
    "save_api_key",
    # Factory
    "Client",
    # Pharma
    "screen",
    "admet",
    # Chemistry
    "vqe",
    "bond_analysis",
    "mol_properties",
    # Optimization
    "optimize",
    "route",
    "var",
    # Utilities
    "health",
    "credits",
    "benchmark",
    # Classes
    "AqoeClient",
    "AqoeResult",
    # Exceptions
    "AqoeError",
    "AuthenticationError",
    "RateLimitError",
    "QuotaExceededError",
    "AqoeConnectionError",
    "InvalidInputError",
    "__version__",
]
