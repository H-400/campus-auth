import pytest

from campusauth.config import Config, config_dir


def test_config_dir_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("CAMPUSAUTH_CONFIG", str(tmp_path / "isolated"))
    assert config_dir() == tmp_path / "isolated"


def test_config_roundtrip(tmp_path):
    path = tmp_path / "config.toml"
    original = Config(
        userid="2025000001",
        portal_base="http://10.0.0.1",
        adapter="srun",
        preset="gdaib",
        interface="WLAN",
        wifi_profiles=["SSID-A", "SSID-B"],
        wifi_match="SSID-",
        interval_seconds=30,
        timeout_seconds=5,
        probe_urls=["http://example.com/generate_204"],
    )
    original.save(path)
    loaded = Config.load(path)

    assert loaded.userid == "2025000001"
    assert loaded.wifi_profiles == ["SSID-A", "SSID-B"]
    assert loaded.wifi_match == "SSID-"
    assert loaded.interval_seconds == 30
    assert loaded.probe_urls == ["http://example.com/generate_204"]


def test_missing_config_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        Config.load(tmp_path / "nope.toml")
