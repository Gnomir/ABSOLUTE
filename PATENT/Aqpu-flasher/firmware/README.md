# Firmware folder

Place your compiled firmware files here. AQPU Flasher auto-detects them on startup.

| Chip      | Extension | Example filename            |
|-----------|-----------|-----------------------------|
| STM32*    | `.bin`    | `aqpu_stm32h743.bin`        |
| STM32*    | `.hex`    | `aqpu_stm32f103.hex`        |
| nRF52840  | `.hex`    | `aqpu_nrf52840.hex`         |
| RP2040    | `.uf2`    | `aqpu_pico.uf2`             |

\* Both `.bin` and `.hex` are accepted. UART Bootloader mode requires `.bin`
  (raw binary starting at 0x08000000). For OpenOCD/pyocd, `.hex` is preferred
  as it encodes the load address.

## How to get the firmware

The AQPU firmware for your chip is compiled from the `aqpu_kernel` source.

Build for STM32 (requires arm-none-eabi-gcc or cargo with thumbv7em target):
```bash
# Rust + cargo (recommended)
cd aqpu_kernel
cargo build --release --target thumbv7em-none-eabihf
# then convert .elf → .bin:
arm-none-eabi-objcopy -O binary target/thumbv7em-none-eabihf/release/aqpu_kernel firmware.bin
```
