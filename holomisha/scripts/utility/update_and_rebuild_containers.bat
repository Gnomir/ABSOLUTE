@echo off
setlocal

echo ###########################################################
echo #      UPDATE REQUIREMENTS AND REBUILD CONTAINERS        #
echo ###########################################################
echo.

echo 1. Adding structlog to requirements if not present...
findstr /C:"structlog" requirements.txt >nul
if %ERRORLEVEL% NEQ 0 (
    echo structlog>=21.0.0 >> requirements.txt
    echo    Added structlog to requirements.txt
) else (
    echo    structlog already in requirements.txt
)
echo.

echo 2. Stopping existing containers...
docker-compose down
echo    Containers stopped.
echo.

echo 3. Removing existing images to force rebuild...
docker rmi -f holomisha-quantum-engine:latest 2>nul
docker rmi -f e_holomisha 2>nul
docker rmi -f holomisha_ 2>nul
echo    Old images removed (if any).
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

echo 6. Displaying container status...
docker-compose ps
echo.

echo 7. Waiting for containers to initialize...
timeout /t 20 /nobreak >nul

echo 8. Showing quantum engine logs to verify structlog import...
docker-compose logs quantum-engine | findstr /C:"structlog" /C:"import" /C:"Traceback" || echo No immediate errors found

echo.
echo ###########################################################
echo #            UPDATE AND REBUILD COMPLETED SUCCESSFULLY    #
echo ###########################################################
echo.
echo Check logs anytime with: docker-compose logs quantum-engine
echo.
goto :success_exit

:error_exit
echo.
echo ###########################################################
echo #                 UPDATE AND REBUILD FAILED               #
echo ###########################################################
echo.
pause
exit /b 1

:success_exit
echo.
echo Process completed. Verify container status with: docker-compose ps
echo.