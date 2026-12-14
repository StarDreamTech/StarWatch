"""cURL 导入与代码导出。只解析文字，不运行命令或读取本地文件。"""

from __future__ import annotations

import base64
import re
from typing import Literal
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field

from starwatch_core.requesters import _with_user_agent, request_url
from starwatch_core.schemas import RequestSpec

DebugLibrary = Literal["requests", "httpx", "curl_cffi"]
DEBUG_LIBRARIES: tuple[DebugLibrary, ...] = ("requests", "httpx", "curl_cffi")


class CurlInput(BaseModel):
    """待导入的 URL 或 POSIX cURL 命令。"""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=100_000)


_CMD_LINE_CONT = re.compile(r"\^[ \t]*\r?\n")
_POSIX_LINE_CONT = re.compile(r"\\[ \t]*\r?\n")
_ANSI_C_ESCAPES = {
    "a": "\a",
    "b": "\b",
    "e": "\x1b",
    "E": "\x1b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "?": "?",
}


def _is_cmd_curl(text: str) -> bool:
    """判断是否为 Windows CMD 风格的 cURL（Chrome/Edge Copy as cURL (cmd)）。"""
    return '^"' in text or bool(_CMD_LINE_CONT.search(text))


def _split_cmd_curl(text: str) -> list[str]:
    r"""解析 Windows CMD 风格 cURL 参数（支持 ^ 换行、^" 引号、^\^" 内嵌引号与 ^&/^% 转义）。"""
    joined = _CMD_LINE_CONT.sub("", text)
    tokens: list[str] = []
    buf: list[str] = []
    has_token = False
    in_quote = False
    i = 0
    n = len(joined)
    while i < n:
        ch = joined[i]
        if in_quote:
            if joined[i : i + 4] == '^\\^"':
                buf.append('"')
                i += 4
            elif joined[i : i + 2] == '^"':
                in_quote = False
                i += 2
            elif joined[i : i + 2] == '\\"':
                buf.append('"')
                i += 2
            elif ch == '"':
                in_quote = False
                i += 1
            elif ch == "^" and i + 1 < n:
                buf.append(joined[i + 1])
                i += 2
            else:
                buf.append(ch)
                i += 1
            continue

        if ch.isspace():
            if has_token:
                tokens.append("".join(buf))
                buf.clear()
                has_token = False
            i += 1
        elif joined[i : i + 2] == '^"':
            in_quote = True
            has_token = True
            i += 2
        elif ch == '"':
            in_quote = True
            has_token = True
            i += 1
        elif ch == "^" and i + 1 < n:
            buf.append(joined[i + 1])
            has_token = True
            i += 2
        else:
            buf.append(ch)
            has_token = True
            i += 1
    if in_quote:
        raise ValueError("引号未闭合，请检查复制的 cURL 是否完整")
    if has_token:
        tokens.append("".join(buf))
    return tokens


def _decode_ansi_c_escape(text: str, index: int) -> tuple[str, int]:
    """解码 Bash $'...' 字符串中的单个反斜杠转义序列。"""
    n = len(text)
    if index >= n:
        return "\\", index
    ch = text[index]
    if ch in _ANSI_C_ESCAPES:
        return _ANSI_C_ESCAPES[ch], index + 1
    if ch == "x" and index + 2 < n:
        hex_digits = text[index + 1 : index + 3]
        if all(c in "0123456789abcdefABCDEF" for c in hex_digits):
            return chr(int(hex_digits, 16)), index + 3
    if ch in {"u", "U"}:
        width = 4 if ch == "u" else 8
        hex_digits = text[index + 1 : index + 1 + width]
        if len(hex_digits) == width and all(c in "0123456789abcdefABCDEF" for c in hex_digits):
            return chr(int(hex_digits, 16)), index + 1 + width
    return "\\" + ch, index + 1


def _split_posix_curl(text: str) -> list[str]:
    """解析 POSIX / Bash 风格 cURL 参数（支持单双引号与 Bash ANSI-C $'...' 引号）。"""
    joined = _POSIX_LINE_CONT.sub("", text)
    tokens: list[str] = []
    buf: list[str] = []
    has_token = False
    mode: Literal["none", "single", "double", "ansi"] = "none"
    i = 0
    n = len(joined)
    while i < n:
        ch = joined[i]
        if mode == "single":
            if ch == "'":
                mode = "none"
            else:
                buf.append(ch)
            i += 1
        elif mode == "ansi":
            if ch == "'":
                mode = "none"
                i += 1
            elif ch == "\\" and i + 1 < n:
                decoded, i = _decode_ansi_c_escape(joined, i + 1)
                buf.append(decoded)
            else:
                buf.append(ch)
                i += 1
        elif mode == "double":
            if ch == '"':
                mode = "none"
                i += 1
            elif ch == "\\" and i + 1 < n and joined[i + 1] in {'"', "\\", "$", "`", "\n"}:
                if joined[i + 1] != "\n":
                    buf.append(joined[i + 1])
                i += 2
            else:
                buf.append(ch)
                i += 1
        else:
            if ch.isspace():
                if has_token:
                    tokens.append("".join(buf))
                    buf.clear()
                    has_token = False
                i += 1
            elif ch == "$" and i + 1 < n and joined[i + 1] == "'":
                mode = "ansi"
                has_token = True
                i += 2
            elif ch == "'":
                mode = "single"
                has_token = True
                i += 1
            elif ch == '"':
                mode = "double"
                has_token = True
                i += 1
            elif ch == "\\" and i + 1 < n:
                buf.append(joined[i + 1])
                has_token = True
                i += 2
            else:
                buf.append(ch)
                has_token = True
                i += 1
    if mode != "none":
        raise ValueError("引号未闭合，请检查复制的 cURL 是否完整")
    if has_token:
        tokens.append("".join(buf))
    return tokens


def _tokenize_curl(text: str) -> list[str]:
    """自动识别 Windows CMD 或 POSIX/Bash 格式并分词。"""
    if _is_cmd_curl(text):
        return _split_cmd_curl(text)
    return _split_posix_curl(text)


def parse_curl(text: str) -> RequestSpec:
    """解析常用浏览器复制的 cURL（支持 Bash 与 Windows CMD 格式）；未知选项明确拒绝。"""
    text = text.strip()
    if text.startswith(("http://", "https://")):
        return RequestSpec.model_validate({"url": text})
    tokens = _tokenize_curl(text)
    if not tokens or tokens.pop(0).lower() not in {"curl", "curl.exe"}:
        raise ValueError("请粘贴 HTTP(S) URL 或以 curl 开头的命令（支持 Bash / Windows CMD 格式）")
    url = ""
    method: str | None = None
    headers: dict[str, str] = {}
    data: list[str] = []
    get = False
    options: dict[str, object] = {"follow_redirects": False}
    index = 0
    value_options = {
        "-X",
        "--request",
        "-H",
        "--header",
        "-b",
        "--cookie",
        "-d",
        "--data",
        "--data-raw",
        "--data-binary",
        "--data-urlencode",
        "--url",
        "-A",
        "--user-agent",
        "-e",
        "--referer",
        "-u",
        "--user",
        "-m",
        "--max-time",
        "--json",
    }
    while index < len(tokens):
        token = tokens[index]
        index += 1
        inline: str | None = None
        if token.startswith("--") and "=" in token:
            token, inline = token.split("=", 1)
        elif len(token) > 2 and token[:2] in {"-X", "-H", "-b", "-d", "-A", "-e", "-u", "-m"}:
            token, inline = token[:2], token[2:]
        if token in value_options:
            if inline is None:
                if index >= len(tokens):
                    raise ValueError(f"{token} 缺少参数")
                inline = tokens[index]
                index += 1
            value = inline
            if token in {"-X", "--request"}:
                method = value.upper()
            elif token in {"-H", "--header"}:
                if ":" not in value:
                    raise ValueError("请求头必须是 名称: 值，不支持从文件读取")
                key, val = value.split(":", 1)
                if any(key.lower() == existing.lower() for existing in headers):
                    raise ValueError(f"重复请求头 {key} 请合并后导入")
                headers[key] = val.strip()
            elif token in {"-b", "--cookie"}:
                if "=" not in value:
                    raise ValueError("Cookie 只支持直接填写，不读取 Cookie 文件")
                headers["Cookie"] = value
            elif token in {"-A", "--user-agent"}:
                headers["User-Agent"] = value
            elif token in {"-e", "--referer"}:
                headers["Referer"] = value
            elif token in {"-u", "--user"}:
                headers["Authorization"] = "Basic " + base64.b64encode(value.encode()).decode()
            elif token in {"-m", "--max-time"}:
                options["timeout_seconds"] = float(value)
            elif token == "--url":
                if url:
                    raise ValueError("一次只导入一个 URL")
                url = value
            else:
                if value.startswith("@") and token != "--data-raw":
                    raise ValueError("不读取 @文件；请直接粘贴正文")
                if token == "--data-urlencode":
                    if "@" in value.split("=", 1)[0]:
                        raise ValueError("不支持从文件读取表单")
                    key, sep, val = value.partition("=")
                    value = f"{key}={quote(val, safe='')}" if sep else quote(value, safe="")
                data.append(value)
                if token == "--json":
                    for key in ("Content-Type", "Accept"):
                        if not any(existing.lower() == key.lower() for existing in headers):
                            headers[key] = "application/json"
        elif token in {"-L", "--location"}:
            options["follow_redirects"] = True
        elif token in {"-k", "--insecure"}:
            options["verify_tls"] = False
        elif token in {"-I", "--head"}:
            method = "HEAD"
        elif token in {"-G", "--get"}:
            get = True
        elif token in {
            "--compressed",
            "--silent",
            "-s",
            "--show-error",
            "-S",
            "-sS",
            "-i",
            "--include",
        }:
            pass
        elif token.startswith(("http://", "https://")) and not url:
            url = token
        else:
            raise ValueError(f"不支持的 cURL 参数：{token}；请删去或在编辑器中配置")
    if not url:
        raise ValueError("命令中没有 HTTP(S) URL")
    body = "&".join(data) if data else None
    if get and body is not None:
        parts = urlsplit(url)
        url = urlunsplit(parts._replace(query="&".join(filter(None, (parts.query, body)))))
        body = None
    if body is not None and not any(key.lower() == "content-type" for key in headers):
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    return RequestSpec.model_validate(
        {
            **options,
            "url": url,
            "method": method or ("GET" if get or body is None else "POST"),
            "headers": headers,
            "raw_body": body,
        }
    )


def generate_code(spec: RequestSpec, library: DebugLibrary) -> str:
    """导出与当前编辑配置一致的独立 Python 脚本。"""
    lines = {
        "requests": [
            "import requests",
            "",
            "with requests.Session() as client:",
            "    client.trust_env = False",
        ],
        "httpx": [
            "import httpx",
            "",
            f"with httpx.Client(trust_env=False, verify={spec.verify_tls!r}) as client:",
        ],
        "curl_cffi": [
            "from curl_cffi import requests",
            "",
            'with requests.Session(impersonate="chrome", trust_env=False) as client:',
        ],
    }[library]
    args: list[tuple[str, object]] = [
        ("method", spec.method.value),
        ("url", request_url(spec)),
        ("headers", _with_user_agent(spec.headers)),
        ("timeout", spec.timeout_seconds),
        ("follow_redirects" if library == "httpx" else "allow_redirects", spec.follow_redirects),
    ]
    if library != "httpx":
        args.append(("verify", spec.verify_tls))
    if spec.raw_body is not None:
        args.append(("content" if library == "httpx" else "data", spec.raw_body.encode()))
    elif spec.form_body is not None:
        args.append(("data", spec.form_body))
    elif spec.json_body is not None:
        args.append(("json", spec.json_body))
    lines.append(f"    client.cookies.update({spec.cookies!r})")
    lines.append("    response = client.request(")
    lines.extend(f"        {key}={value!r}," for key, value in args)
    lines.extend(
        [
            "    )",
            "    print(response.status_code, response.url)",
            "    print(dict(response.headers))",
            "    print(response.text)",
            "",
        ]
    )
    return "\n".join(lines)
