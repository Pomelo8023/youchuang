"""生成桌面版视觉素材：应用图标（youChuang.ico）与启动画面（splash.png）。

依赖 Pillow；在打包前执行（build_exe.ps1 会自动调用）。
用法：python scripts/make_desktop_assets.py
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_ICON = ROOT / "static" / "icon.png"
FONT_CJK = ROOT / "resource" / "fonts" / "STHeitiMedium.ttc"
OUT_DIR = ROOT / "build"


def _extract_logo(path: Path) -> Image.Image:
    """把白底 logo 抠成透明底并裁掉空白（按色彩饱和度抠图，避免残留灰白底纹）。"""
    src = Image.open(path).convert("RGB")
    r, g, b = src.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mn = ImageChops.darker(ImageChops.darker(r, g), b)
    sat = ImageChops.subtract(mx, mn)

    def _alpha(v: int) -> int:
        if v <= 16:
            return 0
        if v >= 56:
            return 255
        return int((v - 16) * 255 / 40)

    alpha = sat.point(_alpha)
    rgba = src.convert("RGBA")
    rgba.putalpha(alpha)
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def _vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    grad = Image.new("RGB", (1, h))
    px = grad.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return grad.resize((w, h))


def _paste_glow(base: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int], max_alpha: int, blur: int) -> None:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    mask = Image.new("L", base.size, 0)
    d = ImageDraw.Draw(mask)
    d.ellipse(box, fill=max_alpha)
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    layer.paste(Image.new("RGBA", base.size, color + (255,)), (0, 0), mask)
    base.alpha_composite(layer)


def make_icon(logo: Image.Image) -> Path:
    size = 512
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bg = _vertical_gradient((size, size), (34, 54, 41), (13, 21, 16)).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, size - 24, size - 24), radius=112, fill=255)
    icon.paste(bg, (0, 0), mask)

    _paste_glow(icon, (40, -120, 472, 300), (122, 155, 122), 92, 70)

    # 细描边增加质感
    border = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((25, 25, size - 25, size - 25), radius=111, outline=(155, 193, 154, 70), width=4)
    icon.alpha_composite(border)

    logo_size = 344
    ratio = logo.width / logo.height
    lh = logo_size
    lw = int(logo_size * ratio)
    lg = logo.resize((lw, lh), Image.LANCZOS)

    # 轻投影
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (lw, lh), (0, 0, 0, 140)), ((size - lw) // 2, (size - lh) // 2 + 10), lg.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    icon.alpha_composite(shadow)
    icon.alpha_composite(lg, ((size - lw) // 2, (size - lh) // 2 - 2))

    out = OUT_DIR / "youChuang.ico"
    icon.resize((256, 256), Image.LANCZOS).save(
        out, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    )
    return out


def _font(size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_CJK), size)
    except Exception:
        return ImageFont.load_default()


def _draw_spaced(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font, fill, spacing: int = 3):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += int(draw.textlength(ch, font=font)) + spacing


def make_splash(logo: Image.Image) -> Path:
    w, h = 640, 360
    base = _vertical_gradient((w, h), (20, 29, 24), (10, 14, 12)).convert("RGBA")
    _paste_glow(base, (10, -190, 630, 250), (122, 155, 122), 96, 88)
    _paste_glow(base, (430, 210, 780, 470), (232, 154, 94), 46, 90)

    # 细网格噪点感（非常淡的斜向高光）
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(0, 0), (300, 0), (120, h), (0, h)], fill=(255, 255, 255, 6))
    base.alpha_composite(sheen)

    # logo + 投影
    lh = 124
    lw = int(lh * logo.width / logo.height)
    lg = logo.resize((lw, lh), Image.LANCZOS)
    lx, ly = 52, 88
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (lw, lh), (0, 0, 0, 150)), (lx + 2, ly + 12), lg.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    base.alpha_composite(shadow)
    base.alpha_composite(lg, (lx, ly))

    draw = ImageDraw.Draw(base)
    title_font = _font(44)
    en_font = _font(20)
    tag_font = _font(15)
    small_font = _font(13)
    tiny_font = _font(12)

    tx, ty = 204, 106
    draw.text((tx, ty), "柚创", font=title_font, fill=(236, 240, 234, 255))
    title_w = int(draw.textlength("柚创", font=title_font))
    draw.text((tx + title_w + 14, ty + 24), "YouChuang", font=en_font, fill=(155, 193, 154, 255))

    draw.text((206, 178), "本地优先  ·  无广告  ·  多模态 AI 创作工作台", font=tag_font, fill=(162, 174, 163, 255))

    # 分隔线
    line = Image.new("RGBA", (w, 1), (255, 255, 255, 0))
    for x in range(52, 588):
        t = (x - 52) / (588 - 52)
        a = int(26 * (1 - abs(t - 0.5) * 2))
        line.putpixel((x, 0), (255, 255, 255, a))
    base.alpha_composite(line, (0, 256))

    # 底部状态与版本
    base.alpha_composite(_dot_blink(), (52, 285))
    draw = ImageDraw.Draw(base)
    draw.text((68, 279), "正在启动本地服务…", font=small_font, fill=(141, 156, 144, 255))
    try:
        _ver = json.loads((ROOT / "package.json").read_text(encoding="utf-8")).get("version", "")
    except Exception:
        _ver = ""
    draw.text((588, 280), f"v{_ver}" if _ver else "", font=tiny_font, fill=(95, 111, 99, 255), anchor="ra")

    # 进度条轨道（启动器在该坐标上叠加流动高光）
    track = Image.new("RGBA", (w, 8), (0, 0, 0, 0))
    td = ImageDraw.Draw(track)
    td.rounded_rectangle((0, 0, 539, 7), radius=4, fill=(34, 46, 38, 255))
    base.alpha_composite(track, (50, 305))

    out = OUT_DIR / "splash.png"
    base.convert("RGB").save(out, "PNG", optimize=True)
    return out


def _dot_blink() -> Image.Image:
    dot = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(dot)
    d.ellipse((1, 1, 9, 9), fill=(155, 193, 154, 255))
    return dot.filter(ImageFilter.GaussianBlur(0.6))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    logo = _extract_logo(SRC_ICON)
    ico = make_icon(logo)
    splash = make_splash(logo)
    print(f"[assets] icon   -> {ico} ({ico.stat().st_size} bytes)")
    print(f"[assets] splash -> {splash} ({splash.stat().st_size} bytes)")


if __name__ == "__main__":
    main()