"""固定名字的页面清洗函数。不执行调用方传来的代码。"""

from __future__ import annotations

import re

_SCRIPT_STYLE = re.compile(r"(?is)<(script|style)\b[^>]*>.*?</\1>")
_TAG = re.compile(r"(?s)<[^>]+>")
_SPACE = re.compile(r"[ \t]+")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")

CLEAN_FUNCTIONS = (
    "strip_html",
    "collapse_space",
    "drop_empty_lines",
    "first_line",
    "trim",
    "digits",
    "lower",
)


def apply_clean_function(name: str, text: str) -> str:
    """按固定名字清洗一段文本。

    Args:
        name: 内置函数名。
        text: 待清洗文本。

    Returns:
        清洗后的文本。未知名字会抛出 KeyError。
    """
    return _FUNCTIONS[name](text)


def strip_html(text: str) -> str:
    """去掉脚本、样式和标签。"""
    without_blocks = _SCRIPT_STYLE.sub(" ", text)
    return _TAG.sub(" ", without_blocks)


def collapse_space(text: str) -> str:
    """把连续空格压成一个，并去掉行首行尾空白。"""
    return "\n".join(_SPACE.sub(" ", line).strip() for line in text.splitlines())


def drop_empty_lines(text: str) -> str:
    """丢掉空白行。"""
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def first_line(text: str) -> str:
    """只留第一条非空行。"""
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def trim(text: str) -> str:
    """去掉整段首尾空白。"""
    return text.strip()


def digits(text: str) -> str:
    """只留数字，一行一个。"""
    return "\n".join(_NUMBER.findall(text))


def lower(text: str) -> str:
    """转成小写。"""
    return text.lower()


_FUNCTIONS = {
    "strip_html": strip_html,
    "collapse_space": collapse_space,
    "drop_empty_lines": drop_empty_lines,
    "first_line": first_line,
    "trim": trim,
    "digits": digits,
    "lower": lower,
}
