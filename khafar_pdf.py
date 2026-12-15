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
_CACHE_PREFIX = "pdf_v4_"
_CACHE_LIMIT = 15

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


def _prepare_a4_html(html_content: str, single_page: bool = True) -> str:
    import re
    h = html_content or ""
    h = re.sub(r'@page\s*\{[^}]*\}', '', h, flags=re.IGNORECASE | re.DOTALL)
    h = re.sub(r'@media\s+print\b', '@media all', h, flags=re.IGNORECASE)

    single_attr = "1" if single_page else "0"
    lock_height_css = (
        "height: 277mm !important; max-height: 277mm !important; overflow: hidden !important;"
        if single_page else
        "height: auto !important; overflow: visible !important;"
    )

    injected = f"""
<style id="khafar-pdf-master">
  @page {{
    size: A4 portrait;
    margin: 8mm;
  }}
  html, body {{
    margin: 0 !important;
    padding: 0 !important;
    width: 194mm !important;
    max-width: 194mm !important;
    min-height: 0 !important;
    {lock_height_css}
    background: #FFFFFF !important;
    direction: rtl !important;
    display: block !important;
    position: static !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}
  button, .no-print, .print-btn, .print-toolbar, .print-actions, [onclick*="print"] {{
    display: none !important;
  }}
  .khafar-dense-tables th, .khafar-dense-tables td {{
    padding-top: 2.5px !important;
    padding-bottom: 2.5px !important;
    line-height: 1.22 !important;
  }}
  .khafar-dense-tables table {{
    margin-bottom: 4px !important;
  }}
</style>
<script id="khafar-pdf-calibrator">
(function() {{
  window.print = function() {{}};
  var SINGLE_PAGE = "{single_attr}" === "1";

  function calibrateA4() {{
    document.querySelectorAll('button, .no-print, .print-btn, .print-toolbar, .print-actions, [onclick*="print"]').forEach(function(el) {{
      el.style.setProperty('display', 'none', 'important');
    }});

    if (!SINGLE_PAGE) return;

    var probe = document.createElement('div');
    probe.style.cssText = 'position:fixed;top:0;right:0;width:194mm;height:277mm;visibility:hidden;pointer-events:none;z-index:-1;';
    document.body.appendChild(probe);
    var rect = probe.getBoundingClientRect();
    var W = rect.width || 733;
    var H = rect.height || 1047;
    document.body.removeChild(probe);

    var stage = document.getElementById('khafar-a4-stage');
    var inner = document.getElementById('khafar-a4-inner');

    if (!stage) {{
      stage = document.createElement('div');
      stage.id = 'khafar-a4-stage';
      inner = document.createElement('div');
      inner.id = 'khafar-a4-inner';

      var toMove = [];
      Array.from(document.body.childNodes).forEach(function(node) {{
        if (node.nodeType === 1 && (node.tagName === 'SCRIPT' || node.tagName === 'STYLE' || node.tagName === 'LINK')) {{
          return;
        }}
        toMove.push(node);
      }});
      toMove.forEach(function(node) {{ inner.appendChild(node); }});
      stage.appendChild(inner);
      document.body.appendChild(stage);
    }}

    stage.style.cssText = [
      'width:' + W + 'px !important',
      'height:' + H + 'px !important',
      'max-height:' + H + 'px !important',
      'margin:0 auto !important',
      'padding:0 !important',
      'position:relative !important',
      'overflow:hidden !important',
      'background:#FFFFFF !important',
      'box-sizing:border-box !important',
      'page-break-inside:avoid !important',
      'page-break-after:avoid !important',
      'break-after:avoid !important'
    ].join(';');

    inner.classList.remove('khafar-dense-tables');
    inner.style.cssText = [
      'position:absolute !important',
      'top:0 !important',
      'right:0 !important',
      'width:' + W + 'px !important',
      'margin:0 !important',
      'padding:0 !important',
      'background:#FFFFFF !important',
      'box-sizing:border-box !important',
      'transform-origin:top right !important',
      'transform:none !important'
    ].join(';');

    inner.querySelectorAll('[data-khafar-mt]').forEach(function(el) {{
      el.style.removeProperty('margin-top');
      el.removeAttribute('data-khafar-mt');
    }});

    var selectors = '.a4-sheet, .takmeel-sheet, .takmeel-page, .a4-page, .print-page, .report-page, .sheet, .page';
    var wrappers = Array.from(inner.querySelectorAll(selectors));
    var visibleTop = Array.from(inner.children).filter(function(c) {{
      return c.tagName !== 'STYLE' && c.tagName !== 'SCRIPT' && c.tagName !== 'LINK' && getComputedStyle(c).display !== 'none';
    }});
    if (!wrappers.length && visibleTop.length === 1) {{
      wrappers = [visibleTop[0]];
    }}
    var card = wrappers[0] || (visibleTop.length === 1 ? visibleTop[0] : null);

    wrappers.forEach(function(el) {{
      el.style.setProperty('width', '100%', 'important');
      el.style.setProperty('max-width', '100%', 'important');
      el.style.setProperty('min-height', '0px', 'important');
      el.style.setProperty('height', 'auto', 'important');
      el.style.setProperty('max-height', 'none', 'important');
      el.style.setProperty('margin', '0', 'important');
      el.style.setProperty('box-shadow', 'none', 'important');
      el.style.setProperty('transform', 'none', 'important');
      el.style.setProperty('zoom', '1', 'important');
      el.style.setProperty('box-sizing', 'border-box', 'important');
    }});

    var naturalH = inner.scrollHeight;

    if (naturalH > H - 2) {{
      if (naturalH > H * 1.14) {{
        inner.classList.add('khafar-dense-tables');
        naturalH = inner.scrollHeight;
      }}
      if (naturalH > H - 2) {{
        var scale = Math.min(1.0, Math.max(0.40, (H - 4) / naturalH));
        for (var i = 0; i < 6; i++) {{
          inner.style.setProperty('width', (W / scale) + 'px', 'important');
          var hNow = inner.scrollHeight;
          var nextScale = Math.min(1.0, Math.max(0.40, (H - 4) / hNow));
          if (Math.abs(nextScale - scale) < 0.004) {{
            scale = nextScale;
            break;
          }}
          scale = nextScale;
        }}
        inner.style.setProperty('width', (W / scale) + 'px', 'important');
        var hFinal = inner.scrollHeight;
        if (hFinal * scale > H - 2) {{
          scale = Math.max(0.38, (H - 6) / hFinal);
          inner.style.setProperty('width', (W / scale) + 'px', 'important');
        }}
        inner.style.setProperty('transform-origin', 'top right', 'important');
        inner.style.setProperty('transform', 'scale(' + scale.toFixed(4) + ')', 'important');
        if (card) {{
          card.style.setProperty('min-height', Math.floor((H - 4) / scale) + 'px', 'important');
        }}
        return;
      }}
    }}

    if (card) {{
      card.style.setProperty('min-height', Math.floor(H - 2) + 'px', 'important');
      card.style.setProperty('display', 'flex', 'important');
      card.style.setProperty('flex-direction', 'column', 'important');
      var kids = Array.from(card.children).filter(function(c) {{
        return c.tagName !== 'STYLE' && c.tagName !== 'SCRIPT' && getComputedStyle(c).display !== 'none';
      }});
      if (kids.length >= 3) {{
        var idx = kids.length >= 4 ? kids.length - 2 : kids.length - 1;
        kids[idx].setAttribute('data-khafar-mt', '1');
        kids[idx].style.setProperty('margin-top', 'auto', 'important');
      }}
    }}
  }}

  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', calibrateA4, {{once: true}});
  }} else {{
    calibrateA4();
  }}

  window.addEventListener('load', function() {{
    calibrateA4();
    setTimeout(calibrateA4, 60);
  }}, {{once: true}});

  Array.from(document.images || []).forEach(function(img) {{
    if (!img.complete) {{
      img.addEventListener('load', calibrateA4, {{once: true}});
    }}
  }});
}})();
</script>
"""
    if re.search(r'</body\s*>', h, flags=re.IGNORECASE):
        h = re.sub(r'</body\s*>', lambda _: injected + "\n</body>", h, count=1, flags=re.IGNORECASE)
    elif re.search(r'</html\s*>', h, flags=re.IGNORECASE):
        h = re.sub(r'</html\s*>', lambda _: injected + "\n</html>", h, count=1, flags=re.IGNORECASE)
    else:
        h = h + "\n" + injected
    return h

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
            "--virtual-time-budget=3000",
            "--window-size=794,1123",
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
    items: dict = box["items"]
    order: list = box["order"]
    stale = [key for key in list(items) if not str(key).startswith(_CACHE_PREFIX)]
    for key in stale:
        items.pop(key, None)
        try:
            order.remove(key)
        except ValueError:
            pass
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
    is_single = (len(re.findall(r'<\w+[^>]*class=["\'][^"\']*\ba4-sheet\b', html_content, flags=re.I)) <= 1) if single_page is None else bool(single_page)
    prepared = _prepare_a4_html(html_content, single_page=is_single)
    return _run_browser(browser, prepared)


def get_or_build_pdf(html_content: str, *, single_page: bool | None = None) -> bytes | None:
    digest = _CACHE_PREFIX + hashlib.sha256(str(html_content or "").encode("utf-8")).hexdigest()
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
