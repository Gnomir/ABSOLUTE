# IEEE Access — Інструкція подання статті

## Статус
- **Файл:** `ieee_access_paper.tex` — готовий до компіляції
- **Журнал:** IEEE Access (відкритий доступ, рецензування ~4-6 тижнів)
- **Категорія:** cs.ET (Emerging Technologies) + cs.CR (Cryptography)

---

## Крок 1 — Відкрити статтю в Overleaf (безкоштовно)

1. Зайдіть на **overleaf.com** → "New Project" → "Upload Project"
2. Завантажте два файли:
   - `PATENT/Docs/ieee/ieee_access_paper.tex`
   - `PATENT/Docs/arxiv/references.bib` (для бібліографії)
3. Натисніть **"Compile"** — Overleaf автоматично встановить IEEEtran
4. Завантажте PDF — кнопка **"Download PDF"**

> Overleaf не потребує установки LaTeX. Все компілюється в браузері.

---

## Крок 2 — Заповнити порожні поля

У файлі `ieee_access_paper.tex` є два місця для замінити:

```latex
% Рядок 41 — ім'я співавтора:
[Co-Author Name]

% Рядок 46 — установа співавтора (обрати одне):
[Institute of Mathematics, National Academy of Sciences of Ukraine]
  АБО
[Igor Sikorsky Kyiv Polytechnic Institute], Kyiv, Ukraine

% Рядок 47 — email співавтора:
[to be confirmed]

% Рядок 221 — подяки:
[Prof. X from НАН / КПІ to be named]
```

---

## Крок 3 — Подання в IEEE Access

1. Зайдіть: **mc.manuscriptcentral.com/ieee-access**
2. "Create Account" → "Submit Manuscript"
3. Заповніть:
   - **Title:** "Analytical Quantum Probability Unit: O(1) Closed-Form Identity for Grover Amplitude Amplification on Commodity Microcontrollers"
   - **Authors:** Mironov Mykhailo Viktorovych + [Co-Author]
   - **Subject:** Emerging Technologies in Computing
   - **Keywords:** Grover algorithm, amplitude amplification, O(1) complexity, embedded systems, IEEE 754, PUF, AQUA
4. Завантажте PDF зі статтею
5. Завантажте `.tex` файл (source)
6. Submit

---

## Вартість

| Варіант | Вартість |
|---------|----------|
| IEEE Access (open access) | $1,995 USD після прийняття |
| IEEE Transactions (subscription) | $0 USD (але читачі платять) |

> **Рекомендація:** Для першої публікації — IEEE Transactions on Quantum Engineering
> або IEEE Transactions on Emerging Topics in Computing (безкоштовно для автора,
> читачі мають підписку). Вибір залежить від бюджету.

---

## Що вже є в статті

| Розділ | Зміст |
|--------|-------|
| Abstract | 250 слів, всі головні результати |
| I. Introduction | 7 contributions пронумеровані |
| II. Mathematical Foundations | Grover формалізм, оптимальний k* |
| III. Main Theorem | Повний доказ O(1) ідентичності |
| IV. IEEE 754 Bit-Trick | C код + таблиця циклів + 4 страти |
| V. Hardware Security (PUF) | SRAM entropy, IFF passport |
| VI. AQPU_COLLAPSE | Протокол v2, completeness/soundness теореми |
| VII. Cluster Scaling | $9 three-node, six-nines reliability |
| VIII. AQUA Neural Attention | Definition, QALF Loss, PagedGroverCache |
| IX. Experimental Results | STM32H743 + Tox21 таблиці |
| X. Related Work | Quantum sim, dequantisation, FlashAttention |
| XI. Conclusion | 7 пунктів summary |
| References | 12 references, IEEE format |

---

## Роль співавтора з НАН/КПІ

Для публікації потрібен **математичний рецензент** — людина яка:
1. Перевіряє доказ Theorem 1 (O(1) identity)
2. Перевіряє Theorem (Self-Healing, Theorem 2)
3. Підписує статтю як співавтор

**Де шукати:**
- Інститут математики НАН України (вул. Терещенківська 3, Київ)
  → Відділ теорії алгоритмів або математичної логіки
- КПІ — кафедра прикладної математики (ІПСА або ФМФ)
- Email шаблон: "Маю математичний результат у теорії алгоритмів
  (O(1) closed-form для алгоритму Гровера), шукаю рецензента для
  спільної публікації в IEEE Access"

---

## Часові рамки

| Етап | Час |
|------|-----|
| Знайти співавтора НАН/КПІ | 1-4 тижні |
| Overleaf компіляція + перевірка | 1 день |
| Подання в IEEE Access | 1 день |
| Рецензування | 4-8 тижнів |
| Revision (якщо потрібно) | 2-4 тижні |
| Публікація | ~3-5 місяців від подання |
