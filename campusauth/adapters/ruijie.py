"""锐捷 ePortal 适配器（实验性）。

锐捷在高校里覆盖率也很高，但不同版本参数差异大。本实现按 ePortal 4.x 的常见
形态给出，**没有在真实学校上验证过**，所以在 README 的支持表里标为"实验性"。

欢迎提交你学校抓到的登录请求（脱敏后）来完善它，步骤见 docs/adding-a-school.md。
"""

from __future__ import annotations

import json
import re

from ..http import Session, join_url
from .base import Account, AdapterError, LoginResult

DEFAULT_PATH = "/eportal/portal/login"


def _parse_jsonp(body: str) -> dict:
    """ePortal 常返回 dr1003({...}) 这种 JSONP。"""
    match = re.search(r"\{.*\}", body, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


class RuijieAdapter:
    name = "ruijie"

    def login(
        self,
        session: Session,
        portal,
        account: Account,
        *,
        options: dict | None = None,
    ) -> LoginResult:
        options = options or {}
        base = options.get("portal_base") or portal.base_url
        if not base:
            raise AdapterError("锐捷适配器缺少门户地址")

        incoming = portal.params
        wlan_ip = incoming.get("wlanuserip") or options.get("local_ip", "")
        params = {
            "callback": "dr1003",
            "login_method": options.get("login_method", "1"),
            "user_account": options.get("user_account_template", ",0,{userid}").format(
                userid=account.userid
            ),
            "user_password": account.password,
            "wlan_user_ip": wlan_ip,
            "wlan_user_ipv6": "",
            "wlan_user_mac": options.get("mac", incoming.get("mac", "")),
            "wlan_ac_ip": incoming.get("wlanacip", ""),
            "wlan_ac_name": incoming.get("wlanacname", ""),
            "jsVersion": options.get("js_version", "4.1.3"),
            "terminal_type": options.get("terminal_type", "1"),
            "lang": options.get("lang", "zh-cn"),
            "v": options.get("v", "1000"),
        }
        extra = options.get("extra_params") or {}
        params.update({str(k): str(v) for k, v in extra.items()})

        path = options.get("login_path", DEFAULT_PATH)
        response = session.get(join_url(base, path), params=params)
        data = _parse_jsonp(response.body)

        result = LoginResult(ok=False, raw=response.body)
        if data:
            code = data.get("result", data.get("code", ""))
            result.code = str(code)
            result.message = str(data.get("msg", data.get("message", "")))
            result.ok = result.code in {"1", "0", "200"}
        else:
            result.message = f"HTTP {response.status}，未解析出结果"
        result.detail = f"eportal result={result.code or '?'} message={result.message}"
        return result
