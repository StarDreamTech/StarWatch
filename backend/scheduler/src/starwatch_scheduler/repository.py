"""存储接口。调度逻辑只依赖这组方法，测试可以使用内存实现。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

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
from starwatch_scheduler.activity import Activity
from starwatch_scheduler.saved_requests import Collection, SavedItem


class TaskRepository(Protocol):
    """任务、运行、快照、通知与用户的存储。"""

    async def save_item(self, collection: Collection, owner: str | None, item: SavedItem) -> None:
        """Insert once, even for concurrent identical runs."""

    async def list_items(
        self, collection: Collection, owner: str | None, offset: int, limit: int
    ) -> list[SavedItem]:
        """Read a page belonging only to this workspace."""

    async def shared_template(self, item_id: str) -> SavedItem | None:
        """Only templates can be accessed by link."""

    async def delete_item(self, collection: Collection, owner: str | None, item_id: str) -> bool:
        """Remove a private entry or revoke an owned share link."""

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

    async def expire_bodies(self, now: datetime) -> None:
        """只清除到期的正常响应正文。"""

    async def set_visibility(self, task_id: str, owner_id: str, visible: bool) -> Task | None:
        """仅所有者可修改任务公开状态。"""

    async def public_tasks(self, limit: int, offset: int) -> tuple[list[Task], int]:
        """公开列表，路由必须转换成只读字段。"""

    async def activity(self, tasks: list[Task]) -> dict[str, Activity]:
        """按任务与所有者获取最近运行状态和整数样本。"""

    async def setup(self) -> None:
        """建立连接和索引。"""

    async def close(self) -> None:
        """关闭连接。"""

    async def ping(self) -> bool:
        """存储是否可访问。"""

    async def upsert_user(self, user: User) -> User:
        """创建或更新 OAuth 登录用户。"""

    async def get_user(self, user_id: str) -> User | None:
        """按 id 读取用户。"""

    async def list_users(
        self,
        *,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[AdminUserSummary], int]:
        """分页列出用户及其任务/运行统计。"""

    async def update_user(
        self,
        user_id: str,
        *,
        is_admin: bool | None = None,
        disabled: bool | None = None,
    ) -> User | None:
        """更新用户的管理员标记或禁用状态。"""

    async def count_users(self) -> tuple[int, int, int, int]:
        """返回 (total, active, admin, disabled) 用户计数。"""

    async def create_task(self, task: Task) -> Task:
        """插入任务。"""

    async def save_task(self, task: Task) -> Task:
        """整份替换任务配置，保留调用方已经放进模型的运行状态。"""

    async def rename_task(
        self, task_id: str, name: str, updated_at: datetime, *, owner_id: str | None
    ) -> Task | None:
        """仅原子修改名称和更新时间，保留任务运行状态。"""

    async def get_task(self, task_id: str) -> Task | None:
        """按 id 读取任务。"""

    async def delete_task(self, task_id: str) -> bool:
        """删除任务及其快照。运行记录保留。"""

    async def list_tasks(
        self,
        *,
        task_type: str | None,
        query: str | None,
        limit: int,
        offset: int,
        owner_id: str | None = None,
    ) -> tuple[list[Task], int]:
        """分页列出任务。"""

    async def claim_due(self, now: datetime, limit: int) -> list[Task]:
        """原子地领走到期任务，并推进 next_run_at。"""

    async def lock_task(self, task_id: str, now: datetime) -> Task | None:
        """为手动运行加锁。任务不存在或正被占用时返回空。"""

    async def finish_task(
        self,
        task_id: str,
        outcome: Outcome,
        now: datetime,
        lock_token: str | None,
    ) -> None:
        """结束一次运行。令牌不匹配时不覆盖更新的锁。"""

    async def insert_run(self, run: Run) -> Run:
        """写入运行记录。"""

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
        """分页列出运行记录。"""

    async def delete_runs(self, ids: list[str], owner_id: str | None) -> int:
        """只删除当前用户明确选中的运行日志，保留数值样本与最近一次成功快照。"""

    async def available_runs(self, ids: list[str], owner_id: str | None) -> set[str]:
        """检查通知关联的运行日志是否仍然存在。"""

    async def get_run(self, run_id: str) -> Run | None:
        """读取一条运行记录。"""

    async def get_snapshot(self, task_id: str) -> Snapshot | None:
        """读取网页监控的上一份快照。"""

    async def save_snapshot(self, snapshot: Snapshot) -> None:
        """覆盖保存快照。"""

    async def insert_notification(self, item: Notification) -> Notification:
        """写入通知。"""

    async def list_notifications(
        self,
        *,
        limit: int,
        offset: int,
        unread_only: bool,
        owner_id: str | None = None,
    ) -> tuple[list[Notification], int]:
        """分页列出通知。"""

    async def mark_notifications_read(
        self, ids: list[str] | None, *, owner_id: str | None = None
    ) -> int:
        """把指定通知或全部未读标为已读，返回更新条数。"""

    async def stats(self, day_start: datetime, *, owner_id: str | None = None) -> Stats:
        """汇总总览数字。"""
