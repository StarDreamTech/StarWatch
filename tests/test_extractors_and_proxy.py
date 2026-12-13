"""提取器和代理槽位。"""

from __future__ import annotations

import pytest

from starwatch_core.errors import ExtractError, PluginNotImplementedError, ProxyConfigError
from starwatch_core.extractors import (
    ai_extractor,
    css_extractor,
    filter_extractor,
    html_with_absolute_links,
    jsonpath_extractor,
    markdown_extractor,
    python_extractor,
    regex_extractor,
    xpath_extractor,
)
from starwatch_core.proxies import direct_proxy, pool_api_proxy, rotating_proxy, static_proxy
from starwatch_core.schemas import ExtractRule


def test_extractors_pull_named_values() -> None:
    """四种提取器都能从示例文档里取出文本。"""
    html = "<html><h1>星哨</h1><a href='https://example.com'>链接</a></html>"
    assert css_extractor.extract(html, ExtractRule(name="title", kind="css", expression="h1")) == [
        "星哨"
    ]
    assert css_extractor.extract(
        html,
        ExtractRule(name="href", kind="css", expression="a", attribute="href"),
    ) == ["https://example.com"]
    assert xpath_extractor.extract(
        html, ExtractRule(name="title", kind="xpath", expression="//h1")
    ) == ["星哨"]
    body = '{"data": {"items": [{"name": "甲"}, {"name": "乙"}]}}'
    assert jsonpath_extractor.extract(
        body,
        ExtractRule(name="names", kind="jsonpath", expression="$.data.items[*].name"),
    ) == ["甲", "乙"]
    assert regex_extractor.extract(
        "价格 12 元", ExtractRule(name="price", kind="regex", expression=r"(\d+)")
    ) == ["12"]


def test_invalid_regex_is_rejected() -> None:
    """坏掉的正则在保存前就会失败。"""
    with pytest.raises(ExtractError):
        regex_extractor.validate(ExtractRule(name="bad", kind="regex", expression="("))


def test_markdown_keeps_structure_images_and_absolute_links() -> None:
    html = """<html><head><base href="/docs/"></head><body><nav>忽略导航</nav>
    <article><h1>更新</h1><p><strong>重点</strong> <a href="../guide">指南</a></p>
    <ul><li>第一项</li></ul><img data-src="images/new.png" alt="新图">
    <script>alert('不要保留')</script></article></body></html>"""
    source = html_with_absolute_links(html, "https://example.com/redirected/page")
    rule = ExtractRule(name="正文", kind="markdown", expression="article")
    markdown_extractor.validate(rule)
    result = markdown_extractor.extract(source, rule)[0]
    assert "# 更新" in result
    assert "**重点**" in result
    assert "[指南](https://example.com/guide)" in result
    assert "![新图](https://example.com/docs/images/new.png)" in result
    assert "第一项" in result
    assert "忽略导航" not in result
    assert "不要保留" not in result
    with pytest.raises(ExtractError):
        markdown_extractor.validate(rule.model_copy(update={"attribute": "src"}))


@pytest.mark.asyncio
async def test_proxy_providers() -> None:
    """直连、静态、轮询和代理池存根的行为稳定。"""
    direct = await direct_proxy.resolve({})
    assert direct.url is None
    static = await static_proxy.resolve({"url": "http://127.0.0.1:8088"})
    assert static.url == "http://127.0.0.1:8088"
    with pytest.raises(ProxyConfigError):
        static_proxy.validate({"url": "ftp://example.com"})
    first = await rotating_proxy.resolve({"urls": ["http://10.0.0.1:1", "socks5://10.0.0.2:2"]})
    second = await rotating_proxy.resolve({"urls": ["http://10.0.0.1:1", "socks5://10.0.0.2:2"]})
    assert first.url != second.url
    with pytest.raises(PluginNotImplementedError):
        await pool_api_proxy.resolve({"endpoint": "http://pool.internal"})


@pytest.mark.asyncio
async def test_static_proxy_accepts_scheme_server_and_port() -> None:
    """分项字段能组装出代理 URL，socks 视为 socks5。"""
    static_proxy.validate({"scheme": "socks5", "server": "127.0.0.1", "port": 1080})
    choice = await static_proxy.resolve(
        {"type": "socks", "host": "[::1]", "port": "1080", "username": "user", "password": "p@ss"}
    )
    assert choice.url == "socks5://user:p%40ss@[::1]:1080"
    assert choice.label == "socks5://***@[::1]:1080"
    assert "p@ss" not in choice.label


def test_filter_and_python_use_named_functions_only() -> None:
    """过滤器和内置函数按固定名字清洗，拒绝任意代码。"""
    html = "<style>hide</style><p>价格 12 元</p>"
    rule = ExtractRule(name="正文", kind="filter", expression="strip_html|collapse_space|trim")
    filter_extractor.validate(rule)
    cleaned = filter_extractor.extract(html, rule)
    assert cleaned == ["价格 12 元"]
    assert "hide" not in cleaned[0]
    first = python_extractor.extract(
        "  甲  \n乙", ExtractRule(name="首行", kind="python", expression="first_line")
    )
    assert first == ["甲"]
    with pytest.raises(ExtractError, match="只能"):
        python_extractor.validate(ExtractRule(name="坏", kind="python", expression="os.system"))


def test_model_clean_fails_without_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """没有清洗地址时，模型清洗明确失败。"""
    monkeypatch.delenv("STARWATCH_AI_ENDPOINT", raising=False)
    with pytest.raises(ExtractError, match="未启用"):
        ai_extractor.extract("正文", ExtractRule(name="说明", kind="ai", expression="只要价格"))


def test_static_proxy_rejects_unknown_scheme_and_incomplete_fields() -> None:
    """未知协议和缺字段在保存前失败，错误只列出支持的协议名。"""
    with pytest.raises(ProxyConfigError, match="socks5h"):
        static_proxy.validate({"scheme": "other", "server": "127.0.0.1", "port": 1})
    with pytest.raises(ProxyConfigError):
        static_proxy.validate({"server": "127.0.0.1"})
    with pytest.raises(ProxyConfigError, match="用户名"):
        static_proxy.validate(
            {"scheme": "https", "server": "proxy.example", "port": 443, "password": "secret"}
        )
