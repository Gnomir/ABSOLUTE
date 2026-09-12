# Чесність "квантової" термінології в медичній екосистемі

## Два принципово різні класи "квантових" згадок — не змішувати

1. **A.B.S.O.L.U.T.E.-брендинг (Grover-похідний O(1)-рушій).** `qubits`,
   `quantum_engine`, `гровер`/`grover`, "quantum amplitude", `core/utils/
   grover_math`. Точна математична атрибуція (формула `cos²(2εθ)`, її
   похідність від ампліфікації Гровера) лишається незмінною
   (`qubits` = математичний параметр розмірності, не фізичний кубіт).

2. **Легітимна термінологія квантової ХІМІЇ (не квантових обчислень).**
   VQE (Variational Quantum Eigensolver — стандартна, загальновживана
   назва РЕАЛЬНОГО методу обчислювальної хімії, незалежно від того, чи
   рахує його справжнє квантове залізо, симулятор, чи класична
   апроксимація), Hartree-Fock, електронна структура, гамільтоніан,
   entanglement у фізичному сенсі багатоелектронної хвильової функції —
   **це не бренд, а назва наукового методу**, і не підлягає
   перейменуванню в `pharma_vqe_universal.py` (реальний ab initio
   пайплайн).

---

## Два ендпоінти VQE — не плутати

**`POST /pharma/vqe` (`api/routes/pharma.py`)** — табличний евристичний
proxy: 8-рядкова довідкова таблиця енергій за молекулярною формулою,
БЕЗ двоелектронних інтегралів, БЕЗ гамільтоніана, БЕЗ реальної
оптимізації. Докстрінг ендпоінта (видимий у Swagger `/docs`) і
`methodology_notes` у відповіді API прямо кажуть: "heuristic
reference-energy proxy, NOT a first-principles VQE computation" — з
посиланням на реальний пайплайн нижче.

**`POST /pharma/ab-initio-vqe/*`** (раніше `/pharma/vqe/universal/*`,
старий шлях лишається робочим, прихований зі схеми) —
`pharma_vqe_universal.py` → `engines/universal_vqe_engine.py`:
справжній Hartree-Fock + UCCSD-VQE на довільному SMILES. Термін "VQE"
тут точний і доречний.

**`core/entanglement_necessity_oracle.py`** — кошик A/E, послідовно
чесний за конструкцією: мета модуля саме "чи ця задача потребує
квантового заліза" (ENI-метрика), кожна класифікація явно каже "No
quantum computer needed"/"Quantum NOT justified". Слова
quantum/entanglement тут описують ПИТАННЯ, на яке відповідає модуль, не
бренд самого A.B.S.O.L.U.T.E.

---

## Класифікація згадок (34 файли медичної екосистеми)

Кошики: **A** — точна атрибуція/технічний коментар, контекст ясний;
**B** — оманливе (UI-текст/докстрінг без диклеймера поруч), фікс
потрібен; **C** — назва API-поля/параметра (`qubits`, `quantum_engine`
тощо) — кандидат на чесний аліас; **D** — уже має явний диклеймер у
найближчому контексті; **E** — легітимна quantum-chemistry
термінологія, не бренд, не чіпати.

**Файли з підтвердженим кошиком A/E (атрибуція до `PAPER_TWO_GROVER_
TECHNOLOGIES.md` або легітимна наукова назва, фікс не потрібен):**
`core/molecular_screening.py`, `core/molecular_screening_sentinel.py`,
`core/pharma_formula_invariant_sentinel.py`, `api/routes/
pharma_chem_validate.py` (цитата "Modern Quantum Chemistry"),
`api/routes/pharma_chem.py:969` ("quantum tunneling correction" —
реальний фізичний термін кінетики реакцій).

**Файли з підтвердженим кошиком D (уже мають дисклеймер поруч,
зразок стилю для нових фіксів):** `api/routes/pharma_discovery.py`
(наприклад "quantum amplitude" одразу супроводжується "Not a
simulation"), `api/routes/pharma_cascade.py` ("AQOE dimensionality
parameter"), `api/routes/synthesis.py` ("No qubit-based license
gate... not an O(1) amplitude computation").

**Кошик C (назви полів, кандидати на чесний аліас):**
`qubits_used`/`quantum_engine` у `api/routes/pharma.py`'s
`ScreenResponse`/`FoldResponse`/`VQEResponse`/`ADMETResponse`/
`PhysChemResponse` мають адитивні аліаси `compute_dimensions_used`/
`compute_engine` поруч зі старими полями (без ломки контракту).
`pharma_chem.py`'s raw-dict відповіді (`analyze`/`compare`/`reaction`)
мають `compute_engine` поруч зі старим `quantum_engine`.
`pharma_sdf.py` уже використовує нейтральну назву `"engine"` у власній
відповіді. `mcp_server/server.py`'s tool-параметр `qubits` (request-бік)
лишається без аліасу — окреме, не вирішене питання.

**medicine-portal UI:** буквально-видимі лейбли виправлені на
hover-tooltip рівні (`chem/page.tsx`, `license/page.tsx`,
`compliance/page.tsx`, `reports/page.tsx`), без зміни JSON-контракту.
Свідомо не займано: `billing/credits/page.tsx`'s "QUANTUM CREDITS"
(established billing-SKU бренд) і computation-footer рядки, де
рендериться значення поля (`"rust_native"` тощо), не слово "quantum".

---

## Не зроблено (свідомо поза обсягом)

- `core/grover_approx.py`, `api/routes/_engine_shared.py` та інша
  платформо-спільна інфраструктура (використовується logistics/
  finance/defense/government модулями теж) — поза межами "медична
  екосистема".
- `n_qubits_used`/`qubit_ceiling` (VQE-контекст) — залишаються як є
  (кошик E, легітимний VQE-параметр).
- `docs/papers/`, `docs/reports/` — дисертації/paper-документи:
  значно більший обсяг, наукова атрибуція (Grover, VQE, амплітудна
  ампліфікація) там ще домінантніша й доречніша — окремий, ретельніший
  прохід, не механічне перенесення тієї самої евристики.
