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

_CACHE_KEY = "_khafar_pdf_cache_v15"
_CACHE_PREFIX = "khafar_pdf_v15:"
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
_MARGIN_PT = 9.5  # 5.0mm هامش متطابق يمين ويسار وأعلى وأسفل


def _prepare_tall_html(html_content, single_page=True, *_extra, **_kw):
    import base64 as _b64
    import html as _html_mod
    import inspect as _insp
    import re

    h = str(html_content or "")
    if not h.strip():
        return h

    if "<iframe" in h.lower() and "<table" not in re.sub(r"<iframe\b[^>]*>.*?</iframe>", "", h, flags=re.I | re.S):
        m_sd = re.search(r'\bsrcdoc\s*=\s*(?:"([^"]*)"|\x27([^\x27]*)\x27)', h, flags=re.I | re.S)
        if m_sd:
            inner_doc = _html_mod.unescape(m_sd.group(1) if m_sd.group(1) is not None else m_sd.group(2))
            if inner_doc.strip():
                h = inner_doc
        else:
            m_b64 = re.search(r'src\s*=\s*["\x27]data:text/html;base64,([^"\x27]+)["\x27]', h, flags=re.I)
            if m_b64:
                try:
                    h = _b64.b64decode(m_b64.group(1)).decode("utf-8", errors="ignore")
                except Exception:
                    pass

    from_takmeel_caller = False
    try:
        for _fr in _insp.stack()[1:10]:
            if "takmeel" in str(_fr.filename or "").lower():
                from_takmeel_caller = True
                break
    except Exception:
        pass

    h_low = h.lower()
    is_takmeel_doc = (
        from_takmeel_caller
        or ("<!--khafar_takmeel-->" in h_low)
        or ("takmeel" in h_low)
        or ("tk-sheet" in h_low)
        or ("\u0627\u0644\u0648\u0642\u0648\u0639\u0627\u062a \u0627\u0644\u064a\u0648\u0645\u064a\u0629" in h)
        or ("\u062a\u0643\u0645\u064a\u0644" in h and "a4-row-mid" not in h_low)
    )
    is_official_field_form = (
        (not is_takmeel_doc)
        and bool(re.search(r'id\s*=\s*["\x27]a4Sheet["\x27]', h, flags=re.I))
        and bool(re.search(r'\ba4-row\b', h, flags=re.I))
    )

    if not is_official_field_form:
        # =====================================================================
        # BALANCED A4 TAKMEEL ENGINE (Symmetric 4-Side Margins + Full Width)
        # =====================================================================
        h = re.sub(r'\bwindow\.print\s*\([^)]*\)', 'void(0)', h, flags=re.I)
        h = re.sub(r'\bwindow\._khafarPortalPrint\s*\([^)]*\)', 'void(0)', h, flags=re.I)
        h = re.sub(
            r'\bonclick\s*=\s*(?:"[^"]*(?:print|_khafarPortalPrint)[^"]*"|\x27[^\x27]*(?:print|_khafarPortalPrint)[^\x27]*\x27)',
            '',
            h,
            flags=re.I,
        )
        h = re.sub(
            r"<img\b[^>]*\bsrc=[\x22\x27](?:\s*|None|null|undefined|data:image/[^;\x22\x27]+;base64,\s*)[\x22\x27][^>]*>",
            "",
            h,
            flags=re.I,
        )

        # Disable @media print traps so Chromium renders exact visible screen tables
        h = re.sub(r"@page\s*\{[^}]*\}", "", h, flags=re.I | re.S)
        h = re.sub(r"@media\s+print\b", "@media speech and (max-width: 1px)", h, flags=re.I)
        h = re.sub(r'\bmedia\s*=\s*["\x27]print["\x27]', 'media="speech"', h, flags=re.I)

        # أسقط سكربتات المعاينة (studio_js) واحتفظ فقط بـ kh-box-js إن وُجد
        def _keep_pdf_safe_script(m):
            full_tag = m.group(0)
            head = full_tag.split(">", 1)[0]
            if re.search(r'\bid\s*=\s*["\x27]kh-box-js["\x27]', head, flags=re.I):
                return full_tag
            return ""

        h = re.sub(r"<script\b[^>]*>.*?</script\s*>", _keep_pdf_safe_script, h, flags=re.I | re.S)

        guard_tag = (
            '<meta charset="utf-8"><!--KHAFAR_TAKMEEL-->'
            '<script id="kh-tk-head-guard">'
            'window.print=function(){};window.alert=function(){};window.confirm=function(){return true;};'
            'window.ResizeObserver=function(){return{observe:function(){},unobserve:function(){},disconnect:function(){}};};'
            '</script>'
        )
        if not re.search(r"<html\b", h, flags=re.I):
            if re.search(r"<body\b", h, flags=re.I):
                h = '<!DOCTYPE html><html lang="ar" dir="ltr"><head>' + guard_tag + '</head>' + h + '</html>'
            else:
                h = '<!DOCTYPE html><html lang="ar" dir="ltr"><head>' + guard_tag + '</head><body dir="rtl">' + h + '</body></html>'
        else:
            def _fix_tk_html(m):
                t = m.group(0)
                if re.search(r'\bdir\s*=\s*["\x27][^"\x27]*["\x27]', t, flags=re.I):
                    return re.sub(r'\bdir\s*=\s*["\x27][^"\x27]*["\x27]', 'dir="ltr"', t, flags=re.I)
                return t[:-1] + ' dir="ltr">'
            h = re.sub(r"<html\b[^>]*>", _fix_tk_html, h, count=1, flags=re.I)
            if re.search(r"<head\b[^>]*>", h, flags=re.I):
                h = re.sub(r"<head\b[^>]*>", lambda m: m.group(0) + guard_tag, h, count=1, flags=re.I)
            else:
                h = re.sub(r"<html\b[^>]*>", lambda m: m.group(0) + "<head>" + guard_tag + "</head>", h, count=1, flags=re.I)
            if not re.search(r"<body\b", h, flags=re.I):
                h = re.sub(r"</head\s*>", '</head><body dir="rtl">', h, count=1, flags=re.I)
                if re.search(r"</html\s*>", h, flags=re.I):
                    h = re.sub(r"</html\s*>", "</body></html>", h, count=1, flags=re.I)
                else:
                    h = h + "</body>"

        if not single_page:
            return h

        injected_tk = r"""
<style id="khafar-takmeel-a4-master">
  @page { margin: 0mm; }
  *, *::before, *::after {
    box-sizing: border-box !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  :root, html, html[dir], html[lang] {
    margin: 0 !important;
    padding: 0 !important;
    background: #FFFFFF !important;
    direction: ltr !important;
    overflow: visible !important;
    height: auto !important;
    min-height: 0 !important;
    max-height: none !important;
  }
  html body {
    margin: 0 !important;
    padding: 15px 16px !important;
    background: #FFFFFF !important;
    direction: rtl !important;
    display: block !important;
    position: static !important;
    float: none !important;
    transform: none !important;
    zoom: 1 !important;
    overflow-x: hidden !important;
    overflow-y: visible !important;
    height: auto !important;
    min-height: 0 !important;
    max-height: none !important;
    visibility: visible !important;
    opacity: 1 !important;
    font-family: 'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Amiri', 'Arial', sans-serif;
  }
  img {
    object-fit: contain !important;
  }
  button, input[type="button"], input[type="submit"], .print-btn {
    display: none !important;
  }
  .kh-studio-bar, #zoomBar {
    display: none !important;
  }
  .kh-studio,
  #kh-preview-viewport,
  .kh-preview-viewport,
  .a4-preview-viewport,
  #kh-preview-sizer,
  .kh-preview-sizer,
  #kh-preview-paper,
  .kh-preview-paper {
    display: block !important;
    position: static !important;
    left: auto !important;
    top: auto !important;
    right: auto !important;
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    height: auto !important;
    min-height: 0 !important;
    max-height: none !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    outline: none !important;
    border-radius: 0 !important;
    background: #FFFFFF !important;
    box-shadow: none !important;
    transform: none !important;
    overflow: visible !important;
  }
</style>
<script id="khafar-takmeel-a4-fit">
(function() {
  function isHorizontalFlexOrGridChild(el) {
    var p = el ? el.parentElement : null;
    if (!p) return false;
    var pcs = window.getComputedStyle(p);
    var d = (pcs.display || '').toLowerCase();
    if (d.indexOf('grid') !== -1) {
      var visSibsG = 0;
      for (var i = 0; i < p.children.length; i++) {
        if (window.getComputedStyle(p.children[i]).display !== 'none') visSibsG++;
      }
      return visSibsG > 1;
    }
    if (d.indexOf('flex') !== -1 && (pcs.flexDirection || '').toLowerCase().indexOf('column') === -1) {
      var visSibsF = 0;
      for (var j = 0; j < p.children.length; j++) {
        if (window.getComputedStyle(p.children[j]).display !== 'none') visSibsF++;
      }
      return visSibsF > 1;
    }
    return false;
  }

  function isPreviewChrome(el) {
    if (!el) return false;
    var id = String(el.id || '').toLowerCase();
    var cls = String(el.className || '').toLowerCase();
    if (id.indexOf('kh-studio') !== -1 || id.indexOf('kh-preview-') !== -1) return true;
    if (cls.indexOf('kh-studio') !== -1 || cls.indexOf('kh-preview-') !== -1) return true;
    if (cls.indexOf('a4-preview-viewport') !== -1) return true;
    return false;
  }

  function hasVisibleBorder(el) {
    if (isPreviewChrome(el)) return false;
    var cs = window.getComputedStyle(el);
    var bt = parseFloat(cs.borderTopWidth) || 0;
    var bl = parseFloat(cs.borderLeftWidth) || 0;
    var br = parseFloat(cs.borderRightWidth) || 0;
    var bb = parseFloat(cs.borderBottomWidth) || 0;
    return (bt >= 0.8 && bl >= 0.8 && br >= 0.8) || (bt >= 1.5 && bb >= 1.5);
  }

  function fitTakmeelBalanced() {
    var docEl = document.documentElement;
    var b = document.body;
    if (!docEl || !b) return;

    docEl.setAttribute('dir', 'ltr');
    docEl.style.setProperty('direction', 'ltr', 'important');
    b.setAttribute('dir', 'rtl');
    b.style.setProperty('direction', 'rtl', 'important');
    b.style.setProperty('transform', 'none', 'important');

    // 1. Hide pure button toolbars, never hide containers wrapping tables
    var candHide = b.querySelectorAll('.no-print, .toolbar, .print-toolbar, .print-actions');
    for (var hIdx = 0; hIdx < candHide.length; hIdx++) {
      var hel = candHide[hIdx];
      var hasReportInside = hel.querySelector('table, #a4Sheet, .a4-sheet, .takmeel-sheet, .takmeel-page, .tk-sheet');
      var txtLen = ((hel.innerText || hel.textContent || '').trim()).length;
      if (!hasReportInside && txtLen < 220) {
        hel.style.setProperty('display', 'none', 'important');
      } else {
        hel.classList.remove('no-print');
        hel.style.setProperty('display', 'block', 'important');
        hel.style.setProperty('visibility', 'visible', 'important');
        hel.style.setProperty('opacity', '1', 'important');
      }
    }

    // 2. Walk UP from EVERY <table> to <body> at ALL DOM depths and unlock width/max-width!
    var allTables = b.querySelectorAll('table');
    for (var tIdx = 0; tIdx < allTables.length; tIdx++) {
      var tbl = allTables[tIdx];
      var inTableCell = false;
      var anc = tbl.parentElement;
      while (anc && anc !== b) {
        var atg = (anc.tagName || '').toUpperCase();
        if (atg === 'TD' || atg === 'TH') { inTableCell = true; break; }
        anc = anc.parentElement;
      }
      if (!inTableCell && !isHorizontalFlexOrGridChild(tbl)) {
        tbl.style.setProperty('width', '100%', 'important');
        tbl.style.setProperty('max-width', '100%', 'important');
        tbl.style.setProperty('margin-left', 'auto', 'important');
        tbl.style.setProperty('margin-right', 'auto', 'important');
      }

      var cur = tbl.parentElement;
      while (cur && cur !== b && cur !== docEl) {
        var ctag = (cur.tagName || '').toUpperCase();
        var ccs = window.getComputedStyle(cur);
        if (ccs.display === 'none') {
          var disp = (ctag === 'TABLE') ? 'table' : (ctag === 'TR' ? 'table-row' : ((ctag === 'TD' || ctag === 'TH') ? 'table-cell' : 'block'));
          cur.style.setProperty('display', disp, 'important');
        }
        cur.style.setProperty('visibility', 'visible', 'important');
        cur.style.setProperty('opacity', '1', 'important');
        cur.style.setProperty('transform', 'none', 'important');
        cur.style.setProperty('zoom', '1', 'important');

        if (ctag !== 'TABLE' && ctag !== 'TBODY' && ctag !== 'THEAD' && ctag !== 'TFOOT' && ctag !== 'TR' && ctag !== 'TD' && ctag !== 'TH') {
          cur.style.setProperty('max-height', 'none', 'important');
          cur.style.setProperty('height', 'auto', 'important');
          cur.style.setProperty('min-height', '0', 'important');
          cur.style.setProperty('overflow', 'visible', 'important');
          cur.style.setProperty('box-shadow', 'none', 'important');
          if (!isHorizontalFlexOrGridChild(cur)) {
            cur.style.setProperty('width', '100%', 'important');
            cur.style.setProperty('max-width', '100%', 'important');
            cur.style.setProperty('min-width', '0', 'important');
            cur.style.setProperty('margin-left', 'auto', 'important');
            cur.style.setProperty('margin-right', 'auto', 'important');
          }
        }
        cur = cur.parentElement;
      }
    }

    // 3. Also unlock any fixed-width (210mm / 794px / max-width) block containers at ANY depth in body
    b.style.setProperty('width', '1100px', 'important');
    var allBlocks = b.querySelectorAll('div, section, main, article, header, footer');
    for (var bIdx = 0; bIdx < allBlocks.length; bIdx++) {
      var blk = allBlocks[bIdx];
      var bcs = window.getComputedStyle(blk);
      if (bcs.display === 'none' || isHorizontalFlexOrGridChild(blk)) continue;
      var inCell = false;
      var pChk = blk.parentElement;
      while (pChk && pChk !== b) {
        var ptg = (pChk.tagName || '').toUpperCase();
        if (ptg === 'TD' || ptg === 'TH') { inCell = true; break; }
        pChk = pChk.parentElement;
      }
      if (inCell) continue;

      var mw = parseFloat(bcs.maxWidth);
      var pw = blk.parentElement ? blk.parentElement.clientWidth : 0;
      var bw = blk.getBoundingClientRect().width;
      var inlineStyle = (blk.getAttribute('style') || '').toLowerCase();
      var hasFixedUnit = /(?:width|max-width)\s*:\s*[0-9.]+\s*(?:mm|cm|in|pt|px)/.test(inlineStyle);

      if ((!isNaN(mw) && mw >= 420) || (hasFixedUnit && bw >= 420) || (pw >= 750 && bw >= 480 && bw < pw - 24)) {
        blk.style.setProperty('width', '100%', 'important');
        blk.style.setProperty('max-width', '100%', 'important');
        blk.style.setProperty('margin-left', 'auto', 'important');
        blk.style.setProperty('margin-right', 'auto', 'important');
      }
    }

    // 4. Strip padding & grey backdrop from outer borderless preview wrappers ABOVE the actual bordered report frame
    var rootWalker = b;
    for (var depth = 0; depth < 5; depth++) {
      var visKids = [];
      for (var c = 0; c < rootWalker.children.length; c++) {
        var ch = rootWalker.children[c];
        var tg = (ch.tagName || '').toUpperCase();
        if (tg === 'STYLE' || tg === 'SCRIPT' || tg === 'LINK') continue;
        if (window.getComputedStyle(ch).display === 'none') continue;
        visKids.push(ch);
      }
      if (visKids.length !== 1) break;
      var single = visKids[0];
      if ((single.tagName || '').toUpperCase() === 'TABLE' || hasVisibleBorder(single)) {
        // Reached the actual bordered green report frame! Ensure it fills 100% cleanly without outer margins
        single.style.setProperty('width', '100%', 'important');
        single.style.setProperty('max-width', '100%', 'important');
        single.style.setProperty('margin', '0 auto', 'important');
        single.style.setProperty('box-shadow', 'none', 'important');
        break;
      }
      // Borderless outer wrapper: strip its preview padding/margins/grey background
      single.style.setProperty('width', '100%', 'important');
      single.style.setProperty('max-width', '100%', 'important');
      single.style.setProperty('padding', '0', 'important');
      single.style.setProperty('margin', '0', 'important');
      single.style.setProperty('background', '#FFFFFF', 'important');
      single.style.setProperty('box-shadow', 'none', 'important');
      rootWalker = single;
    }

    // 5. Measure exact visual bounding box (left, right, top, bottom) at any candidate width
    var PAD_X = 16; // ~4.2mm symmetric left & right
    var PAD_Y = 15; // ~4.0mm symmetric top & bottom
    var RATIO = 210.0 / 297.0;

    function measureVisualBounds(wPx, padTopPx, padBotPx) {
      var pt = (typeof padTopPx === 'number') ? padTopPx : PAD_Y;
      var pb = (typeof padBotPx === 'number') ? padBotPx : PAD_Y;
      docEl.style.setProperty('width', wPx + 'px', 'important');
      b.style.setProperty('width', wPx + 'px', 'important');
      b.style.setProperty('padding', pt + 'px ' + PAD_X + 'px ' + pb + 'px ' + PAD_X + 'px', 'important');
      b.style.setProperty('transform', 'none', 'important');

      var docRect = docEl.getBoundingClientRect();
      var minL = wPx, maxR = 0, minT = 999999, maxB = 0;
      var els = b.querySelectorAll('table, div, header, footer, section, h1, h2, h3, h4, p');
      for (var i = 0; i < els.length; i++) {
        var el = els[i];
        var cs = window.getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
        var r = el.getBoundingClientRect();
        if (r.width < 4 || r.height < 4) continue;
        var isTbl = (el.tagName || '').toUpperCase() === 'TABLE';
        var hasBdr = hasVisibleBorder(el);
        if (!isTbl && !hasBdr && el.children.length > 3) continue;
        var l = r.left - docRect.left;
        var rt = r.right - docRect.left;
        var tp = r.top - docRect.top;
        var bt = r.bottom - docRect.top;
        if (l >= -5 && rt <= wPx + 50) {
          if (l < minL) minL = l;
          if (rt > maxR) maxR = rt;
        }
        if (tp < minT) minT = tp;
        if (bt > maxB) maxB = bt;
      }
      if (maxR <= minL) { minL = PAD_X; maxR = wPx - PAD_X; }
      if (maxB <= minT || minT > 100000) { minT = pt; maxB = Math.max(b.scrollHeight, b.offsetHeight) - pb; }
      var contentH = Math.ceil(maxB - minT);
      var reqH = contentH + PAD_Y * 2;
      return { minL: minL, maxR: maxR, minT: minT, maxB: maxB, contentH: contentH, reqH: reqH };
    }

    // 6. Binary-search exact width where expanded full-width tables match A4 aspect ratio (1/1 single page)
    var baseW = 794;
    var maxW = 1680;
    var b0 = measureVisualBounds(baseW);
    var chosenW = baseW;
    if (b0.reqH > Math.round(baseW / RATIO)) {
      var lo = baseW, hi = maxW;
      for (var step = 0; step < 10; step++) {
        var mid = Math.round((lo + hi) / 2);
        var bm = measureVisualBounds(mid);
        if (bm.reqH > Math.round(mid / RATIO)) {
          lo = mid;
        } else {
          hi = mid;
        }
      }
      chosenW = hi;
    }

    var bf = measureVisualBounds(chosenW);
    var pageH_px = Math.max(Math.ceil(chosenW / RATIO), bf.reqH);
    var pageW_px = Math.ceil(pageH_px * RATIO);
    bf = measureVisualBounds(pageW_px);
    if (bf.reqH > pageH_px) {
      pageH_px = bf.reqH;
      pageW_px = Math.ceil(pageH_px * RATIO);
      bf = measureVisualBounds(pageW_px);
    }

    // 7. Vertically balance top & bottom padding when report fills the page (>=72% of A4 height)
    if (bf.contentH >= pageH_px * 0.72 && pageH_px > bf.contentH + PAD_Y * 2) {
      var balancedTop = Math.max(PAD_Y, Math.floor((pageH_px - bf.contentH) / 2));
      var balancedBot = Math.max(PAD_Y, pageH_px - bf.contentH - balancedTop);
      bf = measureVisualBounds(pageW_px, balancedTop, balancedBot);
    }

    // 8. Pixel-exact horizontal centering guard (zero difference between left and right margins!)
    var leftMarginPx = bf.minL;
    var rightMarginPx = pageW_px - bf.maxR;
    var diffX = rightMarginPx - leftMarginPx;
    if (Math.abs(diffX) > 1.0) {
      var shiftX = (diffX / 2.0).toFixed(2);
      b.style.setProperty('transform', 'translateX(' + shiftX + 'px)', 'important');
    }

    var wMm = (pageW_px * 25.4 / 96.0).toFixed(2);
    var hMm = (pageH_px * 25.4 / 96.0).toFixed(2);
    var dynStyle = document.getElementById('kh-dyn-page-mm');
    if (!dynStyle) {
      dynStyle = document.createElement('style');
      dynStyle.id = 'kh-dyn-page-mm';
      (document.head || docEl).appendChild(dynStyle);
    }
    dynStyle.textContent = '@page { size: ' + wMm + 'mm ' + hMm + 'mm !important; margin: 0mm !important; }';
  }

  fitTakmeelBalanced();
  document.addEventListener('DOMContentLoaded', fitTakmeelBalanced);
  window.addEventListener('load', fitTakmeelBalanced);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(fitTakmeelBalanced);
  }
  setTimeout(fitTakmeelBalanced, 160);
  setTimeout(fitTakmeelBalanced, 520);
})();
</script>
"""
        if re.search(r"</body\s*>", h, flags=re.I):
            return re.sub(r"</body\s*>", lambda _: injected_tk + "\n</body>", h, count=1, flags=re.I)
        return h + "\n" + injected_tk

    # =====================================================================
    # OFFICIAL #a4Sheet FIELD FORMS PATH (Accidents & Sair - Untouched)
    # =====================================================================
    safe_scripts = []

    def _stash_safe_dom_script(m):
        full_tag = m.group(0)
        head = full_tag.split(">", 1)[0].lower()
        if ("kh-med-age-dom-sync" in head or "kh-bail-sig-fix" in head) and ("window.print" not in full_tag) and ("doc_sig_nonce" not in full_tag.lower()):
            tok = f"<!--__KH_SAFE_DOM_SCRIPT_{len(safe_scripts)}__-->"
            safe_scripts.append((tok, full_tag))
            return tok
        return ""

    h = re.sub(r"<script\b[^>]*>.*?</script\s*>", _stash_safe_dom_script, h, flags=re.I | re.S)
    for tok, full_tag in safe_scripts:
        h = h.replace(tok, full_tag)

    h = re.sub(
        r'\bonclick\s*=\s*(?:"[^"]*(?:print|_khafarPortalPrint)[^"]*"|\x27[^\x27]*(?:print|_khafarPortalPrint)[^\x27]*\x27)',
        "",
        h,
        flags=re.I,
    )
    h = re.sub(
        r"<img\b[^>]*\bsrc=[\x22\x27](?:\s*|None|null|undefined|data:image/[^;\x22\x27]+;base64,\s*)[\x22\x27][^>]*>",
        "",
        h,
        flags=re.I,
    )
    if not single_page:
        return h

    h = re.sub(r"@page\s*\{[^}]*\}", "", h, flags=re.I | re.S)
    h = re.sub(r"@media\s+print\b", "@media all", h, flags=re.I)
    h = re.sub(r'\bmedia\s*=\s*["\']print["\']', 'media="all"', h, flags=re.I)
    h = re.sub(
        r"(?:page-break-after|break-after)\s*:\s*(?:always|page)\s*!?(?:important)?",
        "break-after: auto",
        h,
        flags=re.I,
    )

    injected_a4 = r"""
<style id="khafar-tall-a4-canvas">
  @page { size: 520mm 3200mm; margin: 0mm; }
  *, *::before, *::after { max-height: none !important; overflow: visible !important; }
  :root, html, html[dir], html[lang], html.a4-print-desktop {
    margin: 0 !important; padding: 0 !important; width: 520mm !important; max-width: none !important;
    background: #FFFFFF !important; direction: ltr !important; text-align: left !important;
    -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
  }
  html body, html.a4-print-desktop body {
    margin: 0 !important; padding: 0 !important; width: 794px !important;
    max-width: none !important; min-height: 0 !important; height: auto !important;
    background: #FFFFFF !important; direction: rtl !important; display: block !important;
    position: static !important; transform: none !important; zoom: 1 !important;
    box-sizing: border-box !important;
    font-family: 'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Amiri', 'Arial', sans-serif;
  }
  html body #a4PreviewViewport, html body .a4-preview-viewport,
  html body #a4PageFrame, html body .a4-page-frame {
    width: 100% !important; max-width: none !important; height: auto !important;
    min-height: 0 !important; margin: 0 !important; padding: 0 !important;
    box-shadow: none !important; border: none !important; background: #FFFFFF !important;
    transform: none !important; zoom: 1 !important;
  }
  html body #a4Sheet, html body .a4-sheet, html body .a4-paper {
    width: 100% !important; max-width: none !important;
    height: auto !important; margin: 0 !important; padding: 3.2mm 3.5mm !important;
    display: flex !important; flex-direction: column !important; justify-content: space-between !important;
    box-shadow: none !important; transform: none !important; zoom: 1 !important;
    box-sizing: border-box !important; page-break-after: avoid !important; break-after: avoid !important;
  }
  html body #a4Sheet > .a4-row, html body .a4-sheet > .a4-row { display: block !important; width: 100% !important; height: auto !important; }
  html body #a4Sheet > .a4-row-mid, html body .a4-sheet > .a4-row-mid { flex: 1 1 auto !important; display: flex !important; flex-direction: column !important; justify-content: center !important; }
  html body #a4Sheet .a4-cell, html body .a4-sheet .a4-cell { display: block !important; width: 100% !important; }
  button, .no-print, .toolbar, .print-btn, .print-toolbar, .print-actions { display: none !important; }
</style>
<script id="khafar-sync-aspect-expander">
(function() {
  function khafarSafeScaleUnitSig() {
    try {
      function normAr(s) {
        return String(s || '')
          .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
          .replace(/\u0629/g, '\u0647')
          .replace(/[\u0622\u0623\u0625]/g, '\u0627')
          .replace(/\s+/g, ' ')
          .trim();
      }
      var KW_UNIT1 = '\u0648\u062d\u062f\u0647 \u0627\u0644\u062d\u0648\u0627\u062f\u062b';
      var KW_UNIT2 = '\u0645\u062f\u064a\u0631 \u0627\u0644\u062d\u0648\u0627\u062f\u062b';
      var KW_UNIT3 = '\u0631\u0626\u064a\u0633 \u0648\u062d\u062f\u0647 \u0627\u0644\u062d\u0648\u0627\u062f\u062b';
      var KW_BADGE1 = '\u0645\u0635\u0627\u062f\u0642';
      var KW_BADGE2 = '\u0645\u0639\u062a\u0645\u062f';
      var KW_DUTY = '\u0645\u0633\u062a\u0644\u0645 \u0627\u0644\u062e\u0641\u0631';
      var KW_PARTY = '\u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u0637\u0631\u0641';
      var KW_BAIL = '\u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u0643\u0641\u064a\u0644';
      var KW_RECV = '\u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u0645\u0633\u062a\u0644\u0645';

      function isTooBroad(el) {
        if (!el || el === document.body || el === document.documentElement) return true;
        var id = String(el.id || '').toLowerCase();
        if (id === 'a4sheet' || id === 'a4pageframe' || id === 'a4previewviewport') return true;
        var t = normAr(el.textContent);
        if (t.indexOf(KW_DUTY) !== -1 || t.indexOf(KW_PARTY) !== -1 || t.indexOf(KW_BAIL) !== -1 || t.indexOf(KW_RECV) !== -1) {
          return true;
        }
        return false;
      }

      function findVisibleSig(container) {
        if (!container || !container.querySelectorAll) return null;
        var els = container.querySelectorAll('svg, img');
        for (var i = 0; i < els.length; i++) {
          var el = els[i];
          var cs = window.getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
          if (el.tagName.toLowerCase() === 'img') {
            var s = String(el.getAttribute('src') || el.src || '').trim();
            if (!s || s === 'None' || s === 'null' || s === 'undefined' || s.length < 24) continue;
          }
          var r = el.getBoundingClientRect();
          if (r.width >= 6 && r.height >= 6) return el;
        }
        return null;
      }

      var allNodes = document.querySelectorAll('div, span, td, th, strong, b, p');
      var boxes = [];
      for (var i = 0; i < allNodes.length; i++) {
        var nd = allNodes[i];
        if (nd.children && nd.children.length > 2) continue;
        var txt = normAr(nd.textContent);
        if (!txt || txt.length > 140) continue;
        if (
          txt.indexOf(KW_UNIT1) !== -1 ||
          txt.indexOf(KW_UNIT2) !== -1 ||
          txt.indexOf(KW_UNIT3) !== -1 ||
          (txt.indexOf(KW_BADGE1) !== -1 && txt.indexOf(KW_BADGE2) !== -1)
        ) {
          var cur = nd.parentElement;
          while (cur && !isTooBroad(cur)) {
            if (findVisibleSig(cur)) {
              if (boxes.indexOf(cur) === -1) boxes.push(cur);
              break;
            }
            cur = cur.parentElement;
          }
        }
      }

      boxes.forEach(function(box) {
        var sigEl = findVisibleSig(box);
        if (!sigEl) return;
        if (!sigEl.hasAttribute('data-kh-orig-tf')) {
          var initTf = window.getComputedStyle(sigEl).transform;
          sigEl.setAttribute('data-kh-orig-tf', (initTf && initTf !== 'none') ? initTf : '');
        }
        var prevScale = parseFloat(sigEl.getAttribute('data-kh-scale') || '1') || 1;
        var sigRect = sigEl.getBoundingClientRect();
        var boxRect = box.getBoundingClientRect();
        var baseH = sigRect.height / prevScale;
        var baseW = sigRect.width / prevScale;
        if (baseH < 4 || baseW < 4) return;

        var topLimitY = boxRect.top + Math.min(44, boxRect.height * 0.30);
        var textEls = box.querySelectorAll('div, span, p, strong, b, td, th');
        var hasSeparateBadge = false;
        for (var k = 0; k < textEls.length; k++) {
          var te = textEls[k];
          if (te === sigEl || te.contains(sigEl) || sigEl.contains(te)) continue;
          var tt = normAr(te.textContent);
          if (!tt) continue;
          if (tt.indexOf(KW_BADGE1) !== -1 || tt.indexOf(KW_BADGE2) !== -1) {
            hasSeparateBadge = true;
            continue;
          }
          if (te.children && te.children.length > 2) continue;
          if (tt.indexOf('\u0627\u0644\u062a\u0648\u0642\u064a\u0639') !== -1) continue;
          var tr = te.getBoundingClientRect();
          if (tr.height > 4 && tr.bottom <= sigRect.bottom - 6 && tr.bottom > topLimitY) {
            topLimitY = tr.bottom;
          }
        }

        var availH = Math.max(baseH * 1.35, sigRect.bottom - (topLimitY + 4));
        var maxScaleH = availH / baseH;
        var maxScaleW = (boxRect.width * 0.82) / baseW;
        var desiredScale = hasSeparateBadge ? 1.85 : 1.55;
        var finalScale = Math.min(desiredScale, maxScaleH, maxScaleW);
        if (finalScale < 1.30) finalScale = 1.30;

        var origTf = sigEl.getAttribute('data-kh-orig-tf') || '';
        var composedTf = (origTf ? origTf + ' ' : '') + 'scale(' + finalScale.toFixed(2) + ')';
        sigEl.setAttribute('data-kh-scale', finalScale.toFixed(2));
        sigEl.style.setProperty('transform-origin', 'center bottom', 'important');
        sigEl.style.setProperty('transform', composedTf, 'important');

        var p = sigEl.parentElement;
        while (p && p !== box) {
          p.style.setProperty('overflow', 'visible', 'important');
          p = p.parentElement;
        }
        box.style.setProperty('overflow', 'visible', 'important');
      });
    } catch (e) {}
  }

  function khafarFitA4Aspect() {
    var docEl = document.documentElement;
    var b = document.body;
    if (!docEl || !b) return;
    docEl.setAttribute('dir', 'ltr');
    docEl.style.setProperty('direction', 'ltr', 'important');
    docEl.classList.add('a4-print-desktop');

    var sheet = document.querySelector('#a4Sheet, .a4-sheet, .a4-paper');
    if (!sheet) return;

    var cur = sheet;
    while (cur && cur !== b && cur !== docEl) {
      cur.style.setProperty('width', '100%', 'important');
      cur.style.setProperty('max-width', 'none', 'important');
      cur.style.setProperty('min-width', '0', 'important');
      cur.style.setProperty('box-sizing', 'border-box', 'important');
      cur.style.setProperty('transform', 'none', 'important');
      cur.style.setProperty('zoom', '1', 'important');
      if (cur !== sheet) {
        cur.style.setProperty('margin', '0', 'important');
        cur.style.setProperty('padding', '0', 'important');
        cur.style.setProperty('height', 'auto', 'important');
        cur.style.setProperty('min-height', '0', 'important');
        cur.style.setProperty('max-height', 'none', 'important');
        cur.style.setProperty('border', 'none', 'important');
        cur.style.setProperty('box-shadow', 'none', 'important');
      }
      cur = cur.parentElement;
    }

    b.style.setProperty('width', '1200px', 'important');
    b.style.setProperty('max-width', 'none', 'important');
    var innerNodes = sheet.querySelectorAll('div, section, main, article, header, footer, table');
    for (var i = 0; i < innerNodes.length; i++) {
      var nd = innerNodes[i];
      var cs = window.getComputedStyle(nd);
      var mw = parseFloat(cs.maxWidth);
      if (!isNaN(mw) && mw >= 620 && mw <= 950) {
        nd.style.setProperty('max-width', 'none', 'important');
      }
      var pw = nd.parentElement ? nd.parentElement.getBoundingClientRect().width : 0;
      var nw = nd.getBoundingClientRect().width;
      if (pw > 1020 && nw >= 650 && nw <= 860) {
        nd.style.setProperty('width', '100%', 'important');
        nd.style.setProperty('max-width', 'none', 'important');
      }
    }

    var ratio = 203.3 / 290.3;
    function measureAtWidth(wPx) {
      b.style.setProperty('width', wPx + 'px', 'important');
      b.style.setProperty('max-width', 'none', 'important');
      sheet.style.setProperty('width', '100%', 'important');
      sheet.style.setProperty('max-width', 'none', 'important');
      sheet.style.setProperty('height', 'auto', 'important');
      sheet.style.setProperty('min-height', '0px', 'important');
      sheet.style.setProperty('max-height', 'none', 'important');
      sheet.style.setProperty('padding', '3.2mm 3.5mm', 'important');
      return Math.max(sheet.getBoundingClientRect().height, sheet.scrollHeight);
    }

    var baseW = 794;
    var maxW = 1780;
    var hBase = measureAtWidth(baseW);
    var chosenW = baseW;
    if (hBase > (baseW / ratio) + 3) {
      var lo = baseW, hi = maxW;
      for (var step = 0; step < 10; step++) {
        var mid = Math.round((lo + hi) / 2);
        if (measureAtWidth(mid) > (mid / ratio)) { lo = mid; } else { hi = mid; }
      }
      chosenW = hi;
    }

    var finalH = measureAtWidth(chosenW);
    var targetA4H = Math.round(chosenW / ratio);
    sheet.style.setProperty('min-height', Math.max(finalH, targetA4H) + 'px', 'important');
  }

  function runAllFits() {
    khafarFitA4Aspect();
    khafarSafeScaleUnitSig();
  }
  runAllFits();
  document.addEventListener('DOMContentLoaded', runAllFits);
  window.addEventListener('load', runAllFits);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(runAllFits);
  }
  setTimeout(runAllFits, 220);
  setTimeout(runAllFits, 700);
})();
</script>
"""
    if re.search(r"</body\s*>", h, flags=re.I):
        return re.sub(r"</body\s*>", lambda _: injected_a4 + "\n</body>", h, count=1, flags=re.I)
    return h + "\n" + injected_a4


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


def _detect_content_bbox(page, reader):
    from pypdf.generic import ContentStream
    src_w = float(page.mediabox.width)
    src_h = float(page.mediabox.height)
    min_x, max_x = src_w, 0.0
    min_y, max_y = src_h, 0.0

    def _rec(px, py):
        nonlocal min_x, max_x, min_y, max_y
        if 0.5 <= px <= src_w - 0.5 and 1.0 <= py <= src_h - 0.5:
            if px < min_x: min_x = px
            if px > max_x: max_x = px
            if py < min_y: min_y = py
            if py > max_y: max_y = py

    def _vis(text, cm, tm, fd, fs):
        if not text or not text.strip():
            return
        try:
            px = float(cm[0]) * float(tm[4]) + float(cm[2]) * float(tm[5]) + float(cm[4])
            py = float(cm[1]) * float(tm[4]) + float(cm[3]) * float(tm[5]) + float(cm[5])
            _rec(px, py)
        except Exception:
            pass

    try:
        page.extract_text(visitor_text=_vis)
    except Exception:
        pass

    def _scan(obj, resources, base_ctm, depth=0):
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
        pts = []

        for operands, op in cs.operations:
            if op == b"q":
                stack.append(ctm[:])
            elif op == b"Q":
                if stack:
                    ctm = stack.pop()
            elif op == b"cm" and len(operands) == 6:
                ctm = _mat_mul([float(v) for v in operands], ctm)
            elif op in (b"m", b"l") and len(operands) == 2:
                pts.append(_pt(float(operands[0]), float(operands[1]), ctm))
            elif op == b"c" and len(operands) == 6:
                pts.append(_pt(float(operands[4]), float(operands[5]), ctm))
            elif op == b"re" and len(operands) == 4:
                rx, ry, rw, rh = [float(v) for v in operands]
                p1 = _pt(rx, ry, ctm)
                p2 = _pt(rx + rw, ry + rh, ctm)
                p3 = _pt(rx + rw, ry, ctm)
                p4 = _pt(rx, ry + rh, ctm)
                w_span = max(p1[0], p2[0], p3[0], p4[0]) - min(p1[0], p2[0], p3[0], p4[0])
                h_span = max(p1[1], p2[1], p3[1], p4[1]) - min(p1[1], p2[1], p3[1], p4[1])
                if h_span < src_h * 0.85 and w_span < src_w * 0.96:
                    pts.extend([p1, p2, p3, p4])
            elif op == b"n":
                pts.clear()
            elif op in (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                if pts:
                    ys = [p[1] for p in pts]
                    if (max(ys) - min(ys)) < src_h * 0.85:
                        for px, py in pts:
                            _rec(px, py)
                    pts.clear()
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
                    _scan(xobj, fres or resources, _mat_mul(fmat, ctm), depth + 1)
                else:
                    p0 = _pt(0.0, 0.0, ctm)
                    p1 = _pt(1.0, 1.0, ctm)
                    if abs(p1[1] - p0[1]) < src_h * 0.85:
                        _rec(*p0)
                        _rec(*p1)

    res = page.get("/Resources")
    if res:
        res = res.get_object()
    _scan(page, res, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0])

    if min_x >= max_x or min_y >= max_y:
        return (0.0, max(0.0, src_h - _H_A4), min(src_w, _W_A4), src_h)
    return (min_x, min_y, max_x, max_y)


def _enforce_single_a4_pdf(raw_pdf_bytes: bytes, single_page: bool = True) -> bytes:
    import io
    from pypdf import PdfReader, PdfWriter, Transformation
    if not single_page or not raw_pdf_bytes:
        return raw_pdf_bytes
    reader = PdfReader(io.BytesIO(raw_pdf_bytes))
    if not reader.pages:
        return raw_pdf_bytes

    writer = PdfWriter()
    out_page = writer.add_blank_page(width=_W_A4, height=_H_A4)
    target_w = _W_A4 - 2.0 * _MARGIN_PT  # 200mm
    target_h = _H_A4 - 2.0 * _MARGIN_PT  # 287mm

    src = reader.pages[0]
    x0, y0, x1, y1 = _detect_content_bbox(src, reader)
    bw = max(50.0, x1 - x0)
    bh = max(50.0, y1 - y0)

    scale = min(target_w / bw, target_h / bh)
    cx_src = (x0 + x1) / 2.0
    tx = (_W_A4 / 2.0) - (cx_src * scale)
    ty = (_H_A4 - _MARGIN_PT) - (y1 * scale)

    out_page.merge_transformed_page(
        src,
        Transformation().scale(sx=scale, sy=scale).translate(tx=tx, ty=ty),
        over=True,
    )
    out_page.mediabox.lower_left = (0, 0)
    out_page.mediabox.upper_right = (_W_A4, _H_A4)
    out_page.cropbox.lower_left = (0, 0)
    out_page.cropbox.upper_right = (_W_A4, _H_A4)

    out_buf = io.BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()



def html_to_pdf_bytes(html_content, *, single_page=None, _prepared=None, **_kw):
    import io
    browser = find_pdf_browser()
    if browser is None or not str(html_content or "").strip():
        return None
    is_single = True if single_page is None else bool(single_page)
    prepared = _prepared if _prepared is not None else _prepare_tall_html(html_content, single_page=is_single)
    raw = _run_browser(browser, prepared)
    if not raw:
        return None

    if "<!--KHAFAR_TAKMEEL-->" in prepared:
        if not is_single:
            return raw
        try:
            from pypdf import PageObject, PdfReader, PdfWriter, Transformation
            A4_W_PT = 595.276
            A4_H_PT = 841.890
            rdr = PdfReader(io.BytesIO(raw))
            if not rdr.pages:
                return raw

            def _page_has_ink(p):
                try:
                    c = p.get_contents()
                    slen = len(c.get_data()) if c is not None else 0
                except Exception:
                    slen = 0
                if slen > 280:
                    return True
                try:
                    return bool((p.extract_text() or "").strip())
                except Exception:
                    return False

            valid_pages = [p for p in rdr.pages if _page_has_ink(p)]
            if not valid_pages:
                valid_pages = [rdr.pages[0]]

            if len(valid_pages) == 1:
                src_pg = valid_pages[0]
                mb = src_pg.mediabox
                lx, ly = float(mb.left), float(mb.bottom)
                w0, h0 = max(1.0, float(mb.width)), max(1.0, float(mb.height))
                canvas = PageObject.create_blank_page(width=A4_W_PT, height=A4_H_PT)
                s = min(A4_W_PT / w0, A4_H_PT / h0)
                dx = (A4_W_PT - (w0 * s)) / 2.0 - (lx * s)
                dy = (A4_H_PT - (h0 * s)) / 2.0 - (ly * s)
                canvas.merge_transformed_page(src_pg, Transformation().scale(sx=s, sy=s).translate(tx=dx, ty=dy))
            else:
                max_w = max(max(1.0, float(p.mediabox.width)) for p in valid_pages)
                tot_h = sum(max(1.0, float(p.mediabox.height)) for p in valid_pages)
                canvas = PageObject.create_blank_page(width=A4_W_PT, height=A4_H_PT)
                s = min(A4_W_PT / max_w, A4_H_PT / max(1.0, tot_h))
                cur_top = (A4_H_PT + (tot_h * s)) / 2.0
                for p in valid_pages:
                    pw = max(1.0, float(p.mediabox.width))
                    ph = max(1.0, float(p.mediabox.height))
                    lx, ly = float(p.mediabox.left), float(p.mediabox.bottom)
                    cur_top -= (ph * s)
                    dx = (A4_W_PT - (pw * s)) / 2.0 - (lx * s)
                    dy = cur_top - (ly * s)
                    canvas.merge_transformed_page(p, Transformation().scale(sx=s, sy=s).translate(tx=dx, ty=dy))

            wrt = PdfWriter()
            wrt.add_page(canvas)
            out = io.BytesIO()
            wrt.write(out)
            res = out.getvalue()
            if len(res) > 400:
                return res
        except Exception:
            pass
        return raw

    return _enforce_single_a4_pdf(raw, single_page=is_single)


def get_or_build_pdf(html_content, *, single_page=None, **_kw):
    import hashlib
    if not str(html_content or "").strip():
        return None
    is_single = True if single_page is None else bool(single_page)
    prepared = _prepare_tall_html(html_content, single_page=is_single)
    digest = "khafar_pdf_v11:" + hashlib.sha256(prepared.encode("utf-8")).hexdigest() + (":1" if is_single else ":0")
    cached = _cache_get(digest)
    if cached:
        return cached
    data = html_to_pdf_bytes(html_content, single_page=is_single, _prepared=prepared)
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

# --- BEGIN_KHAFAR_PDF_ENGINE_STAMP ---
_KHAFAR_PDF_ENGINE_VER = 'v8'
try:
    import os as _kh_os
    _KHAFAR_PDF_LOADED_MTIME = _kh_os.path.getmtime(__file__)
except Exception:
    _KHAFAR_PDF_LOADED_MTIME = 0.0
# --- END_KHAFAR_PDF_ENGINE_STAMP ---
