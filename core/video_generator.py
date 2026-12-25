"""core.video_generator — 向后兼容别名（v2.0 迁移至 core.api）"""

from core.api import 柚创VideoAPI, VideoOutput

# 旧类名兼容
VideoGenerator柚创API = 柚创VideoAPI

__all__ = ["柚创VideoAPI", "VideoOutput", "VideoGenerator柚创API"]
