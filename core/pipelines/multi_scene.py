"""core.pipelines.multi_scene — 多场景视频通用框架（v4.0 重构核心）

模板方法 ``run()`` 定义标准流程：
    build_scenes → build_reference_images → generate_videos → audio+subtitle → composite

子类只需提供数据来源（_build_scenes / _build_reference_images / _composite_final），
并可按需覆写通用步骤（_generate_videos / _generate_audio / _generate_subtitles）或钩子方法。

设计原则（见 docs/plans/v4.0/pipeline_refactor.md）：
    - 差异只在"数据从哪来"，不在"流程怎么做"
    - 通用步骤操作 ``self._state.scenes: List[SceneTask]``，通过钩子读取每场景参数
    - 子类可整体覆写某步骤以保留其特有的（如链式/循环）视频生成逻辑
"""

import asyncio
import logging
import os
from abc import abstractmethod
from dataclasses import dataclass
from typing import Callable, List, Optional

from core.pipelines import BasePipeline, CheckpointPause, PipelineShutdown
from models.task import SceneTask, StepStatus

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# 命名常量（v5.0 Batch 5 / 5.3 魔法数字收敛）
# ═══════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class StepProgressLimits:
    """模板方法各阶段的进度边界（0.0 ~ 1.0）。"""

    build_start: float = 0.0      # Phase 1 分镜
    build_end: float = 0.15
    reference_end: float = 0.30   # Phase 2 参考图
    video_end: float = 0.75       # Phase 3 视频生成
    audio_end: float = 0.85       # Phase 4 配音
    subtitle_end: float = 0.90    # Phase 5 字幕
    composite_end: float = 0.98   # Phase 6 合成
    done: float = 1.0             # 完成


_PROGRESS = StepProgressLimits()

# 失败/中断事件的统一进度值
_PROGRESS_FAILED = 0.0

# 视频等待失败的重试间隔基数（秒）：delay = 基数 * (retry + 1)
_RETRY_INTERVAL_BASE_SECONDS = 20

# 链式衔接滑动窗口：同时最多 _CHAIN_WINDOW 个镜头在途生成；
# 新提交的镜头会自动把前一镜的尾帧（scene_{i-1}/end_frame.png）作为参考图，
# 保证镜头间画面承接（尾帧→下一镜首帧参考），避免多镜头跳戏。
# 窗口越大并发越高、链式承接越弱；越小越稳、耗时越长。默认 3 为平衡值。
_CHAIN_WINDOW = 3


class MultiScenePipeline(BasePipeline):
    """多场景视频生成通用框架。

    提供统一的步骤编排（模板方法 ``run``）、步骤执行包装器（``_execute_step``）、
    通用水印后处理（继承自 ``BasePipeline``）、以及通用视频/音频/字幕生成实现。

    子类必须实现三个抽象方法提供数据源：
        - ``_build_scenes``         构建 ``self._state.scenes``（List[SceneTask]）
        - ``_build_reference_images`` 生成参考图（可空实现跳过）
        - ``_composite_final``      合成最终视频

    并可通过钩子方法定制参数来源：
        - ``_get_narration_text``        配音文本
        - ``_get_segment_texts_and_durations`` 字幕分段文本与时长
        - ``_get_scene_video_prompt``     单场景视频 prompt
        - ``_get_scene_ref_images``       单场景参考图列表
        - ``_get_scene_duration``         单场景视频时长
        - ``_get_audio_path``             音频文件输出路径
        - ``_set_subtitle_paths``         字幕路径写回 state
    """

    # v5.0 Batch 3（S3，方案 A）：粗粒度步骤级 skip 默认开启；
    # Creative 依赖各 ``_step_*`` 读盘做细粒度续传，置 False 禁用（原覆写已删除）。
    coarse_skip: bool = True

    # ==================================================================
    # 模板方法：run()
    # ==================================================================

    async def run(self, state) -> str:
        """标准多场景视频流程（模板方法）。"""
        self._state = state
        self._state.status = StepStatus.RUNNING
        self.task_manager.create(self._state)

        await self._emit("init", "running", f"{self._get_init_message()} · 模型 [{getattr(getattr(self, 'video_api', None) or getattr(self, 'video_generator', None), 'model', '?')}]", _PROGRESS.build_start)

        try:
            # Phase 1: 分镜/拆段 → List[SceneTask]
            await self._execute_step(
                "step_build_scenes", self._build_scenes,
                _PROGRESS.build_start, _PROGRESS.build_end, "构建分镜", "分镜构建完成",
            )

            # Phase 2: 参考图（可选，子类可空实现跳过）
            await self._execute_step(
                "step_reference_images", self._build_reference_images,
                _PROGRESS.build_end, _PROGRESS.reference_end, "生成参考图", "参考图生成完成",
            )

            # Phase 3: 视频生成（通用，子类可覆写保留链式/循环逻辑）
            await self._execute_step(
                "step_video_generation", self._generate_videos,
                _PROGRESS.reference_end, _PROGRESS.video_end, "生成视频", "视频生成完成",
            )

            # Phase 4: 配音（通用，子类可覆写）
            sub_maker = await self._execute_step(
                "step_audio", self._generate_audio,
                _PROGRESS.video_end, _PROGRESS.audio_end, "生成配音", "配音完成",
            )

            # Phase 5: 字幕（通用，子类可覆写）
            await self._execute_step(
                "step_subtitle",
                lambda: self._generate_subtitles(sub_maker),
                _PROGRESS.audio_end, _PROGRESS.subtitle_end, "生成字幕", "字幕完成",
            )

            # Phase 6: 合成
            final_video = await self._execute_step(
                "step_concatenation", self._composite_final,
                _PROGRESS.subtitle_end, _PROGRESS.composite_end, "合成视频", "合成完成",
            )

            # 后处理：水印（继承自 BasePipeline）
            final_video = self._apply_watermark(final_video)

            # 完成
            self._state.status = StepStatus.COMPLETED
            self._state.final_video_file = final_video
            self.task_manager.update_state(
                status=StepStatus.COMPLETED,
                final_video_file=final_video,
            )
            await self._emit(
                "done", "completed", "视频生成完成!", _PROGRESS.done,
                {"final_video": final_video},
            )
            return final_video

        except CheckpointPause as e:
            # 手动模式暂停：状态已在 _maybe_pause 落盘为 PENDING + current_checkpoint，
            # 这里正常返回（非失败、非中断），等待用户确认后 resume 继续。
            logger.info("[MultiScene] Task %s paused: %s", self.task_id, e.message)
            return ""
        except PipelineShutdown:
            await self._emit("error", "failed", "任务已被中断，可从任务列表续传", _PROGRESS_FAILED)
            raise
        except Exception as e:
            self._state.status = StepStatus.FAILED
            self.task_manager.update_state(status=StepStatus.FAILED)
            await self._emit("error", "failed", str(e), _PROGRESS_FAILED)
            raise

    # ==================================================================
    # 步骤执行包装器
    # ==================================================================

    async def _execute_step(
        self, step_name: str, action: Callable,
        progress_start: float, progress_end: float,
        running_msg: str, completed_msg: str,
        coarse_skip: Optional[bool] = None,
    ):
        """统一的步骤执行器：自动处理断点续传、状态标记、进度上报。

        断点续传规则：启用粗粒度 skip 时（显式 ``coarse_skip`` 覆盖，缺省取
        ``self.coarse_skip``），若 ``self._state`` 上对应步骤字段已为 COMPLETED
        则整步跳过；禁用时总是执行，由步骤内部按文件/字段做细粒度续传。
        """
        skip_enabled = self.coarse_skip if coarse_skip is None else coarse_skip
        if skip_enabled and getattr(self._state, step_name, StepStatus.PENDING) == StepStatus.COMPLETED:
            logger.info(f"[Pipeline] Step {step_name}: already completed, skipping")
            return None

        self.task_manager.update_step(step_name, StepStatus.RUNNING)
        await self._emit(step_name, "running", running_msg, progress_start)

        result = await action()

        self.task_manager.update_step(step_name, StepStatus.COMPLETED)
        await self._emit(step_name, "completed", completed_msg, progress_end)

        # v6.0 手动模式：步骤完成后检查是否命中暂停点（coarse_skip 跳过的不触发）。
        # 传入步骤完成进度，暂停点展示真实进度而非 100%。
        await self._maybe_pause(step_name, progress_end)
        return result

    # ==================================================================
    # 抽象方法：数据来源（子类必须实现）
    # ==================================================================

    @abstractmethod
    async def _build_scenes(self) -> None:
        """构建场景列表，产出 ``self._state.scenes``（List[SceneTask]）。"""
        ...

    @abstractmethod
    async def _build_reference_images(self) -> None:
        """构建参考图。可空实现（直接 ``return``）跳过此阶段。"""
        ...

    @abstractmethod
    async def _composite_final(self) -> str:
        """合成最终视频，返回视频路径。"""
        ...

    # ==================================================================
    # 通用步骤实现（操作 self._state.scenes，子类可整体覆写）
    # ==================================================================

    async def _generate_videos(self) -> None:
        """通用视频生成：两阶段（批量提交 + 逐个等待）。

        每个场景从 SceneTask 对象获取 prompt / duration / ref_images（通过钩子）。
        子类（如链式/循环视频）可整体覆写本方法以保留其特有逻辑。
        """
        scenes = self._state.scenes
        total = len(scenes)

        # 提交/限流/排队时把上游状态透给前端
        def _on_status(msg: str):
            # 区分"排队等待"（上游队列满）与"自动重试"（限流/换线路），
            # 前端据此展示不同的提示与操作按钮。
            if "排队" in msg or "等待" in msg:
                self._state.status = StepStatus.QUEUED
                try:
                    self.task_manager.update_state(status=StepStatus.QUEUED)
                except Exception:
                    pass
            elif "重试" in msg or "繁忙" in msg or "换线" in msg:
                self._state.status = StepStatus.RETRYING
                try:
                    self.task_manager.update_state(status=StepStatus.RETRYING)
                except Exception:
                    pass
            asyncio.create_task(self._emit("video_gen", "running", msg, 0.40))
        self.video_api.on_status = _on_status
        await self._emit(
            "video_gen", "running",
            f"使用模型 [{getattr(getattr(self, 'video_api', None) or getattr(self, 'video_generator', None), 'model', '?')}]，共 {total} 个镜头…",
            0.40,
        )

        # ── 滑动窗口链式提交：前一镜尾帧作为下一镜参考图，保证镜头间画面承接 ──
        _total_pending = max(total, 1)
        done_count = 0
        next_to_submit = 0
        inflight: set = set()

        def _ensure_end_frame(i: int) -> Optional[str]:
            """确保 scene_{i} 有 end_frame.png（已存在则复用，否则现场抽帧），无则返回 None。"""
            if i < 0:
                return None
            scene_dir = os.path.join(self.working_dir, f"scene_{i}")
            video_path = os.path.join(scene_dir, "video.mp4")
            end_frame = os.path.join(scene_dir, "end_frame.png")
            if os.path.exists(end_frame):
                return end_frame
            if os.path.exists(video_path):
                try:
                    from core.compositor.processor import VideoProcessor
                    VideoProcessor.extract_last_frame(video_path, end_frame)
                    return end_frame
                except Exception as e:
                    logger.warning(f"[Pipeline] 镜头 {i} 抽尾帧失败: {e}")
            return None

        async def _submit_one(i: int) -> bool:
            """提交第 i 个镜头；返回是否需要等待其完成（有在途任务）。"""
            self._check_shutdown()
            scene_dir = os.path.join(self.working_dir, f"scene_{i}")
            os.makedirs(scene_dir, exist_ok=True)
            video_path = os.path.join(scene_dir, "video.mp4")

            if os.path.exists(video_path):
                scenes[i].video_file = video_path
                return False

            video_id = self._load_task_json(scene_dir)
            if video_id:
                scenes[i].video_id = video_id
                return True

            prompt = self._get_scene_video_prompt(scenes[i], i)
            ref_images = self._get_scene_ref_images(scenes[i], i)
            # 链式衔接：前一镜尾帧作为本镜参考图（追加在角色图之后，去重）
            prev_end = _ensure_end_frame(i - 1)
            if prev_end and prev_end not in ref_images:
                ref_images.append(prev_end)
            duration = self._get_scene_duration(scenes[i], i)

            video_id = await self.video_api.submit_video(
                prompt=prompt,
                reference_image_paths=ref_images,
                duration=duration,
                width=self._state.video_width,
                height=self._state.video_height,
            )
            scenes[i].video_id = video_id
            self._state.status = StepStatus.RUNNING
            self._save_task_json(scene_dir, {"video_id": video_id})
            return True

        async def _fetch_and_advance(i: int, video_id: str, video_path: str) -> None:
            """等待镜头完成 → 下载 → 抽尾帧 → 推进窗口提交下一个镜头。"""
            nonlocal done_count, next_to_submit
            self._check_shutdown()
            out = await self._wait_for_video_with_retry(video_id, i)
            out.save(video_path)
            scenes[i].video_file = video_path

            end_frame = _ensure_end_frame(i)
            done_count += 1
            await self._emit(
                "video_gen", "running",
                f"镜头进度 {done_count}/{_total_pending}（第 {i + 1} 个已完成）",
                0.40 + 0.35 * done_count / _total_pending,
            )
            self.task_manager.update_state(scenes=[s.model_dump() for s in scenes])

            # 链式推进：提交下一个待生成镜头，保持窗口并发
            while next_to_submit < total:
                nxt = next_to_submit
                next_to_submit += 1
                if await _submit_one(nxt):
                    task = asyncio.create_task(
                        _fetch_and_advance(
                            nxt,
                            scenes[nxt].video_id,
                            os.path.join(self.working_dir, f"scene_{nxt}", "video.mp4"),
                        )
                    )
                    inflight.add(task)
                    break
                # 无需等待（产物已存在/无任务）：继续推进窗口

        # 初始化窗口：先提交前 _CHAIN_WINDOW 个镜头
        while next_to_submit < min(_CHAIN_WINDOW, total):
            if await _submit_one(next_to_submit):
                inflight.add(
                    asyncio.create_task(
                        _fetch_and_advance(
                            next_to_submit,
                            scenes[next_to_submit].video_id,
                            os.path.join(self.working_dir, f"scene_{next_to_submit}", "video.mp4"),
                        )
                    )
                )
            next_to_submit += 1

        self.task_manager.update_state(scenes=[s.model_dump() for s in scenes])

        # 等待全部在途镜头完成（完成的镜头自行推进窗口，新任务在等待期间加入 inflight）
        while inflight:
            done, _pending = await asyncio.wait(
                set(inflight), return_when=asyncio.FIRST_COMPLETED
            )
            for t in done:
                inflight.discard(t)
                if t.cancelled():
                    continue
                exc = t.exception()
                if exc is not None:
                    for other in inflight:
                        other.cancel()
                    raise exc

    async def _wait_for_video_with_retry(
        self, video_id: str, scene_idx: int, max_retries: int = 3
    ):
        """带重试的视频等待。"""
        scene_dir = os.path.join(self.working_dir, f"scene_{scene_idx}")
        for retry in range(max_retries):
            try:
                return await self.video_api.wait_for_video(video_id)
            except Exception as e:
                if retry < max_retries - 1:
                    delay = _RETRY_INTERVAL_BASE_SECONDS * (retry + 1)
                    logger.warning(
                        f"Video {video_id[:16]} retry {retry + 1}/{max_retries}: {e}"
                    )
                    await asyncio.sleep(delay)
                else:
                    tf = os.path.join(scene_dir, "task.json")
                    if os.path.exists(tf):
                        os.remove(tf)
                    raise

    async def _generate_audio(self) -> Optional[object]:
        """通用 TTS 音频生成（EdgeTTS → Silent 降级）。返回 sub_maker。"""
        audio_path = self._get_audio_path()
        # v5.x 产物规范前置：导出旁白纯文本（供外部 Agent/工具处理）
        self._save_narration_txt(self._get_narration_text(), audio_path)
        if os.path.exists(audio_path) and os.path.getsize(audio_path) > 0:
            self._state.combined_audio = audio_path
            logger.info("[MultiScene] audio: file already exists, skipping")
            # 续传：音频已存在则仅重采 cues，避免字幕退回 legacy 启发式
            text = self._get_narration_text()
            return await self._recover_sub_maker(
                text,
                self._state.audio_config,
                self._state.subtitle_config,
            )

        text = self._get_narration_text()
        if not text:
            logger.info("[MultiScene] audio: empty narration text, skipping")
            return None

        total_duration = sum(float(s.duration) for s in self._state.scenes)
        # Batch 3（S4）：audio_config/subtitle_config 已为 BaseTaskState 共享字段
        audio_config = self._state.audio_config
        subtitle_config = self._state.subtitle_config

        await self._emit("audio", "running", f"生成配音 ({len(text)} 字)...", _PROGRESS.audio_end)

        sub_maker = await self._generate_audio_with_fallback(
            output_path=audio_path,
            text=text,
            audio_config=audio_config,
            subtitle_config=subtitle_config,
            duration_sec=total_duration,
            empty_placeholder="",
        )

        self._state.combined_audio = audio_path
        self.task_manager.update_state(combined_audio=audio_path)
        return sub_maker

    async def _generate_subtitles(self, sub_maker: Optional[object] = None) -> None:
        """通用字幕生成（复用 BasePipeline.generate_subtitles_common）。"""
        if not self._state.subtitle_config.enabled:
            return
        texts, durs = self._get_segment_texts_and_durations()
        srt_path, styles_path = await self.generate_subtitles_common(
            segment_texts=texts,
            segment_durations=durs,
            subtitle_config=self._state.subtitle_config,
            sub_maker=sub_maker,
            audio_path=self._state.combined_audio or "",
            screenwriter=self.screenwriter,
            video_width=self._state.video_width,
            video_height=self._state.video_height,
        )
        self._set_subtitle_paths(srt_path, styles_path)

    # ==================================================================
    # 钩子方法（子类可覆盖）
    # ==================================================================

    def _get_init_message(self) -> str:
        return "开始视频生成..."

    def _get_narration_text(self) -> str:
        """配音文本。默认拼接各场景 narration_text。"""
        return "\n\n".join(
            s.narration_text for s in self._state.scenes if s.narration_text
        )

    def _get_segment_texts_and_durations(self) -> tuple:
        """字幕分段文本与时长。默认取各场景 narration_text + duration。"""
        texts = [s.narration_text for s in self._state.scenes if s.narration_text] \
            or [""]
        durs = [float(s.duration) for s in self._state.scenes if s.narration_text] \
            or [5.0]
        return texts, durs

    def _get_audio_path(self) -> str:
        """音频输出路径。子类可覆写（如稿件用 full_narration.mp3）。"""
        return os.path.join(self.working_dir, "combined_narration.mp3")

    def _get_scene_video_prompt(self, scene: SceneTask, index: int) -> str:
        """单场景视频 prompt。默认优先 end_frame_prompt，回退 scene_prompt。"""
        return getattr(scene, "end_frame_prompt", "") or getattr(scene, "scene_prompt", "")

    def _get_scene_ref_images(self, scene: SceneTask, index: int) -> List[str]:
        """单场景参考图列表：本镜头自带的 ref + 全局角色定妆照（保证多镜头人物一致）。"""
        refs = list(getattr(scene, "ref_images", []) or [])
        char = getattr(self._state, "character_ref_image", "") or ""
        if char and os.path.exists(char) and char not in refs:
            refs.append(char)
        return refs

    def _get_scene_duration(self, scene: SceneTask, index: int) -> int:
        """单场景视频时长。默认 max(scene.duration, 3)。"""
        return max(int(getattr(scene, "duration", 5)), 3)

    def _set_subtitle_paths(self, srt_path: str, styles_path: str) -> None:
        """字幕路径写回 state。子类覆写以匹配各自字段名。"""
        self._state.combined_subtitle = srt_path
        if styles_path:
            self._state.subtitle_styles_path = styles_path
        self.task_manager.update_state(
            combined_subtitle=srt_path,
            subtitle_styles_path=styles_path or self._state.subtitle_styles_path,
        )
