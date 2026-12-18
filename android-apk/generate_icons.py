# -*- coding: utf-8 -*-
"""توليد أيقونات التطبيق من شعار ميدان الخفر بدون قصّ المحتوى."""
from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Pillow مطلوب: pip install Pillow") from exc

ROOT = Path(__file__).resolve().parents[1]
SRC_CANDIDATES = [ROOT / "khafar_app_logo.jpg", ROOT / "logo.jpeg", ROOT / "logo.jpg"]
DENSITIES = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}
RES = Path(__file__).resolve().parent / "app" / "src" / "main" / "res"


def _find_logo() -> Path:
    for p in SRC_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("لم يُعثر على khafar_app_logo.jpg أو logo.jpeg")


def _fit_contain(src: Image.Image, box: int, pad_ratio: float = 0.10) -> Image.Image:
    canvas = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    inner = max(1, int(box * (1.0 - 2 * pad_ratio)))
    img = src.convert("RGBA")
    img.thumbnail((inner, inner), Image.Resampling.LANCZOS)
    x = (box - img.width) // 2
    y = (box - img.height) // 2
    canvas.paste(img, (x, y), img)
    return canvas


def _rounded(img: Image.Image, radius_ratio: float = 0.22) -> Image.Image:
    w, h = img.size
    r = max(2, int(min(w, h) * radius_ratio))
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def _circle(img: Image.Image) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((1, 1, w - 2, h - 2), fill=255)
    # حافة ذهبية خفيفة حول الدائرة
    ring = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((0, 0, w - 1, h - 1), outline=(212, 175, 55, 255), width=max(1, w // 32))
    out = Image.new("RGBA", (w, h), (6, 78, 59, 255))  # خلفية خضراء مرورية
    out.paste(img, (0, 0), mask)
    out = Image.alpha_composite(out, ring)
    circled = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    circled.paste(out, (0, 0), mask)
    return circled


def main() -> None:
    logo_path = _find_logo()
    src = Image.open(logo_path)
    print(f"Logo: {logo_path}")
    for folder, size in DENSITIES.items():
        out_dir = RES / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        base = _fit_contain(src, size, pad_ratio=0.08)
        # خلفية خضراء ناعمة تحت الشعار
        bg = Image.new("RGBA", (size, size), (6, 78, 59, 255))
        composed = Image.alpha_composite(bg, base)
        square = _rounded(composed, radius_ratio=0.20)
        round_icon = _circle(_fit_contain(src, size, pad_ratio=0.14))
        square_path = out_dir / "ic_launcher.png"
        round_path = out_dir / "ic_launcher_round.png"
        square.save(square_path, "PNG")
        round_icon.save(round_path, "PNG")
        print(f"  {folder}: {size}px -> {square_path.name}, {round_path.name}")
    print("Icons generated successfully.")


if __name__ == "__main__":
    main()
