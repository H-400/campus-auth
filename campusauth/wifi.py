"""Wi-Fi 层：开机时网络不一定自动连上，这一步负责把链路拉起来。

Windows 用 netsh，Linux 用 nmcli，macOS 暂不支持自动连（会明确报错而不是装死）。
"""

from __future__ import annotations

import os
import re
import subprocess
import time

from .adapters.srun import local_ip_for


def _run(command: list[str]) -> str:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="replace",
        )
        return completed.stdout + completed.stderr
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_netsh_interfaces(text: str) -> list[str]:
    """从 `netsh wlan show interfaces` 输出里解析无线网卡名。"""
    names: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s*(?:Name|名称)\s*:\s*(.+)$", line)
        if match:
            name = match.group(1).strip()
            if name and name not in names:
                names.append(name)
    return names


def list_interfaces() -> list[str]:
    """列出本机无线网卡名（Windows: WLAN / Wi-Fi ...；Linux: wlan0 ...）。"""
    if os.name == "nt":
        return parse_netsh_interfaces(_run(["netsh", "wlan", "show", "interfaces"]))
    output = _run(["nmcli", "-t", "-f", "DEVICE,TYPE", "device", "status"])
    names = []
    for line in output.splitlines():
        parts = line.split(":")
        if len(parts) == 2 and parts[1] == "wifi":
            names.append(parts[0])
    return names


def wlan_state(interface: str = "WLAN") -> tuple[str, str]:
    """返回 (状态, SSID)。状态形如 connected / disconnected / 空字符串（未知）。"""
    if os.name == "nt":
        output = _run(["netsh", "wlan", "show", "interfaces"])
        state = re.search(r"(?:State|状态)\s*:\s*(\S+)", output)
        ssid = re.search(r"^\s*SSID\s*:\s*(.+)$", output, re.MULTILINE)
        return (state.group(1) if state else "", ssid.group(1).strip() if ssid else "")
    if os.uname().sysname == "Darwin":  # type: ignore[attr-defined]
        output = _run(["airport", "-I"])
        state = "connected" if "state: running" in output else ""
        ssid = re.search(r"SSID:\s*(.+)", output)
        return (state, ssid.group(1).strip() if ssid else "")
    output = _run(["nmcli", "-t", "-f", "device,state", "device", "status"])
    for line in output.splitlines():
        if interface in line and "connected" in line:
            output2 = _run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"])
            for row in output2.splitlines():
                if row.startswith("yes:"):
                    return ("connected", row.split(":", 1)[1])
    return ("", "")


def local_profiles() -> list[str]:
    """列出本机保存的 Wi-Fi 配置名（Windows / Linux）。"""
    if os.name == "nt":
        output = _run(["netsh", "wlan", "show", "profiles"])
        return re.findall(r"^\s*(?:All User Profile|所有用户配置文件)\s*:\s*(.+)$", output, re.MULTILINE)
    output = _run(["nmcli", "-t", "-f", "NAME", "connection", "show"])
    return [line for line in output.splitlines() if line]


def connect(profile: str, interface: str = "WLAN") -> bool:
    if os.name == "nt":
        output = _run(["netsh", "wlan", "connect", f"name={profile}", f"interface={interface}"])
        return "completed successfully" in output.lower() or "成功" in output
    if os.uname().sysname == "Darwin":  # type: ignore[attr-defined]
        return False
    output = _run(["nmcli", "device", "wifi", "connect", profile])
    return "successfully" in output.lower()


def candidate_profiles(cfg) -> list[str]:
    """配置里的 SSID + 按前缀自动发现的本机配置（去重、保序）。"""
    candidates = list(cfg.wifi_profiles)
    if cfg.wifi_match:
        for name in local_profiles():
            if cfg.wifi_match in name and name not in candidates:
                candidates.append(name)
    return candidates


def ensure_wifi(cfg, log=print, timeout_per_profile: int = 16) -> bool:
    """把 Wi-Fi 拉起来。已经是"连上且有正常 IP"就直接返回。"""
    state, ssid = wlan_state(cfg.interface)
    ip = local_ip_for("10.0.0.1")  # 不需要真连通，只为拿本机出口 IP
    if state == "connected" and ip and not ip.startswith("169.254."):
        log(f"Wi-Fi 已连接: {ssid or '?'} ({ip})")
        return True

    candidates = candidate_profiles(cfg)
    if not candidates:
        log("没有配置任何 Wi-Fi 名称，跳过自动连接")
        return False

    log(f"Wi-Fi 未就绪（state={state or '?'}），依次尝试: {', '.join(candidates)}")
    for profile in candidates:
        if not connect(profile, cfg.interface):
            log(f"  发送连接请求失败: {profile}")
            continue
        deadline = time.time() + timeout_per_profile
        while time.time() < deadline:
            time.sleep(2)
            state, ssid = wlan_state(cfg.interface)
            ip = local_ip_for("10.0.0.1")
            if state == "connected" and ip and not ip.startswith("169.254."):
                log(f"Wi-Fi 已连接: {ssid} ({ip})")
                return True
        log(f"  {timeout_per_profile} 秒内没拿到有效 IP: {profile}")
    log("Wi-Fi 自动连接失败（不在覆盖范围、网卡禁用或飞行模式）")
    return False
