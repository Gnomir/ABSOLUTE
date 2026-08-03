#!/usr/bin/env python3
"""
Cross-Compilation Builder for A.B.S.O.L.U.T.E. Native Extension
═══════════════════════════════════════════════════════════════════════════════

Supports building for multiple architectures:
  - x86_64 (Intel/AMD) — Default
  - x86_64 AVX-512 (Server CPUs)
  - ARM64 NEON (Apple M-series, AWS Graviton)
  - WASM (WebAssembly)

Usage:
    python build_cross_compile.py --target x86_64
    python build_cross_compile.py --target arm64
    python build_cross_compile.py --target wasm
    python build_cross_compile.py --all

Author: ORACLE — Projection Optimization Theory
Date: July 2026
═══════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path


# ══════════════════════════════════════════════════════════════════════════════
# TARGET DEFINITIONS
# ══════════════════════════════════════════════════════════════════════════════

TARGETS = {
    "x86_64": {
        "rust_target": "x86_64-pc-windows-msvc",
        "description": "x86_64 (Intel/AMD) - Default",
        "simd": "AVX2",
        "features": "+avx2",
    },
    "x86_64_avx512": {
        "rust_target": "x86_64-pc-windows-msvc",
        "description": "x86_64 AVX-512 (Server CPUs)",
        "simd": "AVX-512",
        "features": "+avx512f,+avx512bw,+avx512dq",
    },
    "arm64": {
        "rust_target": "aarch64-unknown-linux-gnu",
        "description": "ARM64 NEON (Apple M-series, AWS Graviton)",
        "simd": "NEON",
        "features": "+neon",
    },
    "arm64_apple": {
        "rust_target": "aarch64-apple-darwin",
        "description": "ARM64 macOS (Apple Silicon)",
        "simd": "NEON",
        "features": "+neon",
    },
    "wasm": {
        "rust_target": "wasm32-unknown-unknown",
        "description": "WebAssembly (Browser/Edge)",
        "simd": "SIMD128",
        "features": "simd128",
    },
}


# ══════════════════════════════════════════════════════════════════════════════
# BUILD FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def check_tool(tool: str) -> bool:
    """Check if a tool is available."""
    try:
        subprocess.run([tool, "--version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def install_target(target: str):
    """Install Rust target if not present."""
    print(f"  Installing target: {target}")
    subprocess.run(["rustup", "target", "add", target], check=True)


def build_x86_64(target_info: dict) -> bool:
    """Build for x86_64."""
    print(f"  Building for {target_info['description']}...")
    
    env = os.environ.copy()
    env["RUSTFLAGS"] = f"-C target-feature={target_info['features']}"
    
    result = subprocess.run(
        ["cargo", "build", "--release"],
        env=env,
        capture_output=True,
        text=True,
    )
    
    if result.returncode == 0:
        print(f"  Build successful!")
        return True
    else:
        print(f"  Build failed: {result.stderr[:200]}")
        return False


def build_cross(target: str, target_info: dict) -> bool:
    """Build for cross-compilation target."""
    print(f"  Building for {target_info['description']}...")
    
    # Install target
    install_target(target_info["rust_target"])
    
    # Build
    env = os.environ.copy()
    env["RUSTFLAGS"] = f"-C target-feature={target_info['features']}"
    
    result = subprocess.run(
        ["cargo", "build", "--release", "--target", target_info["rust_target"]],
        env=env,
        capture_output=True,
        text=True,
    )
    
    if result.returncode == 0:
        print(f"  Build successful!")
        return True
    else:
        print(f"  Build failed: {result.stderr[:200]}")
        return False


def build_wasm() -> bool:
    """Build for WASM."""
    print("  Building for WebAssembly...")
    
    if not check_tool("wasm-pack"):
        print("  Installing wasm-pack...")
        subprocess.run(["cargo", "install", "wasm-pack"], check=True)
    
    result = subprocess.run(
        ["wasm-pack", "build", "--target", "web", "--release"],
        capture_output=True,
        text=True,
    )
    
    if result.returncode == 0:
        print("  WASM build successful!")
        return True
    else:
        print(f"  WASM build failed: {result.stderr[:200]}")
        return False


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Cross-compile A.B.S.O.L.U.T.E. native extension")
    parser.add_argument("--target", choices=list(TARGETS.keys()) + ["all"], 
                        default="x86_64", help="Target architecture")
    parser.add_argument("--list", action="store_true", help="List available targets")
    
    args = parser.parse_args()
    
    if args.list:
        print("Available targets:")
        for name, info in TARGETS.items():
            print(f"  {name:<20s} — {info['description']}")
        return
    
    print("=" * 70)
    print("  A.B.S.O.L.U.T.E. Cross-Compilation Builder")
    print("=" * 70)
    print()
    
    # Check prerequisites
    if not check_tool("cargo"):
        print("ERROR: Rust/cargo not found. Install from https://rustup.rs")
        sys.exit(1)
    
    if args.target == "all":
        targets_to_build = list(TARGETS.keys())
    else:
        targets_to_build = [args.target]
    
    results = {}
    for target in targets_to_build:
        print(f"\n{'=' * 70}")
        print(f"  Building: {TARGETS[target]['description']}")
        print(f"{'=' * 70}")
        
        if target == "wasm":
            success = build_wasm()
        else:
            success = build_x86_64(TARGETS[target]) if target.startswith("x86_64") else build_cross(target, TARGETS[target])
        
        results[target] = success
    
    # Summary
    print("\n" + "=" * 70)
    print("  BUILD SUMMARY")
    print("=" * 70)
    for target, success in results.items():
        status = "SUCCESS" if success else "FAILED"
        print(f"  {target:<20s} — {status}")
    
    print()


if __name__ == "__main__":
    main()
