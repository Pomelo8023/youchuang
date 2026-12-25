"""视频下载 + 中间产物管理路由。"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse

from core.artifacts import (
    apply_cascade_plan,
    build_checkpoint_manifest,
    get_cascade_plan,
    list_artifacts,
    resolve_artifact,
    write_checkpoint_manifest,
)
from core.config import get_working_dir
from core.dependency_graph import get_dependency_graph
from core.path_security import UnsafePathError, safe_join
from core.task_manager import TaskManager
from models.task import StepStatus, TaskType

from web import app_state, helpers
from web.security import ensure_task_access, ensure_task_media_access

logger = logging.getLogger(__name__)

router = APIRouter(tags=["video", "artifacts"])

# 产物类别 → MIME 类型映射
_ARTIFACT_MEDIA_TYPES = {
    "image": "image/png",
    "video": "video/mp4",
    "audio": "audio/mpeg",
    "text": "text/plain; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "subtitle": "text/plain; charset=utf-8",
}


@router.get("/api/video/models/status")
async def video_models_status(request: Request):
    """探测视频模型当前是否可达（不创建任务），供创作台选择模型时展示。"""
    from web.security import client_ip, require_rate_limit
    require_rate_limit("model_probe", client_ip(request), 30, 60, "模型探测过于频繁，请稍后再试")
    from core.api.youchuang_video import probe_video_models
    try:
        return {"ok": True, **(await asyncio.to_thread(probe_video_models))}
    except Exception as e:
        logger.warning(f"[VideoModels] probe failed: {e}")
        return {"ok": False, "models": [], "detail": "检测失败，请稍后重试"}


@router.get("/api/video/{task_id}")
async def serve_video(task_id: str, request: Request):
    dir_name = helpers.find_dir_name(task_id)
    try:
        task_dir = safe_join(get_working_dir(), dir_name)
    except UnsafePathError:
        raise HTTPException(status_code=404, detail="Video not found")
    real_root = os.path.realpath(task_dir)
    video_path = os.path.join(task_dir, "final_video.mp4")
    state = TaskManager(task_id, dir_name=dir_name).load()
    if not state:
        # 无任务状态时无法核验归属，拒绝直接读取目录内成片
        raise HTTPException(status_code=404, detail="Video not found")
    ensure_task_media_access(state, request)
    # 若成片文件名不是默认 final_video.mp4，且位于任务目录内，则使用状态记录的真实路径
    recorded = getattr(state, "final_video_file", "") or ""
    if recorded:
        real_rec = os.path.realpath(recorded)
        if real_rec.startswith(real_root + os.sep) and os.path.isfile(real_rec):
            video_path = real_rec
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(video_path, media_type="video/mp4")


@router.get("/api/tasks/{task_id}/artifacts")
async def list_task_artifacts(task_id: str, request: Request):
    """列举任务的所有中间产物（含存在性检测）。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    artifacts = list_artifacts(state, tm.task_dir)
    return {
        "ok": True,
        "task_type": state.task_type.value,
        "task_status": state.status.value if state.status else "pending",
        "dir_name": dir_name,
        "artifacts": [
            {
                "artifact_id": a.artifact_id,
                "step_key": a.step_key,
                "label_key": a.label_key,
                "category": a.category,
                "scope": a.scope,
                "scope_index": a.scope_index,
                "exists": a.exists,
                "size": a.size,
                "deletable": a.deletable,
                # v5.x 产物规范前置：暴露相对路径 / 字段说明 / 预览 URL
                "file_relpath": a.file_relpath,
                "schema_hint": a.schema_hint,
                "preview_url": (
                    f"/api/tasks/{task_id}/artifacts/{a.artifact_id}/file"
                    if a.file_relpath else ""
                ),
            }
            for a in artifacts
        ],
    }


@router.get("/api/tasks/{task_id}/artifacts/{artifact_id}/file")
async def serve_artifact_file(task_id: str, artifact_id: str, request: Request):
    """安全地服务中间产物文件。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    artifact = resolve_artifact(artifact_id, state, tm.task_dir)
    if not artifact or not artifact.file_relpath:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if not artifact.exists:
        raise HTTPException(status_code=404, detail="Artifact file not found")

    abs_path = os.path.join(tm.task_dir, artifact.file_relpath)
    # 路径穿越防护
    real_task_dir = os.path.realpath(tm.task_dir)
    real_abs_path = os.path.realpath(abs_path)
    if not real_abs_path.startswith(real_task_dir + os.sep):
        raise HTTPException(status_code=403, detail="Access denied")

    media_type = _ARTIFACT_MEDIA_TYPES.get(artifact.category, "application/octet-stream")
    return FileResponse(real_abs_path, media_type=media_type)


@router.get("/api/tasks/{task_id}/manifest")
async def get_task_manifest(task_id: str, request: Request):
    """返回任务产物清单（manifest.json）。

    清单由流水线运行开始/结束时自动落盘；若不存在（如排队中或旧任务）
    则现场构建并写盘。包含结构化产物（path/schema_hint/preview_url）
    与通用文件树两部分，是 v6.0 手动模式 checkpoint 的数据基础。
    """
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    from core.artifacts import build_manifest, write_manifest

    manifest_path = os.path.join(tm.task_dir, "manifest.json")
    if not os.path.exists(manifest_path):
        write_manifest(state, tm.task_dir)
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        # 清单损坏/不可读 → 现场重建
        manifest = build_manifest(state, tm.task_dir)
    return {"ok": True, **manifest}


@router.get("/api/tasks/{task_id}/manifest.md")
async def get_task_manifest_md(task_id: str, request: Request):
    """返回任务目录说明文件 MANIFEST.md（供用户与外部 Agent 阅读）。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    from core.artifacts import write_manifest_md

    md_path = os.path.join(tm.task_dir, "MANIFEST.md")
    if not os.path.exists(md_path):
        write_manifest_md(state, tm.task_dir)
    if not os.path.exists(md_path):
        raise HTTPException(status_code=404, detail="Manifest not available")
    return FileResponse(md_path, media_type="text/markdown; charset=utf-8")


@router.get("/api/tasks/{task_id}/artifacts/{artifact_id}/cascade-preview")
async def preview_artifact_cascade(task_id: str, artifact_id: str, request: Request):
    """预览删除产物的级联计划（不执行删除）。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    artifact = resolve_artifact(artifact_id, state, tm.task_dir)
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    plan = get_cascade_plan(artifact_id, state, tm.task_dir)
    if not plan:
        raise HTTPException(status_code=400, detail="Cannot compute cascade plan")

    # 只返回存在的文件
    existing_files = []
    for f in plan.files_to_delete:
        abs_path = os.path.join(tm.task_dir, f)
        if os.path.exists(abs_path):
            existing_files.append(f)

    return {
        "ok": True,
        "artifact_id": artifact_id,
        "files_to_delete": existing_files,
        "steps_to_reset": plan.steps_to_reset,
    }


@router.delete("/api/tasks/{task_id}/artifacts/{artifact_id}")
async def delete_task_artifact(task_id: str, artifact_id: str, request: Request):
    """删除指定中间产物（含级联删除后续产物 + 状态回退）。"""
    # 运行中任务保护（已停止的 pipeline 允许删除产物）
    if task_id in app_state.active_pipelines:
        pipeline = app_state.active_pipelines[task_id]
        stop_ev = getattr(pipeline, "_stop_event", None)
        if stop_ev is None or not stop_ev.is_set():
            raise HTTPException(status_code=409, detail="Task is running, please stop it first")

    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    artifact = resolve_artifact(artifact_id, state, tm.task_dir)
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    plan = get_cascade_plan(artifact_id, state, tm.task_dir)
    if not plan:
        raise HTTPException(status_code=400, detail="Cannot compute cascade plan")

    # 1. 删除文件
    deleted_files = []
    real_task_dir = os.path.realpath(tm.task_dir)
    for f in plan.files_to_delete:
        abs_path = os.path.join(tm.task_dir, f)
        real_abs_path = os.path.realpath(abs_path)
        # 路径穿越防护
        if not real_abs_path.startswith(real_task_dir + os.sep):
            continue
        if os.path.exists(abs_path) and os.path.isfile(abs_path):
            try:
                os.remove(abs_path)
                deleted_files.append(f)
            except OSError as e:
                logger.warning(f"[Artifacts] Failed to delete {f}: {e}")

    # 2. 应用级联计划到 state
    update_kwargs = apply_cascade_plan(state, plan)

    # 3. 持久化
    tm.update_state(**update_kwargs)

    logger.info(
        f"[Artifacts] Deleted {len(deleted_files)} files for task {task_id}, "
        f"artifact={artifact_id}, reset_steps={plan.steps_to_reset}"
    )

    return {
        "ok": True,
        "deleted_files": deleted_files,
        "reset_steps": plan.steps_to_reset,
        "task_status": state.status.value if state.status else "pending",
    }


# 说明：DELETE /api/tasks/{task_id} 统一由 task_routes.delete_task 实现（本文件不再重复注册）。


# ═══════════════════════════════════════════════════════════════
# v6.0 手动模式：检查点 + 影响预计算 + 产物回填 + 确认/重生成
# ═══════════════════════════════════════════════════════════════


@router.get("/api/tasks/{task_id}/checkpoints")
async def list_task_checkpoints(task_id: str, request: Request):
    """返回任务按检查点分组的产物清单（checkpoint.json 数据）。

    供手动模式检查点等待页使用；若 checkpoint.json 未落盘则现场构建。
    """
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    ckpt_path = os.path.join(tm.task_dir, "checkpoint.json")
    if not os.path.exists(ckpt_path):
        write_checkpoint_manifest(state, tm.task_dir)
    try:
        with open(ckpt_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = build_checkpoint_manifest(state, tm.task_dir)

    # 补充当前检查点（实时读取状态，避免 checkpoint.json 过期）
    mc = getattr(state, "manual_config", None)
    data["current_checkpoint"] = (mc.current_checkpoint if mc else "") or ""
    return {"ok": True, **data}


@router.get("/api/tasks/{task_id}/checkpoints/{checkpoint}")
async def get_task_checkpoint(task_id: str, checkpoint: str, request: Request):
    """返回单个检查点的产物列表与状态。"""
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    data = build_checkpoint_manifest(state, tm.task_dir)
    groups = data.get("checkpoints", {})
    if checkpoint not in groups:
        raise HTTPException(status_code=404, detail=f"Checkpoint '{checkpoint}' not found")

    # 补产物绝对路径 + 任务目录（供通道 2/3 展示产物路径）
    group = groups[checkpoint]
    for a in group.get("artifacts", []):
        rel = a.get("path") or ""
        a["abs_path"] = os.path.join(tm.task_dir, rel) if rel else ""
    return {
        "ok": True,
        "checkpoint": checkpoint,
        "working_dir": tm.task_dir,
        **group,
    }


@router.get("/api/tasks/{task_id}/checkpoints/{checkpoint}/impact")
async def preview_checkpoint_impact(
    task_id: str,
    checkpoint: str,
    modified_artifact_ids: str = "",
    param_updates: str = "",
    request: Request = None,
):
    """影响预计算（PRD §4.5 / §5.2）：只计算不落盘。

    query 参数（JSON 字符串）：
        modified_artifact_ids: ["creative:script:scene_prompt"] 或 ["creative:video:2"]
        param_updates: {"resolution": "768x1152"}

    返回 ImpactPlan{affected, retained, steps_to_reset, affected_checkpoints}，
    供前端「修改前提示」弹窗展示将删除重跑的产物。
    """
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    try:
        modified = json.loads(modified_artifact_ids) if modified_artifact_ids else []
        params = json.loads(param_updates) if param_updates else None
    except ValueError:
        raise HTTPException(status_code=422, detail="modified_artifact_ids / param_updates 必须为 JSON")

    if not isinstance(modified, list):
        raise HTTPException(status_code=422, detail="modified_artifact_ids 必须为 JSON 数组")

    graph = get_dependency_graph(state.task_type)
    plan = graph.compute_impact(state, modified, params)
    return {"ok": True, "checkpoint": checkpoint, **plan.to_dict()}


@router.post("/api/tasks/{task_id}/artifacts/{artifact_id}/upload")
async def upload_task_artifact(
    task_id: str,
    artifact_id: str,
    request: Request,
    file: UploadFile = File(...),
):
    """覆盖回填产物（PRD §4.4 / 通道2）。

    仅允许在任务暂停（PENDING + current_checkpoint）或未运行时回填；
    写入前校验路径穿越 + 覆盖后落盘 manifest / checkpoint。
    """
    # 运行中保护
    if task_id in app_state.active_pipelines:
        pipeline = app_state.active_pipelines[task_id]
        stop_ev = getattr(pipeline, "_stop_event", None)
        if stop_ev is None or not stop_ev.is_set():
            raise HTTPException(status_code=409, detail="Task is running, please stop/pause it first")

    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    artifact = resolve_artifact(artifact_id, state, tm.task_dir)
    if not artifact or not artifact.file_relpath:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if not artifact.deletable:
        raise HTTPException(status_code=400, detail="Artifact is not editable")

    # 路径穿越防护
    real_task_dir = os.path.realpath(tm.task_dir)
    abs_path = os.path.join(tm.task_dir, artifact.file_relpath)
    real_abs_path = os.path.realpath(abs_path)
    if not real_abs_path.startswith(real_task_dir + os.sep):
        raise HTTPException(status_code=403, detail="Access denied")

    os.makedirs(os.path.dirname(real_abs_path), exist_ok=True)

    # 分块流式落盘 + 放入线程池：避免把最大 50MB 的整文件读进内存，也不阻塞事件循环
    def _save_upload() -> int:
        file.file.seek(0)
        with open(real_abs_path, "wb") as f_out:
            shutil.copyfileobj(file.file, f_out, length=1024 * 1024)
        return os.path.getsize(real_abs_path)

    size = await asyncio.to_thread(_save_upload)

    # 标记脏：记录回填产物 id（手动模式）
    mc = getattr(state, "manual_config", None)
    if mc is not None:
        if artifact_id not in mc.modified_artifacts:
            mc.modified_artifacts.append(artifact_id)
        tm.update_state(manual_config=mc)

    # 刷新清单
    write_checkpoint_manifest(state, tm.task_dir)

    logger.info("[Artifacts] Uploaded %s for task %s (%d bytes)", artifact_id, task_id, size)
    return {"ok": True, "artifact_id": artifact_id, "size": size}


@router.post("/api/tasks/{task_id}/checkpoints/{checkpoint}/approve")
async def approve_checkpoint(task_id: str, checkpoint: str, request: Request,
                             modified_artifact_ids: str = Form(""),
                             param_updates: str = Form(""),
                             confirmed: bool = Form(False)):
    """确认产物并继续（PRD §5.2）。

    - 不传 ``confirmed``（或 false）：仅计算影响计划返回，不落盘（等价 impact 预计算）。
    - ``confirmed=true``：落盘删除受影响产物 + 重置步骤 + 标记检查点已确认，
      然后走现有 resume 恢复执行。
    """
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    try:
        modified = json.loads(modified_artifact_ids) if modified_artifact_ids else []
        params = json.loads(param_updates) if param_updates else None
    except ValueError:
        raise HTTPException(status_code=422, detail="modified_artifact_ids / param_updates 必须为 JSON")

    graph = get_dependency_graph(state.task_type)
    plan = graph.compute_impact(state, modified, params)

    if not confirmed:
        # 仅预计算返回，不落盘（前端可据此展示"修改前提示"弹窗）
        return {"ok": True, "checkpoint": checkpoint, "confirmed": False, **plan.to_dict()}

    # ── 确认落盘 ──
    # 1. 删除受影响产物文件 + 应用级联计划到 state
    deleted_files: list[str] = []
    real_task_dir = os.path.realpath(tm.task_dir)
    for aid in plan.affected:
        artifact = resolve_artifact(aid, state, tm.task_dir)
        if artifact and artifact.file_relpath:
            abs_path = os.path.join(tm.task_dir, artifact.file_relpath)
            real_abs_path = os.path.realpath(abs_path)
            if real_abs_path.startswith(real_task_dir + os.sep) and os.path.exists(abs_path) and os.path.isfile(abs_path):
                try:
                    os.remove(abs_path)
                    deleted_files.append(artifact.file_relpath)
                except OSError as e:
                    logger.warning("[Artifacts] Failed to delete %s: %s", artifact.file_relpath, e)

    # 2. 重置受影响步骤状态 + 任务置 PENDING
    update_kwargs: dict = {}
    for step_field in plan.steps_to_reset:
        if hasattr(state, step_field):
            setattr(state, step_field, StepStatus.PENDING)
            update_kwargs[step_field] = StepStatus.PENDING

    # 3. 标记检查点已确认 + 清空 current_checkpoint
    mc = getattr(state, "manual_config", None)
    if mc is not None:
        if checkpoint not in mc.approved_checkpoints:
            mc.approved_checkpoints.append(checkpoint)
        mc.current_checkpoint = ""
        if modified:
            for m in modified:
                if m not in mc.modified_artifacts:
                    mc.modified_artifacts.append(m)
        update_kwargs["manual_config"] = mc
    update_kwargs["status"] = StepStatus.PENDING
    state.status = StepStatus.PENDING

    # 4. 持久化
    tm.update_state(**update_kwargs)

    # 5. 刷新清单
    write_checkpoint_manifest(state, tm.task_dir)

    logger.info(
        "[Approve] Task %s checkpoint '%s' approved, deleted=%d, reset=%s",
        task_id, checkpoint, len(deleted_files), plan.steps_to_reset,
    )

    # 6. 走现有 resume 恢复执行
    from web.routes.task_routes import resume_task

    return await resume_task(task_id, request=request)


@router.post("/api/tasks/{task_id}/checkpoints/{checkpoint}/regen")
async def regen_checkpoint(task_id: str, checkpoint: str, request: Request):
    """重新生成当前检查点（PRD §5.2）。

    等价于 approve(modified_artifact_ids=[该检查点全部产物], confirmed=true)：
    重置本检查点全部产物 + 下游，然后 resume 重新生成。
    """
    dir_name = helpers.find_dir_name(task_id)
    tm = TaskManager(task_id, dir_name=dir_name)
    state = tm.load()
    if not state:
        raise HTTPException(status_code=404, detail="Task not found")
    ensure_task_access(state, request)

    data = build_checkpoint_manifest(state, tm.task_dir)
    groups = data.get("checkpoints", {})
    if checkpoint not in groups:
        raise HTTPException(status_code=404, detail=f"Checkpoint '{checkpoint}' not found")

    # 该检查点全部产物 id
    modified = [a["artifact_id"] for a in groups[checkpoint]["artifacts"]]
    return await approve_checkpoint(
        task_id, checkpoint,
        modified_artifact_ids=json.dumps(modified),
        param_updates="",
        confirmed=True,
        request=request,
    )
