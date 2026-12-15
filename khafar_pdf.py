"""توليد PDF رسمي A4 من HTML المحضر عبر متصفح صامت (Edge / Chrome / Chromium)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import ContentStream
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pypdf", "-q"])
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import ContentStream

import streamlit as st
import streamlit.components.v1 as components

_CACHE_KEY = "_khafar_pdf_cache"
_CACHE_PREFIX = "pdf_v12_"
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
      card.style.setProperty('justify-content', 'flex-start', 'important');
      /* التذييل فقط — ممنوع margin-top:auto على الجداول أو :last-child عشوائياً */
      var footer = null;
      Array.from(card.children).forEach(function(c) {{
        if (c.tagName === 'STYLE' || c.tagName === 'SCRIPT') return;
        if (c.matches && c.matches('.foot, .waqoat-foot, .sig-footer, .footer-meta, .a4-footer-zone, .a4-row-bot, .sig-bottom-cell')) {{
          footer = c;
        }}
      }});
      if (!footer) {{
        footer = card.querySelector('.foot, .waqoat-foot, .sig-footer, .footer-meta, .a4-footer-zone');
      }}
      if (footer && footer.tagName !== 'TABLE' && !footer.classList.contains('takmeel-fill-tbl')) {{
        footer.setAttribute('data-khafar-mt', '1');
        footer.style.setProperty('margin-top', 'auto', 'important');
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


_W_A4 = 595.2756
_H_A4 = 841.8898


def _prepare_tall_html(html_content: str, single_page: bool = True) -> str:
    h = html_content or ""
    # 1. حذف جميع وسوم <script> وأي كود _khafarPortalPrint متسرب بسبب </script> غير مهرب
    h = re.sub(r'<script\b[^>]*>.*?</script\s*>', '', h, flags=re.IGNORECASE | re.DOTALL)
    while re.search(r'</script\s*>', h, flags=re.IGNORECASE):
        h = re.sub(r'(?:window\._khafar|function\s+bind|_khafarPortalPrint)[\s\S]*?</script\s*>', '', h, flags=re.IGNORECASE)
        h = re.sub(r'</script\s*>', '', h, count=1, flags=re.IGNORECASE)
    h = re.sub(r'window\._khafarPortalPrint[\s\S]*?(?=</body|</html|$)', '', h, flags=re.IGNORECASE)

    # 2. إزالة وسوم الصور الفارغة نهائياً
    h = re.sub(
        r'<img\b[^>]*\bsrc=["\'](?:\s*|None|null|undefined|data:image/[^;"\']+;base64,\s*)["\'][^>]*>',
        '',
        h,
        flags=re.IGNORECASE,
    )
    if not single_page:
        return h

    h = re.sub(r'@page\s*\{[^}]*\}', '', h, flags=re.IGNORECASE | re.DOTALL)
    h = re.sub(r'@media\s+print\b', '@media all', h, flags=re.IGNORECASE)
    h = re.sub(
        r'(?:page-break-after|break-after)\s*:\s*(?:always|page)\s*!?(?:important)?',
        'break-after: auto',
        h,
        flags=re.IGNORECASE,
    )

    # مهم جداً: بدون !important داخل @page حتى لا يسقطها محرك Edge/Chromium
    css_and_marker = """
<style id="khafar-tall-a4-canvas">
  @page {
    size: 210mm 1600mm;
    margin: 0mm;
  }
  *, *::before, *::after {
    max-height: none !important;
    overflow: visible !important;
  }
  ::-webkit-scrollbar {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
  }
  div[style*="overflow"], div[style*="max-height"], div[style*="75vh"], div[style*="80vh"] {
    height: auto !important;
    max-height: none !important;
    overflow: visible !important;
  }
  html, body {
    margin: 0 !important;
    padding: 0 !important;
    width: 210mm !important;
    max-width: 210mm !important;
    min-height: 0 !important;
    height: auto !important;
    max-height: none !important;
    overflow: visible !important;
    background: #FFFFFF !important;
    direction: rtl !important;
    display: block !important;
    position: static !important;
    transform: none !important;
    zoom: 1 !important;
    font-family: 'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Amiri', 'Arial', 'Segoe UI Emoji', 'Segoe UI Symbol', 'Noto Color Emoji', sans-serif;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  body {
    padding: 6mm 6mm 0 6mm !important;
    box-sizing: border-box !important;
  }
  table {
    margin-bottom: 4px !important;
  }
  body > .a4-sheet,
  body > .takmeel-sheet,
  body > .takmeel-page,
  body > .a4-page,
  body > .print-page,
  body > .report-page,
  body > .sheet,
  body > .page,
  body > .a4,
  body > .a4-outer-sheet,
  .a4-sheet,
  .a4-outer-sheet,
  .a4 {
    width: 100% !important;
    max-width: 100% !important;
    min-height: 276mm !important;
    height: auto !important;
    max-height: none !important;
    margin: 0 auto !important;
    box-shadow: none !important;
    transform: none !important;
    zoom: 1 !important;
    box-sizing: border-box !important;
    page-break-after: avoid !important;
    break-after: avoid !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
  }
  /* إخفاء إطار المعاينة على الشاشة داخل PDF وحدة الحوادث */
  .kh-studio, .kh-studio-bar, .a4-preview-viewport, #a4PreviewViewport,
  #kh-preview-viewport, .kh-preview-viewport, #kh-preview-sizer, .kh-preview-sizer,
  #kh-preview-paper, .kh-preview-paper,
  .a4-page-frame, #a4PageFrame, #khafarZoomViewport, #khafarZoomSizer, #khafarZoomCanvas {
    background: #FFFFFF !important;
    border: none !important;
    outline: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    height: auto !important;
    max-height: none !important;
    overflow: visible !important;
    transform: none !important;
    position: static !important;
  }
  /* وحدة الحوادث فقط: إطار مزدوج وارتفاع A4 كامل */
  #a4Sheet,
  .a4-sheet.a4-paper,
  .a4-sheet.a4-page.print-area {
    min-height: 281mm !important;
    height: auto !important;
    max-height: none !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    border: 2px solid #065F46 !important;
    outline: 1px solid #A7F3D0 !important;
    outline-offset: -5px !important;
    border-radius: 0 !important;
    background: #FFFFFF !important;
    padding: 0 !important;
  }
  /* نماذج التكميل الإحصائية: دائماً من الأعلى بلا space-between */
  #a4Sheet.takmeel-sheet,
  #a4Sheet.takmeel-waqoat,
  .a4.takmeel-sheet,
  .a4.takmeel-waqoat {
    justify-content: flex-start !important;
  }
  #a4Sheet.takmeel-sheet .hdr,
  .a4.takmeel-sheet .hdr {
    margin: 0 0 10px 0 !important;
    flex: 0 0 auto !important;
  }
  #a4Sheet.takmeel-sheet .takmeel-fill-tbl,
  #a4Sheet.takmeel-sheet .takmeel-main,
  .a4.takmeel-sheet .takmeel-fill-tbl,
  .a4.takmeel-sheet .takmeel-main {
    margin-top: 0 !important;
    flex: 1 1 auto !important;
  }
  #a4Sheet.no-photos .a4-row-mid,
  #a4Sheet.no-photos .legal-wrap-cell,
  .a4-sheet.a4-paper.no-photos .a4-row-mid,
  .a4-sheet.a4-paper.no-photos .legal-wrap-cell {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
  }
  #a4Sheet .sig-footer,
  .a4-sheet.a4-paper .sig-footer {
    display: flex !important;
    flex-direction: column !important;
    gap: 10px !important;
  }
  #a4Sheet.has-photos .a4-row-bot,
  #a4Sheet.has-photos .sig-footer,
  #a4Sheet.has-photos .sig-bottom-cell,
  .a4-sheet.a4-paper.has-photos .a4-row-bot,
  .a4-sheet.a4-paper.has-photos .sig-footer,
  .a4-sheet.a4-paper.has-photos .sig-bottom-cell {
    margin-top: auto !important;
    padding-top: 10px !important;
  }
  #a4Sheet.has-photos table.sig-tbl td,
  #a4Sheet.has-photos .sig-cell,
  .a4-sheet.a4-paper.has-photos table.sig-tbl td,
  .a4-sheet.a4-paper.has-photos .sig-cell {
    min-height: 95px !important;
  }
  #a4Sheet.has-photos img.att-img,
  #a4Sheet.has-photos .report-attachments img,
  .a4-sheet.a4-paper.has-photos img.att-img {
    height: 118px !important;
    max-height: 118px !important;
    width: 150px !important;
    object-fit: cover !important;
    border-radius: 6px !important;
  }
  /* بدون صور: flex-start + تمدد صندوق النص — بلا space-between يكسر جداول التكميل */
  #a4Sheet.no-photos,
  .a4-sheet.a4-paper.no-photos,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)):not(:has(.report-attachments img)),
  .a4-sheet.a4-paper:not(.has-photos):not(:has(img.att-img)):not(:has(.report-attachments img)) {
    min-height: 281mm !important;
    max-height: 281mm !important;
    height: auto !important;
    justify-content: flex-start !important;
  }
  #a4Sheet.no-photos .a4-row-bot,
  #a4Sheet.no-photos .sig-footer,
  #a4Sheet.no-photos .sig-bottom-cell,
  .a4-sheet.a4-paper.no-photos .a4-row-bot,
  .a4-sheet.a4-paper.no-photos .sig-footer,
  .a4-sheet.a4-paper.no-photos .sig-bottom-cell,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .a4-row-bot,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-footer,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-bottom-cell {
    margin-top: auto !important;
    padding-top: 8px !important;
  }
  #a4Sheet.no-photos table.data-tbl th,
  #a4Sheet.no-photos table.data-tbl td,
  .a4-sheet.a4-paper.no-photos table.data-tbl th,
  .a4-sheet.a4-paper.no-photos table.data-tbl td,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.data-tbl th,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.data-tbl td {
    padding: 13px 12px !important;
    font-size: 13.5px !important;
    line-height: 1.55 !important;
  }
  #a4Sheet.no-photos .legal-box,
  .a4-sheet.a4-paper.no-photos .legal-box,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .legal-box {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    margin-top: 12px !important;
    margin-bottom: 12px !important;
    padding: 20px 22px !important;
    box-sizing: border-box !important;
  }
  #a4Sheet.no-photos .legal-box .legal-body,
  #a4Sheet.no-photos .legal-box .legal-title,
  #a4Sheet.no-photos .legal-box .legal-letter-body,
  .a4-sheet.a4-paper.no-photos .legal-box .legal-body,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .legal-box .legal-body {
    font-size: 14px !important;
    line-height: 2.05 !important;
  }
  #a4Sheet.no-photos table.sig-tbl td,
  #a4Sheet.no-photos .sig-cell,
  .a4-sheet.a4-paper.no-photos table.sig-tbl td,
  .a4-sheet.a4-paper.no-photos .sig-cell,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.sig-tbl td,
  #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-cell {
    height: 135px !important;
    min-height: 135px !important;
  }
  #a4Sheet table.data-tbl td.lbl,
  #a4Sheet table.data-tbl th,
  .a4-sheet.a4-paper table.data-tbl td.lbl,
  .a4-sheet.a4-paper table.data-tbl th {
    background: #F0FDF4 !important;
    color: #064E3B !important;
    font-weight: 800 !important;
    border: 1px solid #065F46 !important;
  }
  #a4Sheet table.data-tbl td,
  #a4Sheet table.data-tbl th,
  .a4-sheet.a4-paper table.data-tbl td,
  .a4-sheet.a4-paper table.data-tbl th {
    border: 1px solid #065F46 !important;
  }
  /* التذييل/التواقيع فقط — لا تطبّق على الجداول الإحصائية */
  .a4-footer-zone,
  .a4-outer-sheet .a4-footer-zone,
  .a4 .sig-footer,
  .a4 .foot,
  .a4 .waqoat-foot,
  .a4 .footer-meta {
    margin-top: auto !important;
  }
  .a4 table,
  .a4 .takmeel-fill-tbl,
  .a4 .takmeel-main {
    margin-top: 0 !important;
  }
  button, .no-print, .print-btn, .print-toolbar, .print-actions, [onclick*="print"] {
    display: none !important;
  }
  table td, table th, .a4-sheet td, .a4-sheet th,
  .a4 td, .a4 th, .a4-outer-sheet td, .a4-outer-sheet th {
    white-space: normal !important;
    word-break: normal !important;
    overflow-wrap: break-word !important;
    overflow: visible !important;
  }
  .hdr-left, .hdr-left p, .hdr-left p.hdr-nowrap,
  .top-header .hdr-left, .top-header .hdr-left * {
    overflow: visible !important;
    white-space: normal !important;
    padding-left: 2px !important;
    word-break: normal !important;
    overflow-wrap: break-word !important;
  }
  .hdr-left span, .hdr-left > div:first-child span,
  .case-num-line, .case-num-line *,
  .hdr-left [class*="ref"], .doc-ref, .ref-no {
    white-space: nowrap !important;
  }
</style>
<div id="khafar-eof-marker" style="margin:0;padding:2px 0 0 0;font-family:Arial,Helvetica,sans-serif;font-size:4pt;line-height:1;color:#FEFEFE;direction:ltr;">KHAFAREND</div>
"""
    if re.search(r'</body\s*>', h, flags=re.IGNORECASE):
        h = re.sub(r'</body\s*>', lambda _: css_and_marker + "\n</body>", h, count=1, flags=re.IGNORECASE)
    elif re.search(r'</html\s*>', h, flags=re.IGNORECASE):
        h = re.sub(r'</html\s*>', lambda _: css_and_marker + "\n</html>", h, count=1, flags=re.IGNORECASE)
    else:
        h = h + "\n" + css_and_marker
    return h


def _mat_mul(m1, m2):
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return [
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    ]


def _pt(x, y, m):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def _detect_page_used_height(page, reader) -> float:
    src_h = float(page.mediabox.height)
    min_y = src_h
    marker_ys = []

    def _vis(text, cm, tm, fd, fs):
        nonlocal min_y
        if not text or not text.strip():
            return
        try:
            py = float(cm[1]) * float(tm[4]) + float(cm[3]) * float(tm[5]) + float(cm[5])
            if 2.0 < py < src_h - 4.0:
                if "KHAFAREND" in text.replace(" ", ""):
                    marker_ys.append(py)
                elif py < min_y:
                    min_y = py
        except Exception:
            pass

    try:
        page.extract_text(visitor_text=_vis)
    except Exception:
        pass

    def _scan_stream(obj, resources, base_ctm, depth=0):
        nonlocal min_y
        if depth > 6:
            return
        try:
            contents = obj.get_contents() if hasattr(obj, "get_contents") else obj
            if contents is None:
                return
            cs = ContentStream(contents, reader)
        except Exception:
            return

        ctm = base_ctm[:]
        stack = []
        pending_ys = []

        for operands, op in cs.operations:
            if op == b"q":
                stack.append(ctm[:])
            elif op == b"Q":
                if stack:
                    ctm = stack.pop()
            elif op == b"cm" and len(operands) == 6:
                ctm = _mat_mul([float(v) for v in operands], ctm)
            elif op in (b"m", b"l") and len(operands) == 2:
                _, py = _pt(float(operands[0]), float(operands[1]), ctm)
                pending_ys.append(py)
            elif op == b"c" and len(operands) == 6:
                _, py = _pt(float(operands[4]), float(operands[5]), ctm)
                pending_ys.append(py)
            elif op == b"re" and len(operands) == 4:
                rx, ry, rw, rh = [float(v) for v in operands]
                _, py1 = _pt(rx, ry, ctm)
                _, py2 = _pt(rx + rw, ry + rh, ctm)
                if abs(py2 - py1) < src_h * 0.88:
                    pending_ys.extend([py1, py2])
            elif op == b"n":
                pending_ys.clear()
            elif op in (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                if pending_ys:
                    if (max(pending_ys) - min(pending_ys)) < src_h * 0.88:
                        for py in pending_ys:
                            if 2.0 < py < src_h - 4.0 and py < min_y:
                                min_y = py
                    pending_ys.clear()
            elif op == b"Do" and operands:
                xname = operands[0]
                xobj = None
                try:
                    xobjs = resources.get("/XObject") if resources else None
                    if xobjs:
                        xobjs = xobjs.get_object()
                        if xname in xobjs:
                            xobj = xobjs[xname].get_object()
                except Exception:
                    xobj = None
                if xobj is not None and xobj.get("/Subtype") == "/Form":
                    fmat = [float(v) for v in xobj.get("/Matrix", [1, 0, 0, 1, 0, 0])]
                    fres = xobj.get("/Resources")
                    if fres:
                        fres = fres.get_object()
                    _scan_stream(xobj, fres or resources, _mat_mul(fmat, ctm), depth + 1)
                else:
                    _, py0 = _pt(0.0, 0.0, ctm)
                    _, py1 = _pt(1.0, 1.0, ctm)
                    if abs(py1 - py0) < src_h * 0.88:
                        for py in (py0, py1):
                            if 2.0 < py < src_h - 4.0 and py < min_y:
                                min_y = py

    res = page.get("/Resources")
    if res:
        res = res.get_object()
    _scan_stream(page, res, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0])

    candidates = []
    if marker_ys:
        candidates.append(src_h - min(marker_ys) + 4.0)
    if min_y < src_h - 5.0:
        candidates.append(src_h - min_y + 16.0)
    if not candidates:
        return min(src_h, _H_A4)
    return max(80.0, min(src_h, max(candidates)))


def _enforce_single_a4_pdf(raw_pdf_bytes: bytes, single_page: bool = True) -> bytes:
    if not single_page or not raw_pdf_bytes:
        return raw_pdf_bytes
    reader = PdfReader(io.BytesIO(raw_pdf_bytes))
    if not reader.pages:
        return raw_pdf_bytes

    writer = PdfWriter()
    out_page = writer.add_blank_page(width=_W_A4, height=_H_A4)
    bottom_pad = 18.0

    if len(reader.pages) == 1:
        src = reader.pages[0]
        src_w = float(src.mediabox.width)
        src_h = float(src.mediabox.height)
        used_h = _detect_page_used_height(src, reader)

        if used_h <= _H_A4 - bottom_pad:
            scale = min(1.0, _W_A4 / src_w)
            tx = (_W_A4 - src_w * scale) / 2.0
            ty = _H_A4 - (src_h * scale)
        else:
            avail_h = _H_A4 - bottom_pad
            scale = min(avail_h / used_h, _W_A4 / src_w)
            tx = (_W_A4 - src_w * scale) / 2.0
            ty = _H_A4 - (src_h * scale)

        out_page.merge_transformed_page(
            src,
            Transformation().scale(sx=scale, sy=scale).translate(tx=tx, ty=ty),
            over=True,
        )
    else:
        slices = []
        for idx, p in enumerate(reader.pages):
            pw = float(p.mediabox.width)
            ph = float(p.mediabox.height)
            uh = _detect_page_used_height(p, reader) if idx == len(reader.pages) - 1 else ph
            if uh > 40.0:
                slices.append((p, pw, ph, uh))
        total_h = sum(s[3] for s in slices)
        max_w = max(s[1] for s in slices)
        scale = min((_H_A4 - bottom_pad) / total_h, _W_A4 / max_w)
        cursor_top = _H_A4
        for p, pw, ph, uh in slices:
            tx = (_W_A4 - pw * scale) / 2.0
            ty = cursor_top - (ph * scale)
            out_page.merge_transformed_page(
                p,
                Transformation().scale(sx=scale, sy=scale).translate(tx=tx, ty=ty),
                over=True,
            )
            cursor_top -= uh * scale

    out_page.mediabox.lower_left = (0, 0)
    out_page.mediabox.upper_right = (_W_A4, _H_A4)
    out_page.cropbox.lower_left = (0, 0)
    out_page.cropbox.upper_right = (_W_A4, _H_A4)

    out_buf = io.BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()


def html_to_pdf_bytes(html_content: str, *, single_page: bool | None = None) -> bytes | None:
    browser = find_pdf_browser()
    if browser is None or not str(html_content or "").strip():
        return None
    is_single = True if single_page is None else bool(single_page)
    prepared = _prepare_tall_html(html_content, single_page=is_single)
    raw = _run_browser(browser, prepared)
    if not raw:
        return None
    return _enforce_single_a4_pdf(raw, single_page=is_single)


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
  html, body {
    margin: 0;
    padding: 0;
    background: transparent;
    height: 46px;
    overflow: hidden;
    font-family: Tajawal, Cairo, Arial, sans-serif;
  }
  button {
    display: block;
    width: 100%;
    height: 46px;
    min-height: 46px;
    max-height: 46px;
    margin: 0;
    padding: 0 12px;
    box-sizing: border-box;
    border-radius: 12px;
    border: 2px solid #FACC15;
    cursor: pointer;
    font-family: inherit;
    font-size: 14px;
    font-weight: 900;
    line-height: 1.2;
    color: #fff;
    background: linear-gradient(135deg, #059669 0%, #0E7A5B 100%);
    touch-action: manipulation;
    white-space: nowrap;
    overflow: hidden;
  }
</style></head><body>
<button type="button" id="khPdfShare">🖨 طباعة / مشاركة PDF رسمي (A4)</button>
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
    components.html(doc, height=46, scrolling=False)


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
    """شريط PDF الرسمي. عند تعذر التوليد تبقى الحالة صامتة دون طباعة المتصفح."""
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    if find_pdf_browser() is None:
        return
    try:
        pdf_bytes = get_or_build_pdf(html_content, single_page=single_page)
    except Exception:
        pdf_bytes = None
    if not pdf_bytes:
        return
    st.markdown(
        f"""<style>
div[class*="st-key-{key_prefix}_pdf_dl"] {{
  margin: 0 !important;
  padding: 0 !important;
}}
div[class*="st-key-{key_prefix}_pdf_dl"] button {{
  height: 46px !important;
  min-height: 46px !important;
  max-height: 46px !important;
  margin: 0 !important;
  padding: 0 12px !important;
  border-radius: 12px !important;
  border: 2px solid #FACC15 !important;
  background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
  color: #ffffff !important;
  font-weight: 900 !important;
  font-size: 14px !important;
  line-height: 1.2 !important;
  white-space: nowrap !important;
  box-sizing: border-box !important;
}}
div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-{key_prefix}_pdf_dl"]) {{
  align-items: center !important;
  gap: 10px !important;
}}
</style>""",
        unsafe_allow_html=True,
    )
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
