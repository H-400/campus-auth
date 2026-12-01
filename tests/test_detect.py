from pathlib import Path

from campusauth.detect import (
    detect_vendor,
    parse_portal_url,
    portal_url_from_body,
    probe,
)
from campusauth.http import Response

from .helpers import FakeSession

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_portal_url_extracts_params():
    url = (
        "http://10.0.0.1/portal.do?wlanuserip=10.0.0.66&wlanacname=AC-NORTH"
        "&mac=aa:bb:cc:00:11:22&vlan=2406&url=%2Fportal%2Flogin"
    )
    portal = parse_portal_url(url)
    assert portal is not None
    assert portal.base_url == "http://10.0.0.1"
    assert portal.params["wlanuserip"] == "10.0.0.66"
    assert portal.params["wlanacname"] == "AC-NORTH"
    assert portal.params["vlan"] == "2406"


def test_parse_portal_url_rejects_relative():
    assert parse_portal_url("/portal.do?wlanuserip=1") is None


def test_portal_url_from_body_reads_location_replace():
    body = (FIXTURES / "captive.html").read_text(encoding="utf-8")
    target = portal_url_from_body(body)
    assert target.startswith("http://10.0.0.1/portal.do?")
    assert "wlanuserip=10.0.0.66" in target


def test_probe_online_on_204():
    session = FakeSession({"generate_204": Response(204, "", {}, "")})
    result = probe(session, ["http://connect.rom.miui.com/generate_204"])
    assert result.state == "online"


def test_probe_captive_on_redirect():
    portal_url = "http://10.0.0.1/portal.do?wlanuserip=10.0.0.5&wlanacname=AC-NORTH"
    session = FakeSession(
        {"generate_204": Response(302, "", {"Location": portal_url}, "")}
    )
    result = probe(session, ["http://connect.rom.miui.com/generate_204"])
    assert result.state == "captive"
    assert result.portal is not None
    assert result.portal.params["wlanuserip"] == "10.0.0.5"


def test_probe_captive_on_body_script():
    body = (FIXTURES / "captive.html").read_text(encoding="utf-8")
    session = FakeSession({"generate_204": Response(200, "", {}, body)})
    result = probe(session, ["http://connect.rom.miui.com/generate_204"])
    assert result.state == "captive"
    assert result.portal is not None
    assert result.portal.params["vlan"] == "2406"


def test_probe_offline_when_all_fail():
    session = FakeSession({})
    result = probe(session, ["http://a.invalid/204", "http://b.invalid/204"])
    assert result.state == "offline"


def test_detect_vendor_srun():
    portal = parse_portal_url(
        "http://10.0.0.1/portal.do?wlanuserip=1.1.1.1&wlanacname=X"
    )
    assert detect_vendor(portal, "PortalJsonAction.do") == "srun"


def test_detect_vendor_ruijie():
    portal = parse_portal_url("http://10.0.0.1/eportal/index")
    assert detect_vendor(portal) == "ruijie"
