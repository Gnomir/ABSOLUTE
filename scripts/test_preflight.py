"""Перевірка умов перед повним юніт-прогоном (ISS-105).

21.11.2026 повний прогін (1:54) пройшов при вимкненому Docker: 221 з 407
падінь були ConnectionRefused до Postgres, і все довелося перезапускати.
Скрипт зупиняє прогін ДО старту, якщо немає Postgres/Redis, і друкує умови
виміру (П6), щоб вони потрапили у вивід разом із результатом.

    python scripts/test_preflight.py && python -m pytest tests/unit/ ...
    python scripts/test_preflight.py --allow-no-db   # свідомо без БД
"""
from __future__ import annotations

import socket
import subprocess
import sys

SERVICES = {"Postgres": ("127.0.0.1", 5432), "Redis": ("127.0.0.1", 6379)}
PLANS = {
    "381b4222-f694-41f0-9685-ff5bb260df2e": "Збалансована",
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "Висока продуктивність",
    "e9a42b02-d5df-448d-aa00-03f14749eb61": "Найкраща продуктивність",
}


def reachable(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def power_plan() -> str:
    try:
        # назва плану — в OEM-кодуванні консолі (cp866), тож text=True у UTF-8
        # падає; потрібен лише ASCII-GUID, решту байтів відкидаємо
        raw = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True,
                             timeout=5).stdout
        out = raw.decode("ascii", errors="ignore")
    except (OSError, subprocess.SubprocessError):
        return "невідомо (powercfg недоступний)"
    guid = next((t for t in out.split() if t.count("-") == 4), "")
    return PLANS.get(guid, f"інший ({guid or 'не прочитано'})")


def main(argv: list[str]) -> int:
    missing = [n for n, (h, p) in SERVICES.items() if not reachable(h, p)]
    plan = power_plan()
    print(f"умови: план живлення = {plan}; сервіси: "
          + ", ".join(f"{n} {'OK' if n not in missing else 'НЕДОСТУПНИЙ'}" for n in SERVICES))
    if plan == "Збалансована":
        print("увага: пороги продуктивності калібровані на «Найкращій продуктивності» — "
              "падіння test_speed/perf-тестів тут є умовою виміру (П6), не регресією")
    if missing and "--allow-no-db" not in argv:
        print(f"FAIL: {', '.join(missing)} недоступні — запустіть Docker "
              "(`docker compose up -d`) або явно передайте --allow-no-db")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
