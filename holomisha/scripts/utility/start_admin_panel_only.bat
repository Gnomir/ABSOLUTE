@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%"

echo Starting RealityForge Admin Panel only...
echo.

:: Check if Docker is running
docker version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Docker is not running. Please start Docker Desktop first.
    pause
    exit /b 1
)

:: Check if the admin panel port is in use
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8002') do (
    echo WARNING: Port 8002 is in use by process ID %%a
    set /p response="Do you want to kill this process? (y/n): "
    if /i "%%response%%"=="y" (
        taskkill /f /pid %%a
        if !ERRORLEVEL! EQU 0 (
            echo Process %%a terminated successfully.
        ) else (
            echo Failed to terminate process %%a.
        )
    )
)

echo.
echo Building and starting admin panel service only...
docker-compose up --build agent-coordinator

echo.
echo Admin panel is now running on http://localhost:8002
echo.
echo To stop the container, press Ctrl+C
echo.
pause