"""按操作系统选择自启动后端，并提供"怎么启动守护进程"的唯一答案。

自启动注册的是"一条命令"。源码运行时那条命令是 `python -m campusauth daemon`；
用 PyInstaller 打包成 campusauth.exe 之后，sys.executable 本身就是程序，
再拼上 `-m campusauth` 会变成非法参数——所以命令必须由这里统一生成，而不是各后端自己拼。
"""

from __future__ import annotations

import os
import subprocess
import sys


def is_frozen() -> bool:
    """当前是不是打包后的可执行文件（PyInstaller / Nuitka / cx_Freeze 都设这个属性）。"""
    return bool(getattr(sys, "frozen", False))


def daemon_command() -> list[str]:
    """启动守护进程的 argv。"""
    if is_frozen():
        return [sys.executable, "daemon"]
    return [sys.executable, "-m", "campusauth", "daemon"]


def windows_task_action() -> str:
    """schtasks /TR 需要的命令行字符串（Windows 引号规则）。"""
    return subprocess.list2cmdline(daemon_command())


def _systemd_quote(value: str) -> str:
    """按 systemd.syntax(7) 的规则给一个参数加引号（能不加就不加，读起来更像人写的）。

    和 shell 不一样：systemd 在双引号里做 C 风格反转义，且 `%` 是 specifier
    （要写成 `%%`）。跟着它自己的规则走，路径带空格/反斜杠也不会被拆错。
    """
    if not any(ch in value for ch in ' \t"\\%'):
        return value
    escaped = value.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def systemd_exec_start() -> str:
    """systemd ExecStart= 需要的命令行字符串（不能直接套 subprocess/shell）。"""
    return " ".join(_systemd_quote(part) for part in daemon_command())


def backend():
    if os.name == "nt":
        from . import windows

        return windows
    if os.uname().sysname == "Linux":  # type: ignore[attr-defined]
        from . import linux

        return linux
    return None
