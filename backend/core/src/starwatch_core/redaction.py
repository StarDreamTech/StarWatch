"""任务敏感凭据的对外脱敏与编辑时原值保留。"""

from __future__ import annotations

from typing import Any

from starwatch_core.proxies import redact_proxy_url
from starwatch_core.schemas import ProxyConfig, RequestSpec, Task, TaskCreate

REDACTED_SECRET = "********"
SENSITIVE_HEADER_NAMES = frozenset(
    {"authorization", "cookie", "set-cookie", "proxy-authorization", "x-api-key"}
)


def redact_task(task: Task) -> Task:
    """返回脱敏后的任务副本，不修改原始对象。"""
    redacted_headers = {
        key: (REDACTED_SECRET if key.lower() in SENSITIVE_HEADER_NAMES and value else value)
        for key, value in task.request.headers.items()
    }
    redacted_cookies = {
        key: (REDACTED_SECRET if value else value) for key, value in task.request.cookies.items()
    }
    redacted_request = task.request.model_copy(
        update={"headers": redacted_headers, "cookies": redacted_cookies}
    )
    redacted_proxy = task.proxy.model_copy(
        update={"params": _redact_proxy_params(task.proxy.params)}
    )
    return task.model_copy(
        update={"request": redacted_request, "proxy": redacted_proxy, "lock_token": None}
    )


def merge_preserved_secrets(existing: Task, incoming: TaskCreate) -> TaskCreate:
    """编辑任务时，若提交的敏感字段仍为脱敏占位符，则保留数据库中原有明文凭据。"""
    merged_headers = _merge_headers(existing.request.headers, incoming.request.headers)
    merged_cookies = _merge_cookies(existing.request.cookies, incoming.request.cookies)
    merged_request: RequestSpec = incoming.request.model_copy(
        update={"headers": merged_headers, "cookies": merged_cookies}
    )
    merged_proxy: ProxyConfig = incoming.proxy
    if incoming.proxy.provider == existing.proxy.provider:
        merged_proxy = incoming.proxy.model_copy(
            update={"params": _merge_proxy_params(existing.proxy.params, incoming.proxy.params)}
        )
    return incoming.model_copy(update={"request": merged_request, "proxy": merged_proxy})


def _redact_proxy_params(params: dict[str, Any]) -> dict[str, Any]:
    """脱敏代理参数中的密码与带账号 URL。"""
    out = dict(params)
    if isinstance(out.get("password"), str) and out["password"]:
        out["password"] = REDACTED_SECRET
    if isinstance(out.get("url"), str) and out["url"].strip():
        out["url"] = _safe_redact_url(out["url"])
    if isinstance(out.get("urls"), list):
        out["urls"] = [
            _safe_redact_url(item) if isinstance(item, str) else item for item in out["urls"]
        ]
    return out


def _safe_redact_url(url: str) -> str:
    """容错脱敏代理 URL。"""
    try:
        return redact_proxy_url(url)
    except ValueError:
        return url


def _merge_headers(existing: dict[str, str], incoming: dict[str, str]) -> dict[str, str]:
    """按大小写无关查找原有敏感请求头。"""
    existing_ci = {k.lower(): v for k, v in existing.items()}
    result: dict[str, str] = {}
    for key, value in incoming.items():
        if (
            key.lower() in SENSITIVE_HEADER_NAMES
            and value == REDACTED_SECRET
            and key.lower() in existing_ci
        ):
            result[key] = existing_ci[key.lower()]
        else:
            result[key] = value
    return result


def _merge_cookies(existing: dict[str, str], incoming: dict[str, str]) -> dict[str, str]:
    """还原保留占位符的 Cookie 值。"""
    return {
        key: (existing[key] if value == REDACTED_SECRET and key in existing else value)
        for key, value in incoming.items()
    }


def _merge_proxy_params(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """还原保留占位符的代理密码或带凭据 URL。"""
    merged = dict(incoming)
    if merged.get("password") == REDACTED_SECRET and isinstance(existing.get("password"), str):
        merged["password"] = existing["password"]
    old_url = existing.get("url")
    new_url = merged.get("url")
    if (
        isinstance(old_url, str)
        and isinstance(new_url, str)
        and new_url == _safe_redact_url(old_url)
    ):
        merged["url"] = old_url
    old_urls = existing.get("urls")
    new_urls = merged.get("urls")
    if isinstance(old_urls, list) and isinstance(new_urls, list):
        redacted_map = {_safe_redact_url(item): item for item in old_urls if isinstance(item, str)}
        merged["urls"] = [
            redacted_map.get(item, item) if isinstance(item, str) else item for item in new_urls
        ]
    return merged
