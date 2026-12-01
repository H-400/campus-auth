"""首次安装引导：自动回答"该连哪个网、认证哪个门户"。

原则（很重要）：

- **Wi-Fi 名称**：能自动知道——从当前连接的 SSID、本机保存的配置、预设里读；
- **门户地址**：能自动知道——探测被劫持后的跳转地址，运行时每次现算；
- **账号密码**：永远不能自动知道——必须由用户输入，存进 DPAPI。
  任何"自动猜账号"的设计都是错的（也不安全）。

这个模块把"能自动知道的部分"整理成一个草稿预设，用户只需确认 + 填账号密码。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .config import DEFAULT_PROBE_URLS, config_dir
from .detect import PortalContext, detect_vendor, probe
from .http import Session
from .wifi import local_profiles, wlan_state

#: SSID 末尾的频段/序号标记，用于推导"同系列前缀"
_BAND_SUFFIX = re.compile(r"[-_](2\.4G|5G|6G|5g|2g|2\.4|wifi|WIFI)$")


def default_interface() -> str:
    return "WLAN" if os.name == "nt" else "wlan0"


def guess_wifi_prefix(ssid: str) -> str:
    """从 SSID 推导前缀，例如 CampusNet-A-5G -> CampusNet-。

    推导失败（没有明显频段后缀）时返回空串，宁可不猜，也不乱连。
    """
    if not ssid:
        return ""
    match = _BAND_SUFFIX.search(ssid)
    if not match:
        return ""
    separator = ssid[match.start()]  # '-' 或 '_'
    stripped = ssid[: match.start()]
    if not stripped:
        return ""
    for candidate in ("-", "_"):
        if candidate in stripped:
            return stripped.rsplit(candidate, 1)[0] + candidate
    return stripped + separator


def sanitize_name(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "-", value or "")
    return cleaned.strip("-") or "auto"


def build_preset_text(name: str, ssid: str, vendor: str, interface: str) -> str:
    """生成一份可以直接落盘的预设 TOML。"""
    adapter = vendor if vendor in {"srun", "ruijie"} else "generic"
    prefix = guess_wifi_prefix(ssid)
    profiles = f'["{ssid}"]' if ssid else "[]"
    return (
        "# 由 campusauth scan 自动生成，确认无误后可以改名保留\n"
        f'name = "自动检测：{name}"\n'
        f'adapter = "{adapter}"\n'
        'portal_base = ""          # 留空 = 每次跟随网关跳转自动发现\n'
        'default_userid = ""\n'
        "\n"
        "[network]\n"
        f'interface = "{interface}"\n'
        f"profiles = {profiles}\n"
        f'match = "{prefix}"        # 同系列 SSID 自动发现，留空则只连上面列出的\n'
        "\n"
        "[adapter_options]\n"
        "# generic 适配器需要在这里补充 login_url / fields / success，\n"
        "# 参考 presets/_template.toml 和 docs/adding-a-school.md\n"
    )


@dataclass
class ScanResult:
    interface: str
    ssid: str
    wifi_state: str
    probe_state: str
    portal: PortalContext | None
    vendor: str
    draft_name: str
    draft_path: Path | None


def scan_environment(interface: str | None = None, write_draft: bool = True) -> ScanResult:
    """扫描当前环境，必要时写一份草稿预设到用户配置目录。"""
    interface = interface or default_interface()
    state, ssid = wlan_state(interface)
    session = Session(timeout=8)
    result = probe(session, list(DEFAULT_PROBE_URLS))
    vendor = detect_vendor(result.portal) if result.portal else "generic"

    draft_name = "auto-" + sanitize_name(ssid or "unknown")
    draft_path: Path | None = None
    if write_draft:
        target = config_dir() / "presets" / f"{draft_name}.toml"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(build_preset_text(draft_name, ssid, vendor, interface), encoding="utf-8")
            draft_path = target
        except OSError:
            draft_path = None

    return ScanResult(
        interface=interface,
        ssid=ssid,
        wifi_state=state,
        probe_state=result.state,
        portal=result.portal,
        vendor=vendor,
        draft_name=draft_name,
        draft_path=draft_path,
    )


def available_profiles() -> list[str]:
    """本机保存的 Wi-Fi 配置，给交互提示用。"""
    return local_profiles()
