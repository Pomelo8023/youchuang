"""用户注册登录路由。"""

from __future__ import annotations

import logging
import secrets
import threading
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from models.user import (
    MAX_PASSWORD_LEN,
    is_valid_password,
    is_valid_username,
    register_user,
    verify_user,
    get_nickname,
    update_nickname,
)
from web.security import client_ip, require_rate_limit

logger = logging.getLogger(__name__)

router = APIRouter(tags=["user"])

TOKEN_TTL_SECONDS = 30 * 86400
_MAX_TOKENS = 20000

# token -> username / 过期时间戳（重启后失效）
_token_lock = threading.Lock()
_tokens: dict = {}
_token_expiry: dict = {}


def _issue_token(username: str) -> str:
    token = secrets.token_hex(24)
    now = time.time()
    with _token_lock:
        expired = [t for t, exp in _token_expiry.items() if exp <= now]
        for t in expired:
            _tokens.pop(t, None)
            _token_expiry.pop(t, None)
        if len(_tokens) >= _MAX_TOKENS:
            oldest = sorted(_token_expiry.items(), key=lambda kv: kv[1])[: len(_tokens) // 2]
            for t, _ in oldest:
                _tokens.pop(t, None)
                _token_expiry.pop(t, None)
        _tokens[token] = username
        _token_expiry[token] = now + TOKEN_TTL_SECONDS
    return token


def resolve_token(token: str) -> str:
    """根据 token 解析用户名；过期或不存在返回空字符串。"""
    token = (token or "").strip()
    if not token:
        return ""
    with _token_lock:
        username = _tokens.get(token)
        if not username:
            return ""
        exp = _token_expiry.get(token)
        if exp is not None and exp <= time.time():
            _tokens.pop(token, None)
            _token_expiry.pop(token, None)
            return ""
        return username


def _user_from_request(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return resolve_token(auth[7:])
    return ""


class AuthBody(BaseModel):
    username: str = ""
    password: str = ""
    nickname: str = ""


@router.post("/api/user/register")
async def user_register(request: Request, body: AuthBody | None = None):
    """用户注册。"""
    require_rate_limit("user_register", client_ip(request), 10, 3600, "注册过于频繁，请稍后再试")
    body = body or AuthBody()
    username = (body.username or "").strip()
    password = body.password or ""
    if not is_valid_username(username):
        raise HTTPException(status_code=422, detail="用户名需为 2-32 位字母、数字、中文、下划线或短横线")
    if not is_valid_password(password):
        raise HTTPException(status_code=422, detail=f"密码长度需为 8-{MAX_PASSWORD_LEN} 位")
    ok = register_user(username, password)
    if not ok:
        raise HTTPException(status_code=409, detail="用户名已存在或不符合要求")
    nickname_input = (body.nickname or "").strip()
    if nickname_input:
        update_nickname(username, nickname_input)
    token = _issue_token(username)
    nickname = get_nickname(username)
    return {"ok": True, "token": token, "username": username, "nickname": nickname}


@router.post("/api/user/login")
async def user_login(request: Request, body: AuthBody | None = None):
    """用户登录。"""
    require_rate_limit("user_login", client_ip(request), 15, 300, "登录尝试过于频繁，请 5 分钟后再试")
    body = body or AuthBody()
    username = (body.username or "").strip()
    password = body.password or ""
    if not username or not password:
        raise HTTPException(status_code=422, detail="请输入用户名和密码")
    if not verify_user(username, password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = _issue_token(username)
    nickname = get_nickname(username)
    return {"ok": True, "token": token, "username": username, "nickname": nickname}


@router.get("/api/user/me")
async def user_me(request: Request):
    """获取当前登录用户。"""
    username = _user_from_request(request)
    if username:
        return {"ok": True, "username": username, "nickname": get_nickname(username)}
    return {"ok": True, "username": None, "nickname": None}


@router.post("/api/user/update-nickname")
async def user_update_nickname(request: Request):
    """修改昵称。"""
    username = _user_from_request(request)
    if not username:
        raise HTTPException(status_code=401, detail="请先登录")
    data = await request.json()
    nickname = str(data.get("nickname", "")).strip()
    if not nickname:
        raise HTTPException(status_code=422, detail="昵称不能为空")
    if not update_nickname(username, nickname):
        raise HTTPException(status_code=400, detail="修改昵称失败")
    return {"ok": True, "nickname": get_nickname(username)}


@router.post("/api/user/logout")
async def user_logout(request: Request):
    """退出登录（删除服务端会话 token）。"""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        with _token_lock:
            _tokens.pop(token, None)
            _token_expiry.pop(token, None)
    return {"ok": True}
