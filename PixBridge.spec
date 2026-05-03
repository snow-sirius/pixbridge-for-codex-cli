# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:\\codes\\202603\\tool12\\main.py'],
    pathex=['D:\\codes\\202603\\tool12'],
    binaries=[],
    datas=[('D:\\codes\\202603\\tool12\\img\\\\logo.png', 'img')],
    hiddenimports=[],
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
    name='PixBridge',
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
    icon=['D:\\codes\\202603\\tool12\\img\\logo.ico'],
)
