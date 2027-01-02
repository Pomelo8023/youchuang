"""
柚创视频生成器 — FastAPI 服务层（模块化 + 安全加固版）。
"""

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager

from core import pydantic_compat  # noqa: F401
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from core.audio.voices import load_voice_catalog
from core.config import ConfigCorruptError
from web import app_state
from web.app_state import init_runtime_state
from web.routes import (
    ws_routes,
    advanced_media_routes,
    chat_routes,
    comment_routes,
    config_routes,
    creative_oneclick_routes,
    health_routes,
    image_routes,
    task_creation_routes,
    task_routes,
    tts_routes,
    utility_routes,
    preset_routes,
    gallery_routes,
    video_routes,
    voice_routes,
    workspace_routes,
    user_routes,
    usage_routes,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# ============================================================
# 安全中间件：安全响应头
# ============================================================
class SecureHeadersMiddleware(BaseHTTPMiddleware):
    """添加安全响应头，防止XSS、点击劫持、MIME类型嗅探等攻击"""
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # 防止MIME类型嗅探
        response.headers["X-Content-Type-Options"] = "nosniff"
        # 防止点击劫持
        response.headers["X-Frame-Options"] = "DENY"
        # 现代浏览器已废弃旧 XSS Auditor，显式设为 0 避免副作用
        response.headers["X-XSS-Protection"] = "0"
        # Referrer策略
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # 权限策略（禁用不必要的API）
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        # 内容安全策略（CSP）：防止 XSS，允许内联样式（Vue需要）
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https:; "
            "media-src 'self' blob: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' ws: wss: https:; "
            "worker-src 'self' blob:; "
            "frame-ancestors 'none'"
        )
        # 缓存策略：哈希构建产物长缓存；入口 HTML 不缓存，避免宝塔覆盖部署后浏览器仍加载旧包
        if request.url.path.startswith("/static/assets/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        # HSTS：强制 HTTPS（支持宝塔反代透传 X-Forwarded-Proto）
        if request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").lower() == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response


# ============================================================
# 请求大小限制中间件（纯 ASGI 实现，兼容 chunked 流式请求体）
# ============================================================
class _BodyTooLarge(Exception):
    pass


class RequestSizeLimitMiddleware:
    """限制请求体大小，防止 DoS 攻击（同时校验 Content-Length 与实际读取字节数）。"""

    MAX_REQUEST_SIZE = 50 * 1024 * 1024  # 50MB

    def __init__(self, app, max_request_size: int | None = None):
        self.app = app
        if max_request_size is not None:
            self.MAX_REQUEST_SIZE = max_request_size

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("method") not in ("POST", "PUT", "PATCH", "DELETE"):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        raw_len = headers.get(b"content-length", b"").decode("latin-1", errors="ignore").strip()
        if raw_len:
            try:
                declared = int(raw_len)
            except ValueError:
                resp = JSONResponse(status_code=400, content={"detail": "非法的 Content-Length 请求头"})
                await resp(scope, receive, send)
                return
            if declared < 0 or declared > self.MAX_REQUEST_SIZE:
                resp = JSONResponse(status_code=413, content={"detail": "请求体过大，最大支持50MB"})
                await resp(scope, receive, send)
                return

        state = {"received": 0, "overflow": False, "started": False}

        async def limited_receive():
            msg = await receive()
            if msg.get("type") == "http.request":
                body = msg.get("body") or b""
                state["received"] += len(body)
                if state["received"] > self.MAX_REQUEST_SIZE:
                    state["overflow"] = True
                    raise _BodyTooLarge()
            return msg

        async def tracked_send(message):
            if message.get("type") == "http.response.start":
                state["started"] = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if not state["started"]:
                resp = JSONResponse(status_code=413, content={"detail": "请求体过大，最大支持50MB"})
                await resp(scope, receive, send)


class OriginGuardMiddleware(BaseHTTPMiddleware):
    """轻量 CSRF / 跨站写入防护：非安全方法若携带 http(s) Origin，须与本站同源或在允许列表内。

    - 无 Origin 的请求（curl、脚本、本机工具）保持放行；
    - 同源比较精确到 host:port，不再无条件放行任意 localhost 端口；
    - Origin: null（沙盒 iframe / file://）默认拒绝，仅允许未携带跨站 Fetch 元数据的旧版桌面壳，
      确需放行时设置 YOUCHUANG_ALLOW_NULL_ORIGIN=1。
    """

    _DEFAULT_ALLOWED_ORIGINS = {
        "http://127.0.0.1:8765", "http://localhost:8765",
        "http://127.0.0.1:5173", "http://localhost:5173",
        "capacitor://localhost", "ionic://localhost",
        "http://localhost", "https://localhost",
    }

    async def dispatch(self, request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = (request.headers.get("origin") or "").strip()
            if origin == "null":
                allow_null = os.environ.get("YOUCHUANG_ALLOW_NULL_ORIGIN", "") == "1"
                fetch_site = (request.headers.get("sec-fetch-site") or "").lower()
                if not allow_null and fetch_site == "cross-site":
                    return JSONResponse(status_code=403, content={"detail": "跨站写入请求已被拒绝"})
            elif origin:
                from urllib.parse import urlsplit
                parsed = urlsplit(origin)
                if parsed.scheme not in ("http", "https", "capacitor") or not parsed.netloc:
                    return JSONResponse(status_code=403, content={"detail": "跨站写入请求已被拒绝"})
                host_header = (request.headers.get("host") or "").strip().lower()
                allowed_extra = self._DEFAULT_ALLOWED_ORIGINS | {
                    o.strip().lower()
                    for o in os.environ.get("YOUCHUANG_CORS_ORIGINS", "").split(",")
                    if o.strip()
                }
                normalized = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}".rstrip("/")
                if normalized not in allowed_extra and parsed.netloc.lower() != host_header:
                    return JSONResponse(status_code=403, content={"detail": "跨站写入请求已被拒绝"})
        return await call_next(request)



class LocalApiTokenMiddleware(BaseHTTPMiddleware):
    """Android 移动端本机接口令牌校验：阻断同一设备上其他应用访问 127.0.0.1 API。"""

    async def dispatch(self, request: Request, call_next):
        from web.security import get_local_api_token, is_valid_local_api_token
        if not get_local_api_token():
            return await call_next(request)
        path = request.url.path or ""
        if path == "/api/health" or not (path.startswith("/api/") or path.startswith("/ws/")):
            return await call_next(request)
        supplied = request.headers.get("x-yc-token", "") or request.query_params.get("yc_token", "")
        if not is_valid_local_api_token(supplied):
            return JSONResponse(status_code=401, content={"detail": "本机接口访问令牌缺失或无效"})
        return await call_next(request)


# ============================================================
# 全局异常处理
# ============================================================
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器，防止敏感信息泄露"""
    logger.error(f"未捕获异常: {type(exc).__name__}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误，请稍后重试"}
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP异常处理器，统一错误格式"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


async def config_corrupt_exception_handler(request: Request, exc: ConfigCorruptError):
    """配置损坏时返回可理解提示，避免前端只看到通用 500。"""
    logger.error(f"[配置] 阻止覆盖损坏配置: {exc}")
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_runtime_state()

    # 文件日志轮转：logs/youchuang.log，单文件 10MB，保留 5 份，防止日志撑爆磁盘
    try:
        from logging.handlers import RotatingFileHandler
        from core.config import APP_ROOT_DIR
        _log_dir = os.path.join(APP_ROOT_DIR, "logs")
        os.makedirs(_log_dir, exist_ok=True)
        _fh = RotatingFileHandler(
            os.path.join(_log_dir, "youchuang.log"),
            maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8",
        )
        _fh.setLevel(logging.INFO)
        _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        logging.getLogger().addHandler(_fh)
        logger.info("[Startup] 文件日志已启用 -> logs/youchuang.log (10MB x 5)")
    except Exception as _e:
        logger.warning(f"[Startup] 文件日志配置失败: {_e}")
    async def _load_voice_catalog_bg():
        try:
            await load_voice_catalog()
            logger.info("[Startup] Voice catalog loaded")
        except Exception as e:
            logger.warning(f"[Startup] Voice catalog load failed ({e}); will use fallback")

    # 音色库延迟到后台加载，不阻塞开机（首次用到配音时若未加载完会自动 fallback）
    asyncio.create_task(_load_voice_catalog_bg())

    def _safe_int_env(names: tuple, default: int, min_v: int, max_v: int) -> int:
        raw = ""
        for n in names:
            if os.environ.get(n) is not None:
                raw = str(os.environ[n]).strip()
                break
        try:
            v = int(raw) if raw else default
        except ValueError:
            v = default
        return min(max(v, min_v), max_v)

    def _active_exclude_names() -> set:
        # GIL 下复制 dict 快照即可；app_state 中并无 _active_pipelines_lock 属性
        active_map = dict(app_state.active_pipelines)
        names = set(active_map.keys()) | set(getattr(app_state, "_queued_tasks", {}))
        for p in active_map.values():
            for attr in ("working_dir", "task_dir"):
                wd = getattr(p, attr, "") or ""
                if wd:
                    names.add(os.path.basename(str(wd).rstrip("/\\")))
        return names

    # 环境变量：兼容旧 AGNES_ 前缀（向后兼容），优先使用 YOUCHUANG_；最小 1 天防误删当天产物
    sweep_age_days = _safe_int_env(
        ("YOUCHUANG_SWEEP_AGE_DAYS", "AGNES_SWEEP_AGE_DAYS"), 1, 1, 365
    )
    sweep_interval_hours = _safe_int_env(("YOUCHUANG_SWEEP_INTERVAL_HOURS",), 1, 1, 720)
    upload_ttl_days = _safe_int_env(("YOUCHUANG_UPLOAD_TTL_DAYS",), 30, 1, 3650)
    try:
        from core.artifacts import sweep_stale_tasks, sweep_stale_uploads
        result = await asyncio.to_thread(
            sweep_stale_tasks, age_days=sweep_age_days, exclude_names=_active_exclude_names()
        )
        upload_result = await asyncio.to_thread(sweep_stale_uploads, age_days=upload_ttl_days)
        logger.info(
            f"[Startup] Stale task sweep: swept={result['swept']}, protected={len(result['protected'])}; "
            f"uploads swept={len(upload_result['swept'])}, kept={upload_result['kept']}"
        )
    except Exception as e:
        logger.warning(f"[Startup] Stale task sweep failed ({e})")

    # 定时清理后台任务：每小时清理一次超过 N 天的任务目录（不阻塞事件循环）
    async def _periodic_sweep():
        while True:
            await asyncio.sleep(sweep_interval_hours * 3600)
            try:
                from core.artifacts import sweep_stale_tasks, sweep_stale_uploads
                result = await asyncio.to_thread(
                    sweep_stale_tasks, age_days=sweep_age_days, exclude_names=_active_exclude_names()
                )
                upload_result = await asyncio.to_thread(sweep_stale_uploads, age_days=upload_ttl_days)
                if result.get('swept'):
                    logger.info(f"[定时清理] 清理了 {result['swept']} 个过期任务目录")
                if upload_result.get('swept'):
                    logger.info(f"[定时清理] 清理了 {len(upload_result['swept'])} 个过期上传文件")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"[定时清理] 执行失败: {e}")

    cleanup_task = asyncio.create_task(_periodic_sweep())
    logger.info(f"[Startup] 定时磁盘清理任务已启动（每 {sweep_interval_hours} 小时清理超过 {sweep_age_days} 天的任务）")

    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        logger.info("[Shutdown] 定时清理任务已停止")


_docs_disabled = bool(
    (os.environ.get("YOUCHUANG_API_TOKEN") or "").strip()
    or (os.environ.get("YOUCHUANG_DISABLE_DOCS") or "").strip().lower() in ("1", "true", "yes", "on")
)
app = FastAPI(
    title="柚创",
    description="有温度的 AI 视频创作伙伴",
    version="1.3.2",
    lifespan=lifespan,
    docs_url=None if _docs_disabled else "/docs",
    redoc_url=None if _docs_disabled else "/redoc",
    openapi_url=None if _docs_disabled else "/openapi.json",
)

# ============================================================
# 中间件配置（顺序很重要！）
# ============================================================

# 1. 请求大小限制（最外层，最先执行）
app.add_middleware(RequestSizeLimitMiddleware)

# 2. 安全响应头
app.add_middleware(SecureHeadersMiddleware)

# 3. GZip压缩（大于1KB的响应自动压缩）
app.add_middleware(GZipMiddleware, minimum_size=1024)

# 3.5 移动端本机接口令牌校验（在 CORS 内层，确保 401 响应也带 CORS 头）
app.add_middleware(LocalApiTokenMiddleware)

# 4. CORS跨域配置
# 生产环境应该限制具体域名，不要用*
# 可以通过环境变量配置允许的域名，多个用逗号分隔
_DEFAULT_CORS = ",".join([
    "http://127.0.0.1:8765", "http://localhost:8765",
    "http://127.0.0.1:5173", "http://localhost:5173",
    # Capacitor / Cordova APK 与本地 WebView 常见 Origin
    "capacitor://localhost", "ionic://localhost", "http://localhost", "https://localhost",
])
_cors_origins = os.environ.get("YOUCHUANG_CORS_ORIGINS", _DEFAULT_CORS).split(",")
_cors_origins = [origin.strip() for origin in _cors_origins if origin.strip()]

# 安全规范：allow_origins 包含 "*" 时不能 allow_credentials=True
_cors_allow_all = "*" in _cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins if _cors_origins else ["http://127.0.0.1:8765"],
    allow_credentials=not _cors_allow_all,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
    max_age=600,  # 预检请求缓存10分钟
)

# 5. 同源写入防护（非 GET/OPTIONS 的跨站 Origin 请求拒绝）
app.add_middleware(OriginGuardMiddleware)

# ============================================================
# 全局异常处理器注册
# ============================================================
app.add_exception_handler(Exception, global_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(ConfigCorruptError, config_corrupt_exception_handler)


from core.config import _PROJECT_ROOT
static_dir = os.path.join(_PROJECT_ROOT, "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# 启动检查：assets 目录为空时打印警告
assets_dir = os.path.join(static_dir, "assets")
if os.path.exists(os.path.join(static_dir, "index.html")) and (not os.path.exists(assets_dir) or not os.listdir(assets_dir)):
    logger.warning("[Startup] static/assets 为空，网站可能白屏，请执行 npm run build")


def _serve_static_file(filename: str, media_type: str):
    path = os.path.join(static_dir, filename)
    if os.path.exists(path):
        return FileResponse(path, media_type=media_type)
    raise HTTPException(status_code=404, detail=f"{filename} not found")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return _serve_static_file("favicon.ico", "image/x-icon")


@app.get("/icon.png", include_in_schema=False)
async def icon():
    return _serve_static_file("icon.png", "image/png")


# ============================================================
# 健康检查端点
# ============================================================
@app.get("/api/health", tags=["系统"])
async def health_check():
    """健康检查端点，用于监控和负载均衡"""
    return {
        "ok": True,
        "status": "ok",
        "timestamp": time.time(),
        "version": "1.3.2",
        "service": "柚创 AI 视频生成器"
    }


# 兼容旧导入路径：辅助函数已迁移至 web.helpers，保留模块级再导出
from web.helpers import _build_position, _parse_bg_color, _parse_duration  # noqa: F401,E402


app.include_router(chat_routes.router)
app.include_router(comment_routes.router)
app.include_router(tts_routes.router)
app.include_router(advanced_media_routes.router)
app.include_router(utility_routes.router)
app.include_router(preset_routes.router)
app.include_router(gallery_routes.router)
app.include_router(config_routes.router)
app.include_router(workspace_routes.router)
app.include_router(voice_routes.router)
app.include_router(image_routes.router)
app.include_router(video_routes.router)
app.include_router(task_routes.router)
app.include_router(task_creation_routes.router)
app.include_router(creative_oneclick_routes.router)
app.include_router(health_routes.router)
app.include_router(ws_routes.router)
app.include_router(user_routes.router)
app.include_router(usage_routes.router)


if __name__ == "__main__":
    import uvicorn

    _HOST = os.environ.get("HOST", "127.0.0.1")
    _PORT = int(os.environ.get("PORT", "8765"))
    config = uvicorn.Config(app, host=_HOST, port=_PORT, log_level="info")
    server = uvicorn.Server(config)
    server.run()
