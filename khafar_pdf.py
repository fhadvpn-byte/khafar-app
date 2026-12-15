"""توليد PDF رسمي A4 من HTML المحضر عبر متصفح صامت (Edge / Chrome / Chromium)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_CACHE_KEY = "_khafar_pdf_cache"
_CACHE_LIMIT = 15
_A4_CONTENT_PX = (297 - 14) * 96 / 25.4

_PDF_INJECT = """
<style id="khafar-pdf-only">
@page { size: A4 portrait; margin: 0mm !important; }
html, body {
  margin: 0 !important;
  padding: 0 !important;
  background: #FFFFFF !important;
  direction: rtl !important;
  -webkit-print-color-adjust: exact !important;
  print-color-adjust: exact !important;
}
html, body, .a4-sheet, .a4-outer-sheet, .a4, .a4-paper, .a4-page, .print-area {
  font-family: 'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Amiri', 'Arial', sans-serif !important;
}
.a4-sheet, .a4-outer-sheet, .a4, .a4-paper, .a4-page, .print-area {
  background: #FFFFFF !important;
  box-shadow: none !important;
  -webkit-print-color-adjust: exact !important;
  print-color-adjust: exact !important;
}
img, table, th, td, .doc-badge, .shaded, .lbl, .hdr {
  -webkit-print-color-adjust: exact !important;
  print-color-adjust: exact !important;
}
button, .no-print, .print-btn, .print-toolbar, .toolbar, .zoom-bar,
[onclick*="print"] {
  display: none !important;
}
</style>
<script id="khafar-pdf-fit">
(function () {
  var single = __KH_SINGLE__;
  var nodes = Array.prototype.slice.call(document.querySelectorAll(".a4-sheet"));
  if (!nodes.length) {
    nodes = Array.prototype.slice.call(document.querySelectorAll(".a4-outer-sheet, .a4, .a4-paper, .print-area"));
  }
  if (!single && nodes.length > 1) {
    nodes.forEach(function (node, idx) {
      if (idx < nodes.length - 1) {
        node.style.breakAfter = "page";
        node.style.pageBreakAfter = "always";
      }
    });
    return;
  }
  var sheet = nodes[0] || document.body;
  var avail = __KH_AVAIL__;
  var h = Math.max(sheet.scrollHeight || 0, sheet.offsetHeight || 0);
  if (h > avail && avail > 0) {
    var zoom = Math.max(0.42, avail / h);
    sheet.style.zoom = String(zoom);
    sheet.style.overflow = "hidden";
    sheet.style.maxHeight = avail + "px";
  }
})();
</script>
"""


def _candidate_browsers() -> list[Path]:
    found: list[Path] = []
    if sys.platform.startswith("linux"):
        names = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")
        for name in names:
            which = shutil.which(name)
            if which:
                found.append(Path(which))
        found.append(Path("/usr/bin/chromium"))
        found.append(Path("/usr/bin/chromium-browser"))
        found.append(Path("/usr/bin/google-chrome"))
    elif sys.platform == "win32":
        roots = [
            os.environ.get("PROGRAMFILES", r"C:\Program Files"),
            os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        rels = (
            Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
            Path("Google") / "Chrome" / "Application" / "chrome.exe",
        )
        for root in roots:
            if not root:
                continue
            base = Path(root)
            for rel in rels:
                found.append(base / rel)
        for name in ("msedge", "chrome"):
            which = shutil.which(name)
            if which:
                found.append(Path(which))
    else:
        for name in ("chromium", "google-chrome", "msedge", "chrome"):
            which = shutil.which(name)
            if which:
                found.append(Path(which))
    unique: list[Path] = []
    seen: set[str] = set()
    for path in found:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        if path.is_file():
            unique.append(path)
    return unique


def find_pdf_browser() -> Path | None:
    browsers = _candidate_browsers()
    return browsers[0] if browsers else None


def _sheet_count(html: str) -> int:
    return len(re.findall(r"""class\s*=\s*["'][^"']*\ba4-sheet\b""", str(html or ""), flags=re.I))


def _inject_pdf_layer(html: str, *, single_page: bool) -> str:
    avail = f"{_A4_CONTENT_PX:.2f}"
    flag = "true" if single_page else "false"
    block = (
        _PDF_INJECT.replace("__KH_SINGLE__", flag).replace("__KH_AVAIL__", avail)
    )
    doc = str(html or "")
    lower = doc.lower()
    idx = lower.rfind("</body>")
    if idx >= 0:
        return doc[:idx] + block + doc[idx:]
    return doc + block


def _run_browser(browser: Path, html_text: str) -> bytes | None:
    run_kwargs: dict = {}
    if sys.platform == "win32":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with tempfile.TemporaryDirectory(prefix="khafar_pdf_") as tmp:
        root = Path(tmp)
        profile = root / "profile"
        profile.mkdir(parents=True, exist_ok=True)
        html_file = root / "report.html"
        pdf_file = root / "report.pdf"
        html_file.write_text(html_text, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=2500",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_file}",
            Path(html_file).resolve().as_uri(),
        ]
        try:
            subprocess.run(
                cmd,
                check=False,
                timeout=50,
                capture_output=True,
                **run_kwargs,
            )
        except Exception:
            return None
        if not pdf_file.is_file() or pdf_file.stat().st_size < 400:
            return None
        return pdf_file.read_bytes()


def _cache_box() -> dict:
    box = st.session_state.get(_CACHE_KEY)
    if not isinstance(box, dict) or not isinstance(box.get("items"), dict) or not isinstance(box.get("order"), list):
        box = {"items": {}, "order": []}
        st.session_state[_CACHE_KEY] = box
    return box


def _cache_get(digest: str) -> bytes | None:
    try:
        box = _cache_box()
    except Exception:
        return None
    raw = box["items"].get(digest)
    return raw if isinstance(raw, (bytes, bytearray)) else None


def _cache_put(digest: str, data: bytes) -> None:
    try:
        box = _cache_box()
    except Exception:
        return
    items: dict = box["items"]
    order: list = box["order"]
    if digest in items:
        try:
            order.remove(digest)
        except ValueError:
            pass
    items[digest] = data
    order.append(digest)
    while len(order) > _CACHE_LIMIT:
        old = order.pop(0)
        items.pop(old, None)


def html_to_pdf_bytes(html_content: str, *, single_page: bool | None = None) -> bytes | None:
    browser = find_pdf_browser()
    if browser is None or not str(html_content or "").strip():
        return None
    one_page = _sheet_count(html_content) <= 1 if single_page is None else bool(single_page)
    prepared = _inject_pdf_layer(html_content, single_page=one_page)
    return _run_browser(browser, prepared)


def get_or_build_pdf(html_content: str, *, single_page: bool | None = None) -> bytes | None:
    digest = hashlib.sha256(str(html_content or "").encode("utf-8")).hexdigest()
    if single_page is not None:
        digest += ":1" if single_page else ":0"
    cached = _cache_get(digest)
    if cached:
        return cached
    data = html_to_pdf_bytes(html_content, single_page=single_page)
    if data:
        _cache_put(digest, data)
    return data


def _share_component(pdf_bytes: bytes, file_name: str) -> None:
    b64 = base64.b64encode(pdf_bytes).decode("ascii")
    safe_name = json_name(file_name)
    doc = """<!DOCTYPE html>
<html dir="rtl" lang="ar"><head><meta charset="utf-8">
<style>
  html, body { margin:0; padding:0; background:transparent; font-family:Tajawal,Cairo,Arial,sans-serif; }
  button {
    width:100%; min-height:52px; border-radius:12px; border:2.5px solid #FACC15; cursor:pointer;
    font-family:inherit; font-size:15px; font-weight:900; color:#fff;
    background:linear-gradient(135deg,#059669 0%,#0E7A5B 100%);
    touch-action:manipulation;
  }
</style></head><body>
<button type="button" id="khPdfShare">📲 طباعة / مشاركة PDF رسمي (A4 ثابت)</button>
<script>
var B64 = "__B64__";
var NAME = __NAME__;
function khPdfBytes() {
  var bin = atob(B64);
  var bytes = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}
document.getElementById("khPdfShare").addEventListener("click", function (ev) {
  if (ev && ev.preventDefault) ev.preventDefault();
  var bytes = khPdfBytes();
  var blob = new Blob([bytes], { type: "application/pdf" });
  var file = new File([blob], NAME, { type: "application/pdf" });
  var mobile = /iPad|iPhone|iPod|Android/i.test(navigator.userAgent || "");
  if (mobile && navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
    navigator.share({ files: [file], title: NAME }).catch(function (err) {
      if (err && err.name === "AbortError") return;
      var url = URL.createObjectURL(blob);
      window.open(url, "_blank");
    });
    return;
  }
  var url = URL.createObjectURL(blob);
  window.open(url, "_blank");
});
</script></body></html>"""
    doc = doc.replace("__B64__", b64).replace("__NAME__", safe_name)
    components.html(doc, height=64, scrolling=False)


def json_name(file_name: str) -> str:
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return json.dumps(name, ensure_ascii=False)


def render_pdf_action_bar(
    html_content: str,
    file_name: str = "محضر_رسمي.pdf",
    key_prefix: str = "pdf",
    single_page: bool | None = None,
) -> None:
    """شريط PDF الرسمي. زر طباعة المتصفح الحالي يبقى كما هو في الصفحة."""
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    if find_pdf_browser() is None:
        st.info("محرك PDF الرسمي غير متاح على هذا الخادم حالياً. زر طباعة المتصفح ما زال يعمل، وبعد إعادة التشغيل مع حزمة Chromium يظهر ملف PDF الثابت.")
        return
    try:
        pdf_bytes = get_or_build_pdf(html_content, single_page=single_page)
    except Exception:
        pdf_bytes = None
    if not pdf_bytes:
        st.info("تعذر تجهيز ملف PDF هذه المرة. زر طباعة المتصفح ما زال متاحاً.")
        return
    left, right = st.columns(2)
    with left:
        _share_component(pdf_bytes, name)
    with right:
        st.download_button(
            "📥 تنزيل ملف PDF (A4)",
            data=pdf_bytes,
            file_name=name,
            mime="application/pdf",
            use_container_width=True,
            key=f"{key_prefix}_pdf_dl",
        )
