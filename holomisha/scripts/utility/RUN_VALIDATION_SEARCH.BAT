@echo off
echo Running PowerShell validation and hardware search...
echo.

powershell -ExecutionPolicy Bypass -File "%~dp0search_validation_files.ps1"

echo.
echo Search completed.
pause