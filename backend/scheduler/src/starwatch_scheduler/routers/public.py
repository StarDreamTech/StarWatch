"""无需登录的公开展示，只使用展示专用的返回模型。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import AwareDatetime

from starwatch_core.errors import NotFoundError
from starwatch_core.schemas import MetricSample, Page, Task
from starwatch_scheduler.activity import PublicDetail, PublicRun, PublicTask
from starwatch_scheduler.repository import TaskRepository


def no_cache(response: Response) -> None:
    """取消公开后不能从共享缓存再次加载。"""
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/public/tasks", tags=["public"], dependencies=[Depends(no_cache)])


async def visible_task(task_id: str, request: Request) -> Task:
    """未公开和不存在对访客返回同样的结果。"""
    repo: TaskRepository = request.app.state.repo
    task = await repo.get_task(task_id)
    if not task or not task.is_public or not task.owner_id:
        raise NotFoundError("任务不存在或已取消公开")
    return task


@router.get("")
async def directory(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[PublicTask]:
    """列出已公开的任务。"""
    repo: TaskRepository = request.app.state.repo
    tasks, total = await repo.public_tasks(limit, offset)
    return Page(
        items=[PublicTask.from_task(t) for t in tasks], total=total, limit=limit, offset=offset
    )


@router.get("/{task_id}")
async def detail(request: Request, task: Annotated[Task, Depends(visible_task)]) -> PublicDetail:
    """返回公开名称、整数指标名称及近期状态，无私有日志链接。"""
    repo: TaskRepository = request.app.state.repo
    activity = (await repo.activity([task])).get(task.id)
    if activity is None:
        raise NotFoundError("任务不存在或已取消公开")
    return PublicDetail(
        **PublicTask.from_task(task).model_dump(),
        runs=[
            PublicRun(
                outcome=r.outcome,
                started_at=r.started_at,
                latency_ms=r.latency_ms,
                status_code=r.status_code,
            )
            for r in activity.runs
        ],
    )


@router.get("/{task_id}/metrics")
async def metrics(
    request: Request,
    task: Annotated[Task, Depends(visible_task)],
    limit: Annotated[int, Query(ge=1, le=2000)] = 90,
    offset: Annotated[int, Query(ge=0)] = 0,
    since: AwareDatetime | None = None,
    until: AwareDatetime | None = None,
) -> list[MetricSample]:
    """仅允许获取当前整数规则对应的样本，已移除字段不再公开。"""
    names = set(PublicTask.from_task(task).metrics)
    if not names:
        return []
    repo: TaskRepository = request.app.state.repo
    samples = await repo.metric_samples(
        task.id, task.owner_id, limit, since=since, until=until, offset=offset
    )
    return [
        MetricSample(
            started_at=s.started_at, metrics={k: v for k, v in s.metrics.items() if k in names}
        )
        for s in samples
    ]
