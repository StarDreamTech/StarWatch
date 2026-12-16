"""任务配置的校验和增删改查。不在这里发请求。"""

from __future__ import annotations

from datetime import datetime
from typing import cast
from uuid import uuid4

from starwatch_core.bootstrap import (
    extractors,
    notifiers,
    proxies,
    register_builtins,
    requesters,
    task_handlers,
)
from starwatch_core.cron import advance_next, next_occurrence, parse_schedule, utcnow
from starwatch_core.errors import NotFoundError, StarWatchError
from starwatch_core.protocols import Extractor, ProxyProvider
from starwatch_core.redaction import merge_preserved_secrets
from starwatch_core.schemas import Schedule, ScheduleInput, Task, TaskCreate, TaskType
from starwatch_scheduler.repository import TaskRepository


class TaskService:
    """任务用例。插件是否存在在保存时就检查。"""

    def __init__(self, repo: TaskRepository) -> None:
        """绑定存储。"""
        self._repo = repo

    async def create_task(
        self, body: TaskCreate, *, owner_id: str | None = None, run_on_create: bool = False
    ) -> Task:
        """创建任务。首次采集随任务一起加锁，保留下一次常规定时时间。"""
        if run_on_create and (not body.enabled or body.task_type is not TaskType.PAGE_CHANGE):
            raise StarWatchError(
                "invalid_task", "仅新建并启用的内容监控支持立即采集", status_code=422
            )
        schedule = _validated_schedule(body)
        now = utcnow()
        task = _new_task(body, schedule, now, str(uuid4()), owner_id=owner_id)
        if run_on_create:
            task = task.model_copy(
                update={"running": True, "last_run_at": now, "lock_token": str(uuid4())}
            )
        return await self._repo.create_task(task)

    async def replace_task(
        self, task_id: str, body: TaskCreate, *, owner_id: str | None = None
    ) -> Task:
        """替换配置。调度表达式没变时保留原来的下次运行时间。"""
        existing = await self._require(task_id, owner_id=owner_id)
        body = merge_preserved_secrets(existing, body)
        if "schedule_timezone" not in body.model_fields_set:
            body = body.model_copy(update={"schedule_timezone": existing.schedule.timezone})
        schedule = _validated_schedule(body)
        now = utcnow()
        next_run = _first_run(schedule, now, existing)
        task = existing.model_copy(
            update={
                "name": body.name,
                "description": body.description,
                "enabled": body.enabled,
                "schedule": schedule,
                "task_type": body.task_type,
                "target_type": body.target_type,
                "compare_enabled": body.compare_enabled,
                "log_retention": body.log_retention
                if "log_retention" in body.model_fields_set
                else existing.log_retention,
                "request": body.request,
                "requester": body.requester,
                "proxy": body.proxy,
                "extract_rules": body.extract_rules,
                "assertions": body.assertions,
                "load": body.load,
                "notify": body.notify,
                "tags": body.tags,
                "next_run_at": next_run,
                "updated_at": now,
            }
        )
        return await self._repo.save_task(task)

    async def preview_schedule(
        self, body: ScheduleInput, task_id: str | None, *, owner_id: str | None = None
    ) -> list[datetime]:
        """编辑已有任务时沿用原调度节拍。逾期任务启用后会在下一轮调度中运行。"""
        existing = await self._require(task_id, owner_id=owner_id) if task_id else None
        schedule = parse_schedule(body.schedule).as_schedule(body.schedule_timezone)
        now = utcnow()
        due = _first_run(schedule, now, existing)
        second = advance_next(schedule, due, now)
        return [max(due, now), second, next_occurrence(schedule, second)]

    async def set_enabled(
        self, task_id: str, enabled: bool, *, owner_id: str | None = None
    ) -> Task:
        """只切换启用状态。"""
        existing = await self._require(task_id, owner_id=owner_id)
        updated = existing.model_copy(update={"enabled": enabled, "updated_at": utcnow()})
        return await self._repo.save_task(updated)

    async def rename_task(self, task_id: str, name: str, *, owner_id: str | None = None) -> Task:
        """只修改任务名称，保留调度、请求和运行状态。"""
        updated = await self._repo.rename_task(task_id, name, utcnow(), owner_id=owner_id)
        if updated is None:
            raise NotFoundError("任务不存在")
        return updated

    async def get_task(self, task_id: str, *, owner_id: str | None = None) -> Task:
        """读取任务。不存在或不属于当前用户时抛出 NotFoundError。"""
        return await self._require(task_id, owner_id=owner_id)

    async def delete_task(self, task_id: str, *, owner_id: str | None = None) -> None:
        """删除任务。"""
        await self._require(task_id, owner_id=owner_id)
        if not await self._repo.delete_task(task_id):
            raise NotFoundError("任务不存在")

    async def list_tasks(
        self,
        *,
        task_type: str | None,
        query: str | None,
        limit: int,
        offset: int,
        owner_id: str | None = None,
    ) -> tuple[list[Task], int]:
        """列出任务。"""
        _check_task_type(task_type)
        return await self._repo.list_tasks(
            task_type=task_type,
            query=query,
            limit=limit,
            offset=offset,
            owner_id=owner_id,
        )

    async def _require(self, task_id: str, *, owner_id: str | None = None) -> Task:
        """读取任务，缺失或无权访问时抛 404。"""
        task = await self._repo.get_task(task_id)
        if task is None or (owner_id is not None and task.owner_id != owner_id):
            raise NotFoundError("任务不存在")
        return task


def _first_run(schedule: Schedule, now: datetime, existing: Task | None) -> datetime:
    """仅在调度规则改变时重算下次运行。固定间隔的时区仅用于显示。"""
    if existing is not None and (
        schedule.expression == existing.schedule.expression
        and schedule.kind == existing.schedule.kind
        and (
            schedule.interval_seconds is not None or schedule.timezone == existing.schedule.timezone
        )
    ):
        return existing.next_run_at
    return next_occurrence(schedule, now)


def _validated_schedule(body: TaskCreate) -> Schedule:
    """检查插件、提取规则和调度表达式。"""
    register_builtins()
    schedule = parse_schedule(body.schedule).as_schedule(body.schedule_timezone)
    requesters.get(body.requester.name)
    provider = cast(ProxyProvider, proxies.get(body.proxy.provider))
    provider.validate(body.proxy.params)
    notifiers.get(body.notify.provider)
    task_handlers.get(body.task_type.value)
    names: list[str] = []
    for rule in body.extract_rules:
        allowed = {
            "html": {"css", "xpath", "regex", "markdown", "filter", "python", "ai"},
            "json": {"jsonpath", "regex", "filter", "python", "ai"},
            "text": {"regex", "filter", "python", "ai"},
        }.get(body.target_type)
        if allowed is not None and rule.kind not in allowed:
            raise StarWatchError(
                "invalid_task",
                f"{body.target_type} 检测对象不支持 {rule.kind} 提取",
                status_code=422,
            )
        if rule.name in names:
            raise StarWatchError("invalid_task", f"提取字段重名：{rule.name}", status_code=422)
        names.append(rule.name)
        cast(Extractor, extractors.get(rule.kind)).validate(rule)
    if body.task_type is TaskType.PAGE_CHANGE and not body.extract_rules:
        raise StarWatchError("invalid_task", "网页监控至少需要一条提取规则", status_code=422)
    if body.task_type is TaskType.LOAD_TEST and body.load is None:
        raise StarWatchError("invalid_task", "压测任务需要设置并发和停止条件", status_code=422)
    if body.task_type is not TaskType.LOAD_TEST and body.load is not None:
        raise StarWatchError("invalid_task", "只有压测任务可以设置负载参数", status_code=422)
    return schedule


def _new_task(
    body: TaskCreate,
    schedule: Schedule,
    now: datetime,
    task_id: str,
    *,
    owner_id: str | None = None,
) -> Task:
    """用已校验的调度组装新任务。"""
    return Task(
        id=task_id,
        owner_id=owner_id,
        name=body.name,
        description=body.description,
        enabled=body.enabled,
        schedule=schedule,
        task_type=body.task_type,
        target_type=body.target_type,
        compare_enabled=body.compare_enabled,
        log_retention=body.log_retention,
        request=body.request,
        requester=body.requester,
        proxy=body.proxy,
        extract_rules=body.extract_rules,
        assertions=body.assertions,
        load=body.load,
        notify=body.notify,
        tags=body.tags,
        next_run_at=next_occurrence(schedule, now),
        created_at=now,
        updated_at=now,
    )


def _check_task_type(task_type: str | None) -> None:
    """拒绝无法识别的任务类型过滤。"""
    if task_type is None:
        return
    try:
        TaskType(task_type)
    except ValueError as exc:
        raise StarWatchError("invalid_task_type", "未知的任务类型", status_code=422) from exc
