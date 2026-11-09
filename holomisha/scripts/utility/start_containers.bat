@echo off
set "HM_ROOT=%~dp0..\.."
cd /d "%HM_ROOT%"

echo Building and starting RealityForge Docker containers...
echo.
echo This will start:
echo - Quantum Engine on port 8000
echo - Security Manager on port 8001
echo - Agent Coordinator on port 8002
echo.
echo Make sure Docker Desktop is running before continuing!
echo.

:: Check if Docker is running
docker version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Docker is not running. Please start Docker Desktop first.
    pause
    exit /b 1
)

pause

echo Checking for port conflicts...
:: Check if ports 8000, 8001, 8002 are in use
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000') do (
    echo WARNING: Port 8000 is in use by process ID %%a
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8001') do (
    echo WARNING: Port 8001 is in use by process ID %%a
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8002') do (
    echo WARNING: Port 8002 is in use by process ID %%a
)

echo.
echo Starting containers with docker-compose...
docker-compose up --build

echo.
echo To stop the containers, press Ctrl+C
echo.
pause