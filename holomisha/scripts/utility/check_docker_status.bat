@echo off
echo Checking Docker Status and Running Containers...
echo.

:: Check if Docker is running
docker version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✓ Docker is running
) else (
    echo ✗ Docker is not running. Please start Docker Desktop.
    pause
    exit /b 1
)

echo.
echo Checking Docker daemon status...
docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ✓ Docker daemon is accessible
) else (
    echo ✗ Docker daemon is not accessible
    pause
    exit /b 1
)

echo.
echo Currently running containers:
docker ps

echo.
echo All containers (running and stopped):
docker ps -a

echo.
echo Docker images:
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedAt}}"

echo.
echo Docker system usage:
docker system df

echo.
echo Docker networks:
docker network ls

echo.
echo To stop all running containers, run: docker stop $(docker ps -q)
echo.
pause