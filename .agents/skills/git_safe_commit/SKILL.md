---
name: git_safe_commit
description: >
  Безпечний git workflow для A.B.S.O.L.U.T.E. Показує статус, diff,
  пропонує конкретні файли для commit. НІКОЛИ не виконує git add -A
  або git push без явного дозволу Винахідника. Використовуй коли
  Винахідник дав дозвіл на commit після успішного CHECKPOINT.
---

# Skill: git_safe_commit

## ПРАВИЛО 1 (AGENT.MD) — Git Протокол

**Заборонено:**
- `git add -A` — може потрапити `.env`, credentials
- `git add .` — те саме
- `git push` без явного дозволу Винахідника
- Commit без зелених тестів

## Порядок дій

### 1. Перевірити статус
```powershell
git status
git diff --stat
```

### 2. Вибрати конкретні файли
```powershell
# Переглянути зміни конкретного файлу:
git diff <файл>

# Додавати ТІЛЬКИ конкретні файли:
git add core/aqua_longcontext.py
git add core/paged_grover_cache.py
git add tests/unit/test_aqua_longcontext.py
# і т.д. — по одному, усвідомлено
```

### 3. Перевірити що додаємо
```powershell
git diff --cached --stat
```

### 4. Commit
```powershell
# Формат повідомлення:
git commit -m "Session <N>: <тема> — <N> tests passed"

# Приклад:
git commit -m "Session 204: AQUA Doctrine fixes + 4 new modules — 50 tests passed"
```

### 5. Push — ТІЛЬКИ з явного дозволу
```powershell
# Тільки після "git push можна" від Винахідника:
git push origin <branch>
```

## Файли які НІКОЛИ не йдуть у commit

```
.env
*.pem, *.key
backups/
logs/
__pycache__/
*.pyc
omega_core_native.pyd  (бінарник)
20.06A.B.S.O.L.U.T.E.zip
```

## Перевірка .gitignore перед commit

```powershell
git check-ignore -v .env
git check-ignore -v *.pem
```

## Що робити якщо випадково додали зайве

```powershell
git reset HEAD <файл>  # прибрати з staged
git checkout -- <файл>  # скасувати зміни у файлі
```
