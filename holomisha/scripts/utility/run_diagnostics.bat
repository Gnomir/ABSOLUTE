@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%"
echo Running RealityForge Server Diagnostics...
python server_diagnostics.py
if %errorlevel% neq 0 (
    echo Error running diagnostics
    echo Attempting to check Python availability...
    python --version
    if %errorlevel% neq 0 (
        echo Python is not available in PATH
    ) else (
        echo Python is available, checking packages...
        pip list | findstr fastapi
        pip list | findstr uvicorn
    )
)
pause