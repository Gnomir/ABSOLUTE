# Аудит докторської дисертації «Substrate-Independent Computation» (2026-07-26)

**Об'єкт:** текст дисертації (pasted, 2400 рядків, 12 розділів + Додатки A–E; репо-копія: `docs/scientific-papers/drafts/SUBSTRATE_INDEPENDENT_DISSERATION_2026.md`; після ремедіації 2026-07-26 перейменовано → `SUBSTRATE_INDEPENDENT_DISSERTATION_2026.md`).
**Метод:** незалежний 8-фазний аудит, код = істина, read-only для production-коду. Кожне твердження — з доказом (файл:рядок або вивід команди).
**Залізо аудиту:** 12 ядер / 2.1 GHz / 16 GB, Windows, Python 3.11 (`d:\A.B.S.O.L.U.T.E\.venv`).
**Робочий журнал:** `docs/audit/_WORKLOG_INDEPENDENT_AUDIT_2026-07.md`, секція «АУДИТ ДИСЕРТАЦІЇ» (реєстр заявок Z1–Z28, дефекти DIS-M1..M10, DIS-C1..C16).
**Артефакти:** `poc/audit_diss_phase2_math.py`, `poc/audit_diss_phase5_bench.py`; логи `logs/audit_diss_phase2_math.txt`, `logs/audit_diss_phase4_422run.txt`, `logs/audit_diss_phase5_bench.txt`.

---

## ВЕРДИКТ: **PASS WITH WARNINGS — подання лише після обов'язкових правок**

Математичне ядро дисертації (Теорема 3.5, формули многовиду N_eff/R/λ₁/Δ/τ(K), QUBO-редукції) **відповідає коду і підтверджене емпірично з точністю mpmath**. Часові заявки (QAP N=20 за 2.8 s, Clique N=100 за 0.002 s, 422 тести за 9.7 s) **відтворені**. Але текст містить 2 спростовані фактичні заявки («zero regressions», «θ-еквівалентність»), одну оманливу («certificates» на флагманських бенчмарках повертають False), артефакти чернетки всередині формального доведення та вигаданих авторів у списку літератури. У поточному вигляді текст вразливий для опонента, який просто запустить наведені в Додатку D команди.

---

## 1. Зведена таблиця знахідок (за severity)

| ID | Sev | Знахідка | Доказ |
|---|---|---|---|
| DIS-C1 | HIGH | Дефект КОДУ: `log_scalar_regime.py::compute_p_fail_log2:552` — нахил −N/2 замість −N (коментар 544–548 губить множник 2 при log₂θ). Формула дисертації правильна; `amplitude_manifold.py:607` правильна. Тести значення не перевіряють | `logs/audit_diss_phase2_math.txt`: N=60 код −31.47 vs точне −61.47 |
| DIS-C13 | HIGH | «422 tests, zero regressions» — СПРОСТОВАНО: 421 passed, **1 FAILED** (`test_qap_solver.py::test_qubo_penalty_dominates`, 140 < 280). «38/38 QAP» → факт 37/38 | `logs/audit_diss_phase4_422run.txt` |
| DIS-C14 | HIGH | «with geometric convergence certificates»: на обох флагманських бенчмарках `convergence_guaranteed=False` (passes=2 ≪ поріг 13.82) | `logs/audit_diss_phase5_bench.txt` |
| DIS-C2 | MED | «canonical form π/(4⌊√N⌋) equivalent to arcsin(1/√N)» — хибно: відношення → π/4≈0.785, не 1. Пропорційність, не еквівалентність | Phase 2 лог, частина 2 |
| DIS-C3 | MED | Пороги Δ-класифікації: текст 0.1/0.5/2/10 vs код 0.5/5/50/500 (×5…×50) + невірна атрибуція модуля | `manifold_geometric_optimizer.py:527–536` |
| DIS-C4 | MED | Кривизна: текст K=−1/R² (константа) vs код — аналітична K=−(dA/dR)²/A²; саме аналітична живить τ(K) | `amplitude_manifold.py:374,431` |
| DIS-C7/13 | MED | QAP-штраф — три неузгоджені версії: код A=1·max·max·N, Теорема 7.1 «строго >», Appendix D «2·max·max·N». Саме це і валить тест | `qap_solver.py:145`, `test_qap_solver.py:74` |
| DIS-C8 | MED | API `AmplitudeManifold` у §5.6 вигаданий: методу `embed` немає, сигнатури `evaluate`/`difficulty_report` інші | `amplitude_manifold.py:300,684` |
| DIS-C9 | MED | Умова сертифіката: текст λ₁·K > log(n) vs код λ₁·passes ≥ log(1/tol)=13.82 (від n не залежить) | `manifold_geometric_optimizer.py:463–467` |
| DIS-C10 | MED | 12.65 мкс STM32 — reference-константа, не живий вимір («not a live measurement», PAPER_26:270); тест міряє одну амплітуду, не «inference pipeline» | `test_amplitude_fpu.c:56` |
| DIS-C15 | MED | Clique N=100: improvement_over_greedy=0 — результат дає чиста greedy-ініціалізація (9 із ω≈13); «solve» некоректно | Phase 5 лог |
| DIS-C16 | MED | Репо-чернетка дублює дефекти DIS-M1/M4/M7 — правити обидві версії | draft:344,447,1062,1379 |
| DIS-M1 | MED | Артефакт чернетки «Wait —» всередині формального доведення Теореми 3.5 | pasted:607, draft:344 |
| DIS-M2 | MED | Дві несумісні дефініції ε (гл.3 [−½,½] vs гл.4 [0,1]) без пояснення переходу | pasted:689 |
| DIS-M7 | MED | Ref[2] спотворена назва («…and Amplification»); Ref[22] вигадані автори «Childress, Gifford» для STM32 Reference Manual | pasted:2038 |
| DIS-C5 | LOW | Docstrings оптимізатора суперечать власному коду (N_eff ділення vs множення) | optimizer:37,159,193 |
| DIS-C6 | LOW | Два різні «difficulty_index» у коді (|K|·R² vs R²/(λ₁·N_eff)) | manifold:524, optimizer:210 |
| DIS-C11 | LOW | Лічильники рядків застаріли (829→858, 669→656) | Phase 3 |
| DIS-M3–M6, M8–M9 | LOW | «Five regimes» але 4 у таблиці; мкВт/мВт ×1000; Clique N=50 «<3s» vs «<1s»; Corollary 3.2 vs власна canonical form; Теорема 9.4 «Democratization» — маркетинг у формі теореми; «EXACT N<53» vs канон N≤53 | Фаза 1 реєстр |
| LOW-D7 | LOW | Платформа «2-core 2.4GHz 4GB» не відповідає фактичній машині (12 ядер/2.1 GHz/16 GB) | попередній аудит |

## 2. Що ПІДТВЕРДЖЕНО (сильні сторони тексту)

- **Теорема 3.5**: log₂(P_fail)=2+2log₂|ε|−N — збіг з mpmath (dps=60) до 0.01 на N∈[60,800] ✓.
- **Формули многовиду** N_eff=n·ρ·min(κ,n), R=tanh(log₂(N_eff+1)/10), λ₁≥(1−R²)/(4κ·log₂(n+1)), Δ=R²/(λ₁·N_eff), τ(K)=base/(1+|K|·R²·n), K_predicted=⌈log(1/tol)/λ₁⌉ — реалізовані буквально ✓.
- **API оптимізатора** (§6.5): всі 6 методів існують ✓; 5-шаровий import-ланцюг відповідає тексту ✓.
- **422 тести**: кількість по кожному з 9 файлів Appendix E збігається точно ✓; час 9.7 s < 60 s ✓.
- **Часові пороги**: QAP N=20 → 2.805 s (<5 s) ✓; Clique N=100 → 0.002 s (<10 s) ✓ (на сильнішому залізі).
- **Клік-штраф** P=2N > N ✓; `build_planted_clique_graph` та всі генератори Appendix D існують ✓.
- **Не успадковано** спростовані заявки попереднього аудиту (50-digit, NIST PQC) ✓.

## 3. Обов'язкові правки ТЕКСТУ перед поданням (пріоритезовано)

1. **(P0)** Прибрати «zero regressions» або узгодити QAP-штраф: єдина версія в Теоремі 7.1, Appendix D і коді (зараз тест падає рівно на цій розбіжності). Формулювання: «421/422 passing; 1 known discrepancy in penalty default» — або спершу полагодити код/тест (рішення Винахідника, поза межами read-only аудиту).
2. **(P0)** Теорема 3.3/Corollary: замінити «equivalent to arcsin(1/√N)» на «proportional (asymptotic ratio π/4)».
3. **(P0)** Видалити «Wait —» з доведення Теореми 3.5; переписати кінцівку доведення без стрибка N↔n.
4. **(P1)** «Geometric certificates»: додати чесне застереження, що на легких інстансах certificate повертає convergence_guaranteed=False (рання зупинка), і «not heuristic» → «geometry-guided heuristic with a priori bounds».
5. **(P1)** STM32: маркувати 12.65 мкс як «reference constant from prior firmware benchmark, not re-measured» і зняти «Complete AQUA inference pipeline» (тест міряє одну амплітуду).
6. **(P1)** Узгодити Δ-пороги (0.1/0.5/2/10 → фактичні 0.5/5/50/500) та кривизну (K=−1/R² → аналітична pullback-формула або чесно «ідеалізація»).
7. **(P1)** §5.6: виправити API AmplitudeManifold (embed → optimizer; сигнатури evaluate/difficulty_report).
8. **(P1)** Умова сертифіката: log(n) → log(1/tolerance) (як у коді).
9. **(P2)** Виправити ε-дефініції (гл.3 vs гл.4), «five regimes»→4, мкВт/мВт, Clique N=50 час, Ref[2], Ref[22] (STMicroelectronics RM0433, без вигаданих авторів), Теорема 9.4 → Remark, «EXACT N<53» → N≤53, платформу §1.5 → фактичне залізо, лічильники рядків.
10. **(P2)** Перейменувати файл чернетки: DISSERATION → DISSERTATION; синхронізувати правки в обох версіях.

## 4. Межі довіри аудиту

- STM32-емпірика не відтворювалась (заліза немає) — вердикт НЕПЕРЕВІРЮВАНО, не СПРОСТОВАНО.
- Бенчмарки виконані на залізі, сильнішому за заявлене; часові заявки на «2-core 2.4GHz» правдоподібні за запасом, але формально НЕ ВІДТВОРЕНІ.
- Дефект DIS-C1 — у production-коді; аудит read-only, код не правлено, рішення про фікс — за Винахідником.

## 5. Статус ремедіації тексту (2026-07-26, після аудиту)

Усі знахідки виправлено в репо-чернетці `docs/scientific-papers/drafts/SUBSTRATE_INDEPENDENT_DISSERTATION_2026.md`:

| Група | Статус | Як виправлено |
|---|---|---|
| DIS-C1 (HIGH) | ✅ текст / ⚠️ код BLOCKED | У Теоремі 3.5 додано Implementation note: `log_scalar_regime.py::compute_p_fail_log2` дає нахил −N/2 (задокументований дефект); еталон — `amplitude_manifold.py:607`. Фікс коду — за рішенням Винахідника (окремий 8-кроковий pipeline) |
| DIS-C13 (HIGH) | ✅ | Abstract, §7.6, §9.7, §12.1/12.3/12.4/12.6: «421/422 passing; єдиний fail = `test_qubo_penalty_dominates` (legacy 2× penalty)» |
| DIS-C14 (HIGH) | ✅ | Remark 6.6 (sufficient, not necessary); §7.3 «geometry-guided heuristic with a priori bounds»; §10.2/10.3, §12.4 кваліфіковано |
| DIS-C2–C4, C7–C10, C15, C16, M1, M2, M7 (MED) | ✅ | §3.3 proportional π/4; Δ-пороги 0.5/5/50/500 + атрибуція; кривизна → pullback K_disk·|dA/dR|²/A² (§4.5, Def 5.5, App A); QAP-штраф узгоджено (§7.2, App D → max(F)·max(D)·N); §5.6 API виправлено (evaluate/geodesic_path/difficulty_report, embed → optimizer); умова сертифіката → λ₁·K ≥ log(1/tol); 12.65 мкс → reference constant (усі 9 згадок); Clique N=100 → чесний опис (9-vertex, improvement=0, 0.002 s); «Wait —» видалено, доведення 3.5 переписано з явною конвенцією N=qubits; ε_att vs ε розрізнено (§4.2); Ref[2] → «…and Estimation», Ref[22] → STMicroelectronics RM0433 |
| DIS-C5, C6, C11, M3–M6, M8–M9, LOW-D7 (LOW) | ✅ | Docstrings виправлено (comment-only: `manifold_geometric_optimizer.py:37,41,45,159`, `amplitude_manifold.py:308–310`); два difficulty_index розрізнено (нотатка після Def 5.6); рядки 829→858, 669→656, 545→793, 551→555, 874→870, Σ→3,732+; «Four Regimes»; μW→mW; N=50 <1 s; Corollary 3.2 переписано; Теорема 9.4 → Remark; EXACT N≤53; платформа → 12-core/2.1 GHz/16 GB (§1.5, §7.4, §9.1, §10.5, §12.3) |
| P2 #10 (rename) | ✅ | Файл перейменовано DISSERATION→DISSERTATION; оновлено `docs/DOCUMENT_REGISTRY.md:222` і `docs-site/docs/общі/DOCUMENT_REGISTRY.md:225` |

**Не виправлялось (поза межами задачі «текст, не код»):** функціональний фікс нахилу в `log_scalar_regime.py` (DIS-C1) та узгодження код/тест QAP-штрафу (вибір 1× vs 2×) — обидва потребують окремого рішення Винахідника і повного Pipeline Protocol.

---
*Аудитор: незалежний агент-аудитор. Всі команди й вихідні логи — у `logs/`, скрипти — у `poc/`.*
