@echo off
set "HM_ROOT=%~dp0..\.."
echo RealityForge Development Workflow
echo ===============================
echo.
echo This script provides common development operations for the RealityForge ecosystem.
echo.

:menu
echo Options:
echo 1. Clean and rebuild everything
echo 2. Start services in development mode
echo 3. Check service status
echo 4. View service logs
echo 5. Run tests
echo 6. Stop all services
echo 7. Exit
echo.

set /p choice="Enter your choice (1-7): "

if "%choice%"=="1" goto clean_rebuild
if "%choice%"=="2" goto dev_mode
if "%choice%"=="3" goto status
if "%choice%"=="4" goto logs
if "%choice%"=="5" goto tests
if "%choice%"=="6" goto stop
if "%choice%"=="7" goto exit
goto menu

:clean_rebuild
call "%HM_ROOT%\scripts\utility\cleanup_and_restart_containers.bat"
goto menu

:dev_mode
echo Starting services in development mode...
cd /d "%HM_ROOT%"
docker-compose up --build
goto menu

:status
echo Checking service status...
docker-compose ps
goto menu

:logs
echo Viewing service logs...
cd /d "%HM_ROOT%"
set /p service="Enter service name (quantum-engine/security-manager/agent-coordinator) or press Enter for all: "
if "%service%"=="" (
    docker-compose logs -f
) else (
    docker-compose logs -f %service%
)
goto menu

:tests
echo Running tests...
cd /d "%HM_ROOT%"
docker-compose exec quantum-engine python -m pytest tests/ 2>nul || echo Running tests directly...
python -m pytest tests/ 2>nul || echo Tests not found or pytest not available
goto menu

:stop
call "%HM_ROOT%\scripts\utility\stop_services.bat"
goto menu

:exit
exit /b 0

:end
echo.
pause