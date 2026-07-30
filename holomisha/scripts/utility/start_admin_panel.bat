@echo off
echo Starting Synergy Control Center Admin Panel...
echo.

REM Set environment variables
set PYTHONPATH=%~dp0;%PYTHONPATH%
set VIRTUAL_ENV=%~dp0.venv_new
set PATH=%VIRTUAL_ENV%\Scripts;%PATH%

REM Activate virtual environment
call "%VIRTUAL_ENV%\Scripts\activate.bat"

REM Start the admin panel server
echo Starting admin panel on http://localhost:8001/admin
python -c "from server.admin_panel import app; import uvicorn; uvicorn.run(app, host='0.0.0.0', port=8001, log_level='info')"