# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['flasher.py'],
    pathex=[],
    binaries=[],
    datas=[('core', 'core'), ('firmware', 'firmware'), ('LICENSE', '.'), ('COMMERCIAL_LICENSE.md', '.')],
    hiddenimports=['serial.tools.list_ports', 'serial.tools.list_ports_windows', 'tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'queue'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AQPU_Flasher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
