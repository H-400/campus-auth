"""测试用假 HTTP 会话：不发真实请求，按 URL 关键字返回预置响应。"""

from __future__ import annotations

from campusauth.http import Response


class FakeSession:
    def __init__(self, routes: dict[str, Response] | None = None) -> None:
        self.routes = routes or {}
        self.calls: list[dict] = []

    def _dispatch(self, method: str, url: str, **kwargs) -> Response:
        self.calls.append({"method": method, "url": url, **kwargs})
        for keyword, response in self.routes.items():
            if keyword in url:
                return response
        return Response(404, url, {}, "")

    def get(self, url: str, **kwargs) -> Response:
        return self._dispatch("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> Response:
        return self._dispatch("POST", url, **kwargs)
