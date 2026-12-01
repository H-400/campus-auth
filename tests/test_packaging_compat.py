"""打包（PyInstaller）相关的兼容性：

这些点"源码能跑、打包就废"，所以单独锁一下，别哪天又改回 `sys.executable -m campusauth`。
"""

import sys

from campusauth import cli, presets, service


def test_daemon_command_source_mode(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    command = service.daemon_command()
    assert command[1:] == ["-m", "campusauth", "daemon"]


def test_daemon_command_frozen_mode(monkeypatch):
    exe = r"C:\Program Files\campusauth\campusauth.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)

    assert service.daemon_command() == [exe, "daemon"]
    # schtasks /TR 是再解析一次命令行，带空格的路径必须带引号
    assert service.windows_task_action() == f'"{exe}" daemon'


def test_windows_task_action_without_spaces(monkeypatch):
    exe = r"C:\campusauth\campusauth.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)

    assert service.windows_task_action() == f"{exe} daemon"


def test_systemd_exec_start_quotes_spaces(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", "/opt/my apps/campusauth")
    assert service.systemd_exec_start() == '"/opt/my apps/campusauth" daemon'


def test_systemd_exec_start_plain_path(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setattr(sys, "executable", "/usr/bin/python3")
    assert service.systemd_exec_start() == "/usr/bin/python3 -m campusauth daemon"


def test_builtin_presets_are_locatable():
    assert presets.builtin_dir().is_dir()
    assert "gdaib" in presets.list_presets()


def test_frozen_menu_is_off_for_source_runs():
    # 测试进程没有被 PyInstaller 打包，双击菜单不该生效，否则 CI 里会卡住等输入
    assert cli._should_offer_menu() is False
