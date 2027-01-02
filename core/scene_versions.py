"""core/scene_versions.py — 分镜提示词/视频历史版本：保存、列举、对比与回滚。

每个分镜的版本保存在任务目录 ``scene_versions/scene_{idx}/`` 下：
- ``<version_id>.json`` 存提示词、对白、旁白、时长与资源文件名；
- ``<version_id>_video.mp4 / _thumb.jpg / _last_frame.jpg`` 为对应产物快照。
默认每个分镜保留最近 10 个版本，自动清理更旧版本。
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import time
import uuid

from models.task import StepStatus

logger = logging.getLogger(__name__)
MAX_VERSIONS_PER_SCENE = 10
_ASSET_FILES = {
    "video": "video.mp4",
    "thumb": "thumb.jpg",
    "last_frame": "last_frame.jpg",
    "end_frame": "end_frame.png",
}


def _scene_version_dir(task_dir: str, scene_idx: int) -> str:
    return os.path.join(task_dir, "scene_versions", f"scene_{int(scene_idx)}")


def _link_or_copy(src: str, dst: str) -> None:
    """快照优先用硬链接节省磁盘；跨盘/不支持时退回复制。"""
    try:
        if os.path.exists(dst):
            os.remove(dst)
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _replace_with_copy(src: str, dst: str) -> None:
    """先写临时文件再原子替换，避免覆盖硬链接目标时破坏历史快照。"""
    tmp = f"{dst}.restore.{uuid.uuid4().hex}.tmp"
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _set_list_item_padded(container, idx: int, value: str) -> None:
    while len(container) <= idx:
        container.append("")
    container[idx] = value


def _read_version(path: str) -> dict | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _scene_value(scene, name: str, default=""):
    val = getattr(scene, name, default)
    if hasattr(val, "value"):
        return val.value
    return val if val is not None else default


def _prune_versions(root: str) -> None:
    metas = []
    try:
        for n in os.listdir(root):
            if n.endswith(".json"):
                p = os.path.join(root, n)
                m = _read_version(p)
                if m:
                    metas.append((float(m.get("created_at") or 0), p, m))
    except OSError:
        return
    metas.sort(key=lambda x: x[0], reverse=True)
    for _ts, p, meta in metas[MAX_VERSIONS_PER_SCENE:]:
        vid = meta.get("version_id") or ""
        for n in os.listdir(root) if os.path.isdir(root) else []:
            if n == os.path.basename(p) or n.startswith(f"{vid}_"):
                try:
                    os.remove(os.path.join(root, n))
                except OSError:
                    pass


def snapshot_scene(task_dir: str, state, scene_idx: int, reason: str = "manual") -> dict | None:
    """保存指定分镜当前版本的提示词与产物快照；分镜不存在返回 None。"""
    scenes = getattr(state, "scenes", None) or []
    if scene_idx < 0 or scene_idx >= len(scenes):
        return None
    scene = scenes[scene_idx]
    root = _scene_version_dir(task_dir, scene_idx)
    os.makedirs(root, exist_ok=True)
    version_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    assets: dict[str, str] = {}
    scene_dir = os.path.join(task_dir, f"scene_{scene_idx}")
    for key, fname in _ASSET_FILES.items():
        src = os.path.join(scene_dir, fname)
        if os.path.isfile(src):
            dst_name = f"{version_id}_{fname}"
            try:
                _link_or_copy(src, os.path.join(root, dst_name))
                assets[key] = dst_name
            except OSError as e:
                logger.warning(f"[SceneVersions] 复制快照失败 {src}: {e}")
    meta = {
        "version_id": version_id,
        "scene_idx": int(scene_idx),
        "created_at": time.time(),
        "reason": reason,
        "prompt": _scene_value(scene, "scene_prompt", ""),
        "end_frame_prompt": _scene_value(scene, "end_frame_prompt", ""),
        "dialogue": _scene_value(scene, "dialogue", ""),
        "narration_text": _scene_value(scene, "narration_text", ""),
        "voice": _scene_value(scene, "voice", ""),
        "duration": int(_scene_value(scene, "duration", 5) or 5),
        "video_status": _scene_value(scene, "video_status", "pending"),
        "has_video": "video" in assets,
        "has_thumb": "thumb" in assets,
        "assets": assets,
    }
    try:
        with open(os.path.join(root, f"{version_id}.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    except OSError as e:
        logger.warning(f"[SceneVersions] 写快照失败: {e}")
        return None
    _prune_versions(root)
    return meta


def list_versions(task_dir: str, scene_idx: int) -> list[dict]:
    root = _scene_version_dir(task_dir, scene_idx)
    if not os.path.isdir(root):
        return []
    items = []
    try:
        for n in os.listdir(root):
            if not n.endswith(".json"):
                continue
            meta = _read_version(os.path.join(root, n))
            if meta:
                # 不向前端暴露内部资产文件名
                meta = {k: v for k, v in meta.items() if k != "assets"}
                items.append(meta)
    except OSError:
        return []
    items.sort(key=lambda x: float(x.get("created_at") or 0), reverse=True)
    return items


def get_version(task_dir: str, scene_idx: int, version_id: str) -> dict | None:
    if not version_id or "/" in version_id or "\\" in version_id or ".." in version_id:
        return None
    return _read_version(os.path.join(_scene_version_dir(task_dir, scene_idx), f"{version_id}.json"))


def restore_scene(task_dir: str, state, scene_idx: int, version_id: str) -> dict | None:
    """把指定分镜恢复到历史版本（提示词 + 视频/缩略图）。返回版本元信息，找不到返回 None。"""
    scenes = getattr(state, "scenes", None) or []
    if scene_idx < 0 or scene_idx >= len(scenes):
        return None
    meta = get_version(task_dir, scene_idx, version_id)
    if not meta:
        return None
    scene = scenes[scene_idx]
    root = _scene_version_dir(task_dir, scene_idx)
    scene_dir = os.path.join(task_dir, f"scene_{scene_idx}")
    os.makedirs(scene_dir, exist_ok=True)
    assets = meta.get("assets") or {}
    for key in ("video", "thumb", "last_frame", "end_frame"):
        name = assets.get(key)
        if not name:
            continue
        src = os.path.join(root, os.path.basename(name))
        if not os.path.isfile(src):
            continue
        try:
            _replace_with_copy(src, os.path.join(scene_dir, _ASSET_FILES[key]))
        except OSError as e:
            logger.warning(f"[SceneVersions] 恢复资源失败 {key}: {e}")
    field_map = {
        "prompt": "scene_prompt",
        "end_frame_prompt": "end_frame_prompt",
        "dialogue": "dialogue",
        "narration_text": "narration_text",
        "voice": "voice",
    }
    for meta_key, attr in field_map.items():
        if meta_key in meta and hasattr(scene, attr):
            setattr(scene, attr, meta.get(meta_key) or "")
    if meta.get("video_status"):
        try:
            scene.video_status = StepStatus(meta["video_status"])
        except Exception:
            pass
    if "video" in assets and os.path.isfile(os.path.join(scene_dir, "video.mp4")):
        scene.video_status = StepStatus.COMPLETED
        scene.video_file = os.path.join(scene_dir, "video.mp4")
    # 同步任务级展示字段
    prompts = getattr(state, "scene_prompts", None)
    if isinstance(prompts, list):
        _set_list_item_padded(prompts, scene_idx, getattr(scene, "scene_prompt", "") or "")
    dialogues = getattr(state, "scene_dialogues", None)
    if isinstance(dialogues, list):
        _set_list_item_padded(dialogues, scene_idx, getattr(scene, "dialogue", "") or "")
    narrations = getattr(state, "narrations", None)
    if isinstance(narrations, list):
        if scene_idx < len(narrations) or len(narrations) == 1:
            _set_list_item_padded(narrations, scene_idx if scene_idx < len(narrations) else 0,
                                  getattr(scene, "narration_text", "") or "")
    return meta
