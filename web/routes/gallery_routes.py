"""产物画廊路由 — 只读展示当前登录用户自己的已完成作品。

只读 ``task_state.json`` 一次扫描生成摘要，不读 manifest/checkpoint 实体、
不向任务目录写文件、不暴露删除端点；匿名访客只看匿名（未绑定用户）作品。
"""
from __future__ import annotations

import logging
import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from core.gallery_cache import ensure_thumb
from core.task_manager import TaskManager
from web import helpers
from web.security import (
    client_ip,
    ensure_task_access,
    ensure_task_media_access,
    get_request_username,
    require_rate_limit,
    with_media_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["gallery"])

_DESC_FIELDS = ("idea", "manuscript_text", "script_text", "poem_text", "prompt")


@router.get("/api/gallery")
async def gallery(request: Request, filter: str = "all", status: str = "all", limit: int = 100):
    require_rate_limit("gallery_list", client_ip(request), 120, 60)
    if filter not in ("all", "image", "video"):
        filter = "all"
    username = get_request_username(request)
    # 单次扫描当前用户（或匿名归属）的任务摘要，避免 N+1 Pydantic load
    tasks = TaskManager("_").list_task_overviews(user_id=username, limit=500)

    items = []
    for t in tasks:
        task_type = t.get("task_type") or "creative"
        task_status = t.get("status") or "pending"
        if status != "all" and task_status != status:
            continue
        if filter != "all":
            kind = "image" if task_type == "image" else "video"
            if kind != filter:
                continue

        final_file = t.get("final_video_file") or ""
        if not final_file or not os.path.isfile(final_file):
            continue

        description = ""
        for field in _DESC_FIELDS:
            val = t.get(field) or ""
            if isinstance(val, str) and val.strip():
                description = val.strip()[:120]
                break

        task_id = t["task_id"]
        is_image = task_type == "image"
        media_url = f"/api/image/{task_id}" if is_image else f"/api/video/{task_id}"
        items.append({
            "task_id": task_id,
            "dir_name": t.get("dir_name", ""),
            "task_type": task_type,
            "status": task_status,
            "kind": "image" if is_image else "video",
            "description": description,
            "title": t.get("creative_name") or task_id,
            # 列表已按登录用户过滤；媒体标签无法带 Authorization，统一下发短时签名
            "media_url": with_media_token(media_url, task_id),
            "thumb_url": None if is_image else with_media_token(f"/api/gallery/thumbnail/{task_id}", task_id),
        })
        if len(items) >= max(1, min(int(limit or 100), 300)):
            break

    return {"ok": True, "items": items, "total": len(items)}


@router.get("/api/gallery/thumbnail/{task_id}")
def gallery_thumbnail(task_id: str, request: Request):
    require_rate_limit("gallery_thumb", client_ip(request), 120, 60)
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="任务不存在")
    # 归属本人的任务需带列表接口下发的短时签名 mt（<img> 标签无法附带 Authorization 头）
    ensure_task_media_access(state, request)
    final_file = getattr(state, "final_video_file", None)
    if not final_file or not os.path.isfile(final_file):
        raise HTTPException(status_code=404, detail="视频成片不存在")
    thumb = ensure_thumb(state.task_id, final_file)
    if not thumb:
        raise HTTPException(status_code=404, detail="缩略图生成失败")
    return FileResponse(
        thumb,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600"},
    )
