"""编排层：把探测、Wi-Fi、适配器串成一次完整的"确保在线"。

调用方（CLI / 守护进程）只需要一个函数：ensure_online()。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .adapters import Account, AdapterError, get_adapter, resolve_adapter_name
from .adapters.srun import local_ip_for
from .config import Config
from .detect import PortalContext, ProbeResult, detect_vendor, probe
from .http import Session
from .presets import load_preset
from .wifi import ensure_wifi


@dataclass
class Outcome:
    ok: bool
    action: str  # none / wifi / login / failed
    detail: str


def _preset_options(preset: dict, cfg: Config) -> dict:
    """把预设里的 [adapter_options] 和用户配置合并成适配器参数。"""
    options = dict(preset.get("adapter_options") or {})
    options.setdefault("portal_base", cfg.portal_base or preset.get("portal_base", ""))
    options.setdefault("mac", cfg.mac)
    return options


def _effective_adapter(cfg: Config, preset: dict, portal: PortalContext, page_body: str = "") -> str:
    configured = cfg.adapter or preset.get("adapter", "auto")
    vendor = detect_vendor(portal, page_body)
    return resolve_adapter_name(configured, vendor)


def ensure_online(
    cfg: Config,
    password: str,
    *,
    session: Session | None = None,
    log=print,
    preset: dict | None = None,
    confirm_seconds: int = 20,
) -> Outcome:
    session = session or Session(timeout=cfg.timeout_seconds)
    preset = preset if preset is not None else load_preset(cfg.preset)

    result: ProbeResult = probe(session, cfg.probe_urls)
    if result.state != "online":
        log(f"探测结果: {result.state} ({result.detail})")
    if result.state == "online":
        return Outcome(True, "none", "已经在线")

    # 没网时先把 Wi-Fi 拉起来，再探测一次
    if result.state == "offline":
        if ensure_wifi(cfg, log=log):
            result = probe(session, cfg.probe_urls)
            log(f"连上 Wi-Fi 后探测: {result.state} ({result.detail})")
            if result.state == "online":
                return Outcome(True, "wifi", "连接 Wi-Fi 后已在线")

    portal = result.portal
    if portal is None and cfg.portal_base:
        portal = PortalContext(base_url=cfg.portal_base, raw_url=cfg.portal_base, params={}, source="config")
    if portal is None:
        return Outcome(False, "failed", "没有拿到门户地址（既没有被劫持，也没配置 portal.base）")

    adapter_name = _effective_adapter(cfg, preset, portal)
    adapter = get_adapter(adapter_name, _preset_options(preset, cfg))
    log(f"使用适配器: {adapter_name}，门户: {portal.base_url}")

    try:
        login = adapter.login(session, portal, Account(cfg.userid, password))
    except AdapterError as exc:
        return Outcome(False, "failed", f"适配器错误: {exc}")
    except Exception as exc:  # noqa: BLE001 - 网络异常要变成可读结果
        return Outcome(False, "failed", f"登录请求异常: {type(exc).__name__} {exc}")

    log(f"登录结果: ok={login.ok} {login.detail}")
    if not login.ok:
        return Outcome(False, "failed", f"门户拒绝: {login.message or login.detail}")

    # 认证接口返回成功 ≠ 网络立刻通，轮询确认
    deadline = time.time() + confirm_seconds
    while time.time() < deadline:
        time.sleep(2)
        check = probe(session, cfg.probe_urls)
        if check.state == "online":
            log("已确认恢复上网")
            return Outcome(True, "login", "认证成功并确认在线")

    return Outcome(False, "login", "认证接口返回成功，但探测仍未恢复")


def login_once(cfg: Config, password: str, log=print) -> Outcome:
    """单次执行（给 `campusauth login` 用）。"""
    return ensure_online(cfg, password, log=log)


def adaptive_sleep(seconds: int) -> None:
    time.sleep(max(1, seconds))


def local_ip_hint() -> str:
    """给 doctor 用：本机出口 IP。"""
    return local_ip_for("10.0.0.1")
