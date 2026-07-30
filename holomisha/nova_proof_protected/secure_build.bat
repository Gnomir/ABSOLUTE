@echo off
REM Batch Script for Secure NOVA PROOF Binary Build
REM
REM UA: Пакетний сценарій для безпечного збирання бінарника NOVA PROOF
REM UA: Забезпечує максимальний захист під час збірки

echo =========================================
echo Building NOVA PROOF Rust CLI with Maximum Security
echo UA: Збирання NOVA PROOF Rust CLI з максимальним захистом
echo =========================================

REM Check if Rust is installed
cargo --version >nul 2>&1
if errorlevel 1 (
    echo Error: Cargo is not installed or not in PATH
    echo UA: Помилка: Cargo не встановлено або немає в PATH
    exit /b 1
)

echo.
echo Step 1: Cleaning previous builds
echo UA: Крок 1: Очищення попередніх збірок
cargo clean

echo.
echo Step 2: Building with maximum security settings
echo UA: Крок 2: Збирання з максимальними налаштуваннями безпеки

REM Set environment variables for additional security
set RUSTFLAGS=-C target-cpu=native -C relocation-model=pic -C code-model=small

REM Build the protected verification engine
cargo build --release --locked
if errorlevel 1 (
    echo Build failed!
    exit /b %errorlevel%
)

echo.
echo Step 3: Applying additional obfuscation (if available)
echo UA: Крок 3: Застосування додаткової обфускації (якщо доступна)

REM Check if llvm-obfuscator is available
where llvm-obfuscator >nul 2>&1
if errorlevel 1 (
    echo LLVM obfuscator not found, skipping obfuscation step
    echo UA: LLVM obfuscator не знайдено, пропускаємо крок обфускації
) else (
    echo Applying LLVM obfuscation...
    llvm-obfuscator ./target/release/nova-proof-protected.exe --output ./target/release/nova-proof-protected-obfuscated.exe --config llvm-obfuscator-config.toml
)

echo.
echo Step 4: Generating integrity checksum
echo UA: Крок 4: Генерація контрольної суми цілісності

REM Generate checksum for the binary using certutil
if exist "./target/release/nova-proof-protected.exe" (
    certutil -hashfile "./target/release/nova-proof-protected.exe" SHA256 > nova-proof-protected.sha256
    echo Checksum generated
) else (
    echo Warning: Could not find binary to generate checksum
    echo UA: Попередження: Не вдалося знайти бінарник для генерації контрольної суми
)

echo.
echo Step 5: Binary compression (if UPX is available)
echo UA: Крок 5: Стиснення бінарника (якщо доступний UPX)

REM Compress the binary if UPX is available
where upx >nul 2>&1
if errorlevel 1 (
    echo UPX not available, skipping compression
    echo UA: UPX недоступний, пропускаємо стиснення
) else (
    if exist "./target/release/nova-proof-protected.exe" (
        upx --best "./target/release/nova-proof-protected.exe"
        echo Binary compressed with UPX
    )
)

echo.
echo Build process completed with security enhancements
echo UA: Процес збирання завершено з покращенням безпеки

echo.
echo =========================================
echo Security Build Summary:
echo 1. Code compiled with security profile (strip, lto, panic=abort)
echo 2. Symbols handled according to platform standards
echo 3. Integrity checksum generated
echo 4. Binary potentially obfuscated and compressed
echo.
echo UA: Резюме збірки з безпекою:
echo 1. Код скомпільовано з профілем безпеки (strip, lto, panic=abort)
echo 2. Символи оброблено відповідно до стандартів платформи
echo 3. Контрольна сума цілісності згенерована
echo 4. Бінарник потенційно обфусковано та стиснено
echo =========================================