"""星梦启航 OAuth 2.0 登录、回调、登出与会话查询路由。"""

from __future__ import annotations

import secrets
import time
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse

from starwatch_core.errors import StarWatchError, UnauthorizedError
from starwatch_core.schemas import AuthConfig, User
from starwatch_scheduler.auth import (
    OAUTH_TX_COOKIE,
    OAUTH_TX_TTL_SECONDS,
    SESSION_COOKIE,
    build_user_from_userinfo,
    exchange_code_and_fetch_userinfo,
    generate_pkce_pair,
    get_optional_user,
    is_https_request,
    sign_token,
    verify_token,
)
from starwatch_scheduler.config import Settings
from starwatch_scheduler.repository import TaskRepository

router = APIRouter(prefix="/auth", tags=["auth"])


def _safe_next_path(raw: str | None) -> str:
    """只允许站内相对路径跳转，防止开放重定向。"""
    if not raw or not raw.startswith("/") or raw.startswith("//"):
        return "/"
    return raw


@router.get("/config", response_model=AuthConfig)
async def auth_config(request: Request) -> AuthConfig:
    """前端初始化时读取认证开关与登录入口。"""
    settings: Settings = request.app.state.settings
    return AuthConfig(
        auth_enabled=settings.auth_enabled,
        oauth_configured=bool(settings.oauth_client_id.strip()),
        edition=settings.edition,
    )


@router.get("/login")
async def oauth_login(
    request: Request,
    next_path: str | None = Query(default=None, alias="next"),
) -> RedirectResponse:
    """生成 state 与 PKCE S256 参数，302 跳转星梦启航授权页。"""
    settings: Settings = request.app.state.settings
    if not settings.oauth_client_id.strip():
        raise StarWatchError(
            "oauth_not_configured",
            "尚未配置 OAUTH_CLIENT_ID，无法发起星梦账号登录",
            status_code=503,
        )
    state = secrets.token_urlsafe(24)
    verifier, challenge = generate_pkce_pair()
    issuer = settings.oauth_issuer.rstrip("/")
    query = urlencode(
        {
            "response_type": "code",
            "client_id": settings.oauth_client_id,
            "redirect_uri": settings.oauth_redirect_uri,
            "scope": settings.oauth_scopes,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    tx_token = sign_token(
        {
            "state": state,
            "verifier": verifier,
            "next": _safe_next_path(next_path),
            "exp": int(time.time()) + OAUTH_TX_TTL_SECONDS,
        },
        request.app.state.session_secret,
    )
    response = RedirectResponse(url=f"{issuer}/oauth2/authorize?{query}", status_code=302)
    response.set_cookie(
        OAUTH_TX_COOKIE,
        tx_token,
        max_age=OAUTH_TX_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https_request(request),
        path="/",
    )
    return response


@router.get("/callback")
async def oauth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """校验 state，换取星梦令牌并写入本地签名会话 Cookie。"""
    if error:
        raise StarWatchError("oauth_denied", f"星梦授权未完成：{error}", status_code=400)
    if not code or not state:
        raise StarWatchError("oauth_missing_params", "缺少授权码或 state 参数", status_code=400)
    tx_raw = request.cookies.get(OAUTH_TX_COOKIE)
    secret: str = request.app.state.session_secret
    tx = verify_token(tx_raw, secret) if tx_raw else None
    if tx is None or tx.get("state") != state:
        raise StarWatchError("oauth_invalid_state", "登录状态已失效或校验失败", status_code=400)
    verifier = str(tx.get("verifier") or "")
    next_path = _safe_next_path(str(tx.get("next") or "/"))
    settings: Settings = request.app.state.settings
    transport = getattr(request.app.state, "oauth_transport", None)
    _access_token, userinfo = await exchange_code_and_fetch_userinfo(
        code=code,
        code_verifier=verifier,
        settings=settings,
        transport=transport,
    )
    candidate = build_user_from_userinfo(userinfo, settings)
    repo: TaskRepository = request.app.state.repo
    user = await repo.upsert_user(candidate)
    if user.disabled:
        raise StarWatchError("account_disabled", "该账号已被管理员禁用", status_code=403)
    session_token = sign_token(
        {"uid": user.id, "exp": int(time.time()) + settings.session_ttl_seconds},
        secret,
    )
    response = RedirectResponse(url=next_path, status_code=302)
    response.delete_cookie(OAUTH_TX_COOKIE, path="/")
    response.set_cookie(
        SESSION_COOKIE,
        session_token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=is_https_request(request),
        path="/",
    )
    return response


@router.get("/me", response_model=User)
async def auth_me(request: Request) -> User:
    """返回当前登录用户信息；未登录返回 401。"""
    user = await get_optional_user(request)
    if user is None:
        raise UnauthorizedError("当前未登录")
    return user


@router.post("/logout")
async def auth_logout() -> JSONResponse:
    """清除本地会话 Cookie。"""
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(OAUTH_TX_COOKIE, path="/")
    return response
