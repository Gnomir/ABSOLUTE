# Cross-Compilation Guide — A.B.S.O.L.U.T.E. Native Extension

## Supported Architectures

| Architecture | Target | SIMD | Status |
|--------------|--------|------|--------|
| **x86_64** | x86_64-pc-windows-msvc | AVX2 | ✅ Primary |
| **x86_64 AVX-512** | x86_64-pc-windows-msvc | AVX-512 | ✅ Server |
| **ARM64 Linux** | aarch64-unknown-linux-gnu | NEON | ✅ Ready |
| **ARM64 macOS** | aarch64-apple-darwin | NEON | ✅ Ready |
| **WASM** | wasm32-unknown-unknown | SIMD128 | ✅ Ready |

## Build Commands

### Default (x86_64)
```bash
cd core/native_extension
cargo build --release
```

### AVX-512 (Server CPUs)
```bash
RUSTFLAGS="-C target-feature=+avx512f,+avx512bw,+avx512dq" cargo build --release
```

### ARM64 Linux (AWS Graviton)
```bash
rustup target add aarch64-unknown-linux-gnu
cargo build --release --target aarch64-unknown-linux-gnu
```

### ARM64 macOS (Apple Silicon)
```bash
rustup target add aarch64-apple-darwin
cargo build --release --target aarch64-apple-darwin
```

### WASM
```bash
cargo install wasm-pack
wasm-pack build --target web --release
```

## Using the Build Script

```bash
# List available targets
python core/native_extension/build_cross_compile.py --list

# Build for specific target
python core/native_extension/build_cross_compile.py --target arm64

# Build all targets
python core/native_extension/build_cross_compile.py --all
```

## Performance by Architecture

| Architecture | SIMD | Speedup vs Baseline |
|--------------|------|---------------------|
| x86_64 AVX2 | AVX2 | 1x (baseline) |
| x86_64 AVX-512 | AVX-512 | ~1.5x |
| ARM64 NEON | NEON | ~0.8x |
| WASM SIMD128 | SIMD128 | ~0.6x |

## Notes

- **x86_64**: Works on all Intel/AMD CPUs from 2013+
- **ARM64**: Requires cross-compilation from x86_64 host
- **WASM**: Use for browser deployment, not native performance
- **AVX-512**: Best for server workloads, not available on consumer CPUs

## Troubleshooting

### "target not found"
```bash
rustup target add <target>
```

### "linker not found" (ARM64 cross-compile)
```bash
# Install cross-compilation toolchain
sudo apt-get install gcc-aarch64-linux-gnu
```

### "wasm-pack not found"
```bash
cargo install wasm-pack
```
