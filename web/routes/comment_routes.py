"""留言板路由 — 文件存储 + 设备 ID，零数据库依赖。"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request

from core.config import APP_ROOT_DIR

logger = logging.getLogger(__name__)

router = APIRouter(tags=["comments"])

# 留言存储目录
COMMENTS_DIR = os.path.join(APP_ROOT_DIR, ".comments")
os.makedirs(COMMENTS_DIR, exist_ok=True)

# 频率限制：1 分钟 1 条
RATE_LIMIT_SECONDS = 15

# 评论读改写串行锁，避免并发发布/删除互相覆盖
_COMMENTS_LOCK = threading.Lock()


def _clean_text(value, max_length: int) -> str:
    """把客户端字段安全规范为去首尾空白的字符串，并限制长度。"""
    if not isinstance(value, str):
        return ""
    cleaned = "".join(ch for ch in value if ch in ("\n", "\t") or ord(ch) >= 32).strip()
    return cleaned[:max_length]


def _get_today_file() -> str:
    """返回今天的留言文件路径。"""
    today = datetime.now().strftime("%Y-%m-%d")
    return os.path.join(COMMENTS_DIR, f"{today}.json")


def _get_yesterday_file() -> str:
    """返回昨天的留言文件路径。"""
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    return os.path.join(COMMENTS_DIR, f"{yesterday}.json")


def _load_comments(file_path: str) -> list:
    """读取留言文件。"""
    if not os.path.exists(file_path):
        return []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_comments(file_path: str, comments: list):
    """写入留言文件（同目录唯一临时文件 + 原子替换，避免并发写冲突）。"""
    fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(file_path), prefix=".comments-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(comments, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, file_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


@router.post("/api/comments")
async def post_comment(request: Request):
    """发布留言。"""
    from web.security import client_ip, require_rate_limit
    require_rate_limit("comment_post_ip", client_ip(request), 20, 60, "发言过于频繁，请稍后再试")
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(status_code=422, detail="请求内容格式不正确")
        if not isinstance(data, dict):
            raise HTTPException(status_code=422, detail="请求内容格式不正确")
    else:
        form = await request.form()
        data = form
    content = _clean_text(data.get("content", ""), 501)
    device_id = _clean_text(data.get("device_id", ""), 128)
    nickname = _clean_text(data.get("nickname", ""), 30)
    reply_to = _clean_text(data.get("reply_to", ""), 64)

    if not content:
        raise HTTPException(status_code=422, detail="留言不能为空")
    if len(content) > 500:
        raise HTTPException(status_code=422, detail="留言最多 500 字符")
    if not device_id:
        device_id = _clean_text(request.headers.get("X-Device-Id", ""), 128) or "unknown"

    # 频率限制：同一设备 1 分钟 1 条；读改写全程持锁
    today_file = _get_today_file()
    now = datetime.now()
    with _COMMENTS_LOCK:
        comments = _load_comments(today_file)
        for c in comments:
            if c.get("device_id") == device_id and not c.get("deleted", False):
                try:
                    created = datetime.fromisoformat(c["created_at"])
                    if (now - created).total_seconds() < RATE_LIMIT_SECONDS:
                        raise HTTPException(status_code=429, detail="发言太快了，休息一下～")
                except (ValueError, KeyError):
                    pass

        comment = {
            "id": uuid.uuid4().hex[:12],
            "device_id": device_id,
            "content": content,
            "nickname": nickname,
            "reply_to": reply_to,
            "created_at": now.isoformat(),
            "deleted": False,
        }
        comments.append(comment)
        _save_comments(today_file, comments)

    logger.info(f"[Comment] New comment: {device_id[:8]}... -> {content[:30]}...")
    return {"ok": True, "comment": comment}


@router.get("/api/comments")
async def get_comments(limit: int = 50):
    """获取最近留言（今天 + 昨天，未删除的）。"""
    if limit < 1 or limit > 200:
        limit = 50

    today_comments = _load_comments(_get_today_file())
    yesterday_comments = _load_comments(_get_yesterday_file())

    all_comments = today_comments + yesterday_comments
    active_comments = [c for c in all_comments if not c.get("deleted", False)]
    active_comments.sort(key=lambda c: c.get("created_at", ""), reverse=True)

    return {"ok": True, "comments": active_comments[:limit]}


@router.delete("/api/comments/{comment_id}")
async def delete_comment(comment_id: str, request: Request):
    """删除留言（只能删除自己的）。"""
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(status_code=422, detail="请求内容格式不正确")
        if not isinstance(data, dict):
            raise HTTPException(status_code=422, detail="请求内容格式不正确")
    else:
        form = await request.form()
        data = form
    device_id = _clean_text(data.get("device_id", ""), 128)

    if not device_id:
        raise HTTPException(status_code=403, detail="无法验证身份")

    # 查找今天和昨天的文件
    deleted = False
    with _COMMENTS_LOCK:
        for file_path in [_get_today_file(), _get_yesterday_file()]:
            comments = _load_comments(file_path)
            for c in comments:
                if c.get("id") == comment_id:
                    if c.get("device_id") != device_id:
                        raise HTTPException(status_code=403, detail="只能删除自己的评论")
                    c["deleted"] = True
                    deleted = True
                    break
            if deleted:
                _save_comments(file_path, comments)
                break

    if not deleted:
        raise HTTPException(status_code=404, detail="留言不存在")
    return {"ok": True}