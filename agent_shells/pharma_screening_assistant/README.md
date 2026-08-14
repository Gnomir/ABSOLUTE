# Pharma Screening Assistant (BYOK Agent Shell)

Для кого: дослідників/лабораторій, що хочуть LLM-копілота для віртуального
скринінгу сполук та ADMET-профілювання, зі своїм власним LLM-ключем — без
розкриття жодного пропрієтарного алгоритму A.B.S.O.L.U.T.E.

Що ви отримуєте: розмовний інтерфейс над двома публічними ендпоінтами
(`screen_compounds`, `predict_admet`), з доменним словником (QSAR/ADMET,
цитування Lipinski/Veber/Cheng-Prusoff/Redfern/Gleeson/...) вбудованим у
системний промпт — LLM не вгадує термінологію, а спирається на реальний
довідник (`shell/context/domain_knowledge.md`).

## Системні вимоги

| Компонент | Версія |
|---|---|
| Python | 3.11+ |
| LLM SDK (опційно, за провайдером) | `anthropic>=0.40` / `openai>=1.50` / `google-generativeai>=0.8` |
| Мережа | HTTPS до вашого LLM-провайдера + до `api.realityforge.io` (публічний API) |

## Файли

| Файл | Призначення |
|---|---|
| `shell/agent.py` | Сесія + tool-use цикл (provider-agnostic) |
| `shell/llm_providers/` | Адаптери: Anthropic, Gemini, OpenAI-сумісні (OpenAI/Qwen/Kimi) |
| `shell/context/` | Системні промпти + доменний словник (спеціалізація) |
| `shell/tools/` | HTTP-обгортки над публічним `/api/v1/pharma/*` (без імпорту core/api) |
| `shell/cli.py` | REPL-запуск (`pharma-assistant`) |

## Швидкий старт

```bash
cd agent_shells/pharma_screening_assistant
pip install -e ".[anthropic]"     # або [openai], [gemini], [all]

export ANTHROPIC_API_KEY="sk-ant-..."   # ВАШ власний ключ — залишається на вашій машині
pharma-assistant --provider anthropic --mode semi_auto --level professional
```

Очікуваний консольний вивід:
```
Pharma Screening Assistant ready (anthropic, mode=semi_auto). Ctrl-C to exit.

> Screen these 3 EGFR candidates: CCO, c1ccccc1, CC(=O)Oc1ccccc1C(=O)O
[assistant calls screen_compounds tool, returns ranked hits with IC50/QED/PAINS]
```

## Приклад вхідних даних (для `screen_compounds`)

```json
{"compounds": ["CC(=O)Oc1ccccc1C(=O)O", "CCO"], "target_protein": "EGFR", "top_hits": 10}
```

## Приклад вихідних даних (форма відповіді публічного API)

```json
{"hits": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O", "binding_energy": -8.42,
           "IC50_nM": 142.7, "pIC50": 6.85, "drug_potency_class": "POTENT",
           "QED": 0.68, "pains_alert": "NONE"}]}
```

## Провайдери (за замовчуванням)

| `--provider` | Змінна середовища ключа | Базовий model |
|---|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-5` |
| `openai` | `OPENAI_API_KEY` | `gpt-5` |
| `gemini` | `GOOGLE_API_KEY` / `GEMINI_API_KEY` | `gemini-2.5-pro` |
| `qwen` | `QWEN_API_KEY` | `qwen-max` (DashScope OpenAI-сумісний ендпоінт) |
| `kimi` | `KIMI_API_KEY` | `moonshot-v1-32k` (Moonshot OpenAI-сумісний ендпоінт) |

Будь-який інший OpenAI-сумісний провайдер (Groq, Together, локальний
vLLM/Ollama...) — передайте `--base-url` і `--model` явно.

## Troubleshooting

| Помилка | Причина | Рішення |
|---|---|---|
| `ValueError: No Anthropic API key found` | Не встановлено `ANTHROPIC_API_KEY` | `export ANTHROPIC_API_KEY=...` у своєму середовищі |
| `RuntimeError: /api/v1/pharma/screen-smiles failed: HTTP 429` | Перевищено sandbox rate-limit (без ключа) | Додайте `--license-key`, або зменшіть частоту запитів |
| `ModuleNotFoundError: No module named 'anthropic'` | Провайдер-SDK не встановлено | `pip install -e ".[anthropic]"` (або відповідний extras) |

## Продуктивність (емпірично, sandbox tier)

| N сполук | Час (мережевий round-trip) | Примітка |
|---|---|---|
| 10 | ~200-400ms | Один HTTP-виклик, publічний ендпоінт |
| 1 000 | ~1-2s | Той самий ендпоінт, серверна O(1)-обробка домінує над мережею |

(Продуктивність самого AQOE-обчислення документована в
`docs/ARCHITECTURE.md` — ця оболонка лише клієнт, не має власного
обчислювального шляху.)
