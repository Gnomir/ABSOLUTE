"""
A.B.S.O.L.U.T.E. Python SDK v4.0.0
=====================================

O(1) Quantum Amplitude Amplification — official Python client.
19 industrial modules + PCS + expanded security + synergy pipeline + Quantum Credits.

RealityForge Ω-7 MAXIMA
Author: Inventor Mironov Mykhailo Viktorovych

Quick start::

    from absolute_sdk import AbsoluteClient

    client = AbsoluteClient(
        api_url="http://localhost:8000",
        license_key="ABS-PRO-2026-XXXXXXXX",
    )

    # Core compute — O(1) amplitude amplification
    result = client.compute(qubits=1000)
    print(result.probability, result.engine)

    # Industry modules
    route      = client.logistics.optimize_route(nodes=500)
    portfolio  = client.finance.optimize_portfolio(assets=200)
    screen     = client.pharma.screen_compounds(compounds=10_000, target_protein="ACE2")
    budget     = client.government.optimize_budget(departments=50, total_budget=1e9)
    prediction = client.climate.predict(region="gulf_stream", horizon_hours=72)

    # Defense v3.0 — STANAG 4586 / ISR / EW
    stanag = client.defense.stanag(systems=[...])
    isr    = client.defense.isr_fusion(sensors=[...])
    ew     = client.defense.ew_analysis(emitters=[...])

    # Finance v3.0 — Monte Carlo VaR
    var = client.finance.var(positions=[...], portfolio_value=1_000_000)

    # Government v4.0 — COFOG/DEA/EGDI KPI + EU Dir.2014/24
    kpi  = client.government.kpi_dashboard(agencies=[...])
    proc = client.government.procurement(tenders=[...])

    # Synergy pipeline O(1)→O(√N)→EU AI Act
    cert = client.synergy(qubits=1024)

    # Security v4.0 — expanded
    audit      = client.security.audit()
    coalition  = client.security.coalition_status()
    scan       = client.security.scan(".", "Check for SQL injection and secrets")
    heal       = client.security.heal()
    ledger     = client.security.audit_log(limit=100)
    verified   = client.security.audit_log_verify()

    # PCS — Parameter Configuration System
    schemas    = client.module_config.schema("pharma")
    profile_id = client.module_config.create_profile(
        "pharma", "High-sensitivity", base_values={"pharma.screen.binding_threshold_kcal": -9.0}
    )["profile_id"]
    client.module_config.activate_profile("pharma", profile_id)

    # Open AQOE Developer Platform (aqoe_live_* key)
    client = AbsoluteClient(
        api_url="http://localhost:8000",
        developer_key="aqoe_live_abcdef1234567890abcdef1234567890",
    )
"""

from .client import AbsoluteClient, AsyncAbsoluteClient
from .modules import ModuleConfigModule
from .pytorch import AbsoluteOptimizer
from .models import (
    # Core
    AmplitudeResult,
    HealthResult,
    BenchmarkResult,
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
    # Pharma
    PharmaScreenResult,
    PharmaADMETResult,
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
    DialogueMessageResult,
    DialogueReplyResult,
)
from .exceptions import (
    AbsoluteError,
    AuthenticationError,
    LicenseError,
    RateLimitError,
    ServerError,
    ConnectionError as AbsoluteConnectionError,
)

__version__ = "4.0.0"

__all__ = [
    # Clients
    "AbsoluteClient",
    "AsyncAbsoluteClient",
    "AbsoluteOptimizer",
    "ModuleConfigModule",
    # Core models
    "AmplitudeResult",
    "HealthResult",
    "BenchmarkResult",
    # Logistics models
    "LogisticsRouteResult",
    "LogisticsCostResult",
    "LogisticsMultimodalResult",
    # Finance models
    "FinancePortfolioResult",
    "FinanceBSMResult",
    "FinanceFixedIncomeResult",
    "FinanceCreditRiskResult",
    "FinanceVaRResult",
    # Pharma models
    "PharmaScreenResult",
    "PharmaADMETResult",
    # Government models
    "GovernmentBudgetResult",
    "GovernmentTaxResult",
    "GovernmentComplianceResult",
    "GovernmentDebtResult",
    "GovernmentRIAResult",
    "GovernmentKPIResult",
    "GovernmentProcurementResult",
    # Defense models
    "DefensePUFResult",
    "DefenseSitRepResult",
    "DefenseSTANAGResult",
    "DefenseISRResult",
    "DefenseEWResult",
    # Climate models
    "ClimatePredictionResult",
    "OceanTurbulenceResult",
    "UrbanHeatResult",
    # Cross-cutting models
    "SynergyResult",
    "SecurityAuditResult",
    "DialogueMessageResult",
    "DialogueReplyResult",
    # Exceptions
    "AbsoluteError",
    "AuthenticationError",
    "LicenseError",
    "RateLimitError",
    "ServerError",
    "AbsoluteConnectionError",
]
