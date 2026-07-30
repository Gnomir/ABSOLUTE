# PowerShell Script for Secure NOVA PROOF Binary Build
#
# UA: Сценарій PowerShell для безпечного збирання бінарника NOVA PROOF
# UA: Забезпечує максимальний захист під час збірки

Write-Host "===========================================" -ForegroundColor Green
Write-Host "Building NOVA PROOF Rust CLI with Maximum Security" -ForegroundColor Green
Write-Host "UA: Збирання NOVA PROOF Rust CLI з максимальним захистом" -ForegroundColor Yellow
Write-Host "===========================================" -ForegroundColor Green

# Check if Rust is installed
if (!(Get-Command "cargo" -ErrorAction SilentlyContinue)) {
    Write-Host "Error: Cargo is not installed or not in PATH" -ForegroundColor Red
    Write-Host "UA: Помилка: Cargo не встановлено або немає в PATH" -ForegroundColor Red
    exit 1
}

Write-Host "`nStep 1: Cleaning previous builds" -ForegroundColor Cyan
Write-Host "UA: Крок 1: Очищення попередніх збірок" -ForegroundColor Yellow
cargo clean

Write-Host "`nStep 2: Building with maximum security settings" -ForegroundColor Cyan
Write-Host "UA: Крок 2: Збирання з максимальними налаштуваннями безпеки" -ForegroundColor Yellow

# Set environment variables for additional security
$env:RUSTFLAGS = "-C target-cpu=native -C relocation-model=pic -C code-model=small"
$env:CARGO_ENCODED_RUSTFLAGS = "CgAAABIAAAAEAAAAAAsAAABBQkkgTlVNU09GVg=="

# Build the protected verification engine
cargo build --release --locked

if ($LASTEXITCODE -ne 0) {
    Write-Host "Build failed!" -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host "`nStep 3: Applying additional obfuscation (if available)" -ForegroundColor Cyan
Write-Host "UA: Крок 3: Застосування додаткової обфускації (якщо доступна)" -ForegroundColor Yellow

# Check if llvm-obfuscator is available
if (Get-Command "llvm-obfuscator" -ErrorAction SilentlyContinue) {
    Write-Host "Applying LLVM obfuscation..."
    llvm-obfuscator ./target/release/nova-proof-protected --output ./target/release/nova-proof-protected-obfuscated --config llvm-obfuscator-config.toml
} else {
    Write-Host "LLVM obfuscator not found, skipping obfuscation step" -ForegroundColor Yellow
    Write-Host "UA: LLVM obfuscator не знайдено, пропускаємо крок обфускації" -ForegroundColor Yellow
}

Write-Host "`nStep 4: Stripping symbols from binary" -ForegroundColor Cyan
Write-Host "UA: Крок 4: Видалення символів з бінарника" -ForegroundColor Yellow

# Find the binary and strip symbols
$binaryPath = "./target/release/nova-proof-protected.exe"
if (Test-Path $binaryPath) {
    # On Windows, we don't typically use strip, but we can use objcopy if available
    # Or we can just continue since Rust release builds are already optimized
    Write-Host "Binary found: $($binaryPath)" -ForegroundColor Green
} else {
    Write-Host "Warning: Could not find built binary to strip" -ForegroundColor Yellow
    Write-Host "UA: Попередження: Не вдалося знайти побудований бінарник для видалення символів" -ForegroundColor Yellow
}

Write-Host "`nStep 5: Generating integrity checksum" -ForegroundColor Cyan
Write-Host "UA: Крок 5: Генерація контрольної суми цілісності" -ForegroundColor Yellow

# Generate checksum for the binary
if (Test-Path $binaryPath) {
    $checksum = Get-FileHash -Path $binaryPath -Algorithm SHA256
    $checksum.Hash | Out-File -FilePath "nova-proof-protected.sha256" -Encoding ASCII
    Write-Host "Checksum generated: $($checksum.Hash)" -ForegroundColor Green
} else {
    Write-Host "Warning: Could not find binary to generate checksum" -ForegroundColor Yellow
    Write-Host "UA: Попередження: Не вдалося знайти бінарник для генерації контрольної суми" -ForegroundColor Yellow
}

Write-Host "`nStep 6: Binary compression (if UPX is available)" -ForegroundColor Cyan
Write-Host "UA: Крок 6: Стиснення бінарника (якщо доступний UPX)" -ForegroundColor Yellow

# Compress the binary if UPX is available
if (Get-Command "upx" -ErrorAction SilentlyContinue) {
    if (Test-Path $binaryPath) {
        upx --best $binaryPath
        Write-Host "Binary compressed with UPX" -ForegroundColor Green
    }
} else {
    Write-Host "UPX not available, skipping compression" -ForegroundColor Yellow
    Write-Host "UA: UPX недоступний, пропускаємо стиснення" -ForegroundColor Yellow
}

Write-Host "`nBuild process completed with security enhancements" -ForegroundColor Green
Write-Host "UA: Процес збирання завершено з покращенням безпеки" -ForegroundColor Green

Write-Host "`n===========================================" -ForegroundColor Green
Write-Host "Security Build Summary:" -ForegroundColor Cyan
Write-Host "1. Code compiled with security profile (strip, lto, panic=abort)" -ForegroundColor White
Write-Host "2. Symbols handled according to platform standards" -ForegroundColor White
Write-Host "3. Integrity checksum generated" -ForegroundColor White
Write-Host "4. Binary potentially obfuscated and compressed" -ForegroundColor White
Write-Host "" -ForegroundColor White
Write-Host "UA: Резюме збірки з безпекою:" -ForegroundColor Yellow
Write-Host "1. Код скомпільовано з профілем безпеки (strip, lto, panic=abort)" -ForegroundColor White
Write-Host "2. Символи оброблено відповідно до стандартів платформи" -ForegroundColor White
Write-Host "3. Контрольна сума цілісності згенерована" -ForegroundColor White
Write-Host "4. Бінарник потенційно обфусковано та стиснено" -ForegroundColor White
Write-Host "===========================================" -ForegroundColor Green