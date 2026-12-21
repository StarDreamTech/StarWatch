"""出站 URL 安全校验，阻止访问本机、内网与云元数据地址（SSRF 防护）。"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from urllib.parse import urlsplit

from starwatch_core.errors import UnsafeUrlError

RedirectGuard = Callable[[str], None]
"""在请求器发出下一跳重定向之前调用；目标不安全时抛 UnsafeUrlError。"""

_redirect_guard: ContextVar[RedirectGuard | None] = ContextVar(
    "starwatch_redirect_guard", default=None
)

_ALLOWED_SCHEMES = frozenset({"http", "https"})
_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
    }
)


def allow_private_networks_from_env() -> bool:
    """从环境变量 ALLOW_PRIVATE_NETWORKS 读取是否放行私网地址。"""
    raw = os.getenv("ALLOW_PRIVATE_NETWORKS", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def is_private_or_reserved_ip(raw_ip: str) -> bool:
    """判断 IP 是否属于回环、私网、链路本地、保留或组播地址。"""
    addr = ipaddress.ip_address(raw_ip)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return not addr.is_global


def validate_outbound_url_sync(url: str, *, allow_private: bool = False) -> None:
    """同步校验出站 URL 是否安全。

    Args:
        url: 目标地址。
        allow_private: 为 True 时仅校验协议与主机名，允许内网与回环地址。

    Raises:
        UnsafeUrlError: 协议不支持、主机名缺失或解析到受限地址。
    """
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise UnsafeUrlError("只允许访问 http 或 https 地址")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise UnsafeUrlError("目标地址缺少主机名")
    if allow_private:
        return
    if host in _BLOCKED_HOSTNAMES or host.endswith(".localhost") or host.endswith(".local"):
        raise UnsafeUrlError(f"禁止访问本机或内网保留地址：{host}")
    try:
        if is_private_or_reserved_ip(host):
            raise UnsafeUrlError(f"禁止访问私网或保留 IP：{host}")
        return
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        # DNS 解析失败留给后续请求器返回标准 dns 错误，不伪装成 SSRF
        return
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0]).split("%", 1)[0]
        try:
            if is_private_or_reserved_ip(ip_str):
                raise UnsafeUrlError(f"目标域名解析到受限内网地址：{host}")
        except ValueError:
            continue


async def validate_outbound_url(url: str, *, allow_private: bool = False) -> None:
    """在线程中异步执行出站 URL 校验，避免 DNS 查询阻塞事件循环。"""
    await asyncio.to_thread(validate_outbound_url_sync, url, allow_private=allow_private)


def _block_private_redirect(url: str) -> None:
    validate_outbound_url_sync(url, allow_private=False)


@contextmanager
def guard_redirects(*, allow_private: bool) -> Iterator[None]:
    """在当前上下文中为内置请求器的每一跳重定向做出站校验。

    只校验最终地址时，中间跳转到内网或云元数据地址的请求已经发出。
    内置请求器在发出每一跳之前读取这里设置的校验函数；
    上下文会随 ``asyncio.to_thread`` 和新建的 asyncio 任务一起传递。

    Args:
        allow_private: 为 True 时不设置校验，与首个地址的放行规则一致。
    """
    if allow_private:
        yield
        return
    token = _redirect_guard.set(_block_private_redirect)
    try:
        yield
    finally:
        _redirect_guard.reset(token)


def current_redirect_guard() -> RedirectGuard | None:
    """返回当前上下文的重定向校验函数，未设置时为 None。"""
    return _redirect_guard.get()
