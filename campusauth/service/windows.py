"""Windows 开机自启：用任务计划程序注册"登录后运行一次守护进程"。"""

from __future__ import annotations

import subprocess

from . import windows_task_action

TASK_NAME = "CampusAuthDaemon"


def _action() -> str:
    """任务动作。源码运行是 `python -m campusauth daemon`，打包后是 `campusauth.exe daemon`。"""
    return windows_task_action()


def install(delay: str = "0000:20") -> str:
    """注册计划任务，返回一句人话结果。需要普通用户权限即可。"""
    command = [
        "schtasks",
        "/Create",
        "/TN",
        TASK_NAME,
        "/SC",
        "ONLOGON",
        "/DELAY",
        delay,
        "/TR",
        _action(),
        "/F",
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if completed.returncode != 0:
        return f"注册失败：{(completed.stderr or completed.stdout).strip()}"
    return f"已注册计划任务 {TASK_NAME}（登录后 20 秒启动）"


def uninstall() -> str:
    completed = subprocess.run(
        ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if completed.returncode != 0:
        return f"删除失败：{(completed.stderr or completed.stdout).strip()}"
    return f"已删除计划任务 {TASK_NAME}"


def query() -> str:
    completed = subprocess.run(
        ["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if completed.returncode != 0:
        return "未安装"
    for line in completed.stdout.splitlines():
        if "Status" in line or "状态" in line:
            return line.strip()
    return "已安装"


def describe() -> str:
    return f"Windows 计划任务 {TASK_NAME}: {query()}"
