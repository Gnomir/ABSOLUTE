@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%"
echo Starting RealityForge server...
python -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --reload
pause