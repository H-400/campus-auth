"""Linux 开机自启：systemd 用户单元。"""

from __future__ import annotations

import subprocess
from pathlib import Path

from . import systemd_exec_start

UNIT_NAME = "campusauth.service"


def _unit_path() -> Path:
    import os

    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "systemd" / "user" / UNIT_NAME


def install() -> str:
    target = _unit_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "[Unit]\n"
        "Description=Campus network auto authentication\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n"
        "\n"
        "[Service]\n"
        f"ExecStart={systemd_exec_start()}\n"
        "Restart=on-failure\n"
        "RestartSec=30\n"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n",
        encoding="utf-8",
    )
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "enable", "--now", UNIT_NAME], check=False)
    return f"已写入 {target} 并启用 systemd 用户服务"


def uninstall() -> str:
    subprocess.run(["systemctl", "--user", "disable", "--now", UNIT_NAME], check=False)
    target = _unit_path()
    if target.exists():
        target.unlink()
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    return "已停用并删除 systemd 用户服务"


def query() -> str:
    completed = subprocess.run(
        ["systemctl", "--user", "is-active", UNIT_NAME],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (completed.stdout or completed.stderr).strip() or "unknown"


def describe() -> str:
    return f"systemd 用户服务 {UNIT_NAME}: {query()}"
