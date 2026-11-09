@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%"

echo Starting RealityForge Linear Mathematics Server...
echo This server provides Linear Mathematics operations without complex dependencies.
echo.
echo Access the dashboard at: http://localhost:8001
echo.
echo Features:
echo - Linear Mathematics O(^√N) operations
echo - Deterministic verification
echo - Cubit measurement
echo - No quantum libraries required
echo.
echo Press Ctrl+C to stop the server
echo.

python linear_math_server.py
pause