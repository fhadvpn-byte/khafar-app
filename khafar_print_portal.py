"""بوابة طباعة آمنة لـ iOS Safari داخل صفحة Streamlit الأب.

تمنع طباعة واجهة التطبيق (شريط البحث الأخضر / نص أبيض على خلفية بيضاء)
عبر حقن #khafar-print-portal في window.parent ثم استدعاء parent.print().
"""
from __future__ import annotations

import re

PORTAL_ID = "khafar-print-portal"
PORTAL_CSS_ID = "khafar-print-portal-css"

# قواعد إلزامية — تُحقن في head الصفحة الأب
KHAFAR_PRINT_PORTAL_CSS = """
@media screen {
  #khafar-print-portal {
    display: none !important;
  }
}
@media print {
  @page { size: A4 portrait; margin: 5mm; }
  html, body {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
    height: auto !important;
    min-height: 0 !important;
    background: #ffffff !important;
    overflow: visible !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  body > *:not(#khafar-print-portal) {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    max-height: 0 !important;
    overflow: hidden !important;
  }
  #khafar-print-portal {
    display: block !important;
    visibility: visible !important;
    position: static !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    background: #ffffff !important;
    direction: rtl !important;
  }
  #khafar-print-portal,
  #khafar-print-portal td,
  #khafar-print-portal th,
  #khafar-print-portal div,
  #khafar-print-portal span,
  #khafar-print-portal p {
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;
    text-shadow: none !important;
    opacity: 1 !important;
  }
  #khafar-print-portal .report-main-title,
  #khafar-print-portal .red-title {
    color: #a61c1c !important;
    -webkit-text-fill-color: #a61c1c !important;
  }
  #khafar-print-portal .shaded {
    background-color: #f2f3f5 !important;
  }
  #khafar-print-portal img {
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
    max-width: 100% !important;
  }
  #khafar-print-portal .no-print,
  #khafar-print-portal .toolbar,
  #khafar-print-portal .zoom-bar {
    display: none !important;
  }
}
"""

# سكربت يعمل داخل components.html / iframe المعاينة
KHAFAR_PRINT_PORTAL_JS = r"""
(function(){
  if (window.__khafarPrintPortalInstalled) return;
  window.__khafarPrintPortalInstalled = true;

  var PORTAL_ID = "khafar-print-portal";
  var CSS_ID = "khafar-print-portal-css";
  var PORTAL_CSS = __KHAFAR_PORTAL_CSS_JSON__;

  function getParentDoc(){
    try {
      if (window.parent && window.parent !== window && window.parent.document && window.parent.document.body)
        return { win: window.parent, doc: window.parent.document };
    } catch (e0) {}
    try {
      if (window.top && window.top !== window && window.top.document && window.top.document.body)
        return { win: window.top, doc: window.top.document };
    } catch (e1) {}
    return null;
  }

  function scopeSelector(sel, scope){
    sel = String(sel || "").trim();
    if (!sel) return sel;
    if (sel.indexOf(scope) === 0) return sel;
    if (sel === "html" || sel === "body" || sel === ":root") return scope;
    return scope + " " + sel;
  }

  function scopeRuleList(rules, scope, out){
    if (!rules) return;
    for (var i = 0; i < rules.length; i++) {
      var rule = rules[i];
      try {
        if (rule.type === CSSRule.IMPORT_RULE || rule.type === CSSRule.FONT_FACE_RULE || rule.type === CSSRule.PAGE_RULE || rule.type === CSSRule.KEYFRAMES_RULE) {
          out.push(rule.cssText);
        } else if (rule.type === CSSRule.MEDIA_RULE) {
          var inner = [];
          scopeRuleList(rule.cssRules, scope, inner);
          out.push("@media " + rule.conditionText + "{" + inner.join("\n") + "}");
        } else if (rule.type === CSSRule.SUPPORTS_RULE) {
          var inner2 = [];
          scopeRuleList(rule.cssRules, scope, inner2);
          out.push("@supports " + rule.conditionText + "{" + inner2.join("\n") + "}");
        } else if (rule.type === CSSRule.STYLE_RULE) {
          var sels = rule.selectorText.split(",").map(function(s){ return scopeSelector(s, scope); }).join(", ");
          out.push(sels + "{" + rule.style.cssText + "}");
        }
      } catch (eR) {}
    }
  }

  function collectScopedCss(scope){
    var out = [];
    Array.prototype.forEach.call(document.styleSheets || [], function(sheet){
      var rules;
      try { rules = sheet.cssRules; } catch (e) { return; }
      if (!rules) return;
      scopeRuleList(rules, scope, out);
    });
    return out.join("\n");
  }

  function pickPrintRoot(){
    return document.querySelector(".a4-sheet, .a4-page, .a4-paper, #a4Sheet, .a4, .a4-page-frame, .report-container, .print-area")
      || document.body;
  }

  function buildPortalInnerHtml(){
    var root = pickPrintRoot();
    var clone = root.cloneNode(true);
    try {
      clone.querySelectorAll(".no-print, .toolbar, .zoom-bar, #zoomBar, " + "scr" + "ipt").forEach(function(n){ n.remove(); });
    } catch (eC) {}
    // مزامنة مصادر الصور الحية
    try {
      var liveImgs = root.querySelectorAll("img");
      var cloneImgs = clone.querySelectorAll("img");
      for (var i = 0; i < liveImgs.length && i < cloneImgs.length; i++) {
        var src = liveImgs[i].getAttribute("src");
        if (src) cloneImgs[i].setAttribute("src", src);
      }
    } catch (eI) {}
    return clone.outerHTML;
  }

  function ensurePortalCss(doc, reportCss){
    var el = doc.getElementById(CSS_ID);
    if (!el) {
      el = doc.createElement("style");
      el.id = CSS_ID;
      (doc.head || doc.documentElement).appendChild(el);
    }
    el.textContent = PORTAL_CSS + "\n" + (reportCss || "");
  }

  function syncPortalFromHtmlString(fullHtml){
    var parent = getParentDoc();
    if (!parent) return false;
    var doc = parent.doc;
    var tmp = doc.implementation.createHTMLDocument("print");
    tmp.documentElement.innerHTML = String(fullHtml || "");
    // إن وُجدت وثيقة كاملة استخرج الجسم والأنماط
    var styles = "";
    Array.prototype.forEach.call(tmp.querySelectorAll("style"), function(s){ styles += s.textContent + "\n"; });
    var bodyRoot = tmp.querySelector(".a4-sheet, .a4-page, .a4-paper, #a4Sheet, .a4-page-frame, .report-container, .print-area")
      || tmp.body;
    var inner = bodyRoot ? bodyRoot.outerHTML : String(fullHtml || "");
    var scoped = "";
    try {
      // أعد تحليل الأنماط عبر عنصر مؤقت في الأب
      var probe = doc.createElement("style");
      probe.textContent = styles;
      doc.documentElement.appendChild(probe);
      var collected = [];
      try { scopeRuleList(probe.sheet && probe.sheet.cssRules, "#" + PORTAL_ID, collected); } catch (eS) {}
      probe.remove();
      scoped = collected.join("\n");
    } catch (e2) {
      scoped = "";
    }
    ensurePortalCss(doc, scoped);
    var portal = doc.getElementById(PORTAL_ID);
    if (!portal) {
      portal = doc.createElement("div");
      portal.id = PORTAL_ID;
      doc.body.appendChild(portal);
    }
    portal.setAttribute("dir", "rtl");
    portal.innerHTML = inner;
    return true;
  }

  function syncPortal(){
    var parent = getParentDoc();
    if (!parent) return false;
    var doc = parent.doc;
    var reportCss = collectScopedCss("#" + PORTAL_ID);
    ensurePortalCss(doc, reportCss);
    var portal = doc.getElementById(PORTAL_ID);
    if (!portal) {
      portal = doc.createElement("div");
      portal.id = PORTAL_ID;
      doc.body.appendChild(portal);
    }
    portal.setAttribute("dir", "rtl");
    portal.innerHTML = buildPortalInnerHtml();
    return true;
  }

  function openPopupWithHtml(htmlDoc){
    try {
      var printWin = window.open("", "_blank");
      if (!printWin || printWin.closed) return false;
      printWin.document.open();
      printWin.document.write(htmlDoc);
      printWin.document.close();
      return true;
    } catch (e) {
      return false;
    }
  }

  function buildStandaloneDoc(){
    var styles = "";
    Array.prototype.forEach.call(document.querySelectorAll("style"), function(s){
      styles += s.outerHTML;
    });
    return "<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
      + "<meta name=\"viewport\" content=\"width=794\">"
      + styles
      + "<" + "/head><body style=\"margin:0;background:#fff;color:#111;\">"
      + buildPortalInnerHtml()
      + "<" + "/body><" + "/html>";
  }

  function khafarPortalPrint(ev){
    if (ev && ev.preventDefault) ev.preventDefault();
    if (ev && ev.stopPropagation) ev.stopPropagation();
    // منع الطباعة المزدوجة إذا وُجد onclick + مستمع
    var now = Date.now();
    if (window.__khafarPortalPrintAt && (now - window.__khafarPortalPrintAt) < 1200) return false;
    window.__khafarPortalPrintAt = now;
    var synced = false;
    try { synced = syncPortal(); } catch (e0) { synced = false; }

    if (synced) {
      try {
        var parent = getParentDoc();
        if (parent && parent.win) {
          try { parent.win.focus(); } catch (eF) {}
          parent.win.print();
          return false;
        }
      } catch (e1) {}
    }

    // مسار احتياطي: نافذة منبثقة داخل ضغطة المستخدم
    try {
      if (openPopupWithHtml(buildStandaloneDoc())) return false;
    } catch (e2) {}

    // أخيرًا: طباعة الإطار الحالي (سطح المكتب)
    try { window.focus(); } catch (e3) {}
    try { window.print(); } catch (e4) {}
    return false;
  }

  window.khafarSyncPrintPortal = syncPortal;
  window.khafarSyncPrintPortalHtml = syncPortalFromHtmlString;
  window.khafarPortalPrint = khafarPortalPrint;

  function bindButtons(){
    Array.prototype.forEach.call(document.querySelectorAll(".print-btn, #printOfficialBtn, [data-khafar-print]"), function(btn){
      if (btn.__khafarPortalBound) return;
      btn.__khafarPortalBound = true;
      btn.addEventListener("click", khafarPortalPrint, false);
    });
  }

  function boot(){
    try { syncPortal(); } catch (e) {}
    bindButtons();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  window.addEventListener("load", function(){ try { syncPortal(); } catch (e) {} });
  // إعادة مزامنة قبل طباعة الإطار الحالي إن حصلت
  window.addEventListener("beforeprint", function(){ try { syncPortal(); } catch (e) {} });
})();
"""


def print_portal_script_tag() -> str:
    """وسم <script> جاهز للحقن داخل وثيقة المعاينة."""
    import json

    css_json = json.dumps(KHAFAR_PRINT_PORTAL_CSS)
    js = KHAFAR_PRINT_PORTAL_JS.replace("__KHAFAR_PORTAL_CSS_JSON__", css_json)
    # أي </script> داخل نص JS يغلق الوسم مبكراً فيُطبع الكود كنص
    js = js.replace("</script>", "<\\/script>")
    return f"<script>\n{js}\n</script>"


def build_responsive_a4_preview_html(html_doc: str = "", page_png_b64: list[str] | None = None) -> str:
    """معاينة شاشة معزولة لورقة A4: HTML عبر srcdoc، أو صفحات PDF كصور عند غياب HTML."""
    import json

    html = str(html_doc or "")
    pages = [str(p or "").strip() for p in (page_png_b64 or []) if str(p or "").strip()]
    html_json = json.dumps(html, ensure_ascii=False).replace("</", "<\\/")
    pages_json = json.dumps(pages, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html, body {{
    margin: 0; padding: 0; background: #e5e7eb; color: #111827;
    font-family: Tahoma, Arial, sans-serif;
  }}
  #khA4PreviewHost {{
    box-sizing: border-box; width: 100%; padding: 10px 8px 16px;
    background: #e5e7eb;
  }}
  #khA4PreviewSizer {{
    margin: 0 auto; overflow: hidden; position: relative;
  }}
  #khA4PreviewDoc {{
    display: block; width: 794px; border: 0; background: #fff;
    transform-origin: top right; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
  }}
  .kh-a4-page-img {{
    display: block; width: 794px; max-width: none; height: auto;
    margin: 0 auto 12px; background: #fff;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
  }}
  #khA4PreviewEmpty {{
    padding: 18px; text-align: center; color: #374151; font-weight: 700;
  }}
</style>
</head>
<body>
<div id="khA4PreviewHost">
  <div id="khA4PreviewSizer"></div>
  <div id="khA4PreviewEmpty" hidden>لا توجد معاينة جاهزة لهذه الوثيقة.</div>
</div>
<script>
(function () {{
  var HTML_DOC = {html_json};
  var PAGES = {pages_json};
  var host = document.getElementById("khA4PreviewHost");
  var sizer = document.getElementById("khA4PreviewSizer");
  var empty = document.getElementById("khA4PreviewEmpty");
  var A4W = 794;

  function expandParent(px) {{
    try {{
      var frame = window.frameElement;
      if (!frame) return;
      var h = Math.max(420, Math.ceil(px));
      frame.style.setProperty("height", h + "px", "important");
      frame.style.setProperty("min-height", h + "px", "important");
      frame.style.setProperty("max-height", "none", "important");
      frame.setAttribute("height", String(h));
    }} catch (e) {{}}
  }}

  function fitFrame(iframe) {{
    if (!iframe) return;
    var docH = 1123;
    try {{
      var idoc = iframe.contentDocument;
      if (idoc) {{
        docH = Math.max(
          1123,
          idoc.documentElement ? idoc.documentElement.scrollHeight : 0,
          idoc.body ? idoc.body.scrollHeight : 0
        );
      }}
    }} catch (e0) {{}}
    iframe.style.height = docH + "px";
    var avail = Math.max(240, (host.clientWidth || window.innerWidth || A4W) - 16);
    var scale = Math.min(1, avail / A4W);
    iframe.style.transform = "scale(" + scale + ")";
    sizer.style.width = Math.round(A4W * scale) + "px";
    sizer.style.height = Math.round(docH * scale) + "px";
    expandParent(sizer.offsetHeight + 28);
  }}

  function fitImages() {{
    var avail = Math.max(240, (host.clientWidth || window.innerWidth || A4W) - 16);
    var scale = Math.min(1, avail / A4W);
    var total = 0;
    Array.prototype.forEach.call(sizer.querySelectorAll("img.kh-a4-page-img"), function (img) {{
      img.style.width = A4W + "px";
      img.style.transformOrigin = "top right";
      img.style.transform = "scale(" + scale + ")";
      var h = Math.round((img.naturalHeight || 1123) * scale);
      img.style.marginBottom = "12px";
      total += h + 12;
    }});
    sizer.style.width = Math.round(A4W * scale) + "px";
    sizer.style.height = Math.max(420, total) + "px";
    expandParent(sizer.offsetHeight + 28);
  }}

  if (HTML_DOC && String(HTML_DOC).trim()) {{
    var iframe = document.createElement("iframe");
    iframe.id = "khA4PreviewDoc";
    iframe.title = "معاينة الوثيقة A4";
    iframe.setAttribute("sandbox", "allow-scripts allow-same-origin allow-modals allow-popups");
    iframe.srcdoc = HTML_DOC;
    sizer.appendChild(iframe);
    iframe.addEventListener("load", function () {{
      fitFrame(iframe);
      setTimeout(function () {{ fitFrame(iframe); }}, 120);
      setTimeout(function () {{ fitFrame(iframe); }}, 400);
      try {{
        var idoc = iframe.contentDocument;
        if (idoc && window.ResizeObserver) {{
          new ResizeObserver(function () {{ fitFrame(iframe); }}).observe(idoc.documentElement);
        }}
      }} catch (e1) {{}}
    }});
    window.addEventListener("resize", function () {{ fitFrame(iframe); }});
    if (window.ResizeObserver) {{
      try {{ new ResizeObserver(function () {{ fitFrame(iframe); }}).observe(host); }} catch (e2) {{}}
    }}
  }} else if (PAGES.length) {{
    PAGES.forEach(function (b64) {{
      var img = document.createElement("img");
      img.className = "kh-a4-page-img";
      img.alt = "صفحة الوثيقة";
      img.src = "data:image/png;base64," + b64;
      img.addEventListener("load", fitImages);
      sizer.appendChild(img);
    }});
    window.addEventListener("resize", fitImages);
    if (window.ResizeObserver) {{
      try {{ new ResizeObserver(fitImages).observe(host); }} catch (e3) {{}}
    }}
    fitImages();
  }} else {{
    empty.hidden = false;
    expandParent(120);
  }}
}})();
</script>
</body>
</html>"""


def inject_print_portal(html_doc: str) -> str:
    """حقن سكربت البوابة وإعادة توجيه أزرار window.print إلى khafarPortalPrint."""
    html = str(html_doc or "")
    if not html.strip():
        return html
    # تجنّب الحقن المزدوج
    if "khafar-print-portal" in html and "__khafarPrintPortalInstalled" in html:
        return html
    html = re.sub(
        r"""onclick\s*=\s*(['"])\s*window\.print\s*\(\s*\)\s*\1""",
        'onclick="khafarPortalPrint(event)"',
        html,
        flags=re.IGNORECASE,
    )
    script = print_portal_script_tag()
    if re.search(r"</body\s*>", html, flags=re.IGNORECASE):
        return re.sub(r"</body\s*>", script + "</body>", html, count=1, flags=re.IGNORECASE)
    return html + script


