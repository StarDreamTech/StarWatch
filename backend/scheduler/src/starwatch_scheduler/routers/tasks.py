"""任务的增删改查和手动运行。"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool

from starwatch_core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from starwatch_core.errors import NotFoundError, UnauthorizedError
from starwatch_core.redaction import redact_task
from starwatch_core.schemas import (
    MetricSample,
    Run,
    ScheduleInput,
    Task,
    TaskCreate,
    TaskNamePatch,
    TaskPatch,
    User,
)
from starwatch_scheduler.activity import TaskPage
from starwatch_scheduler.auth import owner_scope, require_user
from starwatch_scheduler.config import SEARCH_MAX_LENGTH
from starwatch_scheduler.executor import execute_task, run_manual
from starwatch_scheduler.task_service import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _tasks(request: Request) -> TaskService:
    """从应用状态取出任务服务。"""
    service: TaskService = request.app.state.tasks
    return service


@router.get("", response_model=TaskPage)
async def list_tasks(
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    task_type: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=SEARCH_MAX_LENGTH)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
    include_activity: bool = False,
) -> TaskPage:
    """分页列出任务，可按类型和关键字过滤。"""
    items, total = await _tasks(request).list_tasks(
        task_type=task_type,
        query=q,
        limit=limit,
        offset=offset,
        owner_id=owner_scope(request, user),
    )
    return TaskPage(
        activity=await request.app.state.repo.activity(items) if include_activity else None,
        items=[redact_task(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=Task, status_code=201)
async def create_task(
    body: TaskCreate,
    request: Request,
    background: BackgroundTasks,
    user: Annotated[User | None, Depends(require_user)],
    run_on_create: bool = False,
) -> Task:
    """创建任务。可在返回创建结果后立即执行首次正式采集。"""
    task = await _tasks(request).create_task(
        body, owner_id=owner_scope(request, user), run_on_create=run_on_create
    )
    if run_on_create:
        background.add_task(
            execute_task,
            task,
            repo=request.app.state.repo,
            fetcher=request.app.state.fetcher,
            notifier=request.app.state.notifier,
        )
    return redact_task(task)


@router.post("/schedule-preview")
async def preview_schedule(
    body: ScheduleInput,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    task_id: str | None = None,
) -> list[datetime]:
    """预览接下来三次运行，使用与任务执行相同的调度逻辑。"""
    return await _tasks(request).preview_schedule(
        body, task_id, owner_id=owner_scope(request, user)
    )


@router.get("/{task_id}", response_model=Task)
async def get_task(
    task_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Task:
    """读取一个任务。"""
    return redact_task(await _tasks(request).get_task(task_id, owner_id=owner_scope(request, user)))


@router.put("/{task_id}", response_model=Task)
async def replace_task(
    task_id: str,
    body: TaskCreate,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Task:
    """整体替换任务配置。"""
    return redact_task(
        await _tasks(request).replace_task(task_id, body, owner_id=owner_scope(request, user))
    )


@router.patch("/{task_id}", response_model=Task)
async def patch_task(
    task_id: str,
    body: TaskPatch,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Task:
    """切换任务启用状态。"""
    return redact_task(
        await _tasks(request).set_enabled(
            task_id, body.enabled, owner_id=owner_scope(request, user)
        )
    )


class Visibility(BaseModel):
    """单独确认公开或取消公开。"""

    model_config = ConfigDict(extra="forbid")
    is_public: StrictBool


@router.patch("/{task_id}/visibility", response_model=Task)
async def set_visibility(
    task_id: str,
    body: Visibility,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Task:
    """只能由创建者授权发布。"""
    owner = owner_scope(request, user)
    if not owner:
        raise UnauthorizedError("请登录后设置公开状态")
    task = await request.app.state.repo.set_visibility(task_id, owner, body.is_public)
    if not task:
        raise NotFoundError("任务不存在")
    return redact_task(task)


@router.patch("/{task_id}/name", response_model=Task)
async def rename_task(
    task_id: str,
    body: TaskNamePatch,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Task:
    """只修改任务名称。"""
    return redact_task(
        await _tasks(request).rename_task(task_id, body.name, owner_id=owner_scope(request, user))
    )


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> None:
    """删除任务。历史运行记录会保留。"""
    await _tasks(request).delete_task(task_id, owner_id=owner_scope(request, user))


@router.post("/{task_id}/run", response_model=Run)
async def run_task(
    task_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Run:
    """立即运行任务。压测会占用调度器的压测并发名额之外的这次手动调用。"""
    await _tasks(request).get_task(task_id, owner_id=owner_scope(request, user))
    return await run_manual(
        task_id,
        repo=request.app.state.repo,
        fetcher=request.app.state.fetcher,
        notifier=request.app.state.notifier,
    )


@router.get("/{task_id}/metrics")
async def task_metrics(
    task_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    limit: Annotated[int, Query(ge=1, le=2000)] = 90,
    offset: Annotated[int, Query(ge=0)] = 0,
    since: AwareDatetime | None = None,
    until: AwareDatetime | None = None,
) -> list[MetricSample]:
    """按采集时间读取当前用户的曲线样本，起止时间均包含在内。"""
    owner = owner_scope(request, user)
    await _tasks(request).get_task(task_id, owner_id=owner)
    samples: list[MetricSample] = await request.app.state.repo.metric_samples(
        task_id, owner, limit, since=since, until=until, offset=offset
    )
    return samples
