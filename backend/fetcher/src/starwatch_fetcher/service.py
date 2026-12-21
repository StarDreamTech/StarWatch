"""把请求器、代理和提取器串成一次归一化抓取。"""

from __future__ import annotations

import asyncio
import json
from typing import cast

from starwatch_core.bootstrap import extractors, proxies, register_builtins, requesters
from starwatch_core.classify import ClassifiedExchange, RawExchange, classify_exchange
from starwatch_core.errors import (
    ExtractError,
    PluginNotImplementedError,
    ProxyConfigError,
    UnsafeUrlError,
)
from starwatch_core.extractors import html_with_absolute_links, typed_values
from starwatch_core.netsec import (
    allow_private_networks_from_env,
    guard_redirects,
    validate_outbound_url,
)
from starwatch_core.protocols import Extractor, ProxyProvider, Requester
from starwatch_core.schemas import FetchEnvelope, FetchRequest, LoadSummary, Outcome


class FetchService:
    """无状态抓取。不写数据库。"""

    def __init__(self, *, allow_private_networks: bool | None = None) -> None:
        """初始化抓取服务。

        Args:
            allow_private_networks: 是否允许访问私网/回环地址；为空时读环境变量。
        """
        self._allow_private_networks = allow_private_networks

    def _allow_private(self) -> bool:
        if self._allow_private_networks is not None:
            return self._allow_private_networks
        return allow_private_networks_from_env()

    async def execute(self, payload: FetchRequest) -> FetchEnvelope:
        """按任务选择的插件执行一次抓取或一小段压测。

        Args:
            payload: 调度器发来的请求描述。

        Returns:
            归一化结果。未实现的插件会变成明确的失败，而不是空成功。
        """
        register_builtins()
        requester = cast(Requester, requesters.get(payload.requester.name))
        provider = cast(ProxyProvider, proxies.get(payload.proxy.provider))
        if not requester.implemented:
            return _failed(
                payload,
                "requester_unavailable",
                f"请求器 {payload.requester.name} 尚未实现",
            )
        allow_private = self._allow_private()
        try:
            await validate_outbound_url(str(payload.request.url), allow_private=allow_private)
        except UnsafeUrlError as exc:
            return _failed(payload, "ssrf_blocked", exc.message)
        try:
            proxy = await provider.resolve(payload.proxy.params)
        except PluginNotImplementedError as exc:
            return _failed(payload, "proxy_unavailable", str(exc))
        except ProxyConfigError as exc:
            return _failed(payload, "invalid_proxy", exc.message)
        if payload.load is not None and payload.task_type.value == "load_test":
            from starwatch_fetcher.load import run_load

            with guard_redirects(allow_private=allow_private):
                return await run_load(
                    requester,
                    payload.request,
                    provider,
                    payload.proxy.params,
                    payload.load,
                    allow_private=allow_private,
                )
        try:
            with guard_redirects(allow_private=allow_private):
                raw = await requester.execute(payload.request, proxy)
        except UnsafeUrlError as exc:
            return _failed(payload, "ssrf_blocked", f"重定向被拦截：{exc.message}")
        except PluginNotImplementedError as exc:
            return _failed(payload, "requester_unavailable", str(exc))
        except (ValueError, UnicodeError) as exc:
            return _failed(payload, "invalid_request", f"请求参数无法发送：{exc}")
        if raw.final_url and raw.final_url != str(payload.request.url):
            try:
                await validate_outbound_url(raw.final_url, allow_private=allow_private)
            except UnsafeUrlError as exc:
                return _failed(payload, "ssrf_blocked", f"重定向被拦截：{exc.message}")
        extracted, extract_error = await _extract(payload, raw.body, raw.final_url)
        envelope = envelope_from_exchange(raw, extracted, requester.name, proxy.label, load=None)
        if extract_error and envelope.outcome is Outcome.SUCCESS:
            return envelope.model_copy(
                update={
                    "outcome": Outcome.FAILURE,
                    "error_type": "extract",
                    "error_message": extract_error,
                }
            )
        return envelope


def envelope_from_exchange(
    raw: RawExchange,
    extracted: dict[str, list[str]],
    requester: str,
    proxy_label: str,
    load: LoadSummary | None,
) -> FetchEnvelope:
    """把原始交换和分类结果收成抓取器响应。"""
    classified: ClassifiedExchange = classify_exchange(raw)
    return FetchEnvelope(
        outcome=classified.outcome,
        error_type=classified.error_type,
        error_message=classified.error_message,
        status_code=raw.status_code,
        latency_ms=raw.latency_ms,
        headers=raw.headers,
        body=raw.body,
        body_truncated=raw.body_truncated,
        extracted=extracted,
        final_url=raw.final_url,
        requester=requester,
        proxy_label=proxy_label,
        load=load,
    )


async def _extract(
    payload: FetchRequest, body: str, final_url: str | None
) -> tuple[dict[str, list[str]], str | None]:
    """执行全部提取规则。编译期没有拦住的运行时错误返回说明。"""
    extracted: dict[str, list[str]] = {}
    if payload.target_type == "json" and body.strip():
        try:
            json.loads(body)
        except ValueError:
            return extracted, "检测对象选择了 JSON，但响应不是合法 JSON"
    for rule in payload.extract_rules:
        extractor = cast(Extractor, extractors.get(rule.kind))
        try:
            source = body
            if rule.kind == "markdown" and body.strip():
                source = html_with_absolute_links(body, final_url or str(payload.request.url))
            extracted[rule.name] = typed_values(
                rule, await asyncio.to_thread(extractor.extract, source, rule)
            )
        except (ExtractError, ValueError) as exc:
            return extracted, str(exc)
    return extracted, None


def _failed(payload: FetchRequest, error_type: str, message: str) -> FetchEnvelope:
    """构造没有发生网络请求的失败结果。"""
    return FetchEnvelope(
        outcome=Outcome.FAILURE,
        error_type=error_type,
        error_message=message,
        requester=payload.requester.name,
        proxy_label=payload.proxy.provider,
    )
