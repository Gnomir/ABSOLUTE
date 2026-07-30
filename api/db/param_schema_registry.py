# -*- coding: utf-8 -*-
"""
Parameter Schema Registry — A.B.S.O.L.U.T.E. Session 52

Static registry of all configurable parameters across industrial modules.
Seeded into module_parameter_schemas table on startup (idempotent).

Категорії:
  threshold        — порогові значення класифікацій (starter+)
  scoring_weight   — ваги алгоритмів / scoring functions (professional+)
  algorithm_param  — ітерації, кроки, допуски збіжності (professional+)
  physical_constant — фізичні параметри (НЕ наукові константи, але tunable) (enterprise+)

is_fixed=True — наукові константи (R, T, Avogadro) — тільки для перегляду, admin-only.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional


def _p(
    module: str,
    endpoint: Optional[str],
    param_key: str,
    param_name: str,
    description: str,
    data_type: str,
    default_value: Any,
    min_value: Any = None,
    max_value: Any = None,
    allowed_values: Optional[List] = None,
    unit: Optional[str] = None,
    scientific_ref: Optional[str] = None,
    category: str = "threshold",
    is_fixed: bool = False,
    min_tier: str = "starter",
) -> Dict:
    return {
        "module": module,
        "endpoint": endpoint,
        "param_key": param_key,
        "param_name": param_name,
        "description": description,
        "data_type": data_type,
        "default_value": default_value,
        "min_value": min_value,
        "max_value": max_value,
        "allowed_values": allowed_values,
        "unit": unit,
        "scientific_ref": scientific_ref,
        "category": category,
        "is_fixed": is_fixed,
        "min_tier": min_tier,
    }


# ═══════════════════════════════════════════════════════════════════════
# PHARMA MODULE
# ═══════════════════════════════════════════════════════════════════════

PHARMA_SCHEMA: List[Dict] = [

    # ── Drug Screening ────────────────────────────────────────────────
    _p("pharma", "screen",
       "pharma.screen.default_binding_threshold_kcal_mol",
       "Default Binding Energy Cutoff",
       "Мінімальна енергія зв'язування ΔG для Drug Hit. Нижче = сильніше зв'язування. "
       "Онкологія (кінази): -9.0 до -12.0. Anti-infective: -7.0 до -9.0. CNS: -8.5 до -10.5. "
       "Fragment screening: -5.0 до -7.0.",
       "float", -7.0, -20.0, -3.0, unit="kcal/mol",
       scientific_ref="Kitchen DB (2004) Nature Rev Drug Discov 3:935. Shoichet BK (2004) Nature 432:862.",
       category="threshold", min_tier="starter"),

    _p("pharma", "screen",
       "pharma.screen.qubits_per_compound",
       "Qubits per Compound",
       "Розмірність AQOE простору на одну молекулу при скринінгу. "
       "Вище = більша точність, більше ресурсів. Типово 5 (MW/logP/HBD/HBA/TPSA). "
       "Для 3D-скринінгу збільшіть до 8-10.",
       "int", 5, 3, 20, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("pharma", "screen",
       "pharma.screen.amplitude_multiplier",
       "Binding Energy Amplitude Multiplier",
       "Коефіцієнт масштабування AQOE-амплітуди до енергії зв'язування. "
       "Вище значення = більший динамічний діапазон скорингу. "
       "Змінюйте тільки при калібруванні на відомі ліганди.",
       "float", 12.0, 5.0, 25.0, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("pharma", "screen",
       "pharma.screen.lipinski.max_mw_daltons",
       "Lipinski Rule of 5: Max Molecular Weight",
       "Верхня межа MW для oral bioavailability filter. "
       "Стандарт Ro5: 500 Da. PROTACs/Macrocycles: 1000 Da. Fragment-based: 300 Da. "
       "Beyond-Ro5 (BRo5) сполуки: 700-1200 Da.",
       "float", 500.0, 100.0, 1500.0, unit="Da",
       scientific_ref="Lipinski CA (1997) Adv Drug Deliv Rev 23:3-25.",
       category="threshold", min_tier="starter"),

    _p("pharma", "screen",
       "pharma.screen.lipinski.max_logp",
       "Lipinski Rule of 5: Max LogP",
       "Верхня межа ліпофільності для oral bioavailability. "
       "Стандарт: 5. CNS drugs: ≤ 3 (Pajouhesh 2004). GPCR ліганди: 3-5.",
       "float", 5.0, -2.0, 10.0, unit=None,
       scientific_ref="Lipinski CA (1997) Adv Drug Deliv Rev 23:3-25.",
       category="threshold", min_tier="starter"),

    _p("pharma", "screen",
       "pharma.screen.potency_thresholds.ultra_potent",
       "pIC50 Threshold: ULTRA_POTENT",
       "Мінімальний pIC50 для класу ULTRA_POTENT (IC50 < 1 nM). "
       "Стандарт: 9.0. Для lead optimization: знизити до 8.5.",
       "float", 9.0, 7.0, 12.0, unit="pIC50",
       scientific_ref="Meanwell NA (2011) J Med Chem 54:2529.",
       category="threshold", min_tier="starter"),

    _p("pharma", "screen",
       "pharma.screen.potency_thresholds.potent",
       "pIC50 Threshold: POTENT",
       "Мінімальний pIC50 для класу POTENT (IC50 10-100 nM). "
       "Стандарт: 7.0. Ранній hit finding: 6.0.",
       "float", 7.0, 5.0, 10.0, unit="pIC50",
       category="threshold", min_tier="starter"),

    # ── ADMET ────────────────────────────────────────────────────────
    _p("pharma", "admet",
       "pharma.admet.verdict_thresholds.promising",
       "ADMET Overall Score: PROMISING threshold",
       "Мінімальний загальний ADMET score для вердикту PROMISING. "
       "Стандарт: 0.55 (загальний скринінг). Lead optimization: 0.65. "
       "First-in-class exploratory: 0.45.",
       "float", 0.55, 0.2, 0.9, unit=None,
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.verdict_thresholds.borderline",
       "ADMET Overall Score: BORDERLINE threshold",
       "Мінімальний score для вердикту BORDERLINE (потребує оптимізації). "
       "Нижче = POOR (відхилено).",
       "float", 0.30, 0.1, 0.7, unit=None,
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.caco2.high_threshold",
       "Caco-2 Permeability: HIGH threshold",
       "Поріг Papp для HIGH intestinal permeability. "
       "Стандарт: 0.65 (score). Artursson 1991: Papp > 10 nm/s = добра абсорбція. "
       "Для BCS Class I: збільшіть до 0.75.",
       "float", 0.65, 0.4, 0.95, unit=None,
       scientific_ref="Artursson P (1991) J Pharm Sci 80:838-842.",
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.bbb.tpsa_threshold_angstrom2",
       "BBB Permeability: TPSA Threshold",
       "Максимальна TPSA для класифікації CNS+ (Blood-Brain Barrier permeable). "
       "Стандарт: 90 Å². CNS оптимізований: 60 Å² (Pajouhesh 2004). "
       "Загальний oral: 140 Å².",
       "float", 90.0, 40.0, 160.0, unit="Å²",
       scientific_ref="Pajouhesh H (2004) NeuroRx 1:338-353.",
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.bbb.max_mw_daltons",
       "BBB Permeability: Max MW",
       "Максимальна молекулярна маса для CNS+. "
       "Стандарт: 450 Da. Жорсткий CNS drug-like: 400 Da.",
       "float", 450.0, 200.0, 700.0, unit="Da",
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.herg_risk.high_logp_threshold",
       "hERG Risk: HIGH LogP Threshold",
       "LogP поріг для HIGH hERG cardiotoxicity risk. "
       "Стандарт: 4.5. Менш суворий (early discovery): 5.0. "
       "Дуже суворий (safety-critical): 3.5.",
       "float", 4.5, 2.0, 7.0, unit=None,
       scientific_ref="Sanguinetti MC (2006) Nature 440:463-469.",
       category="threshold", min_tier="starter"),

    _p("pharma", "admet",
       "pharma.admet.overall_weights.caco2",
       "ADMET Overall: Caco-2 Weight",
       "Вага Caco-2 permeability у загальному ADMET score. "
       "Збільшіть для oral drug programs. Зменшіть для IV/topical.",
       "float", 0.8, 0.1, 2.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("pharma", "admet",
       "pharma.admet.overall_weights.herg",
       "ADMET Overall: hERG Weight",
       "Вага hERG risk у загальному ADMET score. "
       "Збільшіть для safety-critical programs (серцеві препарати).",
       "float", 0.9, 0.1, 2.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("pharma", "admet",
       "pharma.admet.overall_weights.ames",
       "ADMET Overall: AMES Mutagenicity Weight",
       "Вага AMES mutagenicity у загальному ADMET score. "
       "1.0 = повна вага (стандарт). Знизьте до 0.5 для non-drug cosmetics.",
       "float", 1.0, 0.1, 2.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    # ── QED Weights ─────────────────────────────────────────────────
    _p("pharma", None,
       "pharma.qed.weights.mw",
       "QED: Molecular Weight Weight",
       "Вага MW у функції QED (Bickerton 2012). "
       "Стандарт: 0.66. Fragment-based: підвищіть до 1.0 (легші молекули бажані). "
       "PROTACs: знизьте до 0.3.",
       "float", 0.66, 0.05, 2.0, unit=None,
       scientific_ref="Bickerton GR (2012) Nature Chem 4:90-98.",
       category="scoring_weight", min_tier="professional"),

    _p("pharma", None,
       "pharma.qed.weights.logp",
       "QED: LogP Weight",
       "Вага ліпофільності у QED. Стандарт: 0.84.",
       "float", 0.84, 0.05, 2.0, unit=None,
       scientific_ref="Bickerton GR (2012) Nature Chem 4:90-98.",
       category="scoring_weight", min_tier="professional"),

    _p("pharma", None,
       "pharma.qed.weights.tpsa",
       "QED: TPSA Weight",
       "Вага TPSA у QED. CNS programs: збільшіть (полярність важлива для BBB).",
       "float", 0.67, 0.05, 2.0, unit=None,
       scientific_ref="Bickerton GR (2012) Nature Chem 4:90-98.",
       category="scoring_weight", min_tier="professional"),

    _p("pharma", None,
       "pharma.qed.gaussian.mw_center",
       "QED Gaussian: MW Center",
       "Центр Gaussian desirability функції для MW. "
       "Стандарт: 335.35 Da (FDA drug median). Fragment libraries: 200 Da. "
       "Macrocycles: 500 Da.",
       "float", 335.35, 100.0, 800.0, unit="Da",
       scientific_ref="Bickerton GR (2012) Nature Chem 4:90-98. FDA approval database median.",
       category="physical_constant", is_fixed=True, min_tier="enterprise"),

    _p("pharma", None,
       "pharma.qed.gaussian.logp_center",
       "QED Gaussian: LogP Center",
       "Центр Gaussian функції для logP. "
       "Стандарт: 2.5 (Rule of 5). CNS: 1.5-2.5. GPCR ліганди: 3.0-4.0.",
       "float", 2.5, -1.0, 6.0, unit=None,
       category="physical_constant", min_tier="enterprise"),

    # ── VQE ─────────────────────────────────────────────────────────
    _p("pharma", "vqe",
       "pharma.vqe.convergence_threshold",
       "VQE Convergence Threshold",
       "Допуск збіжності для VQE (Variational Quantum Eigensolver). "
       "Стандарт: 1e-6 Hartree. Швидкий скринінг: 1e-4. "
       "Публікаційна точність: 1e-8.",
       "float", 1e-6, 1e-10, 1e-3, unit="Hartree",
       scientific_ref="Peruzzo A (2014) Nature Comm 5:4213.",
       category="algorithm_param", min_tier="professional"),

    _p("pharma", "vqe",
       "pharma.vqe.max_iterations",
       "VQE Max Iterations",
       "Максимальна кількість ітерацій оптимізатора VQE. "
       "Стандарт: 100. Для складних молекул (>10 атомів): 200-500.",
       "int", 100, 5, 1000, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("pharma", "fold",
       "pharma.folding.temperature_kelvin",
       "Protein Folding Reference Temperature",
       "Температура для розрахунків folding stability ΔG. "
       "Стандарт: 310.15 K (37°C, фізіологічна). "
       "Термофільні білки: 328-370 K. Кріофільні: 277-283 K.",
       "float", 310.15, 273.15, 400.0, unit="K",
       scientific_ref="Privalov PL (1979) Adv Protein Chem 33:167.",
       category="physical_constant", is_fixed=True, min_tier="enterprise"),
]


# ═══════════════════════════════════════════════════════════════════════
# LOGISTICS MODULE
# ═══════════════════════════════════════════════════════════════════════

LOGISTICS_SCHEMA: List[Dict] = [

    # ── Routing ──────────────────────────────────────────────────────
    _p("logistics", "route",
       "logistics.routing.default_speed_kmh",
       "Default Vehicle Speed",
       "Середня швидкість для розрахунку часу маршруту. "
       "EU motorway: 90-110 km/h. Urban: 30-50 km/h. Rural: 60-80 km/h. "
       "Winter/mountain: 40-60 km/h.",
       "float", 60.0, 5.0, 130.0, unit="km/h",
       category="threshold", min_tier="starter"),

    _p("logistics", "route",
       "logistics.routing.depot_start_time_min",
       "Depot Start Time (minutes from midnight)",
       "Час відправлення з депо в хвилинах від опівночі. "
       "Стандарт: 480 (08:00). Нічна логістика: 1320 (22:00).",
       "int", 480, 0, 1380, unit="min",
       category="threshold", min_tier="starter"),

    _p("logistics", "route",
       "logistics.routing.default_vehicle_capacity_kg",
       "Default Vehicle Capacity",
       "Вантажопідйомність транспортного засобу за замовчуванням. "
       "EU 40t truck payload: 24,000 kg. 18t truck: 14,000 kg. Van: 900 kg.",
       "float", 24000.0, 100.0, 50000.0, unit="kg",
       category="threshold", min_tier="starter"),

    # ── Hours of Service (HoS) ────────────────────────────────────────
    _p("logistics", "route",
       "logistics.hos.max_continuous_driving_min",
       "HoS: Max Continuous Driving",
       "Максимальний безперервний час водіння до обов'язкової перерви. "
       "EU Reg. 561/2006: 270 хв (4.5 год). US FMCSA: 480 хв (8 год).",
       "int", 270, 60, 600, unit="min",
       scientific_ref="EU Regulation 561/2006 Art.7. US 49 CFR 395.3.",
       category="threshold", min_tier="starter"),

    _p("logistics", "route",
       "logistics.hos.mandatory_break_min",
       "HoS: Mandatory Break Duration",
       "Тривалість обов'язкової перерви після max_continuous_driving. "
       "EU: 45 хв. US: 30 хв.",
       "int", 45, 15, 120, unit="min",
       scientific_ref="EU Regulation 561/2006 Art.7.",
       category="threshold", min_tier="starter"),

    _p("logistics", "route",
       "logistics.hos.max_daily_driving_min",
       "HoS: Max Daily Driving",
       "Максимальне денне водіння (нормальний режим). "
       "EU: 540 хв (9 год). Розширений 2×/тиждень: 600 хв (10 год). US: 660 хв.",
       "int", 540, 240, 720, unit="min",
       scientific_ref="EU Regulation 561/2006 Art.6.",
       category="threshold", min_tier="starter"),

    # ── Last-Mile ─────────────────────────────────────────────────────
    _p("logistics", "last_mile",
       "logistics.last_mile.default_speed_kmh",
       "Last-Mile: Default Courier Speed",
       "Швидкість кур'єра для розрахунку last-mile delivery. "
       "Велосипед: 15-20 km/h. Скутер/мотоцикл: 30-50 km/h. Пішки: 5 km/h.",
       "float", 30.0, 3.0, 80.0, unit="km/h",
       category="threshold", min_tier="starter"),

    _p("logistics", "last_mile",
       "logistics.last_mile.default_delivery_window_min",
       "Last-Mile: Default Delivery Window",
       "Ширина вікна доставки за замовчуванням. "
       "Express (2h): 120 хв. Standard (4h): 240 хв. Same-day (8h): 480 хв.",
       "int", 120, 30, 480, unit="min",
       category="threshold", min_tier="starter"),

    _p("logistics", "last_mile",
       "logistics.last_mile.on_time_threshold",
       "Last-Mile: On-Time Delivery Threshold",
       "Мінімальна частка доставок у вікні для оцінки ON_TIME. "
       "Стандарт e-commerce: 0.90 (90%). Premium logistics: 0.95.",
       "float", 0.90, 0.50, 1.0, unit=None,
       category="threshold", min_tier="starter"),

    # ── Multi-modal Weights ───────────────────────────────────────────
    _p("logistics", "multimodal",
       "logistics.multimodal.weight_cost",
       "Multi-modal: Cost Score Weight",
       "Вага вартості при виборі оптимального транспортного режиму. "
       "Стандарт: 0.5. Для budget-constrained: 0.7. Для ESG-first: 0.3.",
       "float", 0.5, 0.0, 1.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("logistics", "multimodal",
       "logistics.multimodal.weight_reliability",
       "Multi-modal: Reliability Score Weight",
       "Вага надійності/on-time delivery при виборі режиму. "
       "Стандарт: 0.3. Для time-sensitive cargo: 0.5.",
       "float", 0.3, 0.0, 1.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("logistics", "multimodal",
       "logistics.multimodal.weight_co2",
       "Multi-modal: CO₂ Score Weight",
       "Вага вуглецевого сліду при виборі режиму. "
       "Стандарт: 0.2. ESG-reporting companies: 0.4.",
       "float", 0.2, 0.0, 1.0, unit=None,
       category="scoring_weight", min_tier="professional"),

    # ── Vehicle Profiles ──────────────────────────────────────────────
    _p("logistics", "cost",
       "logistics.vehicles.van.fuel_l_per_100km",
       "Vehicle: Van Fuel Consumption",
       "Витрати пального фургона. "
       "Типово: 9.5 л/100км. Mercedes Sprinter: 9.8. VW Transporter: 8.5.",
       "float", 9.5, 4.0, 20.0, unit="L/100km",
       category="physical_constant", min_tier="enterprise"),

    _p("logistics", "cost",
       "logistics.vehicles.van.driver_cost_eur_per_h",
       "Vehicle: Van Driver Hourly Cost",
       "Вартість водія фургона за годину (включаючи соцвиплати). "
       "EU мінімум: ~€12-18/год. Західна Європа: €18-25/год.",
       "float", 18.0, 8.0, 60.0, unit="€/h",
       category="physical_constant", min_tier="enterprise"),

    _p("logistics", "cost",
       "logistics.vehicles.truck_40t.fuel_l_per_100km",
       "Vehicle: 40t Truck Fuel Consumption",
       "Витрати пального 40-тонного тягача. "
       "Типово EU: 35 л/100км. Euro 6: 32-38 л. LNG: ~20 кг/100км еквівалент.",
       "float", 35.0, 20.0, 55.0, unit="L/100km",
       category="physical_constant", min_tier="enterprise"),

    # ── Resilience ────────────────────────────────────────────────────
    _p("logistics", "resilience",
       "logistics.resilience.excellent_threshold",
       "Resilience Score: EXCELLENT Threshold",
       "Мінімальний score для EXCELLENT resilience tier. "
       "Стандарт: 0.80. Critical infrastructure (pharma/defense): 0.90.",
       "float", 0.80, 0.5, 1.0, unit=None,
       category="threshold", min_tier="starter"),

    _p("logistics", "resilience",
       "logistics.resilience.critical_threshold",
       "Resilience Score: CRITICAL Threshold",
       "Нижня межа — нижче = CRITICAL (негайне втручання). "
       "Стандарт: 0.40.",
       "float", 0.40, 0.1, 0.7, unit=None,
       category="threshold", min_tier="starter"),
]


# ═══════════════════════════════════════════════════════════════════════
# FINANCE MODULE
# ═══════════════════════════════════════════════════════════════════════

FINANCE_SCHEMA: List[Dict] = [

    # ── Fraud Detection ───────────────────────────────────────────────
    _p("finance", "fraud",
       "finance.fraud.high_amount_threshold",
       "Fraud: High Amount Threshold",
       "Поріг суми транзакції для HIGH risk score. "
       "Стандарт: $10,000. AML reporting: $10,000 (FATF). "
       "Retail fraud: $1,000. Corporate cards: $50,000.",
       "float", 10000.0, 100.0, 10_000_000.0, unit="USD",
       scientific_ref="FATF Recommendation 29 (cash threshold reporting).",
       category="threshold", min_tier="starter"),

    _p("finance", "fraud",
       "finance.fraud.velocity_1h_high",
       "Fraud: 1-hour Transaction Velocity (HIGH)",
       "Кількість транзакцій за 1 годину для HIGH velocity risk. "
       "Стандарт: 5. Corporate accounts: 20. Retail: 3.",
       "int", 5, 1, 100, unit="tx/hour",
       category="threshold", min_tier="starter"),

    _p("finance", "fraud",
       "finance.fraud.sensitivity",
       "Fraud Detection Sensitivity",
       "Загальна чутливість детектора. HIGH = більше false positives, менше missed fraud. "
       "LOW = менше FP, більше missed.",
       "str", "BALANCED", allowed_values=["LOW", "BALANCED", "HIGH"],
       category="threshold", min_tier="starter"),

    # ── Portfolio ─────────────────────────────────────────────────────
    _p("finance", "portfolio",
       "finance.portfolio.risk_free_rate_pct",
       "Portfolio: Risk-Free Rate",
       "Безризикова ставка для розрахунку Sharpe ratio. "
       "US T-bill: 5.25% (2024). EU: 3.5%. Ukraine OVDPs: 7.5-12%.",
       "float", 3.0, 0.0, 25.0, unit="%",
       scientific_ref="Sharpe WF (1966) J Business 39:119-138.",
       category="threshold", min_tier="starter"),

    _p("finance", "portfolio",
       "finance.portfolio.volatility_high_pct",
       "Portfolio Volatility: HIGH Threshold",
       "Поріг волатильності для рейтингу HIGH risk. "
       "Стандарт: 30%. Conservative: 20%. Aggressive/crypto: 50%.",
       "float", 30.0, 5.0, 100.0, unit="%",
       category="threshold", min_tier="starter"),

    _p("finance", "portfolio",
       "finance.portfolio.hhi_concentration_threshold",
       "Portfolio Concentration: HHI Threshold",
       "Поріг Herfindahl-Hirschman Index для recommendation про концентрацію. "
       "Стандарт: 0.25. Суворий diversification: 0.15.",
       "float", 0.25, 0.05, 0.6, unit=None,
       scientific_ref="Herfindahl OC (1950) dissertation; Hirschman AO (1945).",
       category="threshold", min_tier="professional"),

    # ── VaR ───────────────────────────────────────────────────────────
    _p("finance", "var",
       "finance.var.default_confidence_level_pct",
       "VaR: Default Confidence Level",
       "Рівень довіри для розрахунку Value-at-Risk. "
       "BASEL III мінімум: 99%. Internal risk management: 95%. "
       "Ultra-conservative (stress test): 99.9%.",
       "float", 99.0, 90.0, 99.9, unit="%",
       scientific_ref="Basel Committee (2019) FRTB SA-CVA. BCBS d457.",
       category="threshold", min_tier="starter"),

    _p("finance", "var",
       "finance.var.default_simulations",
       "Monte Carlo VaR: Default Simulations",
       "Кількість MC симуляцій за замовчуванням. "
       "Стандарт: 10,000. Швидка оцінка: 1,000. Публікаційна точність: 100,000.",
       "int", 10000, 1000, 100000, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("finance", "var",
       "finance.var.aqoe_fat_tail_premium_pct",
       "VaR: AQOE Fat-Tail Premium",
       "Додаткова премія AQOE-амплітуди для розширення хвоста розподілу. "
       "Стандарт: 5%. Для emerging markets (важкі хвости): 10-15%.",
       "float", 5.0, 0.0, 30.0, unit="%",
       category="algorithm_param", min_tier="professional"),

    # ── Stress Scenarios ──────────────────────────────────────────────
    _p("finance", "var",
       "finance.stress.gfc_equity_shock_pct",
       "Stress Test: 2008 GFC Equity Shock",
       "Ціновий шок акцій для сценарію Global Financial Crisis 2008. "
       "Стандарт: -55% (S&P 500 peak-to-trough). "
       "Для emerging markets: -65 до -70%.",
       "float", -55.0, -90.0, -10.0, unit="%",
       category="threshold", min_tier="professional"),

    _p("finance", "var",
       "finance.stress.covid_equity_shock_pct",
       "Stress Test: 2020 COVID Equity Shock",
       "Ціновий шок для COVID сценарію. Стандарт: -34% (S&P 500 Q1 2020). "
       "Для global portfolio: -30 до -45%.",
       "float", -34.0, -80.0, -5.0, unit="%",
       category="threshold", min_tier="professional"),

    _p("finance", "var",
       "finance.stress.rate_shock_spread_bps",
       "Stress Test: 2022 Rate Shock Credit Spread",
       "Розширення кредитних спредів у сценарії rate shock 2022. "
       "Стандарт: +150 bps. Для high-yield portfolio: +300-500 bps.",
       "float", 150.0, 10.0, 1000.0, unit="bps",
       category="threshold", min_tier="professional"),

    # ── Black-Scholes ─────────────────────────────────────────────────
    _p("finance", "blackscholes",
       "finance.options.aqoe_vol_smile_pct",
       "Black-Scholes: AQOE Vol Smile Correction",
       "Корекція волатильності AQOE для vol smile ефекту. "
       "Стандарт: 5%. Для глибоко ITM/OTM опціонів: 8-12%.",
       "float", 5.0, 0.0, 20.0, unit="%",
       category="algorithm_param", min_tier="professional"),

    # ── Credit Risk ───────────────────────────────────────────────────
    _p("finance", "credit_risk",
       "finance.credit.lgd_unsecured",
       "Credit Risk: LGD — Unsecured",
       "Loss Given Default для незабезпечених кредитів. "
       "BASEL II IRB стандарт: 45-75%. Стандарт: 60%.",
       "float", 0.60, 0.20, 0.99, unit=None,
       scientific_ref="Basel Committee (2004) IRB Approach. BCBS 128.",
       category="threshold", min_tier="starter"),

    _p("finance", "credit_risk",
       "finance.credit.lgd_real_estate",
       "Credit Risk: LGD — Real Estate Collateral",
       "LGD для кредитів під заставу нерухомості. "
       "BASEL II: 35%. Стандарт: 25%.",
       "float", 0.25, 0.05, 0.60, unit=None,
       scientific_ref="Basel Committee (2004) BCBS 128.",
       category="threshold", min_tier="starter"),

    _p("finance", "credit_risk",
       "finance.credit.capital_requirement_pct",
       "Credit Risk: Basel III Capital Requirement",
       "Коефіцієнт вимог до капіталу Pillar 1 (Basel III). "
       "Стандарт: 8% RWA. З буферами: 10.5-13%.",
       "float", 8.0, 4.0, 20.0, unit="%",
       scientific_ref="Basel III (2010) BCBS 189. CRR/CRD IV (EU).",
       category="threshold", min_tier="starter"),

    # ── Fixed Income ──────────────────────────────────────────────────
    _p("finance", "fixed_income",
       "finance.bond.ytm_max_iterations",
       "Bond YTM: Newton-Raphson Max Iterations",
       "Максимальна кількість ітерацій для Newton-Raphson YTM solver. "
       "Стандарт: 100. Для складних embedded options: 500.",
       "int", 100, 10, 1000, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("finance", "fixed_income",
       "finance.bond.ytm_convergence_tolerance",
       "Bond YTM: Convergence Tolerance",
       "Допуск збіжності YTM solver. "
       "Стандарт: 1e-10 (10 знаків після коми). Публікаційна: 1e-12.",
       "float", 1e-10, 1e-15, 1e-6, unit=None,
       category="algorithm_param", min_tier="professional"),
]


# ═══════════════════════════════════════════════════════════════════════
# DEFENSE MODULE
# ═══════════════════════════════════════════════════════════════════════

DEFENSE_SCHEMA: List[Dict] = [

    # ── SitRep ────────────────────────────────────────────────────────
    _p("defense", "sitrep",
       "defense.sitrep.go_threshold",
       "SitRep: GO Readiness Threshold",
       "Мінімальний рівень боєздатності для статусу GO (місія виконується). "
       "NATO ATP-3.2 стандарт: 0.75 (75%). "
       "High-risk missions: підвищіть до 0.85.",
       "float", 0.75, 0.50, 0.99, unit=None,
       scientific_ref="NATO ATP-3.2 Force Readiness. FM 6-0 Commander and Staff Organization.",
       category="threshold", min_tier="starter"),

    _p("defense", "sitrep",
       "defense.sitrep.conditional_threshold",
       "SitRep: CONDITIONAL Readiness Threshold",
       "Мінімальний рівень для CONDITIONAL GO (місія з обмеженнями). "
       "Нижче = NO_GO.",
       "float", 0.50, 0.20, 0.80, unit=None,
       scientific_ref="NATO ATP-3.2.",
       category="threshold", min_tier="starter"),

    _p("defense", "sitrep",
       "defense.sitrep.weights.strength",
       "SitRep Readiness: Strength Weight",
       "Вага особового складу (strength) у загальній боєздатності. "
       "Стандарт: 0.30. Для infantry-heavy operations: 0.40.",
       "float", 0.30, 0.05, 0.60, unit=None,
       scientific_ref="NATO STANAG 2014 Mil Symbols. FM 6-0.",
       category="scoring_weight", min_tier="professional"),

    _p("defense", "sitrep",
       "defense.sitrep.weights.ammunition",
       "SitRep Readiness: Ammunition Weight",
       "Вага боєприпасів у боєздатності. Стандарт: 0.25.",
       "float", 0.25, 0.05, 0.50, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("defense", "sitrep",
       "defense.sitrep.weights.fuel",
       "SitRep Readiness: Fuel Weight",
       "Вага пального (рухливість) у боєздатності. Стандарт: 0.20.",
       "float", 0.20, 0.05, 0.50, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("defense", "sitrep",
       "defense.sitrep.weights.comms",
       "SitRep Readiness: Communications Weight",
       "Вага зв'язку (C2) у боєздатності. Стандарт: 0.15.",
       "float", 0.15, 0.05, 0.40, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("defense", "sitrep",
       "defense.sitrep.threat_penalty.critical",
       "SitRep: CRITICAL Threat Readiness Penalty",
       "Зменшення боєздатності при CRITICAL рівні загрози. "
       "Стандарт: 0.20 (20% penalty).",
       "float", 0.20, 0.05, 0.50, unit=None,
       category="threshold", min_tier="professional"),

    # ── PUF ───────────────────────────────────────────────────────────
    _p("defense", "puf",
       "defense.puf.iff_friend_threshold",
       "PUF IFF: FRIEND Certainty Threshold",
       "Мінімальний рівень достовірності для ідентифікації як FRIEND. "
       "Стандарт: 0.80. Підвищений threat environment: 0.90.",
       "float", 0.80, 0.60, 0.99, unit=None,
       scientific_ref="STANAG 4774 Confidentiality Labelling. NIST SP 800-193.",
       category="threshold", min_tier="starter"),

    _p("defense", "puf",
       "defense.puf.intra_hd_max_pct",
       "PUF: Max Intra-Chip Hamming Distance",
       "Максимальна Hamming Distance між відповідями одного PUF чіпа "
       "(стабільність). Стандарт: 10%. Суворий: 5%.",
       "float", 10.0, 1.0, 25.0, unit="%",
       scientific_ref="Maiti A (2011) IEEE Trans Inf Forensics Security 6:1192.",
       category="threshold", min_tier="professional"),

    # ── STANAG 4586 ───────────────────────────────────────────────────
    _p("defense", "stanag",
       "defense.stanag.nato_certified_threshold",
       "STANAG 4586: NATO CERTIFIED Threshold",
       "Мінімальний compliance score для NATO CERTIFIED статусу. "
       "Стандарт: 0.85. Суворий (critical missions): 0.90.",
       "float", 0.85, 0.70, 0.99, unit=None,
       scientific_ref="STANAG 4586 Edition 4 (2012) UCS Interface Standard.",
       category="threshold", min_tier="professional"),

    _p("defense", "stanag",
       "defense.stanag.latency_penalty_high_ms",
       "STANAG 4586: High Latency Penalty Threshold",
       "Затримка вище якої накладається HIGH latency penalty. "
       "Стандарт: 500 ms. Tactical real-time: 200 ms.",
       "int", 500, 100, 5000, unit="ms",
       scientific_ref="STANAG 4586 Edition 4.",
       category="threshold", min_tier="professional"),

    # ── ISR ───────────────────────────────────────────────────────────
    _p("defense", "isr",
       "defense.isr.low_pd_warning_threshold",
       "ISR: Low Probability of Detection Warning",
       "Поріг Pd нижче якого видається попередження про недостатнє покриття. "
       "Стандарт: 0.70. Critical ISR missions: 0.85.",
       "float", 0.70, 0.30, 0.95, unit=None,
       category="threshold", min_tier="starter"),

    _p("defense", "isr",
       "defense.isr.sensor_synergy.radar",
       "ISR: Radar Sensor Synergy Factor",
       "Ефективність радару у sensor fusion. Базовий: 1.00.",
       "float", 1.00, 0.50, 1.20, unit=None,
       category="scoring_weight", min_tier="professional"),

    _p("defense", "isr",
       "defense.isr.env_correction.adverse_weather",
       "ISR: Adverse Weather Environment Correction",
       "Коефіцієнт корекції Pd при несприятливій погоді. "
       "Стандарт: 0.60. Arctic специфіка: 0.50.",
       "float", 0.60, 0.20, 1.0, unit=None,
       category="physical_constant", min_tier="enterprise"),

    # ── EW ────────────────────────────────────────────────────────────
    _p("defense", "ew",
       "defense.ew.high_effectiveness_threshold",
       "EW: HIGH Effectiveness Threshold",
       "Мінімальне значення jamming effectiveness для оцінки HIGH. "
       "Стандарт: 0.70.",
       "float", 0.70, 0.40, 0.95, unit=None,
       category="threshold", min_tier="starter"),

    _p("defense", "ew",
       "defense.ew.jamming_sigmoid_divisor_db",
       "EW: J/S Sigmoid Divisor",
       "Параметр крутизни J/S ratio sigmoid функції (effectiveness = σ(J/S / divisor)). "
       "Стандарт: 5.0 dB. Суворіша функція: 3.0.",
       "float", 5.0, 1.0, 20.0, unit="dB",
       category="algorithm_param", min_tier="enterprise"),

    # ── Threat Detection ──────────────────────────────────────────────
    _p("defense", "threat",
       "defense.threat.ddos_packets_threshold",
       "Threat: DDoS Packet Rate Threshold",
       "Пакети/сек вище якого класифікується як DDoS attack. "
       "Стандарт: 1,000 pps. Enterprise: 10,000. ISP-level: 1,000,000.",
       "int", 1000, 100, 10_000_000, unit="pps",
       category="threshold", min_tier="starter"),

    _p("defense", "threat",
       "defense.threat.critical_severity_threshold",
       "Threat: CRITICAL Severity Threshold",
       "Score вище якого загроза класифікується як CRITICAL. "
       "Стандарт: 0.80.",
       "float", 0.80, 0.50, 0.99, unit=None,
       category="threshold", min_tier="starter"),
]


# ═══════════════════════════════════════════════════════════════════════
# GOVERNMENT MODULE
# ═══════════════════════════════════════════════════════════════════════

GOVERNMENT_SCHEMA: List[Dict] = [

    # ── Tax ───────────────────────────────────────────────────────────
    _p("government", "tax",
       "government.tax.recovery_factor_base",
       "Tax Gap: Recovery Factor Base",
       "Базова частка виявленого податкового розриву, яку можна відновити. "
       "Стандарт: 40%. Розвинені країни з сильним ФО: 55-65%.",
       "float", 0.40, 0.10, 0.90, unit=None,
       scientific_ref="IMF Technical Note: Revenue Administration Gap Analysis (2017).",
       category="threshold", min_tier="starter"),

    # ── Debt ─────────────────────────────────────────────────────────
    _p("government", "debt",
       "government.debt.sustainability.low_threshold_pct",
       "Debt Sustainability: LOW Risk Threshold",
       "Борг/ВВП нижче якого ризик класифікується як LOW. "
       "IMF/World Bank стандарт: 40% (низький дохід). OECD: 60%.",
       "float", 40.0, 10.0, 80.0, unit="%",
       scientific_ref="IMF World Economic Outlook. World Bank Debt Sustainability Framework.",
       category="threshold", min_tier="starter"),

    _p("government", "debt",
       "government.debt.sustainability.critical_threshold_pct",
       "Debt Sustainability: CRITICAL Risk Threshold",
       "Борг/ВВП вище якого ризик CRITICAL. "
       "Стандарт: 90% (Reinhart & Rogoff 2010). "
       "Для emerging markets: 70%. Японія (виняток): 250%.",
       "float", 90.0, 50.0, 200.0, unit="%",
       scientific_ref="Reinhart CM, Rogoff KS (2010) American Economic Review 100:573-578.",
       category="threshold", min_tier="starter"),

    _p("government", "debt",
       "government.debt.sustainability_weight_debt_gdp",
       "Debt Sustainability Score: Debt/GDP Weight",
       "Коефіцієнт впливу Борг/ВВП на sustainability score. "
       "Формула: score = 100 - debt_gdp × weight_debt - short_pct × weight_short. "
       "Стандарт: 0.5.",
       "float", 0.5, 0.1, 2.0, unit=None,
       scientific_ref="IMF Debt Sustainability Analysis (DSA) methodology.",
       category="scoring_weight", min_tier="professional"),

    # ── RIA ───────────────────────────────────────────────────────────
    _p("government", "ria",
       "government.ria.bcr_score_multiplier",
       "RIA: BCR Score Multiplier",
       "Множник BCR (Benefit-Cost Ratio) у RIA score. "
       "Формула: bcr_score = min(50, BCR × multiplier). "
       "Стандарт: 25. OECD RIA guidelines: BCR≥2 = recommended.",
       "float", 25.0, 5.0, 100.0, unit=None,
       scientific_ref="OECD Regulatory Policy Outlook (2021). Better Regulation Toolbox.",
       category="scoring_weight", min_tier="professional"),

    # ── KPI / EGDI ────────────────────────────────────────────────────
    _p("government", "kpi",
       "government.kpi.egdi_weights.osi",
       "e-Government KPI: Online Services Index Weight",
       "Вага Online Services Index у EGDI (UN E-Government Development Index). "
       "UNDESA стандарт: 0.333.",
       "float", 0.333, 0.1, 0.6, unit=None,
       scientific_ref="UNDESA E-Government Survey 2024. EGDI Methodology.",
       category="scoring_weight", min_tier="professional"),

    _p("government", "kpi",
       "government.kpi.egdi_weights.tti",
       "e-Government KPI: Telecom Infrastructure Index Weight",
       "Вага Telecom Infrastructure Index у EGDI. UNDESA стандарт: 0.333.",
       "float", 0.333, 0.1, 0.6, unit=None,
       scientific_ref="UNDESA E-Government Survey 2024.",
       category="scoring_weight", min_tier="professional"),

    _p("government", "kpi",
       "government.kpi.dea_advanced_threshold",
       "e-Government KPI: DEA ADVANCED Tier Threshold",
       "Мінімальний DEA efficiency score для ADVANCED tier. "
       "Стандарт: 0.7. Для top-tier OECD countries: 0.80.",
       "float", 0.70, 0.40, 0.95, unit=None,
       scientific_ref="Coelli TJ (1995) A Guide to DEAP 2.1. CEPA Working Paper.",
       category="threshold", min_tier="starter"),

    # ── Procurement ───────────────────────────────────────────────────
    _p("government", "procurement",
       "government.procurement.standstill_days",
       "Procurement: Alcatel Standstill Period",
       "Мінімальний standstill period між contract award і підписанням. "
       "EU Dir. 2007/66/EC: 10 calendar days. "
       "UK (post-Brexit): 8 working days.",
       "int", 10, 5, 30, unit="days",
       scientific_ref="EU Directive 2007/66/EC (Alcatel principle). EU Dir. 2014/24/EU Art.89.",
       category="physical_constant", is_fixed=True, min_tier="enterprise"),

    _p("government", "procurement",
       "government.procurement.eu_works_threshold_eur",
       "Procurement: EU Works Contract Threshold",
       "Порогова вартість для EU works contract (обов'язкова публікація OJEU). "
       "Актуальний поріг 2024-2025: €5,538,000.",
       "float", 5_538_000.0, 1_000_000.0, 20_000_000.0, unit="EUR",
       scientific_ref="EU Directive 2014/24/EU. Commission Reg. 2023/2495.",
       category="threshold", min_tier="starter"),

    _p("government", "procurement",
       "government.procurement.meat_weight_price",
       "Procurement MEAT: Price Criterion Weight",
       "Вага ціни у MEAT (Most Economically Advantageous Tender) scoring. "
       "EU Dir. 2014/24/EU: ціна не може бути 100%. Стандарт: 0.40.",
       "float", 0.40, 0.10, 0.80, unit=None,
       scientific_ref="EU Directive 2014/24/EU Art.67.",
       category="scoring_weight", min_tier="professional"),

    # ── Compliance ────────────────────────────────────────────────────
    _p("government", "compliance",
       "government.compliance.domain_weights.gdpr",
       "Compliance: GDPR Domain Weight",
       "Вага GDPR домену в загальному compliance score. "
       "Стандарт: 0.25. Data-heavy agencies: 0.35.",
       "float", 0.25, 0.05, 0.50, unit=None,
       scientific_ref="EU GDPR 2016/679. Art. 32-36 Security/DPA obligations.",
       category="scoring_weight", min_tier="professional"),

    _p("government", "compliance",
       "government.compliance.domain_weights.aml",
       "Compliance: AML Domain Weight",
       "Вага AML (Anti-Money Laundering) у compliance. "
       "Стандарт: 0.20. Фінансові регулятори: 0.35.",
       "float", 0.20, 0.05, 0.50, unit=None,
       scientific_ref="FATF 40 Recommendations. EU AMLD 5/6.",
       category="scoring_weight", min_tier="professional"),
]


# ═══════════════════════════════════════════════════════════════════════
# CHEMISTRY MODULE
# ═══════════════════════════════════════════════════════════════════════

CHEMISTRY_SCHEMA: List[Dict] = [

    _p("chemistry", "vqe_compute",
       "chemistry.vqe.convergence_threshold",
       "VQE Convergence Threshold",
       "Допуск збіжності VQE в одиницях Hartree. "
       "Стандарт: 1e-6. Точний (публікації): 1e-8. Швидкий: 1e-4.",
       "float", 1e-6, 1e-10, 1e-3, unit="Hartree",
       scientific_ref="Peruzzo A (2014) Nature Comm 5:4213.",
       category="algorithm_param", min_tier="professional"),

    _p("chemistry", "reaction_kinetics",
       "chemistry.kinetics.reference_temperature_kelvin",
       "Reaction Kinetics: Reference Temperature",
       "Температура для Arrhenius розрахунків. "
       "Стандарт: 298.15 K (25°C). Промислові реактори: 500-1000 K. "
       "Біохімічні: 310.15 K (37°C).",
       "float", 298.15, 100.0, 2000.0, unit="K",
       scientific_ref="Arrhenius S (1889) Z Phys Chem 4:226.",
       category="physical_constant", min_tier="enterprise"),

    _p("chemistry", "bond_analysis",
       "chemistry.bond.energy_tolerance_kj_mol",
       "Bond Analysis: Energy Tolerance",
       "Допуск для порівняння енергій зв'язку. "
       "Стандарт: 5.0 kJ/mol (~1 kcal/mol). Суворий: 1.0 kJ/mol.",
       "float", 5.0, 0.1, 50.0, unit="kJ/mol",
       category="algorithm_param", min_tier="professional"),

    _p("chemistry", "electronegativity",
       "chemistry.en.polarity_ionic_threshold",
       "Electronegativity: Ionic Bond Threshold",
       "Різниця EN вище якої зв'язок класифікується як IONIC (Pauling scale). "
       "Стандарт Pauling: 1.7. Строгий: 2.0.",
       "float", 1.7, 1.0, 3.0, unit="Pauling",
       scientific_ref="Pauling L (1932) J Am Chem Soc 54:3570.",
       category="threshold", min_tier="starter"),
]


# ═══════════════════════════════════════════════════════════════════════
# UIT MODULE (Universal Inverse Transducer)
# ═══════════════════════════════════════════════════════════════════════

UIT_SCHEMA: List[Dict] = [

    # ── Synthesis Algorithm ───────────────────────────────────────────
    _p("uit", "synthesize",
       "uit.synthesis.max_iterations",
       "UIT Synthesis: Max Iterations",
       "Максимальна кількість ітерацій градієнтного спуску. "
       "Стандарт: 300. Складні багатокомпонентні системи: 1000. "
       "Швидка оцінка: 50.",
       "int", 300, 10, 5000, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("uit", "synthesize",
       "uit.synthesis.convergence_tolerance",
       "UIT Synthesis: Convergence Tolerance",
       "Допуск збіжності оптимізатора UIT. "
       "Стандарт: 1e-3. Точний (публікації): 1e-6. Швидкий: 1e-2.",
       "float", 1e-3, 1e-8, 0.1, unit=None,
       category="algorithm_param", min_tier="professional"),

    _p("uit", "synthesize",
       "uit.synthesis.step_size",
       "UIT Synthesis: Step Size (Learning Rate)",
       "Крок градієнтного спуску α. "
       "Стандарт: 0.015. Для нестабільних систем: 0.005. "
       "Для простих систем: 0.05.",
       "float", 0.015, 0.0001, 0.5, unit=None,
       category="algorithm_param", min_tier="professional"),

    # ── Pharma Domain Bounds ──────────────────────────────────────────
    _p("uit", "synthesize",
       "uit.pharma.mw_bounds.min",
       "UIT Pharma: MW Minimum Bound",
       "Нижня межа простору молекулярної маси для UIT оптимізації. "
       "Стандарт: 50 Da. Fragments: 100 Da.",
       "float", 50.0, 10.0, 300.0, unit="Da",
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.pharma.mw_bounds.max",
       "UIT Pharma: MW Maximum Bound",
       "Верхня межа MW. Стандарт: 900 Da. PROTACs: 1500 Da.",
       "float", 900.0, 300.0, 2000.0, unit="Da",
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.pharma.logp_bounds.min",
       "UIT Pharma: LogP Minimum Bound",
       "Мінімальний logP. Стандарт: -3.0.",
       "float", -3.0, -5.0, 0.0, unit=None,
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.pharma.logp_bounds.max",
       "UIT Pharma: LogP Maximum Bound",
       "Максимальний logP. Стандарт: 8.0. Aggressive: 12.0.",
       "float", 8.0, 2.0, 15.0, unit=None,
       category="threshold", min_tier="starter"),

    # ── Chemical Domain Bounds ────────────────────────────────────────
    _p("uit", "synthesize",
       "uit.chemical.temperature_bounds.min",
       "UIT Chemical: Temperature Minimum",
       "Нижня межа температури для хімічної UIT оптимізації. "
       "Стандарт: 273 K (0°C). Кріогенні: 77 K.",
       "float", 273.0, 77.0, 500.0, unit="K",
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.chemical.temperature_bounds.max",
       "UIT Chemical: Temperature Maximum",
       "Верхня межа температури. Стандарт: 1200 K. "
       "Плазмові реактори: 3000 K.",
       "float", 1200.0, 400.0, 5000.0, unit="K",
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.chemical.pressure_bounds.max",
       "UIT Chemical: Pressure Maximum",
       "Верхня межа тиску. Стандарт: 300 bar. "
       "High-pressure chemistry: 1000 bar.",
       "float", 300.0, 1.0, 3000.0, unit="bar",
       category="threshold", min_tier="starter"),

    _p("uit", "synthesize",
       "uit.chemical.activation_energy_base",
       "UIT Chemical: Activation Energy Base",
       "Базова енергія активації для Arrhenius розрахунків UIT. "
       "Стандарт: 60,000 J/mol. Каталітичні реакції: 20,000-40,000 J/mol.",
       "float", 60000.0, 5000.0, 300000.0, unit="J/mol",
       scientific_ref="Arrhenius S (1889) Z Phys Chem 4:226.",
       category="physical_constant", min_tier="enterprise"),

    # ── Materials Domain ──────────────────────────────────────────────
    _p("uit", "synthesize",
       "uit.materials.hall_petch_constant",
       "UIT Materials: Hall-Petch Constant",
       "Константа Холла-Петча для grain boundary strengthening. "
       "Для сталей: 400-600 MPa·μm^0.5. Алюміній: 50-100. Мідь: 100-200.",
       "float", 400.0, 10.0, 2000.0, unit="MPa·μm^0.5",
       scientific_ref="Hall EO (1951) Proc Phys Soc B 64:747. Petch NJ (1953) J Iron Steel Inst 174:25.",
       category="physical_constant", min_tier="enterprise"),

    _p("uit", "synthesize",
       "uit.materials.carbon_strengthening_mpa_per_pct",
       "UIT Materials: Carbon Strengthening Coefficient",
       "Зміцнення сталі на 1 wt% вуглецю. "
       "Стандарт (ферит): 1500 MPa/wt%. Мартенсит: 3000 MPa/wt%.",
       "float", 1500.0, 100.0, 5000.0, unit="MPa/wt%",
       category="physical_constant", min_tier="enterprise"),
]


# ═══════════════════════════════════════════════════════════════════════
# FULL REGISTRY — all modules combined
# ═══════════════════════════════════════════════════════════════════════

ALL_SCHEMAS: List[Dict] = (
    PHARMA_SCHEMA
    + LOGISTICS_SCHEMA
    + FINANCE_SCHEMA
    + DEFENSE_SCHEMA
    + GOVERNMENT_SCHEMA
    + CHEMISTRY_SCHEMA
    + UIT_SCHEMA
)

# Fast lookup by param_key
SCHEMA_BY_KEY: Dict[str, Dict] = {s["param_key"]: s for s in ALL_SCHEMAS}

# Lookup by module
SCHEMA_BY_MODULE: Dict[str, List[Dict]] = {}
for _s in ALL_SCHEMAS:
    SCHEMA_BY_MODULE.setdefault(_s["module"], []).append(_s)


def get_schema(param_key: str) -> Dict:
    """Return schema entry for a param_key. Raises KeyError if not found."""
    return SCHEMA_BY_KEY[param_key]


def get_module_schema(module: str) -> List[Dict]:
    """Return all schema entries for a module."""
    return SCHEMA_BY_MODULE.get(module, [])


def get_configurable_for_tier(tier: str) -> List[Dict]:
    """Return all parameters accessible at this tier (is_fixed=False)."""
    tier_order = ["free", "starter", "professional", "enterprise", "unlimited"]
    tier_idx = tier_order.index(tier) if tier in tier_order else 0
    return [
        s for s in ALL_SCHEMAS
        if not s["is_fixed"]
        and tier_order.index(s["min_tier"]) <= tier_idx
    ]
