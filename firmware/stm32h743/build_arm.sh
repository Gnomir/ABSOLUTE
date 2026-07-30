#!/bin/bash
# Cross-compilation script for STM32H743 (ARM Cortex-M7)
# Target: arm-none-eabi-gcc
# Author: Mironov Mykhailo Viktorovych
# Classification: ULTRA-SECRET

set -e

echo "=========================================="
echo "A.B.S.O.L.U.T.E. Military Modules"
echo "STM32H743 Cross-Compilation Script"
echo "=========================================="

# Check for ARM GCC
if ! command -v arm-none-eabi-gcc &> /dev/null; then
    echo "ERROR: arm-none-eabi-gcc not found!"
    echo ""
    echo "Install ARM GCC toolchain:"
    echo "  Ubuntu/Debian: sudo apt install gcc-arm-none-eabi"
    echo "  macOS:         brew install --cask gcc-arm-embedded"
    echo "  Windows:       Download from https://developer.arm.com/tools-and-software/open-source-software/developer-tools/gnu-toolchain"
    exit 1
fi

echo ""
echo "[1/4] Checking toolchain..."
arm-none-eabi-gcc --version | head -n 1

# Create build directory
BUILD_DIR="build-arm"
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

echo ""
echo "[2/4] Configuring build..."

# Compiler flags for STM32H743
CFLAGS="-mcpu=cortex-m7 -mthumb -mfpu=fpv5-d16 -mfloat-abi=hard"
CFLAGS="$CFLAGS -O3 -Wall -Wextra"
CFLAGS="$CFLAGS -DSTM32H743xx -DUSE_HAL_DRIVER"
CFLAGS="$CFLAGS -fno-common -ffunction-sections -fdata-sections"

LDFLAGS="-mcpu=cortex-m7 -mthumb -mfpu=fpv5-d16 -mfloat-abi=hard"
LDFLAGS="$LDFLAGS -Wl,--gc-sections -Wl,--print-memory-usage"
LDFLAGS="$LDFLAGS -specs=nano.specs -lc -lm"

echo "Compiler flags: $CFLAGS"

echo ""
echo "[3/4] Compiling..."

# Compile military_modules.c
echo "  Compiling military_modules.c..."
arm-none-eabi-gcc $CFLAGS -c -I.. ../military_modules.c -o military_modules.o

# Compile main.c (with stub implementations for hardware functions)
echo "  Compiling main.c..."
arm-none-eabi-gcc $CFLAGS -c -I.. ../main.c -o main.o

echo ""
echo "[4/4] Linking..."

# Link executable (for testing with QEMU)
arm-none-eabi-gcc $LDFLAGS -o A.B.S.O.L.U.T.E_Military_Modules.elf \
    main.o military_modules.o -lm

# Generate binary file
arm-none-eabi-objcopy -O binary A.B.S.O.L.U.T.E_Military_Modules.elf \
    A.B.S.O.L.U.T.E_Military_Modules.bin

# Generate hex file
arm-none-eabi-objcopy -O ihex A.B.S.O.L.U.T.E_Military_Modules.elf \
    A.B.S.O.L.U.T.E_Military_Modules.hex

# Generate assembly listing
arm-none-eabi-objdump -d A.B.S.O.L.U.T.E_Military_Modules.elf > \
    A.B.S.O.L.U.T.E_Military_Modules.asm

# Show binary size
echo ""
echo "=========================================="
echo "Build Complete!"
echo "=========================================="
echo ""
echo "Output files:"
ls -lh A.B.S.O.L.U.T.E_Military_Modules.*
echo ""

# Show memory usage (will be estimated)
echo "Binary size:"
arm-none-eabi-size A.B.S.O.L.U.T.E_Military_Modules.elf
echo ""

echo "=========================================="
echo "Next Steps:"
echo "=========================================="
echo ""
echo "1. Flash to STM32H743:"
echo "   STM32_Programmer_CLI -c port=SWD -w A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000"
echo ""
echo "2. Or use OpenOCD:"
echo "   openocd -f interface/stlink.cfg -f target/stm32h7x.cfg \\"
echo "            -c 'program A.B.S.O.L.U.T.E_Military_Modules.elf verify reset exit'"
echo ""
echo "3. Or use ST-Link:"
echo "   st-flash write A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000"
echo ""
echo "=========================================="
echo "Classification: ULTRA-SECRET"
echo "=========================================="
