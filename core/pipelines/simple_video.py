"""core.pipelines.simple_video — 简单视频生成流水线（类型 1）

用户输入 prompt → 选择模式（t2v/i2v/keyframes/reference）→ 调用 柚创视频 API → 返回视频。
"""

import asyncio
import logging
import os
import re
from typing import Callable, Optional

from core.api.youchuang_video import YouchuangVideoAPI as 柚创VideoAPI
from core.pipelines import BasePipeline, PipelineShutdown
from models.task import SimpleVideoTask, StepStatus

logger = logging.getLogger(__name__)

_PROGRESS_INIT = 0.0
_PROGRESS_SUBMIT = 0.1
_PROGRESS_WAIT = 0.3
_PROGRESS_DONE = 0.9
_PROGRESS_COMPLETED = 1.0
_PROGRESS_FAILED = 0.0


def _friendly_error(e: Exception) -> str:
    """把上游/网络的技术报错翻成用户能懂的人话。"""
    s = str(e)
    low = s.lower()
    if "401" in s or "api key" in low or "unauthorized" in low:
        return "API Key 失效了，请到「我的 → API 配置」换个 Key"
    if "429" in s or "rate" in low or "频率" in s:
        return "用的人太多被限流了，等 1-2 分钟再试"
    if "timeout" in low or "timed out" in low or "超时" in s:
        return "生成超时了，网络或上游排队太久，点重试再试一次"
    if "queue" in low or "队列" in s or "full" in low:
        return "当前模型排队太满，已自动切备用模型仍失败，稍后再试"
    if "content" in low or "reject" in low or "被拒" in s or "内容" in s:
        return "内容被审核拒了，换个说法试试"
    if "network" in low or "connection" in low or "ssl" in low or "certificate" in low:
        return "网络连不上上游服务，检查网络后重试"
    return f"生成失败：{s}"


class SimpleVideoPipeline(BasePipeline):
    """简单视频生成流水线。

    步骤：参数校验 → 提交视频任务 → 轮询等待 → 下载保存。
    支持 resume：通过 task.json 中保存的 video_id 恢复轮询。
    同时支持 2.0（t2v/i2v/keyframes）和 2.5 Flash（text/reference/keyframe）。
    """

    def __init__(
        self,
        api_key: str,
        task_id: str,
        dir_name: str = None,
        chat_model: str = "youchuang-2.0-flash",
        image_model: str = "agnes-image-2.5-flash",
        video_model: str = "agnes-video-2.5-flash",
        video_model_mode: str = "smart",
        progress_callback: Optional[Callable] = None,
        shutdown_event: Optional[asyncio.Event] = None,
    ):
        super().__init__(api_key, task_id, dir_name, progress_callback, shutdown_event)
        self.video_api = 柚创VideoAPI(api_key=api_key, model=video_model, model_mode=video_model_mode)
        self.video_api.shutdown_event = shutdown_event
        self.video_api.on_status = lambda msg: asyncio.create_task(
            self._on_queue_status(msg)
        )

    async def _on_queue_status(self, msg: str):
        # 排队时把任务状态改成 queued，任务列表就显示"排队中"
        if self._state is not None and ("排队" in msg or "等待" in msg):
            self._state.status = StepStatus.QUEUED
            try:
                self.task_manager.update_state(status=StepStatus.QUEUED)
            except Exception:
                pass
        await self._emit("video_gen", "running", msg, _PROGRESS_SUBMIT)

    async def run(self, state: SimpleVideoTask) -> str:
        self._state = state
        self._state.status = StepStatus.RUNNING
        self.task_manager.create(self._state)

        await self._emit("init", "running", f"开始生成 · 模型 [{self.video_api.model}]", _PROGRESS_INIT)

        try:
            video_path = await self._submit_and_wait()
            video_path = self._apply_watermark(video_path)

            self._state.status = StepStatus.COMPLETED
            self._state.final_video_file = video_path
            self.task_manager.update_state(
                status=StepStatus.COMPLETED,
                final_video_file=video_path,
            )
            await self._emit("done", "completed", "视频生成完成!", _PROGRESS_COMPLETED, {"final_video": video_path})
            return video_path

        except PipelineShutdown as e:
            logger.info(f"[Simple] Shutdown: {e}")
            await self._emit("error", "failed", "任务已被中断，可从任务列表续传", _PROGRESS_FAILED)
            raise
        except Exception as e:
            self._state.status = StepStatus.FAILED
            self.task_manager.update_state(status=StepStatus.FAILED)
            await self._emit("error", "failed", _friendly_error(e), _PROGRESS_FAILED)
            raise

    def _get_watermark_language_text(self) -> str:
        return self._state.prompt

    def _on_video_progress(self, status: str, progress, msg: str = ""):
        """轮询回调：把上游实时进度透传给前端，避免干等时界面静止。"""
        try:
            pct = int(float(progress or 0))
        except Exception:
            pct = 0
        text = msg or f"视频生成中… {pct}%"
        prog = _PROGRESS_WAIT + (pct / 100.0) * (_PROGRESS_DONE - _PROGRESS_WAIT)
        try:
            asyncio.create_task(self._emit("video_gen", "running", text, round(prog, 3)))
        except RuntimeError:
            pass

    async def _submit_and_wait(self) -> str:
        video_path = os.path.join(self.working_dir, "final_video.mp4")

        if os.path.exists(video_path):
            logger.info("[Simple] Video already exists, skipping")
            return video_path

        saved_video_id = self._load_task_json(self.working_dir)
        if saved_video_id:
            logger.info(f"[Simple] Resuming from saved task.json video_id: {saved_video_id}")
            self._state.video_id = saved_video_id
            self.task_manager.update_state(video_id=saved_video_id)
            await self._emit("video_gen", "running", f"恢复轮询视频任务 {saved_video_id[:16]}...", _PROGRESS_WAIT)
            video_output = await self.video_api.wait_for_video(saved_video_id, self._on_video_progress)
            video_output.save(video_path)
            return video_path

        if self._state.video_id:
            logger.info(f"[Simple] Resuming from state video_id: {self._state.video_id}")
            self._save_task_json(self.working_dir, {"video_id": self._state.video_id})
            await self._emit("video_gen", "running", f"恢复轮询视频任务 {self._state.video_id[:16]}...", _PROGRESS_WAIT)
            video_output = await self.video_api.wait_for_video(self._state.video_id, self._on_video_progress)
            video_output.save(video_path)
            return video_path

        # 构建参考图列表
        ref_images = []
        if self._state.reference_image:
            ref_images.append(self._state.reference_image)
        if self._state.end_frame_image:
            ref_images.append(self._state.end_frame_image)
        # 2.5 Flash 多参考图
        if getattr(self._state, "scene_reference_images", None):
            ref_images.extend(self._state.scene_reference_images)

        await self._emit("video_gen", "running", f"提交视频任务 [{self.video_api.model}]...", _PROGRESS_SUBMIT)

        _has_chinese = bool(re.search(r'[\u4e00-\u9fff]', self._state.prompt))
        _sep = "--- 请严格按照以下描述生成图像/视频 ---" if _has_chinese else "--- Generate image/video strictly based on the following description ---"
        full_prompt = f"{self._state.system_prompt.strip()}\n\n{_sep}\n{self._state.prompt}" if self._state.system_prompt.strip() else self._state.prompt

        # 根据模型自动选择提交方式（封装为可重新提交的函数，避免失败重拍时反复轮询死任务 ID）
        async def _submit_once() -> str:
            if "2.5" in self.video_api.model and self.video_api.model.startswith("agnes-"):
                # 2.5 Flash：根据 mode 区分
                mode = getattr(self._state, "mode", None)
                mode_str = mode.value if hasattr(mode, "value") else str(mode)

                if mode_str in ("reference", "i2v", "ti2vid"):
                    # 图生视频/多参考图
                    if len(ref_images) >= 1:
                        return await self.video_api.submit_video(
                            prompt=full_prompt,
                            reference_image_paths=ref_images[:5],
                            duration=self._state.duration,
                            width=self._state.video_width,
                            height=self._state.video_height,
                            seed=self._state.seed,
                        )
                    raise RuntimeError("图生视频需要至少一张参考图")
                elif mode_str in ("keyframe", "keyframes"):
                    # 关键帧动画：首帧 + 尾帧走 2.5 原生 keyframe（与竞品对齐）
                    if self._state.reference_image or self._state.end_frame_image:
                        return await self.video_api.submit_video(
                            prompt=full_prompt,
                            reference_image_paths=[],
                            first_frame=self._state.reference_image,
                            last_frame=self._state.end_frame_image,
                            duration=self._state.duration,
                            width=self._state.video_width,
                            height=self._state.video_height,
                            seed=self._state.seed,
                        )
                    raise RuntimeError("关键帧动画需要首帧和尾帧")
                else:
                    # 文生视频
                    return await self.video_api.submit_video(
                        prompt=full_prompt,
                        duration=self._state.duration,
                        width=self._state.video_width,
                        height=self._state.video_height,
                        seed=self._state.seed,
                    )
            else:
                # 第三方网关或 2.0 模型：按模式传首尾帧或参考图
                _mode = getattr(self._state, "mode", None)
                _mode_str = _mode.value if hasattr(_mode, "value") else str(_mode)
                if not self.video_api.model.startswith("agnes-") and _mode_str in ("keyframe", "keyframes"):
                    return await self.video_api.submit_video(
                        prompt=full_prompt,
                        reference_image_paths=[],
                        first_frame=self._state.reference_image,
                        last_frame=self._state.end_frame_image,
                        duration=self._state.duration,
                        width=self._state.video_width,
                        height=self._state.video_height,
                        seed=self._state.seed,
                        negative_prompt=self._state.negative_prompt,
                    )
                return await self.video_api.submit_video(
                    prompt=full_prompt,
                    reference_image_paths=ref_images,
                    duration=self._state.duration,
                    width=self._state.video_width,
                    height=self._state.video_height,
                    seed=self._state.seed,
                    negative_prompt=self._state.negative_prompt,
                )

        is_external = not str(self.video_api.model or "").startswith("agnes-")
        max_attempts = 1 if is_external else 2  # 付费外部模型不做盲目自动重拍，避免重复扣费
        video_output = None
        for attempt in range(1, max_attempts + 1):
            video_id = await _submit_once()
            self._state.video_id = video_id
            self._state.status = StepStatus.RUNNING
            self._save_task_json(self.working_dir, {"video_id": video_id})
            self.task_manager.update_state(video_id=video_id, status=StepStatus.RUNNING)

            await self._emit("video_gen", "running", "排队中，等待视频生成…", _PROGRESS_WAIT)
            try:
                video_output = await self.video_api.wait_for_video(video_id, self._on_video_progress)
                break
            except Exception as e:
                msg = str(e).lower()
                if "cancelled by user" in msg or (self.video_api.shutdown_event and self.video_api.shutdown_event.is_set()):
                    raise
                if attempt >= max_attempts:
                    raise
                logger.warning(f"[Simple] 视频任务 {video_id[:12]} 失败({e})，重新提交新任务（第 {attempt + 1} 次）…")
                await self._emit("video_gen", "running", "生成失败，已重新提交新任务…", _PROGRESS_WAIT)
                self._state.video_id = ""
                try:
                    self._save_task_json(self.working_dir, {})
                except Exception:
                    pass
        if video_output is None:
            raise RuntimeError("视频生成未返回结果")
        video_output.save(video_path)

        await self._emit("video_gen", "completed", "视频生成完成", _PROGRESS_DONE)
        return video_path