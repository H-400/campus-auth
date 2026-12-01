"""密码存储。

安全模型（重要，README 和 docs/architecture.md 会解释）：

- Windows：用 DPAPI（CryptProtectData）加密，密文只有**当前 Windows 用户**能解开。
  别的用户/拷走文件都解不开，这是 Windows 上唯一"无需额外依赖"的正经方案。
- Linux / macOS：没有系统级等价物，退化成 0600 权限的本地文件（只防其他用户读），
  并在文档里明确说明它不是加密。想要更强可以用环境变量 CAMPUSAUTH_PASSWORD。

优先级：环境变量 > 加密文件。
"""

from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from .config import credentials_path

ENV_VAR = "CAMPUSAUTH_PASSWORD"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, decrypt: bool) -> bytes:
    """调用 Windows DPAPI。data 是明文或密文，返回相反形态。"""
    buffer = ctypes.create_string_buffer(data, len(data))
    blob_in = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    if decrypt:
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
    else:
        ok = crypt32.CryptProtectData(
            ctypes.byref(blob_in), "campusauth", None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
    if not ok:
        raise OSError(ctypes.get_last_error(), "DPAPI 调用失败")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def save_password(password: str) -> Path:
    target = credentials_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = password.encode("utf-8")
    if os.name == "nt":
        payload = b"DPAPI:" + _dpapi(raw, decrypt=False)
    else:
        payload = b"PLAIN:" + raw  # 靠 0600 权限保护
    target.write_bytes(base64.b64encode(payload))
    if os.name != "nt":
        target.chmod(0o600)
    return target


def load_password() -> str | None:
    env = os.environ.get(ENV_VAR)
    if env:
        return env
    target = credentials_path()
    if not target.exists():
        return None
    payload = base64.b64decode(target.read_bytes())
    if payload.startswith(b"DPAPI:"):
        if os.name != "nt":
            raise RuntimeError("这台机器不是 Windows，无法解开 DPAPI 凭据")
        return _dpapi(payload[len(b"DPAPI:"):], decrypt=True).decode("utf-8")
    if payload.startswith(b"PLAIN:"):
        return payload[len(b"PLAIN:"):].decode("utf-8")
    raise RuntimeError("凭据文件格式无法识别，请重新运行 campusauth setup")


def clear_password() -> bool:
    target = credentials_path()
    if target.exists():
        target.unlink()
        return True
    return False


def password_source() -> str:
    if os.environ.get(ENV_VAR):
        return f"环境变量 {ENV_VAR}"
    if credentials_path().exists():
        return str(credentials_path())
    return "未配置"
