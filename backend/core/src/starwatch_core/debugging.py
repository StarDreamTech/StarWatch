"""cURL 导入与代码导出。只解析文字，不运行命令或读取本地文件。"""

from __future__ import annotations

import base64
import shlex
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


def parse_curl(text: str) -> RequestSpec:
    """解析常用浏览器复制的 cURL；未知选项明确拒绝。"""
    text = text.strip()
    if text.startswith(("http://", "https://")):
        return RequestSpec.model_validate({"url": text})
    tokens = shlex.split(text.replace("\\\r\n", "").replace("\\\n", ""))
    if not tokens or tokens.pop(0) != "curl":
        raise ValueError("请粘贴 HTTP(S) URL 或以 curl 开头的命令（POSIX 格式）")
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
