# ДОВІДНИК АГЕНТА — A.B.S.O.L.U.T.E.

> **⚠️ УВАГА: Цей файл ОБОВ'ЯЗКОВИЙ для читання кожним агентом.**
> **⚠️ ПОЧИНАЙТЕ З ЦЬОГО ФАЙЛУ ПЕРЕД БУДЬ-ЯКОЮ РОБОТОЮ.**

---

## ШВИДКИЙ СТАРТ

1. **Прочитайте** `.agents/skills/README.md` — повна "Біблія агента"
2. **Прочитайте** `CLAUDE.md` — поточний стан проєкту
3. **Прочитайте** `AGENTS.md` (корінь) — **Universal Agent Rules** (4 принципи, робочий цикл, заборони, критерій завершення)
4. **Прочитайте** `AGENT.MD` — 12 залізних правил
5. **Перевірте** `docs/ISSUES_JOURNAL.md` — відкриті проблеми

---

## ГОЛОВНІ ПРАВИЛА (стисло)

> **Universal Agent Rules** (корінь `AGENTS.md`): 4 принципи, робочий цикл, заборони, критерій завершення — обов'язкові для всіх агентів.

| # | Правило | Суть |
|---|---------|------|
| 1 | GIT — ЩОСЕСІЇ | Тести → зелені → commit |
| 2 | SDK ПАРИТЕТ | Новий метод → всі 19 SDK |
| 3 | ЗАРЕЄСТРОВАНО = ПРОТЕСТОВАНО | Кожна одиниця має мати тест |
| 4 | FALLBACK МАТЕМАТИКА | Тільки правильна формула |
| 5 | POC ≠ PRODUCTION | POC → видалити або в poc/ |
| 6 | EXIT CODES | Завжди `int` exit code |
| 7 | IN-MEMORY → TODO | `# TODO Phase B: migrate to PostgreSQL` |
| 8 | ДОКУМЕНТАЦІЯ | Конкретні числа, не stub |
| 9 | ТЕСТИ | `tests/unit/` для pytest |
| 10 | ЧЕКЛІСТ | Тести → CLAUDE.md → ISSUES_JOURNAL |
| 11 | 8-КРОК PIPELINE | Ідея → Математика → Код → Тести → Експерименти → Аудит → Документація → Публікація |
| 12 | 8-ФАЗНИЙ АУДИТ | Source Code → Architecture → Execution Paths → Tests → Benchmarks → Claims → Docs → Conclusions |

---

## НАВИЧКИ (Skills)

Дивіться повний список у `.agents/skills/README.md`

**Ключові навички:**
- `run_tests` — запуск тестів
- `git_safe_commit` — безпечний git
- `aqua_math_guard` — захист математики
- `session_checkpoint` — чекліст сесії

---

## КОМАНДИ

```powershell
# Тести:
$env:PYTHONIOENCODING = "utf-8"
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
& $py -m pytest tests/unit/test_<назва>.py -v --tb=short

# Git:
git add <конкретний файл>
git commit -m "Session <N>: <тема>"
```

---

> **⚠️ ПОВНА ДОКУМЕНТАЦІЯ: `.agents/skills/README.md`**
> **⚠️ ЧИТАЙТЕ ЙОГО ПЕРЕД КОЖНОЮ СЕСІЄЮ.**
