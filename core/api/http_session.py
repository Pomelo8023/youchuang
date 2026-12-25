"""core.api.http_session — 复用 HTTP 连接池的请求封装，并在官方入口不可用时自动换线。

之前各处直接调用模块级 ``requests.post`` / ``requests.get``，每次请求都会新建
TCP（HTTPS 还要重新 TLS 握手），而视频任务会反复轮询同一个域名，开销明显。

这里按线程各持有一个 ``requests.Session``（Session 本身不是线程安全的，
线程局部存储既保证安全又保留 keep-alive 复用），对外签名与 ``requests.post`` /
``requests.get`` 完全一致，可以直接替换使用。

另外：官方两个入口（apihub.agnes-ai.com / apihub.agnes-ai.cn）在 2026-12 期间
出现过国际站连接超时、网关 503（upstream connect error）的故障。这里对官方域名
增加一次无感换线重试；仅限「请求未送达服务端」的失败（连接超时/连接失败，或网关
5xx 明确提示上游连接错误），不会重复提交已成功的任务；自定义 Base URL 不受影响。
"""

from __future__ import annotations

import logging
import threading

import requests
from requests.adapters import HTTPAdapter

logger = logging.getLogger(__name__)

_local = threading.local()

# 连接池大小：单线程内对同一域名保留多条长连接，足够覆盖并发上传/轮询场景
_POOL_CONNECTIONS = 8
_POOL_MAXSIZE = 16

# 官方入口备用关系：仅允许 .com 故障时回退到 .cn。
# 用户显式切到 .cn 通常是因为 .com 网络不可达，反向回退只会多等一次超时失败。
_OFFICIAL_ALTERNATES = (
    ("https://apihub.agnes-ai.com", "https://apihub.agnes-ai.cn"),
)

# 网关层「上游连接失败」的特征（此时请求未到达业务后端，可安全换线）
_GATEWAY_ERROR_MARKERS = (
    "upstream connect error",
    "upstream request timeout",
    "no healthy upstream",
)


def get_session() -> requests.Session:
    """返回当前线程专属的 Session（惰性创建，带连接池）。"""
    session = getattr(_local, "session", None)
    if session is None:
        session = requests.Session()
        adapter = HTTPAdapter(
            pool_connections=_POOL_CONNECTIONS,
            pool_maxsize=_POOL_MAXSIZE,
            max_retries=0,  # 重试由上层 request_with_key_rotation / tenacity 统一控制
        )
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        _local.session = session
    return session


def _alternate_url(url: str):
    """若 url 属于官方入口，返回对应的备用入口 URL；自定义地址返回 None。"""
    for root, alt in _OFFICIAL_ALTERNATES:
        if url == root or url.startswith(root + "/"):
            return alt + url[len(root):]
    return None


def _is_gateway_upstream_error(resp: requests.Response) -> bool:
    if resp.status_code not in (502, 503, 504):
        return False
    try:
        text = (resp.text or "")[:600].lower()
    except Exception:
        return False
    return any(m in text for m in _GATEWAY_ERROR_MARKERS)


def _rewind_files(kwargs: dict) -> None:
    """若 multipart 文件句柄已偏移，重试前回卷到开头（仅在可 seek 时）。"""
    for item in (kwargs.get("files") or {}).values():
        stream = item[1] if isinstance(item, tuple) and len(item) > 1 else item
        if hasattr(stream, "seek"):
            try:
                stream.seek(0)
            except Exception:
                pass


def _request(method: str, url: str, **kwargs) -> requests.Response:
    session = get_session()
    alt = _alternate_url(url)
    try:
        resp = session.request(method, url, **kwargs)
    except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as e:
        # 连接阶段失败：请求尚未送达服务端，可安全换到备用官方入口重试一次
        if not alt:
            raise
        logger.warning(f"[http_session] {url} 连接失败（{e.__class__.__name__}），自动切换备用入口 {alt}")
        _rewind_files(kwargs)
        return session.request(method, alt, **kwargs)

    if alt and not kwargs.get("stream") and _is_gateway_upstream_error(resp):
        # POST 网关 502/504 时请求可能已被对端接收，仅对无副作用的 GET 自动换线，避免重复建单
        if method.upper() != "GET":
            return resp
        logger.warning(f"[http_session] {url} 返回网关 {resp.status_code}（上游连接失败），自动切换备用入口 {alt}")
        try:
            resp.close()
        except Exception:
            pass
        return session.request(method, alt, **kwargs)
    return resp


def http_post(url: str, **kwargs) -> requests.Response:
    """等价于 ``requests.post``，但复用线程内连接池，官方入口故障时自动换线。"""
    return _request("POST", url, **kwargs)


def http_get(url: str, **kwargs) -> requests.Response:
    """等价于 ``requests.get``，但复用线程内连接池，官方入口故障时自动换线。"""
    return _request("GET", url, **kwargs)