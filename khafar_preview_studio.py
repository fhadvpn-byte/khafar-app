"""صندوق معاينة الشاشة الموحّد (Screen Preview Studio) — مستقل عن توليد PDF."""
from __future__ import annotations


def studio_bar_html(*, bar_id: str = "zoomBar") -> str:
    return f"""
<div class="kh-studio-bar no-print" id="{bar_id}">
  <span class="kh-studio-badge">📄 معاينة الوثيقة (A4 — 1/1)</span>
  <span class="kh-studio-actions">
    <button type="button" class="kh-z-btn kh-z-fit" data-kh-z="fit">ملاءمة</button>
    <button type="button" class="kh-z-btn" data-kh-z="1">100%</button>
    <button type="button" class="kh-z-btn" data-kh-z="+">+</button>
    <button type="button" class="kh-z-btn" data-kh-z="-">-</button>
  </span>
</div>
"""


def studio_css() -> str:
    return """
.kh-studio-bar{
  display:flex!important;flex-wrap:nowrap!important;justify-content:space-between!important;
  align-items:center!important;gap:8px!important;margin:0 0 10px 0!important;direction:rtl!important;
  width:100%!important;max-width:100%!important;box-sizing:border-box!important;
}
.kh-studio-badge{
  color:#064E3B!important;font-weight:800!important;font-size:13.5px!important;
  white-space:nowrap!important;flex:0 1 auto!important;overflow:hidden!important;text-overflow:ellipsis!important;
}
.kh-studio-actions{
  display:flex!important;flex-wrap:nowrap!important;gap:6px!important;flex:0 0 auto!important;
  align-items:center!important;direction:rtl!important;
}
.kh-studio-actions .kh-z-btn, .kh-studio-actions button[data-kh-z], .kh-studio-actions .z-btn{
  background:#fff!important;color:#064E3B!important;border:1px solid #C5D1C8!important;
  border-radius:999px!important;padding:6px 11px!important;font-weight:800!important;
  cursor:pointer!important;font-size:12.5px!important;line-height:1.2!important;
  white-space:nowrap!important;margin:0!important;flex:0 0 auto!important;
}
.kh-studio-actions .kh-z-fit, .kh-studio-actions button[data-kh-z="fit"]{
  background:linear-gradient(135deg,#d4a853 0%,#b08532 100%)!important;
  color:#0b1512!important;border:none!important;font-weight:900!important;
}
#kh-preview-viewport, .kh-preview-viewport{
  direction:ltr!important;text-align:center!important;overflow:auto!important;
  background:#DDE5DF!important;padding:12px!important;box-sizing:border-box!important;
  width:100%!important;max-width:100%!important;height:780px;max-height:780px!important;
  -webkit-overflow-scrolling:touch!important;margin:0!important;
  display:block!important;
}
#kh-preview-sizer, .kh-preview-sizer{
  display:inline-block!important;position:relative!important;overflow:hidden!important;
  vertical-align:top!important;margin:0 auto!important;background:#FFFFFF!important;
  box-shadow:0 8px 24px rgba(6,78,59,0.14)!important;border-radius:4px!important;
  text-align:left!important;
}
#kh-preview-paper, .kh-preview-paper{
  direction:rtl!important;text-align:right!important;position:absolute!important;
  top:0!important;left:0!important;right:auto!important;width:794px!important;
  margin:0!important;padding:0!important;transform-origin:0 0!important;
  box-sizing:border-box!important;
}
#kh-preview-paper .a4-sheet,
#kh-preview-paper .a4,
#kh-preview-paper #a4Sheet,
#kh-preview-paper .takmeel-sheet,
#kh-preview-paper .takmeel-waqoat,
#kh-preview-paper .a4-outer-sheet,
#kh-preview-paper .a4-page-frame,
#kh-preview-paper .a4-paper{
  width:794px!important;max-width:794px!important;min-width:794px!important;
  margin:0!important;box-sizing:border-box!important;
}
@media (max-width: 820px){
  .kh-studio-bar{gap:6px!important;}
  .kh-studio-badge{font-size:12.5px!important;}
  .kh-studio-actions .kh-z-btn, .kh-studio-actions button[data-kh-z]{padding:5px 9px!important;font-size:12px!important;}
  #kh-preview-viewport, .kh-preview-viewport{padding:10px!important;max-height:780px!important;}
}
@media print{
  .kh-studio-bar, .no-print{display:none!important;}
  #kh-preview-viewport, .kh-preview-viewport,
  #kh-preview-sizer, .kh-preview-sizer,
  #kh-preview-paper, .kh-preview-paper{
    display:block!important;position:static!important;transform:none!important;
    width:100%!important;height:auto!important;max-height:none!important;
    overflow:visible!important;margin:0!important;padding:0!important;
    box-shadow:none!important;background:#fff!important;text-align:right!important;
  }
}
"""


def studio_js(*, bar_id: str = "zoomBar") -> str:
    """سكربت موحّد: يغلّف الورقة داخل sizer/paper ويحسب الملاءمة للجوال وسطح المكتب."""
    return f"""
<script>
(function(){{
  if (window.__khPreviewStudioBooted) return;
  window.__khPreviewStudioBooted = true;

  function qs(sel, root){{ return (root||document).querySelector(sel); }}
  function qsa(sel, root){{ return Array.prototype.slice.call((root||document).querySelectorAll(sel)); }}

  function findSheet(root){{
    return qs('#a4Sheet', root)
      || qs('#print-area', root)
      || qs('.a4.takmeel-waqoat', root)
      || qs('.a4.takmeel-sheet', root)
      || qs('.a4-outer-sheet', root)
      || qs('.kh-sair-a4-sheet', root)
      || qs('.a4-sheet', root)
      || qs('.a4-paper', root)
      || qs('.a4', root);
  }}

  function ensureStructure(viewport){{
    if (!viewport) return null;
    var sizer = qs('#kh-preview-sizer', viewport) || qs('.kh-preview-sizer', viewport);
    var paper = qs('#kh-preview-paper', viewport) || qs('.kh-preview-paper', viewport);
    var sheet = findSheet(viewport);

    if (!sizer){{
      sizer = document.createElement('div');
      sizer.id = 'kh-preview-sizer';
      sizer.className = 'kh-preview-sizer';
      while (viewport.firstChild) sizer.appendChild(viewport.firstChild);
      viewport.appendChild(sizer);
    }}
    if (!paper){{
      paper = document.createElement('div');
      paper.id = 'kh-preview-paper';
      paper.className = 'kh-preview-paper';
      while (sizer.firstChild) paper.appendChild(sizer.firstChild);
      sizer.appendChild(paper);
    }}
    sheet = findSheet(paper) || findSheet(sizer) || sheet;
    if (sheet && sheet.parentNode !== paper){{
      paper.appendChild(sheet);
    }}
    return {{ viewport: viewport, sizer: sizer, paper: paper, sheet: sheet }};
  }}

  function bootOne(viewport){{
    var parts = ensureStructure(viewport);
    if (!parts || !parts.paper) return;
    var scale = 1;
    var mode = 'fit';
    var paper = parts.paper;
    var sizer = parts.sizer;
    var sheet = parts.sheet;

    function naturalH(){{
      var h = 0;
      try {{
        paper.style.transform = 'none';
        void paper.offsetHeight;
        h = Math.max(
          sheet ? (sheet.scrollHeight || sheet.offsetHeight || 0) : 0,
          paper.scrollHeight || 0,
          paper.offsetHeight || 0,
          1122
        );
      }} catch (e) {{ h = 1122; }}
      return Math.max(1122, h);
    }}

    function apply(nextScale, nextMode){{
      scale = Math.max(0.30, Math.min(1.50, Math.round(nextScale * 1000) / 1000));
      if (nextMode) mode = nextMode;
      var h = naturalH();
      paper.style.setProperty('direction', 'rtl', 'important');
      paper.style.setProperty('position', 'absolute', 'important');
      paper.style.setProperty('top', '0', 'important');
      paper.style.setProperty('left', '0', 'important');
      paper.style.setProperty('right', 'auto', 'important');
      paper.style.setProperty('width', '794px', 'important');
      paper.style.setProperty('margin', '0', 'important');
      paper.style.setProperty('padding', '0', 'important');
      paper.style.setProperty('transform-origin', '0 0', 'important');
      paper.style.setProperty('transform', 'scale(' + scale + ')', 'important');
      if (sheet) {{
        sheet.style.setProperty('width', '794px', 'important');
        sheet.style.setProperty('max-width', '794px', 'important');
        sheet.style.setProperty('margin', '0', 'important');
        sheet.style.setProperty('zoom', '1', 'important');
      }}
      sizer.style.width = Math.round(794 * scale) + 'px';
      sizer.style.height = Math.round(h * scale) + 'px';
      viewport.style.setProperty('direction', 'ltr', 'important');
      viewport.style.setProperty('text-align', 'center', 'important');
      viewport.style.setProperty('overflow', 'auto', 'important');
      viewport.style.setProperty('display', 'block', 'important');
      if (mode === 'fit') {{
        var mobile = availWCheck(viewport) < 794;
        if (mobile) {{
          var targetH = Math.min(780, Math.round(h * scale) + 28);
          viewport.style.setProperty('height', targetH + 'px', 'important');
          viewport.style.setProperty('max-height', '780px', 'important');
        }} else {{
          viewport.style.setProperty('height', '780px', 'important');
          viewport.style.setProperty('max-height', '780px', 'important');
        }}
        viewport.scrollTop = 0;
        viewport.scrollLeft = 0;
      }}
    }}

    function availWCheck(vp){{
      return Math.max(240, (vp.clientWidth || 320) - 24);
    }}

    function fit(){{
      var availW = availWCheck(viewport);
      var h = naturalH();
      var next;
      if (availW < 794) {{
        next = availW / 794;
      }} else {{
        var availH = Math.max(320, (viewport.clientHeight || 780) - 24);
        next = Math.min(1.0, availH / h, availW / 794);
      }}
      apply(next, 'fit');
    }}

    var bar = document.getElementById('{bar_id}') || qs('.kh-studio-bar');
    var btns = bar ? qsa('[data-kh-z], [data-z], [data-sz], [data-kz]', bar) : [];
    btns.forEach(function(btn){{
      btn.addEventListener('click', function(ev){{
        if (ev && ev.preventDefault) ev.preventDefault();
        var act = btn.getAttribute('data-kh-z') || btn.getAttribute('data-z') || btn.getAttribute('data-sz') || btn.getAttribute('data-kz');
        if (act === 'fit') fit();
        else if (act === '+') apply(scale + 0.12, 'manual');
        else if (act === '-') apply(scale - 0.12, 'manual');
        else apply(parseFloat(act) || 1, 'manual');
      }});
    }});

    function bootFit(){{ try {{ fit(); }} catch (e) {{}} }}
    bootFit();
    setTimeout(bootFit, 80);
    setTimeout(bootFit, 240);
    window.addEventListener('load', function(){{ bootFit(); setTimeout(bootFit, 120); }});
    window.addEventListener('orientationchange', function(){{ setTimeout(bootFit, 220); }});
    window.addEventListener('resize', function(){{ if (mode === 'fit') bootFit(); }});
    if (window.ResizeObserver) {{
      try {{ new ResizeObserver(function(){{ if (mode === 'fit') bootFit(); }}).observe(viewport); }} catch (eRo) {{}}
    }}
    Array.prototype.forEach.call(document.images || [], function(img){{
      if (!img.complete) img.addEventListener('load', function(){{ if (mode === 'fit') bootFit(); }}, {{ once: true }});
    }});
  }}

  function start(){{
    var nodes = qsa('#kh-preview-viewport, .kh-preview-viewport, #previewScroll, #a4PreviewViewport, #a4-preview-viewport, #sairPreviewStage');
    if (!nodes.length) {{
      var sheet = findSheet(document);
      if (sheet) {{
        var host = sheet.closest('.kh-studio') || sheet.parentElement;
        if (host) {{
          var vp = document.createElement('div');
          vp.id = 'kh-preview-viewport';
          vp.className = 'kh-preview-viewport';
          host.insertBefore(vp, sheet);
          vp.appendChild(sheet);
          nodes = [vp];
        }}
      }}
    }}
    nodes.forEach(function(vp){{
      vp.id = vp.id || 'kh-preview-viewport';
      vp.classList.add('kh-preview-viewport');
      bootOne(vp);
    }});
  }}

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
}})();
</script>
"""


def wrap_preview_html(sheet_html: str, *, bar_id: str = "zoomBar", include_bar: bool = True) -> str:
    """يلفّ ورقة جاهزة داخل هيكل المعاينة الموحّد."""
    bar = studio_bar_html(bar_id=bar_id) if include_bar else ""
    return (
        f'{bar}'
        f'<div id="kh-preview-viewport" class="kh-preview-viewport">'
        f'<div id="kh-preview-sizer" class="kh-preview-sizer">'
        f'<div id="kh-preview-paper" class="kh-preview-paper">{sheet_html}</div>'
        f"</div></div>"
    )
