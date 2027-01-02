"""core.api.youchuang_image — 柚创 Image API 封装"""

import asyncio
import base64
import logging
import mimetypes
import os
from typing import List, Optional

import requests

from core.api.error_collector import collect_error, collect_error_from_exception
from core.api.http_session import http_post
from core.api.key_manager import get_key_ring
from core.api.rate_limiter import get_rate_limiter
from core.config import get_youchuang_base_url
from utils.image import download_image
from utils.image_normalizer import normalize_reference_path

logger = logging.getLogger(__name__)

_READ_TIMEOUT_BASE_SECONDS = 120


class ImageOutput:
    def __init__(self, fmt: str, ext: str, data: str):
        self.fmt = fmt
        self.ext = ext
        self.data = data

    def save(self, path: str) -> None:
        if self.fmt == "url":
            download_image(self.data, path)
        else:
            raw = self.data.split(",")[1] if "," in self.data else self.data
            with open(path, "wb") as f:
                f.write(base64.b64decode(raw))


class YouchuangImageAPI:
    """柚创 Image 生成 API 封装（t2i / i2i）。"""

    def __init__(
        self,
        api_key: str,
        model: str = "agnes-image-2.5-flash",
        i2i_model: Optional[str] = None,
    ):
        self.api_key = api_key
        self.model = model
        env_i2i = os.environ.get("YOUCHUANG_IMAGE_I2I_MODEL")
        self.i2i_model = i2i_model or env_i2i or model
        self._base_headers = {"Content-Type": "application/json"}
        self.headers = dict(self._base_headers)

    def _auth_headers(self) -> dict:
        key = get_key_ring().next()
        h = dict(self._base_headers)
        h["Authorization"] = f"Bearer {key}"
        logger.info(f"[YouchuangImage] Using API Key ...{key[-6:]}")
        return h

    async def _path_to_b64(self, path: str) -> str:
        def _read():
            with open(path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")

        b64 = await asyncio.to_thread(_read)
        mime = mimetypes.guess_type(path)[0] or "image/png"
        return f"data:{mime};base64,{b64}"

    async def _resolve_image_ref(self, ref: str) -> str:
        if ref.startswith(("http://", "https://", "data:")):
            return ref
        if os.path.exists(ref):
            return await self._path_to_b64(ref)
        return ref

    @staticmethod
    def _is_external_model(model: str) -> bool:
        """非 agnes- 前缀视为第三方网关模型（如 Infistar 的 gpt-image-1 / seedream）。"""
        return not str(model or "").startswith("agnes-")

    @staticmethod
    def _external_edit_form(payload: dict, reference_image_paths: List[str]) -> tuple:
        data = {"model": payload["model"], "prompt": payload["prompt"]}
        if payload.get("size"):
            data["size"] = payload["size"]
        files = []
        for idx, path in enumerate(reference_image_paths):
            try:
                with open(path, "rb") as f:
                    blob = f.read()
            except OSError:
                logger.warning("[YouchuangImage] reference image unreadable: %s", path)
                continue
            name = os.path.basename(path) or f"image_{idx}.png"
            mime = mimetypes.guess_type(name)[0] or "image/png"
            files.append(("image" if idx == 0 else "image[]", (name, blob, mime)))
        return files, data

    async def _generate_external(
        self,
        model: str,
        prompt: str,
        reference_image_paths: List[str],
        size: str,
        ratio: Optional[str],
        max_retries: int,
        retry_base_delay: float,
    ) -> ImageOutput:
        """第三方图片网关（OpenAI 兼容 /images/generations 与 /images/edits）。"""
        from core.config import get_external_base_url, resolve_external_api_key
        base = get_external_base_url("image", model).rstrip("/")
        if "agnes-ai" in base:
            raise RuntimeError(
                f"图片模型 {model} 属于第三方模型，当前未配置第三方图片网关。"
                "请先在「设置 → 供应商与付费模型」将图片供应商切换为 Infistar 或自定义网关"
            )
        ext_key = resolve_external_api_key("image", model, self.api_key) or self.api_key
        # OpenAI 兼容图片网关通常要求像素尺寸或 auto；前端传来的 1K/2K 档位需转换
        if size in ("1K", "2K", "3K", "4K"):
            if ratio in ("16:9", "4:3", "3:2", "21:9"):
                size = "2048x1152" if size != "1K" else "1536x1024"
            elif ratio in ("9:16", "3:4", "2:3"):
                size = "1152x2048" if size != "1K" else "1024x1536"
            else:
                size = "2048x2048" if size != "1K" else "1024x1024"
        payload = {"model": model, "prompt": prompt, "size": size, "n": 1}
        if ratio and "x" not in str(size):
            payload["ratio"] = ratio
        headers = {"Authorization": f"Bearer {ext_key}"}
        attempt = 0
        last_err: Optional[Exception] = None
        from core.cost import log_cost_event, price_per_image
        est_cost = price_per_image(model)
        while attempt < max(1, max_retries):
            try:
                if reference_image_paths:
                    files, form = self._external_edit_form(payload, reference_image_paths)
                    resp = await asyncio.to_thread(
                        http_post,
                        f"{base}/images/edits",
                        headers=headers,
                        data=form,
                        files=files,
                        timeout=(30, _READ_TIMEOUT_BASE_SECONDS),
                    )
                else:
                    resp = await asyncio.to_thread(
                        http_post,
                        f"{base}/images/generations",
                        headers={**headers, "Content-Type": "application/json"},
                        json=payload,
                        timeout=(30, _READ_TIMEOUT_BASE_SECONDS),
                    )
                if resp.status_code == 200:
                    result = resp.json()
                    data_list = result.get("data", [])
                    if not data_list:
                        raise RuntimeError("第三方图片网关没有返回图片数据")
                    url = data_list[0].get("url", "")
                    log_cost_event("", "image", model, 1, est_cost, attempt + 1, "submitted")
                    if url:
                        return ImageOutput(fmt="url", ext="png", data=url)
                    b64_data = data_list[0].get("b64_json", "")
                    if b64_data:
                        return ImageOutput(fmt="b64", ext="png", data=b64_data)
                    raise RuntimeError("第三方图片网关响应中既无 url 也无 b64_json")
                try:
                    body = resp.json()
                    message = body.get("message") or (body.get("error") or {}).get("message") or ""
                except Exception:
                    message = (resp.text or "")[:300]
                logger.warning(
                    "[YouchuangImage] external gateway HTTP %s: %s",
                    resp.status_code, message[:200],
                )
                log_cost_event("", "image", model, 1, est_cost, attempt + 1, "failed",
                               f"HTTP {resp.status_code} {message[:120]}")
                if resp.status_code in (400, 401, 403, 404, 422):
                    raise RuntimeError(f"第三方图片网关请求失败（HTTP {resp.status_code}）：{message[:200]}")
                last_err = RuntimeError(f"第三方图片网关暂时不可用（HTTP {resp.status_code}）")
            except (requests.ConnectionError, requests.Timeout, asyncio.TimeoutError) as e:
                last_err = e
                log_cost_event("", "image", model, 1, est_cost, attempt + 1, "failed", str(e)[:120])
            except RuntimeError as e:
                if "HTTP 4" in str(e):
                    raise
                last_err = e
                log_cost_event("", "image", model, 1, est_cost, attempt + 1, "failed", str(e)[:120])
            attempt += 1
            if attempt < max_retries:
                delay = retry_base_delay * attempt
                logger.warning("[YouchuangImage] external retry %s/%s in %.0fs...", attempt, max_retries, delay)
                await asyncio.sleep(delay)
        raise last_err or RuntimeError("第三方图片网关重试次数已用尽")

    async def generate_single_image(
        self,
        prompt: str,
        reference_image_paths: List[str] = [],
        size: Optional[str] = None,
        max_retries: int = 4,
        retry_base_delay: float = 20.0,
        **kwargs,
    ) -> ImageOutput:
        use_i2i = len(reference_image_paths) > 0
        model = self.i2i_model if use_i2i else self.model

        # ── 安全化提示词 ──

        img_size = size or "1024x1024"
        img_ratio = None
        if "_" in img_size:
            parts = img_size.split("_", 1)
            img_size = parts[0]
            img_ratio = parts[1] if len(parts) > 1 else None

        # 第三方图片网关（如 Infistar）：OpenAI 兼容 /images/generations 与 /edits
        if self._is_external_model(model):
            ext_ratio = img_ratio or str(kwargs.get("ratio") or "") or "1:1"
            ext_size_map = {
                "1:1": (1024, 1024),
                "3:4": (864, 1152),
                "4:3": (1152, 864),
                "16:9": (1312, 736),
                "9:16": (736, 1312),
                "2:3": (832, 1248),
                "3:2": (1248, 832),
                "21:9": (1680, 720),
            }
            ew, eh = ext_size_map.get(ext_ratio, (1024, 1024))
            return await self._generate_external(
                model, prompt, reference_image_paths, f"{ew}x{eh}", ext_ratio,
                max_retries, retry_base_delay,
            )

        payload: dict = {
            "model": model,
            "prompt": prompt,
            "size": img_size,
            "n": 1,
            "extra_body": {"response_format": "url"},
        }

        if img_ratio:
            payload["ratio"] = img_ratio

        if kwargs.get("negative_prompt"):
            payload["negative_prompt"] = kwargs["negative_prompt"]

        if reference_image_paths:
            sw, sh = 1024, 1024
            try:
                if img_ratio:
                    ratio_map = {
                        "1:1": (1024, 1024),
                        "3:4": (864, 1152),
                        "4:3": (1152, 864),
                        "16:9": (1312, 736),
                        "9:16": (736, 1312),
                        "2:3": (832, 1248),
                        "3:2": (1248, 832),
                    }
                    if img_ratio in ratio_map:
                        sw, sh = ratio_map[img_ratio]
                elif "x" in img_size:
                    parts = img_size.lower().split("x")
                    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                        sw, sh = int(parts[0]), int(parts[1])
            except (ValueError, TypeError):
                sw, sh = 1024, 1024

            normalized_paths = []
            for p in reference_image_paths:
                norm = await asyncio.to_thread(normalize_reference_path, p, sw, sh)
                normalized_paths.append(norm)
            resolved = [await self._resolve_image_ref(p) for p in normalized_paths]
            payload["extra_body"]["image"] = resolved

        logger.info(f"[YouchuangImage] Generating ({'i2i' if use_i2i else 't2i'}): {prompt[:80]}...")

        resp = None
        attempt = 0
        rotations = 0
        ring = get_key_ring()
        max_rotations = len(ring) * max_retries

        # 候选模型：首选在前，目录其余按序兜底（渠道感知自动降级，2.5 爆满自动落 2.1/2.0）
        from core.config import MODEL_CATALOG_IDS
        candidates = [model]
        for _m in MODEL_CATALOG_IDS.get("image", []):
            if _m not in candidates:
                candidates.append(_m)

        last_err: Optional[Exception] = None
        for cand in candidates:
            payload["model"] = cand
            attempt = 0
            rotations = 0
            try:
                while attempt < max_retries:
                    try:
                        await get_rate_limiter().acquire_async()
                        read_timeout = _READ_TIMEOUT_BASE_SECONDS * (attempt + 1)
                        resp = await asyncio.to_thread(
                            http_post,
                            f"{get_youchuang_base_url('image')}/images/generations",
                            headers=self._auth_headers(),
                            json=payload,
                            timeout=(30, read_timeout),
                        )

                        if resp.status_code == 429:
                            if ring.has_multiple() and rotations < max_rotations:
                                rotations += 1
                                ring.rotate()
                                logger.warning(f"[KeyRotation] HTTP 429, 换 Key 立即重试 (image, rotation {rotations})")
                                continue
                            if attempt < max_retries - 1:
                                delay = retry_base_delay * (attempt + 1)
                                logger.warning(f"[YouchuangImage] 429 rate limit, retry {attempt + 1}/{max_retries} in {delay:.0f}s...")
                                await asyncio.sleep(delay)
                                attempt += 1
                                continue
                            resp.raise_for_status()
                            break

                        if resp.status_code >= 500 and attempt < max_retries - 1:
                            delay = retry_base_delay * (attempt + 1)
                            logger.warning(f"[YouchuangImage] {resp.status_code} server error, retry {attempt + 1}/{max_retries} in {delay:.0f}s...")
                            await asyncio.sleep(delay)
                            attempt += 1
                            continue
                        if resp.status_code == 401:
                            try:
                                from core.config import remove_user_key
                                current_key = get_key_ring().last_key
                                if current_key:
                                    remove_user_key("image", current_key)
                                    logger.warning(f"[YouchuangImage] 401, removed invalid key")
                            except Exception:
                                pass
                        if resp.status_code != 200:
                            logger.error(f"[YouchuangImage] Non-retryable error: HTTP {resp.status_code}")
                            logger.error(f"[YouchuangImage] raw response: {resp.text[:500]}")
                        resp.raise_for_status()
                        break

                    except (requests.ConnectionError, requests.Timeout) as e:
                        if attempt < max_retries - 1:
                            delay = retry_base_delay * (attempt + 1)
                            logger.warning(f"[YouchuangImage] {type(e).__name__}, retry in {delay:.0f}s...")
                            await asyncio.sleep(delay)
                            attempt += 1
                            continue
                        raise
                else:
                    resp.raise_for_status()

                result = resp.json()

                if "error" in result:
                    err = result["error"]
                    raise RuntimeError(f"柚创 image error: {err.get('message', err)}")

                data_list = result.get("data", [])
                if not data_list:
                    raise RuntimeError("柚创 image: no data returned")

                url = data_list[0].get("url", "")
                if not url:
                    b64_data = data_list[0].get("b64_json", "")
                    if b64_data:
                        return ImageOutput(fmt="b64", ext="png", data=b64_data)
                    raise RuntimeError("柚创 image: no URL or base64 in response")

                return ImageOutput(fmt="url", ext="png", data=url)
            except Exception as e:
                last_err = e
                logger.warning(f"[YouchuangImage] 模型 {cand} 生成失败（{str(e)[:80]}），尝试备用模型...")
                continue
        raise last_err or RuntimeError("All image models unavailable")


# 模块级中文品牌别名（向后兼容）
柚创ImageAPI = YouchuangImageAPI
