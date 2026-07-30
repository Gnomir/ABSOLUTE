@echo off
setlocal EnableDelayedExpansion

echo ###########################################################
echo #            DOCKER CLEANUP AND RESTART SCRIPT            #
echo ###########################################################
echo.

echo 1. Stopping all running containers...
for /f "tokens=*" %%i in ('docker ps -q') do (
    docker stop %%i
)
echo    All containers stopped.
echo.

echo 2. Removing all stopped containers...
for /f "tokens=*" %%i in ('docker ps -aq') do (
    docker rm %%i
)
echo    All containers removed.
echo.

echo 3. Removing unused images...
for /f "tokens=*" %%i in ('docker images -q') do (
    docker rmi -f %%i
)
echo    Unused images removed.
echo.

echo 4. Removing unused volumes...
docker volume prune -f
echo    Unused volumes removed.
echo.

echo 5. Removing unused networks...
docker network prune -f
echo    Unused networks removed.
echo.

echo 6. Cleaning up system...
docker system prune -f --volumes
echo    System cleaned up.
echo.

echo 7. Checking for conflicting processes on ports 8080, 8000, 8001, and 8002...
echo    Looking for processes using port 8080...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8080') do (
    echo    Terminating process ID: %%a
    taskkill /f /pid %%a
)
echo.

echo    Looking for processes using port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000') do (
    echo    Terminating process ID: %%a
    taskkill /f /pid %%a
)
echo.

echo    Looking for processes using port 8001...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8001') do (
    echo    Terminating process ID: %%a
    taskkill /f /pid %%a
)
echo.

echo    Looking for processes using port 8002...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8002') do (
    echo    Terminating process ID: %%a
    taskkill /f /pid %%a
)
echo.

echo 8. Checking Docker status...
docker version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo    Docker is running.
) else (
    echo    Docker is not running. Attempting to start Docker Desktop...
    start "" "%PROGRAMFILES%\Docker\Docker\Docker Desktop.exe"
    echo    Waiting for Docker to start...
    timeout /t 15 /nobreak >nul
)
echo.

echo 9. Verifying cleanup - listing containers (should be empty)...
docker ps -a
echo.

echo 10. Verifying cleanup - listing images (should be minimal)...
docker images
echo.

echo ###########################################################
echo #                CLEANUP COMPLETED SUCCESSFULLY           #
echo ###########################################################
echo.
echo You can now rebuild and start your containers without port conflicts.
echo.
echo Press any key to exit...
pause >nul