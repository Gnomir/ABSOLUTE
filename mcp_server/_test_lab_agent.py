"""Live integration test for LabAssistantAgent — all 3 modes."""
import httpx
import json
import time

BASE = "http://localhost:8000/api/v1"
# Origin header required until server restarts with updated CSRF exempt list
HEADERS = {"Origin": "http://localhost:3000", "Content-Type": "application/json"}
SEP = "─" * 60


def pp(label, data):
    print(f"\n{SEP}")
    print(f"  {label}")
    print(SEP)
    if isinstance(data, dict):
        for k, v in data.items():
            val = str(v)
            if len(val) > 120:
                val = val[:117] + "..."
            print(f"  {k}: {val}")
    else:
        print(f"  {str(data)[:300]}")


# ═══════════════════════════════════════════════════════
# ТЕСТ 1: MANUAL mode — professional
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 1 — MANUAL / PROFESSIONAL")
print("═" * 60)

r = httpx.post(f"{BASE}/lab/session/start",
    headers=HEADERS, json={"mode": "manual", "user_level": "professional"})
s1 = r.json()
sid1 = s1["session_id"]
pp("Session created", {
    "session_id": sid1,
    "mode": s1["mode"],
    "user_level": s1["user_level"],
    "greeting": s1.get("greeting") or "(none — professional mode)",
    "instructions": s1["instructions"],
    "status": s1["status"],
})

# Ask a direct question
r = httpx.post(f"{BASE}/lab/session/{sid1}/ask",
    headers=HEADERS, json={"message": "Що таке cos²(2εθ) в контексті AQOE?"})
a1 = r.json()
pp("Response to technical question", {
    "response": a1.get("response", a1.get("message", "?")),
    "mode": a1.get("mode", "?"),
    "turn": a1.get("turn", "?"),
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 2: SEMI_AUTO mode — помилка qubits + auto-виправлення
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 2 — SEMI_AUTO / помилка qubits → auto-виправлення")
print("═" * 60)

r = httpx.post(f"{BASE}/lab/session/start",
    headers=HEADERS, json={"mode": "semi_auto", "user_level": "professional"})
s2 = r.json()
sid2 = s2["session_id"]
print(f"  session_id: {sid2}")

# Навмисно вводимо неправильне значення qubits
r = httpx.post(f"{BASE}/lab/session/{sid2}/ask",
    headers=HEADERS, json={"message": "Запусти розрахунок з qubits=999999999 для Ibuprofen"})
a2 = r.json()
pp("Semi-auto detects qubits error", {
    "response": a2.get("response", a2.get("message", "?")),
    "error_detected": a2.get("error_detected", "?"),
    "correction": a2.get("correction", "(see response)"),
    "turn": a2.get("turn", "?"),
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 3: SEMI_AUTO — typo виправлення
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 3 — SEMI_AUTO / typo molecule name")
print("═" * 60)

r = httpx.post(f"{BASE}/lab/session/{sid2}/ask",
    headers=HEADERS, json={"message": "Розрахуй молекулярну масу для ibuprofin"})
a3 = r.json()
pp("Semi-auto corrects typo", {
    "response": a3.get("response", a3.get("message", "?")),
    "error_detected": a3.get("error_detected", "?"),
    "turn": a3.get("turn", "?"),
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 4: AUTO mode — повний pipeline від NL goal
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 4 — AUTO / повний pipeline: Aspirin drug candidate")
print("═" * 60)

r = httpx.post(f"{BASE}/lab/auto/run",
    headers=HEADERS, json={"goal": "Оціни Aspirin як drug candidate", "user_level": "professional"},
    timeout=30.0)
a4 = r.json()
pp("Auto pipeline result", {
    "goal": a4.get("goal", "?"),
    "status": a4.get("status", "?"),
    "steps_completed": a4.get("steps_completed", "?"),
    "certificate_id": str(a4.get("certificate_id", "?"))[:40],
    "report_preview": str(a4.get("report", "?"))[:200],
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 5: BEGINNER mode — greeting + plain language
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 5 — BEGINNER / вітання + спрощена мова")
print("═" * 60)

r = httpx.post(f"{BASE}/lab/session/start",
    headers=HEADERS, json={"mode": "semi_auto", "user_level": "beginner"})
s5 = r.json()
sid5 = s5["session_id"]
pp("Beginner session start (has greeting)", {
    "session_id": sid5,
    "mode": s5["mode"],
    "user_level": s5["user_level"],
    "greeting_preview": str(s5.get("greeting", ""))[:200],
})

r = httpx.post(f"{BASE}/lab/session/{sid5}/ask",
    headers=HEADERS, json={"message": "Що таке Ibuprofen?"})
a5 = r.json()
pp("Beginner response", {
    "response": str(a5.get("response", a5.get("message", "?")))[:300],
    "turn": a5.get("turn", "?"),
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 6: Mode change mid-session
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 6 — Change mode mid-session (manual → auto)")
print("═" * 60)

r = httpx.put(f"{BASE}/lab/session/{sid1}/mode",
    headers=HEADERS, json={"mode": "auto"})
m6 = r.json()
pp("Mode changed", m6)

# ═══════════════════════════════════════════════════════
# ТЕСТ 7: GET session info
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 7 — GET session info + history")
print("═" * 60)

r = httpx.get(f"{BASE}/lab/session/{sid2}")
info = r.json()
pp("Session state", {
    "session_id": info.get("session_id", "?"),
    "mode": info.get("mode", "?"),
    "total_turns": info.get("total_turns", "?"),
    "error_count": info.get("error_count", "?"),
    "history_length": len(info.get("history", [])),
})

# ═══════════════════════════════════════════════════════
# ТЕСТ 8: Capabilities endpoint
# ═══════════════════════════════════════════════════════
print("\n\n" + "═" * 60)
print("  ТЕСТ 8 — GET /lab/capabilities")
print("═" * 60)

r = httpx.get(f"{BASE}/lab/capabilities")
cap = r.json()
pp("Capabilities", {
    "module": cap.get("module"),
    "version": cap.get("version"),
    "modes": list(cap.get("modes", {}).keys()),
    "tools": [t["name"] for t in cap.get("tools", [])],
    "llm_backend": cap.get("llm_backend"),
})

# ═══════════════════════════════════════════════════════
# CLEANUP
# ═══════════════════════════════════════════════════════
for sid in [sid1, sid2, sid5]:
    httpx.delete(f"{BASE}/lab/session/{sid}")

print("\n\n" + "═" * 60)
print("  ПІДСУМОК: всі 8 тестів виконано")
print("═" * 60)
print("  Sessions cleaned up.")
