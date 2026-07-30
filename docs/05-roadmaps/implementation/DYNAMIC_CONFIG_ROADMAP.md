# Dynamic Configuration Management System — Roadmap
## A.B.S.O.L.U.T.E. Industrial Modules Parameter Control

**Author:** Chief Architect  
**Date:** 19 травня 2026  
**Status:** ACTIVE — Implementation Plan  
**Version:** 1.0

---

## 1. EXECUTIVE SUMMARY

Аудит виявив **500+ жорстко закодованих параметрів** у 8 промислових модулях. Вчені не можуть адаптувати розрахунки до свого дослідницького контексту без змін вихідного коду. Ця дорожня карта описує **Parameter Configuration System (PCS)** — єдину систему управління параметрами, яка охоплює всі модулі платформи.

**Стан інфраструктури:**
- ✅ `IndustrialModuleConfig` (models.py) — DB модель для зберігання input_parameters
- ✅ `ParameterHistory` (models.py) — DB модель для аудит-логу
- ✅ `ConfigManager` (db/config_manager.py) — система для rate limits / qubit limits
- ❌ Немає схеми параметрів (parameter schema registry)
- ❌ Немає API для керування профілями параметрів
- ❌ Немає UI для вчених
- ❌ Модулі не читають параметри з DB, тільки hardcoded

---

## 2. AUDIT RESULTS — HARDCODED PARAMETERS BY MODULE

### 2.1 Фармацевтика (pharma.py) — 200+ параметрів

#### Категорія A: Наукові константи (НЕЗМІННІ)
| Параметр | Значення | Джерело |
|----------|----------|---------|
| `_RT_KCAL` | 0.6162 kcal/mol | R×T при 310.15K (37°C) |
| `_RT_LN10` | 1.4189 kcal/mol | RT·ln(10) |
| `HARTREE_TO_EV` | 27.2114 | NIST константа |

#### Категорія B: Порогові значення (КОНФІГУРОВАНІ для вчених)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| pIC50 ULTRA_POTENT | ≥ 9.0 | `pharma.screen.potency_thresholds.ultra_potent` |
| pIC50 POTENT | ≥ 7.0 | `pharma.screen.potency_thresholds.potent` |
| hERG HIGH logP | > 4.5 | `pharma.admet.herg_risk.high_logp_threshold` |
| Binding energy default cutoff | -7.0 kcal/mol | `pharma.screen.default_binding_threshold_kcal_mol` |
| Lipinski MW | ≤ 500 Da | `pharma.screen.lipinski.max_mw_daltons` |
| ADMET PROMISING | > 0.55 | `pharma.admet.verdict_thresholds.promising` |
| Caco-2 HIGH | ≥ 0.65 | `pharma.admet.caco2.high_threshold` |
| BBB TPSA limit | < 90 Å² | `pharma.admet.bbb.tpsa_threshold_angstrom2` |

#### Категорія C: Ваги алгоритмів (КОНФІГУРОВАНІ для різних наукових задач)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| QED ваги (Bickerton 2012) | [0.66, 0.84, 0.55, 0.59, 0.63, 0.67] | `pharma.qed.weights.[mw,logp,hbd,hba,rotb,tpsa]` |
| QED MW Gaussian center | 335.35 Da | `pharma.qed.gaussian.mw_center` |
| QED logP Gaussian center | 2.5 | `pharma.qed.gaussian.logp_center` |
| ADMET scoring weights | Caco2×0.8/hERG×0.9/AMES×1.0/Hep×0.9 | `pharma.admet.overall_weights.*` |
| ESOL коефіцієнт | 0.16; -0.63; -0.0062; +0.066 | `pharma.physchem.esol_coefficients.*` |

#### Категорія D: Алгоритмічні параметри (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Amplitude multiplier | 12.0 | `pharma.screen.amplitude_multiplier` |
| Qubits per compound | 5 | `pharma.screen.qubits_per_compound` |
| VQE max iterations | 5-20 | `pharma.vqe.max_iterations` |
| VQE convergence tolerance | 1e-6 | `pharma.vqe.convergence_threshold` |
| Temperature for protein folding | 310.15 K | `pharma.folding.temperature_kelvin` |

---

### 2.2 Логістика (logistics.py) — 100+ параметрів

#### Категорія B: Порогові значення (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Швидкість за замовчуванням | 60 км/год | `logistics.routing.default_speed_kmh` |
| Початок дня | 480 хв (08:00) | `logistics.routing.depot_start_time_min` |
| Пропускна здатність транспортного засобу | 24,000 кг | `logistics.routing.default_vehicle_capacity_kg` |
| Безперервне водіння (HoS) | 270 хв | `logistics.hos.max_continuous_driving_min` |
| Обов'язковий відпочинок (HoS) | 45 хв | `logistics.hos.mandatory_break_min` |
| Денне водіння макс. | 540 хв | `logistics.hos.max_daily_driving_min` |
| Швидкість останньої милі | 30 км/год | `logistics.last_mile.default_speed_kmh` |
| Вікно доставки | 120 хв | `logistics.last_mile.default_delivery_window_min` |

#### Категорія C: Ваги алгоритмів (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Мультимодальна вага вартості | 0.5 | `logistics.multimodal.weight_cost` |
| Мультимодальна вага надійності | 0.3 | `logistics.multimodal.weight_reliability` |
| Мультимодальна вага CO₂ | 0.2 | `logistics.multimodal.weight_co2` |
| Резилієнтність EXCELLENT | ≥ 0.8 | `logistics.resilience.excellent_threshold` |
| На час доставки | 0.9 | `logistics.last_mile.on_time_threshold` |

#### Категорія D: Профілі транспортних засобів (КОНФІГУРОВАНІ — ключові для бізнесу)
| Профіль | Паливо (л/100км) | Водій (€/год) | CO₂ (кг/л) | Параметр конфігурації |
|---------|-----------------|----------------|------------|----------------------|
| van | 9.5 | 18.0 | 2.31 | `logistics.vehicles.van.*` |
| electric_van | ~5.5 kWh-eq | 18.0 | 0.0 | `logistics.vehicles.electric_van.*` |
| truck_40t | 35.0 | 26.0 | 2.64 | `logistics.vehicles.truck_40t.*` |
| Toll EU_motorway (van) | 0.06 €/км | — | — | `logistics.toll_rates.eu_motorway.van` |

---

### 2.3 Фінанси (finance.py) — 100+ параметрів

#### Категорія B: Порогові значення (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Поріг HIGH транзакції | > $10,000 | `finance.fraud.high_amount_threshold` |
| Швидкість 1год HIGH | > 5 | `finance.fraud.velocity_1h_high` |
| Нічні операції | < 5h або > 22h | `finance.fraud.night_hour_start/end` |
| Risk-free rate | 3.0% | `finance.portfolio.risk_free_rate_pct` |
| HIGH волатильність портфеля | ≥ 30% | `finance.var.portfolio_volatility_high_pct` |
| Стрес-тест 2008 GFC шок | -55% | `finance.stress.gfc_equity_shock_pct` |
| Стрес-тест 2020 COVID шок | -34% | `finance.stress.covid_equity_shock_pct` |
| Стрес-тест 2022 шок | -20% | `finance.stress.rate_shock_equity_shock_pct` |

#### Категорія C: Ваги алгоритмів (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Altman Z' коефіцієнти | [0.717, 0.847, 3.107, 0.420, 0.998] | `finance.credit.altman_z_coefficients.*` |
| LGD по заставі (real estate) | 0.25 | `finance.credit.lgd_by_collateral.real_estate` |
| Capital requirement Basel III | 8% | `finance.credit.capital_requirement_pct` |
| MC симуляцій за замовчуванням | 10,000 | `finance.var.default_simulations` |
| AQOE fat-tail premium | 5% | `finance.var.aqoe_fat_tail_premium_pct` |

#### Категорія D: Алгоритмічні параметри (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| YTM max iterations | 100 | `finance.bond.ytm_max_iterations` |
| YTM convergence | 1e-10 | `finance.bond.ytm_convergence_tolerance` |
| Рівні довіри VaR | [95%, 99%] | `finance.var.confidence_levels` |

---

### 2.4 Оборона (defense.py) — 80+ параметрів

#### Категорія B: Порогові значення (КОНФІГУРОВАНІ, захищені tier)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| GO readiness | ≥ 0.75 | `defense.sitrep.go_threshold` |
| IFF FRIEND | ≥ 0.80 | `defense.puf.iff_friend_threshold` |
| PUF Intra-HD | ≤ 10% | `defense.puf.intra_hd_max_pct` |
| NATO CERTIFIED | ≥ 0.85 | `defense.stanag.nato_certified_threshold` |
| ISR Low Pd warning | < 0.70 | `defense.isr.low_pd_warning_threshold` |
| EW HIGH effectiveness | ≥ 0.70 | `defense.ew.high_effectiveness_threshold` |
| DDoS threshold | > 1,000 пакетів/сек | `defense.threat.ddos_packets_threshold` |

#### Категорія C: Ваги алгоритмів (КОНФІГУРОВАНІ, тільки enterprise)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| SitRep: вага сили | 0.30 | `defense.sitrep.weights.strength` |
| SitRep: вага боєприпасів | 0.25 | `defense.sitrep.weights.ammunition` |
| SitRep: вага пального | 0.20 | `defense.sitrep.weights.fuel` |
| STANAG: LOI вага | 0.50 | `defense.stanag.weights.loi` |
| ISR: Pd вага | 0.50 | `defense.isr.intelligence_weights.pd` |
| EW: J/S sigmoid divisor | 5.0 dB | `defense.ew.jamming_sigmoid_divisor_db` |

---

### 2.5 Уряд (government.py) — 50+ параметрів

#### Категорія B: Порогові значення (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Боргове навантаження LOW | < 40% | `government.debt.sustainability.low_threshold_pct` |
| Боргове навантаження CRITICAL | ≥ 90% | `government.debt.sustainability.critical_threshold_pct` |
| BCR SCORE max | BCR×25 (capped 50) | `government.ria.bcr_score_multiplier` |
| Standstill period | 10 днів | `government.procurement.standstill_days` |
| EU works threshold | €5,538,000 | `government.procurement.eu_works_threshold_eur` |
| DEA performance ADVANCED | ≥ 0.7 | `government.kpi.dea_advanced_threshold` |
| EGDI ваги | [0.333, 0.333, 0.334] | `government.kpi.egdi_weights.[osi,tti,hci]` |
| Gap risk recovery factor | 0.40 + amp×0.30 | `government.tax.recovery_factor_base` |

#### Категорія C: Ваги алгоритмів (КОНФІГУРОВАНІ)
| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Compliance GDPR вага | 0.25 | `government.compliance.domain_weights.gdpr` |
| Compliance AML вага | 0.20 | `government.compliance.domain_weights.aml` |
| Sustainability formula | 100 − debt_gdp×0.5 − short_pct×0.3 | `government.debt.sustainability_formula_weights.*` |

---

### 2.6 Хімія / UIT (chemistry.py, uit.py) — 50+ параметрів

| Параметр | Поточне значення | Параметр конфігурації |
|----------|-----------------|----------------------|
| Temp реакції (Chemical domain) | 273–1200 K | `uit.chemical.temperature_range.[min,max]` |
| Тиск реакції | 0.1–300 bar | `uit.chemical.pressure_range.[min,max]` |
| Activation energy base | 60,000 J/mol | `uit.chemical.activation_energy_base` |
| Max iterations synthesis | 300 | `uit.synthesis.max_iterations` |
| Convergence tolerance | 1e-3 | `uit.synthesis.convergence_tolerance` |
| Step size (learning rate) | 0.015 | `uit.synthesis.step_size` |
| Hall-Petch constant | 400.0 MPa·μm^0.5 | `uit.materials.hall_petch_constant` |
| UIT Pharma: MW range | [50, 900] Da | `uit.pharma.mw_bounds.[min,max]` |

---

## 3. АРХІТЕКТУРА СИСТЕМИ — Parameter Configuration System (PCS)

### 3.1 Трирівнева модель конфігурації

```
┌─────────────────────────────────────────────────────────────────┐
│                 TIER 1: SYSTEM DEFAULTS                         │
│     Hardcoded у config/constants.py + module source code        │
│     Тільки admin може змінити через ConfigManager               │
│     Приклад: хімічні константи, AQOE engine параметри           │
└───────────────────────────┬─────────────────────────────────────┘
                            │ fallback
┌───────────────────────────▼─────────────────────────────────────┐
│                TIER 2: PLATFORM DEFAULTS                        │
│     PostgreSQL: module_parameter_defaults table                 │
│     Admin налаштовує через /admin/ecosystem                     │
│     Приклад: Lipinski MW=500, Confidence level=95%              │
└───────────────────────────┬─────────────────────────────────────┘
                            │ per-user override
┌───────────────────────────▼─────────────────────────────────────┐
│              TIER 3: USER PROFILES (новий)                      │
│     PostgreSQL: module_parameter_profiles + values              │
│     Вчений зберігає named profiles                              │
│     Приклад: "Oncology CNS Screen", "EU Carbon Stress Test"     │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 Схема бази даних (нові таблиці)

#### Таблиця 1: `module_parameter_schemas`
Реєстр усіх конфігуровних параметрів — що існує, які обмеження.

```sql
CREATE TABLE module_parameter_schemas (
    id              SERIAL PRIMARY KEY,
    module          VARCHAR(50) NOT NULL,        -- pharma, logistics, finance, defense, government, chemistry, uit
    endpoint        VARCHAR(100),                -- screen, admet, var, sitrep, NULL = module-wide
    param_key       VARCHAR(200) NOT NULL,       -- 'pharma.screen.default_binding_threshold_kcal_mol'
    param_name      VARCHAR(200) NOT NULL,       -- Human-readable: "Default Binding Energy Cutoff"
    description     TEXT,                        -- Scientific explanation
    data_type       VARCHAR(20) NOT NULL,        -- float, int, bool, string, enum, json_list
    default_value   JSONB NOT NULL,              -- System default value
    min_value       JSONB,                       -- Validation minimum (null = no limit)
    max_value       JSONB,                       -- Validation maximum
    allowed_values  JSONB,                       -- For enum types: ["val1","val2"]
    unit            VARCHAR(50),                 -- Scientific unit: 'kcal/mol', 'Da', '%', 'km/h'
    scientific_ref  VARCHAR(500),                -- Publication reference (Bickerton 2012, Lipinski 1997)
    category        VARCHAR(50) NOT NULL,        -- scoring_weight, threshold, algorithm_param, physical_constant
    is_fixed        BOOLEAN DEFAULT FALSE,       -- TRUE = never allow user changes (scientific constant)
    min_tier        VARCHAR(20) DEFAULT 'free',  -- Minimum tier to configure: free/starter/professional/enterprise
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(module, param_key)
);

CREATE INDEX idx_schema_module ON module_parameter_schemas(module);
CREATE INDEX idx_schema_endpoint ON module_parameter_schemas(module, endpoint);
CREATE INDEX idx_schema_category ON module_parameter_schemas(category);
```

#### Таблиця 2: `module_parameter_profiles`
Named profile (набір параметрів) для конкретного вченого.

```sql
CREATE TABLE module_parameter_profiles (
    id              SERIAL PRIMARY KEY,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    module          VARCHAR(50) NOT NULL,
    profile_name    VARCHAR(200) NOT NULL,       -- "Oncology CNS Screen", "EU Carbon Stress Test"
    description     TEXT,
    is_default      BOOLEAN DEFAULT FALSE,       -- One default per user per module
    is_shared       BOOLEAN DEFAULT FALSE,       -- Share with team/org
    license_tier    VARCHAR(20),                 -- Tier at time of creation
    endpoint_scope  VARCHAR(100),                -- NULL = all module endpoints, specific = only one
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, module, profile_name)
);

CREATE INDEX idx_profiles_user_module ON module_parameter_profiles(user_id, module);
CREATE INDEX idx_profiles_default ON module_parameter_profiles(user_id, module, is_default);
```

#### Таблиця 3: `module_parameter_values`
Конкретні значення параметрів у профілі.

```sql
CREATE TABLE module_parameter_values (
    id              SERIAL PRIMARY KEY,
    profile_id      INTEGER NOT NULL REFERENCES module_parameter_profiles(id) ON DELETE CASCADE,
    schema_id       INTEGER NOT NULL REFERENCES module_parameter_schemas(id),
    param_key       VARCHAR(200) NOT NULL,
    value           JSONB NOT NULL,              -- Actual value (typed per schema data_type)
    validation_ok   BOOLEAN DEFAULT TRUE,
    set_at          TIMESTAMPTZ DEFAULT NOW(),
    set_by          VARCHAR(200),                -- User email
    UNIQUE(profile_id, param_key)
);

CREATE INDEX idx_values_profile ON module_parameter_values(profile_id);
CREATE INDEX idx_values_key ON module_parameter_values(profile_id, param_key);
```

#### Таблиця 4: `module_parameter_defaults` (platform-level)
Admin-керовані платформенні дефолти, які перевизначають hardcoded.

```sql
CREATE TABLE module_parameter_defaults (
    id          SERIAL PRIMARY KEY,
    schema_id   INTEGER NOT NULL REFERENCES module_parameter_schemas(id) UNIQUE,
    param_key   VARCHAR(200) NOT NULL UNIQUE,
    value       JSONB NOT NULL,
    changed_by  VARCHAR(200),
    changed_at  TIMESTAMPTZ DEFAULT NOW()
);
```

> **Примітка:** `ParameterHistory` вже існує в models.py і покриває аудит-лог змін.

### 3.3 Resolver — ядро системи

```python
# api/utils/param_resolver.py

class ParamResolver:
    """
    Resolves parameter values through 3-tier priority chain:
    1. User's active profile (if exists for this module)
    2. Platform defaults (admin-configured)
    3. Hardcoded system defaults (fallback)

    Usage in a module endpoint:
        params = await ParamResolver.resolve(
            request, module="pharma", endpoint="screen"
        )
        threshold = params.get("pharma.screen.default_binding_threshold_kcal_mol", -7.0)
    """
    _schema_cache: Dict[str, dict] = {}  # In-memory schema cache
    _default_cache: Dict[str, Any] = {}  # Platform defaults cache
    _cache_ttl: int = 300  # 5 minutes

    @classmethod
    async def resolve(
        cls,
        request: Request,
        module: str,
        endpoint: Optional[str] = None,
        profile_id: Optional[int] = None,
    ) -> "ResolvedParams":
        """Return resolved params for this request context."""
        user_id = getattr(request.state, "user_id", None)
        tier = getattr(request.state, "license_tier", "free")

        # 1. Load schema (cached)
        schema = await cls._load_schema(module, endpoint)

        # 2. Load platform defaults
        platform_defaults = await cls._load_platform_defaults(module)

        # 3. Load user profile if authenticated
        user_profile = {}
        if user_id:
            user_profile = await cls._load_user_profile(
                user_id, module, endpoint, profile_id, tier
            )

        # 4. Merge: user > platform > hardcoded
        resolved = {}
        for param_key, schema_entry in schema.items():
            if param_key in user_profile:
                resolved[param_key] = user_profile[param_key]
            elif param_key in platform_defaults:
                resolved[param_key] = platform_defaults[param_key]
            else:
                resolved[param_key] = schema_entry["default_value"]

        return ResolvedParams(resolved, schema, tier)
```

---

## 4. API ENDPOINTS

### 4.1 Нові endpoints (нова route `api/routes/module_config.py`)

```
# Schema discovery
GET  /api/v1/module-config/schema/{module}           — всі параметри модуля
GET  /api/v1/module-config/schema/{module}/{endpoint} — параметри для endpoint
GET  /api/v1/module-config/schema/all               — всі модулі (для UI)

# Profile management (requires JWT)
GET  /api/v1/module-config/profiles                 — мої профілі (всі модулі)
GET  /api/v1/module-config/profiles/{module}        — мої профілі для модуля
POST /api/v1/module-config/profiles/{module}        — створити профіль
GET  /api/v1/module-config/profiles/{module}/{id}   — отримати профіль
PUT  /api/v1/module-config/profiles/{module}/{id}   — оновити профіль
DELETE /api/v1/module-config/profiles/{module}/{id} — видалити профіль
POST /api/v1/module-config/profiles/{module}/{id}/activate — встановити як default

# Platform defaults (requires admin)
GET  /api/v1/module-config/platform-defaults/{module}     — платформенні дефолти
PUT  /api/v1/module-config/platform-defaults/{module}     — оновити дефолти (admin)
POST /api/v1/module-config/platform-defaults/{module}/reset — скинути до hardcoded

# Audit history
GET  /api/v1/module-config/history/{module}         — журнал змін (per user)
GET  /api/v1/module-config/history/{module}/{id}    — деталі зміни

# Validation
POST /api/v1/module-config/validate/{module}        — валідувати набір параметрів
```

### 4.2 Розширення існуючих endpoints

Кожен промисловий endpoint отримує опціональний `profile_id` та `config_override` поля:

```python
class ScreenRequest(BaseModel):
    # ... існуючі поля ...
    
    # NEW: Configuration override
    profile_id: Optional[int] = Field(
        None,
        description="Use this saved parameter profile. If None — use active default."
    )
    config_override: Optional[Dict[str, Any]] = Field(
        None,
        description="Ad-hoc parameter overrides (one-time, not saved). Enterprise only."
    )
```

---

## 5. СХЕМА ПАРАМЕТРІВ (РЕЄСТР)

Параметри поділено на **5 категорій** для кожного модуля:

| Категорія | Tier для редагування | Опис |
|-----------|---------------------|------|
| `scoring_weight` | professional+ | Ваги алгоритмів (QED, ADMET, EGDI) |
| `threshold` | starter+ | Порогові значення класифікацій |
| `algorithm_param` | professional+ | Ітерації, кроки, допуски збіжності |
| `physical_constant` | enterprise+ (з валідацією) | Фізико-хімічні параметри (не наукові константи) |
| `fixed_constant` | admin only | Наукові константи (R, T, Avogadro) |

### Приклад схеми (фармацевтика):

```json
[
  {
    "param_key": "pharma.screen.default_binding_threshold_kcal_mol",
    "param_name": "Default Binding Energy Cutoff",
    "description": "Мінімальний поріг зв'язування (ΔG) для Drug Hit. Нижче = сильніше зв'язування. Для онкологічних мішеней: -8.0 до -12.0 kcal/mol. Для anti-infectives: -6.0 до -9.0 kcal/mol.",
    "data_type": "float",
    "default_value": -7.0,
    "min_value": -20.0,
    "max_value": -3.0,
    "unit": "kcal/mol",
    "scientific_ref": "Kitchen DB et al. (2004) Nature Rev Drug Discov 3:935. Shoichet BK (2004) Nature 432:862.",
    "category": "threshold",
    "min_tier": "starter"
  },
  {
    "param_key": "pharma.qed.weights.mw",
    "param_name": "QED Molecular Weight Weight",
    "description": "Вага молекулярної маси у функції QED (Bickerton 2012). Стандарт: 0.66. Підвищте для fragment-based screening (легші молекули бажані).",
    "data_type": "float",
    "default_value": 0.66,
    "min_value": 0.1,
    "max_value": 2.0,
    "unit": null,
    "scientific_ref": "Bickerton GR et al. (2012) Nature Chem 4:90-98.",
    "category": "scoring_weight",
    "min_tier": "professional"
  },
  {
    "param_key": "pharma.screen.lipinski.max_mw_daltons",
    "param_name": "Lipinski Rule of 5: Max Molecular Weight",
    "description": "Верхня межа MW для oral bioavailability (Lipinski 1997). Стандарт: 500 Da. Для PROTACs/Macrocycles: 1000 Da. Для fragments: 300 Da.",
    "data_type": "float",
    "default_value": 500.0,
    "min_value": 100.0,
    "max_value": 1500.0,
    "unit": "Da",
    "scientific_ref": "Lipinski CA et al. (1997) Adv Drug Deliv Rev 23:3-25.",
    "category": "threshold",
    "min_tier": "starter"
  }
]
```

---

## 6. FRONTEND — Parameter Configuration UI

### 6.1 Нові сторінки (Next.js)

#### `/settings/parameters` — головна сторінка Parameter Configuration
```
[Header] Parameter Configuration Center
[Sidebar] Module list: Pharma | Logistics | Finance | Defense | Government | Chemistry

[Main panel — Pharma selected]
┌─────────────────────────────────────────────────────────┐
│  My Profiles                           [+ New Profile]  │
│  ● Default Oncology Screen (active)    [Edit] [Clone]   │
│  ○ CNS Drug Discovery                  [Edit] [Delete]  │
│  ○ Fragment Library Screen             [Edit]           │
└─────────────────────────────────────────────────────────┘

[Profile Editor — Default Oncology Screen]
┌────────────────────────────────────────────────────────────────┐
│ SCREENING THRESHOLDS                                           │
│ Default Binding Energy Cutoff _______ kcal/mol [-20 to -3]     │
│                                -7.0 ◄──────────────►          │
│ [ℹ Kitchen 2004: Cancer targets typically -8 to -12 kcal/mol]  │
│                                                                │
│ Lipinski MW Limit _____________ Da [100 to 1500]               │
│                       500 ◄──────────────►                    │
│                                                                │
│ ADMET SCORING WEIGHTS                        [🔒 Professional] │
│ Caco-2 Permeability     0.80 ◄──────────────►                 │
│ hERG Cardiotoxicity     0.90 ◄──────────────►                 │
│ AMES Mutagenicity       1.00 ◄──────────────►                 │
│ Hepatotoxicity          0.90 ◄──────────────►                 │
│                                                                │
│ QED GAUSSIAN PARAMETERS               [🔒 Enterprise]          │
│ MW Center (Da)          335 ◄──────────────►                  │
│ logP Center             2.5 ◄──────────────►                  │
│                                                                │
│ [Save Profile] [Reset to Defaults] [Validate] [Export JSON]    │
└────────────────────────────────────────────────────────────────┘
```

#### `/settings/parameters/{module}/history` — журнал змін
```
Parameter Change History — Pharma Module

Date          | Parameter                    | Old Value | New Value | Profile
2026-05-19    | binding_threshold_kcal_mol   | -7.0      | -9.0      | Oncology
2026-05-18    | lipinski.max_mw_daltons      | 500       | 800       | PROTACs
2026-05-17    | admet.caco2.high_threshold   | 0.65      | 0.55      | CNS Screen
```

### 6.2 Інтеграція в існуючі workbench сторінки

Кожен промисловий workbench отримує **"Config" кнопку** поряд з "Run":

```tsx
// Pharma Drug Screener tab — additional UI element
<div className="flex gap-2">
  <ProfileSelector 
    module="pharma" 
    endpoint="screen"
    onSelect={(profileId) => setActiveProfile(profileId)}
  />
  <Button onClick={() => router.push('/settings/parameters/pharma')}>
    <Settings2 size={16} /> Configure
  </Button>
  <Button onClick={handleRun}>
    <Play size={16} /> Run Analysis
  </Button>
</div>
```

---

## 7. LICENSE TIER ACCESS CONTROL

| Параметр категорія | free | starter | professional | enterprise | unlimited |
|-------------------|------|---------|-------------|-----------|----------|
| Переглядати схему | ✅ | ✅ | ✅ | ✅ | ✅ |
| Threshold параметри | ❌ | ✅ | ✅ | ✅ | ✅ |
| Scoring weights | ❌ | ❌ | ✅ | ✅ | ✅ |
| Algorithm params | ❌ | ❌ | ✅ | ✅ | ✅ |
| Physical constants | ❌ | ❌ | ❌ | ✅ | ✅ |
| Ad-hoc overrides | ❌ | ❌ | ❌ | ✅ | ✅ |
| Profiles (кількість) | 0 | 3 | 20 | unlimited | unlimited |
| Share profiles | ❌ | ❌ | ✅ | ✅ | ✅ |
| Platform defaults | ❌ | ❌ | ❌ | ❌ | admin |

---

## 8. INTEGRATION WITH EXISTING MODULES

### Шаблон інтеграції (для кожного модуля)

```python
# Приклад для pharma.py — SCREEN endpoint
# BEFORE (hardcoded):
binding_threshold = -7.0
qubits_per_compound = 5

# AFTER (dynamic):
from api.utils.param_resolver import ParamResolver

@router.post("/screen")
async def screen_compounds(request: Request, body: ScreenRequest):
    # Resolve parameters
    params = await ParamResolver.resolve(
        request,
        module="pharma",
        endpoint="screen",
        profile_id=body.profile_id,
    )
    
    binding_threshold = params.get(
        "pharma.screen.default_binding_threshold_kcal_mol",
        -7.0  # hardcoded fallback
    )
    qubits_per_compound = params.get(
        "pharma.screen.qubits_per_compound",
        5
    )
    
    # ... решта логіки без змін ...
```

### Пріоритет інтеграції по модулях

| Модуль | Пріоритет | Кількість параметрів | Ключові параметри для вчених |
|--------|-----------|---------------------|------------------------------|
| **Pharma** | 🔴 CRITICAL | 200+ | Binding cutoff, QED weights, ADMET thresholds |
| **Finance** | 🔴 CRITICAL | 100+ | VaR confidence, stress scenarios, risk thresholds |
| **Logistics** | 🟡 HIGH | 100+ | Vehicle profiles, HoS rules, multimodal weights |
| **Government** | 🟡 HIGH | 50+ | EU procurement thresholds, EGDI weights, debt limits |
| **Defense** | 🟠 MEDIUM | 80+ | SitRep weights, STANAG thresholds, ISR synergy |
| **Chemistry/UIT** | 🟠 MEDIUM | 50+ | Temperature/pressure ranges, convergence criteria |

---

## 9. IMPLEMENTATION ROADMAP

### Сесія 52 (Phase A): Database + Schema Registry

**Завдання:**
1. `alembic/versions/param_config_001_parameter_management.py` — 3 нові таблиці (schemas, profiles, values) + `module_parameter_defaults`
2. `api/db/param_schema_registry.py` — статичний реєстр схем для всіх 8 модулів (~500 записів)
   - `PHARMA_SCHEMA` — dict з усіма параметрами pharma.py (категорії A/B/C/D)
   - `LOGISTICS_SCHEMA`, `FINANCE_SCHEMA`, `DEFENSE_SCHEMA`, `GOVERNMENT_SCHEMA`, `CHEMISTRY_SCHEMA`, `UIT_SCHEMA`
3. `api/db/param_schema_loader.py` — seed функція, що завантажує реєстр у `module_parameter_schemas` при старті
4. Тести: `tests/unit/test_param_schema_registry.py` (30 тестів: schema loading, validation rules, default values)

**Результат:** DB schema + статичний реєстр параметрів.

---

### Сесія 53 (Phase B): ParamResolver + Profile API

**Завдання:**
1. `api/utils/param_resolver.py` — `ParamResolver` клас (трирівнева ієрархія)
   - `resolve(request, module, endpoint, profile_id)` → `ResolvedParams`
   - In-memory LRU cache (256 entries, TTL 5 хв)
   - Async DB reads з pooled connections
2. `api/routes/module_config.py` — 12 endpoints (schema discovery + profile CRUD + history + validate)
3. `api/middleware/param_resolver.py` — middleware що автоматично resolves params для кожного request
4. Реєстрація в `gateway.py` + CSRF exempt
5. Тести: `tests/unit/test_param_resolver.py` (50 тестів: 3-tier priority, cache, tier enforcement)
6. Тести: `tests/unit/test_module_config_api.py` (40 тестів: CRUD profiles, schema, validation)

**Результат:** Working resolver + full CRUD API.

---

### Сесія 54 (Phase C): Module Integration — Pharma + Finance

**Завдання:**
1. **pharma.py** — інтегрувати `ParamResolver` у 5 endpoints (screen, admet, fold, vqe, physchem):
   - 30+ параметрів динамічних: binding threshold, QED weights, ADMET thresholds, pKa params
   - Backward compatible: всі hardcoded значення стають fallback
2. **finance.py** — інтегрувати у 6 endpoints (fraud, portfolio, var, blackscholes, fixed-income, credit):
   - 25+ параметрів: VaR confidence, stress scenarios, Altman coefficients, fraud thresholds
3. Оновити відповіді API: включати `applied_profile_id`, `applied_profile_name`, `params_used` у result
4. Тести: `tests/unit/test_pharma_param_config.py` (35 тестів)
5. Тести: `tests/unit/test_finance_param_config.py` (30 тестів)

**Результат:** 2 ключових модулі читають параметри з DB.

---

### Сесія 55 (Phase D): Module Integration — Logistics + Defense + Government

**Завдання:**
1. **logistics.py** — vehicle profiles, HoS rules, multimodal weights (20+ params)
2. **defense.py** — sitrep weights, STANAG thresholds, ISR synergy (15+ params, enterprise-only для sensitive)
3. **government.py** — procurement thresholds, EGDI weights, debt sustainability (20+ params)
4. Тести для кожного модуля (20 тестів кожен)

**Результат:** Усі 5 основних модулів динамічні.

---

### Сесія 56 (Phase E): Frontend — Parameter Configuration Center

**Завдання:**
1. `web-platform/app/(dashboard)/settings/parameters/page.tsx` — головна сторінка PCC
   - Sidebar: модулі | Main: profile list + profile editor
   - Parameter editor: slider/number input/enum select залежно від `data_type`
   - `min_tier` badge: 🔒 Professional, 🔒 Enterprise
   - Наукові посилання (hover tooltip)
2. `web-platform/app/(dashboard)/settings/parameters/[module]/page.tsx` — per-module сторінка
3. `web-platform/app/(dashboard)/settings/parameters/[module]/history/page.tsx` — audit log
4. `web-platform/components/module/ProfileSelector.tsx` — dropdown компонент для workbench
5. Інтеграція ProfileSelector у 5 workbench сторінок (pharma, logistics, finance, defense, government)
6. TypeScript: 0 errors

**Результат:** Повний UI для вчених.

---

### Сесія 57 (Phase F): Chemistry/UIT + Platform Admin + Tests

**Завдання:**
1. **chemistry.py, uit.py** — інтеграція ParamResolver (convergence, temperature/pressure ranges)
2. Admin UI: додати "Parameter Defaults" вкладку в `/admin/ecosystem` — platform-wide defaults editor
3. Platform defaults API: `PUT /api/v1/module-config/platform-defaults/{module}`
4. Bulk operations: export/import profiles (JSON), share profiles між користувачами
5. Full test suite: `tests/unit/test_param_config_*.py` — всі 8 модулів
6. E2E smoke test: scientist creates profile → runs analysis → verifies params applied

**Результат:** Система повністю завершена. 3959 + ~200 нових тестів.

---

## 10. ПРІОРИТЕТНА МАТРИЦЯ ПАРАМЕТРІВ

### Параметри які НАЙБІЛЬШЕ потрібні вченим (за опитуванням потреб)

#### Фармацевти (Drug Discovery Scientists)
| # | Параметр | Науковий контекст | Tier |
|---|----------|------------------|------|
| 1 | `pharma.screen.default_binding_threshold_kcal_mol` | Онкологія: -9.0, Anti-infective: -7.0, CNS: -8.5 | starter |
| 2 | `pharma.screen.lipinski.max_mw_daltons` | PROTACs/Macrocycles: 1000 Da | starter |
| 3 | `pharma.admet.bbb.tpsa_threshold_angstrom2` | CNS drugs потребують TPSA < 60 Å² (Pajouhesh 2004) | starter |
| 4 | `pharma.admet.verdict_thresholds.promising` | Більш суворий: 0.65 для lead optimization | professional |
| 5 | `pharma.qed.weights.*` | Fragment: підвищити HBD weight; PROTACs: знизити MW weight | professional |

#### Логісти (Supply Chain Specialists)
| # | Параметр | Бізнес-контекст | Tier |
|---|----------|----------------|------|
| 1 | `logistics.vehicles.*` | Власні тарифи на транспорт | starter |
| 2 | `logistics.toll_rates.*` | Власні маршрути/зони | starter |
| 3 | `logistics.routing.default_speed_kmh` | Регіональна швидкість | starter |
| 4 | `logistics.multimodal.weight_cost/reliability/co2` | Балансування ESG vs. вартість | professional |

#### Фінансові аналітики
| # | Параметр | Регуляторний контекст | Tier |
|---|----------|----------------------|------|
| 1 | `finance.var.confidence_levels` | BASEL: 99%, Internal: 95%, Stress: 99.9% | starter |
| 2 | `finance.stress.*_equity_shock_pct` | Custom stress: Ukraine 2022, MENA 2011 | professional |
| 3 | `finance.credit.altman_z_coefficients.*` | Emerging markets (Altman 2012 revision) | enterprise |
| 4 | `finance.portfolio.risk_free_rate_pct` | Per-country risk-free rate (Ukraine: 7.5%) | starter |

---

## 11. SECURITY & VALIDATION

### 11.1 Тиерова перевірка доступу
```python
async def _check_tier_permission(
    tier: str, 
    param_schema: dict
) -> None:
    """Raise HTTPException if user's tier is insufficient."""
    tier_order = ["free", "starter", "professional", "enterprise", "unlimited"]
    user_idx = tier_order.index(tier) if tier in tier_order else 0
    min_idx = tier_order.index(param_schema["min_tier"])
    
    if user_idx < min_idx:
        raise HTTPException(
            status_code=403,
            detail=f"Parameter '{param_schema['param_key']}' requires "
                   f"'{param_schema['min_tier']}' tier or higher."
        )
```

### 11.2 Валідація значень
```python
async def _validate_param_value(
    value: Any, 
    schema: dict
) -> tuple[bool, str]:
    """Validate value against schema constraints."""
    if schema["data_type"] == "float":
        if not isinstance(value, (int, float)):
            return False, "Must be numeric"
        if schema["min_value"] and value < schema["min_value"]:
            return False, f"Must be ≥ {schema['min_value']} {schema.get('unit', '')}"
        if schema["max_value"] and value > schema["max_value"]:
            return False, f"Must be ≤ {schema['max_value']} {schema.get('unit', '')}"
    elif schema["data_type"] == "enum":
        if value not in schema["allowed_values"]:
            return False, f"Must be one of: {schema['allowed_values']}"
    
    # Additional scientific validation (e.g., QED weights must sum ≤ N)
    if "validator_fn" in schema:
        return schema["validator_fn"](value)
    
    return True, ""
```

### 11.3 Аудит лог (використовує існуючу `ParameterHistory`)
```python
async def _log_parameter_change(
    session, user_id, module, param_key, 
    old_value, new_value, profile_id, tier
):
    """Record every parameter change to ParameterHistory."""
    history_entry = ParameterHistory(
        user_id=user_id,
        module=module,
        endpoint=None,
        config_id=profile_id,
        parameter_name=param_key,
        old_value=old_value,
        new_value=new_value,
        change_type="updated",
        license_tier_at_change=tier,
    )
    session.add(history_entry)
```

---

## 12. ДОКУМЕНТАЦІЯ ДЛЯ ВЧЕНИХ

### Контекст для кожного параметру (що включати в UI)

Для кожного параметру у `module_parameter_schemas`:

1. **Назва (param_name)** — зрозуміла людська назва
2. **Опис (description)** — 2-3 речення: що це, як впливає на результати, для яких задач змінювати
3. **Науковий контекст** — коли підвищувати/знижувати (use cases)
4. **Наукове посилання (scientific_ref)** — публікація або стандарт (IUPAC, FDA, EMA, NATO)
5. **Одиниця вимірювання (unit)** — kcal/mol, Da, %, км/год
6. **Межі (min/max)** — перевірені на практиці межі
7. **Приклади** — конкретні значення для конкретних задач

### Приклад документаційного контенту для UI

**Параметр: Default Binding Energy Cutoff**
```
Мінімальна енергія зв'язування ΔG для включення сполуки у результати Drug Hit.
Нижче значення = сильніше зв'язування = кращий кандидат.

Типові налаштування за терапевтичним класом:
• Онкологія (кіназні інгібітори): -9.0 до -12.0 kcal/mol
• Anti-infective (бактеріальні): -7.0 до -9.0 kcal/mol
• CNS (нейродегенеративні): -8.0 до -10.0 kcal/mol
• Fragment-based (ранній скринінг): -5.0 до -7.0 kcal/mol
• GPCR (рецепторні агоністи): -8.5 до -11.0 kcal/mol

За замовчуванням: -7.0 kcal/mol (загальний скринінг)
Посилання: Kitchen DB (2004) Nature Rev Drug Discov 3:935-949
```

---

## 13. МЕТРИКИ УСПІХУ

| Метрика | Ціль | Спосіб вимірювання |
|---------|------|-------------------|
| Вчений може змінити threshold без коду | 100% | User acceptance test |
| Latency overhead від resolver | < 5 ms | Performance tests |
| Параметри зберігаються між сесіями | 100% | DB integration test |
| Аудит-лог повний | 100% | Audit trail tests |
| Тести для PCS | ≥ 200 нових | pytest count |
| TypeScript errors | 0 | npx tsc --noEmit |
| DB migration idempotent | ✅ | Alembic tests |

---

## 14. ТЕХНІЧНІ ЗАЛЕЖНОСТІ

- ✅ PostgreSQL: вже є, всі нові таблиці ← foreign key → `users.id`
- ✅ AsyncSessionLocal: вже є в `api/db/database.py`
- ✅ ConfigManager: pattern для кешування вже реалізований
- ✅ JWT auth: `request.state.user_id` та `request.state.license_tier` доступні
- ✅ ParameterHistory модель: вже є, тільки потребує заповнення
- ❌ Нова Alembic міграція: 4 таблиці + seed data
- ❌ `ParamResolver` клас: нова реалізація
- ❌ `module_config.py` routes: нова реалізація
- ❌ Frontend компоненти: нова розробка

---

## 15. НАСТУПНИЙ КРОК

**Сесія 52 — Старт:** Alembic міграція + статичний реєстр схем для Pharma (найвищий пріоритет).

Реєстр починається з pharma як proof of concept (200+ параметрів, найскладніша схема). Після успішного тестування — поширюємо на решту модулів у наступних сесіях.

```bash
# Команди для старту Сесії 52:
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_param_schema_registry.py -v
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_param_resolver.py -v
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_module_config_api.py -v
```
