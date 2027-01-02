"""任务创建路由：simple / creative / manuscript / poetry / anchor / story + 向后兼容旧端点。"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from core.config import API_KEY_MISSING_MSG, DURATION_FRAME_MAP, get_video_api_key
from core.pipelines import ALL_CHECKPOINTS
from core.pipelines.poetry_video import POETRY_SUBTITLE_STYLE
from core.screenwriter import build_poetry_scene_prompt
from core.task_manager import TaskManager
from models.task import (
    AnchorVideoTask,
    AudioConfig,
    CreativeVideoTask,
    ManualConfig,
    ManuscriptVideoTask,
    PoetryVideoTask,
    SimpleVideoTask,
    SubtitleConfig,
    SubtitleStyle,
    TaskType,
    VideoMode,
)

from web import app_state, deps, helpers
from web.prompts.templates import (
    VIDEO_STABILITY_TAGS,
)

logger = logging.getLogger(__name__)
make_task_display_name = helpers.make_task_display_name

router = APIRouter(tags=["task-creation"])


def _seconds_to_num_frames(seconds: int, frame_rate: int = 24) -> int:
    target = seconds * frame_rate
    n = round((target - 1) / 8)
    n = max(0, min(n, 55))
    return n * 8 + 1


def _parse_scene_durations_json(scene_durations_json: str) -> list:
    try:
        scene_durations = json.loads(scene_durations_json)
        if not isinstance(scene_durations, list):
            raise ValueError("not a list")
    except Exception:
        raise HTTPException(status_code=422, detail="scene_durations_json 必须为 JSON 数组")
    for i, d in enumerate(scene_durations):
        if not isinstance(d, (int, float)) or d < 2 or d > 30:
            raise HTTPException(status_code=422, detail=f"场景 {i+1} 时长范围 2-30 秒")
    return scene_durations


def _build_manual_config(execution_mode: str, pause_points: str) -> ManualConfig:
    if execution_mode not in ("auto", "manual"):
        raise HTTPException(status_code=422, detail="execution_mode 必须为 auto 或 manual")
    if execution_mode == "auto":
        return ManualConfig()

    try:
        points = json.loads(pause_points) if pause_points else []
    except Exception:
        raise HTTPException(status_code=422, detail="pause_points 必须为 JSON 数组")
    if not isinstance(points, list):
        raise HTTPException(status_code=422, detail="pause_points 必须为 JSON 数组")

    valid = set(ALL_CHECKPOINTS)
    invalid = [p for p in points if p not in valid]
    if invalid:
        raise HTTPException(status_code=422, detail=f"非法暂停点: {invalid}，可选: {ALL_CHECKPOINTS}")
    return ManualConfig(enabled=True, pause_points=points or list(ALL_CHECKPOINTS))


def _build_subtitle_config(
    subtitle_enabled: bool,
    subtitle_style_mode: str,
    subtitle_style_hints: str,
    subtitle_font: str,
    subtitle_color: str,
    subtitle_fontsize: int,
    subtitle_position: str,
    subtitle_stroke_color: str,
    subtitle_stroke_width: int,
    subtitle_bg_color: str,
) -> SubtitleConfig:
    subtitle_style = SubtitleStyle(
        font=subtitle_font,
        color=subtitle_color,
        fontsize=subtitle_fontsize,
        position=helpers._build_position(subtitle_position),
        stroke_color=subtitle_stroke_color,
        stroke_width=subtitle_stroke_width,
        bg_color=helpers._parse_bg_color(subtitle_bg_color),
        style_mode=subtitle_style_mode,
        style_hints=subtitle_style_hints,
    )
    return SubtitleConfig(enabled=subtitle_enabled, style=subtitle_style)


# 允许上传的图片扩展名白名单
_ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
# 单文件最大 20MB（2G 服务器限制）
_MAX_UPLOAD_SIZE = 20 * 1024 * 1024


async def _save_upload_file(upload: UploadFile, upload_dir: str, prefix: str) -> str:
    """安全保存上传文件：验证扩展名 + 大小限制 + 随机文件名。"""
    ext = (os.path.splitext(upload.filename or "")[1] or ".png").lower()
    if ext not in _ALLOWED_IMAGE_EXTS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}，仅支持 {', '.join(sorted(_ALLOWED_IMAGE_EXTS))}")
    os.makedirs(upload_dir, exist_ok=True)
    import uuid as _uuid
    safe_prefix = f"{prefix}_{_uuid.uuid4().hex[:8]}"
    upload_path = os.path.join(upload_dir, f"{safe_prefix}{ext}")
    # 分块流式写入：超出上限立即中止并清理半成品，避免整文件读入内存
    saved_size = 0
    try:
        with open(upload_path, "wb") as f:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                saved_size += len(chunk)
                if saved_size > _MAX_UPLOAD_SIZE:
                    raise HTTPException(status_code=413, detail=f"文件过大，最大支持 {_MAX_UPLOAD_SIZE // 1024 // 1024}MB")
                f.write(chunk)
    except HTTPException:
        try:
            os.remove(upload_path)
        except OSError:
            pass
        raise
    return upload_path


@router.post("/api/tasks/simple")
async def create_simple_task(
    request: Request,
    prompt: str = Form(...),
    creative_name: str = Form(""),
    mode: str = Form("t2v"),
    duration: int = Form(5),
    video_width: int = Form(768),
    video_height: int = Form(1152),
    seed: Optional[int] = Form(None),
    negative_prompt: Optional[str] = Form(None),
    system_prompt: str = Form(""),
    reference_image: UploadFile = File(None),
    end_frame_image: UploadFile = File(None),
    model: str = Form(""),
    model_mode: str = Form(""),
    seconds: str = Form(""),
    aspect_ratio: str = Form(""),
    images: List[UploadFile] = File(None),
    first_frame: UploadFile = File(None),
    last_frame: UploadFile = File(None),
):
    """创建简单视频任务（类型 1）。同时兼容 2.5 Flash 的 reference/keyframe 模式。"""
    from web.security import enforce_task_creation_policy
    enforce_task_creation_policy(request)
    api_key = get_video_api_key()

    # ── 模型选择：用户在创作台选的任务级选择优先，未传才回落到设置页配置 ──
    from core.config import MODEL_CATALOG_IDS, get_selected_models
    from core.api.youchuang_video import normalize_model_mode
    cfg_model = (get_selected_models().get("video") or "").strip()
    form_model = (model or "").strip()
    if form_model == "agnes-video-2.0":
        form_model = "agnes-video-v2.0"
    # 旧前端只传 model 不传 model_mode：2.0 视为“只用 2.0”，2.5 视为默认智能模式
    if not (model_mode or "").strip():
        model_mode = "only20" if "v2.0" in form_model else "smart"
    model_mode = normalize_model_mode(model_mode)
    def _is_valid_video_model(m: str) -> bool:
        # Agnes 官方模型必须在目录内；非 agnes- 前缀视为第三方网关模型（如 Infistar）
        return bool(m) and (m in MODEL_CATALOG_IDS.get("video", []) or not m.startswith("agnes-"))

    if _is_valid_video_model(form_model):
        model = form_model
    elif _is_valid_video_model(cfg_model):
        model = cfg_model
    else:
        model = "agnes-video-2.5-flash"
    # 白名单校验（防御性兜底）
    if not _is_valid_video_model(model):
        model = MODEL_CATALOG_IDS["video"][-1]

    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)


    # 2.5 Flash 的模式值：text / reference / keyframe；2.0 兼容 t2v / i2v / ti2vid / keyframes
    raw_mode = (mode or "t2v").strip().lower()
    _ALLOWED_RAW_MODES = {"text", "t2v", "reference", "i2v", "ti2vid", "keyframe", "keyframes"}
    if raw_mode not in _ALLOWED_RAW_MODES:
        raise HTTPException(status_code=422, detail=f"mode 必须为 {sorted(_ALLOWED_RAW_MODES)} 之一")
    is_external_model = not model.startswith("agnes-")
    is_flash = ("2.5" in model) and not is_external_model
    from core.model_capabilities import clamp_duration, clamp_mode, normalize_ratio
    if is_flash or is_external_model:
        mode = {"t2v": "text", "i2v": "reference", "ti2vid": "reference", "keyframes": "keyframe"}.get(raw_mode, raw_mode)
    else:
        mode = {"text": "t2v", "reference": "i2v", "keyframe": "keyframes"}.get(raw_mode, raw_mode)
    mode = clamp_mode(model, mode)
    if len(prompt) > 5000:
        raise HTTPException(status_code=422, detail="prompt 最多 5000 字符")

    original_prompt = prompt

    # 查描述库：用户输入优先
    from web.prompts.object_features import get_description, OBJECT_DESCRIPTIONS
    description = get_description(original_prompt)
    object_name = None
    for key in OBJECT_DESCRIPTIONS:
        if key in original_prompt:
            object_name = key
            break
    if object_name:
        stability_prompt = prompt
    elif description:
        stability_prompt = f"{prompt}，{description}"
    else:
        stability_prompt = prompt
    negative_prompt = None

    # 默认写实风格
    import random as _random
    _style_keywords = ["卡通", "动漫", "动画", "水墨", "油画", "赛博", "国风", "宫崎骏", "治愈", "极简", "3D", "复古", "日系", "暗黑"]
    _has_style = any(k in stability_prompt for k in _style_keywords)
    if not _has_style:
        stability_prompt = f"{stability_prompt}, photorealistic, cinematic, real footage"

    # 保留前端传入的 seed（用户可复现同一结果）；未传时才随机生成
    if seed is None:
        seed = _random.randint(1, 999999)

    # 从请求头解析用户名
    from web.security import get_request_username
    user_id = get_request_username(request)

    task_id = uuid.uuid4().hex[:12]
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    if is_flash or is_external_model:
        # 2.5 Flash / 第三方网关：视频模式用 text/reference/keyframe，用 seconds + aspect_ratio
        video_mode = VideoMode.T2V
        if mode == "reference":
            video_mode = VideoMode.I2V
        elif mode == "keyframe":
            video_mode = VideoMode.KEYFRAMES

        if seconds:
            try:
                duration = int(seconds)
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail="seconds 必须为整数")
        from core.model_capabilities import get_video_capabilities
        allowed_durations = get_video_capabilities(model).get("durations") or [5, 10, 15, 18, 20]
        if duration not in allowed_durations:
            raise HTTPException(status_code=422, detail=f"duration 必须为 {allowed_durations} 之一")

        if aspect_ratio:
            aspect_ratio = normalize_ratio(model, aspect_ratio)
            ratio_map = {
                "21:9": (1680, 720),
                "16:9": (1280, 720),
                "4:3": (960, 720),
                "1:1": (720, 720),
                "3:4": (720, 960),
                "9:16": (720, 1280),
            }
            w, h = ratio_map.get(aspect_ratio, (720, 1280))
            video_width = w
            video_height = h
    else:
        from core.model_capabilities import get_video_capabilities
        allowed_durations = get_video_capabilities(model).get("durations") or [5, 10]
        if duration not in allowed_durations:
            raise HTTPException(status_code=422, detail=f"duration 必须为 {allowed_durations} 之一")
        video_mode = VideoMode.T2V
        if mode in ("reference", "i2v", "ti2vid"):
            video_mode = VideoMode.I2V if mode in ("reference", "i2v") else VideoMode.TI2VID
        elif mode in ("keyframe", "keyframes"):
            video_mode = VideoMode.KEYFRAMES

    state = SimpleVideoTask(
        task_id=task_id,
        user_id=user_id,
        creative_name=make_task_display_name(creative_name or original_prompt, fallback=f"video_{task_id}"),
        prompt=stability_prompt,
        mode=video_mode,
        duration=duration,
        video_width=video_width,
        video_height=video_height,
        seed=seed,
        negative_prompt=negative_prompt,
        system_prompt=system_prompt,
        video_model=model,
        video_model_mode=model_mode,
    )

    upload_dir = helpers.get_upload_dir()

    # 保存 2.5 Flash 的多参考图 / 首尾帧
    if images:
        saved_images = []
        for idx, img_file in enumerate(images):
            if img_file and img_file.filename:
                saved_images.append(await _save_upload_file(img_file, upload_dir, f"{task_id}_img_{idx}"))
        if saved_images:
            state.scene_reference_images = saved_images

    if first_frame and first_frame.filename:
        state.reference_image = await _save_upload_file(first_frame, upload_dir, f"{task_id}_first")

    if last_frame and last_frame.filename:
        state.end_frame_image = await _save_upload_file(last_frame, upload_dir, f"{task_id}_last")

    if reference_image and reference_image.filename:
        state.reference_image = await _save_upload_file(reference_image, upload_dir, f"{task_id}_ref")
    if end_frame_image and end_frame_image.filename:
        state.end_frame_image = await _save_upload_file(end_frame_image, upload_dir, f"{task_id}_end")

    pipeline = deps.create_pipeline_for_type(TaskType.SIMPLE, api_key, task_id, dir_name, model_override=model, model_mode=model_mode)
    app_state.active_pipelines[task_id] = pipeline

    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)
    deps.mark_task_queued(tm)
    app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    logger.info(f"[Simple] Task created: {task_id}")
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/creative")
async def create_creative_task(
    request: Request,
    idea: str = Form(...),
    creative_name: str = Form(""),
    style: str = Form("电影质感写实风格"),
    chaining_mode: str = Form("keyframes"),
    video_width: int = Form(768),
    video_height: int = Form(1152),
    duration_source: str = Form("manual"),
    scene_count: int = Form(3),
    uniform_duration: bool = Form(True),
    scene_durations_json: str = Form("[5,5,5]"),
    scene_prompts_json: str = Form("[]"),
    reference_image: UploadFile = File(None),
    end_frame_images: List[UploadFile] = File(None),
    scene_reference_images: List[UploadFile] = File(None),
    use_custom_end_frames: bool = Form(False),
    generate_end_frames_from_ref: bool = Form(True),
    audio_enabled: bool = Form(False),
    audio_voice: str = Form("zh-CN-XiaoxiaoNeural"),
    audio_rate: str = Form("+0%"),
    audio_lang: str = Form(""),
    subtitle_enabled: bool = Form(True),
    subtitle_style_mode: str = Form("fixed"),
    subtitle_style_hints: str = Form(""),
    subtitle_font: str = Form("STHeitiMedium.ttc"),
    subtitle_color: str = Form("white"),
    subtitle_fontsize: int = Form(48),
    subtitle_position: str = Form("bottom"),
    subtitle_stroke_color: str = Form("black"),
    subtitle_stroke_width: int = Form(2),
    subtitle_bg_color: str = Form("none"),
    execution_mode: str = Form("auto"),
    pause_points: str = Form(""),
    chain_frames: str = Form("0"),
    scene_pro_options_json: str = Form("[]"),
    character_ref_images: List[UploadFile] = File(None),
    scene_ref_image: UploadFile = File(None),
    scene_chain_enabled_json: str = Form("[]"),
    scene_dialogues_json: str = Form("[]"),
    scene_voices_json: str = Form("[]"),
):
    """创建创意长视频任务（类型 2）。"""
    from web.security import enforce_task_creation_policy
    enforce_task_creation_policy(request)
    api_key = get_video_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    if audio_enabled:
        helpers._validate_voice_compat(audio_voice, audio_lang or "zh")

    if len(idea) > 10000:
        raise HTTPException(status_code=422, detail="idea 最多 10000 字符")
    if duration_source not in ("manual", "prompt"):
        raise HTTPException(status_code=422, detail="duration_source 必须为 manual 或 prompt")
    if duration_source == "manual":
        if scene_count < 1 or scene_count > 30:
            raise HTTPException(status_code=422, detail="scene_count 范围 1-30")
        scene_durations = _parse_scene_durations_json(scene_durations_json)
    else:
        scene_durations = []

    try:
        scene_prompts = json.loads(scene_prompts_json)
        if not isinstance(scene_prompts, list):
            raise ValueError('not a list')
        scene_prompts = [str(p) for p in scene_prompts]
    except Exception:
        scene_prompts = []

    # 解析分镜专业镜头选项
    try:
        scene_pro_options = json.loads(scene_pro_options_json)
        if not isinstance(scene_pro_options, list):
            scene_pro_options = []
    except Exception:
        scene_pro_options = []
    # 解析分镜级链式开关
    try:
        scene_chain_enabled = json.loads(scene_chain_enabled_json)
        if not isinstance(scene_chain_enabled, list):
            scene_chain_enabled = []
    except Exception:
        scene_chain_enabled = []


    # 解析分镜台词（一键短剧模式）
    try:
        scene_dialogues = json.loads(scene_dialogues_json)
        if not isinstance(scene_dialogues, list):
            scene_dialogues = []
        scene_dialogues = [str(d) for d in scene_dialogues]
    except Exception:
        scene_dialogues = []

    # 解析分镜音色
    try:
        scene_voices = json.loads(scene_voices_json)
        if not isinstance(scene_voices, list):
            scene_voices = []
        scene_voices = [str(v) for v in scene_voices]
    except Exception:
        scene_voices = []
    # 链式收尾帧：chain_frames=1 时使用 ti2vid 链式模式
    if chain_frames == "1":
        chaining_mode = "ti2vid"

    from web.security import get_request_username
    user_id = get_request_username(request)

    task_id = uuid.uuid4().hex[:12]
    name = creative_name.strip() if creative_name else f"video_{task_id}"
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    audio_config = AudioConfig(enabled=audio_enabled, voice=audio_voice, rate=audio_rate)
    subtitle_config = _build_subtitle_config(
        subtitle_enabled, subtitle_style_mode, subtitle_style_hints,
        subtitle_font, subtitle_color, subtitle_fontsize, subtitle_position,
        subtitle_stroke_color, subtitle_stroke_width, subtitle_bg_color,
    )

    state = CreativeVideoTask(
        task_id=task_id,
        user_id=user_id,
        creative_name=name,
        idea=idea,
        style=style,
        chaining_mode=chaining_mode,
        video_width=video_width,
        video_height=video_height,
        video_duration=5,
        duration_source=duration_source,
        scene_count=scene_count,
        uniform_duration=uniform_duration,
        scene_durations=scene_durations,
        use_custom_end_frames=use_custom_end_frames,
        generate_end_frames_from_ref=generate_end_frames_from_ref,
        scene_prompts=scene_prompts,
        scene_pro_options=scene_pro_options,
        scene_chain_enabled=scene_chain_enabled,
        scene_dialogues=scene_dialogues,
        scene_voices=scene_voices,
        audio_config=audio_config,
        subtitle_config=subtitle_config,
        manual_config=_build_manual_config(execution_mode, pause_points),
    )

    upload_dir = helpers.get_upload_dir()
    if reference_image and reference_image.filename:
        state.reference_image = await _save_upload_file(reference_image, upload_dir, f"{task_id}_ref")

    if character_ref_images:
        saved_char_refs = []
        for idx, cr_file in enumerate(character_ref_images):
            if cr_file and cr_file.filename:
                saved_char_refs.append(await _save_upload_file(cr_file, upload_dir, f"{task_id}_char_{idx}"))
        if saved_char_refs:
            state.character_ref_images = saved_char_refs

    if scene_ref_image and scene_ref_image.filename:
        state.scene_ref_image = await _save_upload_file(scene_ref_image, upload_dir, f"{task_id}_scene_ref")

    if use_custom_end_frames and end_frame_images:
        saved_paths = []
        for idx, ef_file in enumerate(end_frame_images):
            if ef_file and ef_file.filename:
                saved_paths.append(await _save_upload_file(ef_file, upload_dir, f"{task_id}_end_{idx}"))
        if saved_paths:
            state.end_frame_images = saved_paths

    if scene_reference_images:
        saved_scene_refs = []
        for idx, sref_file in enumerate(scene_reference_images):
            if sref_file and sref_file.filename:
                saved_scene_refs.append(await _save_upload_file(sref_file, upload_dir, f"{task_id}_scene_{idx}"))
        if saved_scene_refs:
            state.scene_reference_images = saved_scene_refs

    pipeline = deps.create_pipeline_for_type(TaskType.CREATIVE, api_key, task_id, dir_name)
    app_state.active_pipelines[task_id] = pipeline

    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)
    deps.mark_task_queued(tm)
    app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    logger.info(f"[Creative] Task created: {task_id}")
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/manuscript")
async def create_manuscript_task(
    request: Request,
    manuscript_text: str = Form(...),
    creative_name: str = Form(""),
    video_width: int = Form(768),
    video_height: int = Form(1152),
    video_duration: int = Form(10),
    audio_enabled: bool = Form(True),
    audio_voice: str = Form("zh-CN-XiaoxiaoNeural"),
    audio_rate: str = Form("+0%"),
    audio_lang: str = Form(""),
    subtitle_enabled: bool = Form(True),
    subtitle_style_mode: str = Form("fixed"),
    subtitle_style_hints: str = Form(""),
    subtitle_font: str = Form("STHeitiMedium.ttc"),
    subtitle_color: str = Form("white"),
    subtitle_fontsize: int = Form(48),
    subtitle_position: str = Form("bottom"),
    subtitle_stroke_color: str = Form("black"),
    subtitle_stroke_width: int = Form(2),
    subtitle_bg_color: str = Form("none"),
    execution_mode: str = Form("auto"),
    pause_points: str = Form(""),
    character_ref_image: UploadFile = File(None),
):
    """创建稿件长视频任务（类型 3）。"""
    from web.security import enforce_task_creation_policy
    enforce_task_creation_policy(request)
    api_key = get_video_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    if not manuscript_text.strip():
        raise HTTPException(status_code=400, detail="稿件内容不能为空")
    if len(manuscript_text) > 50000:
        raise HTTPException(status_code=422, detail="稿件文本最多 50000 字符")

    if audio_enabled:
        helpers._validate_voice_compat(audio_voice, audio_lang or "zh", text=manuscript_text)

    from web.security import get_request_username
    user_id = get_request_username(request)

    task_id = uuid.uuid4().hex[:12]
    name = creative_name.strip() if creative_name else f"manuscript_{task_id}"
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    audio_config = AudioConfig(enabled=audio_enabled, voice=audio_voice, rate=audio_rate)
    subtitle_config = _build_subtitle_config(
        subtitle_enabled, subtitle_style_mode, subtitle_style_hints,
        subtitle_font, subtitle_color, subtitle_fontsize, subtitle_position,
        subtitle_stroke_color, subtitle_stroke_width, subtitle_bg_color,
    )

    # 全局角色定妆照
    char_ref_path = ""
    if character_ref_image and character_ref_image.filename:
        upload_dir = helpers.get_upload_dir()
        char_ref_path = await _save_upload_file(character_ref_image, upload_dir, f"{task_id}_char")

    state = ManuscriptVideoTask(
        task_id=task_id,
        user_id=user_id,
        creative_name=name,
        manuscript_text=manuscript_text.strip(),
        video_width=video_width,
        video_height=video_height,
        video_duration=video_duration,
        audio_config=audio_config,
        subtitle_config=subtitle_config,
        manual_config=_build_manual_config(execution_mode, pause_points),
        character_ref_image=char_ref_path,
    )

    pipeline = deps.create_pipeline_for_type(TaskType.MANUSCRIPT, api_key, task_id, dir_name)
    app_state.active_pipelines[task_id] = pipeline

    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)
    deps.mark_task_queued(tm)
    app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    logger.info(f"[Manuscript] Task created: {task_id}")
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/poetry")
async def create_poetry_task(
    request: Request,
    poem_text: str = Form(...),
    creative_name: str = Form(""),
    user_scene_prompts_json: str = Form("[]"),
    style: str = Form("电影质感写实风格"),
    video_width: int = Form(768),
    video_height: int = Form(1152),
    video_duration: int = Form(30),
    duration_source: str = Form("manual"),
    scene_count: int = Form(3),
    uniform_duration: bool = Form(True),
    scene_durations_json: str = Form("[5,5,5]"),
    audio_enabled: bool = Form(True),
    audio_voice: str = Form("zh-CN-XiaoxiaoNeural"),
    audio_rate: str = Form("-15%"),
    audio_lang: str = Form(""),
    subtitle_enabled: bool = Form(True),
    execution_mode: str = Form("auto"),
    pause_points: str = Form(""),
    character_ref_image: UploadFile = File(None),
):
    """创建诗词视频任务（类型 6）。"""
    from web.security import enforce_task_creation_policy
    enforce_task_creation_policy(request)
    api_key = get_video_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    if audio_enabled:
        helpers._validate_voice_compat(audio_voice, audio_lang or "zh")

    if not poem_text.strip():
        raise HTTPException(status_code=400, detail="古诗原文不能为空")
    if len(poem_text) > 2000:
        raise HTTPException(status_code=422, detail="古诗原文最多 2000 字符")
    if video_duration < 5 or video_duration > 300:
        raise HTTPException(status_code=422, detail="video_duration 范围 5-300 秒")
    if duration_source not in ("manual", "prompt"):
        raise HTTPException(status_code=422, detail="duration_source 必须为 manual 或 prompt")
    if duration_source == "manual":
        if scene_count < 1 or scene_count > 30:
            raise HTTPException(status_code=422, detail="scene_count 范围 1-30")
        scene_durations = _parse_scene_durations_json(scene_durations_json)
    else:
        scene_durations = []

    try:
        user_scene_prompts = json.loads(user_scene_prompts_json)
        if not isinstance(user_scene_prompts, list):
            raise ValueError("not a list")
        user_scene_prompts = [str(p) for p in user_scene_prompts]
    except Exception:
        raise HTTPException(status_code=422, detail="user_scene_prompts_json 必须为 JSON 数组")

    from web.security import get_request_username
    user_id = get_request_username(request)

    task_id = uuid.uuid4().hex[:12]
    name = creative_name.strip() if creative_name else f"poetry_{task_id}"
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    audio_config = AudioConfig(enabled=audio_enabled, voice=audio_voice, rate=audio_rate)
    subtitle_config = SubtitleConfig(enabled=subtitle_enabled, style=POETRY_SUBTITLE_STYLE)

    # 全局角色定妆照：所有镜头都拿它当参考，保证多镜头人物长相一致
    char_ref_path = ""
    if character_ref_image and character_ref_image.filename:
        upload_dir = helpers.get_upload_dir()
        char_ref_path = await _save_upload_file(character_ref_image, upload_dir, f"{task_id}_char")

    state = PoetryVideoTask(
        task_id=task_id,
        user_id=user_id,
        creative_name=name,
        poem_text=poem_text.strip(),
        user_scene_prompts=user_scene_prompts,
        style=style.strip() or "电影质感写实风格",
        video_width=video_width,
        video_height=video_height,
        video_duration=video_duration,
        duration_source=duration_source,
        scene_count=scene_count,
        uniform_duration=uniform_duration,
        scene_durations=scene_durations,
        audio_config=audio_config,
        subtitle_config=subtitle_config,
        manual_config=_build_manual_config(execution_mode, pause_points),
        character_ref_image=char_ref_path,
    )

    pipeline = deps.create_pipeline_for_type(TaskType.POETRY, api_key, task_id, dir_name)
    app_state.active_pipelines[task_id] = pipeline

    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)
    deps.mark_task_queued(tm)
    app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    logger.info(f"[Poetry] Task created: {task_id}")
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks/anchor")
async def create_anchor_task(
    request: Request,
    anchor_prompt: str = Form(""),
    anchor_reference_image: UploadFile = File(None),
    script_text: str = Form(...),
    audio_source: str = Form("post_stitch"),
    video_width: int = Form(768),
    video_height: int = Form(1344),
    audio_enabled: bool = Form(True),
    audio_voice: str = Form("zh-CN-XiaoxiaoNeural"),
    audio_rate: str = Form("+0%"),
    audio_lang: str = Form(""),
    subtitle_enabled: bool = Form(True),
    subtitle_style_mode: str = Form("fixed"),
    subtitle_style_hints: str = Form(""),
    subtitle_font: str = Form("STHeitiMedium.ttc"),
    subtitle_color: str = Form("white"),
    subtitle_fontsize: int = Form(42),
    subtitle_position: str = Form("bottom"),
    subtitle_stroke_color: str = Form("black"),
    subtitle_stroke_width: int = Form(2),
    subtitle_bg_color: str = Form("none"),
    execution_mode: str = Form("auto"),
    pause_points: str = Form(""),
):
    """创建数字人口播任务（类型 4）。"""
    from web.security import enforce_task_creation_policy
    enforce_task_creation_policy(request)
    api_key = get_video_api_key()
    if not api_key:
        raise HTTPException(status_code=400, detail=API_KEY_MISSING_MSG)

    if audio_enabled:
        helpers._validate_voice_compat(audio_voice, audio_lang or "zh", text=script_text)

    if not script_text.strip():
        raise HTTPException(status_code=400, detail="口播稿件不能为空")
    if len(script_text) > 50000:
        raise HTTPException(status_code=422, detail="口播稿件最多 50000 字符")

    from web.security import get_request_username
    user_id = get_request_username(request)

    task_id = uuid.uuid4().hex[:12]
    name = f"anchor_{task_id}"
    dir_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}"

    audio_config = AudioConfig(enabled=audio_enabled, voice=audio_voice, rate=audio_rate)
    subtitle_config = _build_subtitle_config(
        subtitle_enabled, subtitle_style_mode, subtitle_style_hints,
        subtitle_font, subtitle_color, subtitle_fontsize, subtitle_position,
        subtitle_stroke_color, subtitle_stroke_width, subtitle_bg_color,
    )

    anchor_image_path = ""
    if anchor_reference_image and anchor_reference_image.filename:
        upload_dir = helpers.get_upload_dir()
        anchor_image_path = await _save_upload_file(anchor_reference_image, upload_dir, f"{task_id}_anchor")

    state = AnchorVideoTask(
        task_id=task_id,
        user_id=user_id,
        creative_name=name,
        anchor_prompt=anchor_prompt,
        anchor_reference_image=anchor_image_path,
        script_text=script_text.strip(),
        audio_source=audio_source,
        video_width=video_width,
        video_height=video_height,
        audio_config=audio_config,
        subtitle_config=subtitle_config,
        manual_config=_build_manual_config(execution_mode, pause_points),
    )

    pipeline = deps.create_pipeline_for_type(TaskType.ANCHOR, api_key, task_id, dir_name)
    app_state.active_pipelines[task_id] = pipeline

    tm = TaskManager(task_id, dir_name=dir_name)
    tm.create(state)
    deps.mark_task_queued(tm)
    app_state.launch_background_task(deps.run_pipeline_with_concurrency(pipeline, state, tm))
    logger.info(f"[Anchor] Task created: {task_id}")
    return {"ok": True, "task_id": task_id, "dir_name": dir_name}


@router.post("/api/tasks")
async def create_task_legacy(
    request: Request,
    idea: str = Form(...),
    creative_name: str = Form(""),
    user_requirement: str = Form("3个场景，每个场景10秒，电影质感"),
    style: str = Form("电影质感写实风格"),
    chaining_mode: str = Form("keyframes"),
    video_width: int = Form(768),
    video_height: int = Form(1152),
    reference_image: UploadFile = File(None),
    end_frame_images: List[UploadFile] = File(None),
    use_custom_end_frames: bool = Form(False),
    generate_end_frames_from_ref: bool = Form(True),
):
    """向后兼容旧端点，映射到 create_creative_task。"""
    return await create_creative_task(
        request=request,
        idea=idea,
        creative_name=creative_name,
        style=style,
        chaining_mode=chaining_mode,
        video_width=video_width,
        video_height=video_height,
        reference_image=reference_image,
        end_frame_images=end_frame_images,
        scene_reference_images=[],
        character_ref_images=None,
        scene_ref_image=None,
        use_custom_end_frames=use_custom_end_frames,
        generate_end_frames_from_ref=generate_end_frames_from_ref,
        duration_source="manual",
        scene_count=3,
        uniform_duration=True,
        scene_durations_json="[10,10,10]",
        audio_enabled=False,
        audio_voice="zh-CN-XiaoxiaoNeural",
        audio_rate="+0%",
        audio_lang="",
        subtitle_enabled=True,
        subtitle_style_mode="fixed",
        subtitle_style_hints="",
        subtitle_font="STHeitiMedium.ttc",
        subtitle_color="white",
        subtitle_fontsize=48,
        subtitle_position="bottom",
        subtitle_stroke_color="black",
        subtitle_stroke_width=2,
        subtitle_bg_color="black@0.5",
        execution_mode="auto",
        pause_points="",
    )


@router.get("/api/poetry-scene-prompt")
async def poetry_scene_prompt(
    poem: str = "",
    scene_count: int = 0,
    scene_durations: str = "",
    total_duration: int = 30,
    style: str = "",
):
    """返回已填充的诗歌分镜提示词（中文），供前端展示与复制。"""
    try:
        durations = json.loads(scene_durations) if scene_durations else []
    except (ValueError, TypeError):
        durations = []
    if not isinstance(durations, list):
        durations = []
    return build_poetry_scene_prompt(
        poem=poem,
        scene_count=scene_count,
        scene_durations=[int(d) for d in durations if str(d).isdigit()],
        total_duration=total_duration,
        style=style,
    )
