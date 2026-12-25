"""
柚创桌面版启动器（供 PyInstaller EXE 使用，也可源码运行：python desktop_launcher.py）

- 配置、作品与日志落在 exe 同级目录，重启不丢；
- 自动查找并注入内置 ffmpeg / ffprobe（同时设 PATH 与环境变量，兼容裸命令调用）；
- 端口被占用时自动向后寻找空闲端口；启动就绪后自动打开默认浏览器。
"""
from __future__ import annotations

import multiprocessing
import os
from pathlib import Path
import socket
import sys
import threading
import time
import urllib.request
import webbrowser


def _find_free_port(host: str, start_port: int, span: int = 20) -> int:
    for port in range(start_port, start_port + span):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind((host, port))
            return port
        except OSError:
            continue
        finally:
            sock.close()
    raise RuntimeError(f"未能在 {start_port}~{start_port + span - 1} 找到可用端口，请设置环境变量 PORT 后重试")


def _lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        sock.close()


def _setup_ffmpeg(app_dir: Path) -> None:
    bundle_dir = Path(getattr(sys, "_MEIPASS", str(app_dir)))
    candidates = [app_dir / "ffmpeg", bundle_dir / "ffmpeg", app_dir / "_internal" / "ffmpeg"]
    for ff_dir in candidates:
        ext = ".exe" if os.name == "nt" else ""
        ff = ff_dir / f"ffmpeg{ext}"
        fp = ff_dir / f"ffprobe{ext}"
        if ff.is_file():
            os.environ.setdefault("FFMPEG_BINARY", str(ff))
            os.environ.setdefault("IMAGEIO_FFMPEG_EXE", str(ff))
            os.environ["PATH"] = str(ff_dir) + os.pathsep + os.environ.get("PATH", "")
            if fp.is_file():
                os.environ.setdefault("FFPROBE_BINARY", str(fp))
            print(f"[YouChuang] ffmpeg:  {ff}")
            print(f"[YouChuang] ffprobe: {fp if fp.is_file() else '(未附带，将使用 ffmpeg 回退探测)'}")
            return
    print("[YouChuang] 未找到随包 ffmpeg，将尝试系统 PATH 或 imageio-ffmpeg")


def _open_browser_when_ready(port: int) -> None:
    url_health = f"http://127.0.0.1:{port}/api/health"
    url_home = f"http://127.0.0.1:{port}/"
    for _ in range(120):
        try:
            with urllib.request.urlopen(url_health, timeout=1.5) as resp:
                if resp.status == 200:
                    webbrowser.open(url_home)
                    return
        except Exception:
            pass
        time.sleep(0.5)


def main() -> None:
    multiprocessing.freeze_support()
    app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    os.chdir(app_dir)

    _setup_ffmpeg(app_dir)

    host = os.environ.get("HOST", "0.0.0.0")
    try:
        base_port = int(os.environ.get("PORT", "8765"))
    except ValueError:
        base_port = 8765
    port = _find_free_port(host, base_port)
    os.environ["PORT"] = str(port)

    no_browser = ("--no-browser" in sys.argv) or os.environ.get("YOCHUANG_NO_BROWSER") == "1"
    if not no_browser:
        threading.Thread(target=_open_browser_when_ready, args=(port,), daemon=True).start()

    from server import app
    import uvicorn

    lan_ip = _lan_ip()
    print("=" * 60)
    print("  柚创 YouChuang 已启动（本地运行 · 无广告 · 数据保存在本机）")
    print(f"  本机访问:   http://127.0.0.1:{port}")
    print(f"  手机/局域网: http://{lan_ip}:{port}  (需与电脑同一 Wi-Fi，且防火墙放行)")
    print(f"  配置目录:   {app_dir / '.youchuang_config'}")
    print(f"  作品目录:   {app_dir / '.working_dir'}")
    print("  关闭此窗口即可停止服务")
    print("=" * 60)

    config = uvicorn.Config(app, host=host, port=port, log_level="info", access_log=False)
    server = uvicorn.Server(config)
    try:
        server.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
