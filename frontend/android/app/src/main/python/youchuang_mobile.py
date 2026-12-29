"""柚创 Android 独立版：在 APK 进程内启动 FastAPI 后端。"""
from __future__ import annotations

import logging
import os
import threading
import time
import traceback

_server = None
_lock = threading.Lock()
_keepalive_started = False


def _setup_logging(log_dir: str) -> None:
    os.makedirs(log_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        from logging.handlers import RotatingFileHandler
        fh = RotatingFileHandler(
            os.path.join(log_dir, "mobile_boot.log"),
            maxBytes=2 * 1024 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        logging.getLogger().addHandler(fh)
    except Exception:
        pass


def _active_task_count() -> int:
    try:
        from web import app_state
        with app_state._active_pipelines_lock:
            n = len(app_state.active_pipelines)
        return n + len(getattr(app_state, "_queued_tasks", {}) or {})
    except Exception:
        return 0


def _start_keepalive_loop() -> None:
    """任务期间驱动 Android 前台服务，避免锁屏/切后台被系统回收。"""
    global _keepalive_started
    if _keepalive_started:
        return
    _keepalive_started = True

    def loop():
        try:
            from com.xioyun.youchuang import BackgroundTaskKeeper
        except Exception:
            return
        last = False
        while True:
            try:
                active = _active_task_count() > 0
                if active != last:
                    BackgroundTaskKeeper.setActive(active)
                    last = active
            except Exception:
                logging.getLogger("youchuang.mobile").debug("keepalive update failed", exc_info=True)
            time.sleep(2.0)

    threading.Thread(target=loop, daemon=True, name="yc-task-keepalive").start()


def start(data_dir: str, native_lib_dir: str = "", api_token: str = "") -> str:
    """由 MainActivity 调用：启动本机 127.0.0.1:8765 服务。"""
    global _server
    with _lock:
        if _server is not None:
            return "already-running"

        os.environ["YOUCHUANG_DATA_DIR"] = data_dir
        os.environ["YOUCHUANG_MOBILE"] = "1"
        if api_token:
            os.environ["YOUCHUANG_API_TOKEN"] = api_token
        os.environ.setdefault("YOUCHUANG_VIDEO_CODEC", "mpeg4")
        os.environ.setdefault("AGNES_SUBTITLE_ASS", "0")
        os.environ.setdefault("HOST", "127.0.0.1")
        os.environ.setdefault("PORT", "8765")
        os.makedirs(data_dir, exist_ok=True)
        _setup_logging(os.path.join(data_dir, "logs"))

        if native_lib_dir:
            ffmpeg = os.path.join(native_lib_dir, "libffmpeg.so")
            ffprobe = os.path.join(native_lib_dir, "libffprobe.so")
            if os.path.exists(ffmpeg):
                os.environ["FFMPEG_BINARY"] = ffmpeg
                os.environ["IMAGEIO_FFMPEG_EXE"] = ffmpeg
            if os.path.exists(ffprobe):
                os.environ["FFPROBE_BINARY"] = ffprobe

        try:
            import uvicorn
            from server import app

            config = uvicorn.Config(
                app,
                host="127.0.0.1",
                port=8765,
                log_level="info",
                access_log=False,
            )
            _server = uvicorn.Server(config)
            thread = threading.Thread(target=_server.run, daemon=True, name="youchuang-api")
            thread.start()
            _start_keepalive_loop()
            logging.getLogger("youchuang.mobile").info(
                "Android standalone backend starting: data=%s ffmpeg=%s codec=%s",
                data_dir, os.environ.get("FFMPEG_BINARY", ""), os.environ.get("YOUCHUANG_VIDEO_CODEC"),
            )
            return "starting"
        except Exception:
            logging.getLogger("youchuang.mobile").error("Backend start failed:\n%s", traceback.format_exc())
            raise