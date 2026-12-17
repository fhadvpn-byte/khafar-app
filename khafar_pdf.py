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
_CACHE_PREFIX = "pdf_v14_"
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

def _run_browser(browser, html_text, *_extra, **_kw):
    import subprocess
    import sys
    import tempfile
    from pathlib import Path
    run_kwargs = {}
    if sys.platform == "win32":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    persistent_profile = Path(tempfile.gettempdir()) / "khafar_pdf_browser_profile"
    persistent_profile.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="khafar_pdf_") as tmp:
        root = Path(tmp)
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
            "--virtual-time-budget=1300",
            "--window-size=1600,1200",
            f"--user-data-dir={persistent_profile}",
            f"--print-to-pdf={pdf_file}",
            html_file.resolve().as_uri(),
        ]
        try:
            subprocess.run(cmd, check=False, timeout=35, capture_output=True, **run_kwargs)
        except Exception:
            return None
        if not pdf_file.is_file() or pdf_file.stat().st_size < 400:
            profile_fallback = root / "profile"
            profile_fallback.mkdir(parents=True, exist_ok=True)
            cmd[-3] = f"--user-data-dir={profile_fallback}"
            try:
                subprocess.run(cmd, check=False, timeout=40, capture_output=True, **run_kwargs)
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
    import re
    h = html_content or ""
    safe_scripts = []

    def _stash_safe_dom_script(m):
        full_tag = m.group(0)
        head = full_tag.split(">", 1)[0].lower()
        if ("kh-med-age-dom-sync" in head or "kh-bail-sig-fix" in head) and ("window.print" not in full_tag) and ("doc_sig_nonce" not in full_tag.lower()):
            tok = f"<!--__KH_SAFE_DOM_SCRIPT_{len(safe_scripts)}__-->"
            safe_scripts.append((tok, full_tag))
            return tok
        return ""

    h = re.sub(r"<script\b[^>]*>.*?</script\s*>", _stash_safe_dom_script, h, flags=re.IGNORECASE | re.DOTALL)
    while re.search(r"</script\s*>", h, flags=re.IGNORECASE):
        h = re.sub(r"(?:window\._khafar|function\s+bind|_khafarPortalPrint)[\s\S]*?</script\s*>", "", h, flags=re.IGNORECASE)
        h = re.sub(r"</script\s*>", "", h, count=1, flags=re.IGNORECASE)
    for tok, full_tag in safe_scripts:
        h = h.replace(tok, full_tag)

    h = re.sub(r"window\._khafarPortalPrint[\s\S]*?(?=</body|</html|$)", "", h, flags=re.IGNORECASE)
    h = re.sub(
        r"<img\b[^>]*\bsrc=[\x22\x27](?:\s*|None|null|undefined|data:image/[^;\x22\x27]+;base64,\s*)[\x22\x27][^>]*>",
        "",
        h,
        flags=re.IGNORECASE,
    )
    if not single_page:
        return h

    h = re.sub(r"@page\s*\{[^}]*\}", "", h, flags=re.IGNORECASE | re.DOTALL)
    h = re.sub(r"@media\s+print\b", "@media all", h, flags=re.IGNORECASE)
    h = re.sub(r'\bmedia\s*=\s*["\']print["\']', 'media="all"', h, flags=re.IGNORECASE)
    h = re.sub(
        r"(?:page-break-after|break-after)\s*:\s*(?:always|page)\s*!?(?:important)?",
        "break-after: auto",
        h,
        flags=re.IGNORECASE,
    )

    injected = """
<style id="khafar-tall-a4-canvas">
  @page { size: 520mm 3200mm; margin: 0mm; }
  *, *::before, *::after { max-height: none !important; overflow: visible !important; }
  html, html.a4-print-desktop {
    margin: 0 !important; padding: 0 !important; width: 520mm !important; max-width: none !important;
    background: #FFFFFF !important; direction: ltr !important;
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
  html body #a4Sheet, html body .a4-sheet, html body .a4-paper,
  html body .takmeel-sheet, html body .takmeel-page,
  html body .a4-page, html body .print-page, html body .report-page,
  html body .sheet, html body .page {
    width: 100% !important; max-width: none !important;
    height: auto !important; margin: 0 !important; padding: 3.2mm 3.5mm !important;
    display: flex !important; flex-direction: column !important; justify-content: space-between !important;
    box-shadow: none !important; transform: none !important; zoom: 1 !important;
    box-sizing: border-box !important; page-break-after: avoid !important; break-after: avoid !important;
  }
  html body #a4Sheet > .a4-row, html body .a4-sheet > .a4-row { display: block !important; width: 100% !important; height: auto !important; }
  html body #a4Sheet > .a4-row-mid, html body .a4-sheet > .a4-row-mid { flex: 1 1 auto !important; display: flex !important; flex-direction: column !important; justify-content: center !important; }
  html body #a4Sheet .a4-cell, html body .a4-sheet .a4-cell { display: block !important; width: 100% !important; }
  button, .no-print, .toolbar, .print-btn, .print-toolbar, .print-actions, [onclick*="print"] { display: none !important; }
</style>
<script id="khafar-sync-aspect-expander">
(function() {
  function khafarBoostUnitHeadSig(onAsyncUpdate) {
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
        if (el.querySelectorAll('img, svg').length > 2) return true;
        return false;
      }

      var allNodes = document.querySelectorAll('div, span, td, th, strong, b, p');
      var boxes = [];
      for (var i = 0; i < allNodes.length; i++) {
        var nd = allNodes[i];
        if (nd.children && nd.children.length > 2) continue;
        var txt = normAr(nd.textContent);
        if (!txt || txt.length > 130) continue;
        if (txt.indexOf(KW_UNIT1) !== -1 || txt.indexOf(KW_UNIT2) !== -1 || (txt.indexOf(KW_BADGE1) !== -1 && txt.indexOf(KW_BADGE2) !== -1)) {
          var cur = nd;
          var candidate = null;
          while (cur && !isTooBroad(cur)) {
            if (cur.querySelector && cur.querySelector('img, svg')) {
              candidate = cur;
            }
            cur = cur.parentElement;
          }
          if (candidate && boxes.indexOf(candidate) === -1) {
            boxes.push(candidate);
          }
        }
      }

      boxes.forEach(function(box) {
        var innerDivs = box.querySelectorAll('div');
        for (var d = 0; d < innerDivs.length; d++) {
          var dv = innerDivs[d];
          if (dv.children.length === 0 && normAr(dv.textContent) === '') {
            var cs = window.getComputedStyle(dv);
            if (parseFloat(cs.height) > 10 || parseFloat(cs.minHeight) > 10) {
              dv.style.setProperty('height', '2px', 'important');
              dv.style.setProperty('min-height', '0', 'important');
              dv.style.setProperty('flex', '0 0 auto', 'important');
            }
          }
        }

        var sigEl = box.querySelector('svg') || box.querySelector('img');
        if (!sigEl) return;

        var p = sigEl.parentElement;
        while (p && p !== box) {
          p.style.setProperty('height', 'auto', 'important');
          p.style.setProperty('min-height', '0', 'important');
          p.style.setProperty('max-height', 'none', 'important');
          p.style.setProperty('overflow', 'visible', 'important');
          var pcs = window.getComputedStyle(p);
          if (parseFloat(pcs.paddingTop) > 6) {
            p.style.setProperty('padding-top', '2px', 'important');
          }
          p = p.parentElement;
        }

        var boxText = normAr(box.textContent);
        var hasDomBadge = (boxText.indexOf(KW_BADGE1) !== -1 || boxText.indexOf(KW_BADGE2) !== -1);

        if (sigEl.tagName.toLowerCase() === 'svg') {
          var svgHasText = false;
          var tNodes = sigEl.querySelectorAll('text');
          for (var ti = 0; ti < tNodes.length; ti++) {
            var tt = normAr(tNodes[ti].textContent);
            if (tt.indexOf(KW_BADGE1) !== -1 || tt.indexOf(KW_BADGE2) !== -1) {
              svgHasText = true;
            }
          }
          if (!svgHasText && sigEl.getAttribute('data-kh-boosted') !== '1') {
            var strokes = sigEl.querySelectorAll('path, polyline, line, polygon, circle, ellipse');
            var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
            for (var si = 0; si < strokes.length; si++) {
              try {
                var sb = strokes[si].getBBox();
                if (sb && sb.width > 0.5 && sb.height > 0.5) {
                  if (sb.x < minX) minX = sb.x;
                  if (sb.y < minY) minY = sb.y;
                  if (sb.x + sb.width > maxX) maxX = sb.x + sb.width;
                  if (sb.y + sb.height > maxY) maxY = sb.y + sb.height;
                }
              } catch (e) {}
            }
            var calcW = 155;
            if (minX < maxX && minY < maxY) {
              var bw = maxX - minX;
              var bh = maxY - minY;
              var pad = Math.max(3, Math.round(Math.max(bw, bh) * 0.05));
              sigEl.setAttribute('viewBox', (minX - pad) + ' ' + (minY - pad) + ' ' + (bw + pad * 2) + ' ' + (bh + pad * 2));
              calcW = Math.max(115, Math.min(235, Math.round(58 * ((bw + pad * 2) / Math.max(1, bh + pad * 2)))));
            }
            sigEl.setAttribute('data-kh-boosted', '1');
            sigEl.removeAttribute('width');
            sigEl.removeAttribute('height');
            sigEl.setAttribute('preserveAspectRatio', 'xMidYMid meet');
            sigEl.style.setProperty('height', '58px', 'important');
            sigEl.style.setProperty('max-height', '62px', 'important');
            sigEl.style.setProperty('width', calcW + 'px', 'important');
            sigEl.style.setProperty('max-width', '92%', 'important');
            sigEl.style.setProperty('display', 'block', 'important');
            sigEl.style.setProperty('margin', '2px auto 2px auto', 'important');
          }
          return;
        }

        var targetH = hasDomBadge ? 58 : 76;
        sigEl.style.setProperty('height', targetH + 'px', 'important');
        sigEl.style.setProperty('max-height', (targetH + 4) + 'px', 'important');
        sigEl.style.setProperty('min-height', (targetH - 6) + 'px', 'important');
        sigEl.style.setProperty('width', 'auto', 'important');
        sigEl.style.setProperty('max-width', '92%', 'important');
        sigEl.style.setProperty('object-fit', 'contain', 'important');
        sigEl.style.setProperty('display', 'block', 'important');
        sigEl.style.setProperty('margin', '2px auto 2px auto', 'important');
        sigEl.style.setProperty('transform', 'none', 'important');

        function cropAndBoostImg(img) {
          if (!img || img.getAttribute('data-kh-boosted') === '1') return;
          var src = String(img.getAttribute('src') || img.src || '');
          if (src.indexOf('data:image/') !== 0) return;
          if (!img.complete || !img.naturalWidth) {
            img.addEventListener('load', function onImgReady() {
              img.removeEventListener('load', onImgReady);
              cropAndBoostImg(img);
            });
            return;
          }
          img.setAttribute('data-kh-boosted', '1');
          try {
            var nw = img.naturalWidth, nh = img.naturalHeight;
            var sc = nw < 320 ? Math.min(4, Math.max(2, Math.ceil(480 / Math.max(1, nw)))) : 1;
            var cw = Math.round(nw * sc), ch = Math.round(nh * sc);
            var wc = document.createElement('canvas');
            wc.width = cw;
            wc.height = ch;
            var wctx = wc.getContext('2d');
            wctx.imageSmoothingEnabled = true;
            wctx.imageSmoothingQuality = 'high';
            wctx.drawImage(img, 0, 0, cw, ch);
            var px = wctx.getImageData(0, 0, cw, ch).data;

            function isInkAt(idx) {
              var a = px[idx + 3];
              if (a <= 22) return false;
              var r = px[idx], g = px[idx + 1], b = px[idx + 2];
              return !(r > 242 && g > 242 && b > 242);
            }

            var minX = cw, minY = ch, maxX = -1, maxY = -1;
            for (var y = 0; y < ch; y++) {
              var rowOff = y * cw * 4;
              for (var x = 0; x < cw; x++) {
                if (isInkAt(rowOff + x * 4)) {
                  if (x < minX) minX = x;
                  if (x > maxX) maxX = x;
                  if (y < minY) minY = y;
                  if (y > maxY) maxY = y;
                }
              }
            }
            if (maxX <= minX || maxY <= minY) return;

            var outC = document.createElement('canvas');
            var finalCssH = targetH;

            if (!hasDomBadge) {
              var spanH = maxY - minY + 1;
              var scanStart = minY + Math.round(spanH * 0.36);
              var scanEnd = minY + Math.round(spanH * 0.86);
              var splitY = -1;
              for (var sy = scanStart; sy <= scanEnd; sy++) {
                var rOff = sy * cw * 4;
                var cnt = 0;
                for (var sx = minX; sx <= maxX; sx++) {
                  if (isInkAt(rOff + sx * 4)) { cnt++; break; }
                }
                if (cnt === 0) {
                  splitY = sy;
                  break;
                }
              }
              if (splitY > minY + 8 && splitY < maxY - 8) {
                var sMinX = cw, sMinY = ch, sMaxX = -1, sMaxY = -1;
                var bMinX = cw, bMinY = ch, bMaxX = -1, bMaxY = -1;
                for (var yy = minY; yy <= maxY; yy++) {
                  var ro = yy * cw * 4;
                  for (var xx = minX; xx <= maxX; xx++) {
                    if (isInkAt(ro + xx * 4)) {
                      if (yy < splitY) {
                        if (xx < sMinX) sMinX = xx;
                        if (xx > sMaxX) sMaxX = xx;
                        if (yy < sMinY) sMinY = yy;
                        if (yy > sMaxY) sMaxY = yy;
                      } else {
                        if (xx < bMinX) bMinX = xx;
                        if (xx > bMaxX) bMaxX = xx;
                        if (yy < bMinY) bMinY = yy;
                        if (yy > bMaxY) bMaxY = yy;
                      }
                    }
                  }
                }
                if (sMaxX > sMinX && bMaxX > bMinX) {
                  var sigScale = 2.05;
                  var sW = sMaxX - sMinX + 1, sH = sMaxY - sMinY + 1;
                  var bW = bMaxX - bMinX + 1, bH = bMaxY - bMinY + 1;
                  var scaledSW = Math.round(sW * sigScale), scaledSH = Math.round(sH * sigScale);
                  var gapPx = Math.max(4, Math.round(4 * sc));
                  var padPx = Math.max(4, Math.round(4 * sc));
                  var outW = Math.max(scaledSW, bW) + padPx * 2;
                  var outH = scaledSH + gapPx + bH + padPx * 2;
                  outC.width = outW;
                  outC.height = outH;
                  var octx = outC.getContext('2d');
                  octx.imageSmoothingEnabled = true;
                  octx.imageSmoothingQuality = 'high';
                  octx.drawImage(wc, sMinX, sMinY, sW, sH, Math.round((outW - scaledSW) / 2), padPx, scaledSW, scaledSH);
                  octx.drawImage(wc, bMinX, bMinY, bW, bH, Math.round((outW - bW) / 2), padPx + scaledSH + gapPx, bW, bH);
                  finalCssH = 78;
                }
              }
            }

            if (!outC.width || !outC.height) {
              var pad2 = Math.max(3, Math.round(Math.max(maxX - minX, maxY - minY) * 0.04));
              var cx0 = Math.max(0, minX - pad2);
              var cy0 = Math.max(0, minY - pad2);
              var cw0 = Math.min(cw - cx0, (maxX - minX + 1) + pad2 * 2);
              var ch0 = Math.min(ch - cy0, (maxY - minY + 1) + pad2 * 2);
              outC.width = cw0;
              outC.height = ch0;
              var octx2 = outC.getContext('2d');
              octx2.drawImage(wc, cx0, cy0, cw0, ch0, 0, 0, cw0, ch0);
            }

            img.addEventListener('load', function onCropped() {
              img.removeEventListener('load', onCropped);
              if (typeof onAsyncUpdate === 'function') onAsyncUpdate();
            });
            img.src = outC.toDataURL('image/png');
            img.style.setProperty('height', finalCssH + 'px', 'important');
            img.style.setProperty('max-height', (finalCssH + 4) + 'px', 'important');
            img.style.setProperty('width', 'auto', 'important');
            img.style.setProperty('max-width', '92%', 'important');
          } catch (err) {}
        }

        cropAndBoostImg(sigEl);
      });
    } catch (e) {}
  }

  function khafarFitA4Aspect() {
    var docEl = document.documentElement;
    var b = document.body;
    if (!docEl || !b) return;
    docEl.classList.add('a4-print-desktop');

    var sheet = document.querySelector(
      '#a4Sheet, .a4-sheet, .a4-paper, .takmeel-sheet, .takmeel-page, .a4-page, .print-page, .report-page, .sheet, .page'
    ) || b.firstElementChild || b;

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
      var lo = baseW;
      var hi = maxW;
      for (var step = 0; step < 10; step++) {
        var mid = Math.round((lo + hi) / 2);
        var hMid = measureAtWidth(mid);
        if (hMid > (mid / ratio)) {
          lo = mid;
        } else {
          hi = mid;
        }
      }
      chosenW = hi;
    }

    var finalH = measureAtWidth(chosenW);
    var targetA4H = Math.round(chosenW / ratio);
    sheet.style.setProperty('min-height', Math.max(finalH, targetA4H) + 'px', 'important');
  }

  function runAllFits() {
    khafarBoostUnitHeadSig(khafarFitA4Aspect);
    khafarFitA4Aspect();
  }

  runAllFits();
  document.addEventListener('DOMContentLoaded', runAllFits);
  window.addEventListener('load', runAllFits);
  window.addEventListener('beforeprint', runAllFits);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(runAllFits);
  }
  setTimeout(runAllFits, 200);
  setTimeout(runAllFits, 650);
})();
</script>
"""
    if re.search(r"</body\s*>", h, flags=re.IGNORECASE):
        h = re.sub(r"</body\s*>", lambda _: injected + "\n</body>", h, count=1, flags=re.IGNORECASE)
    elif re.search(r"</html\s*>", h, flags=re.IGNORECASE):
        h = re.sub(r"</html\s*>", lambda _: injected + "\n</html>", h, count=1, flags=re.IGNORECASE)
    else:
        h = h + "\n" + injected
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
    browser = find_pdf_browser()
    if browser is None or not str(html_content or "").strip():
        return None
    is_single = True if single_page is None else bool(single_page)
    prepared = _prepared if _prepared is not None else _prepare_tall_html(html_content, single_page=is_single)
    raw = _run_browser(browser, prepared)
    if not raw:
        return None
    return _enforce_single_a4_pdf(raw, single_page=is_single)


def get_or_build_pdf(html_content, *, single_page=None, **_kw):
    import hashlib
    if not str(html_content or "").strip():
        return None
    is_single = True if single_page is None else bool(single_page)
    prepared = _prepare_tall_html(html_content, single_page=is_single)
    digest = "khafar_pdf_v4:" + hashlib.sha256(prepared.encode("utf-8")).hexdigest() + (":1" if is_single else ":0")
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
