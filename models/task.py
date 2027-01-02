"""
柚创视频生成器 v2.0 — 数据模型层

定义所有任务类型的数据结构：
- TaskType 枚举、VideoMode 枚举
- SubtitleStyle、AudioConfig 配置类
- BaseTaskState（共享字段）+ 任务子类
- 请求/响应模型
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import List, Literal, Optional, Tuple, Union

from core import pydantic_compat  # noqa: F401
from pydantic import BaseModel, Field, field_validator


# ═══════════════════════════════════════════════════
# 枚举
# ═══════════════════════════════════════════════════


class StepStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    RETRYING = "retrying"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskType(str, Enum):
    SIMPLE = "simple"
    CREATIVE = "creative"
    MANUSCRIPT = "manuscript"
    ANCHOR = "anchor"
    IMAGE = "image"
    POETRY = "poetry"


class VideoMode(str, Enum):
    T2V = "t2v"
    I2V = "i2v"
    TI2VID = "ti2vid"
    KEYFRAMES = "keyframes"


# ═══════════════════════════════════════════════════
# 配置类
# ═══════════════════════════════════════════════════


class SubtitleStyle(BaseModel):
    """字幕样式配置（v3.0 Phase 2: 支持固定和 LLM 两种模式）"""

    font: str = "STHeitiMedium.ttc"
    color: str = "white"
    position: tuple = ("center", "bottom-80")
    fontsize: int = 48
    stroke_color: str = "black"
    stroke_width: int = 2
    bg_color: tuple = (0, 0, 0, 128)

    style_mode: str = "fixed"
    style_hints: str = ""

    @field_validator("bg_color", mode="before")
    @classmethod
    def _coerce_bg_color(cls, v):
        if isinstance(v, tuple):
            return v
        if isinstance(v, str):
            if "@" in v:
                parts = v.split("@", 1)
                rgb = {"black": (0, 0, 0), "white": (255, 255, 255),
                       "red": (255, 0, 0), "blue": (0, 0, 255),
                       "yellow": (255, 255, 0)}.get(parts[0].strip().lower(), (0, 0, 0))
                return (*rgb, int(float(parts[1]) * 255))
            if v.lower() in ("none", "transparent", ""):
                return None
        return (0, 0, 0, 128)


class SubtitleConfig(BaseModel):
    """字幕配置（v3.0 从 AudioConfig 独立）"""

    enabled: bool = True
    style: SubtitleStyle = Field(default_factory=SubtitleStyle)
    use_cue_timeline: bool = True
    harvest_cues_when_audio_off: bool = True


class AudioConfig(BaseModel):
    """音频配置（TTS 语音，不再包含字幕样式）"""

    enabled: bool = True
    voice: str = "zh-CN-XiaoxiaoNeural"
    rate: str = "+0%"


class ManualConfig(BaseModel):
    """手动模式配置（v6.0）"""

    enabled: bool = False
    pause_points: list[str] = []
    approved_checkpoints: list[str] = []
    modified_artifacts: list[str] = []
    current_checkpoint: str = ""
    timeout_minutes: int = 0

    @property
    def is_manual(self) -> bool:
        return self.enabled and bool(self.pause_points)


# ═══════════════════════════════════════════════════
# 子结构模型
# ═══════════════════════════════════════════════════


class ManuscriptParagraph(BaseModel):
    """稿件段落（类型 3 专用）"""

    index: int
    text: str
    scene_prompt: str = ""
    same_scene_as_prev: bool = False
    video_id: str = ""
    scene_reference_images: List[str] = Field(default_factory=list)
    video_file: str = ""
    narration_audio: str = ""
    subtitle_srt: str = ""
    final_clip: str = ""


class SceneTask(BaseModel):
    """场景任务"""

    index: int
    status: StepStatus = StepStatus.PENDING
    scene_prompt: str = ""
    end_frame_prompt: str = ""
    end_frame_file: str = ""
    video_id: str = ""
    scene_reference_images: List[str] = Field(default_factory=list)
    video_status: StepStatus = StepStatus.PENDING
    video_file: str = ""
    narration_text: str = ""
    dialogue: str = ""
    voice: str = ""
    narration_audio: str = ""
    subtitle_srt: str = ""
    final_clip: str = ""
    duration: int = 5


# ═══════════════════════════════════════════════════
# 任务状态模型
# ═══════════════════════════════════════════════════


class BaseTaskState(BaseModel):
    """所有任务共享的基础字段"""

    task_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    creative_name: str = ""
    task_type: TaskType
    status: StepStatus = StepStatus.PENDING
    video_width: int = 1152
    video_height: int = 768
    final_video_file: str = ""
    user_id: str = ""

    user_id: str = ""

    current_step: str = ""
    current_status: str = ""
    current_progress: float = 0.0
    current_message: str = ""

    audio_config: AudioConfig = Field(default_factory=AudioConfig)
    subtitle_config: SubtitleConfig = Field(default_factory=SubtitleConfig)
    manual_config: ManualConfig = Field(default_factory=ManualConfig)

    # 全局角色参考图：所有镜头都拿它当参考，保证同一组镜头里人物长相一致
    character_ref_image: str = ""

    # 视频模型选择（按任务保存，续传时沿用）：
    # video_model_mode: smart（智能自动切换）/ only25（只等 2.5 Flash）/ only20（只用 2.0）
    video_model: str = ""
    video_model_mode: str = "smart"

    # 成本与耗时统计（用于页面展示估算费用与 /api/metrics 聚合；旧任务默认 0）
    estimated_cost: Optional[float] = None
    created_at: float = 0.0
    finished_at: float = 0.0


class SimpleVideoTask(BaseTaskState):
    """简单视频任务（类型 1）"""

    task_type: Literal[TaskType.SIMPLE] = TaskType.SIMPLE

    prompt: str = ""
    mode: VideoMode = VideoMode.T2V
    reference_image: str = ""
    end_frame_image: str = ""
    duration: int = 5
    seed: Optional[int] = None
    negative_prompt: Optional[str] = None
    system_prompt: str = ""
    video_id: str = ""
    scene_reference_images: List[str] = Field(default_factory=list)


class CreativeVideoTask(BaseTaskState):
    """创意长视频任务（类型 2）"""

    task_type: Literal[TaskType.CREATIVE] = TaskType.CREATIVE

    idea: str = ""
    style: str = ""
    chaining_mode: str = "none"
    video_duration: int = 5

    duration_source: str = "manual"
    scene_count: int = 3
    uniform_duration: bool = True
    scene_durations: List[int] = Field(default_factory=lambda: [5, 5, 5])

    user_requirement: str = ""

    reference_image: str = ""
    character_ref_images: List[str] = Field(default_factory=list)
    scene_ref_image: str = ""
    scene_chain_enabled: List[bool] = Field(default_factory=list)
    scene_thumbnails: List[str] = Field(default_factory=list)
    end_frame_images: List[str] = Field(default_factory=list)
    use_custom_end_frames: bool = False
    generate_end_frames_from_ref: bool = True

    scene_reference_images: List[str] = Field(default_factory=list)

    scene_prompts: List[str] = Field(default_factory=list)
    scene_dialogues: List[str] = Field(default_factory=list)
    scene_voices: List[str] = Field(default_factory=list)
    scene_pro_options: List[dict] = Field(default_factory=list)

    step_scene_config: StepStatus = StepStatus.PENDING

    step_story: StepStatus = StepStatus.PENDING
    story_file: str = ""

    step_character_ref: StepStatus = StepStatus.PENDING
    character_ref_prompt: str = ""
    character_ref_file: str = ""
    character_appearance: str = ""

    step_script: StepStatus = StepStatus.PENDING
    script_file: str = ""

    step_end_frame_prompts: StepStatus = StepStatus.PENDING
    end_frame_prompts_file: str = ""

    step_image_analysis: StepStatus = StepStatus.PENDING
    image_analysis_file: str = ""

    step_end_frame_generation: StepStatus = StepStatus.PENDING
    pregenerated_end_frames: dict = Field(default_factory=dict)

    scenes: List[SceneTask] = Field(default_factory=list)

    step_build_scenes: StepStatus = StepStatus.PENDING
    step_reference_images: StepStatus = StepStatus.PENDING
    step_video_generation: StepStatus = StepStatus.PENDING

    step_audio_subtitle: StepStatus = StepStatus.PENDING
    narrations: List[str] = Field(default_factory=list)

    step_audio: StepStatus = StepStatus.PENDING
    step_subtitle: StepStatus = StepStatus.PENDING
    subtitle_styles_path: str = ""

    step_concatenation: StepStatus = StepStatus.PENDING

    def all_scenes_completed(self) -> bool:
        return all(s.status == StepStatus.COMPLETED for s in self.scenes)

    def all_videos_completed(self) -> bool:
        return all(s.video_status == StepStatus.COMPLETED for s in self.scenes)

    def get_pending_scenes(self) -> List[SceneTask]:
        return [s for s in self.scenes if s.status != StepStatus.COMPLETED]

    def get_pending_videos(self) -> List[SceneTask]:
        return [s for s in self.scenes if s.video_status != StepStatus.COMPLETED]


class ManuscriptVideoTask(BaseTaskState):
    """稿件长视频任务（类型 3）"""

    task_type: Literal[TaskType.MANUSCRIPT] = TaskType.MANUSCRIPT

    manuscript_text: str = ""
    paragraphs: List[ManuscriptParagraph] = Field(default_factory=list)
    scenes: List[SceneTask] = Field(default_factory=list)
    video_duration: int = 10

    combined_audio: str = ""
    combined_subtitle: str = ""
    subtitle_styles_path: str = ""

    step_split: StepStatus = StepStatus.PENDING
    step_scene_prompts: StepStatus = StepStatus.PENDING
    step_build_scenes: StepStatus = StepStatus.PENDING
    step_reference_images: StepStatus = StepStatus.PENDING
    step_video_generation: StepStatus = StepStatus.PENDING
    step_audio_subtitle: StepStatus = StepStatus.PENDING
    step_audio: StepStatus = StepStatus.PENDING
    step_subtitle: StepStatus = StepStatus.PENDING
    step_concatenation: StepStatus = StepStatus.PENDING


class AnchorVideoTask(BaseTaskState):
    """数字人口播任务（类型 4）"""

    task_type: Literal[TaskType.ANCHOR] = TaskType.ANCHOR

    anchor_prompt: str = ""
    anchor_reference_image: str = ""
    script_text: str = ""

    audio_source: str = "post_stitch"

    step_generate_anchor: StepStatus = StepStatus.PENDING
    step_split: StepStatus = StepStatus.PENDING
    step_clip_prompts: StepStatus = StepStatus.PENDING
    step_clip_generation: StepStatus = StepStatus.PENDING
    step_build_scenes: StepStatus = StepStatus.PENDING
    step_reference_images: StepStatus = StepStatus.PENDING
    step_video_generation: StepStatus = StepStatus.PENDING
    step_audio: StepStatus = StepStatus.PENDING
    step_subtitle: StepStatus = StepStatus.PENDING
    step_concatenation: StepStatus = StepStatus.PENDING

    anchor_image_url: str = ""
    anchor_image_path: str = ""
    paragraphs: List[ManuscriptParagraph] = Field(default_factory=list)
    scenes: List[SceneTask] = Field(default_factory=list)
    combined_audio: str = ""
    combined_subtitle: str = ""
    subtitle_styles_path: str = ""
    final_video_path: str = ""


class PoetryVideoTask(BaseTaskState):
    """诗词视频任务（类型 6）"""

    task_type: Literal[TaskType.POETRY] = TaskType.POETRY

    poem_text: str = ""
    user_scene_prompts: List[str] = Field(default_factory=list)
    style: str = "电影质感写实风格"

    video_width: int = 768
    video_height: int = 1152
    video_duration: int = 30

    duration_source: str = "manual"
    scene_count: int = 3
    uniform_duration: bool = True
    scene_durations: List[int] = Field(default_factory=lambda: [5, 5, 5])

    scenes: List[SceneTask] = Field(default_factory=list)
    step_build_scenes: StepStatus = StepStatus.PENDING
    step_reference_images: StepStatus = StepStatus.PENDING
    step_video_generation: StepStatus = StepStatus.PENDING
    step_audio: StepStatus = StepStatus.PENDING
    step_subtitle: StepStatus = StepStatus.PENDING
    step_concatenation: StepStatus = StepStatus.PENDING

    combined_audio: str = ""
    combined_subtitle: str = ""
    subtitle_styles_path: str = ""


class SimpleImageTask(BaseTaskState):
    """简单图片任务（类型 5）"""

    task_type: Literal[TaskType.IMAGE] = TaskType.IMAGE

    prompt: str = ""
    size: str = "1024x1024"
    negative_prompt: str = ""
    system_prompt: str = ""


# ═══════════════════════════════════════════════════
# 联合类型 + 反序列化工厂
# ═══════════════════════════════════════════════════

AnyTaskState = Union[
    SimpleVideoTask,
    CreativeVideoTask,
    ManuscriptVideoTask,
    AnchorVideoTask,
    PoetryVideoTask,
    SimpleImageTask,
]

_TASK_TYPE_MAP: dict[str, type[BaseTaskState]] = {
    TaskType.SIMPLE: SimpleVideoTask,
    TaskType.CREATIVE: CreativeVideoTask,
    TaskType.MANUSCRIPT: ManuscriptVideoTask,
    TaskType.ANCHOR: AnchorVideoTask,
    TaskType.POETRY: PoetryVideoTask,
    TaskType.IMAGE: SimpleImageTask,
}


def parse_task_state(data: dict) -> BaseTaskState:
    task_type_str = data.get("task_type", TaskType.CREATIVE)
    model_cls = _TASK_TYPE_MAP.get(task_type_str, CreativeVideoTask)
    return model_cls(**data)


# ═══════════════════════════════════════════════════
# 请求模型
# ═══════════════════════════════════════════════════


class CreateSimpleTaskRequest(BaseModel):
    prompt: str
    mode: str = "t2v"
    duration: int = 5
    video_width: int = 768
    video_height: int = 1152
    seed: Optional[int] = None
    negative_prompt: Optional[str] = None
    system_prompt: str = ""


class CreateCreativeTaskRequest(BaseModel):
    idea: str
    style: str = "电影质感写实风格"
    chaining_mode: str = "keyframes"
    video_width: int = 768
    video_height: int = 1152
    duration_source: str = "manual"
    scene_count: int = 3
    uniform_duration: bool = True
    scene_durations: List[int] = Field(default_factory=lambda: [5, 5, 5])
    audio_config: Optional[AudioConfig] = None
    subtitle_config: Optional[SubtitleConfig] = None


class CreateManuscriptTaskRequest(BaseModel):
    manuscript_text: str
    video_width: int = 768
    video_height: int = 1152
    video_duration: int = 10
    audio_config: Optional[AudioConfig] = None
    subtitle_config: Optional[SubtitleConfig] = None


class CreateAnchorTaskRequest(BaseModel):
    anchor_prompt: str = ""
    anchor_reference_image: str = ""
    script_text: str
    video_width: int = 768
    video_height: int = 1344
    audio_config: Optional[AudioConfig] = None
    subtitle_config: Optional[SubtitleConfig] = None


class CreateSimpleImageTaskRequest(BaseModel):
    prompt: str
    size: str = "1024x1024"
    negative_prompt: Optional[str] = None
    system_prompt: str = ""


# ═══════════════════════════════════════════════════
# 响应模型
# ═══════════════════════════════════════════════════


class TaskResponse(BaseModel):
    task_id: str
    status: str
    progress: float = 0.0
    message: str = ""
    final_video_url: str = ""


class WSMessage(BaseModel):
    type: str
    task_id: str = ""
    step: str = ""
    status: str = ""
    message: str = ""
    progress: float = 0.0
    data: dict = Field(default_factory=dict)


# ═══════════════════════════════════════════════════
# 向后兼容别名
# ═══════════════════════════════════════════════════

TaskState = CreativeVideoTask
CreateTaskRequest = CreateCreativeTaskRequest
