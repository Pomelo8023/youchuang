"""Web 层安全辅助：管理员会话令牌、IP 限流、登录态与任务归属校验。

不强制全站登录：游客任务保持原有免登录体验，但已登录用户创建的任务
只能由本人（或管理员）操作；管理端接口必须持有服务端签发的管理员令牌。
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from typing import Dict, Tuple

from fastapi import HTTPException, Request

# 通用固定窗口限流器：(scope, identifier) -> (window_start, count)
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[Tuple[str, str], list] = {}

# 媒体短时签名：<img>/<video>/<a download> 标签无法携带 Authorization 头，
# 由需要登录态的 JSON 接口（任务列表/详情/画廊）下发 ?mt=exp.sig 短时凭据。
# 密钥仅存在于当前进程内存中，重启后旧链接自动失效。
_MEDIA_SIGN_SECRET = secrets.token_bytes(32)
MEDIA_TOKEN_TTL_SECONDS = 12 * 3600


def create_media_token(task_id: str, ttl: int = MEDIA_TOKEN_TTL_SECONDS) -> str:
    """为指定任务生成短时只读媒体凭据（格式 ``<exp>.<sig>``）。"""
    exp = int(time.time()) + max(60, int(ttl))
    sig = hmac.new(
        _MEDIA_SIGN_SECRET,
        f"{task_id}:{exp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    return f"{exp}.{sig}"


def verify_media_token(task_id: str, token: str) -> bool:
    """校验媒体短时凭据的签名与有效期（常量时间比较）。"""
    if not token or "." not in token:
        return False
    try:
        exp_s, sig = token.split(".", 1)
        exp = int(exp_s)
    except (TypeError, ValueError):
        return False
    if exp < int(time.time()):
        return False
    expected = hmac.new(
        _MEDIA_SIGN_SECRET,
        f"{task_id}:{exp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    return secrets.compare_digest(sig, expected)


def with_media_token(url: str, task_id: str) -> str:
    """给媒体 URL 追加短时签名参数 ``mt``（已含查询串时使用 ``&``）。"""
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}mt={create_media_token(task_id)}"


UPLOAD_TOKEN_TTL_SECONDS = 12 * 3600


def create_upload_token(filename: str, ttl: int = UPLOAD_TOKEN_TTL_SECONDS) -> str:
    """为上传目录中的图片生成短时只读访问凭据（防止 /api/uploads 匿名枚举/直链泄漏）。"""
    name = os.path.basename(filename or "")
    exp = int(time.time()) + max(60, int(ttl))
    sig = hmac.new(
        _MEDIA_SIGN_SECRET,
        f"upload:{name}:{exp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    return f"{exp}.{sig}"


def verify_upload_token(filename: str, token: str) -> bool:
    if not token or "." not in token:
        return False
    try:
        exp_s, sig = token.split(".", 1)
        exp = int(exp_s)
    except (TypeError, ValueError):
        return False
    if exp < int(time.time()):
        return False
    name = os.path.basename(filename or "")
    expected = hmac.new(
        _MEDIA_SIGN_SECRET,
        f"upload:{name}:{exp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    return secrets.compare_digest(sig, expected)


def with_upload_token(url: str, filename: str) -> str:
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}st={create_upload_token(filename)}"


def ensure_task_media_access(state, request: Request) -> None:
    """媒体文件访问校验。

    游客任务（user_id 为空）沿用不可猜测 task_id 直接访问；
    已绑定用户的任务要求：登录态 Bearer 头、管理员令牌，或任务列表/详情接口
    下发的短时 ``mt`` 查询参数（供 <img>/<video>/<a download> 等无法自定义请求头的场景）。
    """
    owner = getattr(state, "user_id", "") or ""
    if not owner:
        return
    if is_admin_request(request):
        return
    username = get_request_username(request)
    if username and username == owner:
        return
    mt = (request.query_params.get("mt") or "").strip()
    task_id = getattr(state, "task_id", "") or ""
    if mt and task_id and verify_media_token(task_id, mt):
        return
    if username:
        raise HTTPException(status_code=403, detail="无权访问其他用户的媒体文件")
    raise HTTPException(status_code=401, detail="请先登录后再访问该媒体文件")


def client_ip(request: Request) -> str:
    """获取客户端真实 IP；仅当直连方为本机反代时采信 XFF，且取最右一跳防伪造。"""
    import ipaddress
    peer = request.client.host if request.client else ""
    if peer in ("127.0.0.1", "::1", "localhost"):
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            # Nginx proxy_add_x_forwarded_for 会把真实 remote_addr 追加在最右侧；
            # 客户端自带的伪造 XFF 位于左侧，取最右一跳可避免绕过 IP 限流。
            last = xff.split(",")[-1].strip()
            try:
                ipaddress.ip_address(last)
                return last
            except ValueError:
                pass
    return peer or "unknown"


def check_rate_limit(scope: str, identifier: str, max_calls: int, window_seconds: float) -> bool:
    """固定窗口限流，未超限返回 True，超限返回 False。同时清理过期桶避免内存膨胀。"""
    now = time.time()
    key = (scope, identifier)
    with _RATE_LOCK:
        if len(_RATE_BUCKETS) > 20000:
            expired = [k for k, v in _RATE_BUCKETS.items() if now - v[0] >= window_seconds * 2]
            for k in expired:
                _RATE_BUCKETS.pop(k, None)
        entry = _RATE_BUCKETS.get(key)
        if not entry or now - entry[0] >= window_seconds:
            _RATE_BUCKETS[key] = [now, 1]
            return True
        if entry[1] >= max_calls:
            return False
        entry[1] += 1
        return True


def require_rate_limit(scope: str, identifier: str, max_calls: int, window_seconds: float, detail: str = "请求过于频繁，请稍后再试"):
    if not check_rate_limit(scope, identifier, max_calls, window_seconds):
        raise HTTPException(status_code=429, detail=detail)


# ── 管理员会话令牌（内存态，2 小时过期）────────────────────────────
_ADMIN_LOCK = threading.Lock()
_ADMIN_TOKENS: Dict[str, float] = {}
ADMIN_TOKEN_TTL = 2 * 3600


def _extract_admin_candidate(request: Request) -> str:
    tok = (request.headers.get("x-admin-token") or "").strip()
    if tok:
        return tok
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        candidate = auth[7:].strip()
        with _ADMIN_LOCK:
            if candidate in _ADMIN_TOKENS:
                return candidate
    return ""


def is_admin_request(request: Request) -> bool:
    tok = _extract_admin_candidate(request)
    if not tok:
        return False
    now = time.time()
    with _ADMIN_LOCK:
        expires_at = _ADMIN_TOKENS.get(tok)
        if not expires_at:
            return False
        if expires_at <= now:
            _ADMIN_TOKENS.pop(tok, None)
            return False
        return True


def require_admin(request: Request) -> None:
    if not is_admin_request(request):
        raise HTTPException(status_code=401, detail="管理员登录已过期，请重新验证密码")


def issue_admin_token(password: str, request: Request) -> dict:
    from web.prompts.object_features import verify_admin

    require_rate_limit("admin_login", client_ip(request), 10, 300, "密码错误次数过多，请 5 分钟后再试")
    if not verify_admin(password or ""):
        raise HTTPException(status_code=401, detail="密码错误")
    token = secrets.token_urlsafe(32)
    now = time.time()
    with _ADMIN_LOCK:
        for k in [k for k, v in _ADMIN_TOKENS.items() if v <= now]:
            _ADMIN_TOKENS.pop(k, None)
        _ADMIN_TOKENS[token] = now + ADMIN_TOKEN_TTL
    return {"ok": True, "token": token, "expires_in": ADMIN_TOKEN_TTL}


def is_local_client(request: Request) -> bool:
    """仅直接来自本机回环且未经反向代理转发的请求视为本机请求。

    经 Nginx/宝塔反代时外部请求的 peer 也可能是 127.0.0.1，只要携带
    X-Forwarded-For / X-Real-IP / Forwarded 头就不放行“本机免鉴权”。
    """
    if any(request.headers.get(h) for h in ("x-forwarded-for", "x-real-ip", "forwarded")):
        return False
    peer = request.client.host if request.client else ""
    return peer in ("127.0.0.1", "::1", "localhost", "testclient")


def get_local_api_token() -> str:
    """移动端每次启动生成的随机本机接口令牌；桌面版未设置时为空，不做限制。"""
    return (os.environ.get("YOUCHUANG_API_TOKEN") or "").strip()


def is_valid_local_api_token(candidate: str) -> bool:
    expected = get_local_api_token()
    if not expected:
        return True
    candidate = (candidate or "").strip()
    return bool(candidate) and secrets.compare_digest(candidate, expected)


def require_local_or_admin(request: Request) -> None:
    if not is_valid_local_api_token(request.headers.get("x-yc-token", "") or request.query_params.get("yc_token", "")):
        raise HTTPException(status_code=401, detail="本机接口访问令牌缺失或无效")
    if not (is_local_client(request) or is_admin_request(request)):
        raise HTTPException(status_code=401, detail="管理员权限不足，请先验证管理员密码")


def global_key_lockdown_enabled(request: Request | None = None) -> bool:
    """公网/局域网高安全模式：开启后，消耗全局 Key 的接口仅允许本机或管理员调用。

    默认策略（未显式设置 YOUCHUANG_GLOBAL_KEY_LOCKDOWN 时）：
    - 本机回环请求放行；
    - 任何非本机请求（含经 Nginx/宝塔反代的请求）默认锁定，防止局域网或公网蹭用 Owner 的全局 Key。
    如确实需要家庭/团队共享全局 Key，可显式设置 YOUCHUANG_GLOBAL_KEY_LOCKDOWN=0 关闭锁定。
    """
    raw = (os.environ.get("YOUCHUANG_GLOBAL_KEY_LOCKDOWN") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "off", "no"):
        return False
    if request is None:
        host = (os.environ.get("HOST") or "127.0.0.1").strip().lower()
        return host not in ("127.0.0.1", "localhost", "::1")
    return not is_local_client(request)


def require_global_key_access(request: Request) -> None:
    """消耗全局 API Key 的接口默认只允许本机/管理员调用，可用环境变量显式放开。"""
    if global_key_lockdown_enabled(request):
        require_local_or_admin(request)


def quota_bucket_key(request: Request) -> str:
    """服务端可信的每日额度桶键。

    远程请求不再信任客户端自报的 x-device-id（可任意伪造绕过额度）：
    已登录用户按用户名计桶，匿名用户按真实 IP 计桶。
    """
    username = get_request_username(request)
    if username:
        return f"user:{username}"
    ip = client_ip(request) or "unknown"
    return f"ip:{ip}"


def usage_bucket_key(request: Request, device_id: str = "") -> str:
    """额度接口使用的桶键：本机保留 device_id 兼容，远程一律用服务端可信桶。"""
    dev = (device_id or "").strip()[:128]
    if is_local_client(request) and dev:
        return dev
    return quota_bucket_key(request)


def get_request_username(request: Request) -> str:
    """解析 Authorization Bearer 中的登录用户名；未登录/过期返回空字符串。"""
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return ""
    token = auth[7:].strip()
    if not token:
        return ""
    from web.routes.user_routes import resolve_token
    return resolve_token(token)


def ensure_task_access(state, request: Request) -> None:
    """校验任务归属：任务绑定了 user_id 时，要求本人登录态或管理员令牌。

    user_id 为空的游客任务沿用原有不可猜测 task_id 直接访问方式。
    """
    owner = getattr(state, "user_id", "") or ""
    if not owner:
        return
    if is_admin_request(request):
        return
    username = get_request_username(request)
    if not username:
        raise HTTPException(status_code=401, detail="请先登录后再操作该任务")
    if username != owner:
        raise HTTPException(status_code=403, detail="无权访问其他用户的任务")


def enforce_task_creation_policy(request: Request) -> None:
    """服务端任务创建防刷与每日额度校验。

    - 本机直连请求：不扣每日额度、不计入任务创建 IP 限流（不影响本机使用与测试）。
    - 远程请求：按客户端真实 IP 限制每小时最多 60 次创建，并按服务端可信桶（登录用户名或真实 IP）
      原子扣减每日额度，不再信任客户端可伪造的 x-device-id。
    """
    if is_local_client(request):
        return
    require_rate_limit("task_create_ip", client_ip(request), 60, 3600, "创建任务过于频繁，请稍后再试")
    bucket_key = quota_bucket_key(request)
    from core.usage import consume_usage
    result = consume_usage(bucket_key)
    allowed = result.get("allowed", False) if isinstance(result, dict) else bool(result)
    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="今日免费额度已用完（每天 7 次），可在「我的 → API 配置」添加个人 Key 解锁，或明天再试",
        )


def enforce_task_budget(request: Request, state) -> None:
    """按模型参考价估算任务成本并执行单任务/每日预算上限（环境变量可选开启）。

    - YOUCHUANG_TASK_BUDGET_CNY：单任务估算成本上限（元），0/未设置=不限制；
    - YOUCHUANG_DAILY_BUDGET_CNY：每个额度桶每日累计估算成本上限（元），0=不限制。
    估算价仅是参考价，可通过 YOUCHUANG_MODEL_PRICES JSON 覆盖。
    """
    from core.cost import estimate_task_cost, task_budget_limit, daily_budget_limit
    from core.usage import add_daily_spend
    try:
        est = estimate_task_cost(state)
    except Exception:
        est = None
    try:
        state.estimated_cost = est
    except Exception:
        pass
    if est is None:
        return
    task_limit = task_budget_limit()
    if task_limit > 0 and est > task_limit:
        raise HTTPException(
            status_code=402,
            detail=f"本任务预计花费约 ¥{est:.2f}，超过单任务预算上限 ¥{task_limit:.2f}，已拦截",
        )
    daily_limit = daily_budget_limit()
    if daily_limit > 0 and est > 0:
        device_id = (request.headers.get("x-device-id") or "").strip()[:128]
        bucket = usage_bucket_key(request, device_id)
        res = add_daily_spend(bucket, est, daily_limit)
        if not res.get("allowed"):
            raise HTTPException(
                status_code=402,
                detail=(
                    f"今日 AI 预算已用完（约 ¥{res.get('spent', 0):.2f} / 上限 ¥{daily_limit:.2f}），"
                    "请明天再试或调整 YOUCHUANG_DAILY_BUDGET_CNY"
                ),
            )
