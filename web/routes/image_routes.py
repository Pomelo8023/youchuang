"""简单图片生成路由（任务 + working_dir 持久化）。"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
import uuid
from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from core.api.youchuang_image import YouchuangImageAPI as 柚创ImageAPI
from core.config import get_image_api_key, API_KEY_MISSING_MSG, get_selected_models
from core.task_manager import TaskManager
from models.task import SimpleImageTask, StepStatus, TaskType

from web import helpers
from web.security import ensure_task_media_access
from web.prompts.templates import (
    IMAGE_STYLE_TEMPLATES,
    CHINESE_POSITIVE,
    STYLES_NEED_CHINESE,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["image"])

_VALID_SIZES = {"1K", "2K", "3K", "4K"}
_VALID_RATIOS = {"1:1", "3:4", "4:3", "16:9", "9:16", "2:3", "3:2", "21:9"}


class _ImageTaskRunner:
    """轻量后台图片任务句柄：兼容 stop/delete/sweep 对 active_pipelines 的约定。"""

    def __init__(self, task_id: str):
        self.task_id = task_id
        self._stop_event = __import__("threading").Event()

    def stop(self):
        self._stop_event.set()


def _safe_error_text(e: Exception) -> str:
    import re as _re
    msg = _re.sub(r"sk-[A-Za-z0-9_\-]{6,}", "sk-***", str(e) or "图片生成失败")
    return msg[:280] or "图片生成失败，请稍后重试或检查模型与接口配置"


async def _run_image_background(task_id: str, dir_name: str, full_prompt: str, size: str, ratio: str,
                                ref_paths: list[str], runner: _ImageTaskRunner, api_key: str):
    from web import app_state
    tm = TaskManager(task_id, dir_name=dir_name)
    weight = app_state.TASK_TYPE_WEIGHTS.get("image", 1)
    # TaskType.IMAGE 是 str Enum，兼容字符串与枚举两种键
    if TaskType.IMAGE in app_state.TASK_TYPE_WEIGHTS:
        weight = app_state.TASK_TYPE_WEIGHTS[TaskType.IMAGE]
    semaphore = app_state.get_semaphore()
    acquired = False
    try:
        app_state._queued_tasks[task_id] = weight
        tm.update_state(status=StepStatus.QUEUED, current_message="图片任务排队中...", current_progress=0.05)
        await semaphore.acquire(weight)
        acquired = True
        app_state._queued_tasks.pop(task_id, None)

        if runner._stop_event.is_set() or not tm.exists():
            return
        tm.update_state(status=StepStatus.RUNNING, current_message="图片生成中...", current_progress=0.2)

        from core.api.youchuang_image import YouchuangImageAPI
        models = get_selected_models()
        image_api = YouchuangImageAPI(api_key=api_key, model=models.get("image", "agnes-image-2.5-flash"))
        prompt_to_send = full_prompt
        if ref_paths:
            prompt_to_send += ", maintaining exact same appearance as reference image, consistent style"
        output = await image_api.generate_single_image(
            prompt=prompt_to_send,
            reference_image_paths=ref_paths,
            size=size,
            ratio=ratio,
        )

        # 已停止或已被删除：不再覆盖状态或重建已删除目录
        if runner._stop_event.is_set() or not tm.exists():
            return
        img_path = os.path.join(tm.task_dir, "final_image.png")
        await asyncio.to_thread(output.save, img_path)
        if runner._stop_event.is_set() or not tm.exists():
            return
        tm.update_state(
            status=StepStatus.COMPLETED,
            final_video_file=img_path,
            current_progress=1.0,
            current_message="图片生成完成",
        )
        logger.info(f"[Image] Task {task_id} completed: {img_path}")
    except Exception as e:
        logger.error(f"[Image] Task {task_id} failed: {e}", exc_info=True)
        if not runner._stop_event.is_set() and tm.exists():
            try:
                tm.update_state(status=StepStatus.FAILED, current_message=_safe_error_text(e))
            except Exception:
                pass
    finally:
        app_state._queued_tasks.pop(task_id, None)
        if app_state.active_pipelines.get(task_id) is runner:
            app_state.active_pipelines.pop(task_id, None)
        if acquired:
            await semaphore.release(weight)
        for _p in ref_paths:
            try:
                if os.path.isfile(_p):
                    os.remove(_p)
            except OSError:
                pass


@router.post("/api/image/generate")
async def generate_image(
    request: Request,
    prompt: str = Form(...),
    creative_name: str = Form(""),
    size: str = Form("1K"),
    ratio: str = Form("1:1"),
    style: str = Form(""),
    reference_image: list[UploadFile] | None = File(None),
):
    """简单图片生成：创建任务并入后台队列（立即返回 task_id），避免长 HTTP 阻塞与超时重复建单。"""
    from web import app_state
    from web.security import enforce_task_creation_policy, get_request_username
    enforce_task_creation_policy(request)
    api_key = get_image_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    if len(prompt) > 5000:
        raise HTTPException(status_code=422, detail="prompt 最多 5000 字符")
    if not prompt.strip():
        raise HTTPException(status_code=422, detail="prompt 不能为空")
    if size not in _VALID_SIZES:
        raise HTTPException(status_code=422, detail=f"size 必须为 {_VALID_SIZES} 之一")
    if ratio not in _VALID_RATIOS:
        raise HTTPException(status_code=422, detail=f"ratio 必须为 {_VALID_RATIOS} 之一")

    # 风格判断 + 提示词构建
    style_template = IMAGE_STYLE_TEMPLATES.get(style)
    if style_template:
        full_prompt = prompt.strip() + ", " + style_template["style_prompt"]
        if ratio == "1:1":
            ratio = style_template.get("ratio", "1:1")
        if size == "1K" and style_template.get("size"):
            size = style_template["size"]
    elif style in STYLES_NEED_CHINESE:
        full_prompt = prompt.strip() + ", " + CHINESE_POSITIVE
    else:
        full_prompt = prompt.strip()

    task_id = uuid.uuid4().hex[:12]
    name = creative_name.strip()[:5] if creative_name else (prompt[:5] if prompt else f"image_{task_id}")
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    state = SimpleImageTask(
        task_id=task_id,
        creative_name=name,
        prompt=full_prompt,
        size=f"{size}_{ratio}",
        user_id=get_request_username(request),
    )
    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)

    uploads = reference_image if isinstance(reference_image, list) else ([reference_image] if reference_image else [])
    uploads = [u for u in uploads if u and getattr(u, "filename", "")][:5]
    ref_paths = []
    upload_dir = helpers.get_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)
    for item in uploads:
        raw_ext = os.path.splitext(item.filename)[1].lower()
        ext = raw_ext if raw_ext in (".png", ".jpg", ".jpeg", ".webp") else ".png"
        ref_path = os.path.join(upload_dir, f"img_ref_{uuid.uuid4().hex}{ext}")

        def _save_ref(u=item, p=ref_path):
            u.file.seek(0)
            with open(p, "wb") as f:
                shutil.copyfileobj(u.file, f, length=1024 * 1024)

        try:
            await asyncio.to_thread(_save_ref)
            ref_paths.append(ref_path)
        except Exception:
            try:
                if os.path.isfile(ref_path):
                    os.remove(ref_path)
            except OSError:
                pass

    runner = _ImageTaskRunner(task_id)
    # 先注册 active_pipelines，避免 POST 返回后前端首次轮询误判「无活跃任务 / 待续传」
    app_state.active_pipelines[task_id] = runner
    app_state.launch_background_task(
        _run_image_background(task_id, dir_name, full_prompt, size, ratio, ref_paths, runner, api_key)
    )
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.get("/api/image/{task_id}")
async def serve_image(task_id: str, request: Request):
    """返回已生成的图片文件。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state or not state.final_video_file:
        raise HTTPException(status_code=404, detail="Image not found")
    ensure_task_media_access(state, request)
    img_path = os.path.realpath(state.final_video_file)
    if not os.path.isfile(img_path) or not img_path.startswith(os.path.realpath(tm.task_dir) + os.sep):
        raise HTTPException(status_code=404, detail="Image file not found")
    return FileResponse(img_path)