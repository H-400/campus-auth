"""自定义（generic）适配器：不写代码，用配置描述你们学校的登录请求。

适合这些情况：
- 门户不是深澜/锐捷，或者厂商被魔改了；
- 你想用浏览器 F12 里复制出来的那条登录请求，直接让工具重放。

配置写在预设的 [adapter_options] 里，例如：

    [adapter_options]
    method = "POST"
    login_url = "{portal_base}/login"
    [adapter_options.fields]
    username = "{userid}"
    password = "{password}"
    ip = "{wlanuserip}"
    [adapter_options.success]
    json_path = "code"
    equals = "0"

可用变量：{portal_base} {userid} {password} {wlanuserip} {wlanacname} {wlanacip}
         {mac} {vlan} {ssid} {version}
"""

from __future__ import annotations

from ..http import Session, join_url
from .base import Account, AdapterError, LoginResult

_SUPPORTED_VARS = {
    "portal_base",
    "userid",
    "password",
    "wlanuserip",
    "wlanacname",
    "wlanacip",
    "mac",
    "vlan",
    "ssid",
    "version",
}


class _Vars(dict):
    """缺变量时给空串，避免 KeyError 把用户吓到。"""

    def __missing__(self, key):  # noqa: D105
        return ""


def _format(template: str, variables: dict) -> str:
    return str(template).format_map(_Vars(variables))


def _lookup(data, path: str):
    current = data
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


class GenericAdapter:
    name = "generic"

    def __init__(self, spec: dict | None = None) -> None:
        self.spec = spec or {}

    def login(
        self,
        session: Session,
        portal,
        account: Account,
        *,
        options: dict | None = None,
    ) -> LoginResult:
        spec = {**self.spec, **(options or {})}
        base = spec.get("portal_base") or portal.base_url
        login_url = spec.get("login_url") or ""
        if not login_url:
            raise AdapterError(
                "generic 适配器需要 login_url。参考 presets/_template.toml 里的示例。"
            )
        if login_url.startswith("/"):
            login_url = join_url(base, login_url)

        variables = {
            "portal_base": base,
            "userid": account.userid,
            "password": account.password,
            "wlanuserip": portal.params.get("wlanuserip", ""),
            "wlanacname": portal.params.get("wlanacname", ""),
            "wlanacip": portal.params.get("wlanacip", portal.params.get("wlanacIp", "")),
            "mac": portal.params.get("mac", spec.get("mac", "")),
            "vlan": portal.params.get("vlan", ""),
            "ssid": portal.params.get("ssid", ""),
            "version": portal.params.get("version", "0"),
        }
        url = _format(login_url, variables)

        field_map = spec.get("fields") or {"userid": "{userid}", "passwd": "{password}"}
        payload = {key: _format(value, variables) for key, value in field_map.items()}
        headers = {str(k): str(v) for k, v in (spec.get("headers") or {}).items()}
        method = str(spec.get("method", "POST")).upper()

        if method == "POST":
            response = session.post(url, data=payload, headers=headers)
        else:
            response = session.get(url, params=payload, headers=headers)

        success = spec.get("success") or {}
        ok = False
        if success.get("json_path"):
            try:
                data = response.json()
            except ValueError:
                data = {}
            actual = _lookup(data, str(success["json_path"]))
            ok = str(actual) == str(success.get("equals", "0"))
        elif success.get("regex"):
            import re

            ok = bool(re.search(str(success["regex"]), response.body))
        else:
            ok = 200 <= response.status < 300

        message = response.body[:200]
        return LoginResult(
            ok=ok,
            code=str(response.status),
            message=message,
            raw=response.body,
            detail=f"{method} {url} -> HTTP {response.status} ok={ok}",
        )
