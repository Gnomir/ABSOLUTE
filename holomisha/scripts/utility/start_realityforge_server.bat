@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%\server"

:: Set environment variables needed for the server
set SECRET_KEY=dev-secret-key-change-in-production
set ENVIRONMENT=development
set DEBUG_MODE=true

echo Starting RealityForge Server with required environment variables...
echo.
echo Access the server at: http://127.0.0.1:8000
echo API Documentation: http://127.0.0.1:8000/docs
echo.
echo Press Ctrl+C to stop the server
echo.

python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
pause