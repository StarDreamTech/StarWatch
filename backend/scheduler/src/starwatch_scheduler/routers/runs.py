"""运行记录查询。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel, Field

from starwatch_core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from starwatch_core.diff import diff_snapshots
from starwatch_core.errors import NotFoundError, StarWatchError
from starwatch_core.schemas import (
    DiffResult,
    Outcome,
    Page,
    Run,
    RunSummary,
    TaskType,
    User,
    summarize_run,
)
from starwatch_scheduler.auth import owner_scope, require_user
from starwatch_scheduler.repository import TaskRepository

router = APIRouter(prefix="/runs", tags=["runs"])


def _repo(request: Request) -> TaskRepository:
    """从应用状态取出存储。"""
    repo: TaskRepository = request.app.state.repo
    return repo


@router.get("", response_model=Page[RunSummary])
async def list_runs(
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    task_id: Annotated[str | None, Query()] = None,
    outcome: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    since: AwareDatetime | None = None,
    until: AwareDatetime | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[RunSummary]:
    """分页列出运行记录。列表不返回正文。"""
    if outcome is not None:
        try:
            Outcome(outcome)
        except ValueError as exc:
            raise StarWatchError("invalid_outcome", "未知的运行结果", status_code=422) from exc
    if since and until and since >= until:
        raise StarWatchError("invalid_range", "开始日期不能晚于结束日期", status_code=422)
    items, total = await _repo(request).list_runs(
        query=q.strip() if q else None,
        since=since,
        until=until,
        task_id=task_id,
        outcome=outcome,
        limit=limit,
        offset=offset,
        owner_id=owner_scope(request, user),
    )
    return Page(
        items=[summarize_run(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


class SelectedRuns(BaseModel):
    """仅接受非空 ID 清单，不支持用筛选条件直接删除。"""

    ids: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        min_length=1, max_length=MAX_PAGE_LIMIT
    )
    confirmed: bool = Field(strict=True)


@router.post("/delete")
async def delete_runs(
    payload: SelectedRuns, request: Request, user: Annotated[User | None, Depends(require_user)]
) -> dict[str, int]:
    """确认后删除本人勾选的日志，不影响曲线数据。"""
    if not payload.confirmed:
        raise StarWatchError("confirmation_required", "请确认删除所选日志", status_code=422)
    count = await _repo(request).delete_runs(payload.ids, owner_scope(request, user))
    return {"deleted": count}


@router.get("/{run_id}", response_model=Run)
async def get_run(
    run_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
) -> Run:
    """读取一条运行记录，包含正文、差异和压测汇总。"""
    run = await _repo(request).get_run(run_id)
    scope = owner_scope(request, user)
    if run is None or (scope is not None and run.owner_id != scope):
        raise NotFoundError("运行记录不存在")
    if run.previous is not None and run.diff is not None:
        return run.model_copy(update={"diff": diff_snapshots(run.previous, run.extracted)})
    return run


@router.get("/{run_id}/compare", response_model=DiffResult)
async def compare_runs(
    run_id: str,
    request: Request,
    user: Annotated[User | None, Depends(require_user)],
    before_id: Annotated[str, Query(min_length=1)],
) -> DiffResult:
    """比较同一任务任意两次成功提取的内容，兼容历史运行记录。"""
    repo = _repo(request)
    scope = owner_scope(request, user)
    after = await repo.get_run(run_id)
    before = await repo.get_run(before_id)
    if (
        before is None
        or after is None
        or (scope is not None and (before.owner_id != scope or after.owner_id != scope))
    ):
        raise NotFoundError("用于对比的运行记录不存在")
    if before.task_id != after.task_id:
        raise StarWatchError("invalid_comparison", "只能对比同一任务的历史版本", status_code=422)
    valid = {Outcome.BASELINE, Outcome.CHANGED, Outcome.UNCHANGED, Outcome.SUCCESS}
    for run in (before, after):
        if (
            run.task_type is not TaskType.PAGE_CHANGE
            or run.outcome not in valid
            or not run.extracted
        ):
            raise StarWatchError(
                "invalid_comparison", "所选运行没有可对比的成功内容快照", status_code=422
            )
    return diff_snapshots(before.extracted, after.extracted)
