"""适配器注册表。"""

from __future__ import annotations

from .base import Account, Adapter, AdapterError, LoginResult
from .generic import GenericAdapter
from .ruijie import RuijieAdapter
from .srun import SrunAdapter

__all__ = [
    "ADAPTER_NAMES",
    "Account",
    "Adapter",
    "AdapterError",
    "GenericAdapter",
    "LoginResult",
    "RuijieAdapter",
    "SrunAdapter",
    "get_adapter",
    "resolve_adapter_name",
]

ADAPTER_NAMES = ("srun", "ruijie", "generic")


def get_adapter(name: str, options: dict | None = None):
    """按名字构造适配器实例。"""
    name = (name or "auto").lower()
    if name == "srun":
        return SrunAdapter()
    if name == "ruijie":
        return RuijieAdapter()
    if name == "generic":
        return GenericAdapter(options)
    raise AdapterError(f"未知适配器 {name!r}，可选：{', '.join(ADAPTER_NAMES)}")


def resolve_adapter_name(configured: str, vendor: str) -> str:
    """auto 时用探测得到的厂商；否则尊重用户配置。"""
    if configured and configured.lower() != "auto":
        return configured.lower()
    return vendor
