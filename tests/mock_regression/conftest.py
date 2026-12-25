"""tests.mock_regression.conftest — pytest 全局 fixtures

自动注入 mock API 替换，确保所有测试无外部网络调用。

Mock 策略：替换类定义（不是实例），使所有地方的 `ClassName()` 都创建 mock 对象。
"""

import os
import sys
import pytest
import logging

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from .mock_apis import (
    Mock柚创VideoAPI,
    Mock柚创ImageAPI,
    Mock柚创ChatAPI,
    MockEdgeTTSEngine,
    MockRateLimiter,
)

from core.config import REGRESSION_WORKING_DIR_ENV

logging.basicConfig(level=logging.WARNING)


# ══════════════════════════════════════════════════════════════════════
# Core API 类的 mock 替换
# ══════════════════════════════════════════════════════════════════════

@pytest.fixture(autouse=True)
def mock_video_api(monkeypatch):
    """替换 柚创VideoAPI 为 mock 版本（覆盖所有导入位置）。"""
    paths = [
        "core.api.youchuang_video.柚创VideoAPI",
        "core.pipelines.simple_video.柚创VideoAPI",
        "core.pipelines.creative.pipeline.柚创VideoAPI",
        "core.pipelines.manuscript_video.柚创VideoAPI",
        "core.pipelines.anchor_video.柚创VideoAPI",
        "core.pipelines.poetry_video.柚创VideoAPI",
    ]
    for p in paths:
        monkeypatch.setattr(p, Mock柚创VideoAPI)


@pytest.fixture(autouse=True)
def mock_image_api(monkeypatch):
    """替换 柚创ImageAPI 为 mock 版本。"""
    paths = [
        "core.api.youchuang_image.柚创ImageAPI",
        "core.pipelines.creative.pipeline.柚创ImageAPI",
        "core.pipelines.anchor_video.柚创ImageAPI",
    ]
    for p in paths:
        monkeypatch.setattr(p, Mock柚创ImageAPI)


@pytest.fixture(autouse=True)
def mock_chat_api(monkeypatch):
    """替换 柚创ChatAPI 为 mock 版本。"""
    paths = [
        "core.api.youchuang_chat.柚创ChatAPI",
        "core.screenwriter.柚创ChatAPI",
    ]
    for p in paths:
        monkeypatch.setattr(p, Mock柚创ChatAPI)


@pytest.fixture(autouse=True)
def mock_edge_tts(monkeypatch):
    """替换 EdgeTTSEngine 为 mock 版本（内部用 SilentTTSEngine）。

    需要 patch 所有 pipeline 中直接 import EdgeTTSEngine 的位置。
    """
    # Batch 2（S2）：全部 pipeline 已收敛到共享方法（函数级 import core.audio.tts），
    # 仅 patch 引擎源头即可覆盖所有调用点
    paths = [
        "core.audio.tts.EdgeTTSEngine",
    ]
    for p in paths:
        monkeypatch.setattr(p, MockEdgeTTSEngine)


@pytest.fixture(autouse=True)
def mock_rate_limiter(monkeypatch):
    """禁用全局限速器。"""
    paths = [
        "core.api.rate_limiter.get_rate_limiter",
        "core.api.youchuang_video.get_rate_limiter",
        "core.api.youchuang_chat.get_rate_limiter",
        "core.api.youchuang_image.get_rate_limiter",
    ]
    for p in paths:
        monkeypatch.setattr(p, lambda: MockRateLimiter())


# ══════════════════════════════════════════════════════════════════════
# 测试 fixtures
# ══════════════════════════════════════════════════════════════════════

@pytest.fixture
def temp_workdir(tmp_path):
    """临时工作目录，测试结束后自动清理。"""
    workdir = tmp_path / "youchuang_test"
    workdir.mkdir()
    return str(workdir)


@pytest.fixture(autouse=True)
def _regression_working_dir(temp_workdir, monkeypatch):
    """将 get_working_dir() 指向测试临时目录。

    TaskManager 现在用 safe_join() 做路径穿越防护：task_dir = safe_join(working目录, dir_name)。
    测试以绝对路径 temp_workdir 作为 dir_name 传入，等价于“任务目录就是这个绝对路径”。
    把 YOUCHUANG_REGRESSION_WORKING_DIR 设为 realpath(temp_workdir)，使 safe_join 的
    root 与 dir_name 同源（os.path.join 对绝对第二部分会采用 dir_name 本身，再通过
    realpath 与 root 一致性检查），从而既通过防护又不改变测试期望的任务目录。
    """
    monkeypatch.setenv(REGRESSION_WORKING_DIR_ENV, os.path.realpath(temp_workdir))


@pytest.fixture
def mock_api_key():
    """Mock API Key。"""
    return "mock_api_key_12345"
