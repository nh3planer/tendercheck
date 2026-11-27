# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("lvcheck/assets/ep_logo.png", "lvcheck/assets"),
]
datas += collect_data_files("spellchecker", include_py_files=False)
datas += collect_data_files("docx", include_py_files=False)

hiddenimports = collect_submodules("spellchecker")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "numpy", "pandas", "scipy"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="TenderCheck",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
