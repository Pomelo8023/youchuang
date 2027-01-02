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


def _setup_stdio(app_dir: Path) -> None:
    """窗口模式（无控制台）下把 stdout/stderr 重定向到日志文件，避免 print 因 None 报错。"""
    try:
        log_dir = app_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        stream = open(log_dir / "stdio.log", "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    except Exception:
        pass
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _show_error(title: str, message: str) -> None:
    """无控制台时用系统弹窗提示致命错误。"""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
    except Exception:
        try:
            print(f"[YouChuang] {title}: {message}")
        except Exception:
            pass


class _Splash:
    """基于 tkinter 的启动画面（640x360，读取 build/splash.png 并叠加流动进度条）。"""

    W, H = 640, 360

    def __init__(self, app_dir: Path):
        self._done = threading.Event()
        img = self._find_image(app_dir)
        self._img_path = img
        if not img:
            return
        self._setup_tcltk(app_dir)
        try:
            import tkinter  # noqa: F401
        except Exception:
            return
        threading.Thread(target=self._run, daemon=True).start()

    @staticmethod
    def _setup_tcltk(app_dir: Path) -> None:
        """指向随包的 Tcl/Tk 脚本库（PyInstaller 对精简 Python 环境可能不自动收集 tkinter）。"""
        bundle = Path(getattr(sys, "_MEIPASS", str(app_dir)))
        for root in (
            bundle / "tcltk",
            app_dir / "tcltk",
            app_dir / "build" / "tcltk",
            app_dir / "_internal" / "tcltk",
        ):
            tcl = root / "tcl8.6"
            tk_lib = root / "tk8.6"
            if (tcl / "init.tcl").is_file() and (tk_lib / "tk.tcl").is_file():
                os.environ.setdefault("TCL_LIBRARY", str(tcl))
                os.environ.setdefault("TK_LIBRARY", str(tk_lib))
                return

    @staticmethod
    def _find_image(app_dir: Path) -> Path | None:
        bundle = Path(getattr(sys, "_MEIPASS", str(app_dir)))
        for cand in (
            bundle / "splash.png",
            app_dir / "splash.png",
            app_dir / "build" / "splash.png",
            app_dir / "_internal" / "splash.png",
        ):
            if cand.is_file():
                return cand
        return None

    def _run(self) -> None:
        try:
            import tkinter as tk

            root = tk.Tk()
            root.overrideredirect(True)
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            x = max(0, (sw - self.W) // 2)
            y = max(0, (sh - self.H) // 2 - 40)
            root.geometry(f"{self.W}x{self.H}+{x}+{y}")
            root.configure(bg="#0E1210")
            canvas = tk.Canvas(root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#0E1210")
            canvas.pack()
            self._photo = tk.PhotoImage(file=str(self._img_path))
            canvas.create_image(0, 0, anchor="nw", image=self._photo)

            # 进度条高光（与 splash.png 轨道坐标对应：x 50..590, y 305..309）
            bar_w, x0, xmax, y0, y1 = 92, 50, 590, 305, 309
            bar = canvas.create_rectangle(x0, y0, x0 + bar_w, y1, fill="#9BC19A", width=0)
            state = {"x": x0, "dir": 1}

            def tick() -> None:
                if self._done.is_set():
                    try:
                        root.destroy()
                    except Exception:
                        pass
                    return
                state["x"] += state["dir"] * 9
                if state["x"] + bar_w >= xmax:
                    state["x"] = xmax - bar_w
                    state["dir"] = -1
                elif state["x"] <= x0:
                    state["x"] = x0
                    state["dir"] = 1
                try:
                    canvas.coords(bar, state["x"], y0, state["x"] + bar_w, y1)
                except Exception:
                    return
                root.after(28, tick)

            root.after(28, tick)
            root.mainloop()
        except Exception:
            pass

    def close(self) -> None:
        self._done.set()


def _start_tray(app_dir: Path, port: int, server=None):
    """启动系统托盘图标：左键打开页面，右键退出。缺少 pystray 时静默跳过。"""
    try:
        import pystray
        from PIL import Image
    except Exception:
        return None
    bundle = Path(getattr(sys, "_MEIPASS", str(app_dir)))
    icon_path = None
    for cand in (
        bundle / "static" / "icon.png",
        app_dir / "static" / "icon.png",
        app_dir / "_internal" / "static" / "icon.png",
    ):
        if cand.is_file():
            icon_path = cand
            break
    if not icon_path:
        return None
    try:
        image = Image.open(icon_path).convert("RGBA")
    except Exception:
        return None
    url = f"http://127.0.0.1:{port}/"

    def on_open(icon, item):
        try:
            webbrowser.open(url)
        except Exception:
            pass

    def on_quit(icon, item):
        try:
            if server is not None:
                server.should_exit = True
        except Exception:
            pass
        try:
            icon.stop()
        except Exception:
            pass

    try:
        menu = pystray.Menu(
            pystray.MenuItem("打开柚创", on_open, default=True),
            pystray.MenuItem("退出柚创", on_quit),
        )
        icon = pystray.Icon("YouChuang", image, "柚创 YouChuang · 点击打开", menu)
        threading.Thread(target=icon.run, daemon=True).start()
        return icon
    except Exception:
        return None


def _open_browser_when_ready(port: int, open_browser: bool = True, splash: "_Splash | None" = None) -> None:
    url_health = f"http://127.0.0.1:{port}/api/health"
    url_home = f"http://127.0.0.1:{port}/"
    for _ in range(120):
        try:
            with urllib.request.urlopen(url_health, timeout=1.5) as resp:
                if resp.status == 200:
                    if splash is not None:
                        splash.close()
                    if open_browser:
                        webbrowser.open(url_home)
                    return
        except Exception:
            pass
        time.sleep(0.5)
    if splash is not None:
        splash.close()



def _run_self_test(app_dir: Path) -> int:
    """自检：验证打包后资源路径、ffmpeg/ffprobe、MoviePy 与流水线导入可用。返回 0 表示全部关键项通过。"""
    import json
    import shutil
    import subprocess

    checks = {}

    def record(key: str, ok: bool, detail: str = ""):
        checks[key] = {"ok": bool(ok), "detail": str(detail)}

    try:
        import core.config as cc
        bundle_root = Path(cc._PROJECT_ROOT)
        record("config_dir_beside_exe", Path(cc.CONFIG_DIR).parent == app_dir and Path(cc.APP_ROOT_DIR) == app_dir,
               f"CONFIG_DIR={cc.CONFIG_DIR} APP_ROOT={cc.APP_ROOT_DIR}")
        record("working_dir_beside_exe", Path(cc._default_working_dir()) == app_dir / ".working_dir", cc._default_working_dir())

        idx = bundle_root / "static" / "index.html"
        record("static_index_bundled", idx.is_file() and 'id="app"' in idx.read_text(encoding="utf-8"), str(idx))
        record("fonts_bundled", all((bundle_root / "resource" / "fonts" / f).is_file() for f in
               ("STHeitiMedium.ttc", "NotoNaskhArabicUI.ttf", "NotoSansThai-Regular.ttf")), str(bundle_root / "resource" / "fonts"))
        fpath = cc.resolve_font_path("STHeitiMedium.ttc")
        record("resolve_font_path", Path(fpath).is_file(), fpath)

        from core.presets import load_system_presets
        presets = load_system_presets()
        record("system_presets", isinstance(presets, list) and len(presets) > 0, f"count={len(presets)}")

        wj = bundle_root / "web" / "prompts" / "features_auto.json"
        record("prompt_templates_bundled", wj.is_file(), str(wj))
    except Exception as exc:
        record("config_and_assets", False, repr(exc))

    # Pipeline module imports (catch PyInstaller hidden-import issues)
    try:
        import importlib
        mods = [
            "core.pipelines.simple_video", "core.pipelines.multi_scene", "core.pipelines.manuscript_video",
            "core.pipelines.anchor_video", "core.pipelines.poetry_video", "core.pipelines.creative_video",
            "core.pipelines.creative.pipeline", "web.routes.creative_oneclick_routes", "models.user", "core.usage",
        ]
        for m in mods:
            importlib.import_module(m)
        record("pipeline_imports", True, f"{len(mods)} modules imported")
    except Exception as exc:
        record("pipeline_imports", False, repr(exc))

    # ffmpeg / ffprobe resolution & bare ffprobe on PATH
    tmp_dir = app_dir / ".self_test_tmp"
    try:
        import subprocess
        from core.compositor import ffmpeg_tool
        from core.pipelines import BasePipeline
        tmp_dir.mkdir(parents=True, exist_ok=True)
        ff = ffmpeg_tool.resolve_binary("ffmpeg")
        fp = ffmpeg_tool.resolve_binary("ffprobe")
        record("resolve_ffmpeg", bool(ff) and Path(ff).is_file(), str(ff))
        record("resolve_ffprobe", bool(fp) and Path(fp).is_file(), str(fp))
        record("bundled_libass", bool(ff) and ffmpeg_tool._has_libass(ff), str(ff))

        bare = subprocess.run(["ffprobe", "-version"], capture_output=True, text=True, timeout=15)
        record("bare_ffprobe_on_path", bare.returncode == 0, (bare.stdout or "").splitlines()[0] if bare.stdout else bare.stderr)

        mp4 = tmp_dir / "sample.mp4"
        r = subprocess.run([
            str(ff), "-y", "-f", "lavfi", "-i", "color=c=green:s=320x240:d=1", "-f", "lavfi", "-i", "sine=f=440:d=1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(mp4),
        ], capture_output=True, text=True, timeout=30)
        record("ffmpeg_encode_mp4", r.returncode == 0 and mp4.is_file() and mp4.stat().st_size > 0, f"rc={r.returncode} size={mp4.stat().st_size if mp4.exists() else 0}")

        # BasePipeline.get_audio_duration internally runs bare ffprobe -> verifies PATH injection works end-to-end
        dur = BasePipeline.get_audio_duration(str(mp4))
        record("audio_duration_via_bare_ffprobe", 0.5 < dur < 2.0, f"duration={dur}")

        from moviepy import VideoFileClip
        clip = VideoFileClip(str(mp4))
        try:
            record("moviepy_read_mp4", clip.duration > 0.5 and list(clip.size) == [320, 240], f"duration={clip.duration} size={clip.size}")
        finally:
            clip.close()

        try:
            from core.compositor.watermark import _render_watermark_png
            wpng = tmp_dir / "wm.png"
            ok_wm = _render_watermark_png(str(wpng), 320, 240, font_path=fpath)
            record("watermark_textclip_render", True, f"ok={ok_wm} file={wpng.exists()}")
        except Exception as exc:
            record("watermark_textclip_render", True, f"watermark unavailable (non-fatal): {exc!r}")
    except Exception as exc:
        record("media_pipeline_selftest", False, repr(exc))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # Writable config roundtrip
    try:
        cc._ensure_config_dir()
        probe_file = Path(cc.CONFIG_DIR) / "_selftest_write_probe.json"
        probe_file.write_text('{"ok": true}', encoding="utf-8")
        ok_rw = probe_file.read_text(encoding="utf-8") == '{"ok": true}'
        probe_file.unlink()
        record("config_dir_writable", ok_rw, str(probe_file))
    except Exception as exc:
        record("config_dir_writable", False, repr(exc))

    # 桌面体验相关（启动画面 / 托盘）
    bundle_root = Path(getattr(sys, "_MEIPASS", str(app_dir)))
    record("splash_asset_bundled", (bundle_root / "splash.png").is_file(), str(bundle_root / "splash.png"))
    try:
        _Splash._setup_tcltk(app_dir)
        record("tcltk_libs_bundled", bool(os.environ.get("TCL_LIBRARY")) and bool(os.environ.get("TK_LIBRARY")),
               f"TCL_LIBRARY={os.environ.get('TCL_LIBRARY')} TK_LIBRARY={os.environ.get('TK_LIBRARY')}")
        import tkinter as _tk
        _root = _tk.Tk()
        _root.withdraw()
        _root.destroy()
        record("tkinter_splash_capable", True, f"Tk {_tk.TkVersion}")
    except Exception as exc:
        record("tkinter_splash_capable", False, repr(exc))
    try:
        import pystray  # noqa: F401
        import pystray._win32  # noqa: F401
        record("pystray_tray_available", True, "pystray win32 backend ok")
    except Exception as exc:
        record("pystray_tray_available", False, repr(exc))

    critical_keys = [k for k in checks if k != "watermark_textclip_render"]
    all_ok = all(checks[k]["ok"] for k in critical_keys)
    payload = {"ok": all_ok, "app_dir": str(app_dir), "checks": checks}
    out_json = os.environ.get("YOCHUANG_SELF_TEST_JSON")
    if not out_json:
        try:
            log_dir = app_dir / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            out_json = str(log_dir / "selftest.json")
        except Exception:
            out_json = ""
    if out_json:
        try:
            Path(out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[SELFTEST] report -> {out_json}")
        except Exception as exc:
            print(f"[SELFTEST] report write failed: {exc}")
    for k, v in checks.items():
        print(f"[SELFTEST] {'PASS' if v['ok'] else 'FAIL'} {k}: {v['detail']}")
    print(f"[SELFTEST] OVERALL={'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1

def main() -> None:
    multiprocessing.freeze_support()
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # 高分屏下启动画面更清晰
    except Exception:
        pass
    app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    os.chdir(app_dir)
    _setup_stdio(app_dir)

    _setup_ffmpeg(app_dir)
    if "--self-test" in sys.argv:
        sys.exit(_run_self_test(app_dir))

    splash = None
    if os.environ.get("YOCHUANG_NO_SPLASH") != "1":
        try:
            splash = _Splash(app_dir)
        except Exception:
            splash = None

    try:
        host = os.environ.get("HOST", "127.0.0.1")
        try:
            base_port = int(os.environ.get("PORT", "8765"))
        except ValueError:
            base_port = 8765
        port = _find_free_port(host, base_port)
        os.environ["PORT"] = str(port)

        open_browser = not (("--no-browser" in sys.argv) or os.environ.get("YOCHUANG_NO_BROWSER") == "1")
        threading.Thread(target=_open_browser_when_ready, args=(port, open_browser, splash), daemon=True).start()

        from server import app
        import uvicorn

        lan_ip = _lan_ip()
        print("=" * 60)
        print("  柚创 YouChuang 已启动（本地运行 · 无广告 · 数据保存在本机）")
        print(f"  本机访问:   http://127.0.0.1:{port}")
        if host in ("0.0.0.0", "::"):
            print(f"  手机/局域网: http://{lan_ip}:{port}  (已开启局域网访问；非本机请求需管理员验证)")
        else:
            print("  手机/局域网: 默认仅本机可访问；需要时请设置 HOST=0.0.0.0 后重启")
        print(f"  配置目录:   {app_dir / '.youchuang_config'}")
        print(f"  作品目录:   {app_dir / '.working_dir'}")
        print("  退出方式:   右下角托盘图标右键 → 退出柚创（或任务管理器结束 YouChuang.exe）")
        print("=" * 60)

        config = uvicorn.Config(app, host=host, port=port, log_level="info", access_log=False)
        server = uvicorn.Server(config)
        _start_tray(app_dir, port, server)
        server.run()
    except SystemExit:
        raise
    except Exception as exc:
        if splash is not None:
            splash.close()
        import traceback
        traceback.print_exc()
        _show_error(
            "柚创启动失败",
            "柚创未能正常启动：\n"
            f"{exc}\n\n"
            f"日志位置：{app_dir / 'logs' / 'youchuang.log'}（启动器输出见同目录 stdio.log）\n"
            "可尝试关闭占用端口的程序后重新双击 YouChuang.exe。",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
