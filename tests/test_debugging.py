"""请求调试台通过真实本地 HTTP 服务验证，不以 mock 代替三个库。"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

import pytest
from fastapi.testclient import TestClient

from starwatch_core.classify import ProxyChoice
from starwatch_core.debugging import generate_code, parse_curl
from starwatch_core.errors import UnsafeUrlError
from starwatch_core.netsec import _redirect_guard, guard_redirects
from starwatch_core.requesters import curl_cffi_requester, httpx_requester, requests_requester
from starwatch_core.schemas import FetchRequest, RequestSpec
from starwatch_fetcher.service import FetchService
from starwatch_scheduler.config import Settings
from starwatch_scheduler.main import create_app
from starwatch_scheduler.memory_store import MemoryRepository
from starwatch_scheduler.routers.debug import extract_page_links


@pytest.fixture
def echo_server():
    received: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _redirect(self, status: int, location: str) -> None:
            self.send_response(status)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            if self.path == "/redirect":
                self._redirect(302, "/html")
                return
            if self.path == "/to-secret":
                self._redirect(302, f"http://{self.headers['Host']}/secret")
                return
            if self.path == "/to-other-host":
                port = self.headers["Host"].rsplit(":", 1)[1]
                self._redirect(302, f"http://localhost:{port}/echo")
                return
            if self.path == "/slow":
                time.sleep(0.3)
            self.do_POST()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode()
            if self.path == "/see-other":
                self._redirect(303, "/echo")
                return
            row = {
                "path": self.path,
                "method": self.command,
                "body": body,
                "headers": dict(self.headers),
            }
            received.append(row)
            status = 403 if self.path == "/forbidden" else 200
            content = json.dumps(row).encode()
            if self.path == "/html":
                content = (
                    b'<base href="/docs/"><a href="guide">one</a>'
                    b'<a href="guide">two</a><a href="mailto:x@y">mail</a>'
                )
            if self.path == "/challenge":
                content = b"<html>captcha</html>"
            self.send_response(status)
            self.send_header(
                "Content-Type",
                "text/html; charset=utf-8"
                if self.path in {"/html", "/challenge"}
                else "application/json",
            )
            self.send_header("Set-Cookie", "private=value")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            with suppress(BrokenPipeError):
                self.wfile.write(content)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", received
    server.shutdown()
    server.server_close()
    thread.join()


ADAPTERS = [requests_requester, httpx_requester, curl_cffi_requester]


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_actual_post_and_export(adapter, echo_server):
    base, received = echo_server
    spec = parse_curl(f"curl '{base}/echo?x=1&x=2' -H 'X-Test: 中文' --data-raw 'a=1&a=2'")
    # HTTP header values must be wire-compatible, while body and URL retain Unicode.
    spec.headers["X-Test"] = "edited"
    spec.query = {"extra": "hello world"}
    spec.cookies = {"session": "example"}
    raw = await adapter.execute(spec, ProxyChoice(None, "direct"))
    assert raw.status_code == 200, raw.error_message
    row = json.loads(raw.body)
    assert row["method"] == "POST"
    assert parse_qsl(urlsplit(row["path"]).query) == [
        ("x", "1"),
        ("x", "2"),
        ("extra", "hello world"),
    ]
    assert row["body"] == "a=1&a=2"
    assert row["headers"]["X-Test"] == "edited"
    assert "session=example" in row["headers"]["Cookie"]
    assert raw.headers["set-cookie"] == "***"
    code = generate_code(spec, adapter.name)
    await asyncio.to_thread(exec, compile(code, "<exported-request>", "exec"), {})
    assert received[-1]["body"] == row["body"]
    assert received[-1]["path"] == row["path"]


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_task_json_and_form_bodies(adapter, echo_server):
    base, _ = echo_server
    for payload, content_type in [
        ({"json_body": {"message": "中文", "values": [1, 2]}}, "application/json"),
        ({"form_body": {"message": "中文 空格"}}, "application/x-www-form-urlencoded"),
    ]:
        spec = RequestSpec.model_validate({"url": base + "/echo", "method": "POST", **payload})
        raw = await adapter.execute(spec, ProxyChoice(None, "direct"))
        assert raw.status_code == 200, raw.error_message
        row = json.loads(raw.body)
        assert row["headers"]["Content-Type"] == content_type
        if "json_body" in payload:
            assert json.loads(row["body"]) == payload["json_body"]
        else:
            assert dict(parse_qsl(row["body"])) == payload["form_body"]


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_redirect_timeout_and_block(adapter, echo_server):
    base, _ = echo_server
    proxy = ProxyChoice(None, "direct")
    raw = await adapter.execute(RequestSpec(url=base + "/redirect"), proxy)
    assert raw.status_code == 200
    assert raw.final_url == base + "/html"
    raw = await adapter.execute(RequestSpec(url=base + "/redirect", follow_redirects=False), proxy)
    assert raw.status_code == 302
    raw = await adapter.execute(RequestSpec(url=base + "/slow", timeout_seconds=0.1), proxy)
    assert raw.error_type == "timeout", raw.error_message
    for path, expected in [("/forbidden", "forbidden"), ("/challenge", "captcha")]:
        envelope = await FetchService(allow_private_networks=True).execute(
            FetchRequest.model_validate(
                {
                    "request": {"url": base + path},
                    "requester": {"name": adapter.name},
                    "task_type": "api_check",
                }
            )
        )
        assert envelope.outcome == "blocked"
        assert envelope.error_type == expected


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_redirect_hop_checked_before_it_is_sent(adapter, echo_server):
    base, received = echo_server
    with guard_redirects(allow_private=False), pytest.raises(UnsafeUrlError):
        await adapter.execute(RequestSpec(url=base + "/to-secret"), ProxyChoice(None, "direct"))
    assert all(row["path"] != "/secret" for row in received)


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_fetcher_blocks_private_redirect_without_sending_it(
    adapter, echo_server, monkeypatch
):
    base, received = echo_server

    async def allow_first_hop(url: str, *, allow_private: bool = False) -> None:
        del url, allow_private

    # 首个地址按公网地址放行，只验证重定向那一跳。
    monkeypatch.setattr("starwatch_fetcher.service.validate_outbound_url", allow_first_hop)
    envelope = await FetchService(allow_private_networks=False).execute(
        FetchRequest.model_validate(
            {
                "request": {"url": base + "/to-secret"},
                "requester": {"name": adapter.name},
                "task_type": "api_check",
            }
        )
    )
    assert envelope.error_type == "ssrf_blocked"
    assert all(row["path"] != "/secret" for row in received)


@pytest.mark.parametrize("adapter", ADAPTERS, ids=lambda item: item.name)
async def test_guarded_redirects_keep_browser_semantics(adapter, echo_server):
    base, received = echo_server
    proxy = ProxyChoice(None, "direct")
    seen: list[str] = []
    token = _redirect_guard.set(seen.append)
    try:
        raw = await adapter.execute(
            RequestSpec.model_validate(
                {"url": base + "/see-other", "method": "POST", "raw_body": "payload"}
            ),
            proxy,
        )
        assert raw.status_code == 200, raw.error_message
        assert received[-1]["method"] == "GET" and received[-1]["body"] == ""
        raw = await adapter.execute(
            RequestSpec(url=base + "/to-other-host", headers={"Authorization": "Bearer t"}),
            proxy,
        )
        assert raw.status_code == 200, raw.error_message
        assert "Authorization" not in received[-1]["headers"]
    finally:
        _redirect_guard.reset(token)
    assert seen[0] == base + "/echo"
    assert seen[1].startswith("http://localhost:")


def test_curl_parsing_and_rejection():
    spec = parse_curl("curl -G 'https://example.com/?x=1&x=2' --data-urlencode 'q=中文 空格'")
    assert parse_qsl(urlsplit(str(spec.url)).query) == [("x", "1"), ("x", "2"), ("q", "中文 空格")]
    spec = parse_curl(
        "curl 'https://example.com' \\\n -X PATCH"
        " -H 'Content-Type: application/json' --data-raw '{\"text\":\"it is fine\"}'"
        " -L --max-time 2"
    )
    assert spec.method == "PATCH" and spec.follow_redirects
    assert spec.timeout_seconds == 2
    assert json.loads(spec.raw_body) == {"text": "it is fine"}
    spec = parse_curl("curl https://example.com -H 'content-type: custom/type' --json '{\"a\":1}'")
    assert spec.headers == {"content-type": "custom/type", "Accept": "application/json"}
    for text in [
        "curl https://example.com --data @/etc/passwd",
        "curl https://example.com -o out",
        "curl https://example.com && touch x",
        "curl https://example.com -H 'A: x' -H 'a: y'",
        "curl https://example.com -b cookies.txt",
        "curl 'https://example.com",
    ]:
        with pytest.raises(ValueError):
            parse_curl(text)


def test_curl_windows_cmd_and_bash_ansi_c_quoting():
    """支持 Chrome/Edge 复制的 Windows CMD 与 Bash ANSI-C 引号格式。"""
    cmd_curl = (
        'curl --url ^"https://api.example.com/stat?vmid=1'
        '^&locale=^%^7B^%^22lang^%^22:^%^22zh^%^22^%^7D^" ^\r\n'
        '  -H ^"accept: */*^" ^\r\n'
        '  -b ^"buvid3=abc; rpdid=^|^(kYu~0J\'u~^)^); token=foo^%^3D^%^3D^" ^\r\n'
        '  -H ^"sec-ch-ua: ^\\^"Chromium^\\^";v=^\\^"158^\\^"^" ^\r\n'
        '  -H ^"user-agent: Mozilla/5.0 ^(Windows NT 10.0; Win64; x64^)^"'
    )
    bash_curl = (
        "curl --url 'https://api.example.com/stat?vmid=1&locale=%7B%22lang%22:%22zh%22%7D' \\\n"
        "  -H 'accept: */*' \\\n"
        "  -b $'buvid3=abc; rpdid=|(kYu~0J\\'u~)); token=foo%3D%3D' \\\n"
        '  -H \'sec-ch-ua: "Chromium";v="158"\' \\\n'
        "  -H 'user-agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64)'"
    )
    cmd_spec = parse_curl(cmd_curl)
    bash_spec = parse_curl(bash_curl)

    assert str(cmd_spec.url) == str(bash_spec.url)
    assert str(cmd_spec.url) == (
        "https://api.example.com/stat?vmid=1&locale=%7B%22lang%22:%22zh%22%7D"
    )
    assert cmd_spec.headers == bash_spec.headers
    assert cmd_spec.headers["Cookie"] == "buvid3=abc; rpdid=|(kYu~0J'u~)); token=foo%3D%3D"
    assert cmd_spec.headers["sec-ch-ua"] == '"Chromium";v="158"'
    assert cmd_spec.headers["user-agent"] == "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def test_debug_routes_and_no_task_write(echo_server):
    base, received = echo_server

    class LocalFetcher:
        async def open(self):
            pass

        async def close(self):
            pass

        async def fetch(self, payload):
            return await FetchService(allow_private_networks=True).execute(payload)

    repo = MemoryRepository()
    app = create_app(
        Settings(repository_backend="memory", scheduler_enabled=False), repo, LocalFetcher()
    )
    with TestClient(app) as client:
        imported = client.post("/api/debug/import", json={"text": f"curl {base}/html -L"})
        assert imported.status_code == 200
        response = client.post("/api/debug/run", json={"request": imported.json()})
        assert response.status_code == 200, response.text
        rows = response.json()
        assert {row["response"]["requester"] for row in rows} == {"requests", "httpx", "curl_cffi"}
        assert all(row["response"]["status_code"] == 200 for row in rows)
        assert all(row["links"] == [base + "/docs/guide"] for row in rows)
        assert len(received) == 3
        assert client.get("/api/tasks").json()["total"] == 0
        code = client.post(
            "/api/debug/code", json={"request": imported.json(), "library": "requests"}
        )
        assert code.status_code == 200
        assert base in code.json()["code"]
        for libraries in [["playwright"], ["requests", "requests"], []]:
            assert (
                client.post(
                    "/api/debug/run", json={"request": imported.json(), "libraries": libraries}
                ).status_code
                == 422
            )
        assert (
            client.post("/api/debug/import", json={"text": "curl --output file"}).status_code == 422
        )


def test_link_budget():
    assert extract_page_links(
        '<base href="http://["><a href="http://[">bad</a><a href="/ok">ok</a>',
        "https://example.com",
    ) == (["https://example.com/ok"], False)
    links, truncated = extract_page_links(
        "".join(f'<a href="/{index}">x</a>' for index in range(1002)), "https://example.com"
    )
    assert len(links) == 1000 and truncated
