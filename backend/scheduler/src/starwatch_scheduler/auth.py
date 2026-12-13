"""星梦启航 OAuth 2.0 (PKCE S256) 会话签名、用户鉴权与依赖注入。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Any

import httpx
from fastapi import Request

from starwatch_core.cron import utcnow
from starwatch_core.errors import ForbiddenError, StarWatchError, UnauthorizedError
from starwatch_core.schemas import User
from starwatch_scheduler.config import Settings
from starwatch_scheduler.repository import TaskRepository

logger = logging.getLogger(__name__)

SESSION_COOKIE = "sw_session"
SDT_SSO_COOKIE = "sdt_session"
OAUTH_TX_COOKIE = "sw_oauth_tx"
OAUTH_TX_TTL_SECONDS = 600
_OAUTH_HTTP_TIMEOUT = 15.0
_SSO_CACHE_TTL_SECONDS = 60.0
_sso_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def generate_pkce_pair() -> tuple[str, str]:
    """生成 PKCE S256 的 (code_verifier, code_challenge)。"""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def sign_token(payload: dict[str, Any], secret: str) -> str:
    """用 HMAC-SHA256 签发紧凑 JSON 令牌。"""
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=").decode("ascii")
    return f"{body}.{sig_b64}"


def verify_token(token: str, secret: str) -> dict[str, Any] | None:
    """校验签名与有效期。无效或过期返回 None。"""
    parts = token.split(".")
    if len(parts) != 2:
        return None
    body, sig_b64 = parts
    expected = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    expected_b64 = base64.urlsafe_b64encode(expected).rstrip(b"=").decode("ascii")
    if not hmac.compare_digest(sig_b64, expected_b64):
        return None
    try:
        padded = body + "=" * (-len(body) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except ValueError, UnicodeDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    exp = data.get("exp")
    if not isinstance(exp, (int, float)) or exp < time.time():
        return None
    return data


def is_https_request(request: Request) -> bool:
    """判断请求是否经由 HTTPS（兼容反向代理 X-Forwarded-Proto）。"""
    forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    if forwarded:
        return forwarded == "https"
    return request.url.scheme == "https"


def make_user_id(issuer: str, sub: str) -> str:
    """以 issuer + sub 构造全局唯一用户主键。"""
    return f"{issuer.rstrip('/')}|{sub}"


def build_user_from_userinfo(
    userinfo: dict[str, Any],
    settings: Settings,
) -> User:
    """把星梦 OAuth /oauth2/userinfo 或 SSO /v1/me 响应转换为本地 User 模型。"""
    sub = str(userinfo.get("sub") or userinfo.get("uid") or userinfo.get("id") or "").strip()
    if not sub:
        raise StarWatchError("oauth_invalid_userinfo", "星梦账号信息缺少 sub", status_code=502)
    issuer = settings.oauth_issuer.rstrip("/")
    uid_raw = userinfo.get("uid") if userinfo.get("uid") is not None else userinfo.get("id")
    uid = int(uid_raw) if isinstance(uid_raw, int) else None
    upstream_role = str(userinfo.get("role") or "").strip().lower()
    is_admin = sub in settings.admin_sub_set or (
        settings.oauth_trust_upstream_admin_role and upstream_role == "admin"
    )
    vip_tier = str(userinfo.get("vip_tier") or "none")
    is_vip = bool(userinfo.get("is_vip", False)) or vip_tier not in {"", "none"}
    email_verified = bool(
        userinfo.get("email_verified", False) or userinfo.get("email_verified_at")
    )
    now = utcnow()
    return User(
        id=make_user_id(issuer, sub),
        issuer=issuer,
        sub=sub,
        uid=uid,
        handle=str(userinfo.get("handle") or ""),
        nickname=str(userinfo.get("nickname") or userinfo.get("handle") or f"用户 {sub}"),
        avatar_url=str(userinfo["avatar_url"]) if userinfo.get("avatar_url") else None,
        email=str(userinfo["email"]) if userinfo.get("email") else None,
        email_verified=email_verified,
        vip_tier=vip_tier,
        is_vip=is_vip,
        is_admin=is_admin,
        disabled=False,
        created_at=now,
        last_login_at=now,
    )


async def exchange_code_and_fetch_userinfo(
    *,
    code: str,
    code_verifier: str,
    settings: Settings,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, dict[str, Any]]:
    """用授权码换取 access_token 并拉取 userinfo。"""
    issuer = settings.oauth_issuer.rstrip("/")
    token_data: dict[str, str] = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.oauth_redirect_uri,
        "client_id": settings.oauth_client_id,
        "code_verifier": code_verifier,
    }
    if settings.oauth_client_secret:
        token_data["client_secret"] = settings.oauth_client_secret
    kwargs: dict[str, Any] = {"timeout": _OAUTH_HTTP_TIMEOUT, "trust_env": False}
    if transport is not None:
        kwargs["transport"] = transport
    try:
        async with httpx.AsyncClient(**kwargs) as client:
            tok_resp = await client.post(f"{issuer}/oauth2/token", data=token_data)
            if tok_resp.status_code >= 400:
                logger.warning("OAuth token 换取失败 status=%s", tok_resp.status_code)
                raise StarWatchError(
                    "oauth_token_failed",
                    f"星梦授权码换取令牌失败（HTTP {tok_resp.status_code}）",
                    status_code=502,
                )
            tok_json = tok_resp.json()
            access_token = str(tok_json.get("access_token") or "")
            if not access_token:
                raise StarWatchError(
                    "oauth_token_failed", "星梦令牌响应缺少 access_token", status_code=502
                )
            info_resp = await client.get(
                f"{issuer}/oauth2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code >= 400:
                logger.warning("OAuth userinfo 拉取失败 status=%s", info_resp.status_code)
                raise StarWatchError(
                    "oauth_userinfo_failed",
                    f"获取星梦用户信息失败（HTTP {info_resp.status_code}）",
                    status_code=502,
                )
            userinfo = info_resp.json()
            if not isinstance(userinfo, dict):
                raise StarWatchError(
                    "oauth_userinfo_failed", "星梦用户信息格式不正确", status_code=502
                )
            return access_token, userinfo
    except httpx.HTTPError as exc:
        logger.warning("OAuth 上游请求异常: %s", exc)
        raise StarWatchError(
            "oauth_upstream_error", "无法连接星梦认证服务，请稍后重试", status_code=502
        ) from exc


async def _resolve_sdt_sso_user(request: Request, sdt_token: str) -> User | None:
    """复用 *.stardreamfly.com 根域 sdt_session Cookie 实现全站单点免登。"""
    settings: Settings = request.app.state.settings
    issuer = settings.oauth_issuer.rstrip("/")
    if not issuer:
        return None
    cache_key = hashlib.sha256(sdt_token.encode("utf-8")).hexdigest()
    now_ts = time.time()
    cached = _sso_cache.get(cache_key)
    userinfo: dict[str, Any] | None = None
    if cached is not None and cached[0] > now_ts:
        userinfo = cached[1]
    else:
        transport = getattr(request.app.state, "oauth_transport", None)
        kwargs: dict[str, Any] = {"timeout": 8.0, "trust_env": False}
        if transport is not None:
            kwargs["transport"] = transport
        try:
            async with httpx.AsyncClient(**kwargs) as client:
                resp = await client.get(
                    f"{issuer}/v1/me",
                    cookies={SDT_SSO_COOKIE: sdt_token},
                )
            if resp.status_code != 200:
                _sso_cache.pop(cache_key, None)
                return None
            payload = resp.json()
            raw_user = payload.get("user") if isinstance(payload, dict) else None
            if not isinstance(raw_user, dict):
                return None
            userinfo = raw_user
            if len(_sso_cache) > 512:
                _sso_cache.clear()
            _sso_cache[cache_key] = (now_ts + _SSO_CACHE_TTL_SECONDS, userinfo)
        except httpx.HTTPError, ValueError:
            return None
    candidate = build_user_from_userinfo(userinfo, settings)
    repo: TaskRepository = request.app.state.repo
    user = await repo.upsert_user(candidate)
    if user.disabled:
        raise ForbiddenError("该账号已被管理员禁用")
    return user


async def get_optional_user(request: Request) -> User | None:
    """优先解析 .stardreamfly.com 统一 SSO 会话，其次回退本地 OAuth 会话 Cookie。"""
    sdt_token = request.cookies.get(SDT_SSO_COOKIE)
    if sdt_token:
        sso_user = await _resolve_sdt_sso_user(request, sdt_token)
        if sso_user is not None:
            return sso_user
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    secret: str = request.app.state.session_secret
    payload = verify_token(token, secret)
    if payload is None:
        return None
    user_id = payload.get("uid")
    if not isinstance(user_id, str) or not user_id:
        return None
    repo: TaskRepository = request.app.state.repo
    user = await repo.get_user(user_id)
    if user is None:
        return None
    if user.disabled:
        raise ForbiddenError("该账号已被管理员禁用")
    return user


async def require_user(request: Request) -> User | None:
    """认证开启时要求已登录用户；认证关闭时返回 None 兼容单机免登模式。"""
    settings: Settings = request.app.state.settings
    user = await get_optional_user(request)
    if not settings.auth_enabled:
        return user
    if user is None:
        raise UnauthorizedError("请先使用星梦启航账号登录")
    return user


async def require_admin(request: Request) -> User:
    """管理后台强制要求已登录且具备管理员权限。"""
    user = await get_optional_user(request)
    if user is None:
        raise UnauthorizedError("请先使用管理员账号登录")
    if not user.is_admin:
        raise ForbiddenError("需要管理员权限")
    return user


def owner_scope(request: Request, user: User | None) -> str | None:
    """返回当前请求的数据隔离 owner_id；免登模式返回 None。"""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled or user is None:
        return None
    return user.id
