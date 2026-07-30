@echo off
echo Stopping RealityForge Services...
echo.

echo Stopping all containers gracefully...
docker-compose down

echo.
echo Verifying containers are stopped...
docker ps -f name=realityforge

echo.
echo If containers are still running, force stopping them...
for /f "tokens=1" %%i in ('docker ps -q -f name=realityforge') do (
    echo Stopping container: %%i
    docker stop %%i
)

echo.
echo Removing any remaining RealityForge containers...
for /f "tokens=1" %%i in ('docker ps -aq -f name=realityforge') do (
    echo Removing container: %%i
    docker rm %%i
)

echo.
echo RealityForge services have been stopped and cleaned up.
echo.
pause