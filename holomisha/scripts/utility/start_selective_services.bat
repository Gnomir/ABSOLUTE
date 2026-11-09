@echo off
set "HM_ROOT=%~dp0..\.."
echo Selective Service Starter for RealityForge Ecosystem
echo.

:menu
echo Choose services to start:
echo 1. Quantum Engine only (port 8000)
echo 2. Security Manager only (port 8001) 
echo 3. Agent Coordinator only (port 8002)
echo 4. Quantum Engine + Security Manager
echo 5. All services
echo 6. Exit
echo.

set /p choice="Enter your choice (1-6): "

if "%choice%"=="1" goto quantum
if "%choice%"=="2" goto security
if "%choice%"=="3" goto agent
if "%choice%"=="4" goto quantum_security
if "%choice%"=="5" goto all
if "%choice%"=="6" goto exit
goto menu

:quantum
cd /d "%HM_ROOT%"
echo Starting Quantum Engine only...
docker-compose up --build quantum-engine
goto end

:security
cd /d "%HM_ROOT%" 
echo Starting Security Manager only...
docker-compose up --build security-manager
goto end

:agent
cd /d "%HM_ROOT%"
echo Starting Agent Coordinator only...
docker-compose up --build agent-coordinator
goto end

:quantum_security
cd /d "%HM_ROOT%"
echo Starting Quantum Engine and Security Manager...
docker-compose up --build quantum-engine security-manager
goto end

:all
cd /d "%HM_ROOT%"
echo Starting all services...
docker-compose up --build
goto end

:exit
exit /b 0

:end
echo.
echo Operation completed.
echo.
pause