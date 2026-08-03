# WORKLOG: Незалежний аудит A.B.S.O.L.U.T.E (2026-07)

> Робочий журнал аудиту. НЕ фінальний звіт (фінал: `INDEPENDENT_AUDIT_2026-07.md`).
> Кожен факт має джерело (файл:рядок або команда). Аудит read-only — код НЕ змінюється.

## Статус фаз
- [x] Фаза 1: Source Code — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 2: Architecture — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 3: Execution Paths — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 4: Tests — DONE (gate PASSED зі знахідками, 2026-07-26)
- [x] Фаза 5: Benchmarks — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 6: Claims — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 7: Documentation — DONE (gate PASSED, 2026-07-26)
- [x] Фаза 8: Conclusions — DONE (фінальний звіт INDEPENDENT_AUDIT_2026-07.md, вердикт FAIL до усунення CRITICAL/HIGH)

---

## Фаза 1 — зібрані докази

### Grep-докази (Claims 1, 2, секрети)
1. **Квантові бібліотеки** — `qiskit|cirq|pennylane|braket` по *.py/txt/toml/cfg:
   єдиний збіг — `tests\empirical_verification.py:267` (сам forbidden-list тест,
   що забороняє їх наявність). → Claim 1 ПІДТВЕРДЖЕНО на рівні коду.
2. **Google APIs** — `googleapis|google\.cloud|firebase` по py/txt/ts/tsx/json:
   0 збігів. → Claim 2 ПІДТВЕРДЖЕНО на рівні коду.
3. **Hardcoded секрети** у core/, api/, license_server/: чисто. Єдиний збіг —
   `api\utils\service_auth.py:36` `_HEADER_TOKEN = "X-Service-Token"` (ім'я
   заголовка, не секрет). Небезпечних `getenv(..., "default")` fallback-ів: 0.

### core/log_scalar_regime.py (874 рядки; прочитано 1–560)
Верифіковано ✓:
- Horner-коефіцієнти (1, 1/6, 3/40, 5/112, 35/1152, 63/2816, 231/13312)
  відповідають ряду Тейлора arcsin(√x)/√x; код DEPRECATED, лишається лише як
  об'єкт для horner_fidelity_sentinel (задокументовано, рядки 203–228).
- `_regime1_exact_theta` (231–252): ldexp(1,n) точне для n≤53, clamp x∈[0,1],
  math.asin(math.sqrt(x)) — коректно.
- `_regime2_log_scalar_theta` (283–310): ln θ = ½ln M − N·ln2/2 — коректна
  log-space тотожність; underflow → None → Regime III.
- `compute_theta_dispatch` (353–403): R(n)-диспетчеризація через
  `_poincare_metric.hyperbolic_radius(n)` з межами `_R_EXACT`/`_R_LOG_SCALE`;
  N>1023 → None (P=1.0). Фікс 2026-07-25 [N=1] задокументовано в docstring.
- Mantissa Horizon обґрунтування (313–335): P_fail ≤ 4ε²θ² < 2^−1024 — коректно.

Кандидатні findings:
- **[LOW-1]** рядок ~294: docstring стверджує «relative error < θ²/6 < 10⁻³²».
  Число хибне: при N=54 θ≈2^−27≈7.45e−9 → θ²/6 ≈ 9.2×10⁻¹⁸ (не 10⁻³²).
  Висновок «нижче epsilon float64» лишається вірним, але межа завищена на ~14
  порядків. Документаційна неточність, не баг коду.
- **[LOW-2]** `compute_p_fail_log2` (510–554): small-angle наближення
  log₂(P_fail)≈2·log₂(2|ε|)+½log₂M−N/2 без guard проти виклику з Regime-I
  (N≤53), де 2εθ не малий → потенційно хибний результат при misuse.
- **[LOW-3]** `verify_boundary_continuity` (596–662): «horner_relative_error»
  (616–621) порівнює `_regime1_exact_theta` (тепер сама math.asin) з math.asin
  напряму → тавтологія ~0; перевірка «horner_accurate» вакуумна після
  депрекації Horner. Застаріла верифікація.
- **[LOW-4]** `compute_p_success_high_precision` (802): `n <= 0 → Decimal(0)` —
  при N=0 (один стан) семантично P=1, не 0. Edge case.

Дочитано 560–874 ✓: `compute_gradient` (Taylor 8εθ² при |ε|<1e-7 — коректно),
high-precision arcsin/cos ряди Тейлора (рекурентні коефіцієнти
(2k−1)²/((2k)(2k+1)) та −x²/((2k−1)(2k)) — верифіковано коректні).

### core/utils/grover_math.py (437 рядків; прочитано ПОВНІСТЮ)
- Обгортка «Single Source of Truth», делегує в log_scalar_regime ✓
- `compute_optimal_iterations`: overflow guard 1e17 + CAP=10^9 лише для
  non-finite/надвеликих raw_k (виправлення бага N≥60 задокументовано) ✓
- `compute_amplitude` (336–358): авто-вибір stable/direct за EXACT_THRESHOLD ✓
- `compute_theta_simple` (382–408): задокументований варіант arcsin(1/√N)
  для UIT/ai_training (не дублікат, а інша семантика N) ✓

TODO Фаза 1:
- [x] Дочитати log_scalar_regime.py 560–874
- [x] Дочитати core/utils/grover_math.py 320–437
- [x] Крипто-кластер (crypto_primitives, crypto_nist, crypto_cert, amplitude_crypto_sentinel)
- [x] Sentinel-кластер (horner_fidelity_sentinel, math_invariant_sentinel, log_tensor)
- [x] poincare_disk_metric.py + poincare_engine.py (прямий Read)
- [x] amplitude_engine.py (615 р., ПОВНІСТЮ, прямий Read)
- [x] grover_approx.py (462 р., ПОВНІСТЮ) + grover_fused.py (404 р., ПОВНІСТЮ)
- [x] hyperbolic_encoding.py (444 р.), geodesic_optimizer.py (300 р.), ricci_flow.py (549 р.) — ПОВНІСТЮ
- [x] Побіжний source-скан api/, license_server/, holomisha/, web-platform/

### hyperbolic_encoding.py (444 р., ПОВНІСТЮ)
Верифіковано ✓: hyperbolic_distance = arcosh(1+2|a−b|²/((1−|a|²)(1−|b|²))) ✓;
mobius_scalar_mult tanh(r·artanh|a|)·a/|a| ✓; r(pos)=tanh(log₂(pos+2)/C) —
консистентно з R(N)-формулою роутингу ✓; золотий кут з core.constants ✓.

Findings:
- **[MEDIUM-H1]** hyperbolic_encoding.py:56–75 — mobius_add ВИКОРИСТОВУЄ
  СПРОЩЕНУ ФОРМУЛУ (a+b)/(1+⟨a,b⟩), яка НЕ є Мебіус-додаванням у ℝ^d
  (канон: ((1+2⟨a,b⟩+|b|²)a+(1−|a|²)b)/(1+2⟨a,b⟩+|a|²|b|²)).
  Контрприклад: a=(0.9,0), b=(0,0.9) → результат (0.9,0.9), |·|≈1.27>1 —
  диск НЕ зберігається, всупереч заяві docstring «|a⊕b|<1». Впливає на
  mobius_barycenter. Формула вірна лише для колінеарних точок (1D).
- **[LOW-H2]** PE змішує гіперболічні координати з sinusoidal-модуляцією без
  геометричного обґрунтування втрати гіперболічності після лінійної
  проєкції (комбінація евристична).

### geodesic_optimizer.py (300 р., ПОВНІСТЮ)
Верифіковано ✓: geodesic_factor=(1−e^{−κs})/(κs+ε) — границі κ→0→1,
κs≫1→1/(κs) ✓; module- і class-формули еквівалентні ✓; AdamW-моменти +
bias correction ✓; EMA κ² з warmup ✓.
Findings:
- **[LOW-O1]** «Кривизна Гаусса псевдосфери» фактично = скінченно-різницева
  оцінка норми Гессіана |Δ∇L|²/|ΔW|² (чесно задокументовано в коментарі,
  але заголовки продають як строгу геометрію). Термінологічне перебільшення.
- **[LOW-O2]** state зберігає prev_grad+prev_param клонами → 4× пам'яті
  параметрів (проти 2× в AdamW) — не задокументовано.

### ricci_flow.py (549 р., ПОВНІСТЮ)
Верифіковано ✓: дискретний лапласіан ✓; Boltzmann-міра з адаптивною T ✓;
greedy-Wasserstein чесно маркований як upper bound ✓; Ollivier-Ricci
Ric=1−W/d — коректна дискретна форма ✓.
Findings:
- **[MEDIUM-R1]** НАЗВА ≠ РЕАЛІЗАЦІЯ: evolve_step (370–415) робить дифузію
  тепла E+=λ·ΔE (лапласіан), НЕ потік Річчі ∂g/∂t=−2Ric. Клас
  OllivierRicciCurvature в еволюції НЕ використовується (лише в окремій
  compute_ricci_curvature_at_point). Docstring модуля/ricci_flow_smooth
  заявляє «E_{t+1}=E_t+λ·Ric(E_t)» — розрив документація↔код (внутрішній
  docstring RicciFlowSolver чесно каже «discrete Laplacian smoothing»).
- **[LOW-R2]** docstring «Converges in 8–15 iterations» і «10x fewer steps» —
  непідтверджені заяви (перевірити тестами/бенчами у Фазах 4–5).
- **[LOW-R3]** curvature_clip застосовується лише в compute_ricci_curvature,
  але НЕ до лапласіана в evolve_step — заявлений захист від «numerical
  explosion» не діє на реальному шляху еволюції.

### grover_approx.py (462 р., ПОВНІСТЮ)
Верифіковано ✓: делегує θ/k_raw/phase/amplitude в grover_math ✓; log₂(P_fail)
= 2·log₂|sin(2εθ)| точно / −N як worst-case bound — коректно ✓;
precision_report з крос-перевіркою recomputed_amplitude ✓.

Findings:
- **[HIGH-A1]** grover_approx.py:78,130 — МЕЖА 106 ЗАМІСТЬ КАНОНІЧНОЇ 107:
  `_LOG2_PFAIL_EXACT_LIMIT = 106` захардкожено локально, НЕ імпортується
  MANTISSA_HORIZON_N=107 з poincare_disk_metric. fast_approx_phase повертає
  P=1.0 вже при N=106 (`106 <= n <= 1023`) — ТОЙ САМИЙ off-by-one, який фікс
  2026-07-25 усунув у _engine_shared.py (k_raw(106)≈7.07e15 < 2^53 — ще
  представний). До того ж внутрішньо неконсистентно: fast_log2_pfail для
  N=106 йде точним шляхом (`> 106`), а fast_approx_phase — шорткатом (`>= 106`).
  Дрейф дублікатів константи — рецидив задокументованої проблеми.
- **[LOW-A2]** grover_approx.py:262–264, 344, 430–431 — локальні реімплементації
  θ (дублі канону) всередині epsilon_from_n/precision_report поруч із
  використанням централізованого compute_grover_theta — ризик дрейфу.
- **[INFO-A3]** docstring-числа «1.33B ops/sec Rust / 122M WASM» — перевірити
  у Фазі 5.

### grover_fused.py (404 р., ПОВНІСТЮ)
Верифіковано ✓: forward P=cos²(2εθ) ✓; dP/dε=−2θsin(4εθ) ✓;
sin(4u)=2sin(2u)cos(2u) ✓; RMS-градієнт −P·⟨g,attended_pre⟩/(ΣP²+δ)^{3/2}
(HIGH-05 фікс) ✓; grad_P з двох шляхів (attn+rms) ✓.

Findings:
- **[MEDIUM-F1]** grover_fused.py:267–277 — backprop через нормалізацію
  x̂=x/‖x‖: Якобіан (I−x̂x̂ᵀ)/‖x‖ вимагає ділення на ОРИГІНАЛЬНУ ‖Q‖, а код
  ділить на ‖Q_norm‖=1 (Q_sq_sum з ОДИНИЧНИХ векторів) → grad_query/grad_keys
  мають хибний масштаб (бракує 1/‖x‖; напрям правильний). gradcheck проти
  autograd-еталона це б виявив — перевірити наявність такого теста у Фазі 4.
- **[INFO-F2]** «NaN Protection ε.abs().clamp(1e-12)» заявлено в docstring, але
  у формулах градієнтів НЕМАЄ ділення на ε (NaN-ризику немає); epsilon_safe
  вжито лише в grad_theta, де він замінює ε=0 на 1e-12 (нешкідливо). Захист
  декоративний/зайвий, docstring перебільшує.

### amplitude_engine.py (615 р., ПОВНІСТЮ)
Верифіковано ✓:
- Конструктор: канонічний pipeline θ→k*→ε(clamp ±0.5)→cos²(2εθ) для N≥54,
  sin²((2k+1)θ) для N≤53; θ=None → P=1.0 (Asymptotic/Certainty) ✓
- _fallback_high_precision: Decimal-pipeline з 65-цифровим π, Taylor-cos —
  коректна формула (HIGH-02/M-2 фікси задокументовані) ✓
- Градієнти: Taylor 8εθ² при |ε|<1e-7; (2/ε)P_fail та −ln2·P_fail узгоджені
  з тотожностями в small-angle режимі (θ мале там, де використовуються) ✓
- verify_amplitude_integrity: незалежна Python-перевірка Rust/WASM ✓

Findings:
- **[MEDIUM-E1]** СУПЕРЕЧЛИВІ docstrings в одному файлі: module (19–23)
  «54–100 stable / 101–1023 log-scale / N>1023 Rejected» vs class (72–76)
  канон Paper 09 «54–106 / 107–1023 Asymptotic / >1023 Certainty». Модульний
  docstring застарів. Також ліміти: «1 to 10M+» (102), 10B hard limit (115),
  «18.4 quintillion» (376) — три різні заяви про межі.
- **[LOW-E2]** _fallback_high_precision:326–333 — для N≤53 θ береться з
  float64 math.asin і конвертується в Decimal → заявлені «50 digits» реально
  ~15 значущих цифр у Regime I (для N∈[54,1023] — повний Decimal ✓).
- **[LOW-E3]** verify_precision_at_scale:505+523 — тест 1Q qubits ловить
  ValueError від ЛІМІТУ 10B конструктора, а коментар каже «theta underflow» —
  працює випадково, причина інша ніж задокументовано.
- **[INFO-E4 → Фаза 5]** run() повертає КЕШОВАНИЙ результат з __init__
  (чесно задокументовано) — «~2M ops/s» вимірює читання кешу, НЕ обчислення.
  Врахувати при інтерпретації ops/sec-заяв у Фазі 5.

### Геометрія: poincare_disk_metric.py (224 р., ПОВНІСТЮ) + poincare_engine.py (168 р., ПОВНІСТЮ)
Верифіковано ✓:
- R(N)=tanh(log₂(N+1)/10): R(53)=0.5194, R(107)=0.5886, R(1023)=0.7616,
  R(5×10⁹)=0.9968 — усі числа docstring збігаються з обчисленням ✓
- MANTISSA_HORIZON_N = ceil(2(55−log₂π)) = ceil(106.697) = 107 — єдине
  канонічне джерело, імпортується engine-шаром і regime-шаром ✓ (фікс 106→107
  задокументовано в docstring)
- Гіперболічна відстань на діаметрі 2·artanh(|R₁−R₂|/(1−R₁R₂)) — коректна ✓
- BoundedDict LRU 10K для кешу R(N) — без витоку пам'яті ✓
- poincare_engine.py — чесно маркований PoC (Phase 10-F, «Do not use for
  production routing»); формули R=1−e^{−N/C}, acosh-відстань коректні ✓

Findings:
- **[LOW-G1]** poincare_disk_metric.py:184 — docstring get_scaling_factor
  містить стару лінійну формулу «1/(1−tanh(N/1023))», код використовує
  log-формулу. Документаційна неточність.
- **[INFO-G2]** Два Poincaré-модулі співіснують (poincare_disk_metric =
  production, poincare_engine = PoC) — ризик плутанини; PoC чесно маркований.

### τ-кластер: grover_attention.py (844 р., ПОВНІСТЮ)
Верифіковано ✓:
- Конвенція: P = cos²(2·ε·inv_tau·θ), inv_tau=1/τ; τ>1 → ширша апертура —
  САМОУЗГОДЖЕНА в межах коду (звірка з доктриною docs — Фаза 7)
- compute_cosine_epsilon: ε=0.5(1−cos_sim) ∈[0,1], clamp до [0,0.5] перед
  оракулом (рядки 326, 522) ✓
- RMS-нормалізація V_out = ΣPv/√(ΣP²+δ) — захист від вибуху норм ✓
- Каузальна маска через zero-projection (не −inf softmax) — коректно для
  denominator-free схеми ✓
- _compute_theta: канон для N≤1023, далі log-наближення 2^(−N/2) з
  underflow-guard 1e-308 ✓

Findings:
- **[MEDIUM-T1]** grover_attention.py:278–282 — Adaptive Tau:
  context_scale = 1+η·ln(L), learnable η БЕЗ обмеження знизу. При
  η·ln(L)<−1 inv_tau від'ємний → raw_phase від'ємна → clamp(0,π/2) дає
  phase=0 → P=1 для ВСІХ токенів (рівномірна увага) мовчки, без помилки.
- **[LOW-T2]** grover_attention.py:678 — AQUAHologram.theta_N =
  π/(4·⌊√n_qubits⌋) — ТРЕТЯ формула θ (не arcsin(√(M/2^N)) і не
  arcsin(1/√N)); без docstring-обґрунтування відхилення від канону.
- **[LOW-T3]** grover_attention.py:402 — тавтологічний ternary
  `theta.item() if not learnable else theta.item()` — мертвий код.
- **[INFO-T4]** «Теореми» в docstrings AQUAHologram (Analytical Phase
  Optimality, Direction Phase Orthogonality) — евристичні proof sketches,
  подані як доведені теореми. Для наукової публікації потребують строгих
  доказів або перекваліфікації в гіпотези.

### Крипто-кластер (аудит через Search-агента, верифіковано за кодом у відповіді)
Findings:
- **[CRITICAL-C1]** crypto_nist.py — заявлена інтеграція NIST FIPS 203/204/205,
  але ЖОДНОЇ реалізації ML-KEM/ML-DSA/SLH-DSA немає — лише база даних
  стандартів (_NIST_STANDARDS dict) + SHA-256 fingerprint. Модуль чесно
  названий «Analyzer», але docstring «All three standards are integrated»
  вводить в оману.
- **[CRITICAL-C2]** crypto_primitives.py:386–461 — KeyExchange є СИМУЛЯЦІЄЮ
  (сам docstring каже «simulation»), але повертає `quantum_resistant=True`
  і shared_secret без жодного реального обміну ключами (обидві «сторони»
  в одному процесі; амплітуда P детермінована від N → не секрет).
- **[HIGH-C3]** crypto_primitives.py:509–625 — DigitalSignature НЕ є підписом:
  «signature» = SHA-256(msg_hash, P, timestamp) БЕЗ приватного ключа —
  будь-хто може «підписати»; verify (571) — не-constant-time `==`
  порівняння рядків (дрібниця на тлі відсутності ключа).
  `quantum_resistant=True` hardcoded (623).
- **[HIGH-C4]** amplitude_crypto_sentinel.py — власна «амплітудна
  криптографія» на IEEE 754 float — нестандартизований примітив;
  P3 «key determinism» виводить ключ з детермінованих констант (ε=0.25,
  0.37, N=1000) — нульова ентропія секрету; P2 (143) обчислює
  `2**N_large` для N=10⁷ в умові — уникає лише через short-circuit ternary.
- **[MEDIUM-C5]** crypto_primitives.py:429–433, 596 — float P у форматуванні
  `:.15f` входить у SHA-256 key/signature material — крос-платформна
  float-недетермінованість може дати різні ключі на різних платформах.
- **[OK]** crypto_cert.py — чесний SHA-256 hash chain, stdlib, без проблем ✓.
  secrets.token_hex для nonce ✓. MD5/SHA1/ECB відсутні ✓. Hardcoded секретів
  немає (seed "DEADBEEF"/chip_id — demo-дефолти PUF, не ключі).

**Claim 6 (NIST FIPS-сумісна криптографія): NO** — реальних PQC-примітивів
немає; є SHA-256 (FIPS 180-4 ✓) + симуляції/довідкові дані про FIPS 203/204/205.

### Sentinel-кластер (аудит через Search-агента)
Findings:
- **[MEDIUM-S1]** horner_fidelity_sentinel.py:11–18 — docstring стверджує, що
  коефіцієнти є «MATHEMATICAL INPUT to the entire amplitude computation for
  N≤53» — ЗАСТАРІЛО: з 2026-07-24 Horner вилучено з live-шляху
  (log_scalar_regime.py:195–205), sentinel тепер охороняє мертвий код.
  Сама математика sentinel-а (3 шари, aₙ=C(2n,n)/(4ⁿ(2n+1))) коректна ✓.
- **[MEDIUM-S2]** Обидва sentinels НЕ raise: check_horner_fidelity → Report,
  deployment_gate → (bool, msg) tuple — enforcement повністю на caller-і.
  Викликаються лише з CLI та unit-тестів, НЕ з production-шляхів core/api
  (потребує перевірки у Фазі 2/3 — чи є CI-gate).
- **[LOW-S3]** math_invariant_sentinel.py — 7 інваріантів I1–I7 математично
  реальні ✓ (вкл. виправлений I5 та baseline-fix 2026-07-25 проти
  сертифікації failing-стану). Але I1/I3/I4/I6/I7 тестують фіксовані
  синтетичні θ (0.12345, 0.15, 0.2), не реальні θ(N) з диспетчера.
- **[MEDIUM-S4]** log_tensor.py — концептуальний каркас: зберігає лише
  log-розмірність, ЖОДНОЇ log-space арифметики (немає logsumexp,
  log-множення); docstring обіцяє «10M+ qubits, 20+ decimal precision» —
  не підкріплено імплементацією. Єдиний з трьох файлів з залежністю numpy.

### Побіжний source-скан підсистем (survey depth; глибокий трейсинг — Фаза 3)
Верифіковано ✓:
- api/middleware/jwt_auth.py:106–130 — JWT secret: explicit → env → FAIL CLOSED
  у production (RuntimeError без JWT_SECRET_KEY); dev auto-generate з гучним
  warning ✓. bcrypt-stub (24–36) fail-closed: checkpw → завжди False ✓.
- license_server/security/input_validator.py:42–52 — LICENSE_SECRET_KEY lazy
  validation, RuntimeError без env ✓. token_validator.py:277–280 — реальний
  RSA public_key.verify (PKCS1v15) + fingerprint ✓.
- api/: `eval(`/`exec(`/`verify=False`/`sha1` — 0 у виконуваному коді (збіги
  лише в XSS-блок-листах security_guard/specnaz_guard:81).
- holomisha/: збіги eval/exec — лише тест-фікстури, демо та детектори
  (ghost_hunter, smith_adapter шукають eval як вразливість);
  linear_math_cli_updated.py:672 `eval(input_data)` — ХИБНА ТРИВОГА: рядковий
  літерал sample_code для code-fix бенчмарку, не виконуваний код.

Findings:
- **[MEDIUM-W1]** web-platform/middleware.ts:16–32 — auth-токени в
  localStorage, server-side захист маршрутів ВІДСУТНІЙ («Don't block routes
  without cookies», перевірка лише в React-компонентах) → токен доступний
  XSS; SSR-редіректи тільки для /login|/register. Обмеження чесно
  задокументовано в коментарях — звірити з docs/AUTH_LIMITATIONS.md у Фазі 7.
- **[LOW-P1]** api/routes/developer.py:1522 — hashlib.md5(user_id) як seed
  (не крипто-контекст, але суперечить власному правилу проєкту «zero
  hashlib.md5 in non-test files» — holomisha/test_session10_verification.py:160).
  Аналогічно license_server/watermarking.py:229 (md5 як extended parity).
- **[LOW-P2]** holomisha/start_security_manager.py:55 та
  start_agent_coordinator.py:55 — запуск server/main.py через
  `exec(open(...).read())` замість import/subprocess — крихкий
  лаунчер-патерн (локальний файл, не RCE-вектор).

**Gate Фази 1: PASSED** — увесь core/ math прочитано повністю, крипто- і
sentinel-кластери verified, підсистеми проскановано. Всі findings з
file:line-доказами. Розподіл: 2 CRITICAL, 3 HIGH, 10 MEDIUM, ~20 LOW/INFO.

### Примітка процесу
4 паралельні Search-агенти (крипто/sentinel/геометрія/τ) повернули результати,
які було ОЧИЩЕНО через надмірну довжину (82K–107K символів кожен). Повторний
запуск — послідовно, з жорстким лімітом виводу (~60 рядків, лише findings).

---

## Фаза 2 — Архітектура (зібрані докази)

### Межі модулів (import chains)
Верифіковано ✓:
- core/ НЕ імпортує military/, license_server/, web — 0 збігів ✓
- core/ НЕ імпортує ABSOLUTE_COLAB — 0 збігів ✓
- Усі import omega_core_native в core/ — у try/except з fallback ✓
  (pemf_engine_bridge:407, grover_approx:93, amplitude_engine:387→Decimal
  fallback, omega_university:59)
- kernel/engine_router.py:379–388 — try/except з падінням у Python fallback ✓
- api/routes/_engine_shared.py:46–48,146,503 — КАНОНІЧНИЙ: імпортує
  MANTISSA_HORIZON_N=107 з poincare_disk_metric, коментар «cannot drift
  apart again» ✓

Findings:
- **[HIGH-ARCH1]** СИСТЕМНИЙ ДРЕЙФ МЕЖІ 106 vs 107 у ТРЬОХ модулях попри
  існування канонічного джерела:
  1) core/grover_approx.py:78 `_LOG2_PFAIL_EXACT_LIMIT = 106` (=HIGH-A1);
  2) kernel/engine_router.py:44 `hyperbolic_radius(106)` + docstrings
     «N < 106» (чесно маркований «primarily used in tests»);
  3) api/routes/math_tools.py:25 `hyperbolic_radius(106)` — PRODUCTION route:
     _engine_from_radius (34–41) класифікує N=106 як asymptotic_crossover,
     тоді як _engine_shared для N=106 дає rust_native — розбіжні відповіді
     двох endpoint-ів про той самий N. Фікс 2026-07-25 застосовано ЛИШЕ
     до _engine_shared.py — рецидив класу багів «дублікат константи».
- **[MEDIUM-ARCH2]** ДРЕЙФ EVENT HORIZON: _engine_shared.py:149 —
  hyperbolic_radius(5×10⁹)≈0.997 (канон Paper 09 §4.4), але
  kernel/engine_router.py:46 та api/routes/math_tools.py:27 — hardcoded
  0.9999 (≈N=805T, стара межа). Класифікація wasm_log_tensor vs
  wasm_unlimited розходиться на ~5 порядків між модулями.
- **[LOW-ARCH3]** core/aqua_dialogue_agent.py:131 — єдине порушення межі
  core→api (`from api.db.models import DialogueSession`); lazy import
  усередині функції під try — не ламає імпорт core без api, але
  інвертує шарування (core знає про api-моделі).
- **[LOW-ARCH4]** omega_university.py:61–69 — «Verify native module is
  functional» викликає лише власні Python-функції-константи
  get_max_qubits_engine_*, ЖОДНОГО виклику native API — вакуумна перевірка
  функціональності.

### Дублікація ABSOLUTE_COLAB/ (фіксація, без глибокого аудиту — out of scope)
- ABSOLUTE_COLAB/core/ = 59 файлів-копій ЗАСТАРІЛИХ версій:
  grover_attention.py 656 р. (актуал 844), amplitude_engine.py 491 р.
  (актуал 615), poincare_disk_metric.py 189 р. (актуал 224),
  ricci_flow.py 478 р. (актуал 549). Ризик: агент/розробник редагує
  застарілу копію; старі копії містять до-фіксові межі. → Рекомендація
  до Фази 8: або автосинхронізація, або README-маркер «SNAPSHOT, не
  редагувати».

TODO Фаза 2:
- [x] core → api/military/license_server межі
- [x] omega_core_native fallback-контракт (усі входи try/except)
- [x] Фіксація дублікації ABSOLUTE_COLAB
- [x] Граф залежностей api → core, sentinel у CI
- [x] Мапа дублів констант меж (106/0.9999)

### CI-архітектура (.github/workflows/)
Факти: ci.yml (139 р.) — лише 17 вибраних тест-файлів із 148+
(test_engine_shared ✓, test_engine_router ✓, але ЖОДНОГО теста grover_math /
log_scalar_regime / amplitude_engine / sentinel-ів); tests.yml — тільки
test_amt_trainer.py + pyflakes 3 файлів; sast.yml, release.yml.

Findings:
- **[MEDIUM-ARCH5]** CI НЕ запускає тести математичного ядра та sentinel-ів:
  grep sentinel|horner|invariant по workflows — 0 збігів. Підтверджує
  MEDIUM-S2: deployment_gate не викликається жодним CI-шляхом — sentinel-и
  декоративні й на рівні інфраструктури. ~88% pytest-файлів поза CI.
- **[INFO-ARCH6]** _engine_shared.py:130 сам документує історію дрейфу
  0.9999: виправлено в собі, але kernel/engine_router.py:46,
  api/routes/math_tools.py:27 і core/poincare_engine.py:54 (PoC) досі 0.9999.

**Gate Фази 2: PASSED** — межі модулів простежено, fallback-контракти
верифіковано, дублікацію та дрейфи констант зафіксовано з доказами.

---

## Фаза 3 — Execution Paths (зібрані докази)

### Головний compute-шлях: _amplitude (_engine_shared.py:671–858)
Верифіковано ✓:
- Каскад rust_native (R<0.5886=N<107) → asymptotic (≤R≤0.7616) → WASM
  (per-engine circuit breakers, log vs unlimited незалежні) →
  _python_fallback_amplitude — повний ланцюг без дірок ✓
- _python_fallback_amplitude (624–666): Правило 4 дотримано — чесна
  формула; фікс 2026-07-24 (placeholder theta 1e-308 → P=1.0 при
  theta=None) задокументований і коректний ✓
- _check_license/_check_domain_license (934–990): fail-closed 401/403 ✓
- INNO-001 threat-aware routing (882–931): W≥0.8 → rust override через
  contextvar з finally-reset ✓

### Auth-шлях (auth.py + jwt_auth.py)
Верифіковано ✓:
- login (auth.py:279–289): timing-guard — dummy hash_password при
  невідомому user (283), єдина відповідь «Invalid credentials» ✓
- hash_password: SHA3-512 + bcrypt(12) ✓; verify_token (467–495):
  revocation check + jwt.decode(algorithms=["HS256"]) фіксовано — без
  alg-confusion ✓

### License-шлях (license_checker.py)
Верифіковано ✓: enabled=true за замовчуванням (71–75); disabled → 503
(fail-closed, окрім safe_paths); кеш → blockchain-валідація →
request.state.license ✓.

Findings:
- **[MEDIUM-EP1]** license_checker.py:123–137 — TEST_MODE=true дає ПОВНИЙ
  обхід ліцензування (tier=unlimited) БЕЗ guard на ABSOLUTE_ENV=production
  — помилково виставлена env-змінна в проді = безкоштовний unlimited
  (контраст: JWT-шар МАЄ production-guard для секрета).
- **[LOW-EP2]** _engine_shared.py:168–182 — docstring
  _engine_from_poincare_radius застарілий: «R < 0.10 → Center»,
  «Event horizon N≈805T (R=0.9999)» — суперечить власному коду
  (191–198: 0.5886/0.7616/0.997) у тому ж файлі, де дрейф був виправлений.
- **[LOW-EP3]** _engine_shared.py:912,921 — `prev_override = ..._cv.get()`
  присвоєно й ніколи не використано (мертва змінна ×2).
- **[INFO-EP4]** _init_lml (210–233) — sys.path.insert-хак для імпорту
  linear_math_lib з holomisha/ — працює, але крихка залежність від
  розташування директорій; graceful fallback на SHA-256 ✓.

**Gate Фази 3: PASSED** — compute/auth/license шляхи простежено від entry
до рушіїв; happy/error/fallback гілки перевірено.

---

## Фаза 4 — Tests (реальні прогони pytest)

Команда (канонічна): `& $py -m pytest tests/unit/ --ignore-glob "*military*"
--ignore tests/unit/test_brave1_showcase.py --ignore tests/unit/test_cli_categories.py`

### Повний прогін tests/unit/ (2026-07-26)
**Результат: 9517 passed / 345 failed / 211 errors / 19 skipped за 5:56**
(~5.5% сюїти не зелені). Лог: logs/audit_phase4_full_run.txt.

### Позитивні верифікації ✓
- **Усі 8 sentinel-файлів: 350 passed / 0 failed** (30.79s) — horner_fidelity,
  math_invariant, molecular_screening, molecular_simulation, o1, poincare_metric,
  shor_period, temperature_convention ✓
- Математичне ядро (grover_math/log_scalar/poincare/engine_shared):
  434 passed / 4 failed — ядро в основному зелене ✓
- **gradcheck існує і PASSED**: test_aqinn.py::TestAQUATritonKernel::
  test_fused_aqua_v3_gradcheck (float64, autograd-еталон) — закриває
  питання Фази 1 щодо покриття MEDIUM-F1 ✓

### Findings
- **[HIGH-T1]** tests/unit/conftest.py:52–83 — conftest НАВМИСНО підміняє
  8 модулів core.* версіями з ABSOLUTE_COLAB/core/ (paged_grover_cache,
  aqua_longcontext, aqua_lm_trainer, grover_attention, qalf_loss,
  n_annealing, modality_bridge, aqua_generator) для ВСІХ юніт-тестів.
  Докази: трейсбеки падінь показують ABSOLUTE_COLAB\core\grover_attention.py
  (656 рядків, stale) замість core/grover_attention.py (844 рядки).
  Наслідок: юніт-тести цих модулів тестують ЗАСТАРІЛИЙ код, а не
  production core/ — інверсія самої мети тестування.
- **[HIGH-T2]** Сюїта НЕ зелена: 345 failed + 211 errors. Порушує власне
  Залізне Правило #1 («тести → зелені»). CI цього не бачить, бо ганяє
  лише 17 файлів (MEDIUM-ARCH5).
- **[HIGH-T3]** ~223 падінь через зниклий модуль `api.routes.defense`
  (test_defense_workbench 172, test_defense_demo 39, test_industry_modules 12):
  ModuleNotFoundError — модуль видалено/перейменовано без чистки тестів.
- **[HIGH-T4]** ~163 errors через перейменування holomisha/server/core/ →
  holo_core/: тести хардкодять старий шлях (test_inno001_adaptive_lattice 54,
  test_session57_intelligence 54, test_session60_self_healing 36,
  test_session61_heal_api 26, test_pqc_implementation 41, test_synergy_bridge 6).
  Файли existують у holo_core/ (перевірено Glob) — потрібна лише правка шляхів.
- **[MEDIUM-T5]** 7 файлів ламають collection: test_military*.py ×5,
  test_brave1_showcase.py, test_cli_categories.py — ModuleNotFoundError:
  military. Без --ignore ламається збір УСІЄЇ сюїти.
- **[MEDIUM-T6]** test_mathematical_correctness.py:84–85 — застарілий assert
  `compute_grover_theta(500) is None` суперечить фіксу 2026-07-25
  (log_scalar_regime.py:363–403: Regime II θ валідна для 54–1023;
  код повертає 5.5e-76). Той самий файл на 97–101 тестує None лише >1023
  правильно — рядки 84–85 просто не оновили.
- **[MEDIUM-T7]** test_amplitude_engine_fallback.py:116,124 — 2 тести
  очікують СТАРУ семантику 1/√N від calculate_amplitude_high_precision
  (коментар у тесті: «Rust FFI still uses 1/sqrt(N)»), а код повертає
  cos²-значення (0.9613 для N=4; 0.99999 для N=5B) — тести не оновлені
  після фіксу HIGH-02. Додатково stderr: «sqrt_newton: max iterations
  reached» — заслуговує окремої перевірки у Фазі 5.
- **[MEDIUM-T8]** test_engine_shared.py:48 — тест очікує
  LICENSE_LIMITS["unlimited"]==5_000_000_000, код має 10^18
  (_engine_shared.py:516) — дрейф констант тест↔код.
- **[MEDIUM-T9]** test_session59_adaptive_security.py::TestSentinelAdapterAdaptive
  (5 падінь) — тестує інтеграцію AdaptiveThresholdManager у
  sentinel_adapter.py, але grep показує: у holomisha/adapters/sentinel_adapter.py
  НЕМАЄ жодної згадки adaptive/threshold_mgr/record — функціональність
  Session 59 Gap 4b відсутня в коді (тести написані наперед або код втрачено).
- **[MEDIUM-T10]** test_aqua_llm_pipeline.py — імпортує
  `qalf_loss_from_attention`, якої НЕ ІСНУЄ ніде в кодовій базі (grep=0),
  і параметр `AQUATrainerConfig(target_context_length=...)`, який існує
  лише в AQUA_DOCTRINE_LONGCONTEXT_2026.md — тести написані проти
  доктрини, а не коду (доктрина↔код дрейф).
- **[LOW-T11]** test_optimization_amplitude_engine.py:67 —
  test_performance_consistency ділить на avg_time=0.0 (роздільність
  time.time() на Windows) → флакі за дизайном; треба perf_counter + мінімальний поріг.
- **[INFO-T12]** Прогін вимагає локального Redis (тести підключаються до
  localhost:6379) — без нього частина результатів відрізнятиметься.

**Gate Фази 4: PASSED (зі знахідками)** — сюїту реально запущено, покриття
інваріантів сентінелами підтверджено (350 ✓), gradcheck ✓; але сюїта в
цілому НЕ зелена (556 не-pass), і conftest-підміна ABSOLUTE_COLAB (HIGH-T1)
підриває довіру до частини «зелених» результатів.

---

## Фаза 5 — Benchmarks (свіжі вимірювання, 2026-07-26, ця машина Windows)

Інструмент: poc/audit_phase5_bench.py (perf_counter_ns, 2000 викликів,
медіана) + точкові заміри run_batch/run_batch_inplace.

### Свіжі результати (single-call медіани через _amplitude)
| Випадок | median | engine |
|---|---|---|
| N=50 | 2.20 µs | rust_native |
| N=106 | 2.20 µs | rust_native |
| N=107 | 1.30 µs | asymptotic_crossover |
| N=1023 | 1.30 µs | asymptotic_crossover |
| N=10⁵ | 58.20 µs | wasm_log_tensor |
| N=10¹⁹ | 58.40 µs | wasm_unlimited_sovereign |

**O(1)-інваріант щодо N ПІДТВЕРДЖЕНО всередині кожного рушія** ✓:
rust 2.20=2.20 (N=50 vs 106); asympt 1.30=1.30; wasm 58.2≈58.4
(N=10⁵ vs 10¹⁹). Розкид МІЖ рушіями 44.9× — очікуваний (різні шляхи),
але вартий згадки при маркетингових формулюваннях «O(1) для будь-якого N».

### Batch-пропускна здатність (свіжа)
- rust run_batch, 1M targets, N=50: 0.0402 s → **24.9M ops/sec**
- rust run_batch_inplace, 1M, min з 10: **peak 32.1M ops/sec** (median 31.3M)
- rust run_batch_inplace, 10k, min з 200: **peak 32.6M ops/sec** (median 29.6M)
- wasm run, 100k targets, N=10⁵: 0.0029 s → **33.9M ops/sec**

### Findings
- **[HIGH-B1]** Задекларований peak **363.6M ops/sec** (docs/papers,
  SDK docstrings, web-dashboard, SERVER_INFRASTRUCTURE_ROADMAP) проти
  свіжого заміру **32.6M peak** на поточній машині — розбіжність ~11×.
  Гіпотеза (не висновок): регресія після exact-asin фікса — існує
  omega_core_native.pyd.backup_pre_exact_asin_fix; або інше залізо.
  Вимагає звірки у Фазі 6 (Claims) і оновлення заявок або пояснення в доках.
- **[HIGH-B2] PRODUCTION-дефект, не тестовий:** api/middleware/specnaz_guard.py:42–43,179–184
  та api/middleware/security_guard.py:42–43,179–184 імпортують
  `holomisha.server.core.threat_logger/threat_neutralizer`, але модулі
  переїхали в holo_core/ → при старті API в логах зафіксовано:
  «holomisha.server.core not found — threat logging/neutralization
  disabled» — безпекова функціональність ТИХО ВИМКНЕНА в проді.
  Також api/security/scanner.py вантажить holomisha/server/core/*.py.
  Це той самий клас дефекту, що HIGH-T4, але в PRODUCTION-коді.
- **[MEDIUM-B3]** Підтверджено дефект 50-знакового шляху (ескалація LOW-E2
  з Фази 1): calculate_amplitude_high_precision(4) друкує в stderr
  «sqrt_newton: max iterations reached» і повертає
  0.96131896972656250000...090790139870 — після ~16 знаків сміття,
  заявлена точність «50 digits» НЕ досягається.
- **[LOW-B4]** benchmark_simple.py (корінь) падає сам: time.time()
  роздільність → avg=0.0 → ZeroDivisionError — той самий клас вади,
  що LOW-T11.

**Gate Фази 5: PASSED** — свіжі числа знято; O(1)-інваріант всередині
рушіїв підтверджено; розбіжності з заявками передано до Фази 6.

---

## Фаза 6 — Claims Verification (заявка → доказ → вердикт)

| # | Заявка (джерело) | Доказ | Вердикт |
|---|---|---|---|
| 1 | O(1) для будь-якого N (README:22) | Фаза 5: rust 2.20µs N=50==N=106; wasm 58.2≈58.4µs N=10⁵ vs 10¹⁹; test_o1_sentinel 17✓ | **ПІДТВЕРДЖЕНО** (всередині рушія; між рушіями — східці 44.9×) |
| 2 | Канонічна формула P=cos²(2εθ), θ=arcsin(√(M/2^N)) | 8 сентінелів 350✓; Фаза 1 line-by-line ✓ | **ПІДТВЕРДЖЕНО** |
| 3 | «No quantum hardware/libraries/simulators» (AGENTS.md) | grep qiskit/cirq/pennylane/braket/pyquil/qutip у core/ і requirements*.txt = 0 | **ПІДТВЕРДЖЕНО** |
| 4 | Rust peak 363.6M ops/sec (README:76, papers, SDK, dashboard) | Свіжий замір: peak 32.6M (inplace, min-of-200) | **НЕ ВІДТВОРЕНО** (~11× нижче; гіпотеза — exact-asin регресія або інше залізо; вимагає перевимірювання/виноски) |
| 5 | «1,333B ops/sec» Rust (vscode-extension README/UI/USER_GUIDE; CHANGELOG: «Fixed 363.6M → 1,333B») | Свіжий замір 32.6M — розбіжність ~40,000×; жодного бенчмарк-артефакта-джерела не знайдено | **СПРОСТОВАНО** — [HIGH-CL1] маркетингове число без доказу, внесене як «Fix» |
| 6 | WASM peak 14.6M ops/sec (README:87) | Свіжий замір: 33.9M | **ПІДТВЕРДЖЕНО** (заявка навіть консервативна) |
| 7 | Python fallback ~1,200 ops/sec (README:89) | Свіжий замір: 464,960 ops/sec | **ЗАСТАРІЛО** (занижено ~387× — нешкідливо, але неточно) [LOW-CL2] |
| 8 | 50-digit precision L3 BigDecimal (README:88) | Фаза 5: сміття після ~16 знаків + sqrt_newton warning | **СПРОСТОВАНО** (MEDIUM-B3) |
| 9 | NIST PQC compliance (маркетинг crypto) | Фаза 1: CRITICAL-C1/C2 (md5-водяні знаки, несправжній Kyber-шлях) | **СПРОСТОВАНО** (вже зафіксовано Фазою 1) |
| 10 | «7000+ тестів» (AGENTS.md) / «2,470/2,470 ✓» (IEEE paper) | Факт: ~9,881 тестів зібрано, але 345 failed + 211 errors | **ЧАСТКОВО**: кількість ✓ перевиконана, «всі зелені» ✗ (HIGH-T2); цифри в доках взаємно неузгоджені [MEDIUM-CL3] |

### Findings
- **[HIGH-CL1]** vscode-extension тиражує «1,333B ops/sec» у README, UI
  (extension.ts:3064), USER_GUIDE, API_ENDPOINTS_v3 — без бенчмарк-джерела;
  CHANGELOG подає це як «виправлення» 363.6M→1,333B. Розбіжність зі
  свіжим заміром ~40,000×. Пряме порушення принципу «докази перед
  твердженнями».
- **[MEDIUM-CL3]** Цифри продуктивності/тестів неузгоджені між джерелами:
  363.6M (README/papers) vs 1,333B (vscode-ext) vs 32.6M (свіже);
  «2,470 тестів» (IEEE UA paper) vs «7000+» (AGENTS.md) vs ~9,881 (факт).
  Потрібен єдиний джерело-файл бенчмарк-результатів з датою/залізом.
- **[LOW-CL2]** README L0 fallback «~1,200 ops/sec» занижено ~387×
  (факт 465K) — ймовірно заміряно до оптимізацій; оновити.

**Gate Фази 6: PASSED** — 10 ключових заявок звірено з доказами:
5 підтверджено, 1 частково, 1 не відтворено, 3 спростовано.

---

## Фаза 7 — Documentation Comparison (документація vs код) — 2026-07-26

Метод: ключові документи (README.md, docs/ARCHITECTURE.md, docs/TESTING.md,
TECHNICAL_VERIFICATION_MANUAL_UA.md, AGENTS.md, доктрина AQUA) звірено з
верифікованим станом коду з Фаз 1–6.

### Звірка (документ → код → факт)

| Документ | Твердження | Факт у коді | Статус |
|---|---|---|---|
| README.md:84-89 | Таблиця engine: L1 = 1–1,023; L2 WASM = 1,024–5B | Роутінг: rust ≤106, asymptotic 107–1023, WASM ≥1024 (`_engine_shared.py:93-105`) | Внутрішня суперечність із README:116-121 (там L1 ≤106, L2 = 107–1023, причому 107–1023 позначено «WASM», хоча це asymptotic_crossover) |
| `_engine_shared.py:22-28` (docstring) | «Mantissa Horizon (N=106)… When qubits ≥ 106» | Фікс 2026-07-25: межа = 107 (`MANTISSA_HORIZON_N`), задокументовано в тому ж файлі рядки 110-117 | Docstring модуля застарілий (не оновлений після власного фіксу) |
| `_engine_shared.py:540-541` (build_engine_info) | `qubit_range: "106 – 1,023"`, `peak_ops_sec: 500_000_000` | Межа 107; 500M не зустрічається в жодному бенчмарк-артефакті (Фаза 5: rust peak 32.6M, asymptotic ~1.3µs/call) | API віддає клієнтам застарілу межу і бездоказовий peak |
| docs/TESTING.md:36 | «7011+ passed, 140 файлів» (сесія 170) | Факт: 236 файлів у tests/unit/, ~9,881 зібрано, 345 failed + 211 errors | Застаріло; «passed» не відповідає поточному стану (HIGH-T2) |
| AGENTS.md / TECHNICAL_VERIFICATION_MANUAL_UA:287 | «148+ файлів», «7000+ тестів» | 236 файлів / ~9,881 тестів | Застаріло (заниження), цифри між доками не узгоджені (MEDIUM-CL3) |
| docs/ARCHITECTURE.md:26-32 vs README.md:135-140 | Batch-таблиці WASM/Rust | WASM 10k: 4.45M (ARCH) vs 8.7M (README); Rust 10k: 38.4M (ARCH) vs 174M (README) | Два «канонічні» документи взаємно суперечать (2–4.5×) |
| docs/TESTING.md (весь) | Опис тест-інфраструктури | `tests/unit/conftest.py` підміняє 8 модулів core.* на ABSOLUTE_COLAB-версії (HIGH-T1) | Ніде в офіційній документації тестування це НЕ розкрито (лише SESSIONS_ARCHIVE.md:119 як «fix») |
| AGENTS.md «Known Pitfalls #3» | τ-конвенція в grover_attention.py інвертована відносно доктрини | grep `invert|конвенц|doctrine` у core/grover_attention.py = 0 збігів | Попередження існує ЛИШЕ в AGENTS.md; сам модуль не містить жодного застереження |
| AQUA_DOCTRINE_LONGCONTEXT_2026.md:663-665 | API `target_context_length`, `qalf_loss_from_attention` | У коді відсутні (grep по репо = 0 поза доктриною/тестами) | Доктрина описує нереалізований API; тести на нього падають (MEDIUM-T10) |
| README.md:107-108 | «8 quintillion qubits: 0.938 ms», «18.4Q: 0.5111 ms» | Свіжий замір N=10¹⁹: медіана 58.4 µs/виклик (wasm_unlimited_sovereign) | Порядок сумісний (sub-ms) — правдоподібно, конкретні мілісекунди не відтворювались |

### Findings
- **[MEDIUM-D1]** README.md суперечить сам собі щодо меж engine-ярусів
  (таблиця 84-89: L1 до 1,023 / L2 від 1,024 vs Poincaré-блок 116-121:
  L1 ≤106 / «L2 WASM» = 107–1023, що насправді asymptotic_crossover).
  Читач не може визначити фактичні межі без читання коду.
- **[MEDIUM-D2]** `build_engine_info` (products-facing API) віддає застарілу
  межу «106 – 1,023» та бездоказовий `peak_ops_sec: 500_000_000` —
  застаріла документація «вшита» у відповідь API, не лише в .md.
- **[MEDIUM-D3]** Тестова документація (TESTING.md, AGENTS.md, MANUAL_UA)
  застаріла за кількістю (140/148+ файлів vs 236; 7000/7011 vs ~9,881) і
  не розкриває conftest-підміну core.*→ABSOLUTE_COLAB (HIGH-T1) — це
  суттєвий факт для інтерпретації будь-яких «passed»-звітів.
- **[LOW-D4]** Docstring `_engine_shared.py:22-28` не оновлений після
  власного фіксу межі 106→107 у тому ж файлі (внутрішньофайлова
  неконсистентність).
- **[LOW-D5]** Інвертована τ-конвенція grover_attention.py задокументована
  лише в AGENTS.md; у самому модулі застереження відсутнє — ризик для
  нового коду, що імпортує GroverProjectionLayer напряму.
- **[INFO-D6]** ARCHITECTURE.md внутрішньо чесний (дата, залізо, методика
  бенчмарку сесії 25 вказані), але його batch-числа розходяться з README
  у 2–4.5×; підтверджує потребу єдиного джерела бенчмарків (MEDIUM-CL3).

**Gate Фази 7: PASSED** — 10 звірок документація↔код виконано; 6 знахідок
(3 MEDIUM, 2 LOW, 1 INFO); нових CRITICAL/HIGH не виявлено — розбіжності
документації є наслідками вже зафіксованих HIGH-T1/T2 та MEDIUM-CL3.

---

## ДОПОВНЕННЯ (Rollback Фаз 5–6) — 2026-07-26, після нових даних Винахідника

**Новий факт від Винахідника:** історичні 363.6M знято на ноутбуці 2010 р.
(2 ядра / 2.4 ГГц / 4 ГБ); ПОТОЧНА машина — НОВИЙ ноутбук 2026 р.
(12 ядер / 2.1 ГГц / 16 ГБ). Винахідник прогнав benchmark_native_vs_wasm.py:
native peak 1,369,863,506 ops/sec (qubits=1000, batch=10k).

### Верифікація-декомпозиція (poc/audit_phase5_bench2.py, ця ж машина)

| N | batch | run_batch peak | inplace peak | uniq(P) |
|---|---|---|---|---|
| 50 | 10k | 35.8M | 36.3M | 2409 (реальна тригонометрія/target) |
| 50 | 1M | 32.1M | 35.3M | 3970 |
| 106 | 10k | 1351M | 2941M | **1** (константа P=1.0) |
| 106 | 1M | 236M | 631M | 1 |
| 1000 | 10k | 1351M | 2703M | **1** |
| 1000 | 1M | 246M | 701M | 1 |

Межа константного шляху в .pyd: N=53 → uniq=458 (реальні обчислення);
**N≥54 → uniq=1, P≡1.0** (математично КОРЕКТНО: для N≥54
cos²(2εθ)≈1.0 у межах f64 — це не фейк, а аналітична відповідь;
але швидкість 1.35B вимірює саме цей швидкий шлях, не тригонометрію).

### Наслідки для знахідок

- **[HIGH-B1 → ЗНЯТО / перекваліфіковано в INFO-B1']** Мій замір Фази 5
  (32.6M) був при N=50 — режим РЕАЛЬНИХ поелементних обчислень;
  заявка 363.6M знімалась при qubits=1000/batch=10k (ARCHITECTURE.md:22)
  — асимптотичний шлях. Порівняння було apples-to-oranges. На умовах
  заявки нове залізо дає 1.35–1.37B — історичні 363.6M на 2-ядерному
  ноутбуці 2010 р. ПРАВДОПОДІБНІ (скейлінг ~3.8× консистентний).
  Гіпотеза «регресія exact-asin» — СПРОСТОВАНА. Залишкове
  застереження (INFO-B1'): headline-числа вимірюють асимптотичний
  шлях (N≥54, P≡1.0); режим реальної тригонометрії (N≤53) — ~36M
  на новому залізі; чесна комунікація має розрізняти ці два числа.
- **[HIGH-CL1 → MEDIUM-CL1']** «1,333B» у vscode-extension: підґрунтя
  ЗАМІРУ РЕАЛЬНЕ — 1.333B відтворено (свіже 1.35–1.37B на умовах
  заявки). Дефект звужується до НОТАЦІЇ/ОДИНИЦЬ: запис «1,333B»
  двозначний, а API_ENDPOINTS_v3.md:95 зберігає літерал 1333000000000
  (=1.333 трлн) — помилка ×1000. Не фабрикація, а одинична помилка
  запису, яку треба виправити на 1.333B + дата/залізо.
- **[LOW-CL2 — уточнено]** «Python 25.2M ops/sec» з benchmark_native_vs_wasm
  вимірює AmplitudeEngine.run(), який повертає КЕШОВАНИЙ результат з
  __init__ (INFO-E4) — це швидкість читання кешу. Реальне обчислення
  fallback-формули (_python_fallback_amplitude) — ~465K ops/sec.
- **[LOW-D7 нове]** benchmark_native_vs_wasm.py:314 друкує захардкожене
  «Hardware: consumer 2-core 2.4GHz laptop» — не відповідає фактичній
  машині (12 ядер / 2.1 ГГц / 16 ГБ) — треба детектувати залізо динамічно.
- Підтверджено також: batch-залежність піків (10k у кеші → 1.35B;
  1M у RAM → 236–246M) — при публікації піків вказувати batch size.

**Оновлений баланс знахідок: 2 CRITICAL, 8 HIGH** (B1 знято, CL1 → MEDIUM).
Вердикт домену «Продуктивність»: FAIL → **PASS з застереженнями**.
Загальний вердикт залишається FAIL (2 CRITICAL крипто + HIGH-B2/T1/T2).

**Контрольний прогін відтворюваності** (2026-07-26, повторний запуск
`poc/audit_phase5_bench2.py`): N=1000/10k — run_batch 1,333.3M / inplace 2,857.2M;
N=106/10k — 1,351.4M / 2,941.2M; N=50/10k — 35.8M / 36.4M; N=1000/1M — 234.2M /
708.2M. Відхилення від першого прогону ≤±6% — числа стабільні.
Фінальний звіт INDEPENDENT_AUDIT_2026-07.md синхронізовано з цим доповненням
(нова секція §7 Rollback; вердикти B1/CL1, таблиці та рекомендації оновлено).

---

# АУДИТ ДИСЕРТАЦІЇ «Substrate-Independent Computation» (2026-07-26)

Обʼєкт: текст дисертації (pasted, 2400 рядків, розділи 1–12 + додатки A–E).
План: 8 фаз. Звіт → docs/audit/DISSERTATION_AUDIT_2026-07.md.

## Фаза 1 — Реєстр заявок (повне читання: рядки 1–2400 прочитано) ✅

### Ключові кількісні заявки (з рядками тексту дисертації)

| # | Заявка | Рядок тексту | Спосіб перевірки |
|---|--------|--------------|------------------|
| Z1 | P = cos²(2εθ_N), ε=k*−k_raw∈[−½,½], Теорема 3.1 + доведення | 312–426 | Фаза 2: звірка з core/utils/grover_math.py |
| Z2 | θ_N = π/(4·max(1,⌊√N⌋)) «canonical form», «equivalent to arcsin(1/√N) for N≥4» | 459–477 | Фаза 2: канон коду = arcsin-форма; π/4√N — approx |
| Z3 | Теорема 3.5: log₂(P_fail) = 2+2log₂\|ε\|−N; «for N>53 → P→1.0 в f64» | 516–632 | Фаза 2: core/log_scalar_regime.py; N vs n=log₂N плутанина |
| Z4 | Corollary 3.6: N=10¹⁸ → log₂(P_fail)≈−10¹⁸ вміщується в int64 | 633–647 | Фаза 2 |
| Z5 | τ-конвенція AQUA: τ↑=різкіша увага; τ_code=1/τ_doctrine | 648–670 | Відомо (узгоджено з доктриною) |
| Z6 | Layer 1: ε = ½(1−⟨q̂,k̂⟩) — ДРУГА дефініція ε (∈[0,1]!) | 689 | Фаза 2: суперечить Lemma 3.3 (\|ε\|≤½) |
| Z7 | Layer 1 impl: grover_math.py::compute_grover_theta/compute_epsilon/compute_amplitude_stable | 696 | Фаза 3: існування функцій |
| Z8 | STM32H743: повний AQUA inference ≤12.65 мкс, <200 mW (але рядок 725: «<200 μW»!) | 14, 692, 721–727, 1598–1599 | Фаза 3: firmware/stm32h743/ + джерело числа |
| Z9 | Laptop: ~100 ns (Python), ~10 ns (Rust) на f(N,ε) | 693, 1601–1610 | Фаза 5: свіжий замір |
| Z10 | Manifold: N_eff=n·ρ·min(κ,n); R=tanh(log₂(N_eff+1)/10); K=−1/R²; λ₁≥(1−R²)/(4κ·log₂(n+1)); Δ=λ₁·N_eff/R² | 731–793 | Фаза 2: amplitude_manifold.py |
| Z11 | amplitude_manifold.py — «829 lines, 61 tests» | 794, 979, 2288–2291 | Фаза 3/4: факт = 858 рядків (Glob); тести порахувати |
| Z12 | manifold_geometric_optimizer.py — «669 lines, 46 tests» | 827, 1060, 2292–2295 | Фаза 3/4: факт = 656 рядків; тести порахувати |
| Z13 | «five computational regimes» але таблиця має 4 (EXACT/LOG_SCALAR/HYPERBOLIC/EVENT_HORIZON) | 960–977 | Фаза 2: звірити з кодом регіонів + внутр. суперечність |
| Z14 | Теорема 6.2 Threshold Optimality («minimizes expected waste») | 1012–1016 | Фаза 2: proof sketch — оцінка строгості |
| Z15 | Теорема 6.5 Certificate Soundness: convergence→(1+1/λ₁)-наближення з ймовірністю ≥P | 1057–1058 | Фаза 2: proof sketch — оцінка строгості |
| Z16 | Теорема 7.1 QAP→QUBO, A > max(F)·max(D)·N; build_qap_qubo() O(N⁴) | 1109–1118, 2182–2215 | Фаза 2/3: qap_solver.py |
| Z17 | QAP бенчі: N≤5 optimal; N=10<100ms; N=12<500ms; N=20<5s | 1128–1231 | Фаза 5: свіже відтворення |
| Z18 | test_qap_solver.py — «38 tests, 10 phases, 38/38 passing» | 1233–1267 | Фаза 4: прогін |
| Z19 | Теорема 8.1 Clique→QUBO, P>\|V\| | 1281–1307 | Фаза 2/3: max_clique_solver.py |
| Z20 | Clique бенчі: K5/K8/бипартитні точно; Turán ≥r−1; planted ≥5–6; N=100<10s, «ω≈13, знаходить ≥5» | 1318–1406 | Фаза 5: свіже відтворення |
| Z21 | test_max_clique_solver.py — «43 tests, 43/43 passing» | 1430–1464 | Фаза 4 |
| Z22 | Залізо: «2-core 2.4GHz, 4GB DDR3, Python 3.11.9» для ВСІХ експериментів | 76–91, 1129, 1469–1504, 2000 | Відомо: фактична машина 12 ядер/2.1ГГц/16ГБ (LOW-D7) |
| Z23 | Теорема 9.1 Substrate Independence (IEEE 754 → ідентичність ≤ε_mach; «exactly for N≤53») | 1518–1562 | Фаза 6: коректність формулювання (1 ULP ≠ correctly rounded) |
| Z24 | Порівняльні таблиці: Gurobi «minutes» на N=20 QAP; SA «~10min»; H100 ~1ns тощо | 1696–1837 | Фаза 6: без джерел — оцінка обґрунтованості |
| Z25 | «422 unit tests, zero regressions, < 60 seconds» + розподіл (61+46+38+43+36+28+72+48+50=422) | 20, 74, 1515, 1955–2001, 2282–2326 | Фаза 4: collect + прогін |
| Z26 | Appendix D: build_random_qap(n=20,seed=42) та інші генератори; команди відтворення | 2226–2280 | Фаза 3/5: існування API, запуск |
| Z27 | Central Result: «NP-hard solved in O(1) per-instance computation» | 2003 | Фаза 6: O(1) — лише амплітуда; солвер O(n²·K) — оцінка формулювання |
| Z28 | Критики (11.6): «validated», посилання на 13.04-20.04/неможливе-можливе.txt | 1874–1888 | Фаза 7: існування файлу; статус «критиків» як внутр. персон |

### Внутрішні дефекти тексту, знайдені при читанні (без коду)

- **[DIS-M1]** Рядок 607: артефакт чернетки «Wait —» усередині формального доведення Теореми 3.5; доведення плутає N (пряма розмірність) і n=log₂N, «доведення» завершується стрибком «when using the direct dimensionality parameter. ■» без виводу.
- **[DIS-M2]** Дві несумісні дефініції ε: гл.3 ε=k*−k_raw∈[−½,½] (Lemma 3.3: P∈[0.5,1]); гл.4 (рядок 689) ε=½(1−⟨q̂,k̂⟩)∈[0,1] → 2εθ_N до π/2, P∈[0,1] — суперечить Lemma 3.3 без пояснення переходу.
- **[DIS-M3]** Рядок 960: «five computational regimes», таблиця містить лише 4.
- **[DIS-M4]** Потужність STM32: рядок 14 і 1599 «<200 mW», рядок 725 «<200 μW» — розбіжність ×1000.
- **[DIS-M5]** Суперечність часу Clique N=50: рядок 1399 «<3 s», таблиця 10.4 (рядок 1806) «<1 s».
- **[DIS-M6]** Corollary 3.2: «One square root: θ_N=arcsin(1/√N)» — але canonical form (3.3) юзає ⌊√N⌋ без arcsin; список «5 операцій» не узгоджений із власною canonical form.
- **[DIS-M7]** Ref [2] назва спотворена: «Quantum Amplitude Amplification and Amplification» (має бути «...and Estimation»); Ref [22] «Childress, R., Gifford, A.» як автори STM32H743 Reference Manual (документ STMicroelectronics не має таких авторів) — вигадані автори.
- **[DIS-M8]** Теорема 9.4 «Democratization» оформлена як теорема з «Proof», хоча це маркетингове твердження, не математичне.
- **[DIS-M9]** Регіме-таблиця (рядки 965–976): «EXACT N<53» — канон коду N≤53 (межа: 53 включно EXACT); off-by-one щодо коду.
- **[DIS-M10]** «422 tests in <60 seconds» (рядок 1515) на «2-core 2.4GHz» — перевіримо фактичний час у Фазі 4.

## Фаза 2 (дисертація) — Математика vs канон коду ✅ (2026-07-26)

Емпірика: `poc/audit_diss_phase2_math.py`, вивід у `logs/audit_diss_phase2_math.txt` (mpmath dps=60).

### Знахідки (нові)

- **[DIS-C1] (HIGH, дефект КОДУ)** `core/log_scalar_regime.py::compute_p_fail_log2` (рядок 552): нахил **−N/2 замість −N**. Виведення в коментарі (рядки 544–548) губить множник 2 при log₂(θ): пише `2·log₂(2|ε|·θ) = 2·log₂(2|ε|) + log₂(θ)`, має бути `+ 2·log₂(θ)`. Емпірика (ε=0.3): N=60 код −31.47 vs точне (mpmath) −61.47; N=800 код −401.47 vs −801.47 — відхилення рівно N/2. **Формула дисертації (Теорема 3.5: 2+2log₂|ε|−N) ПРАВИЛЬНА**, збігається з mpmath до 0.01. Еталонна реалізація `amplitude_manifold.py::missing_pi_log2_pfail:607` теж правильна (N=60: −67.88 = −67.88 ✓). Тести не ловлять: `test_log_scalar_regime.py:292–303` асертять лише знак (<0) та −inf, не значення. Аудит read-only → дефект зафіксовано для звіту, код не правлено. Уточнює старий [LOW-2] → ескалація до HIGH.
- **[DIS-C2] (MEDIUM)** Заявка «canonical form θ_N=π/(4⌊√N⌋) equivalent to arcsin(1/√N) for N≥4» (Z2) — **ХИБНА як «equivalent»**: відношення π/(4⌊√N⌋)/arcsin(1/√N) → π/4 ≈ 0.7854 (N=4: 0.750; N=10⁶: 0.7854), не 1. Коректне формулювання: «proportional, asymptotic ratio π/4». Канон коду (`grover_math.py`) — arcsin-форма; π/(4⌊√N⌋) — approx-форма (ARCH1-дрейф з попереднього аудиту).
- **[DIS-C3] (MEDIUM)** Пороги класифікації Δ: дисертація (рядок 793) TRIVIAL<0.1, EASY<0.5, MODERATE<2.0, HARD<10.0, VERY_HARD≥10 і приписує їх `amplitude_manifold.py`; код (`manifold_geometric_optimizer.py:527–536`) — TRIVIAL<0.5, EASY<5, MODERATE<50, HARD<500, VERY_HARD≥500. **Розбіжність ×5…×50** + невірна атрибуція модуля (Δ-класифікація живе в оптимізаторі, не в manifold).
- **[DIS-C4] (MEDIUM)** Кривизна: дисертація Def 5.5 — **K=−1/R² константна**; реальний код `amplitude_manifold.py::_compute_curvature:374,431` — **аналітична K=−(dA/dR)²/A²** (pullback-метрика, chain rule dA/dθ·dθ/dR). Саме аналітична K живить τ(K) через `embed():229 curvature=point.curvature`. Docstring `evaluate():309` сам суперечить коду («K=−1/R² … scaled by amplitude gradient»). Текст дисертації описує ідеалізацію, не імплементацію.
- **[DIS-C5] (LOW)** Docstring-суперечність у `manifold_geometric_optimizer.py`: рядок 37 «N_eff = n/(ρ·κ)», рядок 159 «N_eff = n/(ρ·min(κ,n))» — а код (рядок 193) `n_eff = n·ρ·min(κ,n)` (множення, збігається з дисертацією Def 5.1). Дефект docstring коду, не тексту.
- **[DIS-C6] (LOW)** Два різні «difficulty_index» у коді: `amplitude_manifold.py:524` κ=|K|·R² (geodesic) та `optimizer.embed():210` Δ=R²/(λ₁·N_eff). Дисертація визначає лише Δ (Def 5.6, збігається з embed ✓), але омонімія в коді може плутати читача.
- **[DIS-C7] (INFO)** QAP-штраф: код `qap_solver.py:145` A = max(F)·max(D)·N (рівність); Теорема 7.1 вимагає строго A > max·max·N; Appendix D каже дефолт «auto (2·max·max·N)» — три версії не узгоджені.

### Підтверджені відповідності ✅

- Z4 log₂(P_fail)=2+2log₂|ε|−N ← правильна і в тексті, і в `amplitude_manifold.py:607` (лише log_scalar_regime дефектний, див. DIS-C1).
- Z8 N_eff=n·ρ·min(κ,n) ← `optimizer.embed():193` ✓ (попри криві docstrings).
- Z9 R=tanh(log₂(N_eff+1)/10) ← `amplitude_manifold.evaluate():319` ✓.
- Z10 λ₁ ≥ (1−R²)/(4κ·log₂(n+1)) ← `embed():203` ✓ (буквально).
- Z11 Δ=R²/(λ₁·N_eff) ← `embed():210` ✓ (орієнтація збігається).
- Z12 τ(K)=base/(1+|K|·R²·n) ← `curvature_adaptive_threshold()` ✓.
- Z13 K_predicted=⌈log(1/tol)/λ₁⌉ ← `predict_optimal_passes():308` ✓ (з amp-масштабуванням 312–313, у тексті не згаданим — дрібниця).
- Режими R<0.52/0.76/0.999 ← `embed():215–222` ✓.
- Z14 Clique-штраф P>|V| ← код P=2N ✓; `build_planted_clique_graph` існує (`max_clique_solver.py:509`) ✓.
- Z7 Layer-1 функції grover_math ✓ (попередньо).

## Фаза 3 (дисертація) — Відповідність код ↔ текст ✅ (2026-07-26)

### Знахідки

- **[DIS-C8] (MEDIUM)** API `AmplitudeManifold` у §5.6 (рядки 980–983) вигаданий: текст дає `embed(n, sparsity, condition)`, `evaluate(point)`, `difficulty_report(n, sparsity, condition)`. Реальний клас (`amplitude_manifold.py:140–758`): **методу `embed` НЕМАЄ**, `evaluate(n, numerator)`, `difficulty_report(n, numerator)`. `embed(n, sparsity, condition_estimate, …)` живе в `ManifoldGeometricOptimizer` (рядок 144).
- **[DIS-C9] (MEDIUM)** Умова сертифіката: дисертація (Algorithm 6.3 крок Certify, Def 6.4, рядки 1034/1056) — `convergence = (λ₁·K_used > log(n))`; код `certify():463–467` — `λ₁·passes ≥ log(1/tolerance)` з фіксованим tolerance=1e-6 (поріг ≥13.82, від n НЕ залежить). Різні умови → текст описує не те, що сертифікує код.
- **[DIS-C10] (MEDIUM, межа довіри)** 12.65 мкс STM32 — **еталонна константа, не живий вимір**: `docs/papers/PAPER_26_AMPLITUDE_MANIFOLD_GEOMETRY.md:270` прямо визнає «STM32 timing (12.65 μs) is a reference value, not a live measurement». У firmware число фігурує лише як поріг (`test_amplitude_fpu.c:56 MAX_TIME_US 12.65`). До того ж дисертація каже «Complete AQUA inference pipeline in 12.65 μs» (рядок 726), а тест міряє одне обчислення амплітуди `compute_amplitude_f64(0.25, 10)` — не пайплайн. На столі не відтворюється (немає заліза) → НЕПЕРЕВІРЮВАНО емпірично.
- **[DIS-C11] (LOW)** Лічильники рядків застаріли: текст «amplitude_manifold.py — 829 lines» (факт 858), «manifold_geometric_optimizer.py — 669 lines» (факт 656). Дрібний дрейф версій.
- **[DIS-C12] (INFO)** Firmware `firmware/stm32h743/` існує (41 файл, bare-metal C ✓), але змістовно це «Military Modules»/PUF-безпека + тести амплітуди; «AQUA inference pipeline» як такого там немає.

### Підтверджено ✅

- API `ManifoldGeometricOptimizer` у §6.5 (рядки 1061–1067): усі 6 методів існують — embed(144), solve(323), certify(422), difficulty_report(490), curvature_adaptive_threshold(239), predict_optimal_passes(278) ✓.
- 5-шаровий import-ланцюг ✓: L1 `core/utils/grover_math` ← L2 `grover_attention` (GroverProjectionLayer:149); L4 `amplitude_manifold` (без core-залежностей); L5 `manifold_geometric_optimizer` ← L4; солвери `qap_solver`/`max_clique_solver` ← L5; L3 firmware — автономний C.
- `qap_solver.py::build_qap_qubo` існує, O(N⁴)-конструкція ✓; `max_clique_solver.py` генератори графів (random/complete/bipartite/turan/planted) ✓.

## Фаза 4 (дисертація) — Тести: 422 vs факт ✅ (2026-07-26)

Команда: канонічний `$py -m pytest` по 9 файлах Appendix E. Логи: `logs/audit_diss_phase4_422run.txt`, `logs/audit_diss_phase4_solverstack.txt`.

- **Кількість ✓**: collect-only точно збігається з Appendix E по кожному файлу: 61+46+38+43+36+28+72+48+50 = **422** ✓.
- **[DIS-C13] (HIGH)** «Zero regressions» СПРОСТОВАНО: факт **421 passed, 1 FAILED** — `test_qap_solver.py::TestQUBOConstruction::test_qubo_penalty_dominates` (рядок 74: `assert A >= 2·max_flow·max_dist·N` → 140 < 280). Провал = точно розбіжність DIS-C7: тест кодує очікування Appendix D (2×), код реалізує 1×. Отже й заявка «38/38 QAP» хибна: факт 37/38.
- **Час ✓ (з застереженням)**: 422 тести за 9.73 s pytest (wall 12.0 s) < 60 s ✓ — але на фактичному залізі 12 ядер/2.1 GHz/16 GB, не «2-core 2.4GHz 4GB» з тексту (LOW-D7).
- Інші заявлені сьюти: Max Clique 43/43 ✓, manifold 61/61 ✓, optimizer 46/46 ✓, qubo_solver 36/36 ✓, integration 28/28 ✓, industrial 72/72 ✓, tuner 48/48 ✓, calibration 50/50 ✓.

## Фаза 5 (дисертація) — Бенчмарки свіжо ✅ (2026-07-26)

Скрипт: `poc/audit_diss_phase5_bench.py` (інстанси Appendix D, seed=42), лог: `logs/audit_diss_phase5_bench.txt`. Залізо: 12 ядер/2.1 GHz/16 GB (не «2-core 2.4GHz 4GB» з тексту — LOW-D7).

- **QAP N=20 ✓ час**: `build_random_qap(20, seed=42)` → `solve_qap` за **2.805 s** < 5 s ✓; пермутація допустима ✓; cost=846773.8.
- **Max Clique N=100 ✓ час**: G(100,0.5,seed=42) за **0.002 s** < 10 s ✓; кліка валідна, розмір **9** (≥ 5 заявленого ✓, але < ω≈13).
- **[DIS-C14] (HIGH)** «with geometric convergence certificates» (Abstract, C6, §12.1): на ОБОХ флагманських бенчмарках сертифікат повертає **convergence_guaranteed=False** (passes=2, λ₁·passes ≪ 13.82). Система видає сертифікат-ОБ'ЄКТ, але не гарантію; формулювання тексту сугерує протилежне.
- **[DIS-C15] (MEDIUM)** Clique N=100: `improvement_over_greedy = 0` — весь результат дає greedy-ініціалізація, «manifold-guided search» не додає жодної вершини; difficulty=TRIVIAL для «10³⁰ subsets»-задачі. Фраза «solve N=100 instances» академічно некоректна: це approximation без гарантій (9 із ≈13), чесна власна цифра тексту «finds ≥ 5» (рядок 1406) тривіально слабка.
- Часові заявки «in seconds» — ПІДТВЕРДЖЕНО на сильнішому залізі; на «2-core 2.4GHz» не відтворювано (машини немає), але запас (2.8 s проти 5 s) правдоподібний.

## Фаза 6 (дисертація) — Матриця вердиктів ✅ (2026-07-26)

| Заявка | Доказ | Вердикт |
|---|---|---|
| O(1)-тотожність P=cos²(2εθ_N) | попередній аудит + Фаза 2 (grover_math ✓) | ПІДТВЕРДЖЕНО |
| Теорема 3.5: log₂(P_fail)=2+2log₂\|ε\|−N | mpmath dps=60, збіг до 0.01 (`logs/audit_diss_phase2_math.txt`) | ПІДТВЕРДЖЕНО (але код log_scalar_regime дефектний — DIS-C1) |
| θ-форми «equivalent for N≥4» (Z2) | відношення → π/4, не 1 | СПРОСТОВАНО (пропорційність, не еквівалентність) |
| «422 unit tests, zero regressions» (C8) | кількість 422 ✓; факт 421 passed / 1 FAILED | ЧАСТКОВО (zero regressions СПРОСТОВАНО, DIS-C13) |
| «QAP N=20 in < 5 s» (C5) | 2.805 s, feasible ✓ (12 ядер/2.1 GHz) | ПІДТВЕРДЖЕНО (застереження: інше залізо, це approximation без доказу оптимальності) |
| «Clique N=100 in < 10 s with certificates» (C6) | 0.002 s, кліка 9 (ω≈13), improvement_over_greedy=0, cert=False | ЧАСТКОВО (час ✓; «solve» і «certificates» оманливі — DIS-C14/C15) |
| «geometric certificates — not heuristic» (рядок 1127) | обидва флагмани: convergence_guaranteed=False; ядро пошуку — greedy + 1-opt/2-opt (евристики) | СПРОСТОВАНО в частині «not heuristic» |
| Substrate Independence (Th 9.1): мат. ізоморфність | детермінована функція IEEE 754 — тривіально істинна | ПІДТВЕРДЖЕНО (але малозмістовна як «теорема») |
| STM32 12.65 мкс емпірика (C7) | reference-константа, не вимір (PAPER_26:270); заліза немає | НЕПЕРЕВІРЮВАНО (DIS-C10) |
| Платформа «2-core 2.4GHz 4GB» (§1.5) | фактична машина 12 ядер/2.1 GHz/16 GB | НЕ ВІДТВОРЕНО (LOW-D7) |
| Теореми 6.2/6.5 (optimality/soundness) | proof sketch без строгого доведення; умова сертифіката в коді інша (DIS-C9) | НЕПЕРЕВІРЮВАНО як теореми (sketch-рівень) |
| Спадок спростованих заявок (50-digit, NIST PQC) | grep: відсутні в тексті | НЕ УСПАДКОВАНО ✓ (плюс тексту) |

## Фаза 7 (дисертація) — Узгодженість документації ✅ (2026-07-26)

- **[DIS-C16] (MEDIUM)** Репо-чернетка `docs/scientific-papers/drafts/SUBSTRATE_INDEPENDENT_DISSERATION_2026.md` (1651 рядок; одруківка в імені файлу «DISSERATION») містить ТІ САМІ дефекти, що й pasted-версія: артефакт «Wait -» у доведенні (рядок 344 = DIS-M1), «Amplification and Amplification» у Ref[2] (1379 = DIS-M7), μW/mW-розбіжність ×1000 (447 «< 200 μW» vs 1062 «< 200 mW» = DIS-M4). Дефекти мігрують між версіями — правити треба в обох.
- 12.65 мкс узгоджено вживається як reference у PAPER_26, EMPIRICAL_HAMMER, cli.py, sentinel — але лише PAPER_26:270 чесно маркує «not a live measurement»; дисертація цього застереження НЕ має.
- README.md майже не згадує QAP/Clique-стек — прямих суперечностей чисел немає; термінологічна проблема («30-digit precision» тощо) вже зафіксована попереднім аудитом.
- **Академічна термінологія (підсумок для захисту)**: система фактично є **approximation solver** (greedy + 1-opt/2-opt з геометричними порогами); слова «solve», «prove», «not heuristic», «mathematical proof of solution quality» без кваліфікаторів — найбільший ризик на захисті: опонент запустить той самий бенчмарк і побачить cert=False + кліку 9/13. Рекомендовані заміни: «solve»→«compute high-quality approximate solutions», «not heuristic»→«geometry-guided heuristic with a priori convergence bounds», Теорема 9.4 → Remark/Discussion.

---

## РЕМЕДІАЦІЯ ТЕКСТУ ДИСЕРТАЦІЇ (2026-07-26, після завершення аудиту)

**Задача Винахідника:** виправити всі знахідки аудиту в ТЕКСТІ дисертації (не в коді), включно з docstrings (comment-only) та перейменуванням файлу.

**Виконано (7 SearchReplace-партій по репо-чернетці + 2 docstring-правки + rename):**

1. **Файл перейменовано:** `SUBSTRATE_INDEPENDENT_DISSERATION_2026.md` → `SUBSTRATE_INDEPENDENT_DISSERTATION_2026.md` (P2 #10). Оновлено обидва DOCUMENT_REGISTRY (`docs/DOCUMENT_REGISTRY.md`, `docs-site/docs/общі/DOCUMENT_REGISTRY.md`). Історичні згадки старої назви в цьому worklog — залишені як знімок стану на момент аудиту (звіт анотовано приміткою про rename).
2. **HIGH:** DIS-C1 — Implementation note у Теоремі 3.5 (текстова атрибуція дефекту `log_scalar_regime.py`; код НЕ правлено — BLOCKED, рішення Винахідника); DIS-C13 — «421/422 passing» у 7 місцях; DIS-C14 — Remark 6.6 + кваліфікації в §7.3/§10.2/§10.3/§12.4.
3. **MED:** C2 (proportional π/4), C3 (Δ-пороги 0.5/5/50/500), C4 (pullback-кривизна в §4.5/Def 5.5/App A), C7 (QAP-штраф max(F)·max(D)·N у §7.2/App D + пояснення failing test), C8 (реальні API §5.6/§6.5), C9 (λ₁·K ≥ log(1/tol)), C10 (12.65 мкс = reference constant, 9 згадок), C15 (Clique N=100: 9-vertex, improvement=0, 0.002 s), C16 (репо-чернетка = основний об'єкт правок), M1 («Wait —» видалено, доведення 3.5 переписано з конвенцією N=qubits), M2 (ε_att vs ε нотатка §4.2), M7 (Ref[2] «…and Estimation», Ref[22] STMicroelectronics RM0433).
4. **LOW:** C5 (docstrings `manifold_geometric_optimizer.py:37,41,45,159` — N_eff множення, log₂(n+1), τ ділення з ·n; `amplitude_manifold.py:308–310` — pullback-опис), C6 (нотатка про два difficulty_index після Def 5.6), C11 (рядки 829→858, 669→656, 545→793, 551→555, 874→870, Σ→3,732+ у §4.5/§4.6/§5.6/§6.5/§12.3/App E), M3 (Four Regimes), M4 (μW→mW §4.4), M5 (N=50 <1 s), M6 (Corollary 3.2 переписано), M8 (Теорема 9.4 → Remark 9.4 + Justification, каталог 12.2), M9 (EXACT N≤53), LOW-D7 (платформа 12-core/2.1 GHz/16 GB у §1.5/§7.4/§9.1.1/§9.4/§10.5/§12.3).
5. **P0–P2 рекомендації звіту (§3):** усі 10 виконані (P0 #1 — текстова частина; вибір 1× vs 2× у коді/тесті — окреме рішення).

**Верифікація:** grep по чернетці — 0 збігів для `Wait|zero regressions|and Amplification|Childress|N_eff = n / |Δ < 0.1|five regimes|3,468|Theorem 9.4|log(n))|2-core|829 lines`; усі 9 згадок 12.65 мкс мають кваліфікатор «reference». Розмір чернетки: 1652→1658 рядків.

**Залишкові BLOCKED-дефекти (код, поза межами задачі):** (а) нахил −N/2 у `log_scalar_regime.py::compute_p_fail_log2:552`; (б) розбіжність код(1×)/тест(2×) QAP-штрафу (`qap_solver.py:145` vs `test_qap_solver.py:74`). Обидва потребують повного 8-крокового Pipeline Protocol і дозволу Винахідника.



