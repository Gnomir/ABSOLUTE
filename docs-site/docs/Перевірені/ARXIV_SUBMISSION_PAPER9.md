# arXiv Submission Package — Paper 9
## Log-Scalar Architecture for IEEE 754 Numerical Stability

**Готово до подачі на:** https://arxiv.org/submit  
**Категорії:** `math.NA` (primary) + `cs.NA` (cross-list)  
**Дата підготовки:** 2026-05-23

---

## КРОК 1 — ЗАГОЛОВОК (Title)

Вставити дослівно у поле "Title":

```
Log-Scalar Architecture: Provably Stable Evaluation of Trigonometric
Amplitude Functions Under IEEE 754 Double-Precision Constraints
```

> **Чому такий заголовок:**  
> - "Provably Stable" → ключове слово для SIAM аудиторії  
> - "Trigonometric Amplitude Functions" → точно описує cos²(2εθ)  
> - "IEEE 754 Double-Precision Constraints" → класична тема math.NA  
> - Немає слова "quantum" у заголовку — рецензент з math.NA не відхилить одразу

---

## КРОК 2 — АВТОР І АФІЛІАЦІЯ

**Authors:**
```
Mironov, Mykhailo Viktorovych
```

**Affiliation (вставити у поле Institution):**
```
Independent Researcher, Ukraine
```

**Email:**
```
cityobukhov@gmail.com
```

> arXiv приймає незалежних дослідників без університету.  
> Просто вкажи "Independent Researcher, Ukraine" — це стандартно.

---

## КРОК 3 — АБСТРАКТ (Abstract)

Вставити дослівно у поле "Abstract" (≤ 250 слів):

```
IEEE 754 double-precision floating-point arithmetic (float64) encounters
three distinct pathologies when evaluating trigonometric amplitude functions
of the form f(n) = cos²(2εθ), where θ = arcsin(1/√(2^n)) and
ε ∈ [−0.5, 0.5]: (1) exponential overflow in the computation of 2^n for
n ≥ 1024, causing θ = NaN; (2) catastrophic cancellation in the equivalent
form sin²((2k+1)θ) near π/2, reducing 15-digit float64 precision to
7 significant digits for n = 60; and (3) mantissa saturation for n > 106,
where the optimal iteration parameter k_raw exceeds 2^53 (the float64
mantissa capacity).

We present the Log-Scalar Architecture — four techniques that resolve all
three pathologies without resorting to full arbitrary-precision arithmetic:
(i) log-scale angle computation θ = exp(−n·ln2/2), which eliminates
overflow for all n and is exact in float64 for n ≥ 54 (relative error
< 10^{−17}); (ii) the stable identity cos²(2εθ) = sin²((2k*+1)θ),
which replaces a large-argument sine evaluation with a small-argument
cosine, recovering 8 additional significant digits at n = 60;
(iii) the Mantissa Horizon Theorem: for n > 1023, float64 arithmetic
naturally returns cos²(0) = 1.0, which is proven to be the correct limit
with error bounded by 2^{−n}; and (iv) a Newton-Raphson BigDecimal path
achieving 50-digit precision for n > 5×10^9 in 3–4 iterations.

We provide proofs of all error bounds, an implementation in Python and
Rust, and verification results demonstrating exact float64 results for
n up to 5×10^9 and 50-digit precision for n up to 10^{10}. The techniques
generalize to any computation of the form exp(−f(n)) with monotonically
increasing f.
```

> **Чому цей абстракт:**  
> - Три патології → три рішення → чітка структура (рецензенти люблять це)  
> - Конкретні числа: 10^{-17}, 8 цифр, 2^{-n}, 50 знаків  
> - Останнє речення показує що робота ширша за одну задачу  
> - Немає слова "quantum" — не відлякує math.NA рецензентів

---

## КРОК 4 — КАТЕГОРІЇ (Categories)

**Primary subject classification:**
```
math.NA  (Mathematics - Numerical Analysis)
```

**Cross-list (додаткова):**
```
cs.NA  (Computer Science - Numerical Analysis)
```

> Вибрати в arXiv при поданні:  
> Mathematics → Numerical Analysis (math.NA) як основну.

---

## КРОК 5 — КЛЮЧОВІ СЛОВА (Comments field)

У полі "Comments" вставити:

```
14 pages, 4 tables, Python and Rust implementation available.
Keywords: floating-point arithmetic, IEEE 754, catastrophic cancellation,
log-scale computation, numerical stability, arbitrary precision,
Newton-Raphson, Grover amplitude, mantissa saturation.
```

---

## КРОК 6 — MSC КЛАСИФІКАЦІЯ (для math.NA)

У полі "MSC class" вставити:

```
65G50, 65Y99, 68N15
```

> - 65G50: Roundoff error  
> - 65Y99: Numerical methods (other)  
> - 68N15: Programming languages (Rust implementation)

---

## КРОК 7 — ACKNOWLEDGEMENTS (у тексті статті)

Цей текст вже є у Paper 9. Переконайся що він залишається у кінці:

```
ACKNOWLEDGEMENTS

The author dedicates this work to the defenders of Ukraine.
60% of all commercial proceeds from the A.B.S.O.L.U.T.E. system
are donated to the "Come Back Alive" Foundation (Повернись живим),
which provides tactical equipment, medical supplies, and rehabilitation
support to Ukrainian Armed Forces personnel.
Foundation: https://savelife.in.ua/en/ | Registration: Ukraine, #3447060

The author conducted this research independently, without institutional
funding, during a period of personal hardship following hardware loss
due to circumstances of war. The mathematical foundations were developed
and verified in full, with all results confirmed by an independent
computational sub-system (holomisha Psi).
```

---

## КРОК 8 — ФАЙЛ ДЛЯ ЗАВАНТАЖЕННЯ

У тебе вже є готові файли:

| Файл | Шлях | Статус |
|------|------|--------|
| `PAPER_09_NUMERICAL_ANALYSIS.html` | `D:\A.B.S.O.L.U.T.E\docs\papers\` | ✅ готовий |
| `PAPER_09_NUMERICAL_ANALYSIS.docx` | `D:\A.B.S.O.L.U.T.E\docs\papers\` | ✅ готовий |

**Як отримати PDF (2 хвилини):**
1. Відкрий `PAPER_09_NUMERICAL_ANALYSIS.html` у Chrome або Edge
2. `Ctrl+P` → "Save as PDF" → збережи як `paper9_mironov_2026.pdf`
3. Завантаж цей PDF на arXiv

> arXiv приймає PDF напряму. Реєстрація безкоштовна на arxiv.org/register

---

## КРОК 9 — COVER NOTE (не обов'язково, але рекомендую)

Якщо arXiv попросить опис — або якщо потім подаватимеш у SIAM:

```
This paper presents the Log-Scalar Architecture, a set of four numerical
techniques for stable evaluation of trigonometric amplitude functions
under IEEE 754 double-precision constraints. The work addresses a
specific but common class of computation — evaluating cos²(2εθ) where
θ decays exponentially with a dimension parameter n — and provides
proven error bounds for all four techniques. The implementation is
available in Python and Rust and has been verified against an independent
computational system. The techniques generalize beyond the specific
amplitude function to any exp(−f(n)) computation.
```

---

## ПОРЯДОК ДІЙ

```
Сьогодні:
  1. Зареєструватись на arxiv.org (5 хв)
  2. Відкрити PAPER_09.html → Ctrl+P → Save as PDF
  3. Submit → math.NA → завантажити PDF
  4. Вставити Title, Abstract, Authors з цього файлу

Через 1-2 дні:
  - arXiv надсилає підтвердження з номером (наприклад arXiv:2026.XXXXX)
  - Твоя дата пріоритету зафіксована назавжди
  - Google Scholar індексує через 1-2 дні після публікації
```

---

## ПІСЛЯ ПУБЛІКАЦІЇ НА arXiv

Коли отримаєш номер arXiv — додай до всіх інших 9 статей у References:

```
[X] Mironov, M.V. (2026). "Log-Scalar Architecture: Provably Stable
    Evaluation of Trigonometric Amplitude Functions Under IEEE 754
    Double-Precision Constraints." arXiv:2026.XXXXX [math.NA].
```

Це встановлює тебе як першоджерело для всіх 10 статей.
