# API REFERENCE ДЛЯ SDK

**Версія:** 2.0
**Дата:** 1 липня 2026
**Мови:** Python, TypeScript, C, Rust, Go

---

## 1. DIALOGUE API

### 1.1 dialogue_message

**Опис:** Надсилає токени до dialogue agent.

**Ендпоінт:** `POST /dialogue/message`

**Параметри:**
```json
{
  "tokens": [1, 2, 3, 4, 5]  // List of token IDs
}
```

**Відповідь:**
```json
{
  "status": "success",
  "evicted_blocks": 0,
  "active_tokens": 100,
  "message": "Ingested 5 tokens"
}
```

**Приклади використання:**

**Python:**
```python
from aqoe import AqoeClient
client = AqoeClient(api_key="aqoe_live_...")
result = client.dialogue_message([1, 2, 3, 4, 5])
```

**TypeScript:**
```typescript
const client = new AqoeClient({apiKey: 'aqoe_live_...'});
const result = await client.dialogueMessage([1, 2, 3, 4, 5]);
```

**C:**
```c
aqoe_client_t *client = aqoe_client_new("aqoe_live_...");
int tokens[] = {1, 2, 3, 4, 5};
aqoe_result_t result = aqoe_dialogue_message(client, tokens, 5);
```

**Rust:**
```rust
let client = AqoeClient::new("aqoe_live_...")?;
let result = client.dialogue_message(&[1, 2, 3, 4, 5])?;
```

**Go:**
```go
client := aqoe.NewClient("aqoe_live_...")
result, err := client.DialogueMessage([]int{1, 2, 3, 4, 5})
```

---

### 1.2 dialogue_reply

**Опис:** Генерує відповідь від dialogue agent.

**Ендпоінт:** `POST /dialogue/reply`

**Параметри:**
```json
{
  "max_new_tokens": 50  // Максимальна кількість токенів (1-2048)
}
```

**Відповідь:**
```json
{
  "reply_tokens": [10, 20, 30],
  "status": "success"
}
```

**Приклади використання:**

**Python:**
```python
result = client.dialogue_reply(max_new_tokens=50)
```

**TypeScript:**
```typescript
const result = await client.dialogueReply(50);
```

**C:**
```c
aqoe_result_t result = aqoe_dialogue_reply(client, 50);
```

**Rust:**
```rust
let result = client.dialogue_reply(50)?;
```

**Go:**
```go
result, err := client.DialogueReply(50)
```

---

## 2. MILITARY API

### 2.1 IFF Verify

**Ендпоінт:** `POST /military/iff/verify`

**Параметри:**
```json
{
  "unit_id": "UNIT_001",
  "mission_id": "MISSION_001",
  "qubits": 1023,
  "auto_puf": true,
  "chip_uid": "AABBCCDDEEFF001122334455"
}
```

**Відповідь:**
```json
{
  "iff_id": "IFF_12345678",
  "unit_id": "UNIT_001",
  "certainty": 0.9999,
  "status": "FRIEND_VERIFIED",
  "air_gap": true
}
```

### 2.2 FHSS Generate

**Ендпоінт:** `POST /military/freq_hop/generate`

**Параметри:**
```json
{
  "puf_seed": "seed_string",
  "base_freq_mhz": 433.0,
  "bandwidth_mhz": 20.0,
  "n_hops": 100
}
```

**Відповідь:**
```json
{
  "total_hops": 100,
  "unique_freqs": 85,
  "min_freq": 433.0,
  "max_freq": 452.8,
  "coverage_pct": 99.0
}
```

### 2.3 BDA Assess

**Ендпоінт:** `POST /military/bda/assess`

**Параметри:**
```json
{
  "sectors": [
    {
      "sector_id": "S1",
      "infrastructure_loss": 0.3,
      "personnel_status": 0.7,
      "equipment_status": 0.5,
      "threat_level": 0.6
    }
  ]
}
```

**Відповідь:**
```json
{
  "total_threat": 0.6,
  "total_damage": 0.3,
  "assessment_time_ms": 0.21
}
```

---

## 3. ERROR CODES

| Код | Опис | Дія |
|-----|------|-----|
| 400 | Invalid request | Перевірити параметри |
| 401 | Unauthorized | Перевірити API key |
| 403 | Forbidden | Перевірити дозволи |
| 404 | Not found | Перевірити endpoint |
| 429 | Rate limited | Зачекати Retry-After |
| 500 | Server error | Повторити запит |

---

## 4. АУТЕНТИФІКАЦІЯ

### 4.1 API Key

```bash
# Встановити API key
export AQOE_API_KEY="aqoe_live_..."

# Або передати в SDK
client = AqoeClient(api_key="aqoe_live_...")
```

### 4.2 JWT Token

```bash
# Отримати токен
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "user", "password": "pass"}'
```

---

## 5. RATE LIMITING

| Рівень | Ліміт | Вікно |
|--------|-------|-------|
| Free | 100 запитів | 1 хвилина |
| Pro | 1000 запитів | 1 хвилина |
| Enterprise | Необмежено | — |

---

## 6. WEBHOOKS

### 6.1 Створення webhook

```bash
curl -X POST http://localhost:8000/developer/webhooks \
  -H "Content-Type: application/json" \
  -d '{"url": "https://your-server.com/webhook", "events": ["compute.complete"]}'
```

### 6.2 Події

| Подія | Опис |
|-------|------|
| `compute.complete` | Обчислення завершено |
| `job.failed` | Завдання не вдалося |
| `license.expiring` | Ліцензія закінчується |

---

**Документація API для SDK створена!**
