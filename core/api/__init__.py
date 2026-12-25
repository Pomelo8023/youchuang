"""core.api — 柚创 AI API 调用层"""

from core.api.youchuang_image import YouchuangImageAPI, ImageOutput
from core.api.youchuang_video import YouchuangVideoAPI, VideoOutput
from core.api.youchuang_chat import YouchuangChatAPI

# 柚创品牌别名（向后兼容）
柚创ImageAPI = YouchuangImageAPI
柚创VideoAPI = YouchuangVideoAPI
柚创ChatAPI = YouchuangChatAPI

__all__ = [
    "YouchuangImageAPI", "ImageOutput",
    "YouchuangVideoAPI", "VideoOutput",
    "YouchuangChatAPI",
    "柚创ImageAPI", "柚创VideoAPI", "柚创ChatAPI",
]
