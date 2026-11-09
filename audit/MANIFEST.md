# AUDIT MANIFEST — A.B.S.O.L.U.T.E. Platform

Версія: 1.0 | Дата підготовки: 2026-06-03 | Сесія підготовки: 138

Цей файл визначає десять груп аудиту, їх точні шляхи і обсяг перевірки.
Результати кожної групи зберігаються в `audit/findings/<group_id>.md`.

---

## Група A — Ядро-винаходи: A.B.S.O.L.U.T.E. O(1), holomisha Ψ, математичне ядро

**Мета:** перевірити, що формула `P = cos²(2εθ)` реалізована коректно і без numpy,
holomisha O(√N) використовує лише `linear_math_lib`, маршрутизація двигунів правильна.

| Артефакт | Шлях |
|----------|------|
| Формула O(1) (fallback) | `core/amplitude_engine.py` |
| Grover approximation | `core/grover_approx.py` |
| Math bridge float64↔Decimal | `core/math_bridge.py` |
| WASM bridge (JIT singleton) | `engines/wasm_bridge.py` |
| Rust native extension | `core/omega_core_native.pyd` + `core/native_extension/` |
| WASM binary | `core/omega_core.wasm` |
| Engine shared helpers | `api/routes/_engine_shared.py` |
| Poincaré disk routing | `core/poincare_engine_POC.py` (renamed 16.08.2026, was `poincare_engine.py`) + `core/poincare_disk_metric.py` (production) |
| Ricci / Riemann | `core/ricci_flow.py`, `core/riemann_sphere.py` |
| Adjoint state | `core/adjoint_state.py` |
| holomisha server | `holomisha/server/` (venv: `holomisha/.venv_new`) |
| linear_math_lib | `linear_math_lib/__init__.py`, `linear_math_lib/certainty_wrapper.py` |
| Digital Specnaz agents | `holomisha/server/digital_specnaz_agents.py` |
| Coalition orchestrator | `holomisha/server/coalition_orchestrator.py` (якщо існує) |
| Synergy bridge | `api/routes/synergy.py` |
| Synergy cert DB | `api/db/models.py` → `SynergyCertificate` |

**Ключові тести:**
- `tests/unit/test_wasm_bridge.py` (14)
- `tests/unit/test_engine_shared.py` (40)
- `tests/unit/test_grover_approx.py` (34)
- `tests/unit/test_adjoint_state.py` (20)
- `tests/unit/test_math_bridge.py` (38)
- `tests/unit/test_synergy_bridge.py` (57)
- `tests/unit/test_poincare_engine.py` (41)
- `holomisha/server/test_digital_specnaz.py` (47, потребує `.venv_new`)

---

## Група B — Прошивка + Flasher: AQPU ISA, STM32, Flasher CLI

**Мета:** перевірити цілісність прошивки, ISA v2.1, PUF, SPI Ring, Flasher CLI.

| Артефакт | Шлях |
|----------|------|
| STM32H743 прошивка | `PATENT/прошивка/stm32h743/` |
| AQPU SDK C99 header | `PATENT/прошивка/aqpu_sdk/` |
| Flasher CLI | `PATENT/Aqpu-flasher/flasher.py` |
| Flasher core | `PATENT/Aqpu-flasher/core/` |
| Flasher scripts | `PATENT/Aqpu-flasher/scripts/` |
| AQPU Kernel (Rust no_std) | `up-cli/aqpu_kernel/src/lib.rs` |
| AQPU Reference Design | `up-cli/src/aqpu_refdesign/` |
| FPGA RTL | `up-cli/src/aqpu_refdesign/fpga/` |
| SPI Ring | `up-cli/src/spi_ring/ring.py` |
| O.M.N.I. Compiler | `up-cli/src/omni_compiler/` |
| Chip profiles | `up-cli/chip_profiles/` |
| AQPU Simulator | `PATENT/Aqpu-flasher/aqpu_simulator.py` |
| Link-16 header | `core/link16/` або `api/routes/link16.py` |

**Ключові тести:**
- `PATENT/Aqpu-flasher/tests/` (629 flasher)
- `up-cli/tests/` (378 up-cli: test_omni_compiler, test_spi_ring, test_chip_profiler, test_aqpu_refdesign, test_aqpu_fpga, test_flash_engine, test_verifier, test_new_commands, test_spi_ring_certified, test_aqpu_arith)

---

## Група C — API-бекенд: FastAPI routes, middleware, DB, utils

**Мета:** перевірити повноту ендпоінтів, middleware stack, безпеку, DB-міграції.

| Артефакт | Шлях |
|----------|------|
| Gateway (app factory) | `api/gateway.py` |
| Industry routes | `api/routes/logistics.py`, `finance.py`, `defense.py`, `pharma.py`, `government.py` |
| Compute / optimize | `api/routes/compute.py`, `optimize.py`, `benchmark.py` |
| Auth | `api/routes/auth.py` |
| Developer portal backend | `api/routes/developer.py` (~2400 рядків) |
| Sovereign / Military | `api/routes/sovereign.py`, `military.py`, `defense_demo.py` |
| Pharma discovery | `api/routes/pharma_discovery.py`, `pharma_chem.py`, `pharma_sdf.py`, `pharma_library.py` |
| AI / Training | `api/routes/ai_training.py`, `ai_pipeline.py`, `ai_train.py` |
| Compliance / Marketplace | `api/routes/compliance.py`, `marketplace.py` |
| Coalition | `api/routes/coalition.py` |
| Synergy | `api/routes/synergy.py` |
| Link-16 | `api/routes/link16.py` |
| MCP (внутрішній) | `api/routes/` (якщо є) |
| Middleware | `api/middleware/jwt_auth.py`, `rate_limiter.py`, `license_checker.py`, `csrf_protection.py` |
| DB models | `api/db/models.py` |
| DB migrations | `alembic/versions/` |
| Utils | `api/utils/service_auth.py`, `license_v2.py`, `eu_ai_act.py` |
| Validators | `utils/validators.py` |

**Ключові тести (вибірка):**
- `tests/unit/test_auth_endpoints.py` (48)
- `tests/unit/test_industry_modules.py` (52)
- `tests/unit/test_compute_api.py` (26)
- `tests/unit/test_developer_*.py` (23 файли, ~500 тестів)
- `tests/unit/test_compliance.py` (45)

---

## Група D — AQOE SDK: паритет ~22 мовних SDK

**Мета:** перевірити, що кожен SDK має однаковий набір методів (`compute`, `certify`, `health`, `version`),
однаковий формат відповіді, однаковий README-шаблон.

| SDK | Шлях | Мова |
|-----|------|------|
| Python (головний) | `aqoe-sdk/` | Python |
| TypeScript | `aqoe-sdk-ts/` | TypeScript/JS |
| Rust | `aqoe-sdk-rs/` | Rust |
| C | `aqoe-sdk-c/` | C99 |
| C++ | `aqoe-sdk-cpp/` | C++17 |
| PowerShell | `aqoe-sdk-ps/` | PowerShell |
| Bash | `aqoe-sdk-bash/` | Bash |
| Lua | `aqoe-sdk-lua/` | Lua 5.4 |
| R | `aqoe-sdk-r/` | R |
| Go | `aqoe-sdk-go/` | Go 1.21 |
| Java | `aqoe-sdk-java/` | Java 17 |
| Julia | `aqoe-sdk-julia/` | Julia 1.9 |
| .NET / C# | `aqoe-sdk-dotnet/` | C# .NET 8 |
| Ruby | `aqoe-sdk-ruby/` | Ruby 3.2 |
| Swift | `aqoe-sdk-swift/` | Swift 5.9 |
| Kotlin | `aqoe-sdk-kotlin/` | Kotlin/JVM |
| Scala | `aqoe-sdk-scala/` | Scala 3 |
| PHP | `aqoe-sdk-php/` | PHP 8.2 |
| Dart | `aqoe-sdk-dart/` | Dart 3 |
| OpenAPI 3.1 spec | `aqoe-openapi/` | YAML/JSON |
| Postman Collection | `aqoe-postman/` | JSON |
| Old Python SDK | `sdk-python/` | Python (legacy) |
| Old JS SDK | `sdk-js/` | JavaScript (legacy) |

**Ключові тести:** кожен SDK має власну папку `tests/` (~20–32 тести кожен)

---

## Група E — Lab-інтеграції: хемоінформатика та наукові платформи

**Мета:** перевірити, що кожен адаптер має `run_aqoe_*.py` pipeline, тести, README-розділ в LAB_INTEGRATION_GUIDE.md.

| Адаптер | Шлях | Платформа |
|---------|------|-----------|
| KNIME | `aqoe-knime/` | KNIME Analytics Platform |
| Schrödinger / Maestro | `aqoe-schrodinger/` | Maestro + FEP+ |
| LiveDesign | `aqoe-livedesign/` | Schrödinger LiveDesign |
| Spotfire | `aqoe-spotfire/` | TIBCO Spotfire |
| ChemDraw + Dotmatics | `aqoe-chemdraw/`, `aqoe-dotmatics/` | PerkinElmer / Dotmatics |
| StarDrop | `aqoe-stardrop/` | Optibrium StarDrop |
| Genedata | `aqoe-genedata/` | Genedata Screener |
| OpenBabel | `aqoe-openbabel/` | Open Babel |
| CDD Vault | `aqoe-cdd/` | Collaborative Drug Discovery |
| Scilligence ELN | `aqoe-scilligence/` | Scilligence ELN |
| Cresset Flare | `aqoe-flare/` | Cresset Flare |
| Excel Add-in | `aqoe-excel/` | Microsoft Excel |
| Pipeline Pilot | `aqoe-pp/` | BIOVIA Pipeline Pilot |
| Nextflow | `aqoe-nextflow/` | Nextflow / Snakemake |
| SDF API | `api/routes/pharma_sdf.py` | Generic SDF |
| Pharma Library | `api/routes/pharma_library.py` | Personal Compound Library |

**Перевірка LAB_INTEGRATION_GUIDE.md:** `docs/LAB_INTEGRATION_GUIDE.md` — кожна платформа має розділ з 9 обов'язковими елементами.

---

## Група F — Web-платформа / Developer Portal

**Мета:** перевірити, що всі ~30 dashboard-сторінок рендеряться, Developer Portal має 19 вкладок,
pure helpers протестовані, API-виклики правильно маршрутизовані.

| Артефакт | Шлях |
|----------|------|
| Developer Portal | `web-platform/app/(dashboard)/developer/page.tsx` |
| Dashboard layout | `web-platform/app/(dashboard)/layout.tsx` |
| Dashboard pages | `web-platform/app/(dashboard)/*/` (~30 сторінок) |
| Web components | `web-platform/components/` |
| Hooks | `web-platform/hooks/` |
| API client lib | `web-platform/lib/` |
| Jest tests (developer) | `web-platform/tests/unit/developer/` (16 файлів) |
| Next.js config | `web-platform/next.config.*` |

**Ключові тести:**
- `web-platform/tests/unit/developer/` — sandbox(22), docs(25), billing(25), console(22), settings(22), playground(27), team(22), status(23), logs(27), rate_limits(22), changelog(22), partner(23), notifications(24), analytics(25), usage_marketplace(31), tabs(31)
- Всього: ~430 Jest тестів у developer папці

---

## Група G — CLI: up-cli, aqoe-cli, Flasher CLI

**Мета:** перевірити наявність і коректність усіх команд, help-текстів, exit codes.

| Артефакт | Шлях |
|----------|------|
| up-cli entry | `up-cli/src/up.py` |
| up-cli subcommands | `up-cli/src/` (compile, flash, verify, ring, refdesign, …) |
| up-cli chip profiles | `up-cli/chip_profiles/` (stm32h743.json, nrf52840.json, rp2040.json, …) |
| aqoe-cli entry | `aqoe-cli/aqoe_cli/` |
| aqoe-cli commands | `aqoe-cli/aqoe_cli/commands/` |
| Flasher CLI | `PATENT/Aqpu-flasher/flasher.py` |
| PATENT aqoe-cli | `PATENT/aqoe-cli/` |

**Ключові тести:**
- `up-cli/tests/` (378 pytest)
- `aqoe-cli/tests/` (29 pytest)
- `PATENT/Aqpu-flasher/tests/` (629 pytest)

---

## Група H — MCP Server v2

**Мета:** перевірити реєстрацію усіх tools, схеми вводу/виводу, публічний/приватний доступ.

| Артефакт | Шлях |
|----------|------|
| MCP server main | `mcp_server/server.py` |
| API helper | `mcp_server/_api.py` |
| PubChem integration | `mcp_server/_pubchem.py` |
| Schema probes | `mcp_server/_probe_schemas.py` |
| Tests | `mcp_server/tests/` |
| Desktop config | `mcp_server/claude_desktop_config.json` |

**Ключові тести:** `mcp_server/tests/` (49 pytest)

---

## Група I — Документація + Патентні матеріали

**Мета:** перевірити цілісність патентного HTML, актуальність docs/, відповідність CLAUDE.md реальному стану.

| Артефакт | Шлях |
|----------|------|
| Патент HTML | `PATENT/PATENT_UKRPATENT_AQPU.html` |
| Patent docs | `PATENT/Docs/` |
| Patent PDF | `PATENT/PDF/` |
| Architecture Issues | `PATENT/ARCHITECTURE_ISSUES.md` |
| Brave1 docs | `PATENT/BRAVE1_*.md` |
| Platform Manifesto | `docs/PLATFORM_MANIFESTO.md` |
| Master TZ Roadmap | `docs/MASTER_TZ_ROADMAP.md` |
| LAB Integration Guide | `docs/LAB_INTEGRATION_GUIDE.md` |
| Sessions Archive | `docs/SESSIONS_ARCHIVE.md` |
| CLAUDE.md | `CLAUDE.md` |
| Environment | `docs/ENVIRONMENT.md` |
| Auth Limitations | `docs/AUTH_LIMITATIONS.md` |
| Testing | `docs/TESTING.md` |
| Roadmap Phases | `docs/ROADMAP_PHASES.md` |
| Architecture | `docs/ARCHITECTURE.md` |

---

## Група J — Наскрізне: auth, безпека, тести, персистентність

**Мета:** перевірити, що test suite запускається чисто, безпека (JWT/CSRF/rate limit)
не регресувала, DB-міграції повні, Docker build проходить.

| Артефакт | Шлях |
|----------|------|
| Verified test suite | `tests/unit/` (~35 файлів, 6672 тести) |
| Performance tests | `tests/performance/` |
| Audit tests | `tests/audit/` (CA-001..005, очікувано падають) |
| Integration tests | `tests/integration/` |
| Security tests | `tests/security/` |
| JWT middleware | `api/middleware/jwt_auth.py` |
| Rate limiter | `api/middleware/rate_limiter.py` |
| CSRF protection | `api/middleware/csrf_protection.py` |
| License checker | `api/middleware/license_checker.py` |
| DB models | `api/db/models.py` |
| DB migrations | `alembic/versions/` |
| Dockerfile | `Dockerfile`, `Dockerfile.prod` |
| Docker Compose | `docker-compose.yml`, `docker-compose.prod.yml` |
| CI/CD | `.github/workflows/` |
| Scripts | `scripts/rotate_secrets.py`, `scripts/check_production_ready.py` |
| Monitoring | `monitoring/alert_rules.yml`, `monitoring/prometheus.yml` |
