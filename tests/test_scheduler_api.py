"""调度器 API、手动运行和结果入库。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from starwatch_core.schemas import FetchEnvelope, FetchRequest, Outcome, User
from starwatch_scheduler.auth import require_admin, require_user
from starwatch_scheduler.config import Settings
from starwatch_scheduler.main import create_app
from starwatch_scheduler.memory_store import MemoryRepository


class FakeFetcher:
    """按脚本返回抓取结果，并记住调用次数。"""

    def __init__(self) -> None:
        """从空脚本开始。"""
        self.envelopes: list[FetchEnvelope] = []
        self.calls = 0

    async def open(self) -> None:
        """测试替身没有连接。"""

    async def close(self) -> None:
        """测试替身没有连接。"""

    async def fetch(self, payload: FetchRequest) -> FetchEnvelope:
        """返回下一条脚本结果。"""
        self.calls += 1
        if not self.envelopes:
            raise AssertionError("missing scripted envelope")
        return self.envelopes.pop(0)


def _settings() -> Settings:
    """关闭调度循环，避免测试依赖时间流逝。"""
    return Settings(
        scheduler_enabled=False,
        rate_limit_requests=1000,
        cors_origins="http://localhost:5173",
        mongodb_uri="mongodb://example.invalid:27017",
    )


def _page_task() -> dict[str, object]:
    """一条网页监控任务。"""
    return {
        "name": "示例首页",
        "schedule": "every 1 minute",
        "task_type": "page_change",
        "request": {"url": "https://example.com"},
        "extract_rules": [{"name": "title", "kind": "css", "expression": "h1"}],
    }


def _envelope(
    outcome: Outcome, extracted: dict[str, list[str]] | None = None, **extra: object
) -> FetchEnvelope:
    """脚本化的抓取结果。"""
    return FetchEnvelope(
        outcome=outcome,
        requester="httpx",
        proxy_label="direct",
        status_code=200 if outcome is not Outcome.BLOCKED else 403,
        body="body",
        extracted=extracted or {},
        error_type="forbidden" if outcome is Outcome.BLOCKED else None,
        error_message="目标返回 403" if outcome is Outcome.BLOCKED else None,
        **extra,
    )


def test_task_run_stores_blocked_baseline_and_change() -> None:
    """创建任务后手动运行，拦截、基线和变化都会留下记录。"""
    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.BLOCKED),
        _envelope(Outcome.SUCCESS, {"title": ["甲"]}),
        _envelope(Outcome.SUCCESS, {"title": ["乙"]}),
    ]
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)
    with TestClient(app) as client:
        created = client.post("/api/tasks", json=_page_task())
        assert created.status_code == 201
        task_id = created.json()["id"]
        blocked = client.post(f"/api/tasks/{task_id}/run")
        assert blocked.status_code == 200
        assert blocked.json()["outcome"] == "blocked"
        baseline = client.post(f"/api/tasks/{task_id}/run")
        assert baseline.json()["outcome"] == "baseline"
        changed = client.post(f"/api/tasks/{task_id}/run")
        assert changed.json()["outcome"] == "changed"
        assert changed.json()["diff"]["changed"] is True
        listed = client.get("/api/runs", params={"task_id": task_id})
        assert listed.status_code == 200
        assert listed.json()["total"] == 3
        detail = client.get(f"/api/runs/{changed.json()['id']}")
        assert detail.json()["diff"]["fields"][0]["after"] == ["乙"]
        notes = client.get("/api/notifications")
        assert notes.json()["total"] >= 2
        stats = client.get("/api/stats")
        assert stats.json()["page_change"] == 1


def test_rename_preserves_task_lock_history_and_samples() -> None:
    """名称局部更新不改采集配置、触发时间、运行锁及已保存的历史。"""
    repo = MemoryRepository()
    fetcher = FakeFetcher()
    fetcher.envelopes = [_envelope(Outcome.SUCCESS, {"粉丝": ["123"]})]
    body = {
        **_page_task(),
        "schedule": "0 9 * * *",
        "schedule_timezone": "Asia/Shanghai",
        "target_type": "json",
        "extract_rules": [
            {"name": "粉丝", "kind": "jsonpath", "expression": "$.count", "value_type": "integer"}
        ],
    }
    with TestClient(create_app(_settings(), repo=repo, fetcher=fetcher)) as client:
        created = client.post("/api/tasks?run_on_create=true", json=body).json()
        task_id = created["id"]
        path = "/api/tasks/" + task_id
        history = client.get("/api/runs").json()
        samples = client.get(path + "/metrics").json()
        assert history["total"] == 1 and samples[0]["metrics"] == {"粉丝": 123}
        assert client.portal
        locked = client.portal.call(repo.lock_task, task_id, datetime.now(UTC))
        assert locked and locked.lock_token
        before = client.get(path).json()
        renamed = client.patch(path + "/name", json={"name": "  每日粉丝数  "})
        assert renamed.status_code == 200
        after = renamed.json()
        assert after == {**before, "name": "每日粉丝数", "updated_at": after["updated_at"]}
        assert after["running"] and not after["lock_token"]
        assert client.get(path).json() == after
        current = client.portal.call(repo.get_task, task_id)
        assert current and current.lock_token == locked.lock_token
        assert client.get("/api/runs").json() == history
        assert client.get(path + "/metrics").json() == samples
        assert fetcher.calls == 1


def test_rename_rejects_invalid_names_and_other_fields() -> None:
    """改名只接受合法名称，不允许同时切换启用状态。"""
    with TestClient(
        create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    ) as client:
        created = client.post("/api/tasks", json=_page_task()).json()
        path = "/api/tasks/" + created["id"]
        for body in (
            {},
            {"name": "　 "},
            {"name": "星" * 81},
            {"name": "新名称", "enabled": False},
        ):
            assert client.patch(path + "/name", json=body).status_code == 422
        assert client.get(path).json() == created
        assert client.patch(path + "/name", json={"name": "星" * 80}).status_code == 200
        assert client.patch("/api/tasks/missing/name", json={"name": "新名称"}).status_code == 404


def test_collect_on_create_stores_first_sample_and_preserves_interval() -> None:
    """首次正式采集只执行一次。仅保留异常时，基线和整数仍单独保存。"""
    fetcher = FakeFetcher()
    fetcher.envelopes = [_envelope(Outcome.SUCCESS, {"粉丝": ["123"]})]
    body = {
        **_page_task(),
        "schedule": "every 24 hours",
        "target_type": "json",
        "log_retention": "errors_only",
        "extract_rules": [
            {"name": "粉丝", "kind": "jsonpath", "expression": "$.count", "value_type": "integer"}
        ],
    }
    with TestClient(create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)) as client:
        created = client.post("/api/tasks?run_on_create=true", json=body)
        assert created.status_code == 201
        task = created.json()
        assert task["running"] and task["lock_token"] is None
        path = "/api/tasks/" + task["id"]
        finished = client.get(path).json()
        assert not finished["running"] and finished["last_outcome"] == "baseline"
        due = datetime.fromisoformat(finished["next_run_at"])
        assert due - datetime.fromisoformat(task["created_at"]) == timedelta(days=1)
        assert finished["next_run_at"] == task["next_run_at"]
        assert [row["metrics"] for row in client.get(path + "/metrics").json()] == [{"粉丝": 123}]
        assert client.get("/api/runs").json()["total"] == 1
        updated = client.put(path, json={**body, "name": "已修改"})
        assert updated.json()["next_run_at"] == task["next_run_at"]
        assert fetcher.calls == 1
        fetcher.envelopes = [_envelope(Outcome.SUCCESS, {"粉丝": ["123"]})]
        assert client.post(path + "/run").json()["outcome"] == "unchanged"


def test_failed_first_collection_keeps_task_log_and_cron() -> None:
    """首次采集异常也应成功创建并解锁，Cron、日志和重试可用。"""
    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.BLOCKED),
        _envelope(Outcome.SUCCESS, {"title": ["ok"]}),
    ]
    body = {
        **_page_task(),
        "schedule": "0 9 * * *",
        "schedule_timezone": "Asia/Shanghai",
        "log_retention": "errors_only",
    }
    with TestClient(create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)) as client:
        created = client.post("/api/tasks?run_on_create=true", json=body)
        assert created.status_code == 201 and fetcher.calls == 1
        path = "/api/tasks/" + created.json()["id"]
        task = client.get(path).json()
        assert task["enabled"] and not task["running"] and task["last_outcome"] == "blocked"
        assert task["next_run_at"] == created.json()["next_run_at"]
        assert "T01:00:00" in task["next_run_at"]
        assert client.get(path + "/metrics").json() == []
        runs = client.get("/api/runs").json()
        assert runs["total"] == 1
        failure = client.get("/api/runs/" + runs["items"][0]["id"]).json()
        assert failure["expires_at"] is None and failure["outcome"] == "blocked"
        assert client.post(path + "/run").json()["outcome"] == "baseline"
        assert client.get(path).json()["next_run_at"] == task["next_run_at"]


def test_collect_on_create_only_for_explicit_enabled_page_tasks() -> None:
    fetcher = FakeFetcher()
    with TestClient(create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)) as client:
        for override in (
            {"enabled": False},
            {"task_type": "api_check"},
            {"task_type": "load_test"},
        ):
            invalid = client.post(
                "/api/tasks?run_on_create=true", json={**_page_task(), **override}
            )
            assert invalid.status_code == 422
        assert client.get("/api/tasks").json()["total"] == 0
        for params in ({}, {"run_on_create": "false"}):
            task = client.post("/api/tasks", params=params, json=_page_task()).json()
            assert not task["running"] and task["last_run_at"] is None
        paused = client.post("/api/tasks", json={**_page_task(), "enabled": False}).json()
        client.patch("/api/tasks/" + paused["id"], json={"enabled": True}).raise_for_status()
        assert fetcher.calls == 0


def test_validation_and_unknown_plugin() -> None:
    """坏的 cron、未知请求器和静态代理缺参都返回 422。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        bad_cron = client.post("/api/tasks", json={**_page_task(), "schedule": "nope"})
        assert bad_cron.status_code == 422
        assert bad_cron.json()["code"] == "invalid_schedule"
        unknown = client.post(
            "/api/tasks",
            json={**_page_task(), "requester": {"name": "does-not-exist", "params": {}}},
        )
        assert unknown.status_code == 422
        assert unknown.json()["code"] == "unknown_plugin"
        proxy = client.post(
            "/api/tasks",
            json={**_page_task(), "proxy": {"provider": "static", "params": {}}},
        )
        assert proxy.status_code == 422
        assert proxy.json()["code"] == "invalid_proxy"
        plugins = client.get("/api/plugins")
        assert any(item["name"] == "webhook" and item["implemented"] for item in plugins.json())


def test_disable_delete_and_cors() -> None:
    """可以停用、删除任务，并且只反射允许的来源。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        created = client.post("/api/tasks", json=_page_task())
        task_id = created.json()["id"]
        patched = client.patch(f"/api/tasks/{task_id}", json={"enabled": False})
        assert patched.json()["enabled"] is False
        deleted = client.delete(f"/api/tasks/{task_id}")
        assert deleted.status_code == 204
        missing = client.get(f"/api/tasks/{task_id}")
        assert missing.status_code == 404
        allowed = client.get("/api/stats", headers={"Origin": "http://localhost:5173"})
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
        denied = client.get("/api/stats", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in denied.headers


def test_compare_arbitrary_versions_and_reject_other_tasks_or_failures() -> None:
    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.SUCCESS, {"content": ["第一版\n保留"]}),
        _envelope(Outcome.SUCCESS, {"content": ["第二版\n保留"]}),
        _envelope(Outcome.SUCCESS, {"content": ["第三版\n新增\n保留"]}),
        _envelope(Outcome.BLOCKED),
        _envelope(Outcome.SUCCESS, {"content": ["其他任务"]}),
    ]
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)
    with TestClient(app) as client:
        task = client.post(
            "/api/tasks",
            json={
                **_page_task(),
                "extract_rules": [{"name": "content", "kind": "css", "expression": "article"}],
            },
        ).json()
        task_id = task["id"]
        runs = [client.post(f"/api/tasks/{task_id}/run").json() for _ in range(4)]
        compared = client.get(
            f"/api/runs/{runs[2]['id']}/compare", params={"before_id": runs[0]["id"]}
        )
        assert compared.status_code == 200
        field = compared.json()["fields"][0]
        assert field["before"] == ["第一版\n保留"]
        assert [line["status"] for line in field["lines"]] == ["modified", "added", "unchanged"]
        other = client.post("/api/tasks", json=_page_task()).json()
        other_run = client.post(f"/api/tasks/{other['id']}/run").json()
        assert (
            client.get(
                f"/api/runs/{runs[2]['id']}/compare", params={"before_id": other_run["id"]}
            ).status_code
            == 422
        )
        assert (
            client.get(
                f"/api/runs/{runs[2]['id']}/compare", params={"before_id": runs[3]["id"]}
            ).status_code
            == 422
        )
        assert (
            client.get(
                f"/api/runs/{runs[2]['id']}/compare", params={"before_id": "missing"}
            ).status_code
            == 404
        )


def test_target_type_and_optional_comparison_are_saved_and_validated() -> None:
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        body = {
            **_page_task(),
            "target_type": "json",
            "compare_enabled": False,
            "extract_rules": [{"name": "data", "kind": "jsonpath", "expression": "$"}],
        }
        created = client.post("/api/tasks", json=body)
        assert created.status_code == 201
        task = created.json()
        assert task["target_type"] == "json"
        assert task["compare_enabled"] is False
        updated = client.put(f"/api/tasks/{task['id']}", json={**body, "compare_enabled": True})
        assert updated.json()["compare_enabled"] is True
        invalid = client.post("/api/tasks", json={**_page_task(), "target_type": "json"})
        assert invalid.status_code == 422


def test_disabled_notification_retains_configuration_and_suppresses_delivery() -> None:
    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.SUCCESS, {"title": ["旧"]}),
        _envelope(Outcome.SUCCESS, {"title": ["新"]}),
    ]
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)
    with TestClient(app) as client:
        task = client.post(
            "/api/tasks",
            json={
                **_page_task(),
                "notify": {"enabled": False, "provider": "none", "on": ["change"]},
            },
        ).json()
        assert task["notify"]["enabled"] is False
        assert task["notify"]["on"] == ["change"]
        client.post(f"/api/tasks/{task['id']}/run")
        changed = client.post(f"/api/tasks/{task['id']}/run")
        assert changed.json()["outcome"] == "changed"
        assert client.get("/api/notifications").json()["total"] == 0


def test_tools_and_preset_tags() -> None:
    """其他程序能看到可调用接口，预设标签只能用给定名字。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        tools = client.get("/api/tools")
        assert tools.status_code == 200
        names = {item["name"] for item in tools.json()}
        assert {"list_tasks", "create_task", "run_task"} <= names
        created = client.post("/api/tasks", json={**_page_task(), "tags": ["价格"]})
        assert created.status_code == 201
        assert created.json()["tags"] == ["价格"]
        rejected = client.post("/api/tasks", json={**_page_task(), "tags": ["自定义"]})
        assert rejected.status_code == 422
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["edition"] == "community"


def test_integer_metrics_keep_zero_and_ignore_failed_samples() -> None:
    fetcher = FakeFetcher()
    values = {"粉丝": ["0"], "关注": ["2"]}
    fetcher.envelopes = [
        _envelope(Outcome.SUCCESS, values),
        _envelope(Outcome.FAILURE, {"粉丝": ["999"]}),
        _envelope(Outcome.SUCCESS, values),
        _envelope(Outcome.SUCCESS, {"粉丝": ["3"], "关注": ["1"]}),
    ]
    task = {
        **_page_task(),
        "schedule": "every 24 hours",
        "target_type": "json",
        "extract_rules": [
            {"name": name, "kind": "jsonpath", "expression": path, "value_type": "integer"}
            for name, path in (("粉丝", "$.data.follower"), ("关注", "$.data.following"))
        ],
    }
    with TestClient(create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)) as client:
        created = client.post("/api/tasks", json=task).json()
        assert created["schedule"]["interval_seconds"] == 86400
        path = "/api/tasks/" + created["id"]
        for outcome in ("baseline", "failure", "unchanged", "changed"):
            assert client.post(path + "/run").json()["outcome"] == outcome
        rows = client.get(path + "/metrics").json()
        assert [r["metrics"] for r in rows] == [
            {"粉丝": 0, "关注": 2},
            {"粉丝": 0, "关注": 2},
            {"粉丝": 3, "关注": 1},
        ]
        assert set(rows[0]) == {"metrics", "started_at"}
        assert client.get(path + "/metrics?limit=1").json() == rows[-1:]


def test_jsonpath_preview_integer_errors_are_per_field() -> None:
    rules = [
        {
            "name": field,
            "kind": "jsonpath",
            "expression": "$.data." + field,
            "value_type": "integer",
        }
        for field in ("count", "bad", "items[*]", "absent", "large", "flag", "[")
    ]
    body = '{"data":{"count":"000","bad":1.2,"items":[1,2],"large":9007199254740992,"flag":true}}'
    with TestClient(
        create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    ) as client:
        result = client.post("/api/debug/preview", json={"body": body, "rules": rules}).json()
        assert result[0] == {"value": "0"}
        assert all(row.get("error") for row in result[1:])
        assert not client.get("/api/debug/saved/history").json()


def test_metrics_range_pages_survive_run_expiry() -> None:
    from datetime import UTC, datetime, timedelta

    from starwatch_core.schemas import Run, TaskType

    repo = MemoryRepository()
    with TestClient(create_app(_settings(), repo=repo, fetcher=FakeFetcher())) as client:
        task_id = client.post("/api/tasks", json=_page_task()).json()["id"]
        path = "/api/tasks/" + task_id + "/metrics"
        base = datetime(2024, 1, 1, tzinfo=UTC)
        assert client.portal
        for number in range(403):
            stamp = base + timedelta(days=min(number, 400))
            run = Run(
                id=str(number),
                task_id=task_id,
                task_type=TaskType.PAGE_CHANGE,
                owner_id="other" if number == 402 else None,
                task_name="history",
                summary="test",
                outcome=Outcome.UNCHANGED,
                started_at=stamp,
                finished_at=stamp,
                created_at=stamp,
                metrics={"followers": number},
                requester="httpx",
            )
            client.portal.call(repo.insert_run, run)
        repo._runs.clear()  # Simulate expiry of bulky run documents.
        rows = client.get(path, params={"limit": 2000}).json()
        assert [r["metrics"]["followers"] for r in rows] == list(range(402))
        assert client.get(path + "?limit=1&offset=1").json() == rows[400:401]
        for since, until in [(31, 60), (31, 121)]:
            params = {
                "since": (base + timedelta(days=since)).isoformat(),
                "until": (base + timedelta(days=until)).isoformat(),
                "limit": 2000,
            }
            assert client.get(path, params=params).json() == rows[since : until + 1]
        assert client.get(path + "?since=2026-01-01T00:00:00Z").json() == []
        assert client.get(path + "?since=2025-01-01").status_code == 422


def test_log_retention_changes_filter_confirm_delete_and_keep_metrics() -> None:
    from datetime import datetime, timedelta

    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.SUCCESS, {"count": [str(number)]}, latency_ms=19.2) for number in range(3)
    ] + [
        _envelope(Outcome.BLOCKED),
        _envelope(Outcome.TIMEOUT),
        _envelope(Outcome.FAILURE),
        _envelope(Outcome.EMPTY),
    ]
    repo = MemoryRepository()
    with TestClient(create_app(_settings(), repo=repo, fetcher=fetcher)) as client:
        config = {
            **_page_task(),
            "name": "B站[1]",
            "extract_rules": [
                {
                    "name": "count",
                    "kind": "jsonpath",
                    "expression": "$.count",
                    "value_type": "integer",
                }
            ],
            "target_type": "json",
        }
        task = client.post("/api/tasks", json=config).json()
        assert task["log_retention"] == "forever"
        path = "/api/tasks/" + task["id"]
        first = client.post(path + "/run").json()
        assert first["log_retained"] and first["expires_at"] is None
        assert client.put(path, json={**config, "log_retention": "bad"}).status_code == 422
        client.put(path, json={**config, "log_retention": "30d"}).raise_for_status()
        timed = client.post(path + "/run").json()
        assert datetime.fromisoformat(timed["expires_at"]) - datetime.fromisoformat(
            timed["finished_at"]
        ) == timedelta(days=30)
        client.put(path, json={**config, "log_retention": "errors_only"}).raise_for_status()
        assert client.put(path, json=config).json()["log_retention"] == "errors_only"
        discarded = client.post(path + "/run").json()
        assert discarded["outcome"] == "changed" and discarded["log_retained"]
        assert not discarded["body_retained"] and discarded["body"] == ""
        detail = client.get("/api/runs/" + discarded["id"]).json()
        assert detail["latency_ms"] == 19.2 and detail["status_code"] == 200
        assert detail["extracted"] == {"count": ["2"]} and detail["body"] == ""
        assert detail["diff"]["changed"] and detail["previous"] == {"count": ["1"]}
        assert client.portal
        assert client.get("/api/runs/" + timed["id"]).json()["body"] == "body"
        client.portal.call(repo.expire_bodies, datetime.fromisoformat(timed["expires_at"]))
        expired = client.get("/api/runs/" + timed["id"]).json()
        assert not expired["body_retained"] and expired["body"] == ""
        assert expired["status_code"] == 200 and expired["latency_ms"] == 19.2
        assert expired["extracted"] == {"count": ["1"]} and expired["metrics"] == {"count": 1}
        assert client.get("/api/runs/" + first["id"]).json()["body"] == "body"
        assert repo._snapshots[task["id"]].fields == {"count": ["2"]}
        for option in ("errors_only", "30d"):
            client.put(path, json={**config, "log_retention": option}).raise_for_status()
            for _ in range(2):
                failure = client.post(path + "/run").json()
                assert failure["log_retained"] and failure["expires_at"] is None
                assert client.get("/api/runs/" + failure["id"]).json()["body"] == "body"
        params = {
            "q": "站[1]",
            "since": timed["started_at"],
            "until": discarded["started_at"],
            "outcome": "changed",
        }
        result = client.get("/api/runs", params=params).json()
        assert [r["id"] for r in result["items"]] == [timed["id"]]
        assert (
            client.get(
                "/api/runs", params={"since": timed["started_at"], "until": first["started_at"]}
            ).status_code
            == 422
        )
        assert client.get("/api/runs/" + first["id"]).json()["expires_at"] is None
        assert client.get("/api/runs").json()["total"] == 7
        delete = "/api/runs/delete"
        assert client.post(delete, json={"ids": [], "confirmed": True}).status_code == 422
        assert (
            client.post(delete, json={"ids": [timed["id"]], "confirmed": False}).status_code == 422
        )
        assert client.post(
            delete, json={"ids": [timed["id"], first["id"]], "confirmed": True}
        ).json() == {"deleted": 2}
        assert client.get("/api/runs").json()["total"] == 5
        assert client.get("/api/runs/" + timed["id"]).status_code == 404
        assert [r["metrics"]["count"] for r in client.get(path + "/metrics").json()] == [0, 1, 2]
        notices = client.get("/api/notifications").json()["items"]
        assert any(not item["run_available"] for item in notices if item["run_id"] == timed["id"])


def test_schedule_preview_and_replace_timezone() -> None:
    """预览与保存一致，旧客户端修改任务不重置时区，非法日期不能保存。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        preview = "/api/tasks/schedule-preview"
        rule = {"schedule": "15 9 * * *", "schedule_timezone": "UTC+08:00"}
        times = client.post(preview, json=rule).json()
        assert len(times) == 3 and all("T01:15:00" in t for t in times)
        assert client.get("/api/tasks").json()["total"] == 0
        task = client.post("/api/tasks", json={**_page_task(), **rule}).json()
        assert task["next_run_at"] == times[0]
        path = "/api/tasks/" + task["id"]
        updated = client.put(path, json={**_page_task(), "schedule": rule["schedule"]}).json()
        assert updated["schedule"]["timezone"] == "UTC+08:00"
        assert updated["next_run_at"] == times[0]
        rule["schedule_timezone"] = "UTC"
        updated = client.put(path, json={**_page_task(), **rule}).json()
        assert "T09:15:00" in updated["next_run_at"]
        assert client.post(preview, json={"schedule": "0 0 31 2 *"}).status_code == 422
        assert client.post(preview, json={"schedule": "every 2s"}).status_code == 422
        assert client.post(preview, json={**rule, "schedule_timezone": "bad"}).status_code == 422


def test_preview_keeps_existing_interval_anchor() -> None:
    """编辑时预览从原计划继续计算，不从编辑时刻重新起算。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        task = client.post("/api/tasks", json=_page_task()).json()
        url = "/api/tasks/schedule-preview"
        rule = {"schedule": "every 1 minute", "schedule_timezone": "UTC+08:00"}
        times = client.post(url, params={"task_id": task["id"]}, json=rule).json()
        assert times[0] == task["next_run_at"]
        assert client.post(url, params={"task_id": "missing"}, json=rule).status_code == 404


def test_iana_preview_and_daily_stats() -> None:
    """支持非整点偏移，拒绝未知时区。"""
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=FakeFetcher())
    with TestClient(app) as client:
        zone = "Asia/Kathmandu"
        rule = {"schedule": "0 9 * * *", "schedule_timezone": zone}
        times = client.post("/api/tasks/schedule-preview", json=rule).json()
        assert len(times) == 3 and all("T03:15:00" in t for t in times)
        task = client.post("/api/tasks", json={**_page_task(), **rule}).json()
        assert task["schedule"]["timezone"] == zone
        assert client.get("/api/stats", params={"timezone": zone}).status_code == 200
        assert client.get("/api/stats", params={"timezone": "Invalid/Zone"}).status_code == 422


def test_daily_stats_follow_account_midnight() -> None:
    """北京时间刚跨天，在纽约当天仍能看到同一条运行。"""
    fetcher = FakeFetcher()
    fetcher.envelopes = [_envelope(Outcome.SUCCESS, {"title": ["测试"]})]
    app = create_app(_settings(), repo=MemoryRepository(), fetcher=fetcher)
    now = datetime(2026, 12, 15, 16, 1, tzinfo=UTC)
    before = datetime(2026, 12, 15, 15, 59, tzinfo=UTC)
    app.dependency_overrides[require_admin] = lambda: User(
        id="admin", issuer="test", sub="1", is_admin=True, created_at=before, last_login_at=now
    )
    with (
        TestClient(app) as client,
        patch("starwatch_scheduler.executor.utcnow", return_value=before),
        patch("starwatch_scheduler.routers.system.utcnow", return_value=now),
        patch("starwatch_scheduler.routers.admin.utcnow", return_value=now),
    ):
        task = client.post("/api/tasks", json=_page_task()).json()
        client.post("/api/tasks/" + task["id"] + "/run").raise_for_status()
        for zone, count in [("Asia/Shanghai", 0), ("America/New_York", 1)]:
            params = {"timezone": zone}
            assert client.get("/api/stats", params=params).json()["runs_today"] == count
            overview = client.get("/api/admin/overview", params=params)
            overview.raise_for_status()
            assert overview.json()["stats"]["runs_today"] == count


def test_activity_is_bounded_per_task_and_independent_of_log_deletion() -> None:
    """批量预览只展示本页，限制每项数量，删除记录不影响独立样本。"""
    repo = MemoryRepository()
    fetcher = FakeFetcher()
    fetcher.envelopes = [
        _envelope(Outcome.SUCCESS, {"count": [str(n)]}, latency_ms=n) for n in range(38)
    ]
    body = {
        **_page_task(),
        "target_type": "json",
        "log_retention": "errors_only",
        "extract_rules": [
            {"name": "count", "kind": "jsonpath", "expression": "$.count", "value_type": "integer"}
        ],
    }
    with TestClient(create_app(_settings(), repo=repo, fetcher=fetcher)) as client:
        a = client.post("/api/tasks", json=body).json()["id"]
        b = client.post("/api/tasks", json={**body, "name": "第二项"}).json()["id"]
        for _ in range(37):
            client.post(f"/api/tasks/{a}/run").raise_for_status()
        last = client.post(f"/api/tasks/{b}/run").json()
        assert "activity" not in client.get("/api/tasks").json()
        path = "/api/tasks?include_activity=true"
        activities = client.get(path).json()["activity"]
        assert len(activities[a]["runs"]) == 36 and activities[a]["runs"][0]["latency_ms"] == 36
        assert [x["metrics"]["count"] for x in activities[a]["samples"]] == list(range(1, 37))
        assert len(activities[b]["runs"]) == 1
        assert set(activities[b]["runs"][0]) == {
            "id",
            "outcome",
            "started_at",
            "status_code",
            "latency_ms",
        }
        assert set(client.get(path + "&q=第二项").json()["activity"]) == {b}
        client.post(
            "/api/runs/delete", json={"confirmed": True, "ids": [last["id"]]}
        ).raise_for_status()
        after = client.get(path).json()["activity"][b]
        assert not after["runs"] and after["samples"] == activities[b]["samples"]


def test_public_metrics_follow_current_integer_rules() -> None:
    """改为文本或移除的字段不再出现在公开曲线，私有样本保持不变。"""
    fetcher = FakeFetcher()
    fetcher.envelopes = [_envelope(Outcome.SUCCESS, {"keep": ["1"], "old": ["2"], "hidden": ["3"]})]
    settings = _settings().model_copy(update={"auth_enabled": True})
    app = create_app(settings, repo=MemoryRepository(), fetcher=fetcher)
    now = datetime.now(UTC)
    app.dependency_overrides[require_user] = lambda: User(
        id="alice", issuer="test", sub="1", created_at=now, last_login_at=now
    )
    rules = [
        {"name": k, "kind": "jsonpath", "expression": "$." + k, "value_type": "integer"}
        for k in ("keep", "old", "hidden")
    ]
    body = {**_page_task(), "target_type": "json", "extract_rules": rules}
    with TestClient(app) as client:
        task_id = client.post("/api/tasks", json=body).json()["id"]
        path = "/api/tasks/" + task_id
        public = "/api/public/tasks/" + task_id
        client.post(path + "/run").raise_for_status()
        client.patch(path + "/visibility", json={"is_public": True}).raise_for_status()
        samples = client.get(path + "/metrics").json()
        assert samples[0]["metrics"] == {"keep": 1, "old": 2, "hidden": 3}
        assert client.get(public + "/metrics").json() == samples
        current = [rules[0], {**rules[1], "value_type": "text"}]
        client.put(path, json={**body, "extract_rules": current}).raise_for_status()
        assert client.get(public).json()["metrics"] == ["keep"]
        assert client.get(public + "/metrics").json() == [{**samples[0], "metrics": {"keep": 1}}]
        assert client.get(path + "/metrics").json() == samples
