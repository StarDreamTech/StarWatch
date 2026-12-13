"""无任务、无数据库写入的请求调试台。"""

from __future__ import annotations

import asyncio
from typing import Literal
from urllib.parse import urljoin, urlsplit

from fastapi import APIRouter, Depends, Request
from parsel import Selector
from pydantic import BaseModel, ConfigDict, Field, model_validator

from starwatch_core.debugging import (
    DEBUG_LIBRARIES,
    CurlInput,
    DebugLibrary,
    generate_code,
    parse_curl,
)
from starwatch_core.errors import StarWatchError
from starwatch_core.schemas import (
    FetchEnvelope,
    FetchRequest,
    Outcome,
    RequesterConfig,
    RequestSpec,
    TaskType,
)
from starwatch_scheduler.auth import require_user

router = APIRouter(prefix="/debug", tags=["debug"], dependencies=[Depends(require_user)])


class DebugPayload(BaseModel):
    """只允许已经实现的请求库，每库一次，无自动重试。"""

    model_config = ConfigDict(extra="forbid")
    request: RequestSpec
    libraries: list[DebugLibrary] = Field(
        default_factory=lambda: list(DEBUG_LIBRARIES), min_length=1, max_length=3
    )
    extract_links: bool = True

    @model_validator(mode="after")
    def validate_budget(self) -> DebugPayload:
        """限制一次调试的大小和时长。"""
        if len(set(self.libraries)) != len(self.libraries):
            raise ValueError("请求库不能重复选择")
        if self.request.timeout_seconds > 30:
            raise ValueError("调试超时最多 30 秒")
        if len(self.request.model_dump_json()) > 100_000:
            raise ValueError("调试请求最多 100000 字符")
        return self


class CodePayload(BaseModel):
    """导出指定库代码。"""

    model_config = ConfigDict(extra="forbid")
    request: RequestSpec
    library: DebugLibrary


class DebugResult(BaseModel):
    """各库独立的响应、目标内容判断和链接。"""

    response: FetchEnvelope
    links: list[str]
    links_truncated: bool = False
    content_check: Literal["not_checked"] = "not_checked"


@router.post("/import", response_model=RequestSpec)
async def import_curl(payload: CurlInput) -> RequestSpec:
    """导入 URL 或 cURL，只解析，不执行。"""
    try:
        return parse_curl(payload.text)
    except ValueError as exc:
        raise StarWatchError("invalid_curl", str(exc), status_code=422) from exc


@router.post("/code")
async def export_code(payload: CodePayload) -> dict[str, str]:
    """以编辑后的请求生成 Python 代码。"""
    return {"code": generate_code(payload.request, payload.library)}


@router.post("/run", response_model=list[DebugResult])
async def run_debug(payload: DebugPayload, request: Request) -> list[DebugResult]:
    """通过已有抓取器执行，每个库失败互不影响。"""

    async def execute(library: DebugLibrary) -> DebugResult:
        async with request.app.state.debug_slots:
            try:
                response = await request.app.state.fetcher.fetch(
                    FetchRequest(
                        request=payload.request,
                        requester=RequesterConfig(name=library),
                        task_type=TaskType.API_CHECK,
                    )
                )
            except StarWatchError as exc:
                response = FetchEnvelope(
                    requester=library,
                    outcome=Outcome.FAILURE,
                    error_type=exc.code,
                    error_message=exc.message,
                )
        links: list[str] = []
        truncated = False
        if payload.extract_links and response.body:
            links, truncated = extract_page_links(
                response.body, response.final_url or str(payload.request.url)
            )
        return DebugResult(response=response, links=links, links_truncated=truncated)

    return list(await asyncio.gather(*(execute(library) for library in payload.libraries)))


def extract_page_links(body: str, base_url: str) -> tuple[list[str], bool]:
    """按文档 base 或最终 URL 转绝对链接，去重并只保留 HTTP(S)。"""
    document = Selector(text=body, type="html")
    html_base = document.css("base::attr(href)").get()
    base = _http_link(base_url, html_base) if html_base else base_url
    base = base or base_url
    links: list[str] = []
    seen: set[str] = set()
    for href in document.css("a::attr(href)").getall():
        link = _http_link(base, href.strip())
        if not link or link in seen:
            continue
        if len(links) >= 1000:
            return links, True
        seen.add(link)
        links.append(link)
    return links, False


def _http_link(base: str, href: str) -> str | None:
    """忽略页面中损坏的地址，避免一条坏链接中断所有库的结果。"""
    try:
        link = urljoin(base, href)
        parts = urlsplit(link)
        return link if parts.scheme in {"http", "https"} and parts.netloc else None
    except ValueError:
        return None
