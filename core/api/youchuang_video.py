"""core.api.youchuang_video — 柚创 Video API 封装（自动适配 2.0 / 2.5 Flash）"""

import asyncio
import base64
import json
import logging
import mimetypes
import os
import random
import threading
import time
from typing import List, Optional

import requests

from core.api.error_collector import collect_error, collect_error_from_exception
from core.api.error_taxonomy import classify as classify_upstream_error
from core.api.http_session import http_get, http_post
from core.api.key_manager import get_key_ring
from core.api.rate_limiter import get_rate_limiter, get_video_submit_limiter
from core.config import get_youchuang_base_url, get_youchuang_api_root
from core.model_capabilities import (
    clamp_duration,
    get_video_capabilities,
    ratio_from_size,
)
from utils.image_normalizer import normalize_reference_path
from utils.video import download_video
from utils.network import describe_network_error, is_network_infra_error

logger = logging.getLogger(__name__)

DURATION_PRESETS = {
    5: (121, 24),
    10: (241, 24),
    15: (361, 24),
    18: (409, 24),
    20: (409, 24),
}

_UPLOAD_RETRY_BASE_DELAY_SECONDS = 30

MODEL_25 = "agnes-video-2.5-flash"
MODEL_20 = "agnes-video-v2.0"
MODEL_MODE_SMART = "smart"
MODEL_MODE_ONLY25 = "only25"
MODEL_MODE_ONLY20 = "only20"
_VALID_MODEL_MODES = (MODEL_MODE_SMART, MODEL_MODE_ONLY25, MODEL_MODE_ONLY20)
_SMART_PROBE_INTERVAL = 180.0  # 智能排队期间每约 3 分钟探测一次 2.0 渠道

# 进程内视频模型运行状态（供前端「模型选择」展示最近一次真实提交的情况）
# state: available / queue_full / unavailable / busy
_VIDEO_RUNTIME_STATUS: dict = {}
_VIDEO_STATUS_LOCK = threading.Lock()


def _set_runtime_status(model: str, state: str, detail: str = ""):
    with _VIDEO_STATUS_LOCK:
        _VIDEO_RUNTIME_STATUS[model] = {"state": state, "detail": detail, "updated_at": time.time()}


def get_video_runtime_status() -> dict:
    with _VIDEO_STATUS_LOCK:
        return {k: dict(v) for k, v in _VIDEO_RUNTIME_STATUS.items()}


def normalize_model_mode(mode: str) -> str:
    """把前端/旧配置的各种写法统一成 smart / only25 / only20。"""
    m = (mode or "").strip().lower()
    if m in ("25", "2.5", "only25", MODEL_25):
        return MODEL_MODE_ONLY25
    if m in ("20", "2.0", "only20", MODEL_20):
        return MODEL_MODE_ONLY20
    if m in _VALID_MODEL_MODES:
        return m
    return MODEL_MODE_SMART


def probe_video_model(model_id: str, key: str = "") -> dict:
    """轻量探测单个视频模型当前是否可达（不创建任务、不消耗额度）。

    向 /v1/videos 发送只带 model + 空 prompt 的请求：
    - 渠道正常：官方先做参数校验，返回 400/422「prompt is required」，说明模型可达；
    - 渠道故障：网关直接返回 500 get_channel_failed / 404 model_not_found；
    - 队列已满：返回 503 video_queue_full；
    - 额度/Key 问题：401/403。
    空 prompt 一定会在真正建任务之前被拒绝，所以不会产生视频任务。
    """
    if not key:
        try:
            key = get_key_ring().next()
        except Exception:
            key = ""
    if not key:
        return {"model": model_id, "state": "unavailable", "detail": "未配置视频 API Key"}
    try:
        resp = http_post(
            f"{get_youchuang_base_url('video')}/videos",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model_id, "prompt": ""},
            timeout=(6, 10),
        )
    except requests.exceptions.RequestException:
        return {"model": model_id, "state": "unavailable", "detail": "网络异常"}

    body = {}
    try:
        body = resp.json()
    except Exception:
        pass
    err = body.get("error") if isinstance(body.get("error"), dict) else {}
    code = err.get("code") or body.get("code") or ""
    if resp.status_code in (400, 422):
        state, detail = "available", "接口可达"
    elif code == "video_queue_full":
        state, detail = "queue_full", "官方队列已满，提交后会一直排队等待"
    elif code == "model_not_found":
        state, detail = "unavailable", "模型当前不可用"
    elif code in ("get_channel_failed", "fail_to_fetch_task"):
        state, detail = "unavailable", "上游渠道暂时不可用（时好时坏）"
    elif resp.status_code in (401, 403):
        state, detail = "unavailable", "额度不足或 Key 无效"
    elif resp.status_code == 429:
        state, detail = "busy", "请求过于频繁，请稍后再试"
    elif resp.status_code >= 500:
        state, detail = "unavailable", "服务暂时不可用"
    else:
        state, detail = "available", "接口可达"
    return {"model": model_id, "state": state, "detail": detail}


_MODEL_PROBE_CACHE: dict = {"at": 0.0, "data": None}
_MODEL_PROBE_LOCK = threading.Lock()
_MODEL_PROBE_TTL = 45.0  # 秒：缓存探测结果，避免多标签页/轮询并发刷爆上游接口


def _probe_all_video_models_uncached() -> dict:
    from concurrent.futures import ThreadPoolExecutor
    from core.config import MODEL_CATALOG
    results = []
    try:
        key = get_key_ring().next()
    except Exception:
        key = ""
    runtime = get_video_runtime_status()
    now = time.time()

    catalog = list(MODEL_CATALOG.get("video", []))
    # 真正并发探测（每个探测内部最多 8 秒超时），避免顺序探测耗时 N×8 秒
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix="yc-model-probe") as pool:
        infos = list(pool.map(lambda it: probe_video_model(it["id"], key=key), catalog))

    for item, info in zip(catalog, infos):
        mid, name = item["id"], item["name"]
        state, detail = info["state"], info["detail"]
        rt = runtime.get(mid) or {}
        queue_recent = (
            rt.get("state") == "queue_full"
            and (now - float(rt.get("updated_at") or 0)) < 300
        )
        if state == "available" and queue_recent:
            detail = "接口可达 · 最近提交遇到排队，可挂机等待"
        results.append({
            "id": mid,
            "name": name,
            "state": state,
            "detail": detail,
            "queue_recent": queue_recent,
        })

    return {"models": results, "checked_at": now}


def probe_video_models() -> dict:
    """带 45 秒 TTL 缓存的并发模型探测，并合并最近一次真实提交的排队记录。"""
    now = time.time()
    with _MODEL_PROBE_LOCK:
        cached = _MODEL_PROBE_CACHE.get("data")
        if cached is not None and now - _MODEL_PROBE_CACHE.get("at", 0) < _MODEL_PROBE_TTL:
            return cached
        result = _probe_all_video_models_uncached()
        _MODEL_PROBE_CACHE["at"] = time.time()
        _MODEL_PROBE_CACHE["data"] = result
        return result


class _SwitchModel(Exception):
    """运行中用户请求切换视频模型（内部信号）。"""

    def __init__(self, mode: str):
        super().__init__(mode)
        self.mode = mode


class VideoOutput:
    def __init__(self, fmt: str, ext: str, data: str):
        self.fmt = fmt
        self.ext = ext
        self.data = data

    def save(self, path: str) -> None:
        if self.fmt == "url":
            download_video(self.data, path)
        else:
            with open(path, "wb") as f:
                f.write(self.data if isinstance(self.data, bytes) else self.data.encode())


class YouchuangVideoAPI:
    """柚创 Video 生成 API 封装（自动适配 2.0 / 2.5 Flash）"""

    def __init__(
        self,
        api_key: str,
        model: str = "agnes-video-2.5-flash",
        default_duration: int = 5,
        max_retries: int = 5,
        retry_base_delay: float = 30.0,
        model_mode: str = MODEL_MODE_SMART,
        queue_budget_minutes: Optional[int] = None,
    ):
        self.api_key = api_key
        self.model = model
        self.model_mode = normalize_model_mode(model_mode)
        self._pending_switch = None
        self._switch_event = None
        self.default_duration = default_duration
        self.max_retries = max_retries
        self.retry_base_delay = retry_base_delay
        if queue_budget_minutes is None:
            from core.config import get_video_queue_budget_minutes

            queue_budget_minutes = get_video_queue_budget_minutes()
        self.queue_budget_minutes = max(0, int(queue_budget_minutes or 0))
        self.queue_budget_seconds = self.queue_budget_minutes * 60.0
        self.shutdown_event = None
        # 状态回调：提交/限流/排队时给上层（流水线）吐实时文案，避免用户干等无反馈
        self.on_status = None
        self._base_headers = {"Content-Type": "application/json"}
        self.headers = dict(self._base_headers)
        self._external_base_url = ""
        self._external_api_key = api_key

    def _external_gateway(self) -> tuple:
        """解析并在实例生命周期内锁定外部网关地址与 Key（避免运行中改配置导致轮询漂移）。"""
        if not self._external_base_url:
            from core.config import get_external_base_url, resolve_external_api_key
            self._external_base_url = get_external_base_url("video", self.model)
            self._external_api_key = resolve_external_api_key("video", self.model, self.api_key) or self.api_key
        return self._external_base_url, self._external_api_key

    def _notify_status(self, message: str):
        try:
            if self.on_status:
                self.on_status(message)
        except Exception:
            pass

    def _auth_headers(self) -> dict:
        key = get_key_ring().next()
        h = dict(self._base_headers)
        h["Authorization"] = f"Bearer {key}"
        logger.info(f"[YouchuangVideo] Using API Key ...{key[-6:]}")
        return h

    def _path_to_b64(self, path: str) -> str:
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        mime = mimetypes.guess_type(path)[0] or "image/png"
        return f"data:{mime};base64,{b64}"

    async def _resolve_image_ref(self, ref: str) -> str:
        if ref.startswith(("http://", "https://")):
            return ref
        if ref.startswith("data:"):
            return ref
        if os.path.exists(ref):
            return self._path_to_b64(ref)
        return ref

    async def _upload_image_to_url(self, image_path: str, retries: int = 3) -> Optional[str]:
        attempt = 0
        while attempt < retries:
            if self.shutdown_event and self.shutdown_event.is_set():
                return None
            try:
                b64_data = self._path_to_b64(image_path)
                payload = {
                    "model": "agnes-image-2.5-flash",
                    "prompt": "Keep the image exactly as it is",
                    "n": 1,
                    "size": "1024x1024",
                    "extra_body": {"response_format": "url", "image": b64_data},
                }
                resp = await asyncio.to_thread(
                    http_post,
                    f"{get_youchuang_base_url('image')}/images/generations",
                    headers=self._auth_headers(),
                    json=payload,
                    timeout=(30, 120),
                )
                if resp.status_code == 200:
                    result = resp.json()
                    data_list = result.get("data", [])
                    if data_list and data_list[0].get("url"):
                        return data_list[0]["url"]
            except Exception as e:
                logger.warning(f"[YouchuangVideo] Image upload failed: {e}")
            attempt += 1
        return None

    _FRAME_LIMITS = {"1080p": 169, "720p": 409, "480p": 961}

    @staticmethod
    def _get_max_frames(width: int, height: int) -> int:
        pixels = width * height
        if pixels > 1280 * 720:
            return 169
        elif pixels > 854 * 480:
            return 409
        else:
            return 961

    def _get_frame_config(self, duration: Optional[int] = None,
                          width: int = 1152, height: int = 768) -> tuple:
        d = duration or self.default_duration
        max_nf = self._get_max_frames(width, height)
        if d in DURATION_PRESETS:
            nf, fr = DURATION_PRESETS[d]
            if nf <= max_nf:
                return nf, fr
            return max_nf, fr
        best = None
        for nf in range(9, min(410, max_nf + 1), 8):
            fr = round(nf / d)
            if 1 <= fr <= 60:
                best = (nf, fr)
        return best or DURATION_PRESETS[5]

    async def _poll_task(self, video_id: str, interval: int = 3,
                          max_poll_duration: int = 0,
                          max_consecutive_failures: int = 30,
                          progress_callback=None) -> dict:
        last_status = ""
        consecutive_failures = 0
        start_time = asyncio.get_event_loop().time()

        while True:
            if self.shutdown_event and self.shutdown_event.is_set():
                raise RuntimeError("Video generation cancelled by user")

            elapsed = asyncio.get_event_loop().time() - start_time
            if max_poll_duration > 0 and elapsed > max_poll_duration:
                raise RuntimeError(f"Polling timed out after {max_poll_duration}s")

            try:
                if self._is_external_model():
                    base, ext_key = self._external_gateway()
                    query_url = f"{base}/videos/{video_id}"
                    poll_headers = {
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {ext_key}",
                    }
                else:
                    await get_rate_limiter().acquire_async()
                    # 官方规则：所有模式都推荐带 model_name（仅 text 模式可省略）
                    query_url = f"{get_youchuang_api_root('video')}/agnesapi?video_id={video_id}&model_name={self.model}"
                    poll_headers = self._auth_headers()
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        http_get,
                        query_url,
                        headers=poll_headers,
                        timeout=15,
                    ),
                    timeout=30,
                )
                resp.raise_for_status()
                result = resp.json()
                status = str(result.get("status", "") or "").lower()
                progress = result.get("progress", 0) or 0

                consecutive_failures = 0
                if progress_callback:
                    progress_callback(status, progress, "")

                if status != last_status:
                    logger.info(f"[YouchuangVideo] status={status} progress={progress}%")
                    last_status = status

                if status in ("completed", "succeeded", "success", "done"):
                    return result
                if status in ("failed", "error", "cancelled", "canceled"):
                    err = result.get("error") or result.get("message") or "unknown"
                    if isinstance(err, dict):
                        err = err.get("message") or err.get("detail") or str(err)
                    raise RuntimeError(f"Video generation failed ({status}): {str(err)[:300]}")
            except (requests.exceptions.RequestException, asyncio.TimeoutError) as e:
                consecutive_failures += 1
                if consecutive_failures >= max_consecutive_failures:
                    if is_network_infra_error(e):
                        friendly = describe_network_error(e)
                        if friendly:
                            raise RuntimeError(friendly)
                    raise RuntimeError(f"Polling failed after {max_consecutive_failures} errors")

            # 指数退避：前 60s 每 3s（快任务早感知），60-180s 每 8s，之后每 15s（减少免费额度浪费）
            if elapsed < 60:
                wait_s = 3
            elif elapsed < 180:
                wait_s = 8
            else:
                wait_s = 15
            await asyncio.sleep(wait_s)

    def _parse_error_message(self, status_code: int, error_text: str) -> str:
        try:
            data = json.loads(error_text)
            message = data.get('message', '') or data.get('detail', '')
            param = data.get('data', {}).get('param', '') if isinstance(data.get('data'), dict) else ''
            code = data.get('code', '') or (data.get('error') or {}).get('code', '')
        except Exception:
            message = error_text
            param = ''
            code = ''

        # 与竞品对齐：先按错误分类表判断「是否值得重试」与错误类别
        rule = classify_upstream_error(status_code, code, message)
        if rule.reason == 'content_blocked':
            return '输入内容未通过安全审核，请修改提示词后重试'

        if status_code == 400:
            if 'invalid mode' in message.lower() or code == 'invalid_request':
                if param == 'mode':
                    return '视频生成模式参数错误，请检查生成模式设置'
                return '视频生成请求参数错误，请稍后重试'
            if 'required' in message.lower():
                if 'mode' in message.lower():
                    return '缺少视频生成模式参数'
                return '缺少必要的视频生成参数'
            return '视频生成请求被拒绝，请检查输入内容'
        elif status_code == 401:
            return '视频 API Key 无效或已过期，请在设置中更新'
        elif status_code == 429:
            return '视频生成请求过于频繁，请稍后重试'
        elif status_code >= 500:
            return '视频生成服务暂时不可用，请稍后重试'
        return '视频生成失败，请稍后重试'

    # ── 可唤醒等待 / 运行中切换 ────────────────────────

    async def _sleep_wakeable(self, seconds: float) -> str:
        """可被「切换模型 / 取消」立即唤醒的等待；返回 timeout / switch / shutdown。"""
        deadline = time.monotonic() + seconds
        while True:
            if self._pending_switch:
                return "switch"
            if self.shutdown_event and self.shutdown_event.is_set():
                return "shutdown"
            remain = deadline - time.monotonic()
            if remain <= 0:
                return "timeout"
            await asyncio.sleep(min(0.5, remain))

    def _check_interrupts(self, allow_switch: bool = True):
        if self.shutdown_event and self.shutdown_event.is_set():
            raise RuntimeError("Video generation cancelled by user")
        if allow_switch and self._pending_switch:
            mode = self._pending_switch
            self._pending_switch = None
            raise _SwitchModel(mode)

    def request_model_switch(self, mode: str):
        """运行中切换视频模型：smart / only25 / only20，排队等待中 1 秒内生效。"""
        mode = normalize_model_mode(mode)
        self._pending_switch = mode
        self.model_mode = mode

    def _is_external_model(self) -> bool:
        """非 agnes- 前缀的模型走外部网关协议（如 Infistar 多模型网关）。

        用户在前端「模型地址 + 视频模型 + 视频专用 Key」里填入第三方
        网关信息后即可生效；Agnes 官方模型仍走原有 2.0/2.5 与智能调度。
        """
        return not str(self.model or "").startswith("agnes-")

    async def _build_external_payload(
        self,
        prompt: str,
        reference_image_paths: List[str],
        duration: Optional[int],
        width: int,
        height: int,
        seed: Optional[int],
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        reference_audio_urls: Optional[List[str]] = None,
        resolution: Optional[str] = None,
    ) -> tuple:
        """按 Infistar（OpenAI 兼容视频网关）文档构造请求体，并按能力表裁剪参数。"""
        caps = get_video_capabilities(self.model)
        supports = caps.get("supports") or {}
        seconds = clamp_duration(self.model, duration or self.default_duration)
        ratio = ratio_from_size(self.model, width, height)
        short_edge = min(width or 0, height or 0)
        # 上游各模型分辨率口径不一：wan3.0 仅 480p，MiniMax-H3 无 720p（768p/1080p）
        req_res = " ".join(str(resolution or "").split())[:32]
        req_res = {"720P": "720p", "1080P": "1080p"}.get(req_res, req_res)
        ml = (self.model or "").lower()
        if req_res:
            resolved_res = req_res
        elif "wan3.0" in ml:
            resolved_res = "480p"
        elif "minimax-h3" in ml:
            resolved_res = "1080p" if short_edge >= 1080 else "768p"
        else:
            resolved_res = "1080p" if short_edge >= 1080 else "720p"
        payload: dict = {
            "model": self.model,
            "prompt": prompt,
            "duration": seconds,
            "resolution": resolved_res,
            "ratio": ratio,
        }
        if seed is not None and supports.get("seed", True):
            payload["metadata"] = {"seed": int(seed)}

        refs = []
        if supports.get("reference_images", True):
            for p in reference_image_paths or []:
                if not p:
                    continue
                refs.append(await self._resolve_image_ref(p))
        first = ""
        last = ""
        if supports.get("first_frame", True):
            first = await self._resolve_image_ref(first_frame) if first_frame else ""
        if supports.get("last_frame", True):
            last = await self._resolve_image_ref(last_frame) if last_frame else ""

        # 与竞品同序：keyframe > reference > text
        if first or last:
            if first:
                payload["image"] = first
            if last:
                payload["last_frame"] = last
            mode_desc = "external-keyframe"
        elif refs:
            max_refs = max(0, int((caps.get("supports") or {}).get("max_reference_images", 0) or 0))
            use_refs = refs[:max_refs]
            if not use_refs:
                mode_desc = "external-text-to-video"
            else:
                payload["content"] = [
                    {
                        "type": "image_url",
                        "image_url": {"url": url},
                        "role": "reference_image",
                    }
                    for url in use_refs
                ] + [{"type": "text", "text": prompt}]
                mode_desc = f"external-reference ({len(use_refs)} refs)"
        else:
            mode_desc = "external-text-to-video"

        audios = []
        if supports.get("reference_audio", True):
            max_audios = max(0, int(supports.get("max_reference_audios", 0) or 0))
            audios = [
                u.strip() for u in (reference_audio_urls or [])
                if isinstance(u, str) and u.strip().startswith(("http://", "https://"))
            ][:max_audios]
        if audios:
            payload["reference_audios"] = audios
        return payload, mode_desc

    async def _submit_external_with_retry(
        self,
        payload: dict,
        mode_desc: str,
        progress_callback=None,
    ) -> str:
        """外部网关提交：独立的有限重试（不进入 Agnes 的无限排队逻辑）。"""
        base, ext_key = self._external_gateway()
        if not base or "agnes-ai" in base:
            raise RuntimeError(
                f"模型 {self.model} 是第三方模型，当前网关仍指向 Agnes 官方。"
                "请先在「设置 → 供应商与付费模型」将视频供应商切换为 Infistar 或自定义网关"
            )
        url = f"{base}/videos"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {ext_key}",
        }
        attempt = 0
        max_attempts = max(1, int(self.max_retries or 5))
        from core.cost import log_cost_event, estimate_video_cost
        _dur = payload.get("duration", 5) if isinstance(payload, dict) else 5
        _est = estimate_video_cost(self.model, _dur)
        while attempt < max_attempts:
            self._check_interrupts(allow_switch=False)
            try:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        http_post, url, headers=headers, json=payload, timeout=(15, 60),
                    ),
                    timeout=90,
                )
            except (requests.exceptions.RequestException, asyncio.TimeoutError) as e:
                log_cost_event("", "video", self.model, _dur, _est, attempt + 1, "failed", str(e)[:120])
                if attempt >= max_attempts - 1:
                    if is_network_infra_error(e):
                        friendly = describe_network_error(e)
                        if friendly:
                            raise RuntimeError(friendly)
                    raise RuntimeError("外部视频网关连接失败，请检查模型地址和网络后重试")
                await self._sleep_wakeable(min(self.retry_base_delay * (attempt + 1), 60.0))
                self._check_interrupts(allow_switch=False)
                attempt += 1
                continue

            if resp.status_code == 200:
                video_id = self._extract_video_id(resp)
                log_cost_event("", "video", self.model, _dur, _est, attempt + 1,
                               "submitted" if video_id else "failed",
                               "" if video_id else "no task id")
                if video_id:
                    self._notify_status(f"已提交到外部模型网关（{self.model}），开始生成…")
                    return video_id
                raise RuntimeError("外部视频网关返回成功但没有任务 ID")

            try:
                body = resp.json()
                code = (body.get("error") or {}).get("code") or body.get("code") or ""
                message = body.get("message") or (body.get("error") or {}).get("message") or ""
            except Exception:
                code, message = "", (resp.text or "")[:300]
            rule = classify_upstream_error(resp.status_code, code, message)
            log_cost_event("", "video", self.model, _dur, _est, attempt + 1, "failed",
                           f"HTTP {resp.status_code} {code} {message[:100]}")
            logger.warning(
                f"[YouchuangVideo] external gateway HTTP {resp.status_code} "
                f"code={code!r} retryable={rule.retryable} ({rule.reason})"
            )
            if not rule.retryable:
                if rule.reason == "content_blocked":
                    raise RuntimeError("输入内容未通过安全审核，请修改提示词后重试")
                raise RuntimeError(self._parse_error_message(resp.status_code, resp.text[:500]))
            if attempt >= max_attempts - 1:
                raise RuntimeError(self._parse_error_message(resp.status_code, resp.text[:500]))
            delay = min(self.retry_base_delay * (attempt + 1), 60.0)
            self._notify_status(f"外部模型网关繁忙，约 {delay:.0f} 秒后重试（{attempt + 1}/{max_attempts}）…")
            await self._sleep_wakeable(delay)
            self._check_interrupts(allow_switch=False)
            attempt += 1
        raise RuntimeError("外部视频网关重试次数已用尽")

    @staticmethod
    def _extract_video_id(resp) -> str:
        try:
            result = resp.json()
        except Exception:
            return ""
        return result.get("video_id") or result.get("task_id") or result.get("id") or ""

    async def _try_submit_20_once(self, payload20: dict) -> str:
        """智能模式下对 2.0 的单次快速试探：成功返回 video_id，否则空串。"""
        try:
            await get_video_submit_limiter().acquire_async()
            resp = await asyncio.wait_for(
                asyncio.to_thread(
                    http_post,
                    f"{get_youchuang_base_url('video')}/videos",
                    headers=self._auth_headers(),
                    json=payload20,
                    timeout=(8, 20),
                ),
                timeout=35,
            )
        except (requests.exceptions.RequestException, asyncio.TimeoutError):
            return ""
        if resp.status_code == 200:
            vid = self._extract_video_id(resp)
            if vid:
                _set_runtime_status(MODEL_20, "available", "提交成功")
                return vid
        else:
            try:
                _b = resp.json()
                _c = (_b.get("error") or {}).get("code") or _b.get("code") or ""
            except Exception:
                _c = ""
            if _c in ("get_channel_failed", "model_not_found"):
                _set_runtime_status(MODEL_20, "unavailable", "上游渠道暂时不可用")
        return ""

    async def _submit_with_retry(
        self,
        payload: dict,
        mode_desc: str,
        payload_alt_20: Optional[dict] = None,
        allow_switch: bool = True,
    ) -> str:
        attempt = 0
        url = f"{get_youchuang_base_url('video')}/videos"
        while attempt < self.max_retries:
            self._check_interrupts(allow_switch)
            try:
                await get_video_submit_limiter().acquire_async()
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        http_post,
                        url,
                        headers=self._auth_headers(),
                        json=payload,
                        timeout=(15, 60),
                    ),
                    timeout=90,
                )

                if resp.status_code == 200:
                    video_id = self._extract_video_id(resp)
                    if video_id:
                        _set_runtime_status(self.model, "available", "提交成功")
                        return video_id

                if resp.status_code == 429:
                    delay = self.retry_base_delay * (attempt + 1)
                    logger.warning(f"[YouchuangVideo] 429, retry in {delay:.0f}s...")
                    self._notify_status(f"线路繁忙，自动重试中…（约 {delay:.0f} 秒）")
                    wr = await self._sleep_wakeable(delay)
                    if wr == "shutdown":
                        raise RuntimeError("Video generation cancelled by user")
                    self._check_interrupts(allow_switch)
                    attempt += 1
                    continue

                if resp.status_code >= 500:
                    try:
                        _body = resp.json()
                        _code = (_body.get("error") or {}).get("code") or _body.get("code") or ""
                    except Exception:
                        _code = ""
                    if _code == "model_not_found":
                        raise RuntimeError(f"model {self.model} unavailable: {_code}")
                    if _code in ("video_queue_full", "fail_to_fetch_task"):
                        # ===== 无限排队：可取消 / 可切换模型 / 智能模式定时探测 2.0 =====
                        _set_runtime_status(self.model, "queue_full", "官方队列已满，排队中")
                        _queue_wait = 0.0
                        _queue_started = time.monotonic()
                        _last_probe = 0.0
                        while True:
                            self._check_interrupts(allow_switch)
                            if self.queue_budget_seconds > 0:
                                _spent = time.monotonic() - _queue_started
                                if _spent >= self.queue_budget_seconds:
                                    _set_runtime_status(self.model, "queue_full", "等待预算已用完")
                                    raise RuntimeError(
                                        f"排队等待已达到设定的 {self.queue_budget_minutes} 分钟仍未排上，"
                                        f"已自动停止；可稍后重试、取消排队预算限制，或切换其他模型"
                                    )
                            _delay = 30.0 + random.uniform(0, 30.0)
                            _queue_wait += _delay
                            logger.warning(
                                f"[YouchuangVideo] {self.model} 队列满 (queue_full), "
                                f"已等待 {_queue_wait:.0f}s, 继续重试..."
                            )
                            self._notify_status(
                                f"排队中：{self.model} 官方队列已满，已等待 {int(_queue_wait)} 秒；"
                                f"每 30~60 秒自动重试，可随时切换模型或取消，任务会一直挂着直到排上并生成"
                            )
                            wr = await self._sleep_wakeable(_delay)
                            if wr == "shutdown":
                                raise RuntimeError("Video generation cancelled by user")
                            self._check_interrupts(allow_switch)

                            # 智能模式：当前在等 2.5 时，每约 3 分钟探测一次 2.0，恢复则自动切过去
                            if (
                                self.model == MODEL_25
                                and payload_alt_20
                                and self.model_mode == MODEL_MODE_SMART
                            ):
                                now_ts = time.time()
                                if now_ts - _last_probe >= _SMART_PROBE_INTERVAL:
                                    _last_probe = now_ts
                                    _p = await asyncio.to_thread(probe_video_model, MODEL_20)
                                    if _p.get("state") in ("available", "queue_full"):
                                        self._notify_status("检测到 2.0 渠道恢复，正在自动切换尝试…")
                                        _vid20 = await self._try_submit_20_once(payload_alt_20)
                                        if _vid20:
                                            self.model = MODEL_20
                                            return _vid20
                                        self._notify_status("2.0 自动切换未成功，继续在 2.5 Flash 排队…")

                            try:
                                await get_video_submit_limiter().acquire_async()
                                _qresp = await asyncio.wait_for(
                                    asyncio.to_thread(
                                        http_post,
                                        url,
                                        headers=self._auth_headers(),
                                        json=payload,
                                        timeout=(15, 60),
                                    ),
                                    timeout=90,
                                )
                            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError, asyncio.TimeoutError):
                                continue
                            if _qresp.status_code == 200:
                                _qid = self._extract_video_id(_qresp)
                                if _qid:
                                    _set_runtime_status(self.model, "available", "提交成功")
                                    return _qid
                                continue
                            if _qresp.status_code == 429:
                                await self._sleep_wakeable(10)
                                continue
                            if _qresp.status_code >= 500:
                                try:
                                    _qbody = _qresp.json()
                                    _qcode = (_qbody.get("error") or {}).get("code") or _qbody.get("code") or ""
                                except Exception:
                                    _qcode = ""
                                if _qcode == "model_not_found":
                                    raise RuntimeError(f"model {self.model} unavailable: {_qcode}")
                                if _qcode not in ("video_queue_full", "fail_to_fetch_task"):
                                    logger.warning(
                                        f"[YouchuangVideo] 排队期间上游异常 HTTP {_qresp.status_code}: "
                                        f"{_qresp.text[:120]}，继续排队重试"
                                    )
                                continue
                            logger.warning(
                                f"[YouchuangVideo] 排队期间返回 HTTP {_qresp.status_code}: "
                                f"{_qresp.text[:120]}，继续排队重试"
                            )
                            continue

                    if _code == "get_channel_failed":
                        # 2.0 等模型的“渠道暂时不可用”是时好时坏的瞬态故障：短重试 3 次后给出明确指引
                        _ch_fails = getattr(self, "_channel_fail_count", 0) + 1
                        self._channel_fail_count = _ch_fails
                        _set_runtime_status(self.model, "unavailable", "上游渠道暂时不可用")
                        if _ch_fails >= 3:
                            raise RuntimeError(
                                f"模型 {self.model} 上游渠道暂时不可用；可改用「Agnes Video 2.5 Flash」排队等待，或稍后重试"
                            )
                        _cdelay = min(15 * _ch_fails, 30)
                        self._notify_status(
                            f"{self.model} 上游渠道暂时不可用，{_cdelay} 秒后重试（第 {_ch_fails + 1}/3 次）…"
                        )
                        wr = await self._sleep_wakeable(_cdelay)
                        if wr == "shutdown":
                            raise RuntimeError("Video generation cancelled by user")
                        self._check_interrupts(allow_switch)
                        attempt += 1
                        continue

                    delay = self.retry_base_delay * (attempt + 1)
                    logger.warning(f"[YouchuangVideo] {resp.status_code} server error, retry in {delay:.0f}s...")
                    wr = await self._sleep_wakeable(delay)
                    if wr == "shutdown":
                        raise RuntimeError("Video generation cancelled by user")
                    self._check_interrupts(allow_switch)
                    attempt += 1
                    continue

                if resp.status_code == 401:
                    # 剔除无效 Key（用本次请求实际使用的 Key，避免剔错轮转到的下一个 Key）
                    try:
                        from core.config import remove_user_key
                        current_key = get_key_ring().last_key
                        if current_key:
                            remove_user_key("video", current_key)
                            logger.warning(f"[YouchuangVideo] 401, removed invalid key")
                    except Exception:
                        pass

                error_text = resp.text[:500]
                logger.error(f'[YouchuangVideo] HTTP {resp.status_code} raw response: {error_text}')
                friendly_msg = self._parse_error_message(resp.status_code, error_text)
                raise RuntimeError(friendly_msg)

            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError, asyncio.TimeoutError) as e:
                if attempt < self.max_retries - 1:
                    delay = self.retry_base_delay * (attempt + 1)
                    wr = await self._sleep_wakeable(delay)
                    if wr == "shutdown":
                        raise RuntimeError("Video generation cancelled by user")
                    self._check_interrupts(allow_switch)
                    attempt += 1
                    continue
                if is_network_infra_error(e):
                    friendly = describe_network_error(e)
                    if friendly:
                        raise RuntimeError(friendly)
                raise RuntimeError("Max retries exceeded")
        raise RuntimeError("Max retries exceeded")

    async def submit_video(
        self,
        prompt: str,
        reference_image_paths: List[str] = [],
        duration: Optional[int] = None,
        width: int = 1152,
        height: int = 768,
        seed: Optional[int] = None,
        negative_prompt: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        reference_audio_urls: Optional[List[str]] = None,
        **kwargs,
    ) -> str:
        """按用户模式提交视频：

        - smart（默认）：先探测 2.0，能用就用 2.0；否则进入 2.5 无限排队，
          排队期间每约 3 分钟探测 2.0，恢复后自动切换；
        - only25：只等 2.5 Flash，官方队列满就一直挂着重试，直到排上；
        - only20：只用 2.0，渠道不可用短重试 3 次后明确报错；
        排队期间均可被 shutdown_event 取消，或被 request_model_switch 切换。
        """
        self._channel_fail_count = 0
        self._pending_switch = None
        self._switch_event = asyncio.Event()
        if self.model == "agnes-video-2.0":
            self.model = MODEL_20
        self.model_mode = normalize_model_mode(self.model_mode)

        # 外部多模型网关（如 Infistar）：不走 Agnes 免费队列与 2.0/2.5 调度
        if self._is_external_model():
            payload_ext, desc_ext = await self._build_external_payload(
                prompt, reference_image_paths, duration, width, height, seed,
                first_frame=first_frame, last_frame=last_frame,
                reference_audio_urls=reference_audio_urls,
                resolution=kwargs.get("resolution") or kwargs.get("video_size") or "",
            )
            logger.info(f"[YouchuangVideo] external model={self.model} | {desc_ext}: {prompt[:80]}...")
            return await self._submit_external_with_retry(payload_ext, desc_ext)

        payload_25, desc_25 = await self._build_payload(
            MODEL_25, prompt, reference_image_paths, duration, width, height, seed, negative_prompt,
            first_frame=first_frame, last_frame=last_frame,
            reference_audio_urls=reference_audio_urls,
        )
        payload_20, desc_20 = await self._build_payload(
            MODEL_20, prompt, reference_image_paths, duration, width, height, seed, negative_prompt,
            first_frame=first_frame, last_frame=last_frame,
            reference_audio_urls=reference_audio_urls,
        )

        while True:
            mode = self.model_mode
            try:
                if mode == MODEL_MODE_ONLY25:
                    self.model = MODEL_25
                    logger.info(f"[YouchuangVideo] mode=only25 | {desc_25}: {prompt[:80]}...")
                    return await self._submit_with_retry(payload_25, desc_25, allow_switch=True)

                if mode == MODEL_MODE_ONLY20:
                    self.model = MODEL_20
                    logger.info(f"[YouchuangVideo] mode=only20 | {desc_20}: {prompt[:80]}...")
                    return await self._submit_with_retry(payload_20, desc_20, allow_switch=True)

                # ── smart ──
                self._notify_status("智能模式：先检测 2.0 渠道是否可用…")
                probe20 = await asyncio.to_thread(probe_video_model, MODEL_20)
                self._check_interrupts(True)
                if probe20.get("state") in ("available", "queue_full"):
                    self.model = MODEL_20
                    logger.info(f"[YouchuangVideo] mode=smart -> 2.0 可用，优先提交 | {desc_20}")
                    try:
                        return await self._submit_with_retry(payload_20, desc_20, allow_switch=True)
                    except _SwitchModel:
                        raise
                    except RuntimeError as e:
                        logger.warning(
                            f"[YouchuangVideo] 智能模式 2.0 提交失败（{str(e)[:80]}），改为 2.5 排队并定时重试 2.0"
                        )

                self.model = MODEL_25
                self._notify_status("2.0 暂不可用，进入 2.5 Flash 排队（每约 3 分钟自动检测一次 2.0 渠道）…")
                logger.info(f"[YouchuangVideo] mode=smart -> 2.5 排队 | {desc_25}: {prompt[:80]}...")
                return await self._submit_with_retry(
                    payload_25, desc_25, payload_alt_20=payload_20, allow_switch=True
                )
            except _SwitchModel as sw:
                logger.info(f"[YouchuangVideo] 用户切换视频模型 -> {sw.mode}")
                self.model_mode = sw.mode
                continue

    async def _build_payload(
        self,
        model: str,
        prompt: str,
        reference_image_paths: List[str],
        duration: Optional[int],
        width: int,
        height: int,
        seed: Optional[int],
        negative_prompt: Optional[str],
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        reference_audio_urls: Optional[List[str]] = None,
    ) -> tuple:
        # 根据模型自动选择 payload 格式
        if "2.5" in model:
            # 2.5 Flash 格式
            seconds = str(clamp_duration(model, duration or self.default_duration))
            aspect_ratio = ratio_from_size(model, width, height)

            payload: dict = {
                "model": model,
                "prompt": prompt,
                "seconds": seconds,
                "mode": "text",
                "size": "720P",
                "aspect_ratio": aspect_ratio,
            }

            if seed is not None:
                payload["seed"] = seed

            resolved_refs = []
            for p in reference_image_paths:
                norm = await asyncio.to_thread(normalize_reference_path, p, width, height)
                resolved_refs.append(await self._resolve_image_ref(norm))
            resolved_first = ""
            resolved_last = ""
            if first_frame:
                norm = await asyncio.to_thread(normalize_reference_path, first_frame, width, height)
                resolved_first = await self._resolve_image_ref(norm)
            if last_frame:
                norm = await asyncio.to_thread(normalize_reference_path, last_frame, width, height)
                resolved_last = await self._resolve_image_ref(norm)
            audios = [
                u.strip() for u in (reference_audio_urls or [])
                if isinstance(u, str) and u.strip().startswith(("http://", "https://"))
            ][:3]
            n_refs = len(resolved_refs)

            # 与竞品对齐：首/尾帧走原生 keyframe，优先级高于 reference；
            # keyframe 模式必须剔除 aspect_ratio，否则官方接口会 HTTP 400。
            if resolved_first or resolved_last:
                payload["mode"] = "keyframe"
                payload.pop("aspect_ratio", None)
                if resolved_first:
                    payload["first_frame"] = resolved_first
                if resolved_last:
                    payload["last_frame"] = resolved_last
                mode_desc = "keyframe (" + ("first+last" if resolved_first and resolved_last else "first" if resolved_first else "last") + ")"
            elif n_refs or audios:
                payload["mode"] = "reference"
                if resolved_refs:
                    payload["images"] = resolved_refs[:5]
                if audios:
                    payload["reference_audios"] = audios
                mode_desc = (
                    f"multi-reference ({min(n_refs, 5)} refs)" if n_refs > 1
                    else "image-to-video" if n_refs == 1
                    else f"reference-audio ({len(audios)})"
                )
            else:
                mode_desc = "text-to-video"
        else:
            # 2.0 格式
            num_frames, frame_rate = self._get_frame_config(duration, width, height)

            payload: dict = {
                "model": model,
                "prompt": prompt,
                "width": width,
                "height": height,
                "num_frames": num_frames,
                "frame_rate": frame_rate,
            }

            if seed is not None:
                payload["seed"] = seed
            if negative_prompt:
                payload["negative_prompt"] = negative_prompt
                logger.info(f"[YouchuangVideo] negative_prompt: {negative_prompt[:100]}")

            resolved_refs = []
            for p in reference_image_paths:
                norm = await asyncio.to_thread(normalize_reference_path, p, width, height)
                resolved_refs.append(await self._resolve_image_ref(norm))
            n_refs = len(resolved_refs)

            if n_refs == 0:
                mode_desc = "text-to-video"
            elif n_refs == 1:
                payload["image"] = resolved_refs[0]
                payload["mode"] = "ti2vid"
                mode_desc = "image-to-video"
            else:
                payload["extra_body"] = {"image": resolved_refs, "mode": "keyframes"}
                mode_desc = f"keyframes ({n_refs} frames)"

        return payload, mode_desc

    async def wait_for_video(self, video_id: str, progress_callback=None) -> VideoOutput:
        final = await self._poll_task(video_id, progress_callback=progress_callback)

        meta = final.get("metadata") if isinstance(final.get("metadata"), dict) else {}
        video_url = (
            final.get("remixed_from_video_id")
            or final.get("video_url")
            or final.get("url")
            or meta.get("url")
        )
        if not video_url:
            data = final.get("data", {})
            if isinstance(data, dict):
                d_meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
                video_url = data.get("video_url") or data.get("url") or d_meta.get("url")
        if not video_url and self._is_external_model():
            # 部分外部网关不在任务负载里给直链，只给需要鉴权的 /content 下载端点
            base, ext_key = self._external_gateway()
            try:
                content_resp = await asyncio.to_thread(
                    http_get,
                    f"{base}/videos/{video_id}/content",
                    headers={"Authorization": f"Bearer {ext_key}"},
                    timeout=(15, 300),
                )
                if content_resp.status_code == 200 and content_resp.content:
                    logger.info(f"[YouchuangVideo] external content downloaded ({len(content_resp.content)} bytes)")
                    return VideoOutput(fmt="bytes", ext="mp4", data=content_resp.content)
                logger.warning(
                    f"[YouchuangVideo] external content download failed HTTP {content_resp.status_code}"
                )
            except Exception as e:
                logger.warning(f"[YouchuangVideo] external content download error: {e}")
        if not video_url:
            raise RuntimeError(f"柚创 video: no URL in completed task")

        logger.info(f"[YouchuangVideo] Done: {video_url[:80]}...")
        return VideoOutput(fmt="url", ext="mp4", data=video_url)

    async def generate_single_video(
        self,
        prompt: str,
        reference_image_paths: List[str] = [],
        duration: Optional[int] = None,
        width: int = 1152,
        height: int = 768,
        seed: Optional[int] = None,
        negative_prompt: Optional[str] = None,
        progress_callback=None,
        **kwargs,
    ) -> VideoOutput:
        video_id = await self.submit_video(
            prompt=prompt,
            reference_image_paths=reference_image_paths,
            duration=duration,
            width=width,
            height=height,
            seed=seed,
            negative_prompt=negative_prompt,
            **kwargs,
        )
        return await self.wait_for_video(video_id, progress_callback)


# 模块级中文品牌别名（向后兼容）
柚创VideoAPI = YouchuangVideoAPI