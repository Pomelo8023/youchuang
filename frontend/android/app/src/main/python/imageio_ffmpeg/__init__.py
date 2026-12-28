"""Android 用的轻量 imageio-ffmpeg 兼容模块：始终返回 APK 内置的 ffmpeg。"""
import os

__version__ = "0.6.0"


def get_ffmpeg_exe():
    return (
        os.environ.get("IMAGEIO_FFMPEG_EXE")
        or os.environ.get("FFMPEG_BINARY")
        or "ffmpeg"
    )


def get_ffmpeg_version():
    return ""


def count_frames_and_secs(path, timeout=30):
    return 0, 0.0
