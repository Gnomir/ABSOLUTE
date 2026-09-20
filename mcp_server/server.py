"""
AQOE MCP Server — Analytical Quantum Oracle Emulator
Підключає Claude Desktop / Claude Code до AQOE обчислювального движка.

Запуск (stdio для Claude Desktop):
    python mcp_server/server.py

Встановлення у Claude Desktop:
    Додай до %APPDATA%\\Claude\\claude_desktop_config.json:
    {
      "mcpServers": {
        "aqoe": {
          "command": "python",
          "args": ["D:/A.B.S.O.L.U.T.E/mcp_server/server.py"]
        }
      }
    }
"""

import asyncio
import json
import logging
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

import _api as api
import _pubchem as pubchem

logging.basicConfig(level=logging.WARNING)
server = Server("aqoe")

# K-319 (19.09.2026, партнер): "перевір в cli утіліті, та мсп, там теж ці
# режими повинні бути" -- shared optional "engine" property, spliced into
# every tool below whose backend endpoint actually routes through
# _amplitude()/api/routes/_engine_shared.py (confirmed per-tool by
# reading which endpoint each one calls, not assumed). Sets the real
# X-AQOE-Engine-Mode per-request header (api/middleware/engine_pref.py) --
# same mechanism the website's Settings page and aqoe-cli's --engine flag
# use, highest priority, works with no JWT/license lookup at all. "python"
# deliberately excluded (K-318: never a user-selectable choice).
_ENGINE_PARAM_SCHEMA = {
    "type": "string",
    "enum": list(api.ENGINE_MODES),
    "description": (
        "Опційний вибір обчислювального рушія для цього виклику. "
        "'auto' (типово) — маршрутизація за диском Пуанкаре: N≤1023 → Rust Native, "
        "N>1023 → WASM Log-Scalar. 'rust_native' — макс. швидкість (~1.23B ops/sec), "
        "кап 1023. 'wasm' — log-scalar, 0% похибки проти 100-значного еталону, до 5 млрд. "
        "'wasm_unlimited' — для N понад 5 млрд, Mantissa Horizon (P математично рівно 1.0)."
    ),
}


# ─── Список усіх інструментів ────────────────────────────────────────────────

@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="aqoe_compute",
            description=(
                # K-196 (01.09.2026, terminology-honesty audit): виявлено
                # окремим кириличним grep'ом ("квант", не лише латинським
                # "quantum") — попередній прохід K-187 його пропустив.
                # Формула cos²(2εθ) — точна атрибуція (Grover-похідна O(1)
                # амплітудна ампліфікація), лишається; додано, що це не
                # квантове залізо/симулятор.
                "Обчислює амплітуду A.B.S.O.L.U.T.E.'s O(1) аналітичного "
                "рушія (Grover-похідна формула cos²(2εθ), без квантового "
                "заліза чи симулятора — 'qubits' тут параметр розмірності, "
                "не фізичний кубіт). "
                "Rust Native: до ~1.3B ops/sec (batch, теплий рушій; див. "
                "GET /benchmark/quick для поточного живого вимірювання). "
                "Використовуй для будь-яких оптимізаційних задач: фінанси, "
                "логістика, пошук."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "qubits": {
                        "type": "integer",
                        "description": "Розмір простору пошуку (1–5 000 000 000)",
                        "minimum": 1,
                    },
                    "targets": {
                        "type": "array",
                        "items": {"type": "number", "minimum": 0, "maximum": 1},
                        "description": "Список цільових значень (0.0–1.0)",
                        "minItems": 1,
                        "maxItems": 10000,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["qubits", "targets"],
            },
        ),
        types.Tool(
            name="pharma_screen",
            description=(
                # K-206 (01.09.2026, audit/findings/K.md): honest capability
                # disclosure added for AI agent callers -- see
                # docs/papers/PAPER_PREFILTER_INVENTION_2026.md for the full
                # 32-target external validation this summarizes.
                "Скринінг молекул для drug discovery. 1 000 000 сполук за 42ms. "
                "Перевіряє правила Ліпінського, ADMET-фільтри, розраховує "
                "енергію зв'язку з цільовим білком через 2D Tanimoto-подібність "
                "до курованих реальних активних сполук (ЛІГАНД-орієнтований "
                "пре-фільтр, НЕ фізичний докінг). "
                "ЧЕСНО ПРО МОЖЛИВОСТІ (перевір response.target_match.validation "
                "перед тим, як довіряти ранжуванню): лише 29 зі 133 курованих "
                "цілей зовнішньо валідовано (DUD-E), і з них лише 3 перехресно "
                "перевірено на менш упередженому LIT-PCBA — та сама ціль (ESR1), "
                "той самий метод дав AUC=0.95 на DUD-E, але лише 0.52 (як "
                "монетка) на LIT-PCBA. Для нецільових/неперевірених білків "
                "similarity-скор реальний, але його якість ранжування НЕ "
                "перевірена. Використовуй як дешевий попередній фільтр для "
                "звуження простору пошуку, НІКОЛИ як єдину підставу для дорогого "
                "рішення (синтез, wet-lab тест) без реальної подальшої "
                "верифікації. Повний довідник: mcp_server/AGENT_GUIDE.md."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "smiles_list": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Список SMILES молекул для скринінгу",
                        "minItems": 1,
                        "maxItems": 100000,
                    },
                    "target_protein": {
                        "type": "string",
                        # Live-audit finding (06.09.2026): ACE2 and SARS-CoV-2_protease
                        # are NOT in core/target_reference_screening.py's 133 curated
                        # targets -- an agent following this example literally always
                        # got the "did not match any curated target" fallback. EGFR is
                        # curated and DUD-E-validated.
                        "description": "Назва цільового білка (наприклад: EGFR, IDH1)",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Повернути top-N кандидатів",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 100,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["smiles_list"],
            },
        ),
        types.Tool(
            name="vqe_calculate",
            description=(
                "Квантово-хімічні розрахунки через /chemistry endpoint: VQE, аналіз зв'язків, "
                "кінетика реакцій (Arrhenius), електронегативність, потенціал іонізації, "
                "ентальпія реакції (Hess). "
                "Для reaction_enthalpy: molecule = 'CH4+2O2->CO2+2H2O'. "
                "Для reaction_kinetics: molecule = рядок реакції (наприклад 'CH4+O2')."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "molecule": {
                        "type": "string",
                        "description": (
                            "Молекула (H2O, CO2, C6H6), SMILES, або рядок реакції "
                            "'A+B->C+D' для reaction_enthalpy"
                        ),
                    },
                    "operation": {
                        "type": "string",
                        "enum": [
                            "vqe_compute",
                            "bond_analysis",
                            "reaction_kinetics",
                            "electronegativity",
                            "ionization_potential",
                            "reaction_enthalpy",
                            "mol_properties",
                        ],
                        "description": "Тип розрахунку",
                    },
                    "basis_set": {
                        "type": "string",
                        "enum": ["sto-3g", "6-31g", "cc-pvdz"],
                        "description": "Базисний набір для VQE (default: sto-3g)",
                    },
                    "temperature_k": {
                        "type": "number",
                        "description": "Температура в K для reaction_kinetics (default: 298.15)",
                        "minimum": 1.0,
                        "maximum": 5000.0,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["molecule", "operation"],
            },
        ),
        types.Tool(
            name="pubchem_search",
            description=(
                "Пошук молекул у PubChem — база з 115 мільйонів хімічних сполук. "
                "Повертає SMILES, молекулярну формулу, молекулярну масу."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Назва сполуки або формула (ibuprofen, aspirin, C6H12O6)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Кількість результатів (макс 20)",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 20,
                    },
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="pubchem_similar",
            description=(
                "Знайти молекули структурно схожі на задану (за SMILES). "
                "Корисно для scaffold hopping у drug discovery."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "smiles": {
                        "type": "string",
                        "description": "SMILES молекули-запиту",
                    },
                    "similarity_threshold": {
                        "type": "integer",
                        "description": "Поріг схожості (70–100), default 85",
                        "default": 85,
                        "minimum": 70,
                        "maximum": 100,
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "minimum": 1,
                        "maximum": 50,
                    },
                },
                "required": ["smiles"],
            },
        ),
        types.Tool(
            name="optimize_logistics",
            description=(
                "Логістична оптимізація: маршрути, VRPTW (часові вікна + EU HoS Reg.561/2006), "
                "мультимодальний аналіз (Road/Rail/Sea/Air + IATA DGR), розрахунок вартості перевезення. "
                "O(1) складність — Haversine routing, 50ms для 10K маршрутів."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": [
                            "route_optimize",   # базова оптимізація маршруту
                            "vrptw",            # + часові вікна + HoS compliance
                            "multimodal",       # Road vs Rail vs Sea vs Air
                            "cost_calc",        # вартість перевезення
                            "fleet_optimize",   # управління флотом
                            "demand_forecast",  # прогноз попиту
                        ],
                        "description": "Тип логістичної задачі",
                    },
                    "data": {
                        "type": "object",
                        "description": (
                            "Параметри задачі. "
                            "route_optimize/vrptw: {locations: [{lat,lon,label,earliest_min,latest_min}], num_vehicles, avg_speed_kmh}. "
                            "multimodal: {origin, destination, cargo_type, weight_kg, distance_km, urgency}. "
                            "cost_calc: {vehicle_type, distance_km, toll_zone, cargo_weight_kg}."
                        ),
                    },
                },
                "required": ["operation"],
            },
        ),
        types.Tool(
            name="optimize_finance",
            description=(
                "Фінансова оптимізація: портфель, шахрайство, ризик, "
                "Monte Carlo VaR (Cornish-Fisher + Cholesky), Black-Scholes, "
                "Fixed Income (YTM/Duration), Basel III Credit Risk. O(1), детерміністично."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": [
                            "portfolio_optimize",  # Markowitz portfolio
                            "fraud_detect",        # транзакційний скоринг
                            "risk_assess",         # ринковий ризик
                            "var_calculate",       # Monte Carlo VaR + CVaR (10K симуляцій)
                            "black_scholes",       # опціони call/put + Greeks
                            "fixed_income",        # облігації YTM, Duration, DV01
                            "credit_risk",         # Altman Z' + Basel III PD/LGD/EAD/RWA
                        ],
                        "description": "Тип фінансової задачі",
                    },
                    "data": {
                        "type": "object",
                        "description": (
                            "Параметри задачі. "
                            "var_calculate: {positions: [{symbol,weight_pct,annual_vol_pct,skewness,excess_kurtosis}], portfolio_value, confidence_levels}. "
                            "black_scholes: {spot, strike, rate, volatility, expiry, option_type}. "
                            "fixed_income: {face_value, coupon_rate, periods, market_rate, frequency}. "
                            "credit_risk: {borrower_name, total_assets, total_liabilities, ebitda, collateral_type}."
                        ),
                    },
                },
                "required": ["operation"],
            },
        ),
        types.Tool(
            name="certify_result",
            description=(
                "Видати EU AI Act Article 9 сертифікат для результату обчислення. "
                "SHA-256 незмінний хеш. Підходить для наукових публікацій."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "computation_result": {
                        "type": "object",
                        "description": "Результат обчислення який потрібно сертифікувати",
                    },
                    "domain": {
                        "type": "string",
                        "enum": ["pharma", "chemistry", "logistics", "finance", "defense", "general"],
                        "default": "general",
                    },
                },
                "required": ["computation_result"],
            },
        ),
        types.Tool(
            name="holomisha_verify",
            description=(
                "Верифікація результату через holomisha Ψ — O(√N), "
                "50 знаків точності (Decimal), certainty=0.995. "
                "Обов'язково для публікацій та EU AI Act compliance. "
                "Параметр task_type: optimization | pharma | logistics | finance | defense | government | chemistry."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "amplitude": {
                        "type": "number",
                        "description": "Амплітуда для верифікації (0.001–0.9999)",
                        "minimum": 0.001,
                        "maximum": 0.9999,
                    },
                    "qubits": {
                        "type": "integer",
                        "description": "Розмір простору (1–5 000 000 000)",
                        "minimum": 1,
                    },
                    "task_type": {
                        "type": "string",
                        "enum": [
                            "optimization", "pharma", "logistics", "finance",
                            "defense", "government", "chemistry", "general",
                        ],
                        "description": "Домен задачі для контекстної верифікації (default: optimization)",
                    },
                },
                "required": ["amplitude", "qubits"],
            },
        ),
        types.Tool(
            name="aqoe_benchmark",
            description="Показати поточні метрики продуктивності AQOE двигунів.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        types.Tool(
            name="security_audit",
            description=(
                "Запустити 7-агентний аудит безпеки екосистеми A.B.S.O.L.U.T.E. через "
                "holomisha Ψ Digital Specnaz. Коаліція агентів: SCOUT→GHOST-HUNTER→AEGIS→"
                "SENTINEL→INQUISITOR→JUDGE→VALIDATOR. O(√N) Decimal(50) верифікація. "
                "Повертає verdict (SECURE/HARDENED/REVIEW_NEEDED/CRITICAL), risk score, "
                "знахідки кожного агента та SHA-256 audit proof."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "audit_depth": {
                        "type": "string",
                        "enum": ["quick", "standard", "full"],
                        "description": "Глибина аудиту (default: full)",
                    },
                },
            },
        ),
        types.Tool(
            name="structure_search",
            description=(
                "PubChem структурний пошук: знайти молекули що містять фрагмент (substructure), "
                "є супер-структурою (superstructure), або ідентичні (identity) заданому SMILES. "
                "Повертає [{cid, name, smiles, formula, mw}]. "
                "Корисно для SAR-аналізу: 'знайди всі сполуки, що містять цей scaffold'."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "smiles": {
                        "type": "string",
                        "description": "SMILES фрагмент або повна структура",
                    },
                    "search_type": {
                        "type": "string",
                        "enum": ["substructure", "superstructure", "identity"],
                        "description": "Тип пошуку (default: substructure)",
                        "default": "substructure",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Кількість результатів (1–100, default 20)",
                        "default": 20,
                        "minimum": 1,
                        "maximum": 100,
                    },
                },
                "required": ["smiles"],
            },
        ),
        types.Tool(
            name="admet_batch",
            description=(
                "Batch ADMET-профіль для списку молекул: Lipinski, QED, hERG ризик, "
                "CYP3A4, oral bioavailability, pIC50. До 50 SMILES за виклик. "
                "Повертає відсортований список — найкращі drug candidates на першому місці."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "smiles_list": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Список SMILES молекул (1–50)",
                        "minItems": 1,
                        "maxItems": 50,
                    },
                    "target_protein": {
                        "type": "string",
                        "description": "Цільовий білок для binding score (optional, напр.: EGFR, IDH1)",
                        "default": "",
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": ["qed", "binding", "lipinski"],
                        "description": "Критерій сортування (default: qed)",
                        "default": "qed",
                    },
                    "filter_drug_like": {
                        "type": "boolean",
                        "description": "Відфільтрувати non-drug-like (Lipinski violations > 1)",
                        "default": False,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["smiles_list"],
            },
        ),
        types.Tool(
            name="similarity_screen",
            description=(
                "Двоетапний пошук: (1) PubChem 2D-similarity знаходить структурні аналоги, "
                "(2) AQOE pharma screen ранжує їх за binding affinity до цільового білка. "
                "Ідеально для scaffold hopping + hit expansion у drug discovery."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "smiles": {
                        "type": "string",
                        "description": "SMILES молекули-запиту",
                    },
                    "target_protein": {
                        "type": "string",
                        "description": "Цільовий білок (напр.: EGFR, IDH1)",
                        "default": "EGFR",
                    },
                    "similarity_threshold": {
                        "type": "integer",
                        "description": "Поріг схожості 70–100 (default 80)",
                        "default": 80,
                        "minimum": 70,
                        "maximum": 100,
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Top-N результатів після AQOE ranking (default 10)",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 50,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["smiles"],
            },
        ),
        types.Tool(
            name="registry_lookup",
            description=(
                "Unified compound registry lookup по будь-якому ідентифікатору: "
                "назва (ibuprofen), SMILES, InChIKey (27-char), або CAS-номер (50-78-2). "
                "Повертає canonical SMILES, InChI, MW, молекулярна формула, CID з PubChem."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "identifier": {
                        "type": "string",
                        "description": "Ідентифікатор: назва, SMILES, InChIKey, або CAS",
                    },
                    "identifier_type": {
                        "type": "string",
                        "enum": ["name", "smiles", "inchikey", "cas"],
                        "description": "Тип ідентифікатора (default: auto-detect → name)",
                        "default": "name",
                    },
                },
                "required": ["identifier"],
            },
        ),
        types.Tool(
            name="genomics_analyze",
            description=(
                "Genomics Pipeline — 4 аналітичних інструменти в одному виклику. "
                "analysis_type='codon_optimize': оптимізує кодони ДНК для E.coli/human/yeast, "
                "повертає CAI original/optimized, swap_rate, final_score. "
                "analysis_type='rna_fold': оцінює ΔG вторинної структури РНК (Turner model), "
                "повертає delta_g_kcal_mol, gc_content, stem_loops, folding_stability. "
                "analysis_type='crispr_screen': знаходить PAM-сайти (NGG/NAG/NGA/NNGRRT/TTTN), "
                "скорує 20-nt gRNA (on_target Rule Set 2, off_target_risk seed region), "
                "повертає top_guides sorted by on_target desc. "
                "analysis_type='analyze': авто-детектує тип (DNA/RNA/protein), ORF detection, "
                "GC%, MW, CpG islands, codon adaptation для всіх 3 організмів. "
                "Всі режими використовують O(1) amplitude oracle як ваговий коефіцієнт."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sequence": {
                        "type": "string",
                        "description": "DNA/RNA/protein sequence (ACGTU або amino acids)",
                    },
                    "analysis_type": {
                        "type": "string",
                        "enum": ["codon_optimize", "rna_fold", "crispr_screen", "analyze"],
                        "description": "Тип аналізу (default: analyze)",
                        "default": "analyze",
                    },
                    "organism": {
                        "type": "string",
                        "enum": ["ecoli", "human", "yeast"],
                        "description": "Target organism for codon_optimize (default: ecoli)",
                        "default": "ecoli",
                    },
                    "pam": {
                        "type": "string",
                        "enum": ["NGG", "NAG", "NGA", "NNGRRT", "TTTN"],
                        "description": "PAM sequence for crispr_screen (default: NGG)",
                        "default": "NGG",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Number of top CRISPR guides to return (default: 5)",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 20,
                    },
                    "qubits": {
                        "type": "integer",
                        "description": "Dimensionality parameter for O(1) oracle (default: 1023)",
                        "default": 1023,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": ["sequence"],
            },
        ),
        types.Tool(
            name="cascade_screen",
            description=(
                "Universal Cascade Filter — domain-agnostic multi-stage molecular screening. "
                "5 domain templates: pharma (RO5/ADMET/VQE), antibiotic (loose Lipinski + tight ADMET), "
                "antiviral (binding priority), materials (2-stage, no VQE), genomics (nucleotide analogs). "
                "5 modes: STANDARD (single pass), CALIBRATE (+ escape_rate negative control), "
                "ITERATIVE (3 progressive rounds), VALIDATE (CALIBRATE + pipeline_verdict), "
                "CUSTOM (user-defined stage configs). "
                "All modes use O(1) amplitude oracle + Precognition √N sampling."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "template": {
                        "type": "string",
                        "enum": ["pharma", "antibiotic", "antiviral", "materials", "genomics"],
                        "description": "Domain template (default: pharma)",
                        "default": "pharma",
                    },
                    "mode": {
                        "type": "string",
                        "enum": ["STANDARD", "CALIBRATE", "ITERATIVE", "VALIDATE", "CUSTOM"],
                        "description": "Operating mode (default: STANDARD)",
                        "default": "STANDARD",
                    },
                    "n_compounds": {
                        "type": "integer",
                        "description": "Library size (default: 10000)",
                        "default": 10000,
                        "minimum": 100,
                        "maximum": 1000000,
                    },
                    "target": {
                        "type": "string",
                        "description": "Target protein or material name (default: 'Без мішені' / no target specified)",
                        "default": "Без мішені",
                    },
                    "certify": {
                        "type": "boolean",
                        "description": "Include EU AI Act certificate (default: false)",
                        "default": False,
                    },
                    "engine": _ENGINE_PARAM_SCHEMA,
                },
                "required": [],
            },
        ),
        types.Tool(
            name="prefilter_screen",
            description=(
                "Batch Grover Pre-Filter (K-249/K-253/K-254/K-257) — real 3-stage "
                "cascade screen for a batch of compounds: Stage 0 Zero-IO (structural "
                "gate: valid SMILES + Lipinski Rule-of-Five + no PAINS), Stage 1 "
                "Hilbert-Tree (O(log N) pruning + O(1) amplitude score vs each "
                "compound's own pharmacophore_dim_n), Stage 2 Entropic Tensor (3D "
                "conformational entropy/rigidity/steric refinement -> final score + "
                "real ΔG kcal/mol estimate). Each stage independently live-benchmarked "
                "before assembly (180-502M rec/sec, 19-22M rec/sec, 21-74M eval/sec "
                "respectively). Optional Stage 3 (off by default): supply "
                "reference_active_smiles (real known actives for YOUR OWN target, any "
                "target, not limited to a curated list) to re-rank Stage-2 survivors "
                "by real 2D Tanimoto similarity (RDKit Morgan fingerprints) blended "
                "into the final score — the caller decides whether to use this and at "
                "what weight; the platform never verifies the references are "
                "genuinely active. curated_target (K-260) is an alternative to "
                "reference_active_smiles, picking from an already-curated real ChEMBL "
                "target list. structural_filter/gate_on_structural_filter (K-265) choose "
                "a real, named RDKit FilterCatalog (default PAINS) and optionally make "
                "Stage 0 actually gate on it, not just annotate it. cascade_depth "
                "(K-265) trades ranking granularity for speed (stage0_only/stage0_1/full, "
                "default full). detailed_rejection_log (K-262) records why each excluded "
                "candidate was dropped. certify (K-276) runs a real EU AI Act Article 9 "
                "assessment and, if compliant, issues a real compliance certificate. "
                "Returns per-compound results plus a funnel "
                "(stage0_survivors / stage1_survivors / total_retained), an audit_hash "
                "(reproducibility fingerprint, K-261), rejection_log when requested, and "
                "eu_ai_act_certificate when requested — the same fields the website and "
                "aqoe-cli expose, not a subset."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "compounds": {
                        "type": "array",
                        "description": "Compounds to screen (up to 10 000)",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string", "description": "Compound id (auto-generated if omitted)"},
                                "smiles": {"type": "string", "description": "SMILES string"},
                                "n": {"type": "number", "description": "Per-compound pharmacophore_dim_n override (defaults to pharmacophore_dim_n)"},
                            },
                            "required": ["smiles"],
                        },
                        "minItems": 1,
                        "maxItems": 10000,
                    },
                    "min_score": {
                        "type": "number", "description": "Minimum final Stage 2 score to retain a candidate (default: 0.85)",
                        "default": 0.85, "minimum": 0.0, "maximum": 1.0,
                    },
                    "top_k": {
                        "type": "integer", "description": "Max survivors to keep (default: 100)",
                        "default": 100, "minimum": 1, "maximum": 10000,
                    },
                    "pharmacophore_dim_n": {
                        "type": "number",
                        "description": "Default search-space dimensionality n for compounds without their own 'n' (mathematical parameter, not physical qubits; default: 78.0)",
                        "default": 78.0, "minimum": 1.0, "maximum": 1023.0,
                    },
                    "target_pocket_volume_angstrom3": {
                        "type": "number", "description": "Target binding-pocket volume for Stage 2's steric clash penalty, Å³ (default: 250.0)",
                        "default": 250.0, "minimum": 1.0,
                    },
                    "reference_active_smiles": {
                        "type": "array",
                        "description": "OPTIONAL (K-257): known real active-compound SMILES for YOUR target. When set, Stage-2 survivors are re-ranked by real Tanimoto similarity blended into the final score. Off unless you provide this.",
                        "items": {"type": "string"},
                        "default": [],
                    },
                    "target_similarity_weight": {
                        "type": "number",
                        "description": "Weight of Target-Aware Tanimoto similarity in the blended final score (1-weight applies to the Stage-2 score). Only used when reference_active_smiles is set. Higher values can substantially reorder results — verify your reference set's quality first.",
                        "default": 0.5, "minimum": 0.0, "maximum": 1.0,
                    },
                    "curated_target": {
                        "type": "string",
                        "description": "OPTIONAL (K-260): alternative to reference_active_smiles -- pick one of the already-curated targets from the real ChEMBL potent-actives set (see GET /pharma/prefilter/curated-targets on the site/CLI for the list) instead of supplying your own reference SMILES. Mutually exclusive with reference_active_smiles.",
                    },
                    "detailed_rejection_log": {
                        "type": "boolean",
                        "description": "OPTIONAL (K-262): record WHY each excluded candidate was dropped (which stage, which check), capped at 500 entries, instead of only the aggregate funnel counts. Off by default -- adds bookkeeping overhead per candidate.",
                        "default": False,
                    },
                    "structural_filter": {
                        "type": "string",
                        "description": "OPTIONAL (K-265): which real, named RDKit FilterCatalog to report on each Stage-2 survivor (PAINS/BRENK/NIH/ZINC/CHEMBL_* -- see GET /pharma/prefilter/filter-catalogs for the full list). Default PAINS. Informational unless gate_on_structural_filter is also set.",
                        "default": "PAINS",
                    },
                    "gate_on_structural_filter": {
                        "type": "boolean",
                        "description": "OPTIONAL (K-265): when true, Stage 0 ACTUALLY excludes candidates with a real match in structural_filter, not just annotates them.",
                        "default": False,
                    },
                    "cascade_depth": {
                        "type": "string",
                        "enum": ["stage0_only", "stage0_1", "full"],
                        "description": "OPTIONAL (K-265): 'stage0_only' stops after the structural gate (fastest, no numeric ranking -- score_p=1.0 for all survivors); 'stage0_1' stops after Hilbert-Tree scoring (no 3D/ΔG); 'full' (default) runs the complete cascade.",
                        "default": "full",
                    },
                    "certify": {
                        "type": "boolean",
                        "description": "OPTIONAL (K-276): run a real EU AI Act Article 9 risk-management assessment for this job and, if compliant, issue a real immutable-hash compliance certificate. Never blocks or changes the cascade's own accept/reject behavior; purely additive, off by default.",
                        "default": False,
                    },
                },
                "required": ["compounds"],
            },
        ),
        types.Tool(
            name="unified_pipeline_screen",
            description=(
                "Unified 9-Stage Pipeline (K-294/K-304) — real end-to-end screen: "
                "the Batch Grover Pre-Filter (Stage 0 Zero-IO gate, Stage 1 Hilbert-"
                "Tree pruning, Stage 2 Entropic Tensor 3D/ΔG refinement) feeding "
                "directly into the Discovery Pipeline (Stage 3 O(1) oracle amplitude, "
                "Stage 4 Target-Aware Tanimoto when curated_target is set, Stage 5 "
                "composite scoring, Stage 6 holomisha Ψ proof, Stage 7 rich ADMET — "
                "IC50/pIC50/QED/potency-class/hERG/CYP3A4/DILI/BBB, Stage 8 optional "
                "EU AI Act Article 9 certification) as ONE job, instead of running "
                "prefilter_screen and a separate Discovery scan by hand and merging "
                "results yourself. Same underlying cascade as prefilter_screen for "
                "Stage 0-2 (same min_score/top_k/pharmacophore_dim_n/cascade_depth/"
                "structural_filter/gate_on_structural_filter/detailed_rejection_log "
                "semantics), plus curated_target (K-260 catalog) for Stage 4 instead "
                "of prefilter_screen's free-form reference_active_smiles. Returns "
                "the Stage 0-2 funnel counts, holomisha_certainty, and per-compound "
                "results carrying the full ADMET/potency fields — the same shape "
                "the site and aqoe-cli's 'aqoe unified' command expose."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "compounds": {
                        "type": "array",
                        "description": "Compounds to screen (up to 10 000)",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string", "description": "Compound id (auto-generated if omitted)"},
                                "smiles": {"type": "string", "description": "SMILES string"},
                                "n": {"type": "number", "description": "Per-compound pharmacophore_dim_n override (defaults to pharmacophore_dim_n)"},
                            },
                            "required": ["smiles"],
                        },
                        "minItems": 1,
                        "maxItems": 10000,
                    },
                    "curated_target": {
                        "type": "string",
                        "description": "OPTIONAL: a real, already-curated target from the ChEMBL potent-actives "
                                        "set (see GET /pharma/prefilter/curated-targets on the site/CLI) for "
                                        "Stage 4's Target-Aware Tanimoto ranking. Omit for untargeted scoring only.",
                    },
                    "min_score": {
                        "type": "number", "description": "Minimum Stage 0-2 score to survive into Discovery's Stage 3-8 (default: 0.85)",
                        "default": 0.85, "minimum": 0.0, "maximum": 1.0,
                    },
                    "top_k": {
                        "type": "integer", "description": "Max Stage-2 survivors carried into Stage 3-8 (default: 100) — bounds ADMET/holomisha/certification cost",
                        "default": 100, "minimum": 1, "maximum": 10000,
                    },
                    "pharmacophore_dim_n": {
                        "type": "number",
                        "description": "Default search-space dimensionality n for compounds without their own 'n' (default: 78.0)",
                        "default": 78.0, "minimum": 1.0, "maximum": 1023.0,
                    },
                    "target_pocket_volume_angstrom3": {
                        "type": "number", "description": "Target binding-pocket volume for Stage 2's steric clash penalty, Å³ (default: 250.0)",
                        "default": 250.0, "minimum": 1.0,
                    },
                    "qubits": {
                        "type": "integer", "description": "O(1) oracle qubits for Stage 3 (default: 1023)",
                        "default": 1023, "minimum": 1, "maximum": 5000000000,
                    },
                    "structural_filter": {
                        "type": "string",
                        "description": "Real, named RDKit FilterCatalog reported on each Stage-2 survivor (default: PAINS).",
                        "default": "PAINS",
                    },
                    "gate_on_structural_filter": {
                        "type": "boolean",
                        "description": "When true, Stage 0 actually excludes structural_filter matches, not just annotates them.",
                        "default": False,
                    },
                    "cascade_depth": {
                        "type": "string",
                        "enum": ["stage0_only", "stage0_1", "full"],
                        "description": "Depth of Stage 0-2 (default: full). Stage 3-8 still run on whatever survives.",
                        "default": "full",
                    },
                    "detailed_rejection_log": {
                        "type": "boolean",
                        "description": "Record why each excluded Stage 0-2 candidate was dropped, capped at 500 entries.",
                        "default": False,
                    },
                    "certify": {
                        "type": "boolean",
                        "description": "Stage 8: run a real EU AI Act Article 9 assessment and issue a real "
                                        "immutable-hash certificate if compliant. Purely additive, off by default.",
                        "default": False,
                    },
                },
                "required": ["compounds"],
            },
        ),
        types.Tool(
            name="prefilter_docking_export",
            description=(
                "K-270 — real RDKit 3D-conformer export of a completed prefilter_"
                "screen job's top survivors, ready to hand off to a docking tool. "
                "Uses the SAME embedding pattern already live in this platform's "
                "VQE engine: ETKDG 3D embedding (with a random-coordinate retry on "
                "failure), MMFF94 force-field optimization with a UFF fallback when "
                "MMFF has no parameters for the structure. Honest scope: this "
                "produces a real 3D-embedded SDF, NOT AutoDock-ready PDBQT — "
                "generating correct PDBQT (Gasteiger charges, AutoDock atom typing, "
                "a rotatable-bond torsion tree) needs the researcher's own OpenBabel "
                "(`obabel in.sdf -O out.pdbqt -m`) or AutoDockTools before docking "
                "(Vina/Gnina/Schrodinger Glide). 3D embedding is far more expensive "
                "per compound than the cascade's own vectorized stages, so only the "
                "top_n survivors by score are embedded, not the whole job."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "job_id": {
                        "type": "string",
                        "description": "job_id from a completed prefilter_screen call",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Max survivors to 3D-embed, ranked by score (default: 50, max: 200)",
                        "default": 50, "minimum": 1, "maximum": 200,
                    },
                },
                "required": ["job_id"],
            },
        ),
        types.Tool(
            name="alphafold_protein_lookup",
            description=(
                "K-271 — real protein structure lookup via AlphaFold DB (200M+ "
                "structures) + UniProt, by protein/gene name or UniProt accession "
                "ID. Already live on the medicine-portal site (/ask, protein tab) "
                "via POST /pharma-chem/protein[-batch] — this tool was the only "
                "one of the platform's 3 client interfaces (site/CLI/MCP) missing "
                "it. Returns, per protein: uniprot_id, sequence_length, "
                "plddt_score (AlphaFold confidence), confidence_tier, "
                "has_structure. Defaults to the human ortholog when organism is "
                "not specified -- an unfiltered 'EGFR' query is known to return "
                "the Apis mellifera (honeybee) ortholog otherwise (K-208)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "proteins": {
                        "type": "array",
                        "description": "1-50 protein/gene names or UniProt accession IDs, e.g. ['insulin', 'BRCA1', 'P01308']",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "maxItems": 50,
                    },
                    "organism": {
                        "type": "string",
                        "description": "Species filter (default: 'human'). Ignored for a direct UniProt accession ID query.",
                        "default": "human",
                    },
                },
                "required": ["proteins"],
            },
        ),
        types.Tool(
            name="holomisha_certify",
            description=(
                "ІСТИНІ Zakartovanist 8-Level Code Certification. "
                "Runs the full ISTINI chain: PrecognitionEngine(φ-fractal) → "
                "OracleSyntheticAgent(FxHash64+Bayesian) → ConstitutionVerifier(4-Level) → "
                "SacredGeometryOperator(φ+π+e) → ISTINICertifier. "
                "Returns Zakartovanist level 1–8: "
                "1=IMPERIL (zero_state_integrity_loss), 2=CRITICAL (memory), "
                "3=VIGILANT (logic_invariant), 4=GUARDED (infinite_loop), "
                "5=FIRMA (certified, harmonic<0.5), 6=FORTIS (harmonic<0.7), "
                "7=ALTA (harmonic<0.9), 8=MAXIMA (harmonic≥0.9). "
                "is_certified=True iff level≥5. Proof chain: SHA-256(precog|oracle|constitution|harmonic). "
                "Deterministic: same seed + same code → identical certificate."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "code_text": {
                        "type": "string",
                        "description": "Source code to certify (any language, up to 500 000 chars)",
                        "maxLength": 500000,
                    },
                    "seed": {
                        "type": "integer",
                        "description": "Deterministic seed for φ-fractal scan (default: 0xDEADBEEFCAFEBABE)",
                        "default": 16045690984833335742,
                    },
                    "include_component_seals": {
                        "type": "boolean",
                        "description": "Return all 4 component seals in response (default: false)",
                        "default": False,
                    },
                },
                "required": ["code_text"],
            },
        ),
        types.Tool(
            name="holomisha_self_heal",
            description=(
                "ІСТИНІ Autonomous Code Healing — certify + generate patches in one call. "
                "Runs ISTINICertifier first. If violations found (level 1–4), "
                "automatically activates SmithAgent (patch generator) + ExorcistAgent (verify patches). "
                "Returns: Zakartovanist certificate + actionable patch recommendations + "
                "heal_approved status + heal_report_root proof chain. "
                "heal_report_root = SHA-256(cert_root|smith_proof_hash|exorcist_seal). "
                "Use when you want to both certify AND fix code. "
                "Deterministic: same seed + same code → identical report."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "code_text": {
                        "type": "string",
                        "description": "Source code to certify and heal (any language, up to 500 000 chars)",
                        "maxLength": 500000,
                    },
                    "seed": {
                        "type": "integer",
                        "description": "Deterministic seed for φ-fractal scan (default: 0xDEADBEEFCAFEBABE)",
                        "default": 16045690984833335742,
                    },
                },
                "required": ["code_text"],
            },
        ),
    ]


# ─── Обробники ───────────────────────────────────────────────────────────────

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    try:
        result = await _dispatch(name, arguments)
        return [types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
    except Exception as e:
        return [types.TextContent(type="text", text=f"Помилка: {e}")]


async def _dispatch(name: str, args: dict) -> dict:
    """K-319 (19.09.2026): every tool call may carry an optional "engine"
    argument (auto/rust_native/wasm/wasm_unlimited) -- pulled out here,
    once, for ALL tools, rather than threading it through every one of
    the ~300 api.post/api.get call sites in _dispatch_inner below. Sets
    the same X-AQOE-Engine-Mode per-request header the website's
    Settings page and the aqoe-cli --engine flag use
    (api/middleware/engine_pref.py) -- highest-priority override,
    works with no JWT/tier lookup at all, exactly what an API-key-only
    MCP client needs.
    """
    engine = args.pop("engine", None)
    if engine is not None and engine not in api.ENGINE_MODES:
        return {
            "error": f"Unknown engine '{engine}'. Valid: {', '.join(api.ENGINE_MODES)}",
        }
    token = api.set_engine_override(engine)
    try:
        return await _dispatch_inner(name, args)
    finally:
        api.reset_engine_override(token)


async def _dispatch_inner(name: str, args: dict) -> dict:  # noqa: C901

    # ── aqoe_compute ──────────────────────────────────────────────────────────
    if name == "aqoe_compute":
        qubits = args["qubits"]
        targets = args.get("targets", [0.5])
        return await api.post("/optimize", {
            "engine": "general",
            "qubit_count": qubits,
            # locations interpreted as target probes; [[t, 0.0]] avoids spurious 2-D semantics
            "locations": [[float(t), 0.0] for t in targets],
            "constraints": {"raw_targets": targets},
        })

    # ── pharma_screen ─────────────────────────────────────────────────────────
    if name == "pharma_screen":
        raw = args.get("smiles_list", [])
        # Uses /pharma/screen-smiles (not /pharma/screen with hand-built Compound
        # dicts) so real descriptors are estimated server-side from each SMILES
        # (_descriptors_from_smiles) instead of every compound sharing a fake
        # molecular_weight=300.0 placeholder — found 2026-08-01: the old code
        # here made every compound in a batch score identically regardless of
        # its actual structure, since MW/logP/HBD/HBA/RotB all came from the
        # same hardcoded stand-in rather than the real SMILES.
        payload: dict = {
            "compounds": raw,
            # Live-audit finding (06.09.2026): "ACE2" is not a curated target
            # (core/target_reference_screening.py) -- switched fallback to
            # EGFR, which is.
            "target_protein": args.get("target_protein", "EGFR"),
        }
        # 30.08.2026 (cross-ecosystem consistency audit, live-verified two real
        # bugs against a running container):
        # 1. "top_n" is documented in this tool's own inputSchema ("Повернути
        #    top-N кандидатів") but was never actually forwarded to the API at
        #    all -- live dispatch test: top_n=1 requested against 10 real
        #    approved-drug SMILES, 2 hits came back regardless. Fixed by
        #    passing it through as the endpoint's own `top_hits` field.
        # 2. binding_threshold_kcal was NOT in this tool's public inputSchema
        #    (a caller can never actually set it) yet the handler hardcoded a
        #    competing fallback of -8.0 here, silently diverging from
        #    ScreenSmilesRequest.binding_threshold_kcal's own server-side
        #    default of -7.0 (api/routes/pharma.py) -- which is exactly what
        #    the medicine-portal UI's screen page also defaults to
        #    (`useState('-7')`). Live-verified this is not cosmetic: the same
        #    5-compound batch against ACE2 returns 2 hits at -7.0 vs 1 hit at
        #    -8.0. Fixed by never inventing a second default here at all --
        #    omit the key entirely unless a caller explicitly supplies one
        #    (schema still doesn't expose it, so today that means every call
        #    inherits the server's own single source of truth instead of a
        #    silently-diverging MCP-only value).
        if "top_n" in args:
            payload["top_hits"] = args["top_n"]
        if "binding_threshold_kcal" in args:
            payload["binding_threshold_kcal"] = args["binding_threshold_kcal"]
        result = await api.post("/pharma/screen-smiles", payload)
        # Expose Reality-Upgrade v2.0 fields if present (IC50/pIC50/QED/hERG)
        if isinstance(result.get("hits"), list):
            for hit in result["hits"]:
                for field in ("ic50_nm", "pic50", "qed_score", "drug_potency_class",
                              "herg_risk", "cyp3a4_risk", "oral_bioavailability_class"):
                    hit.setdefault(field, None)
        return result

    # ── vqe_calculate — BUG-01 fix: route to /chemistry, not /pharma-chem ────
    if name == "vqe_calculate":
        operation = args.get("operation", "vqe_compute")
        molecule_input = args["molecule"]
        payload: dict = {"operation": operation}

        if operation == "reaction_kinetics":
            payload["reaction"] = molecule_input
            payload["temperature_k"] = args.get("temperature_k", 298.15)
        elif operation == "reaction_enthalpy":
            if "->" in molecule_input:
                left, right = molecule_input.split("->", 1)
                payload["reactants"] = [r.strip() for r in left.split("+") if r.strip()]
                payload["products"] = [p.strip() for p in right.split("+") if p.strip()]
            else:
                # Single molecule: compute self-enthalpy
                payload["reactants"] = [molecule_input]
                payload["products"] = [molecule_input]
        else:
            # vqe_compute / bond_analysis / electronegativity / ionization_potential / mol_properties
            payload["molecule"] = molecule_input
            if args.get("basis_set"):
                payload["basis_set"] = args["basis_set"]

        result = await api.post("/chemistry", payload)
        # /chemistry wraps data in .result — unwrap for caller convenience
        return result.get("result", result)

    # ── pubchem_search ────────────────────────────────────────────────────────
    if name == "pubchem_search":
        molecules = await pubchem.search_by_name(args["query"], limit=args.get("limit", 5))
        return {
            "query": args["query"],
            "found": len(molecules),
            "molecules": molecules,
            "source": "PubChem (115M compounds)",
        }

    # ── pubchem_similar ───────────────────────────────────────────────────────
    if name == "pubchem_similar":
        smiles_list = await pubchem.get_similar(
            args["smiles"],
            threshold=args.get("similarity_threshold", 85),
            limit=args.get("limit", 20),
        )
        return {
            "query_smiles": args["smiles"],
            "found": len(smiles_list),
            "similar_smiles": smiles_list,
            "source": "PubChem 2D fingerprint similarity",
        }

    # ── optimize_logistics ────────────────────────────────────────────────────
    if name == "optimize_logistics":
        operation = args.get("operation", "route_optimize")
        data = args.get("data") or {}

        if operation == "route_optimize":
            raw_locs = data.get("locations", [[50.45, 30.52], [49.99, 36.23]])
            locations = [
                {"lat": loc[0], "lon": loc[1]} if isinstance(loc, (list, tuple)) else loc
                for loc in raw_locs
            ]
            return await api.post("/logistics/route", {
                "locations": locations,
                "num_vehicles": data.get("num_vehicles", 1),
                "optimize_for": data.get("optimize_for", "distance"),
                "avg_speed_kmh": data.get("avg_speed_kmh", 60.0),
            })

        if operation == "vrptw":
            # Vehicle Routing with Time Windows (EU Reg. 561/2006 HoS)
            raw_locs = data.get("locations", [
                {"lat": 50.45, "lon": 30.52, "label": "Depot"},
                {"lat": 49.99, "lon": 36.23, "label": "Stop 1",
                 "earliest_min": 480, "latest_min": 720, "service_time_min": 30,
                 "demand_kg": 200, "priority": "high"},
            ])
            return await api.post("/logistics/route", {
                "locations": raw_locs,
                "num_vehicles": data.get("num_vehicles", 1),
                "optimize_for": data.get("optimize_for", "time"),
                "avg_speed_kmh": data.get("avg_speed_kmh", 60.0),
                "vehicle_capacity_kg": data.get("vehicle_capacity_kg", 1000.0),
                "start_time_min": data.get("start_time_min", 480),
            })

        if operation == "multimodal":
            return await api.post("/logistics/multimodal", {
                "origin": data.get("origin", "Kyiv, Ukraine"),
                "destination": data.get("destination", "Warsaw, Poland"),
                "cargo_type": data.get("cargo_type", "general"),
                "weight_kg": data.get("weight_kg", 1000.0),
                "distance_km": data.get("distance_km", 800.0),
                "urgency": data.get("urgency", "standard"),
                "dangerous_goods": data.get("dangerous_goods", False),
            })

        if operation == "cost_calc":
            return await api.post("/logistics/cost", {
                "vehicle_type": data.get("vehicle_type", "truck_7.5t"),
                "distance_km": data.get("distance_km", 500.0),
                "toll_zone": data.get("toll_zone", "EU"),
                "cargo_weight_kg": data.get("cargo_weight_kg", 5000.0),
                "include_driver_costs": data.get("include_driver_costs", True),
            })

        if operation == "fleet_optimize":
            return await api.post("/logistics/fleet", {
                "vehicles": data.get("vehicles", [{"id": "v1", "capacity": 100}]),
                "forecast_days": data.get("forecast_days", 7),
            })

        if operation == "demand_forecast":
            return await api.post("/logistics/forecast", {
                "history": data.get("history", [100, 110, 105, 120]),
                "horizon": data.get("horizon", 7),
            })

        return {"error": f"Unknown logistics operation: {operation!r}. "
                         f"Valid: route_optimize, vrptw, multimodal, cost_calc, fleet_optimize, demand_forecast"}

    # ── optimize_finance ──────────────────────────────────────────────────────
    if name == "optimize_finance":
        operation = args.get("operation", "portfolio_optimize")
        data = args.get("data") or {}

        if operation == "portfolio_optimize":
            raw_assets = data.get("assets", [
                {"symbol": "BTC", "expected_return_pct": 45.0, "volatility_pct": 80.0},
                {"symbol": "ETH", "expected_return_pct": 35.0, "volatility_pct": 70.0},
            ])
            return await api.post("/finance/portfolio", {
                "assets": raw_assets,
                "budget": data.get("budget", 10000.0),
                "risk_tolerance": data.get("risk_tolerance", "moderate"),
            })

        if operation == "fraud_detect":
            raw_txs = data.get("transactions", [{"amount": 999.99}])
            transactions = [
                {"tx_id": tx.get("tx_id", f"tx_{i}"), "amount": tx.get("amount", 0.0),
                 **{k: tx[k] for k in ("merchant_category",) if k in tx}}
                for i, tx in enumerate(raw_txs)
            ]
            return await api.post("/finance/fraud", {
                "transactions": transactions,
                "sensitivity": data.get("sensitivity", 0.85),
            })

        if operation == "risk_assess":
            return await api.post("/finance/risk", {
                "positions": data.get("positions", [
                    {"symbol": "BTC", "quantity": 1.0, "price": 45000.0}
                ]),
                "portfolio_value": data.get("portfolio_value", 45000.0),
            })

        if operation == "var_calculate":
            # Monte Carlo VaR v3.0 — Cornish-Fisher + Cholesky + antithetic variates
            positions = data.get("positions", [
                {"symbol": "BTC", "weight_pct": 60, "annual_vol_pct": 80,
                 "skewness": -0.5, "excess_kurtosis": 2.0},
                {"symbol": "ETH", "weight_pct": 40, "annual_vol_pct": 70,
                 "skewness": -0.3, "excess_kurtosis": 1.5},
            ])
            return await api.post("/finance/var", {
                "positions": positions,
                "portfolio_value": data.get("portfolio_value", 100000.0),
                "confidence_levels": data.get("confidence_levels", [0.95, 0.99]),
                "n_simulations": data.get("n_simulations", 10000),
                "horizon_days": data.get("horizon_days", 1),
                "include_stress_test": data.get("include_stress_test", True),
            })

        if operation == "black_scholes":
            return await api.post("/finance/blackscholes", {
                "spot": data.get("spot", 100.0),
                "strike": data.get("strike", 100.0),
                "rate": data.get("rate", 0.05),
                "volatility": data.get("volatility", 0.2),
                "expiry": data.get("expiry", 1.0),
                "option_type": data.get("option_type", "call"),
                "dividend_yield": data.get("dividend_yield", 0.0),
            })

        if operation == "fixed_income":
            return await api.post("/finance/fixed-income", {
                "face_value": data.get("face_value", 1000.0),
                "coupon_rate": data.get("coupon_rate", 0.05),
                "periods": data.get("periods", 10),
                "market_rate": data.get("market_rate", 0.05),
                "frequency": data.get("frequency", 2),
                "bond_name": data.get("bond_name", "Generic Bond"),
            })

        if operation == "credit_risk":
            return await api.post("/finance/credit-risk", {
                "borrower_name": data.get("borrower_name", "Corporate"),
                "total_assets": data.get("total_assets", 1000000.0),
                "total_liabilities": data.get("total_liabilities", 500000.0),
                "ebitda": data.get("ebitda", 100000.0),
                "interest_expense": data.get("interest_expense", 25000.0),
                "current_assets": data.get("current_assets", 200000.0),
                "current_liabilities": data.get("current_liabilities", 100000.0),
                "retained_earnings": data.get("retained_earnings", 50000.0),
                "collateral_type": data.get("collateral_type", "real_estate"),
                "collateral_coverage": data.get("collateral_coverage", 1.2),
                "country": data.get("country", "UA"),
            })

        return {"error": f"Unknown finance operation: {operation!r}. "
                         f"Valid: portfolio_optimize, fraud_detect, risk_assess, var_calculate, "
                         f"black_scholes, fixed_income, credit_risk"}

    # ── certify_result — BUG-03 fix + auto-chain holomisha ───────────────────
    if name == "certify_result":
        domain = args.get("domain", "general")
        result = args["computation_result"]
        system_id = result.get("system_id", "mcp-tool-result")

        # Step 1: EU AI Act Article 9 assessment
        assess = await api.post("/compliance/article9/assess", {
            "system_id": system_id,
            "system_name": result.get("system_name", "AQOE MCP Result"),
            "domain": domain,
            "description": str(result)[:500],
        })
        assessment_id = assess.get("assessment_id", "")
        if not assessment_id:
            return assess

        # Step 2: issue certificate
        cert = await api.post("/compliance/article9/certify", {
            "system_id": system_id,
            "assessment_id": assessment_id,
        })

        # Step 3: auto-chain holomisha Ψ verification (non-fatal)
        try:
            amplitude = float(result.get("amplitude", result.get("confidence", 0.99)))
            amplitude = min(max(amplitude, 0.001), 0.9999)
            qubits = int(result.get("qubits", result.get("qubit_count", 100)))
            verify = await api.post("/synergy/verify-architecture", {
                "amplitude": amplitude,
                "architecture": {"type": "eu_ai_act_cert", "domain": domain},
                "task_type": domain,
            })
            cert["holomisha_certainty"] = verify.get("certainty")
            cert["holomisha_verified"] = verify.get("verified", False)
        except Exception:
            cert["holomisha_certainty"] = None
            cert["holomisha_verified"] = False

        return cert

    # ── holomisha_verify — parametric task_type ───────────────────────────────
    if name == "holomisha_verify":
        return await api.post("/synergy/verify-architecture", {
            "amplitude": args["amplitude"],
            "architecture": {"type": "grover_o1", "qubits": args["qubits"]},
            "task_type": args.get("task_type", "optimization"),
        })

    # ── aqoe_benchmark — live history + specs ────────────────────────────────
    if name == "aqoe_benchmark":
        specs = await api.get("/benchmark/specs")
        try:
            history = await api.get("/benchmark/history", {"limit": 5})
            recent = history.get("runs", history.get("history", []))
            specs["recent_runs"] = recent[:3]
        except Exception:
            specs["recent_runs"] = []
        return specs

    # ── security_audit — 7-agent Digital Specnaz coalition ───────────────────
    if name == "security_audit":
        audit_depth = args.get("audit_depth", "full")
        result = await api.post("/security/audit", {"audit_depth": audit_depth})
        return {
            "audit_id": result.get("audit_id"),
            "security_verdict": result.get("security_verdict"),
            "overall_risk_score": result.get("overall_risk_score"),
            "holomisha_certainty": result.get("holomisha_certainty"),
            "agents_deployed": result.get("agents_deployed"),
            "findings_count": result.get("findings_count"),
            "controls_validated": result.get("controls_validated"),
            "controls_total": result.get("controls_total"),
            "complexity": result.get("complexity"),
            "audit_proof": result.get("audit_proof"),
            "summary": result.get("summary", []),
        }

    # ── structure_search — PubChem substructure/superstructure/identity ──────────
    if name == "structure_search":
        results = await pubchem.substructure_search(
            args["smiles"],
            search_type=args.get("search_type", "substructure"),
            limit=args.get("limit", 20),
        )
        return {
            "query_smiles": args["smiles"],
            "search_type": args.get("search_type", "substructure"),
            "found": len(results),
            "compounds": results,
            "source": "PubChem fast structural search",
        }

    # ── admet_batch — Batch drug-likeness/ADMET-flavored screen for up to 50 SMILES ──
    if name == "admet_batch":
        # Tool description promises Lipinski/QED/hERG/CYP3A4/oral-bioavailability/pIC50
        # — those are all real /pharma/screen hit fields, so this correctly targets
        # screen-smiles (not /pharma/admet, whose fields are a different panel
        # entirely — caco2_class/bbb_class/ames_mutagenicity_risk/etc). Two real bugs
        # fixed 2026-08-01 (docs/reports/AUDIT_..., same audit as pharma_screen/
        # similarity_screen): (1) every compound previously got an identical
        # hardcoded molecular_weight=300.0 — now routes through /pharma/screen-smiles
        # so real per-SMILES descriptors are estimated server-side; (2) sort_by=
        # "lipinski"/filter_drug_like read `lipinski_violations`, a field that has
        # never existed in the real response (the real field is the boolean
        # `lipinski_compliant`) — both were silent no-ops.
        raw = [s for s in args.get("smiles_list", [])[:50] if s.strip()]
        if not raw:
            raise ValueError("smiles_list must contain at least one SMILES")
        result = await api.post("/pharma/screen-smiles", {
            "compounds": raw,
            "target_protein": args.get("target_protein", "EGFR") or "EGFR",
            "binding_threshold_kcal": -1.0,
            "top_hits": len(raw),
        })

        hits = result.get("hits", [])
        for h in hits:
            for field in ("ic50_nm", "pic50", "qed_score", "drug_potency_class",
                          "herg_risk", "cyp3a4_risk", "oral_bioavailability_class",
                          "lipinski_compliant"):
                h.setdefault(field, None)

        sort_by = args.get("sort_by", "qed")
        if sort_by == "binding":
            hits.sort(key=lambda h: h.get("binding_energy_kcal_mol", 0) or 0)
        elif sort_by == "lipinski":
            # Compliant (True) first, non-compliant/unknown last.
            hits.sort(key=lambda h: 0 if h.get("lipinski_compliant") else 1)
        else:
            hits.sort(key=lambda h: -(h.get("qed_score") or h.get("probability", 0) or 0))

        if args.get("filter_drug_like"):
            hits = [h for h in hits if h.get("lipinski_compliant")]

        return {
            "input_count": len(raw),
            "scored_count": len(hits),
            "sort_by": sort_by,
            "admet_profiles": hits,
        }

    # ── similarity_screen — PubChem similar + AQOE ranking ───────────────────
    if name == "similarity_screen":
        threshold  = args.get("similarity_threshold", 80)
        top_n      = args.get("top_n", 10)
        target     = args.get("target_protein", "EGFR") or "EGFR"

        similar_smiles = await pubchem.get_similar(
            args["smiles"],
            threshold=threshold,
            limit=min(top_n * 3, 50),
        )

        if not similar_smiles:
            return {
                "query_smiles": args["smiles"],
                "similar_found": 0,
                "aqoe_ranked": [],
                "source": "PubChem 2D similarity + AQOE pharma screen",
            }

        # /pharma/screen-smiles estimates real descriptors per SMILES server-side
        # (see pharma_screen fix above, 2026-08-01) — previously every similar
        # compound got an identical hardcoded molecular_weight=300.0, so the
        # "AQOE ranking" step could not actually distinguish between them.
        screen_result = await api.post("/pharma/screen-smiles", {
            "compounds": similar_smiles,
            "target_protein": target,
            "binding_threshold_kcal": -1.0,
            "top_hits": top_n,
        })

        hits = screen_result.get("hits", [])
        for h in hits:
            h["source"] = "pubchem_similarity"
            h["query_smiles"] = args["smiles"]
            h["similarity_threshold"] = threshold

        return {
            "query_smiles": args["smiles"],
            "target_protein": target,
            "similar_found": len(similar_smiles),
            "aqoe_ranked": hits[:top_n],
            "source": "PubChem 2D similarity + AQOE pharma screen",
        }

    # ── cascade_screen — Universal Cascade Filter Engine ─────────────────────
    if name == "cascade_screen":
        template   = args.get("template", "pharma")
        mode       = args.get("mode", "STANDARD")
        n_compounds = args.get("n_compounds", 10_000)
        target     = args.get("target", "Без мішені")
        certify    = args.get("certify", False)

        result = await api.post("/universal-cascade/screen", {
            "template":    template,
            "mode":        mode,
            "n_compounds": n_compounds,
            "target":      target,
            "certify":     certify,
        })

        job = result.get("job", {})
        efficiency = job.get("cascade_efficiency", {})
        calib = job.get("calibration")
        val_summary = job.get("validation_summary")

        out = {
            "job_id":         job.get("job_id"),
            "mode":           job.get("mode"),
            "template":       job.get("template"),
            "template_name":  job.get("template_name"),
            "target":         job.get("target"),
            "n_compounds":    job.get("total_input"),
            "n_survivors":    job.get("n_survivors") or (
                job.get("iterative_summary", {}).get("round_1_survivors")),
            "reduction_factor": efficiency.get("reduction_factor"),
            "final_pct":      efficiency.get("final_pct_of_library"),
            "processing_ms":  job.get("processing_ms"),
        }

        if calib:
            out["calibration"] = {
                "escape_rate":    calib["escape_rate"],
                "interpretation": calib["interpretation"],
                "tune_needed":    calib["tune_needed"],
            }

        if val_summary:
            out["validation"] = val_summary

        if job.get("rounds"):
            out["iterative_rounds"] = [
                {"round": r["round"], "n_survivors": r["n_survivors"],
                 "survival_pct": r["survival_pct"]}
                for r in job["rounds"]
            ]

        return out

    # ── genomics_analyze — codon opt / RNA fold / CRISPR / sequence analysis ──
    if name == "genomics_analyze":
        sequence      = args["sequence"]
        analysis_type = args.get("analysis_type", "analyze")
        organism      = args.get("organism", "ecoli")
        pam           = args.get("pam", "NGG")
        top_n         = int(args.get("top_n", 5))
        qubits        = int(args.get("qubits", 1023))

        if analysis_type == "codon_optimize":
            result = await api.post("/genomics/optimize-codon", {
                "sequence": sequence, "organism": organism, "qubits": qubits,
            })
            job = result.get("job", {})
            return {
                "analysis_type": "codon_optimize",
                "job_id": job.get("job_id"),
                "organism": job.get("organism"),
                "n_codons": job.get("n_codons"),
                "n_swapped": job.get("n_swapped"),
                "swap_rate": job.get("swap_rate"),
                "cai_original": job.get("cai_original"),
                "cai_optimized": job.get("cai_optimized"),
                "cai_improvement": job.get("cai_improvement"),
                "final_score": job.get("final_score"),
                "optimized_sequence": job.get("optimized_sequence"),
            }

        elif analysis_type == "rna_fold":
            result = await api.post("/genomics/rna-fold", {
                "sequence": sequence, "qubits": qubits,
            })
            job = result.get("job", {})
            return {
                "analysis_type": "rna_fold",
                "job_id": job.get("job_id"),
                "length": job.get("length"),
                "delta_g_kcal_mol": job.get("delta_g_kcal_mol"),
                "gc_content": job.get("gc_content"),
                "predicted_stem_loops": job.get("predicted_stem_loops"),
                "folding_stability": job.get("folding_stability"),
                "prediction_confidence": job.get("prediction_confidence"),
            }

        elif analysis_type == "crispr_screen":
            result = await api.post("/genomics/crispr-screen", {
                "target_sequence": sequence, "pam": pam, "top_n": top_n, "qubits": qubits,
            })
            job = result.get("job", {})
            return {
                "analysis_type": "crispr_screen",
                "job_id": job.get("job_id"),
                "pam": job.get("pam"),
                "target_length": job.get("target_length"),
                "n_pam_sites": job.get("n_pam_sites"),
                "n_guides_scored": job.get("n_guides_scored"),
                "high_efficiency_count": job.get("high_efficiency_count"),
                "best_guide": job.get("best_guide"),
                "top_guides": job.get("top_guides"),
            }

        else:  # analyze
            result = await api.post("/genomics/analyze", {
                "sequence": sequence, "qubits": qubits,
            })
            job = result.get("job", {})
            out = {
                "analysis_type": "analyze",
                "job_id": job.get("job_id"),
                "sequence_type": job.get("sequence_type"),
                "length": job.get("length"),
                "gc_content": job.get("gc_content"),
                "molecular_weight_da": job.get("molecular_weight_da"),
            }
            if job.get("orfs_found") is not None:
                out["orfs_found"] = job.get("orfs_found")
                out["longest_orf_aa"] = job.get("longest_orf_aa")
                out["codon_adaptation"] = job.get("codon_adaptation")
            if job.get("delta_g_kcal_mol") is not None:
                out["delta_g_kcal_mol"] = job.get("delta_g_kcal_mol")
                out["folding_stability"] = job.get("folding_stability")
            if job.get("n_residues") is not None:
                out["n_residues"] = job.get("n_residues")
            return out

    # ── registry_lookup — unified identifier → PubChem registry data ─────────
    if name == "registry_lookup":
        identifier      = args["identifier"]
        identifier_type = args.get("identifier_type", "name")

        if identifier_type == "inchikey":
            data = await pubchem.search_by_inchikey(identifier)
            result = data if data else {}
        elif identifier_type == "smiles":
            data = await pubchem.search_by_smiles(identifier)
            result = data if data else {}
        else:
            # name or cas — PubChem accepts CAS registry numbers as "names"
            molecules = await pubchem.search_by_name(identifier, limit=1)
            result = molecules[0] if molecules else {}

        if not result:
            return {
                "identifier": identifier,
                "identifier_type": identifier_type,
                "found": False,
                "compound": None,
                "source": "PubChem",
            }

        return {
            "identifier": identifier,
            "identifier_type": identifier_type,
            "found": True,
            "compound": result,
            "source": "PubChem",
        }

    # ── prefilter_screen — Batch Grover Pre-Filter (K-249/K-253/K-254) ───────────
    if name == "prefilter_screen":
        compounds = args.get("compounds", [])
        if not compounds:
            raise ValueError("compounds must contain at least one {smiles: ...} entry")

        pharmacophore_dim_n = args.get("pharmacophore_dim_n", 78.0)
        min_score = args.get("min_score", 0.85)
        top_k = args.get("top_k", 100)
        target_pocket_volume = args.get("target_pocket_volume_angstrom3", 250.0)

        # The real endpoint is a CSV/CSV.gz file upload (api/routes/
        # pharma_prefilter.py::_parse_prefilter_csv) -- build one in-memory
        # from the caller's structured compounds list rather than exposing
        # raw CSV text as the tool's input shape, which would just push CSV
        # quoting/escaping onto every MCP caller for no reason.
        lines = ["id,smiles,n"]
        for i, c in enumerate(compounds, 1):
            smiles = (c.get("smiles") or "").strip()
            if not smiles:
                continue
            cid = (c.get("id") or "").strip() or f"CMP_{i:08d}"
            n_val = c.get("n", "")
            lines.append(f"{cid},{smiles},{n_val}")
        if len(lines) == 1:
            raise ValueError("compounds must contain at least one non-empty smiles")
        csv_bytes = ("\n".join(lines) + "\n").encode("utf-8")

        upload_data = {
            "min_score": min_score,
            "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "target_pocket_volume_angstrom3": target_pocket_volume,
            "cascade_depth": args.get("cascade_depth", "full"),
            "structural_filter": args.get("structural_filter", "PAINS"),
        }
        if args.get("certify"):
            upload_data["certify"] = "true"
        if args.get("gate_on_structural_filter"):
            upload_data["gate_on_structural_filter"] = "true"
        if args.get("detailed_rejection_log"):
            upload_data["detailed_rejection_log"] = "true"

        # K-260: curated_target is mutually exclusive with reference_active_
        # smiles (same convention the route itself enforces for the site/
        # CLI) -- curated_target takes priority if a caller somehow sets
        # both, matching neither interface offering both at once anyway.
        curated_target = args.get("curated_target")
        ref_actives = [s for s in args.get("reference_active_smiles", []) if s and s.strip()]
        if curated_target:
            upload_data["curated_target"] = curated_target
            upload_data["target_similarity_weight"] = args.get("target_similarity_weight", 0.5)
        elif ref_actives:
            # K-257: optional Target-Aware Tanimoto -- off unless the caller
            # supplies real reference actives. The route accepts these as one
            # free-text field (newline/comma separated), same as the site UI.
            upload_data["reference_active_smiles"] = "\n".join(ref_actives)
            upload_data["target_similarity_weight"] = args.get("target_similarity_weight", 0.5)

        upload = await api.post_multipart(
            "/pharma/prefilter/upload",
            filename="batch.csv",
            file_bytes=csv_bytes,
            data=upload_data,
        )
        job_id = upload["job_id"]

        # A single MCP tool call must return one final result, but the
        # backend runs this as an async BackgroundTasks job -- poll here
        # (server-side, invisible to the caller) instead of exposing a
        # second "check job status" tool. Every stage of this cascade was
        # independently live-benchmarked in the tens-of-millions of
        # records/sec (K-250/K-251/K-252), so even a 10 000-row batch
        # finishes in well under a second in practice; 30 attempts * 1s
        # gives generous headroom without blocking a caller indefinitely.
        job: dict = {}
        for _ in range(30):
            job = await api.get(f"/pharma/prefilter/jobs/{job_id}")
            if job.get("status") in ("completed", "failed"):
                break
            await asyncio.sleep(1.0)

        if job.get("status") not in ("completed", "failed"):
            return {"status": "timeout", "job_id": job_id,
                    "note": "Cascade did not finish within 30s -- poll GET /pharma/prefilter/jobs/{job_id} directly"}

        if job.get("status") == "failed":
            return {"status": "failed", "job_id": job_id, "error": job.get("error")}

        return {
            "status": "completed",
            "job_id": job_id,
            "total_input": job.get("total_input"),
            "stage0_survivors": job.get("stage0_survivors"),
            "stage1_survivors": job.get("stage1_survivors"),
            "total_retained": job.get("total_retained"),
            "mean_score": job.get("mean_score"),
            "p50_score": job.get("p50_score"),
            "p90_score": job.get("p90_score"),
            "p99_score": job.get("p99_score"),
            # K-261: reproducibility fingerprint -- same input always yields
            # the same hash, independent of job_id. K-262: only non-empty
            # when detailed_rejection_log was requested above.
            "audit_hash": job.get("audit_hash"),
            "rejection_log": job.get("rejection_log"),
            # K-276: only non-null when certify=True was requested above.
            "eu_ai_act_certificate": job.get("eu_ai_act_certificate"),
            "results": job.get("results", []),
        }

    # ── unified_pipeline_screen — Batch Grover Pre-Filter + Discovery (K-294/K-304) ──
    if name == "unified_pipeline_screen":
        compounds = args.get("compounds", [])
        if not compounds:
            raise ValueError("compounds must contain at least one {smiles: ...} entry")

        lines = ["id,smiles,n"]
        for i, c in enumerate(compounds, 1):
            smiles = (c.get("smiles") or "").strip()
            if not smiles:
                continue
            cid = (c.get("id") or "").strip() or f"CMP_{i:08d}"
            n_val = c.get("n", "")
            lines.append(f"{cid},{smiles},{n_val}")
        if len(lines) == 1:
            raise ValueError("compounds must contain at least one non-empty smiles")
        csv_bytes = ("\n".join(lines) + "\n").encode("utf-8")

        upload_data = {
            "min_score": args.get("min_score", 0.85),
            "top_k": args.get("top_k", 100),
            "pharmacophore_dim_n": args.get("pharmacophore_dim_n", 78.0),
            "target_pocket_volume_angstrom3": args.get("target_pocket_volume_angstrom3", 250.0),
            "qubits": args.get("qubits", 1023),
            "structural_filter": args.get("structural_filter", "PAINS"),
            "cascade_depth": args.get("cascade_depth", "full"),
        }
        curated_target = args.get("curated_target")
        if curated_target:
            upload_data["target"] = curated_target
        if args.get("gate_on_structural_filter"):
            upload_data["gate_on_structural_filter"] = "true"
        if args.get("detailed_rejection_log"):
            upload_data["detailed_rejection_log"] = "true"
        if args.get("certify"):
            upload_data["certify"] = "true"

        upload = await api.post_multipart(
            "/pharma/discovery/unified/upload",
            filename="batch.csv",
            file_bytes=csv_bytes,
            data=upload_data,
        )
        job_id = upload["job_id"]

        # Stage 0-2 alone runs at tens-of-millions of records/sec (K-250/251/
        # 252); Stage 3-8's ADMET/holomisha/certification cost scales with
        # top_k, not raw input size -- 30 attempts * 1s mirrors prefilter_
        # screen's own headroom above.
        job: dict = {}
        for _ in range(30):
            job = await api.get(f"/pharma/discovery/unified/jobs/{job_id}")
            if job.get("status") in ("completed", "failed"):
                break
            await asyncio.sleep(1.0)

        if job.get("status") not in ("completed", "failed"):
            return {"status": "timeout", "job_id": job_id,
                    "note": "Pipeline did not finish within 30s -- poll GET /pharma/discovery/unified/jobs/{job_id} directly"}

        if job.get("status") == "failed":
            return {"status": "failed", "job_id": job_id, "error": job.get("error")}

        return {
            "status": "completed",
            "job_id": job_id,
            "total_input": job.get("total_input"),
            "stage0_survivors": job.get("stage0_survivors"),
            "stage1_survivors": job.get("stage1_survivors"),
            "stage2_survivors": job.get("stage2_survivors"),
            "total_retained": job.get("total_retained"),
            "mean_score": job.get("mean_score"),
            "p50_score": job.get("p50_score"),
            "p90_score": job.get("p90_score"),
            "p99_score": job.get("p99_score"),
            "holomisha_certainty": job.get("holomisha_certainty"),
            "audit_hash": job.get("audit_hash"),
            "rejection_log": job.get("rejection_log"),
            "eu_ai_act_certificate": job.get("eu_ai_act_certificate"),
            "results": job.get("results", []),
        }

    # ── prefilter_docking_export — real RDKit 3D-conformer SDF (K-270) ──────────
    if name == "prefilter_docking_export":
        job_id = args["job_id"]
        top_n = max(1, min(int(args.get("top_n", 50)), 200))

        sdf_bytes, headers = await api.get_raw(
            f"/pharma/prefilter/jobs/{job_id}/docking-export", params={"top_n": top_n},
        )
        return {
            "job_id": job_id,
            "attempted": int(headers.get("x-docking-attempted", 0)),
            "succeeded": int(headers.get("x-docking-succeeded", 0)),
            "failed": int(headers.get("x-docking-failed", 0)),
            "failed_compound_ids": [
                cid for cid in headers.get("x-docking-failed-ids", "").split(",") if cid
            ],
            "sdf": sdf_bytes.decode("utf-8"),
            "note": (
                "Real RDKit ETKDG 3D conformer + MMFF94/UFF-minimized geometry -- "
                "NOT AutoDock-ready PDBQT, NOT crystallographic. Convert with "
                "`obabel out.sdf -O out.pdbqt -m` (OpenBabel) or AutoDockTools "
                "before docking (Vina/Gnina/Schrodinger Glide)."
            ),
        }

    # ── alphafold_protein_lookup — real AlphaFold DB + UniProt lookup (K-271) ───
    if name == "alphafold_protein_lookup":
        proteins = args.get("proteins", [])
        if not proteins:
            raise ValueError("proteins must contain at least one name or UniProt id")
        return await api.post("/pharma-chem/protein-batch", {
            "proteins": proteins[:50],
            "organism": args.get("organism") or "human",
        })

    # ── holomisha_certify — ІСТИНІ Zakartovanist 8-Level Code Certification ─────
    if name == "holomisha_certify":
        result = await api.post("/holomisha/certify", {
            "code_text": args["code_text"],
            "seed": args.get("seed", 0xDEADBEEF_CAFEBABE),
            "include_component_seals": args.get("include_component_seals", False),
        })
        out = {
            "zakartovanist_level":    result.get("zakartovanist_level"),
            "level_name":             result.get("level_name"),
            "verdict":                result.get("verdict"),
            "harmonic_score":         result.get("harmonic_score"),
            "is_certified":           result.get("is_certified"),
            "certainty":              result.get("certainty"),
            "precognition_depth":     result.get("precognition_depth"),
            "oracle_scenarios_count": result.get("oracle_scenarios_count"),
            "proof_chain_root":       result.get("proof_chain_root"),
            "deterministic":          result.get("deterministic"),
            "code_length":            result.get("code_length"),
            "elapsed_ms":             result.get("elapsed_ms"),
            "engine":                 result.get("engine"),
        }
        if args.get("include_component_seals"):
            out["constitution_seal"]   = result.get("constitution_seal")
            out["harmonic_seal"]       = result.get("harmonic_seal")
            out["precog_signature"]    = result.get("precog_signature")
            out["oracle_aggregate_hash"] = result.get("oracle_aggregate_hash")
        return out

    # ── holomisha_self_heal — ІСТИНІ Autonomous Code Healing ─────────────────
    if name == "holomisha_self_heal":
        result = await api.post("/holomisha/certify/heal", {
            "code_text": args["code_text"],
            "seed": args.get("seed", 0xDEADBEEF_CAFEBABE),
        })
        return {
            "zakartovanist_level":    result.get("zakartovanist_level"),
            "level_name":             result.get("level_name"),
            "verdict":                result.get("verdict"),
            "is_certified":           result.get("is_certified"),
            "harmonic_score":         result.get("harmonic_score"),
            "certainty":              result.get("certainty"),
            "proof_chain_root":       result.get("proof_chain_root"),
            "healing_needed":         result.get("healing_needed"),
            "violations_found":       result.get("violations_found"),
            "patches_generated":      result.get("patches_generated"),
            "patches_approved":       result.get("patches_approved"),
            "patches_rejected":       result.get("patches_rejected"),
            "heal_approved":          result.get("heal_approved"),
            "patch_plan":             result.get("patch_plan", []),
            "heal_report_root":       result.get("heal_report_root"),
            "healing_skipped":        result.get("healing_skipped"),
            "elapsed_ms":             result.get("elapsed_ms"),
            "engine":                 result.get("engine"),
        }

    raise ValueError(f"Невідомий інструмент: {name!r}")


# ─── Запуск ──────────────────────────────────────────────────────────────────

async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
