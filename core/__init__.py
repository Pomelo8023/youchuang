"""core — 柚创视频生成器 v2.0 核心模块

导出所有子包的核心类和工具函数。
"""

from core.api import 柚创ImageAPI, 柚创VideoAPI, 柚创ChatAPI
from core.audio import EdgeTTSEngine, SilentTTSEngine, SubtitleGenerator
from core.compositor import VideoConcatenator, VideoProcessor
from core.pipelines import (
    BasePipeline,
    PipelineShutdown,
    SimpleVideoPipeline,
    CreativeVideoPipeline,
    ManuscriptVideoPipeline,
)

__all__ = [
    # API 层
    "柚创ImageAPI",
    "柚创VideoAPI",
    "柚创ChatAPI",
    # 音频层
    "EdgeTTSEngine",
    "SilentTTSEngine",
    "SubtitleGenerator",
    # 拼接层
    "VideoConcatenator",
    "VideoProcessor",
    # 流水线层
    "BasePipeline",
    "PipelineShutdown",
    "SimpleVideoPipeline",
    "CreativeVideoPipeline",
    "ManuscriptVideoPipeline",
]
