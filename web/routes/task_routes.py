"""任务路由：列表 / 详情 / 恢复 / 停止 / 并发状态。"""
from __future__ import annotations

import logging
import os

from fastapi import APIRouter, HTTPException, Request

from fastapi import Form

from core.config import API_KEY_MISSING_MSG, get_video_api_key
from core.pipelines import ALL_CHECKPOINTS, compute_current_checkpoint
from core.task_manager import TaskManager
from models.task import (
    AnchorVideoTask,
    CreativeVideoTask,
    ManuscriptVideoTask,
    PoetryVideoTask,
    SimpleImageTask,
    SimpleVideoTask,
    StepStatus,
    TaskType,
)

from web import app_state, deps, helpers
from web.security import create_media_token, ensure_task_access, ensure_task_media_access

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tasks"])


@router.get("/api/tasks")
async def list_tasks(request: Request):
    from web.security import get_request_username
    user_id = get_request_username(request)
    # 单次 JSON 扫描生成列表摘要，避免原先先 list_tasks 再逐个完整 load() 的 N+1 解析
    tasks = TaskManager("_").list_task_overviews(user_id=user_id)
    # 下发短时媒体凭据，供 <img>/<video>/<a download> 访问归属本人任务的文件
    for item in tasks:
        if item.get("task_id"):
            item["media_token"] = create_media_token(item["task_id"])
    return {"tasks": tasks}


@router.get("/api/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)
    data = state.model_dump()
    data["dir_name"] = dir_name
    data["media_token"] = create_media_token(task_id)
    # 后台是否有活跃 pipeline（v6.1）：前端据此区分「运行中/排队中」与
    # 「服务重启后遗留的 pending/queued（需点击续传）」，避免误导用户。
    data["active"] = task_id in app_state.active_pipelines or task_id in getattr(app_state, "_queued_tasks", {})
    return data


@router.post("/api/tasks/{task_id}/resume")
async def resume_task(task_id: str, request: Request):
    # 关键段串行化：check 与 insert 之间存在多个 await 让出点，快速重复 resume
    # 会让两次请求都通过 "task not in active_pipelines" 检查并各自启动 pipeline，
    # 导致同任务双重运行、状态文件交叉写入。
    async with app_state.get_pipeline_lock(task_id):
        if task_id in app_state.active_pipelines:
            existing = app_state.active_pipelines[task_id]
            if existing._stop_event.is_set():
                logger.info(f"[Resume] Replacing stopped pipeline for task {task_id}")
                del app_state.active_pipelines[task_id]
            else:
                raise HTTPException(status_code=400, detail="Task is already running")

        dir_name = helpers.find_dir_name(task_id)
        tm = TaskManager(task_id, dir_name=dir_name)
        state = tm.load()
        if not state:
            raise HTTPException(status_code=404, detail="Task not found")
        ensure_task_access(state, request)
        if state.task_type == TaskType.IMAGE:
            raise HTTPException(status_code=400, detail="图片任务不支持断点续跑，请重新生成图片")

        api_key = get_video_api_key()
        if not api_key:
            raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

        if state.status == StepStatus.COMPLETED:
            raise HTTPException(status_code=400, detail="Task is already completed")

        logger.info(f"[Resume] Starting resume for task {task_id}, type={state.task_type}, status={state.status}")

        # v2.0：根据 task_type 选择对应的 Pipeline（沿用任务创建时选定的视频模型/模式）
        pipeline = deps.create_pipeline_for_type(
            state.task_type,
            api_key,
            task_id,
            dir_name,
            model_override=getattr(state, "video_model", "") or "",
            model_mode=getattr(state, "video_model_mode", "") or "",
        )
        app_state.active_pipelines[task_id] = pipeline

        app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/{task_id}/video-model")
async def switch_video_model(task_id: str, request: Request):
    """排队/等待期间切换视频模型：smart（智能）/ only25（只等 2.5）/ only20（只用 2.0）。

    仅当任务还没有拿到 video_id（未真正进入生成）时允许切换；
    正在运行的 pipeline 会立即唤醒排队循环并按新模式重新选路。
    """
    from core.api.youchuang_video import normalize_model_mode

    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    mode = normalize_model_mode(str(body.get("mode") or "smart"))

    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)
    if getattr(state, "video_id", ""):
        raise HTTPException(status_code=400, detail="视频任务已提交生成，无法再切换模型")
    if "image" in str(state.task_type).lower():
        raise HTTPException(status_code=400, detail="该任务不是视频任务")
    cur_model = getattr(state, "video_model", "") or ""
    if cur_model and not cur_model.startswith("agnes-"):
        raise HTTPException(status_code=400, detail="付费/第三方模型任务不支持在免费 2.0/2.5 间切换，请新建任务")

    model_name = "agnes-video-v2.0" if mode == "only20" else "agnes-video-2.5-flash"
    label = {"smart": "智能自动切换", "only25": "只等 2.5 Flash", "only20": "只用 2.0"}.get(mode, mode)
    tm.update_state(
        video_model=model_name,
        video_model_mode=mode,
        current_message=f"已切换为「{label}」，正在重新选择线路…",
    )

    pipeline = app_state.active_pipelines.get(task_id)
    video_api = (getattr(pipeline, "video_api", None) or getattr(pipeline, "video_generator", None)) if pipeline else None
    if video_api is not None and hasattr(video_api, "request_model_switch"):
        video_api.request_model_switch(mode)
        logger.info(f"[SwitchModel] task={task_id} -> {mode}")
        return {"ok": True, "mode": mode, "label": label, "applied": True}
    # 任务尚未运行（pending）：已写入状态，点续传时按新模式执行
    return {"ok": True, "mode": mode, "label": label, "applied": False}


@router.post("/api/tasks/{task_id}/stop")
async def stop_task(task_id: str, request: Request):
    dir_name_pre = helpers.find_dir_name(task_id)
    state_pre = TaskManager(task_id, dir_name=dir_name_pre).load()
    if state_pre is not None:
        ensure_task_access(state_pre, request)
    dir_name_pre = dir_name_pre or helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name_pre)
    state_pre_fresh = tm.load()
    if state_pre_fresh is not None:
        state_pre = state_pre_fresh
    is_active = task_id in app_state.active_pipelines or task_id in app_state._queued_tasks
    if not is_active:
        # 图片任务不支持续跑；即使后台句柄已清理，也允许把遗留的未完成图片任务收尾为已停止
        if (
            state_pre is not None
            and state_pre.task_type == TaskType.IMAGE
            and state_pre.status in (StepStatus.PENDING, StepStatus.QUEUED, StepStatus.RUNNING, StepStatus.RETRYING)
        ):
            tm.update_state(status=StepStatus.FAILED, current_message="已手动停止生成")
            logger.info(f"[Stop] Stale image task {task_id} marked stopped")
            return {"ok": True, "task_id": task_id}
        raise HTTPException(status_code=400, detail="Task is not running")

    # 停止运行中的 pipeline
    if task_id in app_state.active_pipelines:
        pipeline = app_state.active_pipelines[task_id]
        pipeline.stop()

    state = tm.load()
    if state and state.task_type == TaskType.IMAGE:
        if state.status != StepStatus.COMPLETED:
            tm.update_state(status=StepStatus.FAILED, current_message="已手动停止生成")
            logger.info(f"[Stop] Image task {task_id} status -> failed (stopped)")
    elif state and state.status in (StepStatus.RUNNING, StepStatus.QUEUED):
        tm.update_state(status=StepStatus.PENDING)
        logger.info(f"[Stop] Task {task_id} status -> pending")

    logger.info(f"[Stop] Task {task_id} stop requested")
    return {"ok": True, "task_id": task_id}


@router.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str, request: Request):
    """删除任务：停止运行中的 pipeline，删除任务目录及全部生成文件。

    修复前端 DELETE /api/tasks/{id} 404 的问题（此前无删除端点，导致
    任务删除后仍显示"创作中"——后台 pipeline 继续跑、状态文件残留）。
    """
    import os
    import shutil
    from core.config import get_working_dir

    async with app_state.get_pipeline_lock(task_id):
        # 先校验归属再停任务/删文件，避免越权请求先把别人任务停掉
        dir_name_pre = helpers.find_dir_name(task_id)
        state_pre = TaskManager(task_id, dir_name=dir_name_pre).load()
        if state_pre is not None:
            ensure_task_access(state_pre, request)

        # 1. 停止运行中的 pipeline（设置 shutdown_event，后台协程自然退出）
        if task_id in app_state.active_pipelines:
            try:
                app_state.active_pipelines[task_id].stop()
            except Exception as e:
                logger.warning(f"[Delete] Stop pipeline failed: {e}")
            del app_state.active_pipelines[task_id]

        # 2. 从排队队列移除（未获取信号量则不会再启动）
        app_state._queued_tasks.pop(task_id, None)

        # 3. 删除任务目录（含 task_state.json 与全部生成文件）
        dir_name = helpers.find_dir_name(task_id)
        tm = TaskManager(task_id, dir_name=dir_name)
        state = tm.load()
        if state is not None:
            ensure_task_access(state, request)
        working_dir = getattr(tm, "task_dir", None)
        dir_existed = bool(working_dir and os.path.isdir(working_dir))
        if working_dir and dir_existed:
            real_target = os.path.realpath(working_dir)
            real_root = os.path.realpath(get_working_dir())
            if real_target == real_root or not real_target.startswith(real_root + os.sep):
                raise HTTPException(status_code=400, detail="任务目录不在工作区内，拒绝删除")
            shutil.rmtree(working_dir, ignore_errors=True)
            logger.info(f"[Delete] Removed task dir {working_dir}")

        if not state and not dir_existed:
            raise HTTPException(status_code=404, detail="Task not found")

        # 4. 释放 per-task 锁，防字典无限膨胀
        app_state.release_pipeline_lock(task_id)
        logger.info(f"[Delete] Task {task_id} deleted")
        return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/{task_id}/regenerate_scene/{scene_idx}")
async def regenerate_scene(task_id: str, scene_idx: int, request: Request):
    """单镜重生成：删除指定分镜的视频，重置视频生成步骤，重新运行管道。"""
    if scene_idx < 0:
        raise HTTPException(status_code=422, detail="scene_idx 不能为负数")

    async with app_state.get_pipeline_lock(task_id):
        if task_id in app_state.active_pipelines:
            raise HTTPException(status_code=400, detail="Task is already running")

        dir_name = helpers.find_dir_name(task_id)
        tm = TaskManager(task_id, dir_name=dir_name)
        state = tm.load()
        if not state:
            raise HTTPException(status_code=404, detail="Task not found")
        ensure_task_access(state, request)
        scenes = getattr(state, "scenes", None)
        if scenes is not None and scene_idx >= len(scenes):
            raise HTTPException(status_code=422, detail="scene_idx 超出当前分镜数量")
        if "image" in str(state.task_type).lower():
            raise HTTPException(status_code=400, detail="图片任务不支持单分镜重生成")

        api_key = get_video_api_key()
        if not api_key:
            raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

        import os
        from core.scene_versions import snapshot_scene
        snap = snapshot_scene(tm.task_dir, state, scene_idx, reason="regenerate")
        scene_dir = os.path.join(tm.task_dir, f"scene_{scene_idx}")
        if os.path.exists(scene_dir):
            video_path = os.path.join(scene_dir, "video.mp4")
            task_id_file = os.path.join(scene_dir, "task_id")
            last_frame = os.path.join(scene_dir, "last_frame.jpg")
            thumb = os.path.join(scene_dir, "thumb.jpg")
            for f in [video_path, task_id_file, last_frame, thumb]:
                if os.path.exists(f):
                    os.remove(f)
                    logger.info(f"[Regenerate] Removed {f}")

        # 重置视频生成步骤
        state.step_video_generation = StepStatus.PENDING
        state.status = StepStatus.PENDING
        tm.update_step("step_video_generation", StepStatus.PENDING)
        tm.update_state(status=StepStatus.PENDING)

        logger.info(f"[Regenerate] Task {task_id} scene {scene_idx} marked for regeneration")

        try:
            pipeline = deps.create_pipeline_for_type(
                state.task_type,
                api_key,
                task_id,
                dir_name,
                model_override=getattr(state, "video_model", "") or "",
                model_mode=getattr(state, "video_model_mode", "") or "",
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        app_state.active_pipelines[task_id] = pipeline
        app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))

    return {"ok": True, "task_id": task_id, "scene_idx": scene_idx, "version_created": snap.get("version_id") if snap else None}


@router.get("/api/tasks/{task_id}/scene/{scene_idx}/thumb")
async def get_scene_thumbnail(task_id: str, scene_idx: int, request: Request):
    """获取分镜缩略图。"""
    from fastapi.responses import FileResponse
    import os
    if scene_idx < 0:
        raise HTTPException(status_code=400, detail="非法分镜序号")
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    if not tm.task_dir:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    ensure_task_media_access(state, request)
    thumb_path = os.path.join(tm.task_dir, f"scene_{scene_idx}", "thumb.jpg")
    if os.path.isfile(thumb_path):
        return FileResponse(thumb_path, media_type="image/jpeg")
    raise HTTPException(status_code=404, detail="Thumbnail not found")


def _remove_task_file(task_dir: str, path: str) -> None:
    """只删除确实位于任务目录内的普通文件。"""
    import os
    if not path:
        return
    real_root = os.path.realpath(task_dir)
    real_path = os.path.realpath(path)
    if real_path.startswith(real_root + os.sep) and os.path.isfile(real_path):
        try:
            os.remove(real_path)
        except OSError as e:
            logger.warning(f"[SceneEdit] 删除文件失败 {real_path}: {e}")


def _reset_scene_audio_state(state, tm, update_kwargs: dict, scene_idx: int | None = None) -> None:
    """旁白/对白变化后清掉旧音频与字幕，让 resume 重新配音与压制字幕。"""
    for field in ("step_audio_subtitle", "step_audio", "step_subtitle"):
        if hasattr(state, field):
            setattr(state, field, StepStatus.PENDING)
            update_kwargs[field] = StepStatus.PENDING
    for field in ("combined_audio", "combined_subtitle", "subtitle_styles_path"):
        val = getattr(state, field, "") or ""
        if val:
            _remove_task_file(tm.task_dir, val)
            setattr(state, field, "")
            update_kwargs[field] = ""
    # Creative 流水线实际产物路径（不落在 combined_audio 字段上）
    for name in ("combined_narration.mp3", "combined_narration.srt", "combined_audio.mp3", "combined_subtitle.srt"):
        _remove_task_file(tm.task_dir, os.path.join(tm.task_dir, name))
    if scene_idx is not None:
        scene_dir = os.path.join(tm.task_dir, f"scene_{scene_idx}")
        for name in ("narration.mp3", "subtitle.srt"):
            _remove_task_file(tm.task_dir, os.path.join(scene_dir, name))


def _reset_scene_final_state(state, update_kwargs: dict) -> None:
    for field in ("step_concatenation",):
        if hasattr(state, field):
            setattr(state, field, StepStatus.PENDING)
            update_kwargs[field] = StepStatus.PENDING
    state.status = StepStatus.PENDING
    update_kwargs["status"] = StepStatus.PENDING
    if hasattr(state, "finished_at"):
        state.finished_at = 0.0
        update_kwargs["finished_at"] = 0.0


@router.get("/api/tasks/{task_id}/scenes/{scene_idx}/versions")
async def list_scene_versions(task_id: str, scene_idx: int, request: Request):
    """列出分镜历史版本及当前分镜提示词（供对比与回滚）。"""
    if scene_idx < 0:
        raise HTTPException(status_code=422, detail="scene_idx 不能为负数")
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)
    scenes = getattr(state, "scenes", None) or []
    if scene_idx >= len(scenes):
        raise HTTPException(status_code=422, detail="scene_idx 超出当前分镜数量")
    from core.scene_versions import list_versions
    scene = scenes[scene_idx]
    return {
        "ok": True,
        "task_id": task_id,
        "scene_idx": scene_idx,
        "current": {
            "prompt": getattr(scene, "scene_prompt", "") or "",
            "end_frame_prompt": getattr(scene, "end_frame_prompt", "") or "",
            "dialogue": getattr(scene, "dialogue", "") or "",
            "narration_text": getattr(scene, "narration_text", "") or "",
            "video_status": getattr(getattr(scene, "video_status", ""), "value", str(getattr(scene, "video_status", ""))),
        },
        "versions": list_versions(tm.task_dir, scene_idx),
    }


@router.patch("/api/tasks/{task_id}/scenes/{scene_idx}")
async def edit_scene(task_id: str, scene_idx: int, request: Request):
    """局部编辑分镜提示词/对白/旁白：先自动保存历史版本，再只重跑受影响步骤。"""
    if scene_idx < 0:
        raise HTTPException(status_code=422, detail="scene_idx 不能为负数")
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="请求体必须为 JSON")
    if not isinstance(data, dict):
        raise HTTPException(status_code=422, detail="请求体必须为 JSON 对象")
    regenerate = bool(data.get("regenerate", False))

    async with app_state.get_pipeline_lock(task_id):
        if task_id in app_state.active_pipelines:
            active = app_state.active_pipelines[task_id]
            stop_ev = getattr(active, "_stop_event", None)
            if stop_ev is None or not stop_ev.is_set():
                raise HTTPException(status_code=409, detail="任务正在运行，请先停止/暂停后再编辑分镜")
        dir_name = helpers.find_dir_name(task_id)
        tm = TaskManager(task_id, dir_name=dir_name)
        state = tm.load()
        if not state:
            raise HTTPException(status_code=404, detail="Task not found")
        ensure_task_access(state, request)
        scenes = getattr(state, "scenes", None) or []
        if scene_idx >= len(scenes):
            raise HTTPException(status_code=422, detail="scene_idx 超出当前分镜数量")
        scene = scenes[scene_idx]

        field_limits = {
            "prompt": ("scene_prompt", 5000),
            "end_frame_prompt": ("end_frame_prompt", 3000),
            "dialogue": ("dialogue", 2000),
            "narration_text": ("narration_text", 3000),
        }
        changes: dict[str, str] = {}
        for body_key, (attr, limit) in field_limits.items():
            if body_key not in data or data.get(body_key) is None:
                continue
            val = str(data.get(body_key)).strip()
            if len(val) > limit:
                raise HTTPException(status_code=422, detail=f"{body_key} 最多 {limit} 字符")
            old_val = getattr(scene, attr, "") or ""
            if val != old_val:
                changes[attr] = val
        if not changes:
            return {"ok": True, "changed": False, "scene_idx": scene_idx,
                    "message": "内容未变化，无需保存"}

        pro_prompt_changed = "scene_prompt" in changes or "end_frame_prompt" in changes
        audio_changed = "dialogue" in changes or "narration_text" in changes
        from core.scene_versions import snapshot_scene
        snap = snapshot_scene(tm.task_dir, state, scene_idx, reason="edit")

        for attr, val in changes.items():
            setattr(scene, attr, val)
        # 同步任务级展示字段
        if "scene_prompt" in changes:
            prompts = getattr(state, "scene_prompts", None)
            if isinstance(prompts, list) and scene_idx < len(prompts):
                prompts[scene_idx] = changes["scene_prompt"]
            update_kwargs_prompts = prompts
        if "dialogue" in changes:
            dialogues = getattr(state, "scene_dialogues", None)
            if isinstance(dialogues, list) and scene_idx < len(dialogues):
                dialogues[scene_idx] = changes["dialogue"]

        update_kwargs: dict = {"scenes": scenes}
        if "scene_prompt" in changes and isinstance(getattr(state, "scene_prompts", None), list):
            update_kwargs["scene_prompts"] = getattr(state, "scene_prompts")
        if "dialogue" in changes and isinstance(getattr(state, "scene_dialogues", None), list):
            update_kwargs["scene_dialogues"] = getattr(state, "scene_dialogues")
        if "narration_text" in changes:
            narrs = getattr(state, "narrations", None)
            if isinstance(narrs, list):
                if scene_idx < len(narrs):
                    narrs[scene_idx] = changes["narration_text"]
                elif len(narrs) == 1:
                    narrs[0] = changes["narration_text"]
                update_kwargs["narrations"] = narrs

        affects: list[str] = []
        if pro_prompt_changed:
            affects.extend(["该分镜视频", "最终成片"])
            scene_dir = tm.task_dir + os.sep + f"scene_{scene_idx}"
            for fname in ("video.mp4", "task_id", "last_frame.jpg", "thumb.jpg"):
                _remove_task_file(tm.task_dir, os.path.join(scene_dir, fname))
            scene.video_file = ""
            scene.video_id = ""
            scene.video_status = StepStatus.PENDING
            scene.status = StepStatus.PENDING
            if hasattr(state, "step_video_generation"):
                state.step_video_generation = StepStatus.PENDING
                update_kwargs["step_video_generation"] = StepStatus.PENDING
        if audio_changed:
            affects.extend(["配音", "字幕", "最终成片"])
            _reset_scene_audio_state(state, tm, update_kwargs, scene_idx)
        _reset_scene_final_state(state, update_kwargs)
        tm.update_state(**update_kwargs)
        logger.info(f"[SceneEdit] Task {task_id} scene {scene_idx} changed={list(changes)} snapshot={snap.get('version_id') if snap else '-'}")

    if regenerate:
        resume_result = await resume_task(task_id, request=request)
        return {
            "ok": True, "changed": True, "scene_idx": scene_idx,
            "version_created": snap.get("version_id") if snap else None,
            "affects": affects, "regenerate": True, "task": resume_result,
        }
    return {
        "ok": True, "changed": True, "scene_idx": scene_idx,
        "version_created": snap.get("version_id") if snap else None,
        "affects": affects, "regenerate": False,
    }


@router.post("/api/tasks/{task_id}/scenes/{scene_idx}/versions/{version_id}/restore")
async def restore_scene_version(task_id: str, scene_idx: int, version_id: str, request: Request):
    """回滚分镜到指定历史版本（自动先保存当前状态），并重新合成受影响产物。"""
    if scene_idx < 0:
        raise HTTPException(status_code=422, detail="scene_idx 不能为负数")
    try:
        body = await request.json()
    except Exception:
        body = {}
    rerun = bool(body.get("rerun", True)) if isinstance(body, dict) else True

    async with app_state.get_pipeline_lock(task_id):
        if task_id in app_state.active_pipelines:
            active = app_state.active_pipelines[task_id]
            stop_ev = getattr(active, "_stop_event", None)
            if stop_ev is None or not stop_ev.is_set():
                raise HTTPException(status_code=409, detail="任务正在运行，请先停止/暂停后再回滚分镜")
        dir_name = helpers.find_dir_name(task_id)
        tm = TaskManager(task_id, dir_name=dir_name)
        state = tm.load()
        if not state:
            raise HTTPException(status_code=404, detail="Task not found")
        ensure_task_access(state, request)
        scenes = getattr(state, "scenes", None) or []
        if scene_idx >= len(scenes):
            raise HTTPException(status_code=422, detail="scene_idx 超出当前分镜数量")
        from core.scene_versions import restore_scene, snapshot_scene
        snap_current = snapshot_scene(tm.task_dir, state, scene_idx, reason="before-restore")
        meta = restore_scene(tm.task_dir, state, scene_idx, version_id)
        if not meta:
            raise HTTPException(status_code=404, detail="历史版本不存在")

        update_kwargs: dict = {"scenes": scenes}
        if isinstance(getattr(state, "scene_prompts", None), list):
            update_kwargs["scene_prompts"] = state.scene_prompts
        if isinstance(getattr(state, "scene_dialogues", None), list):
            update_kwargs["scene_dialogues"] = state.scene_dialogues
        if isinstance(getattr(state, "narrations", None), list):
            update_kwargs["narrations"] = state.narrations
        restored_scene = scenes[scene_idx]
        restored_video = os.path.join(tm.task_dir, f"scene_{scene_idx}", "video.mp4")
        if not os.path.isfile(restored_video):
            restored_scene.video_status = StepStatus.PENDING
            restored_scene.video_file = ""
            if hasattr(state, "step_video_generation"):
                state.step_video_generation = StepStatus.PENDING
                update_kwargs["step_video_generation"] = StepStatus.PENDING
        # 恢复后重新配音/字幕/合成，确保与历史画面一致
        _reset_scene_audio_state(state, tm, update_kwargs, scene_idx)
        _reset_scene_final_state(state, update_kwargs)
        tm.update_state(**update_kwargs)
        logger.info(f"[SceneEdit] Task {task_id} scene {scene_idx} restored to {version_id}")

    if rerun:
        resume_result = await resume_task(task_id, request=request)
        return {"ok": True, "scene_idx": scene_idx, "restored_version": version_id,
                "previous_version": snap_current.get("version_id") if snap_current else None,
                "rerun": True, "task": resume_result}
    return {"ok": True, "scene_idx": scene_idx, "restored_version": version_id,
            "previous_version": snap_current.get("version_id") if snap_current else None,
            "rerun": False}


@router.post("/api/tasks/{task_id}/mode")
async def switch_task_mode(task_id: str, request: Request, mode: str = Form(...)):
    """运行时切换执行模式（v6.0 手动模式）。

    ``mode=manual``（自动变手动）：
        - simple / simple_image 无检查点，返回 400；
        - 复用现有 stop 链路挂起流水线（pipeline.stop() → 下一安全点
          PipelineShutdown 正常落盘），落盘 ``enabled=true`` +
          ``current_checkpoint=最近完成边界`` + ``status=PENDING``；
        - 恢复后保持手动模式，在下一个命中检查点再次暂停（不主动切回则一直是手动）。

    ``mode=auto``（手动变自动，**切换即继续**）：
        - 清空 ``pause_points``（永不暂停）；
        - 若任务正暂停在检查点 → 立即走现有 resume 继续跑完。

    Args:
        mode: "auto" | "manual"。
    """
    if mode not in ("auto", "manual"):
        raise HTTPException(status_code=422, detail="mode 必须为 auto 或 manual")

    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    mc = state.manual_config

    if mode == "manual":
        # simple / simple_image 无检查点，不支持手动模式（PRD §4.3）
        if state.task_type in (TaskType.SIMPLE, TaskType.IMAGE):
            raise HTTPException(status_code=400, detail="该任务类型不支持手动模式")

        # 幂等：已是手动模式且处于暂停态 → 直接返回
        if mc.enabled and state.status == StepStatus.PENDING and mc.current_checkpoint:
            return {"ok": True, "task_id": task_id, "mode": "manual",
                    "current_checkpoint": mc.current_checkpoint, "changed": False}

        # 复用 stop 链路挂起流水线（若正在运行/排队）
        if task_id in app_state.active_pipelines:
            app_state.active_pipelines[task_id].stop()
        elif task_id in app_state._queued_tasks:
            logger.info(f"[Mode] Task {task_id} queued, will skip on slot acquire")
        else:
            logger.info(f"[Mode] Task {task_id} not running, marking manual only")

        # 计算当前检查点边界 + 落盘
        checkpoint = compute_current_checkpoint(state)
        mc.enabled = True
        if not mc.pause_points:
            mc.pause_points = list(ALL_CHECKPOINTS)  # 默认全部检查点暂停
        mc.current_checkpoint = checkpoint
        tm.update_state(
            status=StepStatus.PENDING,
            manual_config=mc,
            current_step=checkpoint or state.current_step,
            current_status="awaiting_user",
            current_message=(
                f"已切换为手动模式，等待你在检查点 '{checkpoint}' 确认或修改产物"
                if checkpoint else "已切换为手动模式"
            ),
        )
        logger.info(f"[Mode] Task {task_id} switched to manual (checkpoint={checkpoint})")
        return {"ok": True, "task_id": task_id, "mode": "manual",
                "current_checkpoint": checkpoint, "changed": True}

    # ── mode == "auto"：手动变自动，切换即继续 ──
    was_paused = mc.enabled and state.status == StepStatus.PENDING and bool(mc.current_checkpoint)
    mc.pause_points = []
    mc.current_checkpoint = ""
    tm.update_state(
        manual_config=mc,
        current_status="resumed",
        current_message="已切换为自动模式",
    )
    logger.info(f"[Mode] Task {task_id} switched to auto (was_paused={was_paused})")

    if was_paused:
        # 切换即继续：立即走现有 resume 逻辑跑完
        return await resume_task(task_id, request=request)

    return {"ok": True, "task_id": task_id, "mode": "auto", "changed": True}


@router.post("/api/tasks/sweep")
async def sweep_stale_tasks_endpoint(request: Request, age_days: int = 7):
    """手动触发僵尸任务清理（仅本机或管理员可触发）。"""
    from web.security import require_local_or_admin
    require_local_or_admin(request)
    import asyncio
    import os as _os
    from core.artifacts import sweep_stale_tasks, sweep_stale_uploads

    # 活跃任务保护：目录名与任务 ID 一并排除，删除前排除而非删后过滤
    with app_state._active_pipelines_lock:
        active_pipelines = list(app_state.active_pipelines.values())
    exclude = set(app_state.active_pipelines.keys()) | set(app_state._queued_tasks)
    for p in active_pipelines:
        wd = getattr(p, "working_dir", "") or ""
        if wd:
            exclude.add(_os.path.basename(wd.rstrip("/\\")))
    age_days = min(max(int(age_days), 1), 365)
    result = await asyncio.to_thread(sweep_stale_tasks, age_days=age_days, exclude_names=exclude)
    upload_result = await asyncio.to_thread(sweep_stale_uploads, age_days=max(age_days, 7))
    logger.info(f"[Cleanup] Sweep finished: swept={result['swept']}, "
                f"protected={len(result['protected'])}, errors={len(result['errors'])}; "
                f"uploads_swept={len(upload_result['swept'])}")
    return {"ok": True, **result, "uploads": upload_result}


@router.get("/api/concurrency")
async def get_concurrency_status():
    """返回当前并发控制状态：已用权重、上限、排队任务列表。"""
    running_tasks = []
    for tid, pl in app_state.active_pipelines.items():
        if tid not in app_state._queued_tasks:
            # 真正在运行的（已获取信号量）
            running_tasks.append({
                "task_id": tid,
                "type": getattr(pl, '_task_type', 'unknown'),
            })

    queued = [
        {"task_id": tid, "weight": w}
        for tid, w in app_state._queued_tasks.items()
    ]

    semaphore = app_state.get_semaphore()
    return {
        "ok": True,
        "max_weight": semaphore.max_weight,
        "current_weight": semaphore.current,
        "utilization": round(semaphore.utilization, 2),
        "running_count": len(running_tasks),
        "queued_count": len(queued),
        "queued_tasks": queued,
        "rate_limit_per_min": app_state.get_rate_limit(),
        "task_weights": {k.value: v for k, v in app_state.TASK_TYPE_WEIGHTS.items()},
    }
