"""卡片和公开页使用独立白名单，不返回请求、响应或错误文本。"""

from datetime import datetime

from pydantic import BaseModel, Field

from starwatch_core.schemas import MetricSample, Outcome, Page, Task, TaskType

ACTIVITY_LIMIT = 36


class PublicRun(BaseModel):
    """访客只读的运行状态。"""

    outcome: Outcome
    started_at: datetime
    latency_ms: float | None = None
    status_code: int | None = None


class RunPoint(PublicRun):
    """本人可打开运行详情。"""

    id: str


class Activity(BaseModel):
    """最近运行倒序，曲线样本升序，与原有详情接口一致。"""

    runs: list[RunPoint]
    samples: list[MetricSample]


class TaskPage(Page[Task]):
    """按需加载本页所有任务的预览。"""

    activity: dict[str, Activity] | None = Field(default=None, exclude_if=lambda v: v is None)


class PublicTask(BaseModel):
    """公开展示的任务信息。"""

    id: str
    name: str
    task_type: TaskType
    enabled: bool
    running: bool
    last_run_at: datetime | None
    last_outcome: Outcome | None
    metrics: list[str]

    @classmethod
    def from_task(cls, task: Task) -> PublicTask:
        """仅展示现有整数规则名称。"""
        return cls(
            id=task.id,
            name=task.name,
            task_type=task.task_type,
            enabled=task.enabled,
            running=task.running,
            last_run_at=task.last_run_at,
            last_outcome=task.last_outcome,
            metrics=[r.name for r in task.extract_rules if r.value_type == "integer"],
        )


class PublicDetail(PublicTask):
    """不包含私有运行 ID、正文、提取文本和配置。"""

    runs: list[PublicRun]
