# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_submodules

_root = SPECPATH

hiddenimports = []
for _pkg in ("uvicorn", "websockets", "edge_tts", "json_repair"):
    try:
        hiddenimports += collect_submodules(_pkg)
    except Exception:
        pass

datas = [
    (os.path.join(_root, "static"), "static"),
    (os.path.join(_root, "resource"), "resource"),
    (os.path.join(_root, "web", "prompts"), "web/prompts"),
    (os.path.join(_root, "README.md"), "."),
    (os.path.join(_root, "LICENSE"), "."),
]

a = Analysis(
    [os.path.join(_root, "desktop_launcher.py")],
    pathex=[_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "_pytest", "tests", "matplotlib", "tkinter"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

_icon_path = os.path.join(_root, "build", "youChuang.ico")
_icon = _icon_path if os.path.exists(_icon_path) else None

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YouChuang",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=_icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="YouChuang",
)
