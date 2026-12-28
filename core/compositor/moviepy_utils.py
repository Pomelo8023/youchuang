"""MoviePy 写出辅助：并发安全的独立临时音频文件 + 资源清理。"""
from __future__ import annotations

import logging
import os
import tempfile

logger = logging.getLogger(__name__)


def write_video_isolated(clip, output_path: str, **kwargs):
    """写出视频并为每次调用分配独立 temp_audiofile。

    MoviePy 默认在进程当前目录生成固定名 ``<basename>TEMP_MPY_wvf_snd.mp4``，
    多任务/多线程并发合成时会互相抢占同一临时文件，导致 ffmpeg 写入权限冲突
    （Permission denied / Broken pipe）或串音。这里改用系统随机名并自动清理。
    同时服务端默认关闭 MoviePy 终端进度条（logger='bar'）避免刷屏。
    """
    output_abs = os.path.abspath(output_path)
    out_dir = os.path.dirname(output_abs) or "."
    os.makedirs(out_dir, exist_ok=True)

    temp_audio = kwargs.get("temp_audiofile")
    own_temp = not temp_audio
    if own_temp:
        fd, temp_audio = tempfile.mkstemp(prefix=".yc_wvf_audio_", suffix=".m4a", dir=out_dir)
        os.close(fd)
        # 先移除占位空文件，避免 ffmpeg 对已存在文件要求确认覆盖
        try:
            os.remove(temp_audio)
        except OSError:
            pass
        kwargs["temp_audiofile"] = temp_audio
    kwargs.setdefault("remove_temp", True)
    # 移动端回退到 mpeg4 时 moviepy 不会给画质参数，默认码率只有 200k 左右，画面会糊。
    # 仅在非 libx264 编码器且调用方未显式指定 ffmpeg_params 时补齐（桌面 libx264 路径不变）。
    if not kwargs.get("ffmpeg_params"):
        codec = kwargs.get("codec")
        if codec and codec != "libx264":
            try:
                from core.compositor.ffmpeg_tool import video_quality_args
                kwargs["ffmpeg_params"] = video_quality_args()
            except Exception:
                pass
    if kwargs.get("logger", "bar") == "bar" or kwargs.get("logger") == "bar":
        kwargs["logger"] = None

    try:
        return clip.write_videofile(output_path, **kwargs)
    finally:
        if own_temp and temp_audio and os.path.exists(temp_audio):
            try:
                os.remove(temp_audio)
            except OSError:
                pass
