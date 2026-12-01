"""把 exe 和中文《使用说明.txt》打成一个发布用 zip。

为什么不用 PowerShell 直接上传两个文件：

1. Windows 上的 PowerShell 5.1 读 UTF-8（无 BOM）脚本时会按 ANSI/GBK 解码，
   脚本里写的 `使用说明.txt` 到运行时可能变成乱码，`Copy-Item` 就找不到文件；
2. GitHub 的 release 附件名对非 ASCII 不友好 —— 实测中文文件名会被上传成 `default.txt`，
   只把 label 设成中文。用 ASCII 名（`campusauth-v0.1.0-win64.zip`）最稳，
   中文文件名放在 zip 内部（zip 规范支持 UTF-8 名字，解压后仍是《使用说明.txt》）。

Python 源码固定按 UTF-8 读取，所以这里写中文路径是安全的。

用法：python packaging/make_release.py v0.1.0
产物：dist/campusauth-v0.1.0-win64.zip
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

DIST = Path("dist")
EXE = DIST / "campusauth.exe"
DOCS = Path("packaging") / "使用说明.txt"
DOCS_IN_ZIP = "使用说明.txt"


def _print(text: str) -> None:
    """CI 上的陷阱：GitHub Actions 的 Windows runner 里 sys.stdout 是 cp1252/cp437，
    直接 print 中文会抛 UnicodeEncodeError，整个步骤以 1 秒失败收场。
    这里强制按 UTF-8 输出（非 UTF-8 终端时降级成替换符，至少不会崩）。
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(text)


def main(tag: str) -> int:
    if not EXE.is_file():
        raise SystemExit(f"没找到 {EXE}，先跑 PyInstaller")
    if not DOCS.is_file():
        raise SystemExit(f"没找到 {DOCS}")

    target = DIST / f"campusauth-{tag}-win64.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(EXE, "campusauth.exe")
        archive.write(DOCS, DOCS_IN_ZIP)

    size = target.stat().st_size / 1024 / 1024
    _print(f"已生成 {target}（{size:.2f} MB，内含 campusauth.exe + {DOCS_IN_ZIP}）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "v0.0.0"))
