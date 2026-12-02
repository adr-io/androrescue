# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-Spezifikation für AndroRescue.

Linux   → dist/AndroRescue/AndroRescue           (onedir, für die AppImage-Paketierung)
Windows → dist/AndroRescue.exe                   (Einzeldatei, GUI ohne Konsole)
          dist/AndroRescue-CLI.exe               (Einzeldatei, Konsole für die Kommandozeile)
"""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ENTRY = ROOT / "packaging" / "entrypoint.py"
ICON_PNG = ROOT / "assets" / "androrescue.png"
ICON_ICO = ROOT / "assets" / "androrescue.ico"
ICON = ICON_ICO if sys.platform.startswith("win") and ICON_ICO.is_file() else ICON_PNG

datas = []
if (ROOT / "assets").is_dir():
    datas.append((str(ROOT / "assets"), "assets"))
if (ROOT / "README.md").is_file():
    datas.append((str(ROOT / "README.md"), "."))
if (ROOT / "LICENSE").is_file():
    datas.append((str(ROOT / "LICENSE"), "."))

a = Analysis(
    [str(ENTRY)],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "tkinter",
        "tkinter.ttk",
        "tkinter.filedialog",
        "tkinter.messagebox",
        "tkinter.font",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "numpy", "PIL", "setuptools", "pip"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

if sys.platform.startswith("win"):
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="AndroRescue",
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
        icon=str(ICON),
    )
    exe_cli = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="AndroRescue-CLI",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=True,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(ICON),
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="AndroRescue",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(ICON),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="AndroRescue",
    )
