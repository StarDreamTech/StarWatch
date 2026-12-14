"""CSS、XPath、JSONPath、正则、Markdown、过滤器、内置函数和可选模型清洗。"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx
from jsonpath_ng.ext import parse as parse_jsonpath
from markdownify import markdownify
from parsel import Selector

from starwatch_core.cleaners import CLEAN_FUNCTIONS, apply_clean_function
from starwatch_core.constants import MAX_EXTRACT_MATCHES, MODEL_CLEAN_CHARS
from starwatch_core.errors import ExtractError
from starwatch_core.schemas import ExtractRule
from starwatch_core.textutil import clip_text, normalize_lines

_FUNCTION_LIST = "、".join(CLEAN_FUNCTIONS)
_MODEL_TIMEOUT_SECONDS = 30.0

_TEXT_XPATH = "/text()"
_ATTR_XPATH = "/@"


class CssExtractor:
    """用 CSS 选择器提取文本或属性。"""

    name = "css"
    description = "CSS 选择器。默认取元素文本，也可以指定 attribute。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """编译选择器，提前发现语法错误。"""
        try:
            Selector(text="<html></html>").css(rule.expression)
        except (ValueError, TypeError) as exc:
            raise ExtractError(f"CSS 选择器无效：{rule.expression}") from exc

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """提取 CSS 匹配到的文本或属性。"""
        selector = Selector(text=body)
        if rule.attribute:
            values = [
                node.attrib.get(rule.attribute, "")
                for node in selector.css(rule.expression)
                if rule.attribute in node.attrib
            ]
            return normalize_lines(values)[:MAX_EXTRACT_MATCHES]
        expression = rule.expression if "::" in rule.expression else f"{rule.expression}::text"
        return normalize_lines(selector.css(expression).getall())[:MAX_EXTRACT_MATCHES]


class XPathExtractor:
    """用 XPath 提取节点字符串值或属性。"""

    name = "xpath"
    description = "XPath。默认取节点字符串值；表达式已含 /text() 或 /@ 时按原表达式取值。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """编译 XPath。"""
        try:
            Selector(text="<html></html>").xpath(rule.expression)
        except (ValueError, TypeError) as exc:
            raise ExtractError(f"XPath 无效：{rule.expression}") from exc

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """提取 XPath 匹配。"""
        selector = Selector(text=body)
        if rule.attribute:
            values = [
                node.attrib.get(rule.attribute, "")
                for node in selector.xpath(rule.expression)
                if rule.attribute in node.attrib
            ]
            return normalize_lines(values)[:MAX_EXTRACT_MATCHES]
        expression = rule.expression.strip()
        if expression.endswith(_TEXT_XPATH) or _ATTR_XPATH in expression:
            values = selector.xpath(expression).getall()
        else:
            values = selector.xpath(expression).xpath("string(.)").getall()
        return normalize_lines(values)[:MAX_EXTRACT_MATCHES]


def typed_values(rule: ExtractRule, values: list[str]) -> list[str]:
    """Integer fields require one exact JS-safe integer. Preserve the snapshot wire format."""
    if rule.value_type == "text":
        return values
    if len(values) != 1 or not re.fullmatch(r"[+-]?[0-9]+", values[0]):
        raise ExtractError(f"「{rule.name}」需要一个整数，请检查路径与字段类型")
    value = int(values[0])
    if abs(value) > 2**53 - 1:
        raise ExtractError(f"「{rule.name}」超出可绘制的整数范围")
    return [str(value)]


class JsonPathExtractor:
    """用 JSONPath 从 JSON 正文取值。"""

    name = "jsonpath"
    description = "JSONPath，例如 $.data.items[*].name。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """编译 JSONPath。"""
        try:
            parse_jsonpath(rule.expression)
        except Exception as exc:
            raise ExtractError(f"JSONPath 无效：{rule.expression}") from exc

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """解析 JSON 并返回匹配值的字符串形式。"""
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ExtractError("响应不是合法 JSON，无法使用 JSONPath") from exc
        matches = parse_jsonpath(rule.expression).find(payload)
        values = [_stringify(match.value) for match in matches]
        return normalize_lines(values)[:MAX_EXTRACT_MATCHES]


class RegexExtractor:
    """用正则表达式提取捕获结果。"""

    name = "regex"
    description = "Python 正则。有捕获组时拼接各个分组。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """编译正则。"""
        try:
            re.compile(rule.expression)
        except re.error as exc:
            raise ExtractError(f"正则无效：{exc}") from exc

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """返回 findall 的结果。"""
        try:
            found = re.findall(rule.expression, body)
        except re.error as exc:
            raise ExtractError(f"正则无效：{exc}") from exc
        values: list[str] = []
        for item in found[:MAX_EXTRACT_MATCHES]:
            if isinstance(item, tuple):
                values.append(" ".join(part for part in item if part))
            else:
                values.append(str(item))
        return normalize_lines(values)


class MarkdownExtractor:
    """把 CSS 选择的 HTML 区域转换成保留图片和链接的 Markdown。"""

    name = "markdown"
    description = "CSS 选择 HTML 区域并转为 Markdown，保留标题、列表、图片和链接。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """Markdown 选择器必须选择元素，不能提取文本或属性。"""
        if rule.attribute or "::" in rule.expression:
            raise ExtractError("Markdown 提取需要 CSS 元素选择器，不能指定属性或伪元素")
        css_extractor.validate(rule)

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """转换选中区域，保持 Markdown 的段落和代码换行。"""
        values = [
            markdownify(
                node.get(),
                heading_style="ATX",
                autolinks=False,
                keep_inline_images_in=["a", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6"],
            )
            for node in Selector(text=body).css(rule.expression)[:MAX_EXTRACT_MATCHES]
        ]
        return normalize_lines(values)


class FilterExtractor:
    """按固定函数名依次清洗整段文本。"""

    name = "filter"
    description = "过滤器。expression 用 | 连接内置函数名，不执行任意代码。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """检查函数链。"""
        _reject_attribute(rule)
        _function_chain(rule.expression)

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """依次套用函数，再按行返回。"""
        text = body
        for name in _function_chain(rule.expression):
            text = apply_clean_function(name, text)
        return normalize_lines(text.splitlines())[:MAX_EXTRACT_MATCHES]


class PythonFunctionExtractor:
    """调用一个内置 Python 函数。不执行调用方写的代码。"""

    name = "python"
    description = "内置 Python 函数。expression 填写一个固定函数名，不执行任意代码。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """只接受一个函数名。"""
        _reject_attribute(rule)
        _one_function(rule.expression)

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """运行这一个函数。"""
        text = apply_clean_function(_one_function(rule.expression), body)
        return normalize_lines(text.splitlines())[:MAX_EXTRACT_MATCHES]


class AiExtractor:
    """可选的模型清洗。没有配置地址时明确失败，不假装成功。"""

    name = "ai"
    description = "可选的模型清洗。未配置清洗地址时会失败，请改用 XPath、过滤器或内置函数。"
    implemented = True

    def validate(self, rule: ExtractRule) -> None:
        """只要求一段说明，保存时不访问外部服务。"""
        _reject_attribute(rule)
        if not rule.expression.strip():
            raise ExtractError("模型清洗需要填写说明")

    def extract(self, body: str, rule: ExtractRule) -> list[str]:
        """把说明和正文发给配置的清洗地址。"""
        endpoint = os.environ.get("STARWATCH_AI_ENDPOINT", "").strip()
        if not endpoint:
            raise ExtractError("模型清洗未启用。请改用 XPath、过滤器或内置函数。")
        clipped, _truncated = clip_text(body, MODEL_CLEAN_CHARS)
        headers = {"content-type": "application/json"}
        token = os.environ.get("STARWATCH_AI_TOKEN", "").strip()
        if token:
            headers["authorization"] = f"Bearer {token}"
        try:
            response = httpx.post(
                endpoint,
                json={"instruction": rule.expression.strip(), "text": clipped},
                headers=headers,
                timeout=_MODEL_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ExtractError("模型清洗没有返回结果") from exc
        return _model_values(payload)


def html_with_absolute_links(body: str, base_url: str) -> str:
    """以最终响应地址及 HTML base 为基准，补全链接和懒加载图片地址。"""
    selector = Selector(text=body)
    for image in selector.css("img"):
        if not image.attrib.get("src"):
            source = image.attrib.get("data-src") or image.attrib.get("data-original")
            if source:
                image.root.set("src", source)
    selector.root.make_links_absolute(base_url, resolve_base_href=True)
    return str(selector.get())


def _reject_attribute(rule: ExtractRule) -> None:
    """这些清洗方式不读取 HTML 属性。"""
    if rule.attribute:
        raise ExtractError("过滤器、内置函数和模型清洗不使用属性")


def _function_chain(expression: str) -> list[str]:
    """拆开用 | 连接的函数名。"""
    names = [item.strip() for item in expression.split("|")]
    if not names or any(not item for item in names):
        raise ExtractError(f"过滤器需要内置函数：{_FUNCTION_LIST}")
    for name in names:
        if name not in CLEAN_FUNCTIONS:
            raise ExtractError(f"未知函数 {name}。只能使用：{_FUNCTION_LIST}")
    return names


def _one_function(expression: str) -> str:
    """读取单独一个函数名。"""
    name = expression.strip()
    if "|" in name or name not in CLEAN_FUNCTIONS:
        raise ExtractError(f"内置函数只能填写一个名字：{_FUNCTION_LIST}")
    return name


def _model_values(payload: object) -> list[str]:
    """读取模型清洗约定的 values 数组。"""
    if not isinstance(payload, dict):
        raise ExtractError('模型清洗需要返回 {"values": [...]}')
    values = payload.get("values")
    if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
        raise ExtractError('模型清洗需要返回 {"values": [...]}')
    return normalize_lines(values)[:MAX_EXTRACT_MATCHES]


def _stringify(value: Any) -> str:
    """把 JSON 值转成稳定的比较文本。"""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


css_extractor = CssExtractor()
xpath_extractor = XPathExtractor()
jsonpath_extractor = JsonPathExtractor()
regex_extractor = RegexExtractor()
markdown_extractor = MarkdownExtractor()
filter_extractor = FilterExtractor()
python_extractor = PythonFunctionExtractor()
ai_extractor = AiExtractor()


def build_css() -> CssExtractor:
    """入口点工厂：CSS 提取器。"""
    return css_extractor


def build_xpath() -> XPathExtractor:
    """入口点工厂：XPath 提取器。"""
    return xpath_extractor


def build_jsonpath() -> JsonPathExtractor:
    """入口点工厂：JSONPath 提取器。"""
    return jsonpath_extractor


def build_regex() -> RegexExtractor:
    """入口点工厂：正则提取器。"""
    return regex_extractor


def build_markdown() -> MarkdownExtractor:
    """入口点工厂：HTML 转 Markdown 提取器。"""
    return markdown_extractor


def build_filter() -> FilterExtractor:
    """入口点工厂：过滤器。"""
    return filter_extractor


def build_python() -> PythonFunctionExtractor:
    """入口点工厂：内置 Python 函数。"""
    return python_extractor


def build_ai() -> AiExtractor:
    """入口点工厂：可选的模型清洗。"""
    return ai_extractor
