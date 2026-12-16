"""PyMongo 异步客户端上的任务与用户存储。"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from pymongo import AsyncMongoClient, ReturnDocument
from pymongo.errors import OperationFailure

from starwatch_core.constants import PROBLEM_OUTCOME_VALUES, STALE_LOCK_SECONDS
from starwatch_core.cron import advance_next, utcnow
from starwatch_core.errors import NotFoundError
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
from starwatch_scheduler.activity import ACTIVITY_LIMIT, Activity
from starwatch_scheduler.config import MONGO_SELECTION_TIMEOUT_MS
from starwatch_scheduler.documents import (
    dump_notification,
    dump_run,
    dump_snapshot,
    dump_task,
    dump_user,
    load_notification,
    load_run,
    load_snapshot,
    load_task,
    load_user,
)
from starwatch_scheduler.saved_requests import Collection, SavedItem, load_item


class MongoRepository:
    """任务、运行记录、永久数值样本及用户数据的 MongoDB 存储。"""

    def __init__(self, uri: str, database: str) -> None:
        """记录连接参数。真正连接发生在 setup。"""
        self._uri = uri
        self._database_name = database
        self._client: AsyncMongoClient[dict[str, Any]] | None = None
        self._saved: Any = None
        self._users: Any = None
        self._tasks: Any = None
        self._runs: Any = None
        self._metrics: Any = None
        self._snapshots: Any = None
        self._notifications: Any = None

    async def save_item(self, collection: Collection, owner: str | None, item: SavedItem) -> None:
        """Insert once, even for concurrent identical runs."""
        await self._saved.update_one(
            {"_id": item.id},
            {
                "$setOnInsert": {
                    "collection": collection,
                    "owner_id": owner,
                    "saved_at": item.saved_at,
                    "data": item.model_dump_json(),
                }
            },
            upsert=True,
        )

    async def list_items(
        self, collection: Collection, owner: str | None, offset: int, limit: int
    ) -> list[SavedItem]:
        """Read a page belonging only to this workspace."""
        cursor = (
            self._saved.find({"collection": collection, "owner_id": owner})
            .sort([("saved_at", -1), ("_id", -1)])
            .skip(offset)
            .limit(limit)
        )
        return [load_item(collection, row["data"]) async for row in cursor]

    async def shared_template(self, item_id: str) -> SavedItem | None:
        """Only templates can be accessed by link."""
        row = await self._saved.find_one({"_id": item_id, "collection": "templates"})
        return load_item("templates", row["data"]) if row else None

    async def delete_item(self, collection: Collection, owner: str | None, item_id: str) -> bool:
        """Remove a private entry or revoke an owned share link."""
        result = await self._saved.delete_one(
            {"_id": item_id, "collection": collection, "owner_id": owner}
        )
        return bool(result.deleted_count)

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
        query: dict[str, Any] = {"task_id": task_id, "owner_id": owner}
        if since is not None:
            query["started_at"] = {"$gte": since}
        if until is not None:
            query.setdefault("started_at", {})["$lte"] = until
        cursor = (
            self._metrics.find(query, {"_id": 0, "started_at": 1, "metrics": 1})
            .sort([("started_at", -1), ("_id", -1)])
            .skip(offset)
            .limit(limit)
        )
        rows = [
            MetricSample(started_at=row["started_at"].replace(tzinfo=UTC), metrics=row["metrics"])
            async for row in cursor
        ]
        return rows[::-1]

    async def _backfill_metrics(self, migrations: Any) -> None:
        """升级时只复制仍可用的数值，按运行 ID 幂等合并，中断后可重新执行。"""
        marker = {"_id": "metric_samples_v1"}
        if await migrations.find_one(marker):
            return
        cursor = await self._runs.aggregate(
            [
                {"$match": {"metrics": {"$exists": True, "$ne": {}}}},
                {"$project": {"owner_id": 1, "task_id": 1, "started_at": 1, "metrics": 1}},
                {"$merge": {"into": "metric_samples", "on": "_id", "whenMatched": "keepExisting"}},
            ]
        )
        await cursor.to_list(length=None)
        await migrations.update_one(
            marker, {"$setOnInsert": {"completed_at": datetime.now(UTC)}}, upsert=True
        )

    async def setup(self) -> None:
        """连接数据库，在迁移数据之前停用旧版自动过期规则。"""
        self._client = AsyncMongoClient(
            self._uri,
            serverSelectionTimeoutMS=MONGO_SELECTION_TIMEOUT_MS,
            tz_aware=True,
        )
        database = self._client[self._database_name]
        self._runs = database["runs"]
        self._notifications = database["notifications"]
        await _remove_legacy_expiry(self._runs, "selected_run_expiry", "expires_at")
        await _remove_legacy_expiry(self._runs)
        await _remove_legacy_expiry(self._notifications)
        self._saved = database["saved_requests"]
        await self._saved.create_index([("owner_id", 1), ("collection", 1), ("saved_at", -1)])
        self._users = database["users"]
        self._tasks = database["tasks"]
        self._metrics = database["metric_samples"]
        await self._metrics.create_index(
            [("owner_id", 1), ("task_id", 1), ("started_at", -1), ("_id", -1)]
        )
        await self._backfill_metrics(database["schema_migrations"])
        self._snapshots = database["snapshots"]
        await self._users.create_index([("issuer", 1), ("sub", 1)], unique=True)
        await self._users.create_index("last_login_at")
        await self._tasks.create_index("next_run_at")
        await self._tasks.create_index("task_type")
        await self._tasks.create_index([("owner_id", 1), ("created_at", -1)])
        await self._runs.create_index([("task_id", 1), ("started_at", -1)])
        await self._runs.create_index([("owner_id", 1), ("started_at", -1)])
        await self._runs.create_index("started_at")
        # 普通索引，绝不能使用会删除整条运行记录的 TTL 索引。
        await self._runs.create_index(
            "expires_at",
            name="body_expiry",
            partialFilterExpression={"expires_at": {"$type": "date"}},
        )
        await self._runs.create_index(
            [("owner_id", 1), ("task_id", 1), ("started_at", -1), ("_id", -1)]
        )
        await self._tasks.create_index([("is_public", 1), ("created_at", -1), ("_id", -1)])
        await self._notifications.create_index([("owner_id", 1), ("read", 1), ("created_at", -1)])
        await self._notifications.create_index([("read", 1), ("created_at", -1)])
        await self._snapshots.create_index("task_id", unique=True)

    async def close(self) -> None:
        """关闭客户端。"""
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def ping(self) -> bool:
        """执行 ping。失败时返回 False，不抛给健康检查的调用方。"""
        if self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
        except Exception:
            return False
        return True

    async def upsert_user(self, user: User) -> User:
        """创建或更新 OAuth 登录用户，保留已有的管理员与禁用状态。"""
        existing_doc = await self._users.find_one({"_id": user.id})
        if existing_doc is not None:
            existing = load_user(existing_doc)
            merged = user.model_copy(
                update={
                    "is_admin": existing.is_admin or user.is_admin,
                    "disabled": existing.disabled,
                    "created_at": existing.created_at,
                }
            )
            await self._users.replace_one({"_id": user.id}, dump_user(merged), upsert=True)
            return merged
        await self._users.insert_one(dump_user(user))
        return user

    async def get_user(self, user_id: str) -> User | None:
        """按 id 读取用户。"""
        document = await self._users.find_one({"_id": user_id})
        return load_user(document) if document else None

    async def list_users(
        self,
        *,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[AdminUserSummary], int]:
        """分页列出用户，并附带各用户的任务数和运行数。"""
        filt = _user_filter(query)
        total = await self._users.count_documents(filt)
        cursor = self._users.find(filt).sort("last_login_at", -1).skip(offset).limit(limit)
        documents = await cursor.to_list(length=limit)
        summaries: list[AdminUserSummary] = []
        for doc in documents:
            user = load_user(doc)
            task_count = int(await self._tasks.count_documents({"owner_id": user.id}))
            enabled_count = int(
                await self._tasks.count_documents({"owner_id": user.id, "enabled": True})
            )
            run_count = int(await self._runs.count_documents({"owner_id": user.id}))
            summaries.append(
                AdminUserSummary(
                    user=user,
                    task_count=task_count,
                    enabled_task_count=enabled_count,
                    run_count=run_count,
                )
            )
        return summaries, int(total)

    async def update_user(
        self,
        user_id: str,
        *,
        is_admin: bool | None = None,
        disabled: bool | None = None,
    ) -> User | None:
        """更新用户的管理员标记或禁用状态。"""
        updates: dict[str, Any] = {}
        if is_admin is not None:
            updates["is_admin"] = is_admin
        if disabled is not None:
            updates["disabled"] = disabled
        if not updates:
            return await self.get_user(user_id)
        doc = await self._users.find_one_and_update(
            {"_id": user_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )
        return load_user(doc) if doc else None

    async def count_users(self) -> tuple[int, int, int, int]:
        """返回 (total, active, admin, disabled) 用户计数。"""
        total = int(await self._users.count_documents({}))
        disabled = int(await self._users.count_documents({"disabled": True}))
        admin = int(await self._users.count_documents({"is_admin": True}))
        return total, total - disabled, admin, disabled

    async def create_task(self, task: Task) -> Task:
        """插入任务。"""
        await self._tasks.insert_one(dump_task(task))
        return task

    async def save_task(self, task: Task) -> Task:
        """按 id 替换任务文档。"""
        fields = dump_task(task)
        # 可见性由独立操作写入，较早读出的配置不能重新公开已撤销的任务。
        fields.pop("_id")
        fields.pop("is_public")
        updated = await self._tasks.find_one_and_update(
            {"_id": task.id, "owner_id": task.owner_id},
            {"$set": fields},
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            raise NotFoundError("任务不存在")
        return load_task(updated)

    async def set_visibility(self, task_id: str, owner_id: str, visible: bool) -> Task | None:
        """仅对归属匹配的任务更新公开状态，不改配置和运行锁。"""
        row = await self._tasks.find_one_and_update(
            {"_id": task_id, "owner_id": owner_id},
            {"$set": {"is_public": visible, "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        return load_task(row) if row else None

    async def public_tasks(self, limit: int, offset: int) -> tuple[list[Task], int]:
        """公开目录只列出所有者已发布的任务。"""
        query = {"is_public": True, "owner_id": {"$type": "string"}}
        total = await self._tasks.count_documents(query)
        rows = (
            self._tasks.find(query)
            .sort([("created_at", -1), ("_id", -1)])
            .skip(offset)
            .limit(limit)
        )
        return [load_task(row) async for row in rows], int(total)

    async def activity(self, tasks: list[Task]) -> dict[str, Activity]:
        """按当前页的任务关联最近记录；先按索引截取，再投影，不读取原始响应。"""
        if not tasks:
            return {}

        def lookup(collection: str, alias: str, fields: dict[str, int]) -> dict[str, Any]:
            return {
                "$lookup": {
                    "from": collection,
                    "localField": "_id",
                    "foreignField": "task_id",
                    "let": {"owner": {"$ifNull": ["$owner_id", None]}},
                    "pipeline": [
                        {"$match": {"$expr": {"$eq": ["$owner_id", "$$owner"]}}},
                        {"$sort": {"started_at": -1, "_id": -1}},
                        {"$limit": ACTIVITY_LIMIT},
                        {"$project": {"_id": 0, "started_at": 1, **fields}},
                    ],
                    "as": alias,
                }
            }

        cursor = await self._tasks.aggregate(
            [
                {"$match": {"$or": [{"_id": t.id, "owner_id": t.owner_id} for t in tasks]}},
                {"$project": {"owner_id": 1}},
                lookup("runs", "runs", {"id": 1, "outcome": 1, "latency_ms": 1, "status_code": 1}),
                lookup("metric_samples", "samples", {"metrics": 1}),
            ]
        )
        return {
            row["_id"]: Activity(runs=row["runs"], samples=row["samples"][::-1])
            async for row in cursor
        }

    async def expire_bodies(self, now: datetime) -> None:
        """保留提取、对比与请求元数据，清除到期的响应正文。"""
        await self._runs.update_many(
            {"expires_at": {"$type": "date", "$lte": now}},
            {
                "$unset": {"body": "", "expires_at": ""},
                "$set": {"body_retained": False, "body_truncated": False},
            },
        )

    async def rename_task(
        self, task_id: str, name: str, updated_at: datetime, *, owner_id: str | None
    ) -> Task | None:
        """使用局部更新保留同期的调度器运行状态。"""
        query = {"_id": task_id}
        if owner_id is not None:
            query["owner_id"] = owner_id
        document = await self._tasks.find_one_and_update(
            query,
            {"$set": {"name": name, "updated_at": updated_at}},
            return_document=ReturnDocument.AFTER,
        )
        return load_task(document) if document else None

    async def get_task(self, task_id: str) -> Task | None:
        """读取任务。"""
        document = await self._tasks.find_one({"_id": task_id})
        return load_task(document) if document else None

    async def delete_task(self, task_id: str) -> bool:
        """删除任务和快照。"""
        result = await self._tasks.delete_one({"_id": task_id})
        await self._snapshots.delete_one({"_id": task_id})
        return bool(result.deleted_count)

    async def list_tasks(
        self,
        *,
        task_type: str | None,
        query: str | None,
        limit: int,
        offset: int,
        owner_id: str | None = None,
    ) -> tuple[list[Task], int]:
        """分页查询任务。"""
        filt = _task_filter(task_type, query, owner_id=owner_id)
        total = await self._tasks.count_documents(filt)
        cursor = self._tasks.find(filt).sort("created_at", -1).skip(offset).limit(limit)
        documents = await cursor.to_list(length=limit)
        return [load_task(document) for document in documents], int(total)

    async def claim_due(self, now: datetime, limit: int) -> list[Task]:
        """逐条原子领取到期任务，避免两个循环重复触发。"""
        claimed: list[Task] = []
        stale_before = now - timedelta(seconds=STALE_LOCK_SECONDS)
        for _ in range(limit):
            token = str(uuid4())
            document = await self._tasks.find_one_and_update(
                {
                    "enabled": True,
                    "next_run_at": {"$lte": now},
                    "$or": [
                        {"running": {"$ne": True}},
                        {"last_run_at": {"$lte": stale_before}},
                    ],
                },
                {
                    "$set": {
                        "running": True,
                        "last_run_at": now,
                        "lock_token": token,
                        "updated_at": now,
                    }
                },
                sort=[("next_run_at", 1)],
                return_document=ReturnDocument.AFTER,
            )
            if document is None:
                break
            task = load_task(document)
            nxt = advance_next(task.schedule, task.next_run_at, now)
            await self._tasks.update_one(
                {"_id": task.id, "lock_token": token},
                {"$set": {"next_run_at": nxt}},
            )
            claimed.append(task.model_copy(update={"next_run_at": nxt, "lock_token": token}))
        return claimed

    async def lock_task(self, task_id: str, now: datetime) -> Task | None:
        """手动运行加锁。"""
        token = str(uuid4())
        stale_before = now - timedelta(seconds=STALE_LOCK_SECONDS)
        document = await self._tasks.find_one_and_update(
            {
                "_id": task_id,
                "$or": [
                    {"running": {"$ne": True}},
                    {"last_run_at": {"$lte": stale_before}},
                ],
            },
            {
                "$set": {
                    "running": True,
                    "last_run_at": now,
                    "lock_token": token,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return load_task(document) if document else None

    async def finish_task(
        self,
        task_id: str,
        outcome: Outcome,
        now: datetime,
        lock_token: str | None,
    ) -> None:
        """只有令牌仍属于这次运行时才释放锁。"""
        filt: dict[str, Any] = {"_id": task_id}
        if lock_token is not None:
            filt["lock_token"] = lock_token
        await self._tasks.update_one(
            filt,
            {
                "$set": {
                    "running": False,
                    "lock_token": None,
                    "last_outcome": outcome.value,
                    "updated_at": now,
                }
            },
        )

    async def insert_run(self, run: Run) -> Run:
        """插入运行记录。"""
        if run.metrics:
            await self._metrics.update_one(
                {"_id": run.id},
                {
                    "$setOnInsert": {
                        "task_id": run.task_id,
                        "owner_id": run.owner_id,
                        "started_at": run.started_at,
                        "metrics": run.metrics,
                    }
                },
                upsert=True,
            )
        await self._runs.insert_one(dump_run(run))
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
        """分页查询运行记录。"""
        filt: dict[str, Any] = {}
        if owner_id is not None:
            filt["owner_id"] = owner_id
        if task_id is not None:
            filt["task_id"] = task_id
        if outcome is not None:
            filt["outcome"] = outcome
        if query:
            filt["task_name"] = {"$regex": re.escape(query), "$options": "i"}
        if since is not None:
            filt["started_at"] = {"$gte": since}
        if until is not None:
            filt.setdefault("started_at", {})["$lt"] = until
        total = await self._runs.count_documents(filt)
        cursor = (
            self._runs.find(filt).sort([("started_at", -1), ("_id", -1)]).skip(offset).limit(limit)
        )
        documents = await cursor.to_list(length=limit)
        return [load_run(document) for document in documents], int(total)

    async def delete_runs(self, ids: list[str], owner_id: str | None) -> int:
        """只删除当前用户明确选中的运行日志，保留数值样本与最近一次成功快照。"""
        result = await self._runs.delete_many({"_id": {"$in": ids}, "owner_id": owner_id})
        return int(result.deleted_count)

    async def available_runs(self, ids: list[str], owner_id: str | None) -> set[str]:
        """检查通知关联的运行日志是否仍然存在。"""
        cursor = self._runs.find({"_id": {"$in": ids}, "owner_id": owner_id}, {"_id": 1})
        return {row["_id"] async for row in cursor}

    async def get_run(self, run_id: str) -> Run | None:
        """读取运行记录。"""
        document = await self._runs.find_one({"_id": run_id})
        return load_run(document) if document else None

    async def get_snapshot(self, task_id: str) -> Snapshot | None:
        """读取快照。"""
        document = await self._snapshots.find_one({"_id": task_id})
        return load_snapshot(document) if document else None

    async def save_snapshot(self, snapshot: Snapshot) -> None:
        """覆盖快照。"""
        await self._snapshots.replace_one(
            {"_id": snapshot.task_id}, dump_snapshot(snapshot), upsert=True
        )

    async def insert_notification(self, item: Notification) -> Notification:
        """插入通知。"""
        await self._notifications.insert_one(dump_notification(item))
        return item

    async def list_notifications(
        self,
        *,
        limit: int,
        offset: int,
        unread_only: bool,
        owner_id: str | None = None,
    ) -> tuple[list[Notification], int]:
        """分页查询通知。"""
        filt: dict[str, Any] = {"read": False} if unread_only else {}
        if owner_id is not None:
            filt["owner_id"] = owner_id
        total = await self._notifications.count_documents(filt)
        cursor = self._notifications.find(filt).sort("created_at", -1).skip(offset).limit(limit)
        documents = await cursor.to_list(length=limit)
        return [load_notification(document) for document in documents], int(total)

    async def mark_notifications_read(
        self, ids: list[str] | None, *, owner_id: str | None = None
    ) -> int:
        """标记已读。"""
        filt: dict[str, Any] = {"read": False}
        if owner_id is not None:
            filt["owner_id"] = owner_id
        if ids is not None:
            filt["_id"] = {"$in": ids}
        result = await self._notifications.update_many(filt, {"$set": {"read": True}})
        return int(result.modified_count)

    async def stats(self, day_start: datetime, *, owner_id: str | None = None) -> Stats:
        """用计数查询生成总览。"""
        owner_filt: dict[str, Any] = {"owner_id": owner_id} if owner_id is not None else {}
        today: dict[str, Any] = {**owner_filt, "started_at": {"$gte": day_start}}
        problems = {**today, "outcome": {"$in": sorted(PROBLEM_OUTCOME_VALUES)}}
        return Stats(
            tasks=int(await self._tasks.count_documents(owner_filt)),
            enabled=int(await self._tasks.count_documents({**owner_filt, "enabled": True})),
            page_change=int(
                await self._tasks.count_documents({**owner_filt, "task_type": "page_change"})
            ),
            api_check=int(
                await self._tasks.count_documents({**owner_filt, "task_type": "api_check"})
            ),
            load_test=int(
                await self._tasks.count_documents({**owner_filt, "task_type": "load_test"})
            ),
            runs_today=int(await self._runs.count_documents(today)),
            changed_today=int(await self._runs.count_documents({**today, "outcome": "changed"})),
            problems_today=int(await self._runs.count_documents(problems)),
            unread_notifications=int(
                await self._notifications.count_documents({**owner_filt, "read": False})
            ),
        )


async def _remove_legacy_expiry(
    collection: Any, name: str = "created_at_ttl", field: str = "created_at"
) -> None:
    """只移除星哨旧版创建的过期索引。已有索引在配置移除后仍会自动删除文档。"""
    index = (await collection.index_information()).get(name)
    if not index or index["key"] != [(field, 1)] or "expireAfterSeconds" not in index:
        return
    try:
        await collection.drop_index(name)
    except OperationFailure as exc:
        # 并发启动时另一个调度器可能已经移除了该索引。
        if exc.code != 27:  # IndexNotFound
            raise


def _user_filter(query: str | None) -> dict[str, Any]:
    """构造用户搜索条件。"""
    if not query:
        return {}
    pattern = re.escape(query)
    return {
        "$or": [
            {"nickname": {"$regex": pattern, "$options": "i"}},
            {"handle": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}},
            {"sub": {"$regex": pattern, "$options": "i"}},
        ]
    }


def _task_filter(
    task_type: str | None, query: str | None, *, owner_id: str | None = None
) -> dict[str, Any]:
    """构造任务列表过滤条件。用户输入会先转义，避免被当成正则。"""
    filt: dict[str, Any] = {}
    if owner_id is not None:
        filt["owner_id"] = owner_id
    if task_type is not None:
        filt["task_type"] = task_type
    if query:
        pattern = re.escape(query)
        filt["$or"] = [
            {"name": {"$regex": pattern, "$options": "i"}},
            {"description": {"$regex": pattern, "$options": "i"}},
            {"request.url": {"$regex": pattern, "$options": "i"}},
        ]
    return filt
