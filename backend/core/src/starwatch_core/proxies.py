"""直连、静态代理、轮询代理池，以及外部代理池 API 的存根。"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from urllib.parse import quote, urlsplit

from starwatch_core.classify import ProxyChoice
from starwatch_core.constants import PROXY_SCHEMES
from starwatch_core.errors import PluginNotImplementedError, ProxyConfigError

_SCHEME_ALIASES = {
    "http": "http",
    "https": "https",
    "socks": "socks5",
    "socks5": "socks5",
    "socks5h": "socks5h",
}
_SUPPORTED_PROXY_TEXT = "http、https、socks5 或 socks5h"
_MIN_PORT = 1
_MAX_PORT = 65535


def parse_proxy_url(value: object) -> str:
    """校验 http、https、socks5 或 socks5h 代理 URL。

    Args:
        value: 调用方传入的代理地址。

    Returns:
        去掉首尾空白后的地址。

    Raises:
        ProxyConfigError: 地址为空或协议不受支持。
    """
    if not isinstance(value, str) or not value.strip():
        raise ProxyConfigError("代理地址不能为空")
    text = value.strip()
    parsed = urlsplit(text)
    if parsed.scheme not in PROXY_SCHEMES or not parsed.hostname:
        raise ProxyConfigError(f"代理地址需要是 {_SUPPORTED_PROXY_TEXT} URL")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ProxyConfigError("代理地址只包含协议、主机和端口")
    return text


def proxy_url_from_params(params: Mapping[str, object]) -> str:
    """从 url，或从 scheme、server、port 组装代理地址。

    ``socks`` 按 ``socks5`` 处理。有非空 ``url`` 时忽略分项字段。

    Args:
        params: 代理参数。

    Returns:
        可交给请求器的代理 URL。

    Raises:
        ProxyConfigError: 字段缺失或协议不受支持。
    """
    raw_url = params.get("url")
    if isinstance(raw_url, str) and raw_url.strip():
        return parse_proxy_url(raw_url)
    return _url_from_fields(params)


def redact_proxy_url(url: str) -> str:
    """隐藏代理 URL 里的用户名和密码。

    Args:
        url: 已通过校验的代理地址。

    Returns:
        不含账号的展示地址。没有账号时原样返回。
    """
    parts = urlsplit(url)
    if parts.username is None and parts.password is None:
        return url
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    port = f":{parts.port}" if parts.port is not None else ""
    return f"{parts.scheme}://***@{host}{port}"


class DirectProxy:
    """不使用代理。"""

    name = "direct"
    description = "直连，不经过代理。"
    implemented = True

    def validate(self, params: Mapping[str, object]) -> None:
        """直连没有必填参数。"""
        del params

    async def resolve(self, params: Mapping[str, object]) -> ProxyChoice:
        """返回直连。"""
        del params
        return ProxyChoice(url=None, label="direct")


class StaticProxy:
    """每次都使用同一个代理 URL。"""

    name = "static"
    description = "固定代理。协议为 http、https、socks5、socks5h，可填 url 或分项字段。"
    implemented = True

    def validate(self, params: Mapping[str, object]) -> None:
        """保存任务前检查代理字段。"""
        proxy_url_from_params(params)

    async def resolve(self, params: Mapping[str, object]) -> ProxyChoice:
        """返回配置的代理。展示标签不含账号。"""
        url = proxy_url_from_params(params)
        return ProxyChoice(url=url, label=redact_proxy_url(url))


class RotatingProxy:
    """在调用方提供的地址列表里轮询。每个进程维护自己的游标。"""

    name = "rotating"
    description = "轮流使用代理列表。每个 URL 的协议为 http、https、socks5 或 socks5h。"
    implemented = True

    def __init__(self) -> None:
        """创建进程内游标。"""
        self._cursors: dict[tuple[str, ...], int] = {}
        self._lock = asyncio.Lock()

    def validate(self, params: Mapping[str, object]) -> None:
        """保存任务前检查列表。"""
        _proxy_list(params)

    async def resolve(self, params: Mapping[str, object]) -> ProxyChoice:
        """按轮询顺序返回下一个代理。"""
        urls = _proxy_list(params)
        async with self._lock:
            index = self._cursors.get(urls, 0)
            choice = urls[index % len(urls)]
            self._cursors[urls] = index + 1
        return ProxyChoice(url=choice, label=redact_proxy_url(choice))


class PoolApiProxy:
    """外部代理池的占位实现。

    约定接入时由 ``GET {endpoint}`` 返回 ``{"proxy": "http://ip:port"}``。
    当前版本只保留槽位，不发起请求。
    """

    name = "pool_api"
    description = "外部代理池 API（存根）。接入你自己的代理池时实现 ProxyProvider.resolve。"
    implemented = False

    def validate(self, params: Mapping[str, object]) -> None:
        """允许先把槽位保存下来，运行时再给出明确失败。"""
        del params

    async def resolve(self, params: Mapping[str, object]) -> ProxyChoice:
        """拒绝伪装成直连。"""
        del params
        raise PluginNotImplementedError(
            "外部代理池适配器尚未实现。请按 ProxyProvider 接口接入你的代理池，"
            '约定 GET {endpoint} 返回 {"proxy": "http://ip:port"}。'
        )


def _proxy_list(params: Mapping[str, object]) -> tuple[str, ...]:
    """读取并校验 urls 参数。"""
    raw = params.get("urls")
    if not isinstance(raw, list) or not raw:
        raise ProxyConfigError("轮询代理需要非空的 urls 列表")
    return tuple(parse_proxy_url(item) for item in raw)


def _url_from_fields(params: Mapping[str, object]) -> str:
    """用分项字段组装代理 URL。"""
    scheme = _scheme(params.get("scheme", params.get("type")))
    host = _host(params.get("server", params.get("host")))
    port = _port(params.get("port"))
    username = _credential(params.get("username"), "用户名")
    password = _credential(params.get("password"), "密码")
    if password and not username:
        raise ProxyConfigError("填写密码时也要填写用户名")
    auth = ""
    if username:
        auth = quote(username, safe="")
        if password:
            auth = f"{auth}:{quote(password, safe='')}"
        auth = f"{auth}@"
    return f"{scheme}://{auth}{host}:{port}"


def _scheme(value: object) -> str:
    """把协议名规范成请求器认识的写法。"""
    if not isinstance(value, str) or not value.strip():
        raise ProxyConfigError(f"协议需要是 {_SUPPORTED_PROXY_TEXT}")
    scheme = _SCHEME_ALIASES.get(value.strip().lower())
    if scheme is None:
        raise ProxyConfigError(f"协议需要是 {_SUPPORTED_PROXY_TEXT}")
    return scheme


def _host(value: object) -> str:
    """整理服务器地址，IPv6 补上方括号。"""
    if not isinstance(value, str):
        raise ProxyConfigError("服务器地址不能为空")
    host = value.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1].strip()
    if not host or any(character.isspace() for character in host):
        raise ProxyConfigError("服务器地址不能为空")
    if ":" in host:
        return f"[{host}]"
    return host


def _port(value: object) -> int:
    """读取 1 到 65535 的端口。"""
    if isinstance(value, bool):
        raise ProxyConfigError("端口需要是 1 到 65535 的整数")
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    elif isinstance(value, int):
        number = value
    else:
        raise ProxyConfigError("端口需要是 1 到 65535 的整数")
    if not _MIN_PORT <= number <= _MAX_PORT:
        raise ProxyConfigError("端口需要是 1 到 65535 的整数")
    return number


def _credential(value: object, label: str) -> str:
    """读取可选的用户名或密码。"""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ProxyConfigError(f"{label}需要是字符串")
    return value.strip() if label == "用户名" else value


direct_proxy = DirectProxy()
static_proxy = StaticProxy()
rotating_proxy = RotatingProxy()
pool_api_proxy = PoolApiProxy()


def build_direct() -> DirectProxy:
    """入口点工厂：直连。"""
    return direct_proxy


def build_static() -> StaticProxy:
    """入口点工厂：静态代理。"""
    return static_proxy


def build_rotating() -> RotatingProxy:
    """入口点工厂：轮询代理。"""
    return rotating_proxy


def build_pool_api() -> PoolApiProxy:
    """入口点工厂：外部代理池存根。"""
    return pool_api_proxy
