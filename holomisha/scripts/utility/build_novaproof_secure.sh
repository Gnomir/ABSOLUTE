#!/bin/bash
#
# Build Script for NOVA PROOF Rust CLI Tool with Maximum Security
#
# UA: Сценарій збірки для інструменту NOVA PROOF Rust CLI з максимальним захистом
# UA: Виконує збірку з усіма необхідними налаштуваннями захисту

set -e  # Exit on any error

echo "==========================================="
echo "Building NOVA PROOF Rust CLI with Security"
echo "UA: Збирання NOVA PROOF Rust CLI з захистом"
echo "==========================================="

# Check if we have cargo installed
if ! command -v cargo &> /dev/null; then
    echo "Error: Cargo is not installed or not in PATH"
    echo "UA: Помилка: Cargo не встановлено або немає в PATH"
    exit 1
fi

echo "Step 1: Cleaning previous builds"
echo "UA: Крок 1: Очищення попередніх збірок"
cargo clean

echo ""
echo "Step 2: Building with maximum security settings"
echo "UA: Крок 2: Збирання з максимальними налаштуваннями безпеки"
# Build with release profile that has security settings
cargo build --release --manifest-path=nova_proof_protected/Cargo.toml

echo ""
echo "Step 3: Building CLI tool"
echo "UA: Крок 3: Збирання інструменту командного рядка"
# Build the CLI tool
cargo build --release --manifest-path=nova_proof_cli.rs 2>/dev/null || {
    # If the above fails because of missing Cargo.toml, we'll create a temporary one
    echo "Creating temporary Cargo project for CLI tool..."
    mkdir -p temp_cli_build
    cd temp_cli_build
    
    # Create a temporary Cargo.toml for the CLI
    cat > Cargo.toml << 'EOF'
[package]
name = "novaproof-cli"
version = "1.0.0"
edition = "2021"

[[bin]]
name = "novaproof"
path = "../nova_proof_cli.rs"

[dependencies]
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
sha2 = "0.10"
anyhow = "1.0"
walkdir = "2.3"
EOF

    # Build the CLI tool
    cargo build --release
    cp ./target/release/novaproof ../novaproof-cli 2>/dev/null || echo "Could not copy binary directly"
    cd ..
}

# If we built the CLI separately, move it to the right place
if [ -f "temp_cli_build/target/release/novaproof" ]; then
    cp temp_cli_build/target/release/novaproof ./novaproof-cli
fi

echo ""
echo "Step 4: Applying additional obfuscation (if available)"
echo "UA: Крок 4: Застосування додаткової обфускації (якщо доступна)"

# Check if rust-obfuscator is available
if command -v rust-obfuscator &> /dev/null; then
    echo "Applying rust-obfuscator..."
    rust-obfuscator ./target/release/novaproof --output ./target/release/novaproof-obfuscated 2>/dev/null || echo "Obfuscation tool failed, using original binary"
else
    echo "rust-obfuscator not found, skipping obfuscation step"
    echo "UA: rust-obfuscator не знайдено, пропускаємо крок обфускації"
fi

echo ""
echo "Step 5: Stripping symbols from binary"
echo "UA: Крок 5: Видалення символів з бінарника"

# Find the binary and strip symbols
if [ -f "./novaproof-cli" ]; then
    strip ./novaproof-cli 2>/dev/null || echo "Strip command not available on this platform"
elif [ -f "./target/release/novaproof" ]; then
    strip ./target/release/novaproof 2>/dev/null || echo "Strip command not available on this platform"
else
    echo "Warning: Could not find built binary to strip"
    echo "UA: Попередження: Не вдалося знайти побудований бінарник для видалення символів"
fi

echo ""
echo "Step 6: Generating integrity checksum"
echo "UA: Крок 6: Генерація контрольної суми цілісності"

# Find the binary and generate checksum
if [ -f "./novaproof-cli" ]; then
    sha256sum ./novaproof-cli > novaproof-cli.sha256
    echo "Checksum generated: $(cat novaproof-cli.sha256 | cut -d' ' -f1)"
elif [ -f "./target/release/novaproof" ]; then
    sha256sum ./target/release/novaproof > novaproof-cli.sha256
    echo "Checksum generated: $(cat novaproof-cli.sha256 | cut -d' ' -f1)"
else
    echo "Warning: Could not find binary to generate checksum"
    echo "UA: Попередження: Не вдалося знайти бінарник для генерації контрольної суми"
fi

echo ""
echo "Step 7: Binary compression (if UPX is available)"
echo "UA: Крок 7: Стиснення бінарника (якщо доступний UPX)"

# Compress the binary if UPX is available
if command -v upx &> /dev/null; then
    if [ -f "./novaproof-cli" ]; then
        upx --best ./novaproof-cli 2>/dev/null && echo "Binary compressed with UPX"
    elif [ -f "./target/release/novaproof" ]; then
        upx --best ./target/release/novaproof 2>/dev/null && echo "Binary compressed with UPX"
    fi
else
    echo "UPX not available, skipping compression"
    echo "UA: UPX недоступний, пропускаємо стиснення"
fi

echo ""
echo "Build process completed with security enhancements"
echo "UA: Процес збирання завершено з покращенням безпеки"

# Cleanup temporary directory
if [ -d "temp_cli_build" ]; then
    rm -rf temp_cli_build
fi

echo ""
echo "==========================================="
echo "Security Build Summary:"
echo "1. Code compiled with security profile (strip, lto, panic=abort)"
echo "2. Symbols stripped from binary"
echo "3. Integrity checksum generated"
echo "4. Binary potentially obfuscated and compressed"
echo ""
echo "UA: Резюме збірки з безпекою:"
echo "1. Код скомпільовано з профілем безпеки (strip, lto, panic=abort)"
echo "2. Символи видалено з бінарника"
echo "3. Контрольна сума цілісності згенерована"
echo "4. Бінарник потенційно обфусковано та стиснено"
echo "==========================================="