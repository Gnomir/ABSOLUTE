"""
Build AQPU Flasher standalone executable with PyInstaller.

Usage:
    python build_exe.py

Produces:
    dist/AQPU_Flasher.exe   (Windows — single file, no install needed)

Requirements:
    pip install pyinstaller pyserial
    Optionally: pip install pyocd esptool
"""
import subprocess
import sys
import shutil
from pathlib import Path

APP_NAME  = "AQPU_Flasher"
ENTRY     = "flasher.py"
ICON      = None   # set to "assets/icon.ico" if you add one

def main():
    # Check PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller not found. Installing…")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # Clean previous build
    for d in ("build", f"dist/{APP_NAME}"):
        if Path(d).exists():
            shutil.rmtree(d)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",               # single .exe
        "--windowed",              # no console window
        "--name", APP_NAME,
        # Include the core package
        "--add-data", f"core{';' if sys.platform=='win32' else ':'}core",
        # Include firmware folder (empty placeholder)
        "--add-data", f"firmware{';' if sys.platform=='win32' else ':'}firmware",
    ]

    if ICON and Path(ICON).exists():
        cmd += ["--icon", ICON]

    cmd.append(ENTRY)

    print("Running PyInstaller…")
    print(" ".join(cmd))
    result = subprocess.run(cmd)

    if result.returncode == 0:
        exe = Path("dist") / (APP_NAME + (".exe" if sys.platform == "win32" else ""))
        size_mb = exe.stat().st_size / 1_048_576
        print(f"\n✓ Build successful!")
        print(f"  Output : {exe}")
        print(f"  Size   : {size_mb:.1f} MB")
        print(f"\nDistribute: copy {exe} to any Windows PC — no Python required.")
    else:
        print("\n✗ Build failed — check output above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
