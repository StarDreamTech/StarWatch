"""P0/P1 安全加固、非阻塞调度、星梦 OAuth 2.0 与管理后台测试。"""

from __future__ import annotations

import asyncio
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from starwatch_core.errors import UnsafeUrlError
from starwatch_core.netsec import validate_outbound_url_sync
from starwatch_core.notifiers import Event, WebhookNotifier
from starwatch_core.ratelimit import RateLimiter
from starwatch_core.redaction import REDACTED_SECRET
from starwatch_core.schemas import FetchEnvelope, FetchRequest, Outcome
from starwatch_fetcher.service import FetchService
from starwatch_scheduler.config import Settings
from starwatch_scheduler.loop import scheduler_loop
from starwatch_scheduler.main import create_app
from starwatch_scheduler.memory_store import MemoryRepository
from starwatch_scheduler.notify_service import NotifyService


def _sample_task(name: str = "演示任务", **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": name,
        "schedule": "every 1 minute",
        "task_type": "api_check",
        "request": {
            "url": "https://example.com/health",
            "headers": {"Authorization": "Bearer super-secret", "X-Trace": "ok"},
            "cookies": {"sid": "cookie-secret"},
        },
        "proxy": {
            "provider": "static",
            "params": {
                "scheme": "http",
                "server": "proxy.example.com",
                "port": 8080,
                "username": "alice",
                "password": "proxy-secret-password",
            },
        },
        "assertions": [{"kind": "status", "expected": "200"}],
    }
    base.update(overrides)
    return base


class _FakeFetcher:
    def __init__(self, delay: float = 0.0) -> None:
        self.delay = delay
        self.calls: list[FetchRequest] = []

    async def open(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def fetch(self, payload: FetchRequest) -> FetchEnvelope:
        self.calls.append(payload)
        if self.delay:
            await asyncio.sleep(self.delay)
        return FetchEnvelope(
            outcome=Outcome.SUCCESS,
            status_code=200,
            latency_ms=12.0,
            body='{"ok": true}',
            requester=payload.requester.name,
            proxy_label=payload.proxy.provider,
        )


def test_ssrf_blocks_private_and_metadata_urls() -> None:
    for blocked in (
        "http://127.0.0.1:8080/admin",
        "http://localhost/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/",
        "file:///etc/passwd",
        "ftp://example.com/file",
    ):
        with pytest.raises(UnsafeUrlError):
            validate_outbound_url_sync(blocked, allow_private=False)
    validate_outbound_url_sync("http://127.0.0.1:8080/ok", allow_private=True)


async def test_fetcher_and_webhook_enforce_ssrf() -> None:
    service = FetchService(allow_private_networks=False)
    envelope = await service.execute(
        FetchRequest.model_validate(
            {"request": {"url": "http://127.0.0.1:8081/health"}, "task_type": "api_check"}
        )
    )
    assert envelope.outcome is Outcome.FAILURE
    assert envelope.error_type == "ssrf_blocked"

    notifier = WebhookNotifier(allow_private_networks=False)
    delivery = await notifier.send(
        Event(title="t", message="m", category="failure", payload={}),
        {"url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert delivery.status == "failed"


def test_task_credentials_redacted_and_preserved_on_edit() -> None:
    repo = MemoryRepository()
    app = create_app(
        Settings(repository_backend="memory", scheduler_enabled=False, auth_enabled=False),
        repo=repo,
        fetcher=_FakeFetcher(),
    )
    with TestClient(app) as client:
        created = client.post("/api/tasks", json=_sample_task())
        assert created.status_code == 201
        data = created.json()
        assert data["request"]["headers"]["Authorization"] == REDACTED_SECRET
        assert data["request"]["headers"]["X-Trace"] == "ok"
        assert data["request"]["cookies"]["sid"] == REDACTED_SECRET
        assert data["proxy"]["params"]["password"] == REDACTED_SECRET

        # 编辑任务但提交脱敏占位符，底层明文凭据应被保留
        updated_payload = _sample_task(name="改名后的任务")
        updated_payload["request"] = data["request"]
        updated_payload["proxy"] = data["proxy"]
        replaced = client.put(f"/api/tasks/{data['id']}", json=updated_payload)
        assert replaced.status_code == 200
        assert replaced.json()["proxy"]["params"]["password"] == REDACTED_SECRET

    stored = asyncio.run(repo.get_task(data["id"]))
    assert stored is not None
    assert stored.request.headers["Authorization"] == "Bearer super-secret"
    assert stored.request.cookies["sid"] == "cookie-secret"
    assert stored.proxy.params["password"] == "proxy-secret-password"


async def test_rate_limiter_prunes_stale_keys() -> None:
    limiter = RateLimiter(limit=5, window_seconds=0)
    for idx in range(300):
        assert await limiter.allow(f"10.0.0.{idx}") is True
    assert len(limiter._hits) < 100


async def test_scheduler_loop_does_not_block_on_slow_task() -> None:
    repo = MemoryRepository()
    fetcher = _FakeFetcher(delay=0.35)
    notifier = NotifyService(repo)
    settings = Settings(
        repository_backend="memory",
        scheduler_enabled=True,
        scheduler_poll_seconds=0.05,
        scheduler_max_concurrency=4,
    )
    app = create_app(settings, repo=repo, fetcher=fetcher)
    task_svc = app.state.tasks
    t1 = await task_svc.create_task(
        __import__("starwatch_core.schemas", fromlist=["TaskCreate"]).TaskCreate.model_validate(
            _sample_task("慢任务")
        )
    )
    # 立即到期
    past = t1.created_at.replace(year=2020)
    await repo.save_task(t1.model_copy(update={"next_run_at": past}))

    stop = asyncio.Event()
    loop_task = asyncio.create_task(
        scheduler_loop(stop, repo=repo, fetcher=fetcher, notifier=notifier, settings=settings)
    )
    await asyncio.sleep(0.12)
    # 任务已在后台执行中，但循环并未卡死，且能立刻响应第二个到期任务
    t2 = await task_svc.create_task(
        __import__("starwatch_core.schemas", fromlist=["TaskCreate"]).TaskCreate.model_validate(
            _sample_task("第二个任务")
        )
    )
    await repo.save_task(t2.model_copy(update={"next_run_at": past}))
    await asyncio.sleep(0.12)
    stop.set()
    await loop_task
    assert len(fetcher.calls) >= 2


async def test_scheduler_loop_claims_only_free_slots() -> None:
    repo = MemoryRepository()
    fetcher = _FakeFetcher(delay=0.4)
    notifier = NotifyService(repo)
    settings = Settings(
        repository_backend="memory",
        scheduler_enabled=True,
        scheduler_poll_seconds=0.05,
        scheduler_max_concurrency=1,
        scheduler_load_concurrency=1,
    )
    app = create_app(settings, repo=repo, fetcher=fetcher)
    schemas = __import__("starwatch_core.schemas", fromlist=["TaskCreate"])
    for idx in range(5):
        task = await app.state.tasks.create_task(
            schemas.TaskCreate.model_validate(_sample_task(f"任务{idx}"))
        )
        await repo.save_task(
            task.model_copy(update={"next_run_at": task.created_at.replace(year=2020)})
        )

    limits: list[int] = []
    claim_due = repo.claim_due

    async def spy(now, limit):  # type: ignore[no-untyped-def]
        limits.append(limit)
        return await claim_due(now, limit)

    repo.claim_due = spy  # type: ignore[method-assign]
    stop = asyncio.Event()
    loop_task = asyncio.create_task(
        scheduler_loop(stop, repo=repo, fetcher=fetcher, notifier=notifier, settings=settings)
    )
    await asyncio.sleep(0.25)
    locked = [
        task
        for task in (await repo.list_tasks(task_type=None, query=None, limit=10, offset=0))[0]
        if task.running
    ]
    stop.set()
    await loop_task
    # 两个闸门各一个空位：领走的任务不超过两个，其余仍留在库里等下一轮。
    assert len(locked) <= 2
    assert limits and max(limits) <= 2


def _mock_oauth_transport(users_by_code: dict[str, dict[str, object]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/token":
            body = parse_qs(request.content.decode())
            code = body["code"][0]
            assert body["code_verifier"][0]
            if code not in users_by_code:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(
                200,
                json={"access_token": f"tok_{code}", "token_type": "Bearer", "expires_in": 3600},
            )
        if request.url.path == "/oauth2/userinfo":
            auth = request.headers.get("Authorization", "")
            code = auth.removeprefix("Bearer tok_")
            return httpx.Response(200, json=users_by_code[code])
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def _oauth_login_client(client: TestClient, code: str) -> None:
    login_resp = client.get("/api/auth/login?next=/pages", follow_redirects=False)
    assert login_resp.status_code == 302
    loc = urlsplit(login_resp.headers["location"])
    params = parse_qs(loc.query)
    assert params["code_challenge_method"] == ["S256"]
    state = params["state"][0]
    cb = client.get(f"/api/auth/callback?code={code}&state={state}", follow_redirects=False)
    assert cb.status_code == 302
    assert cb.headers["location"] == "/pages"


def test_stardream_oauth_isolation_and_admin_dashboard() -> None:
    repo = MemoryRepository()
    settings = Settings(
        repository_backend="memory",
        scheduler_enabled=False,
        auth_enabled=True,
        oauth_issuer="https://api.stardreamfly.com",
        oauth_client_id="sd_app_test",
        oauth_client_secret="sd_sec_test",
        oauth_redirect_uri="http://localhost:5173/api/auth/callback",
        session_secret="test-session-secret-key",
        admin_subs="1",
    )
    app = create_app(settings, repo=repo, fetcher=_FakeFetcher())
    app.state.oauth_transport = _mock_oauth_transport(
        {
            "code_admin": {
                "sub": "1",
                "uid": 1,
                "handle": "admin_user",
                "nickname": "超级管理员",
                "email": "admin@stardreamfly.com",
                "vip_tier": "max_vip",
                "is_vip": True,
            },
            "code_alice": {
                "sub": "2",
                "uid": 2,
                "handle": "alice",
                "nickname": "爱丽丝",
                "email": "alice@example.com",
                "vip_tier": "pro_vip",
                "is_vip": True,
            },
            "code_bob": {
                "sub": "3",
                "uid": 3,
                "handle": "bob",
                "nickname": "鲍勃",
                "email": "bob@example.com",
                "vip_tier": "none",
                "is_vip": False,
            },
        }
    )

    with (
        TestClient(app) as anon,
        TestClient(app) as alice,
        TestClient(app) as bob,
        TestClient(app) as admin,
    ):
        # 未登录访问受保护接口返回 401
        assert anon.get("/api/auth/config").json()["auth_enabled"] is True
        assert anon.get("/api/tasks").status_code == 401
        assert anon.get("/api/admin/overview").status_code == 401

        # Alice 登录并创建任务
        _oauth_login_client(alice, "code_alice")
        me_alice = alice.get("/api/auth/me").json()
        assert me_alice["nickname"] == "爱丽丝"
        assert me_alice["is_admin"] is False
        created = alice.post("/api/tasks", json=_sample_task("爱丽丝的监控"))
        assert created.status_code == 201
        alice_task_id = created.json()["id"]

        # Bob 登录：不能看或操作 Alice 的任务，也不能进管理后台
        _oauth_login_client(bob, "code_bob")
        assert bob.get("/api/tasks").json()["total"] == 0
        assert bob.get(f"/api/tasks/{alice_task_id}").status_code == 404
        assert bob.delete(f"/api/tasks/{alice_task_id}").status_code == 404
        name_path = f"/api/tasks/{alice_task_id}/name"
        assert anon.patch(name_path, json={"name": "其他名称"}).status_code == 401
        assert bob.patch(name_path, json={"name": "其他名称"}).status_code == 404
        assert alice.get(f"/api/tasks/{alice_task_id}").json()["name"] == "爱丽丝的监控"
        assert alice.patch(name_path, json={"name": "新名称"}).json()["name"] == "新名称"
        assert bob.get("/api/admin/users").status_code == 403

        assert bob.get(f"/api/tasks/{alice_task_id}/metrics").status_code == 404
        own_run = alice.post(f"/api/tasks/{alice_task_id}/run").json()
        public_path = f"/api/public/tasks/{alice_task_id}"
        task_path = f"/api/tasks/{alice_task_id}"
        visibility = task_path + "/visibility"
        assert anon.get(public_path).status_code == 404
        assert anon.get(public_path + "/metrics").status_code == 404
        assert anon.patch(visibility, json={"is_public": True}).status_code == 401
        assert bob.patch(visibility, json={"is_public": True}).status_code == 404
        assert alice.patch(visibility, json={"is_public": "false"}).status_code == 422
        assert alice.patch(visibility, json={"is_public": True}).json()["is_public"]
        assert alice.patch(task_path, json={"enabled": False}).json()["is_public"]
        listing = anon.get("/api/public/tasks").json()
        assert listing["total"] == 1 and listing["items"][0]["id"] == alice_task_id
        response = anon.get(public_path)
        assert response.headers["cache-control"] == "no-store"
        assert set(response.json()) == {
            "id",
            "name",
            "task_type",
            "enabled",
            "running",
            "last_run_at",
            "last_outcome",
            "metrics",
            "runs",
        }
        assert set(response.json()["runs"][0]) == {
            "outcome",
            "started_at",
            "latency_ms",
            "status_code",
        }
        assert not any(
            word in response.text for word in ["example.com", "secret", "request", "owner_id"]
        )
        assert anon.get(public_path + "/metrics").json() == []
        assert bob.get("/api/tasks?include_activity=true").json()["activity"] == {}
        assert bob.get(task_path).status_code == 404
        assert bob.put(task_path, json=_sample_task()).status_code == 404
        assert bob.post(task_path + "/run").status_code == 404
        assert bob.patch(task_path, json={"enabled": True}).status_code == 404
        assert bob.patch(visibility, json={"is_public": False}).status_code == 404
        assert anon.get("/api/runs/" + own_run["id"]).status_code == 401
        assert alice.patch(visibility, json={"is_public": False}).status_code == 200
        assert (
            anon.get(public_path).status_code == 404
            and anon.get(public_path + "/metrics").status_code == 404
        )
        assert anon.get("/api/public/tasks").json()["total"] == 0
        alice.patch(task_path, json={"enabled": True}).raise_for_status()
        body = {"ids": [own_run["id"]], "confirmed": True}
        assert anon.post("/api/runs/delete", json=body).status_code == 401
        assert bob.post("/api/runs/delete", json=body).json() == {"deleted": 0}
        assert alice.get("/api/runs/" + own_run["id"]).status_code == 200
        assert alice.post("/api/runs/delete", json=body).json() == {"deleted": 1}
        assert anon.get("/api/debug/saved/history").status_code == 401
        payload = {
            "request": {
                "url": "https://example.org/data?id=1&id=2&access_token=private",
                "headers": {"Authorization": "private", "Accept": "application/json"},
                "cookies": {"sid": "private"},
                "raw_body": '{"user":{"password":"private"}}',
            },
            "libraries": ["requests", "httpx"],
        }
        assert alice.post("/api/debug/run", json=payload).status_code == 200
        payload["libraries"].reverse()
        assert alice.post("/api/debug/run", json=payload).status_code == 200
        history = "/api/debug/saved/history"
        items = alice.get(history).json()
        assert len(items) == 1 and items[0]["redacted"]
        assert "private" not in str(items)
        assert items[0]["request"]["url"] == "https://example.org/data?id=1&id=2"
        assert items[0]["request"]["headers"] == {"Accept": "application/json"}
        assert alice.get("/api/debug/templates/" + items[0]["id"]).status_code == 404
        assert bob.get(history).json() == []
        assert bob.delete(history + "/" + items[0]["id"]).status_code == 404
        payload["request"]["url"] = "https://example.org/data?id=2"
        alice.post("/api/debug/run", json=payload)
        assert len(alice.get(history).json()) == 2
        assert alice.delete(history + "/" + items[0]["id"]).status_code == 204
        assert len(alice.get(history).json()) == 1
        template = {
            "name": "公开统计",
            "label": "账号编号",
            "endpoint": "https://example.org/stat",
            "parameter": "vmid",
            "rules": [
                {
                    "kind": "jsonpath",
                    "name": "粉丝",
                    "expression": "$.data.follower",
                    "value_type": "integer",
                }
            ],
        }
        path = "/api/debug/templates"
        for invalid in (
            {"cookies": {"sid": "private"}},
            {"endpoint": "https://example.org/?id=1"},
            {"parameter": "api_key"},
            {"endpoint": "https://name:private@example.org"},
        ):
            assert alice.post(path, json={**template, **invalid}).status_code == 422
        item = alice.post(path, json=template)
        assert item.status_code == 201, item.text
        link = path + "/" + item.json()["id"]
        assert anon.get(link).status_code == 401
        assert bob.get(link).json()["rules"][0]["value_type"] == "integer"
        assert not bob.get("/api/debug/saved/templates").json()
        owned = "/api/debug/saved/templates/" + item.json()["id"]
        assert bob.delete(owned).status_code == 404
        assert alice.delete(owned).status_code == 204
        assert bob.get(link).status_code == 404

        # Admin 登录：可查看全局统计、所有用户、其他用户任务与管理状态
        _oauth_login_client(admin, "code_admin")
        assert admin.get("/api/auth/me").json()["is_admin"] is True
        overview = admin.get("/api/admin/overview")
        assert overview.status_code == 200
        assert overview.json()["total_users"] == 3
        assert overview.json()["stats"]["tasks"] == 1

        users_page = admin.get("/api/admin/users").json()
        assert users_page["total"] == 3
        alice_row = next(item for item in users_page["items"] if item["user"]["sub"] == "2")
        assert alice_row["task_count"] == 1
        alice_uid = alice_row["user"]["id"]

        admin_tasks = admin.get("/api/admin/tasks", params={"owner_id": alice_uid}).json()
        assert admin_tasks["total"] == 1
        assert admin_tasks["items"][0]["proxy"]["params"]["password"] == REDACTED_SECRET

        # 管理员禁用 Bob 后，Bob 再次访问被 403 拦截；管理员不能禁用自己
        bob_uid = next(
            item["user"]["id"] for item in users_page["items"] if item["user"]["sub"] == "3"
        )
        admin_uid = next(
            item["user"]["id"] for item in users_page["items"] if item["user"]["sub"] == "1"
        )
        assert (
            admin.patch(f"/api/admin/users/{admin_uid}", json={"disabled": True}).status_code == 400
        )
        assert (
            admin.patch(f"/api/admin/users/{bob_uid}", json={"disabled": True}).status_code == 200
        )
        assert bob.get("/api/tasks").status_code == 403


def test_sdt_session_sso_cookie_auto_login() -> None:
    """复用 .stardreamfly.com 根域 sdt_session Cookie 时无需再次走 OAuth 跳转。"""
    repo = MemoryRepository()
    settings = Settings(
        repository_backend="memory",
        scheduler_enabled=False,
        auth_enabled=True,
        oauth_issuer="https://api.stardreamfly.com",
        oauth_client_id="sd_app_test",
        admin_subs="12",
    )
    app = create_app(settings, repo=repo, fetcher=_FakeFetcher())
    app.state.oauth_transport = httpx.MockTransport(
        lambda req: (
            httpx.Response(
                200,
                json={
                    "user": {
                        "id": 12,
                        "handle": "cpython666_bbsSb",
                        "nickname": "芭芭雅鲁",
                        "avatar_url": "https://oss.stardreamfly.com/avatar.png",
                        "role": "admin",
                        "vip_tier": "pro_vip",
                    }
                },
            )
            if req.url.path == "/v1/me"
            and "sdt_session=live_root_tok" in req.headers.get("cookie", "")
            else httpx.Response(401)
        )
    )
    with TestClient(app) as client:
        client.cookies.set("sdt_session", "live_root_tok")
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        data = me.json()
        assert data["sub"] == "12"
        assert data["nickname"] == "芭芭雅鲁"
        assert data["is_admin"] is True
        assert data["is_vip"] is True
        assert client.get("/api/admin/overview").status_code == 200
