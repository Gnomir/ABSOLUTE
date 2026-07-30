# AQOE Professional Workbench Roadmap
## Незалежна технічна істина — Стандарт професійних інструментів

**Автор:** Mironov Mykhailo Viktorovych  
**Версія:** 1.0 — 17 травня 2026  
**Статус:** ACTIVE — керівний документ для всіх майбутніх розробок  
**Еталон якості:** `web-platform/public/scientists-tools.html` (Molecular Sciences Workbench)

---

## ПРИНЦИПИ ЦЬОГО ДОКУМЕНТУ

Цей документ є **незалежною технічною істиною**. Він визначає що таке "професійний інструмент" для кожного індустріального модуля і не може бути скасований або спрощений заради швидкості розробки.

### Критерій "Іграшка vs Інструмент"

| Критерій | Іграшка (неприйнятно) | Професійний інструмент |
|----------|----------------------|----------------------|
| **Обчислення** | `Math.random()`, hardcoded словники | Реальний API-виклик, детерміністичний результат |
| **Одиниці** | безрозмірні числа 0–100 | Наукові: Ha, kcal/mol, pLDDT, m/s², bps, kWh |
| **Відтворюваність** | різний результат на кожен запит | однаковий input → однаковий output завжди |
| **Форми** | 2–3 поля "для галочки" | Повна параметризація як у реальному ПЗ лабораторії |
| **Верифікація** | немає | holomisha Ψ certainty + EU AI Act certificate |
| **Аудиторія** | школяр може зрозуміти без домену | потребує доменних знань (хімік, фінансист, інженер) |
| **Вхідні дані** | прості слайдери | SMILES, FASTA, ISIN/CUSIP, координати GPS, IP/CIDR |

### Дизайн-стандарт (з scientists-tools.html)

Кожен workbench ПОВИНЕН містити:
1. **Pipeline-рядок** — візуальна послідовність кроків (pipe-step → done/active)
2. **Двоколонковий layout** — ліва: форма параметрів, права: результат
3. **Metric grid** — key metrics у окремих плитках з науковими одиницями
4. **Code block** — raw output у моноширинному форматі (як термінал лабораторії)
5. **Cert block** — EU AI Act сертифікат з SHA-256 hash (professional+ tier)
6. **Quick Templates** — 4 готових реальних приклади з реальних установ
7. **Info box** — математична формула AQOE + контекст застосування

---

## МОДУЛЬ 1: MOLECULAR SCIENCES WORKBENCH ✅ ЕТАЛОН

**Файл:** `web-platform/public/scientists-tools.html`  
**Цільова аудиторія:** НАН України (Відділення хімії), КПІ хімфак, фармацевтичні компанії, медичні дослідники  
**Статус:** Реалізовано як UI-демо. Потребує підключення до реального API.

### Інструменти (7 штук):

#### 1.1 Drug Screener
- **Вхід:** SMILES рядки / назви препаратів / PubChem CID (один на рядок)
- **Параметри:** Target protein/disease, MW max, H-donors, H-acceptors, LogP max, режим (fast/full/certified)
- **Виходи:** Таблиця — MW (Da), LogP, HBD/HBA, Lipinski PASS/FAIL, AQOE amplitude, Binding kcal/mol, Score
- **API:** `POST /api/v1/pharma-chem/batch-lookup` → `POST /api/v1/pharma/screen`
- **Tier:** базовий (starter+), batch>100 (professional+), EU cert (enterprise+)

#### 1.2 VQE Ground State Calculator
- **Вхід:** Молекула (H₂, H₂O, CO₂, NH₃, CH₄, N₂, O₂, HF, LiH, BeH₂), basis set, bond length, ansatz, optimizer, tolerance
- **Виходи:** E₀ ground state (Ha), HOMO-LUMO gap (eV), число електронів, AQOE amplitude, ітерації, відхилення від FCI
- **Еталонні значення:** NIST benchmark (H₂ = -1.137283 Ha, H₂O = -76.241185 Ha тощо)
- **API:** `POST /api/v1/pharma/vqe`
- **Tier:** всі тіри (free включно)

#### 1.3 ADMET Property Predictor
- **Вхід:** SMILES або назва, MW, LogP, TPSA, H-donors/acceptors, ротовані зв'язки, маршрут введення (oral/iv/sc/topical/inhalation), вид (human/rat/mouse)
- **Виходи:** Absorption %, BBB permeability %, CYP3A4/2D6 inhibition, hERG liability, Ames mutagenicity, LD50 (mg/kg), F oral %, t½ (h), Vd (L/kg), Cl (mL/min/kg), Plasma protein binding %
- **API:** `POST /api/v1/pharma/admet`
- **Tier:** базовий 5 props (starter+), повний 15 props (professional+), hERG/Ames (enterprise+)

#### 1.4 Protein Structure Analyzer
- **Вхід:** Назва або UniProt ID, FASTA sequence, тип аналізу (structure/binding/stability/mutation), роздільна здатність, ligand SMILES, pH
- **Виходи:** pLDDT score (0–100), confidence tier (very_high/confident/low/very_low), secondary structure (helix %/sheet %/coil %), binding site residues, AQOE amplitude stability score
- **API:** `POST /api/v1/pharma-chem/protein` (AlphaFold) + `POST /api/v1/pharma/fold`
- **Tier:** базовий (starter+), AlphaFold pLDDT (professional+)

#### 1.5 Reaction Kinetics Simulator
- **Вхід:** Тип реакції (combustion/synthesis/hydrolysis/oxidation/custom), T (K), P (atm), Ea (kJ/mol), pre-exponential A, каталізатор, розчинник
- **Виходи:** k rate constant (s⁻¹), ΔH (kJ/mol), ΔG (kJ/mol), ΔS (J/mol·K), activation energy, equilibrium constant K, AQOE amplitude correction
- **API:** `POST /api/v1/chemistry` (reaction_kinetics + reaction_enthalpy)
- **Tier:** Arrhenius (starter+), Eyring TST (professional+)

#### 1.6 Chemical Bond Analyzer
- **Вхід:** Молекула або пара атомів (A1/A2), bond order (1/2/3/1.5), bond length (Å), environment (gas/polar/nonpolar/crystal), hybridization (sp³/sp²/sp)
- **Виходи:** BDE kcal/mol, EN difference (Pauling), % ionic character, bond polarity, vibrational frequency (cm⁻¹), dipole moment (D), AQOE amplitude
- **API:** `POST /api/v1/chemistry` (bond_analysis + electronegativity)
- **Tier:** базовий (starter+), BDE повний (professional+)

#### 1.7 AI Lab Assistant
- **Вхід:** Research goal (natural language), mode (auto/semi_auto/manual), user level (professional/beginner), data sources (PubChem/AlphaFold/AQOE/all), output format (markdown/json/pdf)
- **Виходи:** Повний pipeline sound — від NL goal до Markdown звіту + EU AI Act cert
- **Quick templates:** COVID inhibitors, ACE2 binding, Haber-Bosch, Remdesivir analogs
- **API:** `POST /api/v1/lab/auto/run` + `/lab/session/start` + `/lab/ask`
- **Tier:** manual (starter+), semi_auto (professional+), auto + cert (enterprise+)

---

## МОДУЛЬ 2: FINANCE PROFESSIONAL WORKBENCH

**Новий файл:** `web-platform/public/finance-workbench.html`  
**Цільова аудиторія:** НБУ, комерційні банки (Приватбанк, Укрексімбанк), хедж-фонди, страхові компанії, фінансові факультети університетів  
**Аналог по ринку:** Bloomberg Terminal ($25K/seat/рік), FactSet, Refinitiv Eikon

### Інструменти (7 штук):

#### 2.1 Portfolio Optimizer (Markowitz Efficient Frontier)
- **Вхід:** Список активів (тікери або вручну), expected returns (%), covariance matrix (або historical), target return або risk, constraints (min/max weights per asset, sector limits)
- **Параметри:** Risk-free rate (%), rebalancing frequency, transaction costs %, short selling allowed
- **Виходи:** Optimal weights % per asset, portfolio expected return %, portfolio volatility %, Sharpe ratio, maximum Drawdown %, Efficient Frontier крива (JSON для візуалізації)
- **Математика:** Mean-variance optimization: min σ²ₚ = wᵀΣw, s.t. wᵀμ = μ_target, Σwᵢ=1
- **AQOE:** amplitude модулює confidence interval ширину
- **API:** `POST /api/v1/finance/portfolio`
- **Tier:** professional+

#### 2.2 Options Pricer (Black-Scholes + Greeks)
- **Вхід:** Underlying price S, Strike K, Risk-free rate r, Volatility σ (implied або historical), Time to expiry T (days/years), Option type (call/put/straddle/strangle), Dividend yield q
- **Параметри:** Pricing model (Black-Scholes/Binomial/Monte Carlo paths count)
- **Виходи:** Option price ($), Delta Δ, Gamma Γ, Vega ν, Theta Θ, Rho ρ, d₁, d₂, Intrinsic/Time value split, P&L at expiry chart data
- **Математика:** C = S·N(d₁) - K·e^{-rT}·N(d₂), d₁ = (ln(S/K)+(r+σ²/2)T)/(σ√T)
- **AQOE:** amplitude correction для volatility smile
- **API:** `POST /api/v1/finance/blackscholes` (новий endpoint)
- **Tier:** enterprise+

#### 2.3 Risk & VaR Analyzer
- **Вхід:** Portfolio weights, historical returns (CSV або вручну), confidence level (95%/99%/99.9%), time horizon (1d/10d/1m), stress test scenario (2008 crisis/COVID/custom)
- **Виходи:** VaR ($), CVaR/Expected Shortfall ($), Max Drawdown, Sharpe/Sortino/Calmar ratios, stress test P&L, correlation heatmap data, tail risk percentiles
- **Математика:** CVaR = E[L | L > VaR_α] = (1/(1-α))·∫_α^1 VaR_u du
- **AQOE:** amplitude модулює tail probability estimation
- **API:** `POST /api/v1/finance/risk`
- **Tier:** professional+

#### 2.4 Fraud Detection Engine
- **Вхід:** Batch транзакцій (JSON) — amount, merchant_category, country, hour_of_day, is_online, velocity_1h, velocity_24h, device_fingerprint
- **Параметри:** Sensitivity (low/balanced/high), threshold score (0–100)
- **Виходи:** Fraud probability % per transaction, risk score (0–100), anomaly flags (velocity/geo/time/amount), recommended action (approve/review/decline), aggregate stats
- **Реальні правила:** geographic anomaly (transaction in two countries <1h), velocity burst (>10 tx/h), amount outlier (>3σ від середнього)
- **API:** `POST /api/v1/finance/fraud`
- **Tier:** starter+

#### 2.5 Fixed Income Analyzer (Bond Duration & Yield)
- **Вхід:** Face value, Coupon rate %, Payment frequency (annual/semi/quarterly), Maturity date, Current market price або yield to maturity
- **Виходи:** Yield to Maturity (YTM) %, Current yield %, Modified Duration, Macaulay Duration (years), Convexity, Price sensitivity to ±100bps, DV01 ($), Z-spread
- **Математика:** P = Σ(C/(1+y)ᵗ) + FV/(1+y)ᴺ, D_mac = Σ(t·PV(CFₜ))/P
- **AQOE:** amplitude модулює credit spread uncertainty
- **API:** `POST /api/v1/finance/fixed-income` (новий endpoint)
- **Tier:** professional+

#### 2.6 Credit Risk Scorer (PD/LGD/EAD)
- **Вхід:** Financial ratios (D/E, current ratio, ROA, EBITDA margin, interest coverage), Industry sector, Country risk (Moody's/S&P rating), Loan amount, Collateral type/value
- **Виходи:** Probability of Default (PD) %, Loss Given Default (LGD) %, Exposure at Default (EAD $), Expected Loss ($), Risk-weighted Assets ($), Internal credit rating (AAA→D)
- **Математика:** EL = PD × LGD × EAD, Basel III RWA formula
- **AQOE:** amplitude модулює macro-economic correction factor
- **API:** `POST /api/v1/finance/credit-risk` (новий endpoint)
- **Tier:** enterprise+

#### 2.7 AI Finance Assistant
- **Вхід:** Research question (natural language), data context (portfolio/transaction/market data paste), analysis depth (quick/thorough/certified)
- **Виходи:** Quantitative analysis report, recommended actions, risk flags, EU AI Act certificate для regulatory submission
- **Quick templates:** "Analyze credit risk of this corporate bond", "Optimize portfolio for Sharpe ratio", "Screen transactions for fraud patterns", "Calculate VaR for this portfolio"
- **API:** `POST /api/v1/lab/auto/run` з domain=finance
- **Tier:** professional+ (auto pipeline)

---

## МОДУЛЬ 3: LOGISTICS PROFESSIONAL WORKBENCH

**Новий файл:** `web-platform/public/logistics-workbench.html`  
**Цільова аудиторія:** Укрпошта, Nova Poshta, DHL Ukraine, Укрзалізниця, логістичні факультети НАУ (Національний авіаційний університет), МКАД  
**Аналог:** SAP TM ($100K/рік), Oracle Transportation Management

### Інструменти (7 штук):

#### 3.1 Multi-Depot VRP Optimizer
- **Вхід:** Депо (lat/lon кожного), список замовлень (адреса, вага кг, об'єм м³, time window від/до), парк транспорту (capacity kg/m³, швидкість, вартість/км)
- **Параметри:** Max route duration (h), max stops per vehicle, priority deliveries, return to depot required
- **Виходи:** Оптимальний маршрут для кожного ТЗ (GPS waypoints), загальна відстань (km), загальний час (h), вартість ($), завантаженість % по кожному ТЗ, savings vs naive routing %
- **Математика:** Morton Z-order spatial encoding + Haversine distance + AQOE amplitude optimization
- **API:** `POST /api/v1/logistics/route`
- **Tier:** starter+ (до 50 зупинок), professional+ (до 10K), enterprise+ (необмежено)

#### 3.2 Fleet Predictive Maintenance
- **Вхід:** Парк ТЗ — vehicle_id, odometer (km), last_service_date, engine_hours, fuel_efficiency (L/100km), error_codes (OBD), age (years)
- **Виходи:** Maintenance probability score (0–100) per vehicle, days until recommended service, critical alerts, cost estimate ($), fleet availability %, rank by urgency
- **AQOE:** amplitude кодує anomaly score з engine telemetry
- **API:** `POST /api/v1/logistics/fleet`
- **Tier:** professional+

#### 3.3 Demand Forecaster (Time Series)
- **Вхід:** Historical demand (CSV або вручну — date, quantity), forecast horizon (days/weeks/months), seasonality (weekly/monthly/annual), external factors (holidays, promotions)
- **Параметри:** Confidence interval (80%/95%), method (Holt-Winters/ARIMA/AQOE)
- **Виходи:** Point forecast per period, lower/upper confidence bands, seasonality decomposition (trend/seasonal/residual), MAPE %, MAE, forecast accuracy grade
- **API:** `POST /api/v1/logistics/forecast`
- **Tier:** professional+

#### 3.4 3D Container Loading Optimizer (Bin Packing)
- **Вхід:** Контейнер (L×W×H м, max weight kg), список вантажів (L×W×H, weight, stackable, fragile, priority)
- **Виходи:** 3D placement plan (x/y/z per item), volume utilization %, weight distribution, center of gravity, loading sequence, items that don't fit
- **Математика:** 3D Bin Packing (NP-hard) → AQOE O(1) heuristic scoring
- **API:** `POST /api/v1/logistics/bin-pack` (новий endpoint)
- **Tier:** professional+

#### 3.5 Supply Chain Resilience Analyzer
- **Вхід:** Supply chain graph (suppliers → factories → DCs → customers з затримками та вартостями), disruption scenarios (supplier failure, port closure, demand spike)
- **Виходи:** Resilience score (0–100), single points of failure, bottleneck nodes, inventory buffer recommendations, risk-adjusted cost increase %, MTTR estimate (days)
- **AQOE:** amplitude = resilience probability for each node
- **API:** `POST /api/v1/logistics/resilience` (новий endpoint)
- **Tier:** enterprise+

#### 3.6 Last-Mile Cost Optimizer
- **Вхід:** Service area (city/district), daily shipment volume, delivery zones (polygon coordinates), driver wages ($/h), fuel cost ($/L), vehicle types
- **Виходи:** Optimal zone boundaries, cost per delivery ($), vehicles needed per zone, coverage map, break-even volume, sensitivity to fuel price
- **API:** `POST /api/v1/logistics/lastmile` (новий endpoint)
- **Tier:** professional+

#### 3.7 AI Supply Chain Assistant
- **Вхід:** Operations question (natural language), upload: demand CSV, fleet data, route list
- **Quick templates:** "Optimize morning delivery routes for 50 stops in Kyiv", "Predict demand spike for December", "Which vehicles need service this week?", "Minimize fuel cost for this fleet"
- **API:** `POST /api/v1/lab/auto/run` з domain=logistics
- **Tier:** professional+

---

## МОДУЛЬ 4: CYBERSECURITY & DEFENSE WORKBENCH

**Новий файл:** `web-platform/public/defense-workbench.html`  
**Цільова аудиторія:** CERT-UA, Держспецзв'язку, IT-безпека банків, ГУР МО України (обмежений доступ), NATO CCDCOE партнери  
**Класифікація:** Окремі інструменти потребують enterprise/contract tier  
**Аналог:** Recorded Future ($50K+/рік), Palo Alto Cortex XSOAR

### Інструменти (7 штук):

#### 4.1 Network Threat Detector
- **Вхід:** Batch мережевих подій (JSON) — source_ip, dest_port, protocol, bytes, duration_ms, packets_per_sec, is_encrypted, geo_country, flags
- **Параметри:** Baseline window (24h/7d/30d), anomaly threshold, IP reputation check
- **Виходи:** Threat score (0–100) per event, threat category (DDoS/scanning/C2/data_exfil/brute_force), MITRE ATT&CK technique mapping (T####), source reputation score, geographic heatmap data, recommended block rules (CIDR)
- **API:** `POST /api/v1/defense/threat`
- **Tier:** professional+

#### 4.2 Post-Quantum Cryptography Auditor
- **Вхід:** Current crypto inventory (algorithm name, key size, usage context, data classification), migration deadline, budget constraint ($)
- **Виходи:** Quantum vulnerability score (0–100) per algorithm, NIST PQC 2024 compliance status (CRYSTALS-Kyber/Dilithium/FALCON/SPHINCS+), migration priority matrix, estimated migration cost ($), timeline (months), risk if delayed
- **NIST standards:** FIPS 203 (ML-KEM/Kyber), FIPS 204 (ML-DSA/Dilithium), FIPS 205 (SLH-DSA/SPHINCS+)
- **API:** `POST /api/v1/defense/crypto`
- **Tier:** professional+

#### 4.3 Vulnerability Priority Matrix (CVSS 4.0)
- **Вхід:** CVE list (або manual entry), asset criticality per system, network topology (internet-facing/internal/air-gap), existing controls, exploit availability
- **Виходи:** CVSS 4.0 score per CVE (0–10), exploit probability %, business impact score, prioritized remediation queue, SLA breach risk (days), patch vs mitigate recommendation
- **Математика:** CVSS 4.0 equation (Base+Temporal+Environmental+Supplemental)
- **API:** `POST /api/v1/defense/vuln-priority` (новий endpoint)
- **Tier:** professional+

#### 4.4 OSINT Pattern Analyzer
- **Вхід:** Entity list (domains, IPs, email patterns, org names), timeframe, source types (DNS/WHOIS/BGP/certificates)
- **Виходи:** Entity relationship graph (JSON), infrastructure cluster detection, registration pattern anomalies, lookalike domain score, AS number attribution, historical change timeline
- **AQOE:** amplitude кодує connection strength між entities
- **API:** `POST /api/v1/defense/osint` (новий endpoint)
- **Tier:** enterprise+

#### 4.5 Sovereign SPI Ring Simulator
- **Вхід:** Ring topology (nodes, edges, latency_ms per link), mission type (reconnaissance/coordination/data_transfer), security level (standard/sovereign/air_gap)
- **Виходи:** Optimal routing path, latency budget (ms), PUF authentication score, coalition certainty %, ring seal hash (SHA-256), sovereign compliance status
- **API:** `POST /api/v1/sovereign/ring/simulate`
- **Tier:** contract clients only (custom agreement)

#### 4.6 Incident Response Playbook Generator
- **Вхід:** Incident type (ransomware/DDoS/data_breach/APT/insider), affected systems list, business impact (critical/high/medium), regulatory scope (GDPR/NIS2/ISO27001)
- **Виходи:** Step-by-step response playbook (markdown), containment checklist, evidence preservation guide, notification timeline (regulatory deadlines), RCA template, lessons learned framework
- **API:** `POST /api/v1/defense/playbook` (новий endpoint)
- **Tier:** enterprise+

#### 4.7 AI Security Assistant
- **Quick templates:** "Map network events to MITRE ATT&CK", "Assess post-quantum readiness of our crypto stack", "Prioritize this CVE list by exploitability", "Generate incident response plan for ransomware"
- **API:** `POST /api/v1/lab/auto/run` з domain=defense
- **Tier:** enterprise+

---

## МОДУЛЬ 5: GOVERNMENT & PUBLIC SECTOR WORKBENCH

**Новий файл:** `web-platform/public/government-workbench.html`  
**Цільова аудиторія:** Мінфін України, обласні держадміністрації, НАБУ, Рахункова палата, Transparency International Ukraine, міські ради  
**Аналог:** IBM OpenPages, Oracle GRC ($200K+)

### Інструменти (7 штук):

#### 5.1 Budget Allocation Optimizer
- **Вхід:** Departments list (назва, поточний бюджет млн грн, мін. необхідний, пріоритет 1–10, ефективність попередніх витрат %), загальний бюджет, fiscal year
- **Параметри:** Optimization target (efficiency/equity/balanced/growth), mandatory spending floors, political constraints
- **Виходи:** Optimal allocation per department (млн грн), % change від поточного, efficiency score gain, equity index, budget utilization forecast, sensitivity analysis (± 10% total budget)
- **Математика:** AQOE O(1) multi-constraint allocation з Pareto front
- **API:** `POST /api/v1/government/budget`
- **Tier:** professional+

#### 5.2 Procurement Fraud Detector
- **Вхід:** Procurement records (JSON) — tender_id, amount, supplier_code, date, category, awarding_official, competition_count, winner_bid_ratio
- **Виходи:** Fraud risk score (0–100) per tender, red flags (sole_sourcing/split_contracts/bid_rigging/related_party/round_amounts), supplier network analysis, official risk profile, total at-risk amount (млн грн), referral recommendation
- **Реальні індикатори (OLAF/GRECO методологія):** bid clustering < 1% difference, same IP bidders, consecutive contract splitting below threshold
- **API:** `POST /api/v1/government/audit`
- **Tier:** professional+

#### 5.3 Urban Infrastructure Planner
- **Вхід:** City map zones (GeoJSON polygon або lat/lon grid), population density per zone, current infrastructure scores (transport/utilities/healthcare/education 0–10), investment options (list з cost та impact), total budget
- **Виходи:** Optimal investment allocation, projected quality-of-life score improvement, coverage change %, ROI per investment type (грн benefit / грн cost), geographic priority map data, phased implementation plan
- **API:** `POST /api/v1/government/urban`
- **Tier:** professional+

#### 5.4 Emergency Resource Dispatcher
- **Вхід:** Incident location (lat/lon + severity 1–5), available units (ambulance/fire/police — lat/lon per unit, capacity), road network constraints
- **Виходи:** Optimal unit assignments (unit_id → incident), estimated arrival time (ETA minutes), Haversine + road factor distance (km), resource utilization %, secondary units on standby, coverage gap alerts
- **API:** `POST /api/v1/government/emergency`
- **Tier:** enterprise+

#### 5.5 Policy Impact Modeler
- **Вхід:** Policy description (text), affected population segments (demographics), implementation timeline, baseline metrics (GDP growth %, unemployment %, poverty rate %), comparable policy examples
- **Виходи:** Projected impact on each metric (Δ% ± confidence interval), distributional impact by income quintile, time-to-effect curve, unintended consequence flags, EU compliance check (if applicable), confidence score
- **AQOE:** amplitude визначає uncertainty width навколо projection
- **API:** `POST /api/v1/government/policy-impact` (новий endpoint)
- **Tier:** enterprise+

#### 5.6 Anti-Corruption Index Calculator
- **Вхід:** Dataset — tender amounts, supplier diversity, bid competition counts, award concentration (Herfindahl index), public officials declarations
- **Виходи:** Composite integrity score (0–100), sub-scores (transparency/competition/oversight/consistency), trend vs prior period, peer comparison (oblast/ministry), risk heat map, GRECO recommendation mapping
- **API:** `POST /api/v1/government/integrity-index` (новий endpoint)
- **Tier:** enterprise+

#### 5.7 AI Government Assistant
- **Quick templates:** "Detect procurement fraud in this tender dataset", "Optimize budget allocation for 12 departments", "Plan emergency response for Kyiv flood scenario", "Assess anti-corruption risk in this ministry"
- **Tier:** professional+

---

## МОДУЛЬ 6: ENERGY GRID WORKBENCH

**Новий файл:** `web-platform/public/energy-workbench.html`  
**Цільова аудиторія:** Укренерго, ДТЕК, NPC Ukrenergo, НКРЕКП, IRENA партнери, енергетичні факультети КПІ  
**Аналог:** Siemens EnergyIP ($2M+), GE APEX

### Інструменти (7 штук):

#### 6.1 Grid Load Balancer
- **Вхід:** Generation sources (type: coal/gas/nuclear/solar/wind/hydro, capacity MW, current output MW, ramp rate MW/min, cost $/MWh), load demand profile (24h × MW), grid frequency (Hz)
- **Виходи:** Optimal dispatch schedule (MW per source per hour), total cost ($/h), renewable share %, CO₂ intensity (gCO₂/kWh), reserve margin %, frequency deviation (Hz), curtailment (MWh)
- **Математика:** Economic dispatch: min Σcᵢ·Pᵢ s.t. ΣPᵢ = P_demand, Pᵢ_min ≤ Pᵢ ≤ Pᵢ_max
- **API:** `POST /api/v1/energy_grid/optimize`
- **Tier:** professional+

#### 6.2 Renewable Integration Analyzer
- **Вхід:** Solar farm (coordinates, capacity MW, tilt angle, azimuth), Wind farm (coordinates, capacity MW, hub height m, power curve), historical irradiance/wind data (або реальні координати для прогнозу)
- **Виходи:** Capacity factor %, P50/P75/P90 annual generation (MWh), curtailment risk %, grid stability impact, LCOE estimate ($/MWh), payback period (years), CO₂ offset (tCO₂/year)
- **API:** `POST /api/v1/energy_grid/renewable` (новий endpoint)
- **Tier:** professional+

#### 6.3 N-1 Contingency Fault Analyzer
- **Вхід:** Grid topology (nodes: buses, edges: lines з impedance Ω + capacity MVA), generation dispatch, load distribution, N-1 scenario (which element to remove)
- **Виходи:** Post-contingency load flow (MW/MVA per line), overloaded lines (> capacity %), voltage violations (< 0.95 або > 1.05 pu), cascade failure risk %, islanding probability, recommended remedial actions
- **Математика:** DC Load Flow approximation з AQOE amplitude для uncertainty
- **API:** `POST /api/v1/energy_grid/contingency` (новий endpoint)
- **Tier:** enterprise+

#### 6.4 Battery Storage Scheduler (BESS)
- **Вхід:** Battery specs (capacity MWh, power MW, round-trip efficiency %, DoD max %), price signal (24h spot prices $/MWh), solar/wind forecast (24h), grid tariff structure
- **Виходи:** Optimal charge/discharge schedule (MW per hour), arbitrage revenue ($/day), self-consumption ratio %, cycle count, SOC trajectory (%), ROI years
- **Математика:** Dynamic programming: max Σpₜ·Pₜ s.t. SOC constraints
- **API:** `POST /api/v1/energy_grid/bess-schedule` (новий endpoint)
- **Tier:** professional+

#### 6.5 Carbon & Emissions Tracker
- **Вхід:** Energy consumption per source (kWh), scope (1/2/3), activity data (fuel liters, travel km, supply chain spend $), GHG protocol version (2023), country grid emission factor
- **Виходи:** Total emissions (tCO₂e), breakdown by scope/source, year-over-year change %, carbon intensity (gCO₂/kWh або gCO₂/$), offset recommendations, EU ETS cost estimate (€), CBAM impact (if applicable)
- **API:** `POST /api/v1/energy_grid/emissions` (новий endpoint)
- **Tier:** starter+

#### 6.6 Demand Response Optimizer
- **Вхід:** Flexible loads (HVAC/industrial/EV charging — power MW, flexibility window, comfort constraints), price signal, grid signal (frequency/congestion), incentive structure ($/MWh)
- **Виходи:** Demand response activation schedule, load shift (MWh), revenue from DR program ($/event), grid benefit (MW peak reduction), customer comfort impact score, aggregated curtailment portfolio
- **API:** `POST /api/v1/energy_grid/demand-response` (новий endpoint)
- **Tier:** enterprise+

#### 6.7 AI Energy Assistant
- **Quick templates:** "Optimize tomorrow's dispatch schedule for minimum cost", "Calculate carbon footprint of this plant", "Find optimal battery charge schedule for day-ahead prices", "Assess N-1 security for this substation outage"
- **Tier:** professional+

---

## МОДУЛЬ 7: MATERIALS SCIENCE WORKBENCH (НОВИЙ МОДУЛЬ)

**Новий файл:** `web-platform/public/materials-workbench.html`  
**Цільова аудиторія:** ІФМ НАН України, КПІ матфак, Укроборонпром R&D, оборонна промисловість, ядерна енергетика (НАЕК "Енергоатом")  
**Немає аналогів за ціною** — Materials Project (безкоштовний academic, але без O(1) optimization)

### Інструменти (7 штук):

#### 7.1 Crystal Structure Analyzer
- **Вхід:** Composition (хімічна формула або elemental ratios), Crystal system (cubic/hexagonal/orthorhombic/тощо), space group (1–230), lattice parameters (a,b,c Å; α,β,γ °)
- **Виходи:** Theoretical density (g/cm³), packing efficiency %, coordination number, Bravais lattice type, X-ray diffraction pattern (d-spacings + intensities), structure stability score (AQOE amplitude)
- **Еталонні дані:** Materials Project database (150K+ structures)
- **API:** `POST /api/v1/materials/crystal` (новий endpoint)
- **Tier:** professional+

#### 7.2 Mechanical Properties Predictor
- **Вхід:** Composition + crystal structure (або material name: Steel 316L/Titanium Grade 5/Al 7075/тощо), temperature (K), processing route (annealed/hardened/cold-worked)
- **Виходи:** Young's modulus E (GPa), Yield strength σ_y (MPa), Ultimate tensile strength UTS (MPa), Elongation % (ductility), Hardness (HV/HRC), Fracture toughness K_IC (MPa·√m), Poisson's ratio ν
- **AQOE:** amplitude модулює uncertainty interval (experimental scatter)
- **API:** `POST /api/v1/materials/mechanical` (новий endpoint)
- **Tier:** professional+

#### 7.3 Thermal Properties Calculator
- **Вхід:** Material composition або name, temperature range (K_min/K_max), phase (solid/liquid/gas)
- **Виходи:** Thermal conductivity κ (W/m·K) at given T, specific heat capacity Cₚ (J/kg·K), thermal diffusivity α (m²/s), melting point (K), thermal expansion coefficient α_L (10⁻⁶/K), Debye temperature (K)
- **API:** `POST /api/v1/materials/thermal` (новий endpoint)
- **Tier:** professional+

#### 7.4 Corrosion Resistance Scorer
- **Вхід:** Alloy composition (wt% elements), environment (pH, temperature, chloride concentration mg/L, dissolved oxygen mg/L, flow velocity m/s, medium: seawater/acid/alkali/soil)
- **Виходи:** Pitting potential E_pit (mV vs SHE), passive film stability score, corrosion rate (mm/year), galvanic series position, ISO 9227 salt spray rating prediction, protection recommendation (coating/CP/inhibitor)
- **API:** `POST /api/v1/materials/corrosion` (новий endpoint)
- **Tier:** enterprise+

#### 7.5 Alloy Phase Diagram Explorer
- **Вхід:** Binary/ternary alloy system (e.g. Fe-Cr-Ni), composition range, temperature range, pressure (atm)
- **Виходи:** Phase boundaries at given T,C, equilibrium phases (α/γ/σ/δ тощо), phase fractions (%), solvus/solidus/liquidus temperatures, intermetallic compound formation zones, spinodal decomposition risk
- **API:** `POST /api/v1/materials/phase-diagram` (новий endpoint)
- **Tier:** enterprise+

#### 7.6 Surface & Coating Analyzer
- **Вхід:** Substrate material, coating material + thickness (μm), deposition method (PVD/CVD/electroplating/thermal spray), service conditions (T, load MPa, abrasive media)
- **Виходи:** Adhesion strength (MPa), hardness ratio coating/substrate, thermal barrier efficiency %, wear rate (mm³/N·m), estimated coating life (hours), failure mode prediction (delamination/oxidation/wear)
- **API:** `POST /api/v1/materials/coating` (новий endpoint)
- **Tier:** enterprise+

#### 7.7 AI Materials Assistant
- **Quick templates:** "Predict fatigue life of Al 2024 at 150°C under cyclic load", "Find corrosion-resistant alloy for seawater at 80°C", "Optimize steel composition for max toughness at -40°C", "Screen coating materials for turbine blade protection"
- **Tier:** professional+

---

## МОДУЛЬ 8: CLIMATE & ENVIRONMENTAL WORKBENCH

**Новий файл:** `web-platform/public/climate-workbench.html`  
**Цільова аудиторія:** ДСНС України, Мінприроди, Держекоінспекція, ЄБРР проекти, UNDP Ukraine, ГФ ЕАО (UNFCCC NDC аналітика)  
**Аналог:** MSCI Climate VaR, Sustainalytics ESG

### Інструменти (7 штук):

#### 8.1 GHG Emissions Calculator (Scope 1/2/3)
- **Вхід:** Activity data per scope — Scope 1 (fuel combustion L, process emissions, fugitive gases kg), Scope 2 (electricity kWh, heat GJ, steam GJ), Scope 3 (purchased goods $, transport km, waste tonnes, employee commute km)
- **Параметри:** GHG Protocol Standard (2023), country emission factors, reporting year, base year
- **Виходи:** Total emissions (tCO₂e), breakdown Scope 1/2/3 (%), GHG by gas (CO₂/CH₄/N₂O/F-gases), intensity per revenue $ or production unit, YoY change %, science-based target gap (SBTi alignment)
- **API:** `POST /api/v1/climate/emissions` (з існуючого climate.py)
- **Tier:** starter+

#### 8.2 Climate Physical Risk Assessor
- **Вхід:** Asset location (lat/lon), asset type (industrial/residential/infrastructure/agriculture), time horizon (2030/2050/2070), RCP scenario (2.6/4.5/8.5)
- **Виходи:** Physical risk scores by hazard (flood/heat/drought/wildfire/sea_level/storm) — probability × severity, financial impact range ($M), adaptation cost estimate ($M), stranded asset risk %, insurance premium adjustment factor
- **API:** `POST /api/v1/climate/physical-risk` (новий endpoint)
- **Tier:** professional+

#### 8.3 Air Quality Index Calculator
- **Вхід:** Pollutant concentrations (PM2.5 μg/m³, PM10, NO₂ μg/m³, O₃ μg/m³, SO₂ μg/m³, CO mg/m³), measurement station location, averaging period (1h/24h/annual)
- **Виходи:** AQI (0–500, US EPA standard), AQI category (Good/Moderate/Unhealthy/Hazardous), dominant pollutant, health recommendations per sensitive group, WHO guideline compliance (2021), exceedance hours per year
- **API:** `POST /api/v1/climate/aqi` (новий endpoint)
- **Tier:** free (public interest tool)

#### 8.4 Water Stress Index
- **Вхід:** River basin або oblast, water demand by sector (agriculture/industry/municipal m³/year), renewable freshwater supply (m³/year), groundwater depletion rate
- **Виходи:** WRI water stress score (0–5), depletion risk level, demand-supply gap (m³/year), efficiency improvement potential %, conflict risk index, 2050 projection under climate scenarios
- **API:** `POST /api/v1/climate/water-stress` (новий endpoint)
- **Tier:** professional+

#### 8.5 Biodiversity Impact Assessor (TNFD Framework)
- **Вхід:** Project location (lat/lon + radius km), project type (mining/construction/agriculture/infrastructure), affected habitat (forest/wetland/grassland hectares), mitigation measures list
- **Виходи:** Species at risk count (IUCN Red List), ecosystem services value ($M/year impacted), TNFD disclosure requirements, biodiversity net gain/loss (BNG score), mitigation hierarchy compliance, Nature-based Solutions recommendations
- **API:** `POST /api/v1/climate/biodiversity` (новий endpoint)
- **Tier:** enterprise+

#### 8.6 ESG Score Calculator
- **Вхід:** Company data — E (emissions intensity, water use, waste), S (employee safety TRIR, gender diversity %, community investment $), G (board independence %, audit quality, anti-corruption policy)
- **Параметри:** Rating methodology (MSCI/Sustainalytics/custom), industry peer group, weighting scheme
- **Виходи:** Composite ESG score (0–100), E/S/G sub-scores, peer percentile ranking, material issue flags per SASB standard, improvement recommendations, investor disclosure template (TCFD/TNFD/GRI)
- **API:** `POST /api/v1/climate/esg-score` (новий endpoint)
- **Tier:** professional+

#### 8.7 AI Climate Assistant
- **Quick templates:** "Calculate Scope 3 emissions for a manufacturing company", "Assess flood risk for a warehouse in Dnipro city", "Generate TCFD climate risk disclosure", "Optimize renewable energy mix for net-zero by 2050"
- **Tier:** professional+

---

## МАТРИЦЯ РОЗПОДІЛУ ІНСТРУМЕНТІВ ЗА ТІРАМИ

```
                        FREE  STARTER  PROFESSIONAL  ENTERPRISE  CONTRACT
─────────────────────────────────────────────────────────────────────────
PHARMA/CHEMISTRY
  VQE Calculator          ✓      ✓          ✓             ✓          ✓
  Drug Screener (basic)          ✓          ✓             ✓          ✓
  ADMET (5 props)                ✓          ✓             ✓          ✓
  Protein Folding                ✓          ✓             ✓          ✓
  Reaction Kinetics              ✓          ✓             ✓          ✓
  Bond Analysis                  ✓          ✓             ✓          ✓
  Drug Screener (batch)                     ✓             ✓          ✓
  ADMET (15 props)                          ✓             ✓          ✓
  AlphaFold pLDDT                           ✓             ✓          ✓
  Eyring TST                                ✓             ✓          ✓
  Drug Screener EU cert                                   ✓          ✓
  ADMET hERG/Ames                                         ✓          ✓
  Lab Assistant (auto)                                    ✓          ✓

FINANCE
  Fraud Detector                 ✓          ✓             ✓          ✓
  VaR/CVaR                                 ✓             ✓          ✓
  Portfolio Optimizer                       ✓             ✓          ✓
  Fixed Income Analyzer                     ✓             ✓          ✓
  Credit Risk Scorer                                      ✓          ✓
  Options Pricer (B-S)                                    ✓          ✓
  Finance AI (auto)                                       ✓          ✓

LOGISTICS
  Route Optimizer (≤50)          ✓          ✓             ✓          ✓
  Demand Forecaster                         ✓             ✓          ✓
  Fleet Maintenance                         ✓             ✓          ✓
  Container Loader 3D                       ✓             ✓          ✓
  Last-Mile Optimizer                       ✓             ✓          ✓
  Supply Chain Resilience                                 ✓          ✓
  Route Optimizer (>50)                                   ✓          ✓

DEFENSE/SECURITY
  Threat Detector                           ✓             ✓          ✓
  Post-Quantum Auditor                      ✓             ✓          ✓
  Vulnerability Scorer                      ✓             ✓          ✓
  OSINT Analyzer                                          ✓          ✓
  Incident Playbook                                       ✓          ✓
  SPI Ring Simulator                                                  ✓

GOVERNMENT
  AQI Calculator          ✓      ✓          ✓             ✓          ✓
  Emissions Calculator    ✓      ✓          ✓             ✓          ✓
  Budget Optimizer                          ✓             ✓          ✓
  Procurement Fraud                         ✓             ✓          ✓
  Urban Planner                             ✓             ✓          ✓
  Emergency Dispatch                                      ✓          ✓
  Policy Impact Modeler                                   ✓          ✓
  Anti-Corruption Index                                   ✓          ✓

ENERGY
  Carbon Tracker          ✓      ✓          ✓             ✓          ✓
  Grid Load Balancer                        ✓             ✓          ✓
  Renewable Integration                     ✓             ✓          ✓
  BESS Scheduler                            ✓             ✓          ✓
  N-1 Contingency                                         ✓          ✓
  Demand Response                                         ✓          ✓

MATERIALS (новий)
  Mechanical Props                          ✓             ✓          ✓
  Thermal Properties                        ✓             ✓          ✓
  Crystal Structure                         ✓             ✓          ✓
  Corrosion Scorer                                        ✓          ✓
  Phase Diagram                                           ✓          ✓
  Coating Analyzer                                        ✓          ✓
```

**Contract clients:** повний доступ до всього, включаючи SPI Ring, custom models, white-label.

---

## ДИЗАЙН-СПЕЦИФІКАЦІЯ WORKBENCH (ОБОВ'ЯЗКОВА ДЛЯ ВСІХ МОДУЛІВ)

### HTML структура кожного workbench

```
<header>        — AQOE logo + module name + tier badge + live status
<hero>          — module title + 5 key stats (throughput/latency/data_sources/complexity/standard)
<nav-tabs>      — 7+ вкладок (інструменти)
  <tab-panel>   — для кожного інструменту:
    <pipeline>  — 5 pipe-steps: Input → AQOE Scan → Domain Logic → holomisha Ψ → Cert
    <grid-2>
      <card>    — ліва: повна форма параметрів
        <formula>    — AQOE формула застосована до даного домену
        <form-group> — per параметр: label (науковий), input, unit, hint
        <btn>        — "RUN [TOOL NAME]"
      </card>
      <result-panel> — права: результати (завжди visible, placeholder до запуску)
        <metric-grid>— 6 метрик з науковими одиницями
        <code-block> — raw computation output
        <cert-block> — EU AI Act certificate (professional+)
      </result-panel>
    </grid-2>
</tab-panel>
<footer>        — AQOE attribution + formula + Come Back Alive
```

### Стандарт форм (обов'язковий)

- **Labels:** UPPERCASE + unit в дужках: `TEMPERATURE (K)`, `MOLECULAR WEIGHT (Da)`, `BOND LENGTH (Å)`
- **Hints:** наукова довідка під полем: `Physiological pH = 7.4`, `Lipinski: MW ≤ 500 Da`
- **Формула у картці:** математична формула застосована в обчисленні (не декоративна)
- **Quick Templates:** 4 кнопки з реальними прикладами з відповідної галузі
- **Placeholder у результатах:** "Configure parameters and click RUN" — НЕ порожньо

### Стандарт результатів (обов'язковий)

- Metric 1: **головний результат** (велика цифра, кольором: green=добре, amber=попередження, red=небезпека)
- Metric 2–4: **підтримуючі показники** з одиницями
- Metric 5: `AQOE Amplitude` (завжди)
- Metric 6: `Engine` (Rust Native / WASM / Python) + ops/sec
- Code block: детальний текстовий output як у терміналі (для копіювання у звіт)
- Cert block (professional+): certificate_id UUID, immutable_hash SHA-256, certainty 0.995, engine

---

## ПРІОРИТЕТ РЕАЛІЗАЦІЇ

### Фаза 1 — Підключити scientists-tools.html до реального API (1–2 дні)
Замінити всі `Math.random()` та hardcoded словники на реальні API-виклики.  
Файл: `web-platform/public/scientists-tools.html` (JS секція від рядка 1444)

### Фаза 2 — Finance Workbench (3–4 дні)
Файли: `finance-workbench.html` + `POST /finance/blackscholes` + `POST /finance/fixed-income` + `POST /finance/credit-risk`

### Фаза 3 — Logistics Workbench (2–3 дні)
Файли: `logistics-workbench.html` + `POST /logistics/bin-pack` + `POST /logistics/resilience` + `POST /logistics/lastmile`

### Фаза 4 — Government & Energy Workbenches (3–4 дні)
Файли: `government-workbench.html` + `energy-workbench.html` + нові endpoints

### Фаза 5 — Defense Workbench (2–3 дні, окремий deploy)
Файли: `defense-workbench.html` + нові endpoints + tier enforcement

### Фаза 6 — Materials Science Workbench (4–5 днів, новий модуль)
Файли: `materials-workbench.html` + `api/routes/materials.py` + `engines/materials_engine.py`

### Фаза 7 — Climate & ESG Workbench (2–3 дні)
Файли: `climate-workbench.html` + нові endpoints (розширення існуючого climate.py)

---

## НОВІ BACKEND ENDPOINTS — ЗВЕДЕНА ТАБЛИЦЯ

| Endpoint | Модуль | Пріоритет |
|----------|--------|-----------|
| `POST /finance/blackscholes` | Finance | Фаза 2 |
| `POST /finance/fixed-income` | Finance | Фаза 2 |
| `POST /finance/credit-risk` | Finance | Фаза 2 |
| `POST /logistics/bin-pack` | Logistics | Фаза 3 |
| `POST /logistics/resilience` | Logistics | Фаза 3 |
| `POST /logistics/lastmile` | Logistics | Фаза 3 |
| `POST /government/policy-impact` | Government | Фаза 4 |
| `POST /government/integrity-index` | Government | Фаза 4 |
| `POST /energy_grid/renewable` | Energy | Фаза 4 |
| `POST /energy_grid/contingency` | Energy | Фаза 4 |
| `POST /energy_grid/bess-schedule` | Energy | Фаза 4 |
| `POST /energy_grid/emissions` | Energy | Фаза 4 |
| `POST /energy_grid/demand-response` | Energy | Фаза 4 |
| `POST /defense/vuln-priority` | Defense | Фаза 5 |
| `POST /defense/osint` | Defense | Фаза 5 |
| `POST /defense/playbook` | Defense | Фаза 5 |
| `POST /materials/crystal` | Materials | Фаза 6 |
| `POST /materials/mechanical` | Materials | Фаза 6 |
| `POST /materials/thermal` | Materials | Фаза 6 |
| `POST /materials/corrosion` | Materials | Фаза 6 |
| `POST /materials/phase-diagram` | Materials | Фаза 6 |
| `POST /materials/coating` | Materials | Фаза 6 |
| `POST /climate/physical-risk` | Climate | Фаза 7 |
| `POST /climate/aqi` | Climate | Фаза 7 |
| `POST /climate/water-stress` | Climate | Фаза 7 |
| `POST /climate/biodiversity` | Climate | Фаза 7 |
| `POST /climate/esg-score` | Climate | Фаза 7 |
| `GET  /license/tools` | Core | Фаза 1 |
| `POST /materials/mechanical` | Materials | Фаза 6 |

---

## ЦІЛЬОВІ УСТАНОВИ — ВІДПОВІДНІСТЬ ІНСТРУМЕНТІВ

| Установа | Тип | Workbench | Ключові інструменти |
|----------|-----|-----------|---------------------|
| НАН України, Відд. хімії | Academic | Molecular Sciences | VQE, Drug Screener, Protein |
| КПІ хімфак / матфак | Academic | Molecular + Materials | Bond Analysis, Crystal Structure |
| КПІ факультет авіаційних систем | Academic | Logistics | VRP, Fleet, Forecasting |
| НАУ (Нац. авіаційний університет) | Academic | Logistics + Energy | Route Opt, Contingency |
| НБУ / Приватбанк | Financial | Finance | Portfolio, Fraud, Fixed Income |
| Укренерго / ДТЕК | Energy | Energy | Grid Balancer, N-1, BESS |
| НАБУ / Рахункова палата | Government | Government | Procurement Fraud, Budget |
| CERT-UA / Держспецзв'язку | Defense | Defense | Threat Detector, PQ Crypto |
| ЗСУ / ГУР МО | Military | Defense (contract) | SPI Ring, OSINT, Playbook |
| Мінприроди / ДСНС | Government/Climate | Climate | AQI, GHG, Physical Risk |
| Укроборонпром R&D | Defense/Materials | Materials + Defense | Corrosion, Mechanical, Crypto |
| НАЕК "Енергоатом" | Energy/Materials | Energy + Materials | Thermal Props, N-1, Coating |
| Schrödinger users | Academic | Molecular Sciences | VQE, ADMET, Protein |
| IBM Quantum users | Academic/Research | Molecular + Materials | VQE (substitute), Crystal |

---

*Документ є незалежною технічною істиною. Будь-яка зміна вимагає явного перегляду цієї специфікації.*  
*A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA · 60% revenue → Come Back Alive Foundation*
