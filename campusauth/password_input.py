"""不回显的密码输入。

为什么不用 `getpass`：部分 Windows 终端（尤其是被 cmd 包装、或 stdin 不是
真正的控制台时）会退化成明文回显，还会打印一条 Warning。这里在 Windows 上
直接用 msvcrt 逐字符读取，关掉回显；其他平台继续用 getpass。
"""

from __future__ import annotations

import getpass
import sys


def _read_password_windows(prompt: str) -> str:
    import msvcrt

    sys.stdout.write(prompt)
    sys.stdout.flush()
    chars: list[str] = []
    while True:
        char = msvcrt.getwch()
        if char in ("\r", "\n"):
            break
        if char == "\x08":  # 退格
            if chars:
                chars.pop()
                sys.stdout.write("\b \b")
                sys.stdout.flush()
            continue
        if char == "\x03":  # Ctrl+C
            raise KeyboardInterrupt
        if char == "\x1a":  # Ctrl+Z
            raise EOFError
        chars.append(char)
        sys.stdout.write("*")
        sys.stdout.flush()
    sys.stdout.write("\n")
    sys.stdout.flush()
    return "".join(chars)


def read_password(prompt: str = "密码: ") -> str:
    """优先用控制台级读取，确保任何 Windows 终端下都不回显。"""
    if sys.platform == "win32":
        try:
            return _read_password_windows(prompt)
        except (ImportError, OSError):
            pass  # 没有控制台（例如被重定向）时退回 getpass
    return getpass.getpass(prompt)
