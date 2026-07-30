@echo off
echo Updating HOLOMISHA-Ψ RealityForge Ecosystem Containers...

echo Stopping existing containers...
docker-compose down 2>nul
docker stop holomisha_container 2>nul

echo Removing old images...
for /f "tokens=*" %%i in ('docker images -q holomisha_image') do docker rmi -f %%i 2>nul
for /f "tokens=*" %%i in ('docker images -q realityforge-*') do docker rmi -f %%i 2>nul

echo Building and starting containers with docker-compose...
docker-compose up --build -d

echo.
echo Container update completed successfully!
echo.
echo The HOLOMISHA-Ψ RealityForge Ecosystem is now running with the latest updates.
echo.
echo Services:
echo - Quantum Engine: http://localhost:8000
echo - Security Manager: http://localhost:8001
echo - Agent Coordinator: http://localhost:8002
echo.
echo Press any key to continue...
pause >nul