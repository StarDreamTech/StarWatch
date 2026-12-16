"""内存存储，供测试和没有数据库时的流程验证使用。生产路径使用 MongoDB。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from uuid import uuid4

from starwatch_core.constants import PROBLEM_OUTCOME_VALUES, STALE_LOCK_SECONDS
from starwatch_core.cron import advance_next, utcnow
from starwatch_core.schemas import (
    AdminUserSummary,
    MetricSample,
    Notification,
    Outcome,
    Run,
    Snapshot,
    Stats,
    Task,
    User,
)
from starwatch_scheduler.activity import ACTIVITY_LIMIT, Activity, RunPoint
from starwatch_scheduler.saved_requests import Collection, SavedItem


class MemoryRepository:
    """把文档放在进程内字典里，语义与 Mongo 实现对齐。"""

    def __init__(self) -> None:
        """创建空存储。"""
        self._saved: dict[tuple[Collection, str], tuple[str | None, SavedItem]] = {}
        self._users: dict[str, User] = {}
        self._tasks: dict[str, Task] = {}
        self._runs: dict[str, Run] = {}
        self._metrics: dict[tuple[str | None, str], dict[str, MetricSample]] = {}
        self._snapshots: dict[str, Snapshot] = {}
        self._notifications: dict[str, Notification] = {}
        self._lock = asyncio.Lock()

    async def save_item(self, collection: Collection, owner: str | None, item: SavedItem) -> None:
        """Insert once, even for concurrent identical runs."""
        self._saved.setdefault((collection, item.id), (owner, item))

    async def list_items(
        self, collection: Collection, owner: str | None, offset: int, limit: int
    ) -> list[SavedItem]:
        """Read a page belonging only to this workspace."""
        items = [
            item
            for (kind, _), (user, item) in self._saved.items()
            if kind == collection and user == owner
        ]
        return sorted(items, key=lambda row: row.saved_at, reverse=True)[offset : offset + limit]

    async def shared_template(self, item_id: str) -> SavedItem | None:
        """Only templates can be accessed by link."""
        entry = self._saved.get(("templates", item_id))
        return entry[1] if entry else None

    async def delete_item(self, collection: Collection, owner: str | None, item_id: str) -> bool:
        """Remove a private entry or revoke an owned share link."""
        key = (collection, item_id)
        if key not in self._saved or self._saved[key][0] != owner:
            return False
        del self._saved[key]
        return True

    async def metric_samples(
        self,
        task_id: str,
        owner: str | None,
        limit: int,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        offset: int = 0,
    ) -> list[MetricSample]:
        """从最新样本向前分页，按时间升序返回指定范围内的数值。"""
        samples = self._metrics.get((owner, task_id), {})
        rows = [
            (sample.started_at, run_id, sample)
            for run_id, sample in samples.items()
            if (since is None or sample.started_at >= since)
            and (until is None or sample.started_at <= until)
        ]
        rows.sort(reverse=True)
        return [sample for _, _, sample in rows[offset : offset + limit][::-1]]

    async def setup(self) -> None:
        """内存存储没有连接步骤。"""

    async def close(self) -> None:
        """内存存储没有连接可关。"""

    async def ping(self) -> bool:
        """内存存储始终可用。"""
        return True

    async def upsert_user(self, user: User) -> User:
        """创建或更新 OAuth 用户，保留已有的本地管理员/禁用标记与创建时间。"""
        async with self._lock:
            existing = self._users.get(user.id)
            if existing is not None:
                merged = user.model_copy(
                    update={
                        "is_admin": existing.is_admin or user.is_admin,
                        "disabled": existing.disabled,
                        "created_at": existing.created_at,
                    }
                )
                self._users[user.id] = merged
                return merged
            self._users[user.id] = user
            return user

    async def get_user(self, user_id: str) -> User | None:
        """按 id 读取用户。"""
        async with self._lock:
            return self._users.get(user_id)

    async def list_users(
        self,
        *,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[AdminUserSummary], int]:
        """分页列出用户及其任务/运行统计。"""
        async with self._lock:
            matched = [u for u in self._users.values() if _user_matches(u, query)]
            matched.sort(key=lambda u: u.last_login_at, reverse=True)
            page = matched[offset : offset + limit]
            summaries: list[AdminUserSummary] = []
            for user in page:
                user_tasks = [t for t in self._tasks.values() if t.owner_id == user.id]
                run_count = sum(1 for r in self._runs.values() if r.owner_id == user.id)
                summaries.append(
                    AdminUserSummary(
                        user=user,
                        task_count=len(user_tasks),
                        enabled_task_count=sum(1 for t in user_tasks if t.enabled),
                        run_count=run_count,
                    )
                )
            return summaries, len(matched)

    async def update_user(
        self,
        user_id: str,
        *,
        is_admin: bool | None = None,
        disabled: bool | None = None,
    ) -> User | None:
        """更新用户的管理员标记或禁用状态。"""
        async with self._lock:
            existing = self._users.get(user_id)
            if existing is None:
                return None
            updates: dict[str, object] = {}
            if is_admin is not None:
                updates["is_admin"] = is_admin
            if disabled is not None:
                updates["disabled"] = disabled
            updated = existing.model_copy(update=updates)
            self._users[user_id] = updated
            return updated

    async def count_users(self) -> tuple[int, int, int, int]:
        """返回 (total, active, admin, disabled) 用户计数。"""
        async with self._lock:
            users = list(self._users.values())
            total = len(users)
            disabled = sum(1 for u in users if u.disabled)
            admin = sum(1 for u in users if u.is_admin)
            return total, total - disabled, admin, disabled

    async def create_task(self, task: Task) -> Task:
        """保存新任务。"""
        async with self._lock:
            self._tasks[task.id] = task
            return task

    async def save_task(self, task: Task) -> Task:
        """替换任务。"""
        async with self._lock:
            current = self._tasks[task.id]
            task = task.model_copy(update={"is_public": current.is_public})
            self._tasks[task.id] = task
            return task

    async def set_visibility(self, task_id: str, owner_id: str, visible: bool) -> Task | None:
        """在同一把锁中检查所有者和更改可见性。"""
        async with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.owner_id != owner_id:
                return None
            task = task.model_copy(update={"is_public": visible, "updated_at": utcnow()})
            self._tasks[task_id] = task
            return task

    async def public_tasks(self, limit: int, offset: int) -> tuple[list[Task], int]:
        """仅返回主动公开的任务。"""
        rows = sorted(
            (t for t in self._tasks.values() if t.is_public and t.owner_id),
            key=lambda t: (t.created_at, t.id),
            reverse=True,
        )
        return rows[offset : offset + limit], len(rows)

    async def activity(self, tasks: list[Task]) -> dict[str, Activity]:
        """与 Mongo 一样，每项单独截取近期历史。"""
        result = {}
        for task in tasks:
            runs = sorted(
                (
                    r
                    for r in self._runs.values()
                    if r.task_id == task.id and r.owner_id == task.owner_id
                ),
                key=lambda r: (r.started_at, r.id),
                reverse=True,
            )[:ACTIVITY_LIMIT]
            result[task.id] = Activity(
                runs=[RunPoint.model_validate(r, from_attributes=True) for r in runs],
                samples=await self.metric_samples(task.id, task.owner_id, ACTIVITY_LIMIT),
            )
        return result

    async def rename_task(
        self, task_id: str, name: str, updated_at: datetime, *, owner_id: str | None
    ) -> Task | None:
        """仅原子修改名称，不覆盖同期发生的运行状态变化。"""
        async with self._lock:
            task = self._tasks.get(task_id)
            if task is None or (owner_id is not None and task.owner_id != owner_id):
                return None
            renamed = task.model_copy(update={"name": name, "updated_at": updated_at})
            self._tasks[task_id] = renamed
            return renamed

    async def get_task(self, task_id: str) -> Task | None:
        """读取任务。"""
        async with self._lock:
            return self._tasks.get(task_id)

    async def delete_task(self, task_id: str) -> bool:
        """删除任务和快照。"""
        async with self._lock:
            existed = self._tasks.pop(task_id, None) is not None
            self._snapshots.pop(task_id, None)
            return existed

    async def list_tasks(
        self,
        *,
        task_type: str | None,
        query: str | None,
        limit: int,
        offset: int,
        owner_id: str | None = None,
    ) -> tuple[list[Task], int]:
        """按创建时间倒序分页。"""
        async with self._lock:
            items = [
                task
                for task in self._tasks.values()
                if (owner_id is None or task.owner_id == owner_id)
                and _task_matches(task, task_type, query)
            ]
            items.sort(key=lambda task: task.created_at, reverse=True)
            return items[offset : offset + limit], len(items)

    async def claim_due(self, now: datetime, limit: int) -> list[Task]:
        """领走到期任务。"""
        async with self._lock:
            due = [task for task in self._tasks.values() if _claimable(task, now)]
            due.sort(key=lambda task: task.next_run_at)
            claimed: list[Task] = []
            for task in due[:limit]:
                token = str(uuid4())
                nxt = advance_next(task.schedule, task.next_run_at, now)
                updated = task.model_copy(
                    update={
                        "running": True,
                        "next_run_at": nxt,
                        "last_run_at": now,
                        "lock_token": token,
                        "updated_at": now,
                    }
                )
                self._tasks[task.id] = updated
                claimed.append(updated)
            return claimed

    async def lock_task(self, task_id: str, now: datetime) -> Task | None:
        """手动运行加锁，不改下一次调度时间。"""
        async with self._lock:
            task = self._tasks.get(task_id)
            if task is None or not _lockable(task, now):
                return None
            updated = task.model_copy(
                update={
                    "running": True,
                    "last_run_at": now,
                    "lock_token": str(uuid4()),
                    "updated_at": now,
                }
            )
            self._tasks[task_id] = updated
            return updated

    async def finish_task(
        self,
        task_id: str,
        outcome: Outcome,
        now: datetime,
        lock_token: str | None,
    ) -> None:
        """释放锁。令牌不一致时保留新的运行标记。"""
        async with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return
            if lock_token is not None and task.lock_token != lock_token:
                return
            self._tasks[task_id] = task.model_copy(
                update={
                    "running": False,
                    "lock_token": None,
                    "last_outcome": outcome,
                    "updated_at": now,
                }
            )

    async def insert_run(self, run: Run) -> Run:
        """保存运行记录。"""
        async with self._lock:
            if run.metrics:
                self._metrics.setdefault((run.owner_id, run.task_id), {})[run.id] = MetricSample(
                    started_at=run.started_at, metrics=run.metrics
                )
            self._runs[run.id] = run
            return run

    async def list_runs(
        self,
        *,
        task_id: str | None,
        outcome: str | None,
        limit: int,
        offset: int,
        owner_id: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        query: str | None = None,
    ) -> tuple[list[Run], int]:
        """按开始时间倒序分页。"""
        async with self._lock:
            items = [
                run
                for run in self._runs.values()
                if (owner_id is None or run.owner_id == owner_id)
                and (task_id is None or run.task_id == task_id)
                and (outcome is None or run.outcome.value == outcome)
                and (since is None or run.started_at >= since)
                and (until is None or run.started_at < until)
                and (not query or query.casefold() in run.task_name.casefold())
            ]
            items.sort(key=lambda run: run.started_at, reverse=True)
            return items[offset : offset + limit], len(items)

    async def delete_runs(self, ids: list[str], owner_id: str | None) -> int:
        """只删除当前用户明确选中的运行日志，保留数值样本与最近一次成功快照。"""
        async with self._lock:
            found = await self.available_runs(ids, owner_id)
            for key in found:
                del self._runs[key]
            return len(found)

    async def available_runs(self, ids: list[str], owner_id: str | None) -> set[str]:
        """检查通知关联的运行日志是否仍然存在。"""
        return {key for key in ids if key in self._runs and self._runs[key].owner_id == owner_id}

    async def expire_bodies(self, now: datetime) -> None:
        """到期后仍保留运行记录和提取结果。"""
        async with self._lock:
            for key, run in self._runs.items():
                if run.expires_at and run.expires_at <= now and run.body_retained:
                    self._runs[key] = run.model_copy(
                        update={
                            "body": "",
                            "body_retained": False,
                            "body_truncated": False,
                            "expires_at": None,
                        }
                    )

    async def get_run(self, run_id: str) -> Run | None:
        """读取运行记录。"""
        async with self._lock:
            return self._runs.get(run_id)

    async def get_snapshot(self, task_id: str) -> Snapshot | None:
        """读取快照。"""
        async with self._lock:
            return self._snapshots.get(task_id)

    async def save_snapshot(self, snapshot: Snapshot) -> None:
        """覆盖快照。"""
        async with self._lock:
            self._snapshots[snapshot.task_id] = snapshot

    async def insert_notification(self, item: Notification) -> Notification:
        """保存通知。"""
        async with self._lock:
            self._notifications[item.id] = item
            return item

    async def list_notifications(
        self,
        *,
        limit: int,
        offset: int,
        unread_only: bool,
        owner_id: str | None = None,
    ) -> tuple[list[Notification], int]:
        """按时间倒序列出通知。"""
        async with self._lock:
            items = [
                item
                for item in self._notifications.values()
                if (owner_id is None or item.owner_id == owner_id)
                and (not unread_only or not item.read)
            ]
            items.sort(key=lambda item: item.created_at, reverse=True)
            return items[offset : offset + limit], len(items)

    async def mark_notifications_read(
        self, ids: list[str] | None, *, owner_id: str | None = None
    ) -> int:
        """标记已读。"""
        async with self._lock:
            changed = 0
            for item_id, item in list(self._notifications.items()):
                if item.read:
                    continue
                if owner_id is not None and item.owner_id != owner_id:
                    continue
                if ids is not None and item_id not in ids:
                    continue
                self._notifications[item_id] = item.model_copy(update={"read": True})
                changed += 1
            return changed

    async def stats(self, day_start: datetime, *, owner_id: str | None = None) -> Stats:
        """扫描内存文档做总览计数。"""
        async with self._lock:
            tasks = [t for t in self._tasks.values() if owner_id is None or t.owner_id == owner_id]
            runs = [
                run
                for run in self._runs.values()
                if run.started_at >= day_start and (owner_id is None or run.owner_id == owner_id)
            ]
            unread = sum(
                1
                for item in self._notifications.values()
                if not item.read and (owner_id is None or item.owner_id == owner_id)
            )
            return Stats(
                tasks=len(tasks),
                enabled=sum(1 for task in tasks if task.enabled),
                page_change=sum(1 for task in tasks if task.task_type.value == "page_change"),
                api_check=sum(1 for task in tasks if task.task_type.value == "api_check"),
                load_test=sum(1 for task in tasks if task.task_type.value == "load_test"),
                runs_today=len(runs),
                changed_today=sum(1 for run in runs if run.outcome is Outcome.CHANGED),
                problems_today=sum(
                    1 for run in runs if run.outcome.value in PROBLEM_OUTCOME_VALUES
                ),
                unread_notifications=unread,
            )


def _user_matches(user: User, query: str | None) -> bool:
    """按昵称、handle、邮箱或 sub 搜索用户。"""
    if not query:
        return True
    haystack = f"{user.nickname}\n{user.handle}\n{user.email or ''}\n{user.sub}".lower()
    return query.lower() in haystack


def _task_matches(task: Task, task_type: str | None, query: str | None) -> bool:
    """类型和关键字过滤。"""
    if task_type is not None and task.task_type.value != task_type:
        return False
    if not query:
        return True
    haystack = f"{task.name}\n{task.description}\n{task.request.url}".lower()
    return query.lower() in haystack


def _claimable(task: Task, now: datetime) -> bool:
    """到期且没有新鲜的运行锁。"""
    return task.enabled and task.next_run_at <= now and _lockable(task, now)


def _lockable(task: Task, now: datetime) -> bool:
    """没有运行，或锁已经超过回收时间。"""
    if not task.running:
        return True
    if task.last_run_at is None:
        return True
    return (now - task.last_run_at) > timedelta(seconds=STALE_LOCK_SECONDS)
