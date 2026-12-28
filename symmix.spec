# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build script: produces the single-file `dist\\Symmix.exe` (no Python required).

Usage (do not run pyinstaller directly; use build_exe.bat, which installs the dependencies and renders the icon first):

    .\\.venv\\Scripts\\python.exe -m PyInstaller --noconfirm --clean symmix.spec

The build produces **one exe**: the Qt DLLs / plugins / Python runtime are all inside; the first launch
unpacks to %TEMP%\\_MEIxxxx first (1-3 seconds; that is normal - see TROUBLESHOOTING T41).
"""
import os

ROOT = os.path.abspath(os.getcwd())

# Keep only the Qt modules the UI actually uses (QtWidgets / QtGui / QtCore + image format plugins).
# Without these exclusions PySide6_WebEngine alone would add 150 MB to the exe - it was installed
# on this machine by something else; this project does not import a single line of it.
EXCLUDES = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtTextToSpeech",
    "PySide6.QtSpatialAudio",
    "PySide6.QtNetworkAuth",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    # heavy third-party dependencies that are commonly pulled in by mistake and are unused here
    "PIL",
    "tkinter",
    "matplotlib",
    "scipy",
    "pandas",
    "pytest",
    "setuptools",
    "pip",
]

a = Analysis(
    ["main.py"],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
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
    name="Symmix",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,              # GUI app: no console window (sys.stdout is None; main.py handles it)
    disable_windowed_traceback=False,   # show the traceback window on a crash instead of dying silently
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "assets", "symmix.ico"),
    version=os.path.join(ROOT, "assets", "version_info.txt"),
)
