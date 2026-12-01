"""网络状态探测：这次到底是"真在线"，还是被校园网关拦住了？

判断方法（captive portal detection 的标准做法）：
- 访问一个"干净的 204 地址"。真在线会得到 204；被网关拦截时会被 302/200 到认证页。
- 302：读 Location。
- 200 + 自动跳转脚本：读 body 里的 location.replace / meta refresh（国内网关常见的骚操作）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

from .http import Session

#: 这些参数出现，基本可以确定是接入了"认证网关"
PORTAL_PARAMS = {
    "wlanuserip",
    "wlanacname",
    "wlanacip",
    "wlanacIp",  # 有的厂商大小写混用
    "mac",
    "vlan",
    "wlanstamac",
    "usermac",
    "ssid",
}


@dataclass
class PortalContext:
    """一次"被拦截"里解出来的认证上下文。"""

    base_url: str  # 门户根地址，例如 http://10.0.0.1
    raw_url: str  # 网关跳转的完整 URL
    params: dict[str, str]  # wlanuserip / wlanacname / mac / vlan ...
    source: str = "redirect"  # redirect / body / fallback


@dataclass
class ProbeResult:
    state: str  # online / captive / offline
    detail: str
    portal: PortalContext | None = None


def base_of(url: str) -> str:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return ""
    return f"{parts.scheme}://{parts.netloc}"


def parse_portal_url(url: str, source: str = "redirect") -> PortalContext | None:
    """从网关给的 URL 里提取门户根地址和认证参数。"""
    if not url:
        return None
    parts = urlsplit(url)
    params = {k: v for k, v in parse_qsl(parts.query, keep_blank_values=True)}
    base = base_of(url)
    if not base:
        return None
    return PortalContext(base_url=base, raw_url=url, params=params, source=source)


def portal_url_from_body(body: str) -> str:
    """从"200 但内容是一段自动跳转 HTML"里挖出目标 URL。"""
    if not body:
        return ""
    patterns = [
        r'location\.replace\(\s*["\']([^"\']+)["\']',
        r'location\.href\s*=\s*["\']([^"\']+)["\']',
        r'window\.location\s*=\s*["\']([^"\']+)["\']',
        r'content\s*=\s*["\']\s*\d+\s*;\s*url=([^"\']+)["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, body, re.IGNORECASE)
        if match:
            return match.group(1)
    return ""


def looks_like_portal(url: str, params: dict[str, str]) -> bool:
    if params and PORTAL_PARAMS & set(params):
        return True
    lowered = url.lower()
    return any(token in lowered for token in ("portal", "login", "auth", "eportal", "srun"))


def probe(session: Session, probe_urls: list[str]) -> ProbeResult:
    """依次访问探测地址，返回在线/被拦截/离线。"""
    details: list[str] = []
    for url in probe_urls:
        try:
            response = session.get(url, allow_redirects=False)
        except Exception as exc:  # noqa: BLE001 - 网络错误种类太多，统一记录
            details.append(f"{url}: {type(exc).__name__} {exc}")
            continue

        if response.status == 204:
            return ProbeResult("online", f"{url} -> 204")

        if 300 <= response.status < 400 and response.location:
            portal = parse_portal_url(response.location)
            if portal:
                return ProbeResult("captive", f"{url} -> {response.status} {response.location}", portal)

        if response.status == 200:
            target = portal_url_from_body(response.body)
            portal = parse_portal_url(target, source="body") if target else None
            if portal:
                return ProbeResult("captive", f"{url} -> 200 自动跳转 {target}", portal)
            if "generate_204" in url and not response.body.strip():
                return ProbeResult("online", f"{url} -> 200 空响应")
            if "connecttest" in url and "Microsoft Connect Test" in response.body:
                return ProbeResult("online", f"{url} -> 200 Connect Test")
            if "<html" in response.body.lower():
                details.append(f"{url}: 200 返回了 HTML，但没有跳转地址")

        details.append(f"{url}: HTTP {response.status}")
    return ProbeResult("offline", "; ".join(details) or "所有探测地址都失败")


def detect_vendor(portal: PortalContext | None, page_body: str = "") -> str:
    """根据 URL 和页面内容猜门户厂商。适配器可以自己覆盖这个判断。"""
    if portal is None:
        return "generic"
    haystack = f"{portal.raw_url}\n{page_body}".lower()
    if "quickauth" in haystack or "portaljsonaction" in haystack:
        return "srun"
    if "eportal" in haystack or "ruijie" in haystack:
        return "ruijie"
    if "drcom" in haystack or "dr.com" in haystack:
        return "ruijie"
    return "generic"
