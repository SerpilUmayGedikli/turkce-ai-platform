# -*- mode: python ; coding: utf-8 -*-
# PyInstaller tarifi: CV Uyarlayıcı masaüstü uygulaması. paketle.ps1 bunu kullanır.
# Yollar bu dosyanın konumuna göre hesaplanır (SPECPATH = uygulama/), proje nereye taşınırsa çalışır.
import os

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

KOK = os.path.dirname(SPECPATH)  # noqa: F821 - PyInstaller tanımlar
U = os.path.join(KOK, "uygulama")

datas = [
    (os.path.join(U, "web"), "web"),
    (os.path.join(U, "simge.ico"), "."),
    (os.path.join(U, "ilan_dugmesi.js"), "."),
    (os.path.join(KOK, "api", "app", "cv", "ornekler"), "app/cv/ornekler"),
]
binaries = []
hiddenimports = ["multipart"]
datas += collect_data_files("docx")
hiddenimports += collect_submodules("app")
hiddenimports += collect_submodules("uvicorn")
for paket in ("fastembed", "onnxruntime", "tokenizers"):
    d, b, h = collect_all(paket)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(U, "masaustu.py")],
    pathex=[os.path.join(KOK, "api")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["gradio", "pandas", "litellm", "matplotlib"],
    noarchive=False,
    optimize=0,
)
# ucrtbase.dll Windows 10/11'de zaten var. Bu bilgisayardaki güvenlik ayarı bu dosyanın kopyalanmasını
# engellediği için (PermissionError, 2026-12-14) paketin dışında bırakılır; uygulama sistemdekini kullanır.
a.binaries = [b for b in a.binaries if "ucrtbase" not in b[0].lower()]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CV Uyarlayici",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(U, "simge.ico")],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="CV Uyarlayici",
)
