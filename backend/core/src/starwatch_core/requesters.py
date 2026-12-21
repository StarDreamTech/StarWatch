"""HTTP 请求器，以及尚未接入的浏览器槽位。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

import httpx
import requests
from curl_cffi import requests as curl_requests

from starwatch_core.classify import ProxyChoice, RawExchange
from starwatch_core.constants import (
    DEFAULT_USER_AGENT,
    MAX_BODY_STORE_CHARS,
    MAX_REDIRECTS,
    REDACTED_HEADER_NAMES,
)
from starwatch_core.errors import PluginNotImplementedError
from starwatch_core.netsec import RedirectGuard, current_redirect_guard
from starwatch_core.schemas import RequestSpec
from starwatch_core.textutil import clip_text

ClientFactory = type[httpx.AsyncClient]


class HttpxRequester:
    """用 httpx 执行普通 HTTP 请求。"""

    name = "httpx"
    description = "基于 httpx 的 HTTP 请求器，支持常见方法、正文、Cookie、超时、重定向和 TLS 开关。"
    implemented = True

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        """创建请求器。

        Args:
            transport: 测试用的伪传输层。生产环境保持为空。
        """
        self._transport = transport

    async def execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        """执行一次请求。

        Args:
            spec: 请求描述。
            proxy: 本次使用的代理。

        Returns:
            含状态码、耗时、头和正文的原始交换。网络错误会写在 error_type 上。
        """
        headers = _with_user_agent(spec.headers)
        kwargs: dict[str, object] = {
            "timeout": httpx.Timeout(spec.timeout_seconds),
            "follow_redirects": spec.follow_redirects,
            "verify": spec.verify_tls,
            "headers": headers,
            "cookies": spec.cookies,
            "trust_env": False,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        elif proxy.url:
            kwargs["proxy"] = proxy.url
        guard = current_redirect_guard()
        if guard is not None and spec.follow_redirects:
            kwargs["event_hooks"] = {"request": [_httpx_redirect_hook(guard)]}
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(**kwargs) as client:  # type: ignore[arg-type]
                response = await client.request(
                    spec.method.value,
                    request_url(spec),
                    json=spec.json_body,
                    data=spec.form_body,
                    content=spec.raw_body.encode() if spec.raw_body is not None else None,
                )
        except httpx.HTTPError as exc:
            elapsed = _elapsed_ms(started)
            error_type = classify_transport_error(exc)
            return RawExchange(
                latency_ms=elapsed,
                final_url=str(spec.url),
                error_type=error_type,
                error_message=str(exc) or error_type,
            )
        body, truncated = clip_text(response.text, MAX_BODY_STORE_CHARS)
        return RawExchange(
            status_code=response.status_code,
            headers=public_headers(response.headers),
            body=body,
            body_truncated=truncated,
            latency_ms=_elapsed_ms(started),
            final_url=str(response.url),
        )


class _StubRequester:
    """已注册但尚未实现的请求器。调用时返回明确错误，而不是静默成功。"""

    implemented = False

    def __init__(self, name: str, description: str) -> None:
        """记录槽位名称和说明。"""
        self.name = name
        self.description = description

    async def execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        """拒绝执行。"""
        del spec, proxy
        raise PluginNotImplementedError(f"请求器 {self.name} 尚未实现，请改用 httpx")


class RequestsRequester:
    """在线程中使用独立 Session，避免阻塞抓取服务的事件循环。"""

    name = "requests"
    description = "Python requests：独立会话，支持正文、Cookie、代理、超时和 TLS 校验。"
    implemented = True

    async def execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        """执行一次 requests 请求。"""
        return await asyncio.to_thread(self._execute, spec, proxy)

    def _execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        started = time.perf_counter()
        try:
            with _GuardedSession(current_redirect_guard()) as session:
                session.trust_env = False
                response = session.request(
                    spec.method.value,
                    request_url(spec),
                    headers=_with_user_agent(spec.headers),
                    cookies=spec.cookies,
                    json=spec.json_body,
                    data=(spec.raw_body.encode() if spec.raw_body is not None else spec.form_body),
                    timeout=spec.timeout_seconds,
                    allow_redirects=spec.follow_redirects,
                    verify=spec.verify_tls,
                    proxies={"http": proxy.url, "https": proxy.url} if proxy.url else {},
                )
                body, truncated = clip_text(response.text, MAX_BODY_STORE_CHARS)
                return RawExchange(
                    status_code=response.status_code,
                    headers=public_headers(response.headers),
                    body=body,
                    body_truncated=truncated,
                    latency_ms=_elapsed_ms(started),
                    final_url=str(response.url),
                )
        except requests.RequestException as exc:
            return _sync_error(spec, started, exc, isinstance(exc, requests.Timeout))


class CurlCffiRequester:
    """使用 libcurl 的浏览器 TLS 指纹请求器。"""

    name = "curl_cffi"
    description = "curl_cffi：以 Chrome TLS 指纹真实请求，支持正文、代理和 Cookie。"
    implemented = True

    async def execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        """在线程中执行一次 libcurl 请求。"""
        return await asyncio.to_thread(self._execute, spec, proxy)

    def _execute(self, spec: RequestSpec, proxy: ProxyChoice) -> RawExchange:
        started = time.perf_counter()
        try:
            with curl_requests.Session(impersonate="chrome", trust_env=False) as session:
                response = _curl_send(session, spec, proxy, current_redirect_guard())
                body, truncated = clip_text(response.text, MAX_BODY_STORE_CHARS)
                return RawExchange(
                    status_code=response.status_code,
                    headers=public_headers(response.headers),
                    body=body,
                    body_truncated=truncated,
                    latency_ms=_elapsed_ms(started),
                    final_url=str(response.url),
                )
        except curl_requests.RequestsError as exc:
            return _sync_error(spec, started, exc, getattr(exc, "code", None) == 28)


_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_CROSS_ORIGIN_DROPPED_HEADERS = frozenset({"authorization", "proxy-authorization", "cookie"})


def _httpx_redirect_hook(guard: RedirectGuard) -> Callable[[httpx.Request], Awaitable[None]]:
    """生成 httpx 请求钩子：首个请求已由抓取器校验，之后每一跳发出前再校验。"""
    seen_first = False

    async def hook(request: httpx.Request) -> None:
        nonlocal seen_first
        if not seen_first:
            seen_first = True
            return
        await asyncio.to_thread(guard, str(request.url))

    return hook


class _GuardedSession(requests.Session):
    """在 requests 发出每一跳重定向之前校验目标地址。"""

    def __init__(self, guard: RedirectGuard | None) -> None:
        super().__init__()
        self._redirect_guard = guard

    def rebuild_auth(
        self, prepared_request: requests.PreparedRequest, response: requests.Response
    ) -> None:
        """在发送下一跳之前，requests 会调用此方法；此时 URL 已是完整地址。"""
        if self._redirect_guard is not None and prepared_request.url:
            self._redirect_guard(prepared_request.url)
        super().rebuild_auth(prepared_request, response)


def _curl_send(
    session: curl_requests.Session[Any],
    spec: RequestSpec,
    proxy: ProxyChoice,
    guard: RedirectGuard | None,
) -> Any:
    """发出 curl_cffi 请求。

    libcurl 在内部跟随重定向，无法逐跳校验；设置了校验函数时改为手动跟随，
    方法改写与浏览器一致，换源时不再携带凭证类请求头和任务 Cookie。
    """
    method = spec.method.value
    url = request_url(spec)
    headers = _with_user_agent(spec.headers)
    cookies: dict[str, str] | None = spec.cookies
    data = spec.raw_body.encode() if spec.raw_body is not None else spec.form_body
    json_body = spec.json_body
    manual = guard is not None and spec.follow_redirects
    for _ in range(MAX_REDIRECTS + 1):
        response = session.request(
            method,  # type: ignore[arg-type]
            url,
            headers=headers,
            cookies=cookies,
            json=json_body,
            data=data,
            timeout=spec.timeout_seconds,
            allow_redirects=spec.follow_redirects and not manual,
            verify=spec.verify_tls,
            proxy=proxy.url,
        )
        location = response.headers.get("location")
        if (
            not manual
            or guard is None
            or response.status_code not in _REDIRECT_STATUSES
            or not location
        ):
            return response
        target = urljoin(str(response.url or url), location)
        guard(target)
        if (response.status_code == 303 and method != "HEAD") or (
            response.status_code in {301, 302} and method == "POST"
        ):
            method, data, json_body = "GET", None, None
            headers = {k: v for k, v in headers.items() if k.lower() != "content-type"}
        if _origin(target) != _origin(url):
            headers = {
                k: v for k, v in headers.items() if k.lower() not in _CROSS_ORIGIN_DROPPED_HEADERS
            }
            cookies = None
        url = target
    raise curl_requests.exceptions.TooManyRedirects(f"重定向超过 {MAX_REDIRECTS} 次")


def _origin(url: str) -> tuple[str, str, int | None]:
    parts = urlsplit(url)
    return parts.scheme.lower(), (parts.hostname or "").lower(), parts.port


def _sync_error(spec: RequestSpec, started: float, exc: Exception, timeout: bool) -> RawExchange:
    text = str(exc).lower()
    kind = "timeout" if timeout else "connection"
    if not timeout and any(word in text for word in ("certificate", "ssl", "tls")):
        kind = "tls"
    return RawExchange(
        latency_ms=_elapsed_ms(started),
        final_url=str(spec.url),
        error_type=kind,
        error_message=str(exc) or kind,
    )


def classify_transport_error(exc: httpx.HTTPError) -> str:
    """把 httpx 异常归到超时、代理、TLS、DNS 或连接失败。"""
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.ProxyError):
        return "proxy"
    text = str(exc).lower()
    if "certificate" in text or "tls" in text or "ssl" in text:
        return "tls"
    if "name or service" in text or "nodename" in text or "temporary failure in name" in text:
        return "dns"
    return "connection"


def public_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """小写化响应头，并遮住凭证类字段。"""
    output: dict[str, str] = {}
    for key, value in headers.items():
        lowered = key.lower()
        output[lowered] = "***" if lowered in REDACTED_HEADER_NAMES else value
    return output


def request_url(spec: RequestSpec) -> str:
    """保留 URL 已有的重复参数，再追加表单配置的查询参数。"""
    parts = urlsplit(str(spec.url))
    query = "&".join(filter(None, (parts.query, urlencode(spec.query))))
    return urlunsplit(parts._replace(query=query))


def _with_user_agent(headers: dict[str, str]) -> dict[str, str]:
    """在调用方没有指定时补上 StarWatch 的 User-Agent。"""
    copied = dict(headers)
    if not any(key.lower() == "user-agent" for key in copied):
        copied["User-Agent"] = DEFAULT_USER_AGENT
    return copied


def _elapsed_ms(started: float) -> float:
    """把 perf_counter 差值换成毫秒。"""
    return round((time.perf_counter() - started) * 1000, 2)


httpx_requester = HttpxRequester()
requests_requester = RequestsRequester()
playwright_requester = _StubRequester(
    "playwright",
    "浏览器渲染（存根）。后续用 Playwright 打开页面并返回渲染后的 HTML。",
)
curl_cffi_requester = CurlCffiRequester()
drissionpage_requester = _StubRequester(
    "drissionpage",
    "DrissionPage 浏览器控制（存根）。后续接入页面监听和渲染。",
)
browser_requester = _StubRequester(
    "browser",
    "可选的浏览器工具。托管服务可接入后再打开页面；未接入时请改用 httpx。",
)


def build_httpx() -> HttpxRequester:
    """入口点工厂：httpx。"""
    return httpx_requester


def build_playwright() -> _StubRequester:
    """入口点工厂：Playwright 存根。"""
    return playwright_requester


def build_curl_cffi() -> CurlCffiRequester:
    """入口点工厂：curl_cffi。"""
    return curl_cffi_requester


def build_requests() -> RequestsRequester:
    """入口点工厂：requests。"""
    return requests_requester


def build_drissionpage() -> _StubRequester:
    """入口点工厂：DrissionPage 存根。"""
    return drissionpage_requester


def build_browser() -> _StubRequester:
    """入口点工厂：可选浏览器工具。"""
    return browser_requester
