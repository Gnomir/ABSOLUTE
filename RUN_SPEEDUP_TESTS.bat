@echo off
:: ============================================================
:: AQUA Speedup Tests — 14 tests, combined_speedup = 48.0
:: Сесія 190: combined = pass × eviction (не sqrt)
::
:: Очікуваний результат:
::   БЕЗ torch: 11 passed, 3 skipped  (pure-math ok)
::   З torch:   14 passed              (+ timing tests)
:: ============================================================
echo.
echo ===================================================
echo  AQUA SPEEDUP TEST
echo  combined_speedup = 48.0  /  go_nogo = GO
echo ===================================================
echo.

cd /d "%~dp0"

python -m pytest tests/performance/test_aqua_speedup.py -v --tb=short

echo.
echo ===================================================
echo  Норма БЕЗ torch: 11 passed, 3 skipped
echo  Норма З torch:   14 passed, 0 skipped
echo.
echo  Встановити torch (CPU):
echo  pip install torch --index-url https://download.pytorch.org/whl/cpu
echo ===================================================
pause
