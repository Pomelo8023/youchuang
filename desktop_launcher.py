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

    critical_keys = [k for k in checks if k != "watermark_textclip_render"]
    all_ok = all(checks[k]["ok"] for k in critical_keys)
    payload = {"ok": all_ok, "app_dir": str(app_dir), "checks": checks}
    out_json = os.environ.get("YOCHUANG_SELF_TEST_JSON")
    if out_json:
        Path(out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in checks.items():
        print(f"[SELFTEST] {'PASS' if v['ok'] else 'FAIL'} {k}: {v['detail']}")
    print(f"[SELFTEST] OVERALL={'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1

def main() -> None:
    multiprocessing.freeze_support()
    app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    os.chdir(app_dir)

    _setup_ffmpeg(app_dir)
    if "--self-test" in sys.argv:
        sys.exit(_run_self_test(app_dir))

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
