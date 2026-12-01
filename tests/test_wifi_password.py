import sys
import types

from campusauth import password_input
from campusauth.wifi import parse_netsh_interfaces


def test_parse_netsh_interfaces_english_and_chinese():
    output = """
    There is 1 interface on the system:

    Name                   : WLAN
    Description            : Intel(R) Wi-Fi 6E AX210
    State                  : connected
    """
    assert parse_netsh_interfaces(output) == ["WLAN"]

    chinese = """
    系统上有 1 个接口:

    名称                   : Wi-Fi 2
    描述                   : Realtek 8822CE
    状态                   : 已连接
    """
    assert parse_netsh_interfaces(chinese) == ["Wi-Fi 2"]


def test_password_reader_masks_characters(monkeypatch, capsys):
    keys = iter(["a", "b", "c", "\r"])
    fake_msvcrt = types.SimpleNamespace(getwch=lambda: next(keys))
    monkeypatch.setitem(sys.modules, "msvcrt", fake_msvcrt)

    value = password_input._read_password_windows("密码: ")

    assert value == "abc"
    captured = capsys.readouterr().out
    assert captured == "密码: ***\n"
    assert "abc" not in captured
