import json
from pathlib import Path

from campusauth.adapters.base import Account
from campusauth.adapters.srun import SrunAdapter, build_login_params
from campusauth.detect import parse_portal_url
from campusauth.http import Response

from .helpers import FakeSession

FIXTURES = Path(__file__).parent / "fixtures"
PORTAL_URL = (
    "http://10.0.0.1/portal.do?wlanuserip=10.0.0.66&wlanacname=AC-NORTH"
    "&mac=aa:bb:cc:00:11:22&vlan=2406&version=0"
)


def _config() -> dict:
    return json.loads((FIXTURES / "portal_config.json").read_text(encoding="utf-8"))


def test_build_login_params_fills_portal_values():
    portal = parse_portal_url(PORTAL_URL)
    account = Account("2025000001", "secret")
    params = build_login_params(portal, account, portal_config=_config())

    assert params["userid"] == "2025000001"
    assert params["passwd"] == "secret"
    assert params["wlanuserip"] == "10.0.0.66"
    assert params["wlanacname"] == "AC-NORTH"
    assert params["wlanacIp"] == "10.0.0.1"
    assert params["vlan"] == "2406"
    assert params["mac"] == "aa:bb:cc:00:11:22"
    assert params["portalpageid"] == "4"
    assert params["timestamp"] == "1796104732384"
    assert params["bindOperatorType"] == "2"


def test_login_success_uses_quickauth():
    ok_body = (FIXTURES / "quickauth_ok.json").read_text(encoding="utf-8")
    session = FakeSession(
        {
            "PortalJsonAction": Response(200, "", {}, json.dumps(_config())),
            "quickauth": Response(200, "", {}, ok_body),
        }
    )
    adapter = SrunAdapter()
    result = adapter.login(session, parse_portal_url(PORTAL_URL), Account("2025000001", "secret"))

    assert result.ok is True
    assert result.code == "0"
    assert result.message == "认证成功"
    quickauth_calls = [call for call in session.calls if "quickauth" in call["url"]]
    assert quickauth_calls[0]["params"]["userid"] == "2025000001"


def test_login_failure_surfaces_message():
    fail_body = (FIXTURES / "quickauth_fail.json").read_text(encoding="utf-8")
    session = FakeSession(
        {
            "PortalJsonAction": Response(200, "", {}, json.dumps(_config())),
            "quickauth": Response(200, "", {}, fail_body),
        }
    )
    result = SrunAdapter().login(session, parse_portal_url(PORTAL_URL), Account("2025000001", "bad"))
    assert result.ok is False
    assert result.message == "密码错误"
