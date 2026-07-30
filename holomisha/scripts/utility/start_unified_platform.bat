@echo off
echo.
echo ================================================
echo    RealityForge Unified Platform Launcher
echo ================================================
echo.
echo This script starts all components of the 
echo RealityForge system:
echo   - Main Server (port 8000)
echo   - Linear Mathematics Server (port 8001)
echo   - Unified Admin Panel (port 8002)
echo   - Website Frontend (port 3000)
echo.
echo Admin Panel Credentials:
echo   Username: admin
echo   Password: admin123
echo.
echo Press Ctrl+C to stop the platform
echo ================================================
echo.

python start_unified_platform.py

pause