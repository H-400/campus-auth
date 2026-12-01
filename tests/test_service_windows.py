"""Windows 开机自启的两条路：计划任务（要管理员）与启动文件夹（不需要）。"""

import pytest

from campusauth.service import windows

EXE_ARGS = [r"C:\Program Files\campusauth\campusauth.exe", "daemon"]


class _Done:
    def __init__(self, code: int, out: str = "", err: str = "") -> None:
        self.returncode = code
        self.stdout = out
        self.stderr = err


def test_install_falls_back_to_startup_when_task_denied(monkeypatch, tmp_path):
    # 普通用户跑 schtasks /sc ONLOGON 的真实返回：拒绝访问
    monkeypatch.setattr(windows, "daemon_command", lambda: EXE_ARGS)
    monkeypatch.setattr(windows, "_run", lambda *args: _Done(1, "", "错误: 拒绝访问。"))

    message = windows.install(startup=tmp_path)

    launcher = tmp_path / windows.LAUNCHER_NAME
    assert launcher.exists()
    assert "启动文件夹" in message

    text = launcher.read_text(encoding="utf-16")
    assert "campusauth.exe" in text
    assert "daemon" in text
    # WScript.Shell.Run 的第二个参数 0 = 隐藏窗口，第三个 False = 不等它结束
    assert ", 0, False" in text


def test_install_prefers_task_and_removes_launcher(monkeypatch, tmp_path):
    monkeypatch.setattr(windows, "daemon_command", lambda: EXE_ARGS)
    monkeypatch.setattr(windows, "_run", lambda *args: _Done(0, "成功", ""))
    launcher = tmp_path / windows.LAUNCHER_NAME
    launcher.write_text("旧的自启动项", encoding="utf-16")

    message = windows.install(startup=tmp_path)

    assert "计划任务" in message
    # 计划任务生效后不能同时留启动项，否则登录后会起两个守护进程
    assert not launcher.exists()


def test_launcher_escapes_quotes_for_vbs(monkeypatch):
    monkeypatch.setattr(windows, "daemon_command", lambda: EXE_ARGS)
    text = windows.launcher_text()
    assert 'shell.Run """C:\\Program Files\\campusauth\\campusauth.exe"" daemon", 0, False' in text


def test_uninstall_clears_both_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(windows, "daemon_command", lambda: EXE_ARGS)
    monkeypatch.setattr(windows, "_run", lambda *args: _Done(0, "", ""))
    launcher = tmp_path / windows.LAUNCHER_NAME
    launcher.write_text("x", encoding="utf-16")

    message = windows.uninstall(startup=tmp_path)

    assert not launcher.exists()
    assert "计划任务" in message
    assert "启动文件夹" in message


def test_uninstall_reports_nothing_found(monkeypatch, tmp_path):
    monkeypatch.setattr(windows, "_run", lambda *args: _Done(1, "", "找不到"))
    assert "没有找到" in windows.uninstall(startup=tmp_path)


@pytest.mark.parametrize("has_task", [True, False])
def test_query_reports_which_backend_is_active(monkeypatch, tmp_path, has_task):
    launcher = tmp_path / windows.LAUNCHER_NAME
    launcher.write_text("x", encoding="utf-16")
    monkeypatch.setattr(windows, "launcher_path", lambda startup=None: launcher)
    monkeypatch.setattr(
        windows,
        "_run",
        lambda *args: _Done(0, "状态: 就绪", "") if has_task else _Done(1, "", "找不到"),
    )

    result = windows.query()

    if has_task:
        assert "状态" in result
        assert "启动文件夹" not in result
    else:
        assert "启动文件夹" in result


def test_query_says_not_installed(monkeypatch, tmp_path):
    monkeypatch.setattr(windows, "launcher_path", lambda startup=None: tmp_path / "nope.vbs")
    monkeypatch.setattr(windows, "_run", lambda *args: _Done(1, "", "找不到"))
    assert windows.query() == "未安装"
