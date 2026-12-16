"""健康检查、插件目录、总览和通知。"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from starwatch_core.bootstrap import plugin_catalog
from starwatch_core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from starwatch_core.cron import utcnow
from starwatch_core.schemas import (
    Health,
    Notification,
    Page,
    PluginInfo,
    ScheduleTimezone,
    Stats,
    User,
)
from starwatch_scheduler.auth import owner_scope, require_user
from starwatch_scheduler.documents import start_of_local_day
from starwatch_scheduler.repository import TaskRepository

router = APIRouter(tags=["system"])


class ReadNotifications(BaseModel):
    """标记已读。ids 为空时表示全部未读。"""

    model_config = ConfigDict(extra="forbid")
    ids: list[str] | None = None


class ReadResult(BaseModel):
    """标记已读的条数。"""

    model_config = ConfigDict(extra="forbid")
    updated: int = Field(ge=0)


def _repo(request: Request) -> TaskRepository:
    """从应用状态取出存储。"""
    repo: TaskRepository = request.app.state.repo
    return repo


@router.get("/health", response_model=Health)
async def health(request: Request) -> Health | JSONResponse:
    """检查调度器和数据库。内存试验不把存储报成 MongoDB。"""
    settings = request.app.state.settings
    storage_ok = await _repo(request).ping()
    mongo: Literal["ok", "down", "skipped"] = (
        "skipped" if settings.repository_backend == "memory" else "ok" if storage_ok else "down"
    )
    body = Health(
        status="ok" if storage_ok else "degraded",
        service="scheduler",
        mongo=mongo,
        edition=settings.edition,
    )
    if not storage_ok:
        return JSONResponse(status_code=503, content=body.model_dump())
    return body


class AgentTool(BaseModel):
    """其他程序可以调用的一个接口。"""

    model_config = ConfigDict(extra="forbid")
    name: str
    method: Literal["GET", "POST"]
    path: str
    summary: str


_AGENT_TOOLS = (
    AgentTool(name="list_tasks", method="GET", path="/api/tasks", summary="列出监控任务"),
    AgentTool(name="create_task", method="POST", path="/api/tasks", summary="创建监控任务"),
    AgentTool(
        name="run_task",
        method="POST",
        path="/api/tasks/{id}/run",
        summary="立即运行一次任务",
    ),
    AgentTool(name="get_run", method="GET", path="/api/runs/{id}", summary="读取一次运行结果"),
    AgentTool(
        name="import_request", method="POST", path="/api/debug/import", summary="解析 URL 或 cURL"
    ),
    AgentTool(
        name="debug_request", method="POST", path="/api/debug/run", summary="多请求库各试跑一次"
    ),
    AgentTool(
        name="debug_history",
        method="GET",
        path="/api/debug/saved/history",
        summary="查看当前账号的试跑历史",
    ),
    AgentTool(
        name="preview_json",
        method="POST",
        path="/api/debug/preview",
        summary="从样本验证 JSONPath 和整数提取",
    ),
    AgentTool(
        name="monitor_templates",
        method="GET",
        path="/api/debug/saved/templates",
        summary="查看自己创建的模板",
    ),
    AgentTool(
        name="task_metrics", method="GET", path="/api/tasks/{id}/metrics", summary="读取数值趋势"
    ),
    AgentTool(
        name="export_request_code",
        method="POST",
        path="/api/debug/code",
        summary="按当前请求导出 Python 代码",
    ),
    AgentTool(
        name="list_plugins",
        method="GET",
        path="/api/plugins",
        summary="查看请求、提取和代理槽位",
    ),
)


@router.get("/tools", response_model=list[AgentTool])
async def tools() -> list[AgentTool]:
    """列出可供其他程序调用的接口。"""
    return list(_AGENT_TOOLS)


@router.get("/plugins", response_model=list[PluginInfo])
async def plugins() -> list[PluginInfo]:
    """列出全部插件槽位。"""
    return plugin_catalog()


@router.get("/stats", response_model=Stats)
async def stats(
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    timezone: ScheduleTimezone | None = None,
) -> Stats:
    """按账号显示时区统计今日运行，旧调用沿用服务配置。"""
    settings = request.app.state.settings
    return await _repo(request).stats(
        start_of_local_day(utcnow(), timezone or settings.app_timezone),
        owner_id=owner_scope(request, user),
    )


@router.get("/notifications", response_model=Page[Notification])
async def list_notifications(
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[Notification]:
    """分页列出应用内通知。"""
    items, total = await _repo(request).list_notifications(
        limit=limit,
        offset=offset,
        unread_only=unread_only,
        owner_id=owner_scope(request, user),
    )
    if items:
        available = await _repo(request).available_runs(
            [item.run_id for item in items], owner_scope(request, user)
        )
        items = [
            item.model_copy(update={"run_available": item.run_id in available}) for item in items
        ]
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/notifications/read", response_model=ReadResult)
async def mark_read(
    body: ReadNotifications,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> ReadResult:
    """把通知标为已读。"""
    updated = await _repo(request).mark_notifications_read(
        body.ids, owner_id=owner_scope(request, user)
    )
    return ReadResult(updated=updated)
