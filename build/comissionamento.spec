# -*- mode: python ; coding: utf-8 -*-
# PyInstaller — gera build/dist/ComissionamentoLT/ComissionamentoLT.exe
# Uso (na raiz do projeto):  pyinstaller build/comissionamento.spec --noconfirm --clean
import os

RAIZ = os.path.abspath(os.path.join(SPECPATH, ".."))

# Módulos Qt pesados que o programa não usa (reduz o tamanho do .exe)
EXCLUIR = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.Qt3DCore", "PySide6.Qt3DRender",
    "PySide6.Qt3DExtras", "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DAnimation",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQml", "PySide6.QtQuickWidgets",
    "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtBluetooth",
    "PySide6.QtNfc", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtSpatialAudio",
    "PySide6.QtTextToSpeech", "PySide6.QtHttpServer",
    "tkinter", "unittest", "pydoc", "pytest",
]

a = Analysis(
    [os.path.join(RAIZ, "main.py")],
    pathex=[RAIZ],
    binaries=[],
    datas=[(os.path.join(RAIZ, "comissionamento", "resources", "icone.png"),
            "comissionamento/resources")],
    hiddenimports=["PySide6.QtSvg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUIR,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ComissionamentoLT",
    icon=os.path.join(SPECPATH, "icone.ico"),
    version=os.path.join(SPECPATH, "versao_windows.txt"),
    console=False,          # sem janela preta de terminal
    debug=False,
    strip=False,
    upx=False,              # UPX aumenta falsos positivos de antivírus
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ComissionamentoLT",
)
