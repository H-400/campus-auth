"""深澜（Srun）门户适配器 —— 本项目验证最充分的一种。

协议（来自对真实门户的抓包与 JS 逆向）：

1. 网关把请求劫持到 `portal.do?wlanuserip=...&wlanacname=...&mac=...&vlan=...`
2. 页面用这些参数请求 `GET /PortalJsonAction.do?...&viewStatus=1`，得到
   `portalconfig`（id / timestamp / uuid）和 `serverForm`（serverip / portalVer）
3. 登录：`GET /quickauth.do?userid=...&passwd=...</...>`，返回 JSON，`code == "0"` 即成功
4. 若门户开 `authByRas`，userid/passwd 先用门户下发的 modulus/publicExponent 做 RSA 加密

注意：这款门户默认把密码明文放在查询串里（HTTPS 都没有），这是厂商设计的问题。
"""

from __future__ import annotations

import socket
from urllib.parse import urlsplit

from ..http import Session, join_url
from ..rsa import encrypt_hex
from .base import Account, AdapterError, LoginResult


def local_ip_for(target: str) -> str:
    """拿到本机访问 target 时使用的出口 IP（就是网关眼里的 wlanuserip）。"""
    host = urlsplit(target).hostname or target
    if not host:
        return ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((host, 80))
            return sock.getsockname()[0]
    except OSError:
        return ""


def fetch_portal_config(session: Session, base: str, params: dict) -> dict:
    """GET /PortalJsonAction.do，拿门户配置；失败返回空 dict（不阻断登录）。"""
    query = {k: v for k, v in params.items() if k.lower() != "viewstatus"}
    query["viewStatus"] = "1"
    try:
        response = session.get(join_url(base, "/PortalJsonAction.do"), params=query)
        if response.status == 200 and response.body.strip().startswith("{"):
            return response.json()
    except Exception:  # noqa: BLE001 - 配置拿不到也能按默认参数登录
        pass
    return {}


def build_login_params(
    portal,
    account: Account,
    *,
    local_ip: str = "",
    mac: str = "",
    portal_config: dict | None = None,
) -> dict:
    """纯函数：参数怎么拼一目了然，也方便单元测试。"""
    config = portal_config or {}
    portal_cfg = config.get("portalconfig") or {}
    server_cfg = config.get("serverForm") or {}
    incoming = portal.params

    fields: dict[str, str] = {
        "userid": account.userid,
        "passwd": account.password,
        "wlanuserip": str(incoming.get("wlanuserip") or local_ip),
        "wlanuseripv6": "",
        "wlanacname": str(incoming.get("wlanacname") or server_cfg.get("servername", "")),
        "wlanacIp": str(
            incoming.get("wlanacip")
            or incoming.get("wlanacIp")
            or server_cfg.get("serverip", "")
        ),
        "ssid": str(incoming.get("ssid", "")),
        "vlan": str(incoming.get("vlan", "")),
        "mac": str(incoming.get("mac") or mac or incoming.get("wlanstamac", "")),
        "version": str(incoming.get("version") or server_cfg.get("portalVer", "0")),
        "portalpageid": str(portal_cfg.get("id", "")),
        "validateCode": "",
        "timestamp": str(portal_cfg.get("timestamp", "")),
        "uuid": str(portal_cfg.get("uuid", "")),
        "portaltype": "",
        "hostname": "",
        "bindCtrlId": "",
        "validateType": "",
        "bindOperatorType": "2",
        "sendFttrNotice": "0",
        "skipTemporaryAccountCheck": "",
        "token3gpp": "",
        "noBindMac": "1",
        "roleGroupId": "",
        "roleClassId": "",
        "testGateWay": "",
        "skipOverTopLimit": "0",
        "time": "",
    }

    rsa_cfg = config.get("rsa") or {}
    if config.get("authByRas") and rsa_cfg.get("modulus"):
        modulus = str(rsa_cfg["modulus"])
        exponent = str(rsa_cfg.get("publicExponent", ""))
        fields["modulus"] = modulus
        fields["userid"] = encrypt_hex(modulus, exponent, fields["userid"])
        fields["passwd"] = encrypt_hex(modulus, exponent, fields["passwd"])

    return fields


class SrunAdapter:
    name = "srun"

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
            raise AdapterError("深澜适配器缺少门户地址（portal.base 或自动发现）")

        config = fetch_portal_config(session, base, portal.params)
        fields = build_login_params(
            portal,
            account,
            local_ip=local_ip_for(base),
            mac=options.get("mac", ""),
            portal_config=config,
        )

        response = session.get(join_url(base, "/quickauth.do"), params=fields)
        body = response.body.strip()
        if body.startswith("(") and body.endswith(")"):
            body = body[1:-1]

        result = LoginResult(ok=False, raw=body)
        try:
            data = response.json() if body.startswith("{") else {}
        except ValueError:
            data = {}
        if data:
            result.code = str(data.get("code", ""))
            result.message = str(data.get("message", ""))
            result.ok = result.code == "0"
            result.extra = {
                "userId": data.get("userId"),
                "groupId": data.get("groupId"),
                "logoutgourl": data.get("logoutgourl"),
            }
        else:
            result.message = f"HTTP {response.status}，响应不是 JSON"
        result.detail = f"quickauth.do code={result.code or '?'} message={result.message}"
        return result
