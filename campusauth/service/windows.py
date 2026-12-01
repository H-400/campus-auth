"""Windows 开机自启。

两条路，按"要不要管理员"排序：

1. **计划任务**（schtasks）：最规范，会出现在"任务计划程序"里，
   但 `schtasks /create /sc ONLOGON` 需要管理员权限，普通用户会得到「拒绝访问」。
2. **启动文件夹**（`%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup`）：
   **不需要任何权限**，登录后由资源管理器拉起；用一个 VBS 包一层，
   就能以隐藏窗口的方式启动守护进程（不闪控制台）。效果和"登录时触发"一致。

所以 install() 先试 1，被拒就自动退到 2；uninstall() 两条路都清理，
doctor/status 会告诉你当前实际是哪一种。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import daemon_command, windows_task_action

TASK_NAME = "CampusAuthDaemon"
LAUNCHER_NAME = "campusauth-daemon.vbs"


def _action() -> str:
    """任务动作。源码运行是 `python -m campusauth daemon`，打包后是 `campusauth.exe daemon`。"""
    return windows_task_action()


# ---------------------------------------------------------------- 计划任务


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), capture_output=True, text=True, timeout=30)


def install_task(delay: str = "0000:20") -> tuple[bool, str]:
    """注册计划任务。返回 (是否成功, 失败原因)。"""
    completed = _run(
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
    )
    if completed.returncode != 0:
        return False, (completed.stderr or completed.stdout).strip()
    return True, ""


def remove_task() -> bool:
    return _run("schtasks", "/Delete", "/TN", TASK_NAME, "/F").returncode == 0


def query_task() -> str:
    completed = _run("schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST")
    if completed.returncode != 0:
        return ""
    for line in completed.stdout.splitlines():
        if "Status" in line or "状态" in line:
            return line.strip()
    return "已安装"


# ---------------------------------------------------------------- 启动文件夹


def startup_dir() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
    return Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def launcher_path(startup: Path | None = None) -> Path:
    return (startup or startup_dir()) / LAUNCHER_NAME


def run_line() -> str:
    """VBS 里 `shell.Run` 用的命令行。

    不能直接复用 schtasks 的那份：`subprocess.list2cmdline` 遇到没有空格的路径就不加引号，
    而 WScript.Shell.Run 拿到 `C:\\a\\b.exe daemon` 时会去查找一个名叫
    "b.exe daemon" 的程序。所以 exe 路径永远加引号，参数原样接在后面。
    """
    command = daemon_command()
    return " ".join([f'"{command[0]}"', *command[1:]])


def launcher_text() -> str:
    """VBS：隐藏窗口启动守护进程。

    VBS 字符串里的双引号要写成两个，所以先把命令自身的引号翻倍。
    文件用 UTF-16 存（Windows Script Host 认 BOM），中英文路径都不会乱码。
    """
    escaped = run_line().replace('"', '""')
    return (
        "' 由 campusauth 自动生成：登录后在后台启动校园网认证守护进程（无窗口）。\n"
        "' 不想让它自启：campusauth uninstall-service，或直接删掉本文件。\n"
        "Set shell = CreateObject(\"WScript.Shell\")\n"
        f'shell.Run "{escaped}", 0, False\n'
    )


def write_launcher(startup: Path | None = None) -> Path | None:
    target = launcher_path(startup)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(launcher_text(), encoding="utf-16")
    except OSError:
        return None
    return target


def remove_launcher(startup: Path | None = None) -> bool:
    target = launcher_path(startup)
    try:
        if target.exists():
            target.unlink()
            return True
    except OSError:
        return False
    return False


# ---------------------------------------------------------------- 对外接口


def install(delay: str = "0000:20", startup: Path | None = None) -> str:
    """装开机自启：能用计划任务就用，普通用户权限下自动退到启动文件夹。"""
    ok, reason = install_task(delay)
    if ok:
        remove_launcher(startup)  # 避免两条路同时生效，登录后起两个守护进程
        return f"已注册计划任务 {TASK_NAME}（登录后 20 秒启动）"

    target = write_launcher(startup)
    if target is None:
        return f"注册失败：{reason}\n启动文件夹也写不进去，请把上面的错误反馈给维护者。"

    return (
        f"计划任务需要管理员权限（{reason}），已自动改用「启动文件夹」方式：\n"
        f"  {target}\n"
        f"下次登录 Windows 会在后台自动启动，不会弹窗口。\n"
        f"想改成计划任务：右键 exe → 以管理员身份运行 → 再选 6（可选，效果一样）。"
    )


def uninstall(startup: Path | None = None) -> str:
    notes: list[str] = []
    if remove_task():
        notes.append(f"已删除计划任务 {TASK_NAME}")
    if remove_launcher(startup):
        notes.append("已删除启动文件夹里的自启动项")
    if not notes:
        return "没有找到开机自启项（可能已经手动删掉了）"
    return "；".join(notes)


def query() -> str:
    status = query_task()
    if status:
        return status
    if launcher_path().exists():
        return "已安装（启动文件夹方式，登录后后台运行）"
    return "未安装"


def describe() -> str:
    return f"Windows 开机自启: {query()}"
