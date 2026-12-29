"""WebSocket 任务状态推送路由。"""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ws"])

# 存储所有活跃的 WebSocket 连接（仅在事件循环线程内读写）
_ws_connections: set[WebSocket] = set()

# 单连接发送超时：慢客户端不能拖住整轮广播
_SEND_TIMEOUT_SECONDS = 5.0


async def broadcast_task_update(payload: dict):
    """向所有 WebSocket 客户端并发广播「任务有变化」信号。

    注意：payload 不得携带 task_id 等任务标识（见 web/deps.py）；各客户端收到信号后
    通过带登录态的 GET /api/tasks 拉取自己的任务列表，避免跨用户泄露任务 ID。

    - 先对连接集合做快照再发送，避免广播过程中有连接断开/加入导致遍历异常
    - 并发发送 + 单连接超时：一个卡住的客户端不会拖慢其他客户端
    - 发送失败的连接统一清理
    """
    conns = list(_ws_connections)
    if not conns:
        return
    message = json.dumps(payload, ensure_ascii=False)

    async def _send(ws: WebSocket):
        await asyncio.wait_for(ws.send_text(message), timeout=_SEND_TIMEOUT_SECONDS)

    results = await asyncio.gather(*(_send(ws) for ws in conns), return_exceptions=True)
    for ws, result in zip(conns, results):
        if isinstance(result, BaseException):
            _ws_connections.discard(ws)
            try:
                await ws.close(code=1001)
            except Exception:
                pass


def _ws_origin_allowed(websocket: WebSocket) -> bool:
    """阻止跨站 WebSocket 劫持（CSWSH）：非浏览器客户端通常不带 Origin，放行；带 Origin 时需同源或本机。"""
    from urllib.parse import urlparse
    origin = websocket.headers.get("origin", "")
    if not origin:
        return True
    try:
        host = (urlparse(origin).hostname or "").lower()
    except Exception:
        return False
    req_host = (websocket.headers.get("host", "") or "").split(":")[0].lower()
    return host in ("localhost", "127.0.0.1", "::1") or bool(req_host and host == req_host)


@router.websocket("/ws/tasks")
async def ws_tasks(websocket: WebSocket):
    """WebSocket 任务状态推送端点。"""
    from web.security import get_local_api_token, is_valid_local_api_token
    if get_local_api_token():
        supplied = websocket.query_params.get("yc_token", "") or websocket.headers.get("x-yc-token", "")
        if not is_valid_local_api_token(supplied):
            await websocket.close(code=1008, reason="Token required")
            return
    if not _ws_origin_allowed(websocket):
        await websocket.close(code=1008, reason="Origin not allowed")
        return
    await websocket.accept()
    _ws_connections.add(websocket)
    logger.info(f"[WS] Client connected, total={len(_ws_connections)}")
    try:
        while True:
            # 等待客户端消息（心跳检测）
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected, total={len(_ws_connections)}")
    except Exception:
        pass
    finally:
        _ws_connections.discard(websocket)