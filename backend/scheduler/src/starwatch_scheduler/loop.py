"""定时领走到期任务。这个循环不直接访问目标网站。"""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress

from starwatch_core.cron import utcnow
from starwatch_core.schemas import Task, TaskType
from starwatch_scheduler.config import Settings
from starwatch_scheduler.executor import execute_task
from starwatch_scheduler.fetcher_client import FetchClient
from starwatch_scheduler.notify_service import NotifyService
from starwatch_scheduler.repository import TaskRepository

logger = logging.getLogger(__name__)


async def scheduler_loop(
    stop: asyncio.Event,
    *,
    repo: TaskRepository,
    fetcher: FetchClient,
    notifier: NotifyService,
    settings: Settings,
) -> None:
    """按轮询间隔领取到期任务，并放入非阻塞后台任务池执行。

    单个慢任务或压测不会卡住下一轮到期任务的领取；并发总量由两个 Semaphore 控制。
    每轮只领取还有空位的数量：领走的任务已加锁，如果在本地排队超过锁过期时间，
    下一轮会把它当成过期锁再次领取，造成重复执行。

    Args:
        stop: 置位后停止领取新任务，并等待或取消在途任务后退出。
        repo: 存储。
        fetcher: 抓取客户端。
        notifier: 通知服务。
        settings: 轮询和并发配置。
    """
    general_slots = max(1, settings.scheduler_max_concurrency)
    load_slots = max(1, settings.scheduler_load_concurrency)
    general_gate = asyncio.Semaphore(general_slots)
    load_gate = asyncio.Semaphore(load_slots)
    in_flight: set[asyncio.Task[None]] = set()
    try:
        while not stop.is_set():
            try:
                free = min(
                    settings.scheduler_batch_size,
                    general_slots + load_slots - len(in_flight),
                )
                due = await repo.claim_due(utcnow(), free) if free > 0 else []
                for task in due:
                    bg = asyncio.create_task(
                        _guarded(task, general_gate, load_gate, repo, fetcher, notifier)
                    )
                    in_flight.add(bg)
                    bg.add_done_callback(in_flight.discard)
            except Exception:
                logger.exception("调度循环本轮失败")
            try:
                await asyncio.wait_for(stop.wait(), timeout=settings.scheduler_poll_seconds)
            except TimeoutError:
                continue
    finally:
        for bg in list(in_flight):
            bg.cancel()
        if in_flight:
            with suppress(asyncio.CancelledError):
                await asyncio.gather(*in_flight, return_exceptions=True)


async def _guarded(
    task: Task,
    general_gate: asyncio.Semaphore,
    load_gate: asyncio.Semaphore,
    repo: TaskRepository,
    fetcher: FetchClient,
    notifier: NotifyService,
) -> None:
    """按任务类型选择并发闸门。"""
    gate = load_gate if task.task_type is TaskType.LOAD_TEST else general_gate
    async with gate:
        try:
            await execute_task(task, repo=repo, fetcher=fetcher, notifier=notifier)
        except Exception:
            logger.exception("后台任务执行异常 task=%s", task.id)
