# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：把整个项目折成一个不需要 Python 的 campusauth.exe。

用法（在仓库根目录）：

    python -m PyInstaller packaging/campusauth.spec --noconfirm

默认产出单文件 ``dist/campusauth.exe``（目标机器什么都不用装）。
想产出"文件夹 + exe"（启动快一点、被杀软误杀的几率低一点）：

    $env:CAMPUSAUTH_ONEDIR = "1"
    python -m PyInstaller packaging/campusauth.spec --noconfirm

注意：预设 TOML 是数据文件，源码里用 ``Path(__file__).parent`` 定位，
所以必须按 ``campusauth/presets`` 的相对路径塞进包里，否则打包后选不到学校预设。
"""

import os
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ONEDIR = os.environ.get("CAMPUSAUTH_ONEDIR") == "1"

datas = [
    (str(ROOT / "campusauth" / "presets"), "campusauth/presets"),
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    # service/__init__.py 里的 import 是延迟导入，显式列出来更保险
    hiddenimports=[
        "campusauth.service.windows",
        "campusauth.service.linux",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 这些在运行期用不到，排掉能少几 MB
    excludes=["tkinter", "pytest", "ruff", "_pytest", "pydoc_data", "unittest"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

common = dict(
    name="campusauth",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# version 资源只有 Windows 的 exe 支持，其他平台不传
if sys.platform == "win32":
    common["version"] = str(Path(SPECPATH) / "version_info.txt")

if ONEDIR:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        **common,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="campusauth",
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        runtime_tmpdir=None,
        **common,
    )
