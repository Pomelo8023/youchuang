"""core.pipelines.poetry_video -- 诗词视频流水线（类型 6 / v4.0）

用户输入古诗 → LLM 拆分为若干场景（narration=原诗句, scene_prompt=视频描述）
→ 逐场景 t2v 生成 → 逐场景 TTS 朗诵配音 + 该句字幕（定时对齐）→ 逐场景合成后拼接。

与创意视频的区别：创意从 idea 经 story/script 生成 narration+prompt；
诗歌直接由 LLM 从原诗拆分出 narration(原诗句) + scene_prompt(视频描述)。
字幕/配音定制：逐场景生成，每句间隔由场景视频时长补足（拉长间隔，诗句↔画面一一对应）。
"""

import asyncio
import logging
import os
import re
import shutil
from typing import List, Optional

from core.api.youchuang_video import YouchuangVideoAPI as 柚创VideoAPI
from core.audio.subtitle import SubtitleGenerator
from core.audio.tts import SilentTTSEngine
from core.compositor.concatenator import VideoConcatenator
from core.pipelines import MultiScenePipeline
from core.screenwriter import Screenwriter, clean_narration_text
from models.task import (
    PoetryVideoTask,
    SceneTask,
    StepStatus,
    SubtitleStyle,
)

logger = logging.getLogger(__name__)

# 诗歌固定字幕样式：居中偏下、白字黑描边、无背景框（用户只开关，不选样式）
POETRY_SUBTITLE_STYLE = SubtitleStyle(
    font="STHeitiMedium.ttc",
    color="white",
    position=("center", "bottom-80"),
    fontsize=48,
    stroke_color="black",
    stroke_width=2,
    bg_color=None,
)

_CHARS_PER_SEC = 4.0

# ========== 新增：诗词风格映射 ==========
POETRY_STYLE_MAP = {
    "landscape": "ink wash painting style, misty mountains, flowing water, Chinese landscape aesthetic, poetic composition, negative space",
    "frontier": "vast desert, lonely fortress, cold blue tones, cinematic realism, epic scale, dramatic sky",
    "love": "soft warm lighting, cherry blossoms, dreamy atmosphere, Chinese aesthetic, romantic mood, gentle breeze",
    "autumn": "golden leaves, cool crisp air, melancholic mood, soft fading light, Chinese aesthetic",
    "spring": "fresh greenery, blooming flowers, warm sunlight, vibrant colors, Chinese aesthetic",
    "winter": "snow covered landscape, cold blue tones, bare trees, quiet stillness, Chinese aesthetic",
    "default": "Chinese aesthetic, elegant composition, soft natural lighting, poetic atmosphere",
}

_POETRY_STYLE_KEYWORDS = {
    "边塞": "frontier", "大漠": "frontier", "沙场": "frontier",
    "山": "landscape", "水": "landscape", "江": "landscape", "河": "landscape",
    "湖": "landscape", "海": "landscape", "云": "landscape", "雨": "landscape",
    "情": "love", "爱": "love", "相思": "love",
    "秋": "autumn", "落叶": "autumn", "霜": "autumn",
    "春": "spring", "花开": "spring", "柳": "spring",
    "冬": "winter", "雪": "winter", "寒": "winter",
}


def _get_poetry_style(poem: str) -> str:
    """根据诗词内容自动匹配风格，长关键词优先。"""
    sorted_keywords = sorted(_POETRY_STYLE_KEYWORDS.items(), key=lambda x: len(x[0]), reverse=True)
    for keyword, style_key in sorted_keywords:
        if keyword in poem:
            return POETRY_STYLE_MAP[style_key]
    return POETRY_STYLE_MAP["default"]
# ========== 新增结束 ==========

# 逐场景阶段起始进度（阶段内线性插值）
_PROGRESS_AUDIO_SCENE = 0.75
_PROGRESS_SUBTITLE_SCENE = 0.87
_PROGRESS_COMPOSITE_SCENE = 0.90

_SCENE_LABEL_RE = re.compile(r"^(场景|Scene)\s*\d+|[（(]\s*\d+\s*:\s*\d+")


def _is_scene_label(line: str) -> bool:
    """判断一行是否为纯场景标签（如「场景 1（00:00 - 00:10）」），而非分镜描述。

    用户或外部 LLM 常在每行前加「场景 N」或时间范围，这类行不含有效描述，
    需过滤掉以免干扰「全部含 |」的直接构建检测。
    """
    s = line.strip()
    if re.match(r"^(场景|Scene)\s*\d+", s, re.IGNORECASE):
        return True
    if re.search(r"[（(]\s*\d+\s*:\s*\d+", s):
        return True
    return False


class PoetryVideoPipeline(MultiScenePipeline):
    """诗词视频生成流水线。

    古诗原文 → LLM 拆分场景(narration+scene_prompt) → 逐场景视频生成 →
    逐场景朗诵配音 + 该句字幕 → 逐场景合成后拼接。
    """

    def __init__(
        self,
        api_key: str,
        task_id: str,
        dir_name: Optional[str] = None,
        chat_model: str = "youchuang-2.0-flash",
        video_model: str = "agnes-video-2.5-flash",
        progress_callback: Optional[callable] = None,
        shutdown_event: Optional = None,
    ):
        super().__init__(api_key, task_id, dir_name, progress_callback, shutdown_event)
        self.video_api = 柚创VideoAPI(api_key=api_key, model=video_model)
        self.screenwriter = Screenwriter(api_key=api_key, model=chat_model)
        self._state: Optional[PoetryVideoTask] = None

    @property
    def state(self) -> Optional[PoetryVideoTask]:
        return self._state

    # ------------------------------------------------------------------
    # 水印语言
    # ------------------------------------------------------------------

    def _get_watermark_language_text(self) -> str:
        return self._state.poem_text

    # ------------------------------------------------------------------
    # Phase 1: 分镜（LLM 拆分原诗 → scenes）
    # ------------------------------------------------------------------

    def _resolve_durations_for_count(
        self, count: int, duration_source: str, scene_durations: List[int]
    ) -> List[int]:
        """规整时长列表至 count 个（与创意视频一致：不足补末值、超出截断）。"""
        if duration_source == "prompt":
            total = max(int(self._state.video_duration), count * 3)
            per = max(int(total / count), 3)
            return [per] * count
        if not scene_durations:
            return [5] * count
        d = list(scene_durations)
        if len(d) < count:
            while len(d) < count:
                d.append(d[-1])
        elif len(d) > count:
            d = d[:count]
        return d

    def _build_scenes_from_user(
        self, user_scenes: List[tuple], duration_source: str, scene_durations: List[int]
    ) -> List[SceneTask]:
        """用户用「诗句 | 描述」完整定义分镜 → 直接构建，跳过 LLM 拆分。"""
        count = len(user_scenes)
        durations = self._resolve_durations_for_count(count, duration_source, scene_durations)
        # 用户已显式给出完整画面描述，尊重原文不追加隐藏风格词
        return [
            SceneTask(
                index=i,
                scene_prompt=p,
                narration_text=v,
                duration=durations[i],
            )
            for i, (v, p) in enumerate(user_scenes)
        ]

    def _finalize_scenes(self, scenes: List[SceneTask], poem: str, source: str) -> None:
        n = len(scenes)
        self._state.scenes = scenes
        self._state.scene_count = n
        self._state.scene_durations = [s.duration for s in scenes]
        self.task_manager.update_state(
            scenes=[s.model_dump() for s in scenes],
            scene_count=n,
            scene_durations=[s.duration for s in scenes],
        )
        self.save_prompts({
            "poem_text": poem,
            "scene_prompts": [s.scene_prompt for s in scenes],
            "narrations": [s.narration_text for s in scenes],
            "durations": [s.duration for s in scenes],
            "source": source,
        })

    async def _build_scenes(self) -> None:
        """拆分整首诗词为若干场景，保留原诗句作为 narration。

        分镜描述支持「原诗句 | 画面描述」格式：左侧诗句成为该场景的字幕+配音
        文本，右侧为视频画面描述。用户用该格式完整定义每个分镜时，直接构建
        场景（跳过 LLM 拆分），使每景与诗句精确对应。

        场景配置解析与创意视频完全一致：
        - ``duration_source == "prompt"``：时长由 video_duration 均分。
        - ``duration_source == "manual"``：使用用户指定的 scene_count 与
          scene_durations（统一/独立）。
        """
        poem = self._state.poem_text.strip()
        if not poem:
            self._state.scenes = []
            return

        # v6.1 断点续传：场景已拆分（scenes 已填充）→ 直接复用，
        # 避免恢复执行（暂停点继续 / resume）重复调用 LLM 拆分原诗。
        if self._state.scenes:
            logger.info("[Poetry] _build_scenes: SKIP (scenes already exist)")
            return

        duration_source = self._state.duration_source
        scene_count = self._state.scene_count
        scene_durations = list(self._state.scene_durations) if self._state.scene_durations else []

        # 解析用户分镜描述：每行支持「原诗句 | 画面描述」。
        # 过滤纯场景标签行（如「场景 1（00:00 - 00:10）」），避免干扰格式检测。
        user_lines = [
            l.strip() for l in (self._state.user_scene_prompts or [])
            if l.strip() and not _is_scene_label(l)
        ]
        user_scenes: List[tuple] = []
        for line in user_lines:
            if "|" in line:
                verse, _, prompt = line.partition("|")
                user_scenes.append((verse.strip() or None, prompt.strip()))
            else:
                user_scenes.append((None, line))

        # 用户用「诗句 | 描述」完整定义每个分镜 → 直接构建，跳过 LLM 拆分。
        if user_scenes and all(v is not None for v, _ in user_scenes):
            scenes = self._build_scenes_from_user(user_scenes, duration_source, scene_durations)
            self._finalize_scenes(scenes, poem, source="user_formatted")
            return

        # 否则：LLM 拆分原诗（用户未提供完整格式时仍由 AI 决定场景与诗句对应）。
        resolved_count = 0 if duration_source == "prompt" else scene_count
        if duration_source == "prompt":
            llm_durations: List[int] = []
            llm_total = int(self._state.video_duration)
        else:
            llm_durations = self._resolve_durations_for_count(
                resolved_count, duration_source, scene_durations)
            llm_total = sum(llm_durations) if llm_durations else int(self._state.video_duration)

        raw_scenes = await asyncio.to_thread(
            self.screenwriter.generate_poetry_scenes,
            poem,
            resolved_count,
            llm_durations,
            llm_total,
            self._state.style,
        )
        if not raw_scenes:
            raise RuntimeError("[Poetry] LLM 未返回有效场景，请重试")

        n = len(raw_scenes)
        durations = self._resolve_durations_for_count(n, duration_source, scene_durations)

        # 新增：风格 prompt
        style_prompt = _get_poetry_style(poem)

        scenes: List[SceneTask] = []
        for idx, sc in enumerate(raw_scenes):
            narration = clean_narration_text(sc.get("narration") or "").strip()
            prompt = (sc.get("scene_prompt") or "").strip()
            if idx < len(user_scenes):
                uv, up = user_scenes[idx]
                if up:
                    prompt = up
                if uv:
                    narration = uv
            # 用户显式指定了该场景画面描述时尊重原文；LLM 生成的场景拼接风格词
            if idx < len(user_scenes) and up:
                final_prompt = up  # 用户显式指定画面描述时不追加隐藏风格词
            else:
                final_prompt = f"{prompt}, {style_prompt}" if prompt else style_prompt
            scenes.append(SceneTask(
                index=idx,
                scene_prompt=final_prompt,
                narration_text=narration,
                duration=durations[idx] if idx < len(durations) else 5,
            ))

        self._finalize_scenes(scenes, poem, source="llm")

    async def _build_reference_images(self) -> None:
        """诗词视频不需参考图，跳过。"""
        pass

    def _get_pausable_steps(self) -> set:
        from core.pipelines import _STEP_TO_CHECKPOINT
        steps = set(_STEP_TO_CHECKPOINT.keys())
        steps.discard("step_reference_images")
        return steps

    _AUDIO_MIN_CHARS_PER_SEC = 3.0
    _SCENE_TTS_DELAY = 2.0

    async def _generate_audio(self) -> Optional[object]:
        import subprocess as _sp

        scenes = self._state.scenes
        audio_config = self._state.audio_config
        has_audio = audio_config.enabled
        sub_config = self._state.subtitle_config
        self._save_narration_txt(
            "\n\n".join(s.narration_text for s in scenes if s.narration_text)
        )
        self._scene_sub_makers: dict = {}

        for idx, scene in enumerate(scenes):
            scene_dir = os.path.join(self.working_dir, f"scene_{idx}")
            os.makedirs(scene_dir, exist_ok=True)
            audio_path = os.path.join(scene_dir, "narration.mp3")
            text = (scene.narration_text or "").strip()

            if os.path.exists(audio_path) and os.path.getsize(audio_path) > 0:
                scene.narration_audio = audio_path
                self._scene_sub_makers[idx] = await self._recover_sub_maker(
                    text, self._state.audio_config, self._state.subtitle_config,
                )
                continue

            if not text:
                await self._generate_audio_with_fallback(
                    output_path=audio_path, text="", audio_config=audio_config,
                    subtitle_config=sub_config, duration_sec=max(int(scene.duration), 2),
                    empty_placeholder=" ",
                )
                scene.narration_audio = audio_path
                self._scene_sub_makers[idx] = None
                continue

            await self._emit("audio", "running", f"生成朗诵配音 {idx+1}/{len(scenes)}...", _PROGRESS_AUDIO_SCENE)

            if idx > 0:
                await asyncio.sleep(self._SCENE_TTS_DELAY)

            min_dur = max(len(text) / self._AUDIO_MIN_CHARS_PER_SEC, 2.0)
            sub_maker = await self._generate_audio_with_fallback(
                output_path=audio_path, text=text, audio_config=audio_config,
                subtitle_config=sub_config, duration_sec=max(int(scene.duration), int(min_dur)),
                empty_placeholder=" ",
            )

            if has_audio:
                actual_dur = self._probe_duration(audio_path, _sp)
                if actual_dur is not None and actual_dur < min_dur * 0.6:
                    logger.warning(f"[Poetry] scene {idx} audio incomplete, falling back to silent")
                    os.remove(audio_path)
                    await SilentTTSEngine().generate(
                        text=text, output_path=audio_path,
                        duration_sec=max(int(scene.duration), int(min_dur)),
                    )
                    sub_maker = None
            self._scene_sub_makers[idx] = sub_maker
            scene.narration_audio = audio_path

        self.task_manager.update_state(scenes=[s.model_dump() for s in scenes])
        return None

    @staticmethod
    def _probe_duration(filepath: str, _sp=None) -> Optional[float]:
        try:
            if _sp is None:
                import subprocess as _sp2
                _sp = _sp2
            proc = _sp.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", filepath],
                capture_output=True, text=True, timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return float(proc.stdout.strip())
        except Exception:
            pass
        return None

    @staticmethod
    def _has_audio_stream(filepath: str) -> bool:
        try:
            import subprocess as _sp
            proc = _sp.run(
                ["ffprobe", "-v", "error", "-select_streams", "a",
                 "-show_entries", "stream=codec_type", "-of", "csv=p=0", filepath],
                capture_output=True, text=True, timeout=10,
            )
            return "audio" in proc.stdout
        except Exception:
            return False

    async def _generate_subtitles(self, sub_maker: Optional[object] = None) -> None:
        scenes = self._state.scenes
        sub_config = self._state.subtitle_config
        if not sub_config.enabled:
            return

        for idx, scene in enumerate(scenes):
            scene_dir = os.path.join(self.working_dir, f"scene_{idx}")
            os.makedirs(scene_dir, exist_ok=True)
            srt_path = os.path.join(scene_dir, "subtitle.srt")

            if os.path.exists(srt_path) and os.path.getsize(srt_path) > 0:
                scene.subtitle_srt = srt_path
                continue

            text = (scene.narration_text or "").strip()
            if not text:
                continue

            audio_dur = self.get_audio_duration(scene.narration_audio or "")
            dur = max(audio_dur, 1.0)
            await self._emit("subtitle", "running", f"生成字幕 {idx+1}/{len(scenes)}...", _PROGRESS_SUBTITLE_SCENE)
            sub_maker = getattr(self, "_scene_sub_makers", {}).get(idx)
            if sub_maker is not None and getattr(sub_maker, "cues", None):
                SubtitleGenerator.cues_to_srt(sub_maker, srt_path)
            if not (os.path.exists(srt_path) and os.path.getsize(srt_path) > 0):
                SubtitleGenerator.text_to_srt(
                    text, srt_path, duration_sec=dur, chars_per_sec=_CHARS_PER_SEC,
                )
            scene.subtitle_srt = srt_path

        self.task_manager.update_state(scenes=[s.model_dump() for s in scenes])

    async def _composite_final(self) -> str:
        scenes = self._state.scenes
        has_subtitle = self._state.subtitle_config.enabled

        final_clips = []
        for idx, scene in enumerate(scenes):
            scene_dir = os.path.join(self.working_dir, f"scene_{idx}")
            video_path = scene.video_file
            if not video_path or not os.path.exists(video_path):
                raise RuntimeError(f"[Poetry] scene {idx} video missing")

            audio_path = scene.narration_audio or ""
            srt_path = scene.subtitle_srt or ""
            clip_out = os.path.join(scene_dir, "final_clip.mp4")

            if os.path.exists(clip_out) and os.path.getsize(clip_out) > 0:
                if self._has_audio_stream(clip_out):
                    final_clips.append(clip_out)
                    continue

            if not (os.path.exists(audio_path) and os.path.getsize(audio_path) > 0):
                audio_path = os.path.join(scene_dir, "narration.mp3")
                await SilentTTSEngine().generate(
                    text=" ", output_path=audio_path, duration_sec=max(int(scene.duration), 2),
                )
                scene.narration_audio = audio_path

            srt_exists = os.path.exists(srt_path) and os.path.getsize(srt_path) > 0

            await self._emit("concatenate", "running", f"合成场景 {idx+1}/{len(scenes)}...", _PROGRESS_COMPOSITE_SCENE)
            await asyncio.to_thread(
                VideoConcatenator.concat_videos_with_audio_overlay,
                [video_path], audio_path,
                srt_path if (has_subtitle and srt_exists) else None,
                clip_out, POETRY_SUBTITLE_STYLE, None,
            )
            final_clips.append(clip_out)

        output_path = os.path.join(self.working_dir, "final_video.mp4")
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return output_path

        if len(final_clips) == 1:
            shutil.copy2(final_clips[0], output_path)
        else:
            await asyncio.to_thread(VideoConcatenator.concat_videos, final_clips, output_path)
        return output_path