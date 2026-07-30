@echo off
REM Build script for A.B.S.O.L.U.T.E. Military Modules
REM Target: STM32H743 (compilation for host simulation)

echo ============================================================
echo A.B.S.O.L.U.T.E. Military Modules - Build Script
echo Target: STM32H743 (Host Simulation)
echo ============================================================
echo.

REM Check if GCC is available
where gcc >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: GCC not found!
    echo Please install MinGW or MSYS2 with GCC:
    echo   - Download: https://www.mingw-w64.org/
    echo   - Or use: choco install mingw
    echo.
    pause
    exit /b 1
)

echo [1/3] Compiling military_modules.c...
gcc -c -O3 -Wall -Wextra ^
    -I. ^
    -o build\military_modules.o ^
    military_modules.c

if %errorlevel% neq 0 (
    echo ERROR: Compilation failed!
    pause
    exit /b 1
)

echo [2/3] Compiling main.c...
gcc -c -O3 -Wall -Wextra ^
    -I. ^
    -o build\main.o ^
    main.c

if %errorlevel% neq 0 (
    echo ERROR: Compilation failed!
    pause
    exit /b 1
)

echo [3/3] Linking executable...
gcc -o build\A.B.S.O.L.U.T.E_Military_Modules.exe ^
    build\main.o ^
    build\military_modules.o ^
    -lm

if %errorlevel% neq 0 (
    echo ERROR: Linking failed!
    pause
    exit /b 1
)

echo.
echo ============================================================
echo BUILD SUCCESSFUL!
echo ============================================================
echo.
echo Executable: build\A.B.S.O.L.U.T.E_Military_Modules.exe
echo.
echo To run:
echo   build\A.B.S.O.L.U.T.E_Military_Modules.exe
echo.
echo ============================================================
echo.

REM Ask if user wants to run
set /p run_now="Run now? (Y/N): "
if /i "%run_now%"=="Y" (
    echo Running...
    echo.
    build\A.B.S.O.L.U.T.E_Military_Modules.exe
)

pause
