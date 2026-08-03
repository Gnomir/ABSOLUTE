#!/usr/bin/env bash
# Підготовка пісочниці асистента — ОДНА команда на початку кожної сесії.
# Пісочниця тимчасова: інструменти зникають між сесіями, цей скрипт
# повертає їх за ~30 секунд. torch сюди не ставиться (мережа блокує
# CPU-джерело, PyPI-версія завелика) — torch-задачі йдуть у Colab.
set -e
pip install -q --break-system-packages pytest pyflakes psutil autoflake
echo "OK: pytest, pyflakes, psutil, autoflake встановлено"
echo "Швидка перевірка ядра:"
cd "$(dirname "$0")/.."
python3 -m pytest tests/unit/test_amt_maekawa.py -q --no-header | tail -1
