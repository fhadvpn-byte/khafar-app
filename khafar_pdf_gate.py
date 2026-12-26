# -*- coding: utf-8 -*-
"""توليد PDF ومعاينته عند الطلب فقط، مع كاش قصير لبايتات الملف."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


_PDF_CACHE_SALT = "fp-ink-v6-mgr-sig-0A3282"
_OFFICIAL_PDF_ENGINE_OK = None


def _html_fingerprint(html_content: str) -> str:
    blob = _PDF_CACHE_SALT + "\n" + str(html_content or "")
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


@st.cache_resource(show_spinner=False)
def _cached_pdf_static_assets() -> dict:
    """حمّل الشعار وأي خطوط محلية مرة واحدة لمحرك بناء PDF."""
    base_dir = Path(__file__).resolve().parent
    assets = {"logo_b64": "", "fonts": {}}
    for fname in (
        "traffic_logo.png", "traffic_logo.PNG", "traffic_logo.jpg", "traffic_logo.jpeg",
        "passer_logo.png", "moi_logo.png",
    ):
        fpath = base_dir / fname
        if fpath.is_file():
            try:
                assets["logo_b64"] = base64.b64encode(fpath.read_bytes()).decode("ascii")
                break
            except Exception:
                continue
    for fname in ("Cairo-Regular.ttf", "Cairo-Bold.ttf", "Tajawal-Regular.ttf", "Tajawal-Bold.ttf"):
        fpath = base_dir / fname
        if fpath.is_file():
            try:
                assets["fonts"][fname] = fpath.read_bytes()
            except Exception:
                continue
    return assets


def _stamp_looks_like_fingerprint(width: int, height: int, img=None) -> bool:
    if width < 2 or height < 2:
        return False
    if height >= int(width * 1.12):
        return True
    if img is None:
        return False
    work = img.convert("RGBA")
    px = work.load()
    ink = 0
    official = 0
    step = max(1, (width * height) // 6000)
    for i in range(0, width * height, step):
        x, y = i % width, i // width
        r, g, b, a = px[x, y]
        if a < 24:
            continue
        ink += 1
        near_new = abs(r - 10) <= 18 and abs(g - 50) <= 22 and abs(b - 130) <= 28
        near_old = abs(r - 13) <= 18 and abs(g - 62) <= 22 and abs(b - 158) <= 28
        if near_new or near_old:
            official += 1
    return ink > 12 and (official / float(ink)) >= 0.55


def _is_light_sig_background(r: int, g: int, b: int, a: int) -> bool:
    if a < 18:
        return True
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mn >= 228 and (mx - mn) <= 24:
        return True
    if mn >= 208 and (mx - mn) <= 16:
        return True
    return False


def _fp_pixel_lum(r: int, g: int, b: int) -> int:
    return (int(r) * 77 + int(g) * 150 + int(b) * 29) >> 8


def _fp_is_glass_gap(r: int, g: int, b: int, a: int) -> bool:
    if a < 26:
        return True
    lum = _fp_pixel_lum(r, g, b)
    if lum >= 242:
        return True
    mn = min(r, g, b)
    mx = max(r, g, b)
    return mn >= 236 and (mx - mn) <= 18


def _fingerprint_already_official(img) -> bool:
    work = img.convert("RGBA")
    px = work.load()
    w, h = work.size
    ink = 0
    official = 0
    step = max(1, (w * h) // 8000)
    for i in range(0, w * h, step):
        x, y = i % w, i // w
        r, g, b, a = px[x, y]
        if _fp_is_glass_gap(r, g, b, a):
            continue
        ink += 1
        near_new = abs(r - 10) <= 8 and abs(g - 50) <= 8 and abs(b - 130) <= 8
        near_old = abs(r - 13) <= 8 and abs(g - 62) <= 8 and abs(b - 158) <= 8
        if near_new or near_old:
            official += 1
    return ink > 0 and (official / float(ink)) >= 0.85


def _boost_fingerprint_print_alpha(alpha: int) -> int:
    kept = min(255, max(0, int(alpha)))
    if kept <= 0:
        return 0
    return min(255, max(48, int(round(kept * 1.20))))


def _enhance_fingerprint_ink_image(img):
    from PIL import Image, ImageOps

    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    src = work.load()
    ink = (10, 50, 130)
    if _fingerprint_already_official(work):
        out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        dst = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = src[x, y]
                if _fp_is_glass_gap(r, g, b, a):
                    continue
                boosted = _boost_fingerprint_print_alpha(a)
                if boosted <= 0:
                    continue
                dst[x, y] = (ink[0], ink[1], ink[2], boosted)
        return out
    densities = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _fp_is_glass_gap(r, g, b, a):
                continue
            densities.append((float(a) / 255.0) * float(255 - _fp_pixel_lum(r, g, b)))
    peak = 95.0
    if densities:
        ordered = sorted(densities)
        p90 = ordered[int(round(0.90 * (len(ordered) - 1)))]
        if p90 > peak:
            peak = float(p90)
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _fp_is_glass_gap(r, g, b, a):
                continue
            density = (float(a) / 255.0) * float(255 - _fp_pixel_lum(r, g, b))
            normalized = min(1.0, max(0.0, density / peak))
            boosted = _boost_fingerprint_print_alpha(int(round((normalized ** 0.68) * 255.0)))
            if boosted <= 0:
                continue
            dst[x, y] = (ink[0], ink[1], ink[2], boosted)
    return out


def _enhance_manager_signature_ink_image(img):
    from PIL import Image, ImageOps

    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    src = work.load()
    ink_pixels = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _is_light_sig_background(r, g, b, a):
                continue
            kept = min(255, max(0, int(a)))
            if kept < 18:
                kept = min(255, max(kept, 255 - min(r, g, b)))
            if kept < 18:
                continue
            ink_pixels.append((x, y, kept))
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    if not ink_pixels:
        return out
    alphas = [item[2] for item in ink_pixels]
    amin = min(alphas)
    amax = max(alphas)
    span = max(1, amax - amin)
    dst = out.load()
    ink = (14, 58, 138)
    for x, y, kept in ink_pixels:
        norm = (kept - amin) / float(span)
        alpha = int(round(210 + (norm * 45.0)))
        dst[x, y] = (ink[0], ink[1], ink[2], min(255, max(210, alpha)))
    bbox = out.getchannel("A").point(lambda v: 255 if v >= 18 else 0).getbbox()
    if not bbox:
        return out
    bw = max(1, bbox[2] - bbox[0])
    bh = max(1, bbox[3] - bbox[1])
    margin_x = max(2, int(round(bw * 0.06)))
    margin_y = max(2, int(round(bh * 0.06)))
    cropped = out.crop((
        max(0, bbox[0] - margin_x),
        max(0, bbox[1] - margin_y),
        min(out.size[0], bbox[2] + margin_x),
        min(out.size[1], bbox[3] + margin_y),
    ))
    if cropped.size[0] > 1200 or cropped.size[1] > 480:
        cropped.thumbnail((1200, 480), Image.Resampling.LANCZOS)
    return cropped


def _enhance_signature_ink_image(img):
    from PIL import Image, ImageOps

    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    if _stamp_looks_like_fingerprint(*work.size, work):
        return _enhance_fingerprint_ink_image(work)
    src = work.load()
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    ink_count = 0
    ink = (14, 58, 138)
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _is_light_sig_background(r, g, b, a):
                continue
            kept = min(255, max(0, int(a)))
            if kept < 18:
                kept = min(255, max(kept, 255 - min(r, g, b)))
            if kept < 18:
                continue
            dst[x, y] = (ink[0], ink[1], ink[2], kept)
            ink_count += 1
    if ink_count <= 0:
        return out
    alpha = out.getchannel("A")
    solid = Image.new("RGBA", out.size, (*ink, 0))
    solid.putalpha(alpha)
    bbox = solid.getchannel("A").point(lambda v: 255 if v >= 18 else 0).getbbox()
    if not bbox:
        return solid
    bw = max(1, bbox[2] - bbox[0])
    bh = max(1, bbox[3] - bbox[1])
    margin_x = max(2, int(round(bw * 0.16)))
    margin_y = max(2, int(round(bh * 0.16)))
    cropped = solid.crop((
        max(0, bbox[0] - margin_x),
        max(0, bbox[1] - margin_y),
        min(solid.size[0], bbox[2] + margin_x),
        min(solid.size[1], bbox[3] + margin_y),
    ))
    if cropped.size[0] > 1200 or cropped.size[1] > 480:
        cropped.thumbnail((1200, 480), Image.Resampling.LANCZOS)
    return cropped


def _shrink_print_stamp_b64(raw_b64: str, *, manager_sig: bool = False) -> str:
    payload = str(raw_b64 or "").strip()
    if payload.startswith("data:") and "," in payload:
        payload = payload.split(",", 1)[-1].strip()
    if not payload:
        return ""
    try:
        from PIL import Image, ImageOps

        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        if manager_sig:
            img = _enhance_manager_signature_ink_image(img)
        elif _stamp_looks_like_fingerprint(*img.size, img):
            img = _enhance_fingerprint_ink_image(img)
            img.thumbnail((360, 440), getattr(Image, "Resampling", Image).LANCZOS)
        else:
            img = _enhance_signature_ink_image(img)
        buf = io.BytesIO()
        img.save(buf, format="PNG", compress_level=3)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return payload


def _shrink_html_print_stamps(html_content: str) -> str:
    html = str(html_content or "")
    if "data:image" not in html:
        return html

    def _replace(match: re.Match) -> str:
        tag = match.group(0)
        b64 = match.group(2)
        manager_sig = bool(re.search(r'\bid=["\']slot_duty["\']', tag, flags=re.I))
        shrunk = _shrink_print_stamp_b64(b64, manager_sig=manager_sig) or b64
        return match.group(1) + shrunk + match.group(3)

    return re.sub(
        r'(<img\b[^>]*class=["\'][^"\']*sig-slot-img[^"\']*["\'][^>]*src=["\']data:image/[^;]+;base64,)([^"\']+)(["\'])',
        _replace,
        html,
        flags=re.I,
    )


@st.cache_data(max_entries=8, ttl=300, show_spinner=False)
def _cached_pdf_bytes(html_digest: str, html_content: str) -> bytes:
    """يبني PDF مرة واحدة لكل بصمة خلال 300 ثانية، ولا يُستدعى أثناء تعبئة الحقول."""
    if not str(html_content or "").strip() or not html_digest:
        return b""
    try:
        _cached_pdf_static_assets()
        try:
            import importlib
            import os
            import sys

            mod = sys.modules.get("khafar_pdf")
            mfile = getattr(mod, "__file__", None) if mod is not None else None
            if mod is not None and mfile and os.path.isfile(mfile):
                cur_mt = os.path.getmtime(mfile)
                if getattr(mod, "_KHAFAR_HOT_MTIME", None) != cur_mt:
                    setattr(mod, "_KHAFAR_HOT_MTIME", cur_mt)
                    mod = importlib.reload(mod)
                    setattr(mod, "_KHAFAR_HOT_MTIME", cur_mt)
        except Exception:
            pass
        from khafar_pdf import find_pdf_browser, get_or_build_pdf

        prepared_html = _shrink_html_print_stamps(html_content)
        pdf_bytes = b""
        global _OFFICIAL_PDF_ENGINE_OK
        if find_pdf_browser() is not None and _OFFICIAL_PDF_ENGINE_OK is not False:
            try:
                pdf_bytes = bytes(get_or_build_pdf(prepared_html) or b"")
            except Exception:
                pdf_bytes = b""
            _OFFICIAL_PDF_ENGINE_OK = bool(pdf_bytes)
        if pdf_bytes:
            return pdf_bytes
        try:
            from weasyprint import HTML

            pdf_bytes = bytes(HTML(string=prepared_html, base_url=str(Path(__file__).resolve().parent)).write_pdf() or b"")
        except Exception:
            pdf_bytes = b""
        return pdf_bytes
    except Exception:
        return b""


def _session_pdf_bytes(prefix: str, digest: str) -> bytes:
    fp_key = f"_kh_pdf_bytes_fp_{prefix}"
    raw_key = f"_kh_pdf_bytes_{prefix}"
    if str(st.session_state.get(fp_key) or "") != digest:
        return b""
    raw = st.session_state.get(raw_key)
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) and raw else b""


def _store_session_pdf_bytes(prefix: str, digest: str, pdf_bytes: bytes) -> None:
    st.session_state[f"_kh_pdf_bytes_fp_{prefix}"] = digest
    st.session_state[f"_kh_pdf_bytes_{prefix}"] = bytes(pdf_bytes or b"")


def _clear_session_pdf_bytes(prefix: str) -> None:
    st.session_state.pop(f"_kh_pdf_bytes_fp_{prefix}", None)
    st.session_state.pop(f"_kh_pdf_bytes_{prefix}", None)


def _document_data_locked(prefix: str) -> bool:
    """الوثيقة مقفلة بعد الاعتماد، والبيانات ثابتة وجاهزة لزر طباعة محلي."""
    key = str(prefix or "").strip()
    ss = st.session_state
    if key == "acc_live":
        return bool(ss.get("officer_approved"))
    if key.startswith("arch_"):
        return True
    if key.startswith("sff_"):
        return bool(ss.get(f"_sff_locked_{key[4:]}"))
    if key.startswith("krd_"):
        return bool(ss.get(f"_sff_locked_rd_{key[4:]}"))
    if key.startswith("kpb_"):
        return bool(ss.get(f"_sff_locked_pb_{key[4:]}"))
    if key == "kbr_acc":
        return bool(ss.get("_sff_locked_br_acc"))
    if key == "sair_orig":
        return bool(ss.get("_sair_print_saved_fp"))
    return False


def _ready_pdf_bytes(prefix: str, digest: str, html: str, *, build: bool) -> bytes:
    cached = _session_pdf_bytes(prefix, digest)
    if cached:
        return cached
    if not build:
        return b""
    pdf_bytes = _cached_pdf_bytes(digest, html)
    if pdf_bytes:
        _store_session_pdf_bytes(prefix, digest, pdf_bytes)
    return pdf_bytes


def _pdf_pages_png_b64(pdf_bytes: bytes) -> list[str]:
    """حوّل صفحات PDF إلى صور PNG لمعاينة الأجهزة التي لا تعرض PDF داخل iframe."""
    raw = bytes(pdf_bytes or b"")
    if len(raw) < 20:
        return []
    try:
        import pypdfium2 as pdfium
    except Exception:
        return []
    pages: list[str] = []
    try:
        doc = pdfium.PdfDocument(raw)
        for idx in range(len(doc)):
            page = doc[idx]
            bitmap = page.render(scale=1.6)
            image = bitmap.to_pil()
            buf = io.BytesIO()
            image.save(buf, format="PNG", optimize=True)
            pages.append(base64.b64encode(buf.getvalue()).decode("ascii"))
        doc.close()
    except Exception:
        return []
    return pages


def _render_unified_pdf_action_bar(html_content: str, pdf_bytes: bytes, file_name: str) -> None:
    """ثلاثة أزرار تعمل من أول ضغطة: طباعة A4، مشاركة PDF، تنزيل PDF."""
    b64 = base64.b64encode(pdf_bytes).decode("ascii") if pdf_bytes else ""
    safe_name = json.dumps(
        (str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"),
        ensure_ascii=False,
    )
    print_html = str(html_content or "")
    try:
        from khafar_print_portal import inject_print_portal

        if print_html.strip():
            print_html = inject_print_portal(print_html)
    except Exception:
        pass
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
  html, body {{
    margin: 0; padding: 0; background: transparent;
    font-family: Tajawal, Cairo, Arial, sans-serif;
  }}
  .kh-pdf-actions {{ display: flex; flex-direction: column; gap: 8px; }}
  button {{
    display: block; width: 100%; min-height: 46px; margin: 0; padding: 0 12px;
    box-sizing: border-box; border-radius: 12px; border: 2px solid #FACC15;
    cursor: pointer; font-family: inherit; font-size: 14px; font-weight: 900;
    line-height: 1.2; color: #fff; touch-action: manipulation;
  }}
  #khPdfPrintA4 {{ background: linear-gradient(135deg, #059669 0%, #0E7A5B 100%); }}
  #khPdfShareOfficial {{ background: linear-gradient(135deg, #1D4ED8 0%, #1E40AF 100%); }}
  #khPdfDownloadOfficial {{ background: linear-gradient(135deg, #0F766E 0%, #115E59 100%); }}
  button:disabled {{ opacity: 0.55; cursor: not-allowed; }}
  iframe#khPrintFrame {{ position: fixed; width: 794px; height: 1123px; left: -10000px; top: 0; border: 0; }}
</style></head><body>
<div class="kh-pdf-actions">
  <button type="button" id="khPdfPrintA4">🖨️ طباعة رسمية A4</button>
  <button type="button" id="khPdfShareOfficial">📤 مشاركة PDF رسمي</button>
  <button type="button" id="khPdfDownloadOfficial">📥 تنزيل ملف PDF</button>
</div>
<iframe id="khPrintFrame" title="إطار طباعة A4" aria-hidden="true"></iframe>
<script>
var B64 = {json.dumps(b64).replace("</", "<\\/")};
var NAME = {safe_name.replace("</", "<\\/")};
var PRINT_HTML = {json.dumps(print_html, ensure_ascii=False).replace("</", "<\\/")};
var pdfBlob = null;
var pdfFile = null;
var pdfUrl = "";
function khHostAndroid() {{
  try {{ if (window.top && window.top.KhafarAndroid) return window.top.KhafarAndroid; }} catch (e0) {{}}
  try {{ if (window.parent && window.parent.KhafarAndroid) return window.parent.KhafarAndroid; }} catch (e1) {{}}
  try {{ if (window.KhafarAndroid) return window.KhafarAndroid; }} catch (e2) {{}}
  return null;
}}
function khPrepPdf() {{
  if (!B64 || pdfFile) return;
  var bin = atob(B64);
  var bytes = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  pdfBlob = new Blob([bytes], {{ type: "application/pdf" }});
  pdfFile = new File([pdfBlob], NAME, {{ type: "application/pdf" }});
  pdfUrl = URL.createObjectURL(pdfBlob);
}}
khPrepPdf();
function khAndroidPdf(mode) {{
  var bridge = khHostAndroid();
  if (bridge && typeof bridge.onPdfBase64 === "function" && B64) {{
    bridge.onPdfBase64(String(B64), String(NAME), String(mode || "chooser"));
    return true;
  }}
  return false;
}}
function khPrintA4() {{
  if (khAndroidPdf("print")) return;
  if (PRINT_HTML && String(PRINT_HTML).trim()) {{
    var frame = document.getElementById("khPrintFrame");
    try {{
      var win = frame.contentWindow;
      win.document.open();
      win.document.write(PRINT_HTML);
      win.document.close();
      win.focus();
      win.print();
      return;
    }} catch (ePrint) {{}}
    try {{
      var popup = window.open("", "_blank");
      if (popup) {{
        popup.document.open();
        popup.document.write(PRINT_HTML);
        popup.document.close();
        popup.focus();
        popup.print();
        return;
      }}
    }} catch (ePop) {{}}
  }}
  if (pdfUrl) {{
    var w = window.open(pdfUrl, "_blank");
    if (w) {{ try {{ w.focus(); w.print(); }} catch (ePdf) {{}} }}
  }}
}}
function khSharePdf() {{
  khPrepPdf();
  if (khAndroidPdf("share")) return;
  if (pdfFile && navigator.share) {{
    try {{
      navigator.share({{ files: [pdfFile], title: NAME }});
      return;
    }} catch (eShare) {{}}
  }}
  if (pdfUrl) window.open(pdfUrl, "_blank");
}}
function khDownloadPdf() {{
  khPrepPdf();
  if (khAndroidPdf("download")) return;
  if (!pdfUrl) return;
  var a = document.createElement("a");
  a.href = pdfUrl;
  a.download = NAME;
  document.body.appendChild(a);
  a.click();
  a.remove();
}}
document.getElementById("khPdfPrintA4").addEventListener("click", function (ev) {{
  if (ev && ev.preventDefault) ev.preventDefault();
  khPrintA4();
}});
document.getElementById("khPdfShareOfficial").addEventListener("click", function (ev) {{
  if (ev && ev.preventDefault) ev.preventDefault();
  khSharePdf();
}});
document.getElementById("khPdfDownloadOfficial").addEventListener("click", function (ev) {{
  if (ev && ev.preventDefault) ev.preventDefault();
  khDownloadPdf();
}});
if (!B64) {{
  document.getElementById("khPdfShareOfficial").disabled = true;
  document.getElementById("khPdfDownloadOfficial").disabled = true;
}}
</script></body></html>"""
    st.iframe(doc, height=168, alt="أزرار طباعة ومشاركة وتنزيل PDF")


def _render_a4_preview_frame(html_content: str, pdf_bytes: bytes) -> None:
    """اعرض ورقة A4 داخل إطار HTML متجاوب، مع صور الصفحات إن غاب HTML."""
    from khafar_print_portal import build_responsive_a4_preview_html, inject_print_portal

    html = str(html_content or "")
    if html.strip():
        try:
            html = inject_print_portal(html)
        except Exception:
            pass
        preview_doc = build_responsive_a4_preview_html(html)
    else:
        preview_doc = build_responsive_a4_preview_html("", _pdf_pages_png_b64(pdf_bytes))
    st.iframe(preview_doc, height=920, alt="معاينة الوثيقة A4")


def render_deferred_pdf_and_preview(
    html_content: str,
    *,
    file_name: str,
    key_prefix: str,
    preview_height: int = 920,
    preview_html: str | None = None,
    show_preview: bool | None = None,
    prepare_now: bool = False,
) -> None:
    """بعد الاعتماد أو وجود PDF في الكاش: زر طباعة محلي واحد بلا rerun."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(html_content or "")
    digest = _html_fingerprint(html)
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"

    dl_key = f"_kh_pdf_dl_{prefix}"
    print_key = f"_kh_pdf_print_{prefix}"
    fp_key = f"_kh_pdf_bar_fp_{prefix}"
    prev_fp = str(st.session_state.get(fp_key) or "")
    if prev_fp and prev_fp != digest:
        st.session_state.pop(dl_key, None)
        st.session_state.pop(print_key, None)
        st.session_state.pop(fp_key, None)
        _clear_session_pdf_bytes(prefix)

    cached_pdf = _session_pdf_bytes(prefix, digest)
    pdf_bytes = cached_pdf
    if html.strip() and pdf_bytes:
        st.session_state[fp_key] = digest

    if html.strip() or pdf_bytes:
        _render_unified_pdf_action_bar(html, pdf_bytes, name)

    preview_flag = f"_kh_show_a4_prev_{prefix}"
    preview_keep = f"_kh_show_a4_keep_{prefix}"
    preview_on = False
    if show_preview is None:
        if preview_flag not in st.session_state:
            st.session_state[preview_flag] = bool(st.session_state.get(preview_keep, False))
        preview_on = bool(
            st.toggle(
                "👁️ عرض معاينة الوثيقة (A4)",
                key=preview_flag,
                persist_state="session",
            )
        )
        st.session_state[preview_keep] = preview_on
        st.session_state.pop(f"_kh_show_a4_once_{prefix}", None)
    else:
        preview_on = bool(show_preview)
    if preview_on:
        source_html = preview_html if preview_html is not None else html
        if str(source_html or "").strip() or pdf_bytes:
            _render_a4_preview_frame(str(source_html or ""), pdf_bytes)
        else:
            st.info("لا توجد وثيقة جاهزة للمعاينة بعد.")

    # جهّز PDF بعد رسم المعاينة حتى لا تحجب المعاينة، ثم أعد الرسم لتسليح المشاركة من الكاش.
    if html.strip() and not pdf_bytes and not st.session_state.get(f"_kh_pdf_fail_{prefix}_{digest}"):
        with st.spinner("جارٍ تجهيز ملف PDF..."):
            pdf_bytes = _ready_pdf_bytes(prefix, digest, html, build=True)
        if pdf_bytes:
            st.session_state[fp_key] = digest
            st.rerun()
        st.session_state[f"_kh_pdf_fail_{prefix}_{digest}"] = True
        st.warning("تعذر تجهيز ملف PDF الآن. الطباعة من قالب A4 ما زالت متاحة.")
