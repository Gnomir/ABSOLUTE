@echo off
setlocal EnableDelayedExpansion

echo ###########################################################
echo #            REBUILD DOCKER CONTAINERS SCRIPT             #
echo ###########################################################
echo.

echo 1. Stopping all running containers...
for /f "tokens=*" %%i in ('docker ps -q') do (
    docker stop %%i
)
echo    All containers stopped.
echo.

echo 2. Removing all containers...
for /f "tokens=*" %%i in ('docker ps -aq') do (
    docker rm %%i
)
echo    All containers removed.
echo.

echo 3. Removing old images to force rebuild...
for /f "tokens=*" %%i in ('docker images -q') do (
    docker rmi -f %%i
)
echo    Old images removed.
echo.

echo 4. Building new images with updated requirements...
docker-compose build --no-cache
if %ERRORLEVEL% EQU 0 (
    echo    Images built successfully.
) else (
    echo    Error building images.
    goto :error_exit
)
echo.

echo 5. Starting containers with fresh build...
docker-compose up -d
if %ERRORLEVEL% EQU 0 (
    echo    Containers started successfully.
) else (
    echo    Error starting containers.
    goto :error_exit
)
echo.

echo 6. Waiting for containers to initialize...
timeout /t 30 /nobreak >nul

echo 7. Checking container status...
docker-compose ps

echo.
echo ###########################################################
echo #                REBUILD COMPLETED SUCCESSFULLY           #
echo ###########################################################
echo.
echo Your containers have been rebuilt with updated dependencies.
echo Check the logs with: docker-compose logs quantum-engine
echo.
pause
exit /b 0

:error_exit
echo.
echo ###########################################################
echo #                    REBUILD FAILED                       #
echo ###########################################################
echo.
pause
exit /b 1