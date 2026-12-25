# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_submodules

_root = SPECPATH

hiddenimports = []
for _pkg in ("uvicorn", "websockets", "edge_tts", "json_repair", "pystray"):
    try:
        hiddenimports += collect_submodules(_pkg)
    except Exception:
        pass

# 精简版 Python 环境里 PyInstaller 的 hook-tkinter 会判定 “tkinter broken” 并跳过，
# 这里手动把 tkinter 纯 Python 包、_tkinter.pyd、tcl/tk DLL 与脚本库（build/tcltk）打进 _internal。
_tk_datas = []
_tk_binaries = []
try:
    import tkinter as _tkpkg
    import _tkinter as _tkext

    _tk_pkg_dir = os.path.dirname(_tkpkg.__file__)
    _tk_ext_dir = os.path.dirname(_tkext.__file__)
    if os.path.isdir(_tk_pkg_dir):
        _tk_datas.append((_tk_pkg_dir, "tkinter"))
    for _name in ("_tkinter.pyd", "tcl86t.dll", "tk86t.dll"):
        _p = os.path.join(_tk_ext_dir, _name)
        if os.path.isfile(_p):
            _tk_binaries.append((_p, "."))
    for _sub in ("tcl8.6", "tk8.6"):
        _d = os.path.join(_root, "build", "tcltk", _sub)
        if os.path.isdir(_d):
            _tk_datas.append((_d, "tcltk/" + _sub))
except Exception:
    pass

datas = [
    (os.path.join(_root, "static"), "static"),
    (os.path.join(_root, "resource"), "resource"),
    (os.path.join(_root, "web", "prompts"), "web/prompts"),
    (os.path.join(_root, "README.md"), "."),
    (os.path.join(_root, "LICENSE"), "."),
] + _tk_datas
_splash = os.path.join(_root, "build", "splash.png")
if os.path.exists(_splash):
    datas.append((_splash, "."))

a = Analysis(
    [os.path.join(_root, "desktop_launcher.py")],
    pathex=[_root],
    binaries=_tk_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "_pytest", "tests", "matplotlib"],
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
    console=False,
    icon=_icon,
)

# 去掉 hook-imageio_ffmpeg 自动重复带入的 ffmpeg 二进制（启动器已注入 YouChuang/ffmpeg/ffmpeg.exe）
def _is_dup_ff(item):
    dest, src = str(item[0]).lower(), str(item[1]).lower()
    is_img_bin = ("imageio_ffmpeg" in src and src.endswith((".exe", ".bin")))
    is_img_dest = ("imageio_ffmpeg" in dest and dest.endswith((".exe", ".bin")))
    return is_img_bin or is_img_dest

a.binaries = [b for b in a.binaries if not _is_dup_ff(b)]
a.datas = [d for d in a.datas if not _is_dup_ff(d)]

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="YouChuang",
)
