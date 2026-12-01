import pytest

from campusauth.adapters.base import Account, AdapterError
from campusauth.adapters.generic import GenericAdapter
from campusauth.detect import parse_portal_url
from campusauth.http import Response

from .helpers import FakeSession

PORTAL = parse_portal_url(
    "http://10.1.2.3/portal.do?wlanuserip=10.20.1.2&wlanacname=AC1&mac=aa:bb:cc:dd:ee:ff&vlan=100"
)


def test_generic_posts_fields_and_detects_json_success():
    session = FakeSession({"login": Response(200, "", {}, '{"code":"0","msg":"ok"}')})
    spec = {
        "method": "POST",
        "login_url": "{portal_base}/login",
        "fields": {
            "username": "{userid}",
            "password": "{password}",
            "ip": "{wlanuserip}",
        },
        "success": {"json_path": "code", "equals": "0"},
    }
    adapter = GenericAdapter(spec)
    result = adapter.login(session, PORTAL, Account("student", "pw"))

    assert result.ok is True
    call = session.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "http://10.1.2.3/login"
    assert call["data"] == {"username": "student", "password": "pw", "ip": "10.20.1.2"}


def test_generic_get_supports_regex_success():
    session = FakeSession({"auth": Response(200, "", {}, "welcome, student!")})
    spec = {
        "method": "GET",
        "login_url": "{portal_base}/auth",
        "fields": {"u": "{userid}"},
        "success": {"regex": "welcome"},
    }
    result = GenericAdapter(spec).login(session, PORTAL, Account("student", "pw"))
    assert result.ok is True
    assert session.calls[0]["params"] == {"u": "student"}


def test_generic_requires_login_url():
    with pytest.raises(AdapterError):
        GenericAdapter({}).login(FakeSession({}), PORTAL, Account("a", "b"))
