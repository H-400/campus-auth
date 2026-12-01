"""用户配置：读写 ~/.config/campusauth/config.toml（Windows 在 %APPDATA%）。

设计原则：
- 配置文件只放"非敏感 + 因学校而异"的东西（账号、门户地址、Wi-Fi 名称）。
- 密码永远不进 config.toml，由 credentials.py 单独加密保存。
- 没有第三方依赖，Python 3.11+ 自带 tomllib 负责读，写入用本项目的小序列化器。
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "campusauth"

DEFAULT_PROBE_URLS = (
    "http://connect.rom.miui.com/generate_204",
    "http://www.msftconnecttest.com/connecttest.txt",
)


def config_dir() -> Path:
    """配置目录：Windows 用 %APPDATA%，其他系统用 XDG。

    支持环境变量 CAMPUSAUTH_CONFIG 覆盖，用于：
    - 多账号/多网络隔离；
    - 演示、测试时不污染真实配置。
    """
    override = os.environ.get("CAMPUSAUTH_CONFIG")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.toml"


def credentials_path() -> Path:
    return config_dir() / "credentials.dat"


def log_path() -> Path:
    return config_dir() / "campusauth.log"


@dataclass
class Config:
    """一份用户配置。字段和 TOML 里的表一一对应，见 to_toml()。"""

    userid: str = ""
    portal_base: str = ""
    adapter: str = "auto"
    preset: str = ""
    interface: str = "WLAN"
    wifi_profiles: list[str] = field(default_factory=list)
    wifi_match: str = ""
    mac: str = ""
    interval_seconds: int = 20
    timeout_seconds: int = 8
    probe_urls: list[str] = field(default_factory=lambda: list(DEFAULT_PROBE_URLS))

    # ---------- 序列化 ----------

    def to_toml(self) -> str:
        lines = [
            "# campusauth 配置（密码不在这里，见 credentials.dat）",
            "",
            "[account]",
            f'userid = "{_escape(self.userid)}"',
            "",
            "[portal]",
            f'base = "{_escape(self.portal_base)}"   # 留空表示自动发现',
            f'adapter = "{_escape(self.adapter)}"    # auto / srun / ruijie / generic',
            f'preset = "{_escape(self.preset)}"      # presets/ 里的学校配置名',
            "",
            "[network]",
            f'interface = "{_escape(self.interface)}"',
            f"profiles = {_toml_array(self.wifi_profiles)}",
            f'match = "{_escape(self.wifi_match)}"',
            f'mac = "{_escape(self.mac)}"',
            "",
            "[service]",
            f"interval_seconds = {int(self.interval_seconds)}",
            f"timeout_seconds = {int(self.timeout_seconds)}",
            "",
            "[probe]",
            f"urls = {_toml_array(self.probe_urls)}",
            "",
        ]
        return "\n".join(lines)

    def save(self, path: Path | None = None) -> Path:
        target = path or config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_toml(), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        target = path or config_path()
        if not target.exists():
            raise FileNotFoundError(f"配置文件不存在：{target}，请先运行 campusauth setup")
        data = tomllib.loads(target.read_text(encoding="utf-8"))
        account = data.get("account", {})
        portal = data.get("portal", {})
        network = data.get("network", {})
        service = data.get("service", {})
        probe = data.get("probe", {})
        return cls(
            userid=str(account.get("userid", "")),
            portal_base=str(portal.get("base", "")),
            adapter=str(portal.get("adapter", "auto")),
            preset=str(portal.get("preset", "")),
            interface=str(network.get("interface", "WLAN")),
            wifi_profiles=[str(x) for x in network.get("profiles", [])],
            wifi_match=str(network.get("match", "")),
            mac=str(network.get("mac", "")),
            interval_seconds=int(service.get("interval_seconds", 20)),
            timeout_seconds=int(service.get("timeout_seconds", 8)),
            probe_urls=[str(x) for x in probe.get("urls", DEFAULT_PROBE_URLS)],
        )


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _toml_array(values: list[str]) -> str:
    inner = ", ".join(f'"{_escape(str(v))}"' for v in values)
    return f"[{inner}]"
