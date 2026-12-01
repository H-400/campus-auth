from campusauth.onboarding import (
    build_preset_text,
    guess_wifi_prefix,
    sanitize_name,
)


def test_guess_prefix_strips_band_suffix():
    assert guess_wifi_prefix("CampusNet-A-5G") == "CampusNet-"
    assert guess_wifi_prefix("Campus-WiFi-2.4G") == "Campus-"
    assert guess_wifi_prefix("Dorm_6G") == "Dorm_"


def test_guess_prefix_returns_empty_when_unknown():
    assert guess_wifi_prefix("") == ""
    assert guess_wifi_prefix("eduroam") == ""


def test_sanitize_name_keeps_cjk_and_strips_symbols():
    assert sanitize_name("CampusNet-A/B") == "CampusNet-A-B"
    assert sanitize_name("校园网 5G") == "校园网-5G"
    assert sanitize_name("///") == "auto"


def test_preset_text_contains_network_and_adapter():
    text = build_preset_text("auto-x", "CampusNet-A-5G", "srun", "WLAN")
    assert 'adapter = "srun"' in text
    assert 'profiles = ["CampusNet-A-5G"]' in text
    assert 'match = "CampusNet-"' in text
    assert 'interface = "WLAN"' in text


def test_preset_text_falls_back_to_generic():
    text = build_preset_text("auto-y", "Unknown-WiFi", "some-vendor", "wlan0")
    assert 'adapter = "generic"' in text
