@echo off
REM Build script for SIMULATION MODE (no hardware required)
REM Author: Mironov Mykhailo Viktorovych
REM Date: 2026-05-15

echo ============================================================
echo A.B.S.O.L.U.T.E. Military Modules - Simulation Build
echo ============================================================
echo.

REM Create build directory
if not exist "build_sim" mkdir build_sim
cd build_sim

echo [1/5] Compiling hardware_init_sim.c (simulation stubs)...
gcc -c -DSIMULATION_MODE -I.. ../hardware_init_sim.c -o hardware_init_sim.o -lm
if errorlevel 1 (
    echo ERROR: Failed to compile hardware_init_sim.c
    pause
    exit /b 1
)
echo.

echo [2/5] Compiling military_modules.c...
gcc -c -DSIMULATION_MODE -I.. ../military_modules.c -o military_modules.o -lm
if errorlevel 1 (
    echo ERROR: Failed to compile military_modules.c
    pause
    exit /b 1
)
echo.

echo [3/5] Compiling main.c...
gcc -c -DSIMULATION_MODE -I.. ../main.c -o main.o -lm
if errorlevel 1 (
    echo ERROR: Failed to compile main.c
    pause
    exit /b 1
)
echo.

echo [4/5] Compiling test helpers...
echo // Simulation test helper > test_helper.c
echo.

echo [5/5] Linking executable...
gcc hardware_init_sim.o military_modules.o main.o -o A.B.S.O.L.U.T.E_Military_Modules_Sim.exe -lm
if errorlevel 1 (
    echo ERROR: Failed to link executable
    pause
    exit /b 1
)
echo.

echo ============================================================
echo Build SUCCESSFUL!
echo ============================================================
echo.
echo Executable: build_sim\A.B.S.O.L.U.T.E_Military_Modules_Sim.exe
echo.
echo To run:
echo   cd build_sim
echo   A.B.S.O.L.U.T.E_Military_Modules_Sim.exe
echo.

cd ..
pause
