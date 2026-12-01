"""适配器基类与公共数据结构。

适配器 = "某个厂商门户的登录协议实现"。新增一所学校的支持，通常是：

1. 能自动识别就用现成适配器（srun / ruijie）；
2. 识别不了就写一个 generic 配置（不用写代码）；
3. 真的遇到新协议，才新写一个 Adapter 子类。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from ..detect import PortalContext
from ..http import Session


@dataclass
class Account:
    userid: str
    password: str


@dataclass
class LoginResult:
    ok: bool
    code: str = ""
    message: str = ""
    raw: str = ""
    detail: str = ""
    extra: dict = field(default_factory=dict)


class AdapterError(RuntimeError):
    """适配器无法完成登录（配置缺失、协议不认识等）。"""


class Adapter(Protocol):
    name: str

    def login(
        self,
        session: Session,
        portal: PortalContext,
        account: Account,
        *,
        options: dict | None = None,
    ) -> LoginResult: ...
