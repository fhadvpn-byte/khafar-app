# -*- coding: utf-8 -*-
"""ضغط موحّد للصور قبل الحفظ. التواقيع تبقى PNG بخلفية بيضاء أو شفافة."""
from __future__ import annotations

import base64
import io

from PIL import Image, ImageOps

PHOTO_MAX_PX = 1400
PHOTO_JPEG_QUALITY = 78
SIGNATURE_MAX_PX = 1400


def _open_image(raw: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(raw))
    img.load()
    return ImageOps.exif_transpose(img)


def _has_alpha(img: Image.Image) -> bool:
    if img.mode in ("RGBA", "LA"):
        return True
    return img.mode == "P" and "transparency" in (img.info or {})


def to_rgb_on_white(img: Image.Image) -> Image.Image:
    """يفرد الشفافية على أبيض نقي حتى لا تتحول الخلفية إلى أسود."""
    if _has_alpha(img):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def compress_photo_bytes(raw: bytes, *, max_px: int = PHOTO_MAX_PX, quality: int = PHOTO_JPEG_QUALITY) -> bytes:
    """صورة فوتوغرافية: RGB JPEG محسّن، أقصى بُعد 1400."""
    if not raw:
        return b""
    if raw[:5] == b"%PDF-" or raw[:4] == b"%PDF":
        return b""
    try:
        img = _open_image(raw)
        rgb = to_rgb_on_white(img)
        if max(rgb.size) > max_px:
            rgb.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=int(quality), optimize=True)
        return buf.getvalue()
    except Exception:
        return b""


def compress_signature_bytes(raw: bytes, *, max_px: int = SIGNATURE_MAX_PX) -> bytes:
    """توقيع: PNG مضغوط. الشفافية تُحفظ، وإلا فالخلفية بيضاء #FFFFFF وليست سوداء."""
    if not raw:
        return b""
    try:
        img = _open_image(raw)
        if max(img.size) > max_px:
            img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        if _has_alpha(img):
            img.convert("RGBA").save(buf, format="PNG", optimize=True)
        else:
            to_rgb_on_white(img).save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return b""


def _b64_to_raw(payload: str) -> bytes:
    text = str(payload or "").strip()
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[-1]
    if not text:
        return b""
    try:
        return base64.b64decode(text)
    except Exception:
        return b""


def compress_photo_b64(payload: str, *, max_px: int = PHOTO_MAX_PX, quality: int = PHOTO_JPEG_QUALITY) -> str:
    try:
        out = compress_photo_bytes(_b64_to_raw(payload), max_px=max_px, quality=quality)
    except Exception:
        return ""
    if not out:
        return ""
    return base64.b64encode(out).decode("ascii")


def compress_signature_b64(payload: str, *, max_px: int = SIGNATURE_MAX_PX) -> str:
    try:
        out = compress_signature_bytes(_b64_to_raw(payload), max_px=max_px)
    except Exception:
        return ""
    if not out:
        return ""
    return base64.b64encode(out).decode("ascii")
