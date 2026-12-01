"""极简 HTTP 会话（只用标准库 urllib）。

为什么要自己包一层：
1. 需要"不要自动跟随 302"——判断是否被网关劫持，靠的就是看 302 的 Location。
2. 需要 Cookie 会话——门户登录依赖 ABMS 之类的会话 Cookie。
3. 需要自动处理中文门户常见的 GBK 编码。
"""

from __future__ import annotations

import json as _json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from http.cookiejar import CookieJar

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 CampusAuth/0.1"
)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """让 3xx 直接以 HTTPError 返回，方便读取 Location。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


@dataclass
class Response:
    status: int
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    body: str = ""

    @property
    def location(self) -> str:
        for key, value in self.headers.items():
            if key.lower() == "location":
                return value
        return ""

    def json(self):
        return _json.loads(self.body)


def _decode(raw: bytes, headers: dict[str, str]) -> str:
    """按 Content-Type / meta / 常见中文编码依次尝试。"""
    charset = ""
    for key, value in headers.items():
        if key.lower() == "content-type" and "charset=" in value.lower():
            charset = value.lower().split("charset=")[-1].split(";")[0].strip()
    candidates = [charset, "utf-8", "gbk", "latin-1"]
    for enc in candidates:
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


class Session:
    def __init__(self, timeout: int = 8, user_agent: str = DEFAULT_UA) -> None:
        self.timeout = timeout
        self.user_agent = user_agent
        self.jar = CookieJar()
        processor = urllib.request.HTTPCookieProcessor(self.jar)
        self._follow = urllib.request.build_opener(processor)
        self._nofollow = urllib.request.build_opener(processor, _NoRedirect())

    def request(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        data: dict | None = None,
        headers: dict | None = None,
        allow_redirects: bool = True,
    ) -> Response:
        if params:
            joiner = "&" if "?" in url else "?"
            url = url + joiner + urllib.parse.urlencode(params, doseq=True)
        body = None
        send_headers = {"User-Agent": self.user_agent}
        if data is not None:
            body = urllib.parse.urlencode(data, doseq=True).encode("utf-8")
            send_headers["Content-Type"] = "application/x-www-form-urlencoded"
        send_headers.update(headers or {})

        request = urllib.request.Request(url, data=body, headers=send_headers, method=method)
        opener = self._follow if allow_redirects else self._nofollow
        try:
            with opener.open(request, timeout=self.timeout) as raw:
                headers_map = dict(raw.headers)
                return Response(raw.status, raw.geturl(), headers_map, _decode(raw.read(), headers_map))
        except urllib.error.HTTPError as exc:
            headers_map = dict(exc.headers) if exc.headers else {}
            raw_body = exc.read() if exc.fp else b""
            return Response(exc.code, exc.geturl(), headers_map, _decode(raw_body, headers_map))

    def get(self, url: str, **kwargs) -> Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> Response:
        return self.request("POST", url, **kwargs)


def join_url(base: str, path: str) -> str:
    """把 base 和 path 拼起来，避免双斜杠。"""
    if not base:
        return path
    return base.rstrip("/") + "/" + path.lstrip("/")


def find_first(pattern: str, text: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    return match.group(1) if match else ""
