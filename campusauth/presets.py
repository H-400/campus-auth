"""学校预设：把"每所学校不一样的东西"从代码里挪出来。

预设是 TOML，内置在 campusauth/presets/，用户也可以放在
~/.config/campusauth/presets/ 里覆盖同名预设（不修改源码就能适配新学校）。

字段约定见 presets/_template.toml。
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from .config import config_dir


def builtin_dir() -> Path:
    """内置预设目录。

    源码运行时是包目录下的 presets/；用 PyInstaller 打包后源码不在原来位置，
    预设作为数据文件被解压到 sys._MEIPASS（单文件模式）或 exe 同级目录（目录模式），
    所以按"打包位置 → 源码位置"的顺序找，两种形态都能用。
    """
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        candidates.append(Path(meipass) / "campusauth" / "presets")
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "campusauth" / "presets")
    source_dir = Path(__file__).resolve().parent / "presets"
    candidates.append(source_dir)
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return source_dir


def search_dirs() -> list[Path]:
    dirs: list[Path] = []
    user_dir = config_dir() / "presets"
    if user_dir.exists():
        dirs.append(user_dir)
    builtin = builtin_dir()
    if builtin.exists():
        dirs.append(builtin)
    return dirs


def list_presets() -> dict[str, dict]:
    """返回 {预设名: 内容}，用户目录优先。"""
    merged: dict[str, dict] = {}
    for directory in reversed(search_dirs()):
        for path in sorted(directory.glob("*.toml")):
            try:
                merged[path.stem] = tomllib.loads(path.read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError:
                continue
    return merged


def load_preset(name: str) -> dict:
    if not name:
        return {}
    # 允许用户直接写 .toml 路径
    candidate = Path(name)
    if candidate.suffix == ".toml" and candidate.exists():
        return tomllib.loads(candidate.read_text(encoding="utf-8"))
    presets = list_presets()
    if name not in presets:
        raise KeyError(f"找不到预设 {name!r}，可用：{', '.join(sorted(presets)) or '无'}")
    return presets[name]
