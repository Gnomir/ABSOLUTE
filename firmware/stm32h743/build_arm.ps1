# Cross-compilation script for STM32H743 (ARM Cortex-M7) - Windows PowerShell
# Target: arm-none-eabi-gcc
# Author: Mironov Mykhailo Viktorovych
# Classification: ULTRA-SECRET

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. Military Modules" -ForegroundColor Cyan
Write-Host "STM32H743 Cross-Compilation Script (Windows)" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# Check for ARM GCC
$armGcc = Get-Command "arm-none-eabi-gcc" -ErrorAction SilentlyContinue
if (-not $armGcc) {
    Write-Host ""
    Write-Host "ERROR: arm-none-eabi-gcc not found!" -ForegroundColor Red
    Write-Host ""
    Write-Host "Install ARM GCC toolchain:" -ForegroundColor Yellow
    Write-Host "  1. Download from: https://developer.arm.com/tools-and-software/open-source-software/developer-tools/gnu-toolchain/gnu-rm/downloads" -ForegroundColor White
    Write-Host "  2. Extract to C:\Program Files (x86)\GNU Arm Embedded Toolchain\" -ForegroundColor White
    Write-Host "  3. Add bin directory to PATH:" -ForegroundColor White
    Write-Host "     `$env:PATH += ';C:\Program Files (x86)\GNU Arm Embedded Toolchain\10 2021.10\bin'" -ForegroundColor White
    Write-Host ""
    Write-Host "Or install via Chocolatey:" -ForegroundColor Yellow
    Write-Host "  choco install gcc-arm-embedded" -ForegroundColor White
    exit 1
}

Write-Host ""
Write-Host "[1/4] Checking toolchain..." -ForegroundColor Green
& arm-none-eabi-gcc --version | Select-Object -First 1

# Create build directory
$BuildDir = "build-arm"
if (-not (Test-Path $BuildDir)) {
    New-Item -ItemType Directory -Path $BuildDir | Out-Null
}
Set-Location $BuildDir

Write-Host ""
Write-Host "[2/4] Configuring build..." -ForegroundColor Green

# Compiler flags for STM32H743
$CFLAGS = @(
    "-mcpu=cortex-m7",
    "-mthumb",
    "-mfpu=fpv5-d16",
    "-mfloat-abi=hard",
    "-O3",
    "-Wall",
    "-Wextra",
    "-DSTM32H743xx",
    "-DUSE_HAL_DRIVER",
    "-fno-common",
    "-ffunction-sections",
    "-fdata-sections"
) -join " "

$LDFLAGS = @(
    "-mcpu=cortex-m7",
    "-mthumb",
    "-mfpu=fpv5-d16",
    "-mfloat-abi=hard",
    "-Wl,--gc-sections",
    "-Wl,--print-memory-usage",
    "-specs=nano.specs",
    "-lc",
    "-lm"
) -join " "

Write-Host "Compiler flags: $CFLAGS" -ForegroundColor Gray

Write-Host ""
Write-Host "[3/4] Compiling..." -ForegroundColor Green

# Compile military_modules.c
Write-Host "  Compiling military_modules.c..." -ForegroundColor Yellow
$cmd1 = "arm-none-eabi-gcc $CFLAGS -c -I.. ../military_modules.c -o military_modules.o"
Write-Host $cmd1 -ForegroundColor Gray
Invoke-Expression $cmd1

# Compile main.c
Write-Host "  Compiling main.c..." -ForegroundColor Yellow
$cmd2 = "arm-none-eabi-gcc $CFLAGS -c -I.. ../main.c -o main.o"
Write-Host $cmd2 -ForegroundColor Gray
Invoke-Expression $cmd2

Write-Host ""
Write-Host "[4/4] Linking..." -ForegroundColor Green

# Link executable
$cmd3 = "arm-none-eabi-gcc $LDFLAGS -o A.B.S.O.L.U.T.E_Military_Modules.elf main.o military_modules.o -lm"
Write-Host $cmd3 -ForegroundColor Gray
Invoke-Expression $cmd3

# Generate binary file
Write-Host "  Generating binary..." -ForegroundColor Yellow
arm-none-eabi-objcopy -O binary A.B.S.O.L.U.T.E_Military_Modules.elf A.B.S.O.L.U.T.E_Military_Modules.bin

# Generate hex file
Write-Host "  Generating hex..." -ForegroundColor Yellow
arm-none-eabi-objcopy -O ihex A.B.S.O.L.U.T.E_Military_Modules.elf A.B.S.O.L.U.T.E_Military_Modules.hex

# Generate assembly listing
Write-Host "  Generating assembly..." -ForegroundColor Yellow
arm-none-eabi-objdump -d A.B.S.O.L.U.T.E_Military_Modules.elf > A.B.S.O.L.U.T.E_Military_Modules.asm

# Show binary size
Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Build Complete!" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "Output files:" -ForegroundColor Green
Get-ChildItem A.B.S.O.L.U.T.E_Military_Modules.* | Format-Table Name, Length -AutoSize

Write-Host ""
Write-Host "Binary size:" -ForegroundColor Green
& arm-none-eabi-size A.B.S.O.L.U.T.E_Military_Modules.elf

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "1. Flash to STM32H743 (STM32CubeProgrammer):" -ForegroundColor Yellow
Write-Host "   STM32_Programmer_CLI -c port=SWD -w A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000" -ForegroundColor White

Write-Host ""
Write-Host "2. Or use OpenOCD:" -ForegroundColor Yellow
Write-Host "   openocd -f interface/stlink.cfg -f target/stm32h7x.cfg \" -ForegroundColor White
Write-Host "            -c 'program A.B.S.O.L.U.T.E_Military_Modules.elf verify reset exit'" -ForegroundColor White

Write-Host ""
Write-Host "3. Or use ST-Link Utility:" -ForegroundColor Yellow
Write-Host "   st-flash write A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000" -ForegroundColor White

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Classification: ULTRA-SECRET" -ForegroundColor Red
Write-Host "==========================================" -ForegroundColor Cyan
