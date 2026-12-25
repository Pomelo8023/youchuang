"""core.image_generator — 向后兼容别名（v2.0 迁移至 core.api）"""

from core.api import 柚创ImageAPI, ImageOutput

# 旧类名兼容
ImageGenerator柚创API = 柚创ImageAPI

__all__ = ["柚创ImageAPI", "ImageOutput", "ImageGenerator柚创API"]
