# A.B.S.O.L.U.T.E. — НАВІГАТОР ПРОЄКТУ
# Останнє оновлення: 2026-06-22

## СТРУКТУРА РОБОЧОГО ПРОСТОРУ

```
D:\A.B.S.O.L.U.T.E\
├── core/              # Ядро системи (Python модулі)
│   ├── aqoe_math/     # AQOE математичний стек
│   ├── omni_compiler/ # Омпілятор
│   ├── silicon_monolith/ # Кремнієвий моноліт
│   └── ...
├── tests/             # Усі unit/integration тести
│   ├── military/      # Бойові тести (862)
│   ├── performance/   # Продуктивність
│   └── ...
├── military/          # Military-Sovereign система (routes, gateway, security)
├── web-platform/      # Next.js веб-платформа (814 Jest тестів)
├── docs/              # Повна документація
│   ├── architecture/  # Архітектурні діаграми
│   ├── scientific-papers/ # Наукові публікації
│   └── ...
├── PATENT/            # Патентна документація + вебсайт (7 HTML)
├── aqoe-sdk*          # SDK для 20+ мов програмування
├── aqoe-*             # AQOE інтеграції (30+ інструментів)
├── WORKSPACE/          # Робочий простір агента
│   ├── scripts/       # Скрипти (test, git, session)
│   ├── tools/         # Утиліти
│   ├── notes/         # Нотатки
│   └── sessions/      # Логи сесій
└── config/            # Конфігурація
```

## ШВИДКІ КОМАНДИ

### Тести
  pytest tests/ -q --tb=line              # Повний suite
  pytest tests/military/tests/ -q         # Military (862)
  pytest tests/performance/ -q            # Performance
  pytest tests/ -k "aqoe" -q             # AQOE-фільтр

### Git
  git log --oneline -5                     # Останні коміти
  git status --short                      # Зміни

### Документація
  docs/INDEX.md                           # Індекс документації
  docs/ARCHITECTURE.md                    # Архітектура
  docs/ENVIRONMENT.md                     # Середовище
  docs/TESTING.md                         # Тестування
  docs/ISSUES_JOURNAL.md                  # Журнал проблем

## КЛЮЧОВІ МОДУЛІ

| Модуль | Шлях | Призначення |
|--------|------|-------------|
| core/ | core/ | Ядро: Гровер, AQOE, оптимізатори |
| military/ | military/ | Бойова система: IFF, C-UAS, FHSS, BDA |
| web-platform/ | web-platform/ | Next.js портал (814 Jest) |
| aqoe-sdk-ts/ | aqoe-sdk-ts/ | TypeScript SDK |
| aqoe-sdk-rs/ | aqoe-sdk-rs/ | Rust SDK |
| aqoe-sdk-py/ | sdk-python/ | Python SDK |
| aqoe-openapi/ | aqoe-openapi/ | OpenAPI специфікація |

## АКТИВНІ ФАЗИ (Фаза 3/4)

- EU AI Act Certified Pipeline
- Open AQOE Developer Platform (Phase C активна)
- Military-Sovereign endpoints (IFF, C-UAS, FHSS, BDA, ECM)

## ТЕСТ-МЕТРИКИ

  Unit:        7074 passed
  Aqua-LC:     50 passed
  Genomics:    65 passed
  Universal:   55 passed
  AQINN:       197 passed
  REB:         34 passed
  Synergy:     48 passed
  MCT:         50 passed
  Swarm:       52 passed
  Zero-HS:     27 passed
  Military:    862 passed
  Web-Plat:    814 passed
  MCP-v2:      95 passed
  (і ще 30+ міні-сайтів)
