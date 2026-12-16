"""管理员后台接口：查看全局统计、用户列表、各用户任务与运行记录。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from starwatch_core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from starwatch_core.cron import utcnow
from starwatch_core.errors import NotFoundError, StarWatchError
from starwatch_core.redaction import redact_task
from starwatch_core.schemas import (
    AdminOverview,
    AdminUserPatch,
    AdminUserSummary,
    Outcome,
    Page,
    RunSummary,
    ScheduleTimezone,
    Task,
    User,
    summarize_run,
)
from starwatch_scheduler.auth import require_admin
from starwatch_scheduler.config import SEARCH_MAX_LENGTH
from starwatch_scheduler.documents import start_of_local_day
from starwatch_scheduler.repository import TaskRepository

router = APIRouter(prefix="/admin", tags=["admin"])


def _repo(request: Request) -> TaskRepository:
    """从应用状态取出存储。"""
    repo: TaskRepository = request.app.state.repo
    return repo


@router.get("/overview", response_model=AdminOverview)
async def admin_overview(
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    timezone: ScheduleTimezone | None = None,
) -> AdminOverview:
    """平台级总览：用户数与全站任务、运行统计。"""
    repo = _repo(request)
    settings = request.app.state.settings
    total_users, active_users, admin_users, disabled_users = await repo.count_users()
    global_stats = await repo.stats(
        start_of_local_day(utcnow(), timezone or settings.app_timezone), owner_id=None
    )
    return AdminOverview(
        total_users=total_users,
        active_users=active_users,
        admin_users=admin_users,
        disabled_users=disabled_users,
        stats=global_stats,
    )


@router.get("/users", response_model=Page[AdminUserSummary])
async def admin_list_users(
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    q: Annotated[str | None, Query(max_length=SEARCH_MAX_LENGTH)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AdminUserSummary]:
    """分页查询所有已登录过的星梦用户及其资源计数。"""
    items, total = await _repo(request).list_users(query=q, limit=limit, offset=offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/users/{user_id:path}", response_model=AdminUserSummary)
async def admin_get_user(
    user_id: str,
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSummary:
    """读取单个用户信息与资源统计。"""
    repo = _repo(request)
    user = await repo.get_user(user_id)
    if user is None:
        raise NotFoundError("用户不存在")
    tasks, task_total = await repo.list_tasks(
        task_type=None, query=None, limit=MAX_PAGE_LIMIT, offset=0, owner_id=user.id
    )
    _, run_total = await repo.list_runs(
        task_id=None, outcome=None, limit=1, offset=0, owner_id=user.id
    )
    return AdminUserSummary(
        user=user,
        task_count=task_total,
        enabled_task_count=sum(1 for t in tasks if t.enabled),
        run_count=run_total,
    )


@router.patch("/users/{user_id:path}", response_model=User)
async def admin_patch_user(
    user_id: str,
    body: AdminUserPatch,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
) -> User:
    """调整用户管理员权限或禁用状态。禁止禁用或降级自己。"""
    if user_id == admin.id:
        if body.disabled is True:
            raise StarWatchError("invalid_operation", "不能禁用当前管理员账号", status_code=400)
        if body.is_admin is False:
            raise StarWatchError(
                "invalid_operation", "不能取消当前账号的管理员权限", status_code=400
            )
    updated = await _repo(request).update_user(
        user_id, is_admin=body.is_admin, disabled=body.disabled
    )
    if updated is None:
        raise NotFoundError("用户不存在")
    return updated


@router.get("/tasks", response_model=Page[Task])
async def admin_list_tasks(
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    owner_id: Annotated[str | None, Query()] = None,
    task_type: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=SEARCH_MAX_LENGTH)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[Task]:
    """跨用户查看所有监控任务（敏感凭据仍脱敏）。"""
    items, total = await _repo(request).list_tasks(
        task_type=task_type,
        query=q,
        limit=limit,
        offset=offset,
        owner_id=owner_id,
    )
    return Page(
        items=[redact_task(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/runs", response_model=Page[RunSummary])
async def admin_list_runs(
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    owner_id: Annotated[str | None, Query()] = None,
    task_id: Annotated[str | None, Query()] = None,
    outcome: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[RunSummary]:
    """跨用户查看运行记录列表。"""
    if outcome is not None:
        try:
            Outcome(outcome)
        except ValueError as exc:
            raise StarWatchError("invalid_outcome", "未知的运行结果", status_code=422) from exc
    items, total = await _repo(request).list_runs(
        task_id=task_id,
        outcome=outcome,
        limit=limit,
        offset=offset,
        owner_id=owner_id,
    )
    return Page(
        items=[summarize_run(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
