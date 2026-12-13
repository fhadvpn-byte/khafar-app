"""محرك طباعة وحدة السير على الصفحة الأم — نقرة متزامنة بدون نوافذ منبثقة."""
from __future__ import annotations

import base64

ENGINE_JS = r"""
(function () {
  if (window.__khSairIosEngine) return;
  window.__khSairIosEngine = true;

  var ROOT_ID = "kh-sair-a4-print-root";
  var BAR_ID = "kh-sair-print-actions";
  var CSS_ID = "kh-sair-a4-print-css";
  var SHARE_LABEL = "📲 مشاركة / حفظ ملف PDF (للآيفون وواتساب)";

  function isolationCss() {
    return [
      "@media screen {",
      "  #" + ROOT_ID + " { display: none !important; }",
      "}",
      "@media print {",
      "  html, body {",
      "    background: #FFFFFF !important;",
      "    margin: 0 !important;",
      "    padding: 0 !important;",
      "    height: auto !important;",
      "    min-height: 0 !important;",
      "    overflow: visible !important;",
      "  }",
      "  .stApp {",
      "    display: none !important;",
      "    visibility: hidden !important;",
      "    height: 0 !important;",
      "    max-height: 0 !important;",
      "    overflow: hidden !important;",
      "  }",
      "  body > *:not(#" + ROOT_ID + ") {",
      "    display: none !important;",
      "    height: 0 !important;",
      "    max-height: 0 !important;",
      "    overflow: hidden !important;",
      "  }",
      "  #" + ROOT_ID + " {",
      "    display: block !important;",
      "    visibility: visible !important;",
      "    position: static !important;",
      "    width: 100% !important;",
      "    margin: 0 !important;",
      "    padding: 0 !important;",
      "    background: #FFFFFF !important;",
      "    direction: rtl !important;",
      "  }",
      "  #" + ROOT_ID + ", #" + ROOT_ID + " * {",
      "    visibility: visible !important;",
      "  }",
      "  #" + ROOT_ID + " .a4-outer-sheet, #" + ROOT_ID + " .a4-sheet {",
      "    background: #FFFFFF !important;",
      "    page-break-inside: avoid !important;",
      "    break-inside: avoid !important;",
      "    page-break-after: avoid !important;",
      "    break-after: avoid !important;",
      "  }",
      "  #" + ROOT_ID + " .no-print, #" + ROOT_ID + " .toolbar, #" + BAR_ID + " {",
      "    display: none !important;",
      "  }",
      "}"
    ].join("\n");
  }

  function pingArchive() {
    try {
      if (window.matchMedia && window.matchMedia("print").matches) return;
    } catch (e0) {}
    if (window.__khSairArchiveSent) return;
    window.__khSairArchiveSent = true;
    setTimeout(function () { window.__khSairArchiveSent = false; }, 1800);
    try {
      var btn = document.querySelector('[class*="st-key-_sff_print_save_"] button');
      if (btn) btn.click();
    } catch (e1) {}
  }

  function armArchiveAfterPrint() {
    var done = false;
    function later() {
      if (done) return;
      try {
        if (window.matchMedia && window.matchMedia("print").matches) return;
      } catch (e2) {}
      done = true;
      pingArchive();
    }
    try { window.addEventListener("afterprint", later, { once: true }); } catch (e3) {}
  }

  window.khSairPrintNow = function (ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    if (ev && ev.stopPropagation) ev.stopPropagation();
    armArchiveAfterPrint();
    try { window.focus(); } catch (e0) {}
    try { window.print(); } catch (e1) {}
  };

  function loadScript(url) {
    return new Promise(function (resolve) {
      var found = document.querySelector('script[data-kh-src="' + url + '"]');
      if (found) { resolve(true); return; }
      var s = document.createElement("script");
      s.src = url;
      s.async = true;
      s.setAttribute("data-kh-src", url);
      s.onload = function () { resolve(true); };
      s.onerror = function () { resolve(false); };
      document.head.appendChild(s);
    });
  }

  function ensurePdfLibs() {
    var tasks = [];
    if (!(window.jspdf && window.jspdf.jsPDF) && !window.jsPDF) {
      tasks.push(loadScript("https://cdn.jsdelivr.net/npm/jspdf@2.5.1/dist/jspdf.umd.min.js"));
    }
    if (!window.html2canvas) {
      tasks.push(loadScript("https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js"));
    }
    return Promise.all(tasks);
  }

  function buildPdfBuffer() {
    var root = document.getElementById(ROOT_ID);
    if (!root) return Promise.reject(new Error("no-root"));
    return ensurePdfLibs().then(function () {
      if (!window.html2canvas) throw new Error("no-canvas");
      var stage = document.createElement("div");
      stage.setAttribute("dir", "rtl");
      stage.style.cssText = "position:fixed;left:-14000px;top:0;width:794px;background:#FFFFFF;pointer-events:none;";
      stage.innerHTML = root.innerHTML;
      document.body.appendChild(stage);
      var sheet = stage.querySelector(".a4-outer-sheet, .a4-sheet") || stage;
      sheet.style.zoom = "1";
      sheet.style.transform = "none";
      sheet.style.width = "794px";
      sheet.style.maxWidth = "794px";
      sheet.style.background = "#FFFFFF";
      return window.html2canvas(sheet, {
        scale: 2,
        useCORS: true,
        backgroundColor: "#FFFFFF",
        logging: false,
        windowWidth: 794
      }).then(function (cv) {
        try { stage.remove(); } catch (e0) {}
        var JsPdf = (window.jspdf && window.jspdf.jsPDF) || window.jsPDF;
        if (!JsPdf) throw new Error("no-pdf");
        var pdf = new JsPdf({ orientation: "portrait", unit: "mm", format: "a4", compress: true });
        var pageW = 210, pageH = 297, margin = 4;
        var maxW = pageW - margin * 2;
        var maxH = pageH - margin * 2;
        var cW = cv.width || 1588;
        var cH = cv.height || 2200;
        var ratio = cW / Math.max(1, cH);
        var drawW = maxW;
        var drawH = drawW / ratio;
        if (drawH > maxH) {
          drawH = maxH;
          drawW = drawH * ratio;
        }
        var x = (pageW - drawW) / 2;
        var y = (pageH - drawH) / 2;
        pdf.addImage(cv.toDataURL("image/jpeg", 0.92), "JPEG", x, y, drawW, drawH, undefined, "FAST");
        return pdf.output("arraybuffer");
      }).catch(function (err) {
        try { stage.remove(); } catch (e1) {}
        throw err;
      });
    });
  }

  function downloadPdf(ab, name) {
    var blob = new Blob([ab], { type: "application/pdf" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name || "محضر-السير.pdf";
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      try { URL.revokeObjectURL(a.href); a.remove(); } catch (e0) {}
    }, 2000);
  }

  function shareOrDownload(ab, name) {
    try {
      var file = new File([ab], name, { type: "application/pdf" });
      if (navigator.share && typeof navigator.canShare === "function" && navigator.canShare({ files: [file] })) {
        return navigator.share({ files: [file], title: String(name || "").replace(/\.pdf$/i, "") });
      }
    } catch (e0) {}
    downloadPdf(ab, name);
    return Promise.resolve("download");
  }

  function setShareLabel(text) {
    var btn = document.getElementById("khSairShareBtn");
    if (btn) btn.textContent = text;
  }

  window.khSairSharePdf = function (ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    if (ev && ev.stopPropagation) ev.stopPropagation();
    var key = window.__khSairDocKey || "";
    var name = window.__khSairPdfName || "محضر-السير.pdf";
    if (window.__khSairPdfAb && window.__khSairPdfKey === key) {
      shareOrDownload(window.__khSairPdfAb, name).then(function () {
        pingArchive();
      }).catch(function (err) {
        if (err && err.name === "AbortError") return;
        if (err && err.name === "NotAllowedError") {
          setShareLabel("📲 اضغط للمشاركة الآن");
          return;
        }
        downloadPdf(window.__khSairPdfAb, name);
        pingArchive();
      });
      return;
    }
    setShareLabel("جاري تجهيز ملف PDF...");
    buildPdfBuffer().then(function (ab) {
      window.__khSairPdfAb = ab;
      window.__khSairPdfKey = key;
      return shareOrDownload(ab, name);
    }).then(function () {
      setShareLabel(SHARE_LABEL);
      pingArchive();
    }).catch(function (err) {
      setShareLabel(SHARE_LABEL);
      if (err && err.name === "AbortError") return;
      if (err && err.name === "NotAllowedError" && window.__khSairPdfAb) {
        setShareLabel("📲 اضغط للمشاركة الآن");
        return;
      }
      if (window.__khSairPdfAb) {
        downloadPdf(window.__khSairPdfAb, name);
        pingArchive();
      }
    });
  };

  function warmPdf() {
    var key = window.__khSairDocKey || "";
    if (!key || (window.__khSairPdfAb && window.__khSairPdfKey === key)) return;
    if (window.__khSairWarming === key) return;
    window.__khSairWarming = key;
    buildPdfBuffer().then(function (ab) {
      if ((window.__khSairDocKey || "") !== key) return;
      window.__khSairPdfAb = ab;
      window.__khSairPdfKey = key;
    }).catch(function () {}).then(function () {
      if (window.__khSairWarming === key) window.__khSairWarming = "";
    });
  }

  function ensureBar() {
    var bar = document.getElementById(BAR_ID);
    if (bar) return bar;
    bar = document.createElement("div");
    bar.id = BAR_ID;
    bar.className = "no-print";
    bar.setAttribute("dir", "rtl");
    bar.style.cssText = "display:flex;gap:8px;align-items:stretch;box-sizing:border-box;padding:4px;direction:rtl;font-family:Tajawal,Cairo,Arial,sans-serif;background:transparent;";
    bar.innerHTML = ''
      + '<button type="button" id="khSairPrintBtn" style="flex:1.35;min-height:54px;border-radius:12px;border:2.5px solid #FACC15;cursor:pointer;font-family:inherit;font-size:15px;font-weight:900;color:#FFFFFF;background:linear-gradient(135deg,#059669 0%,#0E7A5B 100%);touch-action:manipulation;-webkit-tap-highlight-color:transparent;">🖨️ طباعة فورية (A4)</button>'
      + '<button type="button" id="khSairShareBtn" style="flex:1.15;min-height:54px;border-radius:12px;border:2px solid #EAB308;cursor:pointer;font-family:inherit;font-size:13px;font-weight:800;line-height:1.25;color:#FFFFFF;background:linear-gradient(135deg,#064E3B 0%,#0B5D46 100%);touch-action:manipulation;-webkit-tap-highlight-color:transparent;">'
      + SHARE_LABEL + "</button>";
    var printBtn = bar.querySelector("#khSairPrintBtn");
    var shareBtn = bar.querySelector("#khSairShareBtn");
    printBtn.addEventListener("click", function (ev) { window.khSairPrintNow(ev); });
    shareBtn.addEventListener("click", function (ev) { window.khSairSharePdf(ev); });
    return bar;
  }

  function placeBar(frame) {
    var bar = ensureBar();
    if (!frame || !frame.parentElement || !frame.isConnected) {
      bar.style.display = "none";
      return;
    }
    var host = frame.parentElement;
    host.style.position = "relative";
    if (bar.parentElement !== host) host.insertBefore(bar, frame);
    try {
      frame.style.pointerEvents = "none";
      frame.style.opacity = "0";
    } catch (ePtr) {}
    bar.style.display = "flex";
    bar.style.position = "absolute";
    bar.style.inset = "0";
    bar.style.width = "100%";
    bar.style.height = "100%";
    bar.style.zIndex = "20";
    bar.style.margin = "0";
  }

  window.khSairMount = function (opts) {
    opts = opts || {};
    var cssEl = document.getElementById(CSS_ID);
    if (!cssEl) {
      cssEl = document.createElement("style");
      cssEl.id = CSS_ID;
      document.head.appendChild(cssEl);
    }
    cssEl.textContent = String(opts.css || "") + "\n" + isolationCss();
    var root = document.getElementById(ROOT_ID);
    if (!root) {
      root = document.createElement("div");
      root.id = ROOT_ID;
      root.setAttribute("dir", "rtl");
      document.body.appendChild(root);
    }
    root.innerHTML = String(opts.areaHtml || "");
    window.__khSairPdfName = String(opts.fileName || "محضر-السير.pdf");
    window.__khSairDocKey = String(opts.docKey || window.__khSairPdfName);
    if (window.__khSairPdfKey !== window.__khSairDocKey) window.__khSairPdfAb = null;
    window.__khSairFrame = opts.frame || null;
    placeBar(opts.frame || null);
    setShareLabel(SHARE_LABEL);
    setTimeout(warmPdf, 60);
    return true;
  };

  if (!window.__khSairWatch) {
    window.__khSairWatch = setInterval(function () {
      var frame = window.__khSairFrame;
      if (frame && frame.isConnected) {
        placeBar(frame);
        return;
      }
      var bar = document.getElementById(BAR_ID);
      if (bar) bar.remove();
      var root = document.getElementById(ROOT_ID);
      if (root) root.remove();
    }, 800);
  }
})();
"""


def engine_b64() -> str:
    return base64.b64encode(ENGINE_JS.encode("utf-8")).decode("ascii")
