# -*- coding: utf-8 -*-
"""درع الحفظ التلقائي المحلي ضد انقطاع الشبكة — واجهة الشاشة فقط.

يحفظ مسودات بوابتي الحوادث والسير في localStorage وIndexedDB
باسم النموذج وعنوان الحقل العربي، دون الاعتماد على معرّف جلسة Streamlit.
"""
from __future__ import annotations

import html
import json

import streamlit as st
import streamlit.components.v1 as components

_SHIELD_BOOT_FLAG = "_khafar_draft_shield_booted"

_SCREEN_CSS = r"""
@media screen {
  #khafar-draft-shield-ctx {
    display: none !important;
    height: 0 !important;
    overflow: hidden !important;
  }
  #khafar-net-shield-bar.compact-status-bar {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    z-index: 999990 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    min-height: 30px !important;
    padding: 5px 12px !important;
    margin: 0 !important;
    border: 0 !important;
    border-bottom: 1px solid rgba(6, 78, 59, 0.18) !important;
    background: #F4F7F5 !important;
    color: #064E3B !important;
    font-family: 'Cairo', Tahoma, sans-serif !important;
    font-size: 12.5px !important;
    font-weight: 700 !important;
    line-height: 1.45 !important;
    direction: rtl !important;
    text-align: center !important;
    box-shadow: none !important;
    pointer-events: none !important;
  }
  #khafar-net-shield-bar.compact-status-bar.is-offline {
    background: #FFF7ED !important;
    color: #9A3412 !important;
    border-bottom-color: #FDBA74 !important;
    font-weight: 800 !important;
  }
  #khafar-draft-restore-bar.compact-status-bar {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 8px !important;
    direction: rtl !important;
    text-align: right !important;
    background: #ECFDF5 !important;
    color: #064E3B !important;
    border: 1.5px solid #047857 !important;
    border-radius: 12px !important;
    padding: 10px 12px !important;
    margin: 8px 0 12px 0 !important;
    font-family: 'Cairo', Tahoma, sans-serif !important;
    font-weight: 800 !important;
    font-size: 14px !important;
    line-height: 1.6 !important;
    box-shadow: 0 6px 16px rgba(6, 78, 59, 0.08) !important;
    position: relative !important;
    z-index: 20 !important;
  }
  #khafar-draft-restore-bar .khafar-draft-restore-actions {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 8px !important;
  }
  #khafar-draft-restore-bar button {
    appearance: none !important;
    border-radius: 10px !important;
    border: 1.5px solid #047857 !important;
    background: #047857 !important;
    color: #FFFFFF !important;
    font-family: inherit !important;
    font-weight: 800 !important;
    font-size: 13px !important;
    padding: 7px 12px !important;
    cursor: pointer !important;
  }
  #khafar-draft-restore-bar button.khafar-draft-clear {
    background: #FFFFFF !important;
    color: #9A3412 !important;
    border-color: #FDBA74 !important;
  }
  html body .stApp {
    padding-top: max(46px, calc(42px + env(safe-area-inset-top, 0px))) !important;
  }
}
"""

_SHIELD_JS = r"""
(function () {
  function hostWin() {
    try {
      if (window.parent && window.parent.document && window.parent.document.body) {
        return window.parent;
      }
    } catch (eParent) {}
    return window;
  }

  var root = hostWin();
  var doc = root.document;
  var STORE_PREFIX = "khafar_draft_shield::";
  var LAST_FORM_KEY = "khafar_draft_shield_last_form";
  var RESTORE_JOB_KEY = "khafar_draft_shield_restore_job";
  var DB_NAME = "khafar_draft_shield";
  var DB_STORE = "drafts";
  var ONLINE_TEXT = "🟢 متصل — الحفظ التلقائي نشط";
  var OFFLINE_TEXT = "⚠️ انقطعت الشبكة — جميع بياناتك محفوظة محلياً في جهازك ولن تضيع، بانتظار عودة الإشارة";

  function safeParse(raw) {
    try { return raw ? JSON.parse(raw) : null; } catch (e) { return null; }
  }

  function normalizeText(value) {
    return String(value || "").replace(/\s+/g, " ").trim();
  }

  function readCtx() {
    var node = doc.getElementById("khafar-draft-shield-ctx");
    var formName = "";
    var gate = "";
    var capture = false;
    if (node) {
      formName = normalizeText(node.getAttribute("data-form") || "");
      gate = normalizeText(node.getAttribute("data-gate") || "");
      capture = String(node.getAttribute("data-capture") || "") === "1";
    }
    if (!formName) {
      var titleNode = doc.querySelector(".khafar-form-header-title, .sec-heading-green, .khafar-field-gates-title");
      if (titleNode) formName = normalizeText(titleNode.textContent || "");
    }
    if (!formName) {
      try { formName = normalizeText(root.localStorage.getItem(LAST_FORM_KEY) || ""); } catch (eLast) {}
    }
    return { formName: formName, gate: gate, capture: capture };
  }

  function plantCss() {
    try {
      if (!doc.head) return;
      var styleEl = doc.getElementById("khafar-draft-shield-css");
      if (!styleEl) {
        styleEl = doc.createElement("style");
        styleEl.id = "khafar-draft-shield-css";
        doc.head.appendChild(styleEl);
      }
      styleEl.textContent = CSS_TEXT;
    } catch (eCss) {}
  }

  function ensureStatusBar() {
    var bar = doc.getElementById("khafar-net-shield-bar");
    if (!bar) {
      bar = doc.createElement("div");
      bar.id = "khafar-net-shield-bar";
      bar.className = "compact-status-bar";
      bar.setAttribute("role", "status");
      bar.setAttribute("aria-live", "polite");
      (doc.body || doc.documentElement).appendChild(bar);
    }
    return bar;
  }

  function setOnlineState(isOnline) {
    var bar = ensureStatusBar();
    if (isOnline) {
      bar.classList.remove("is-offline");
      bar.textContent = ONLINE_TEXT;
    } else {
      bar.classList.add("is-offline");
      bar.textContent = OFFLINE_TEXT;
    }
    try { root.__KHAFAR_DRAFT_SHIELD_ONLINE__ = !!isOnline; } catch (eFlag) {}
  }

  function socketsLookDown() {
    var list = root.__KHAFAR_DRAFT_SHIELD_SOCKETS__ || [];
    if (!list.length) return false;
    var act = list.filter(function(s){ return s && (s.readyState === 0 || s.readyState === 1); });
    if (act.length) { root.__KHAFAR_DRAFT_SHIELD_SOCKETS__ = act; return false; }
    return streamlitLooksDisconnected();
  }

  function streamlitLooksDisconnected() {
    try {
      var bodyText = String((doc.body && doc.body.innerText) || "");
      if (/Connection error|Trying to reconnect|Please wait|Disconnected/i.test(bodyText)) {
        if (/reconnect|Connection error|Disconnected/i.test(bodyText)) return true;
      }
    } catch (eTxt) {}
    return false;
  }

  function refreshNetworkState() {
    var online = true;
    try { if (root.navigator && root.navigator.onLine === false) online = false; } catch (eNav) {}
    if (online && socketsLookDown()) online = false;
    if (online && streamlitLooksDisconnected()) online = false;
    setOnlineState(online);
    if (online) maybeShowRestoreBar();
  }

  function wrapWebSocket(win) {
    try {
      if (!win || win.__KHAFAR_DRAFT_SHIELD_WS__) return;
      var Orig = win.WebSocket;
      if (!Orig) return;
      win.__KHAFAR_DRAFT_SHIELD_WS__ = true;
      if (!win.__KHAFAR_DRAFT_SHIELD_SOCKETS__) win.__KHAFAR_DRAFT_SHIELD_SOCKETS__ = [];
      function Wrapped(url, protocols) {
        var ws = (protocols === undefined) ? new Orig(url) : new Orig(url, protocols);
        try {
          var href = String(url || "");
          if (!href || /_stcore|stream|websocket/i.test(href) || href.indexOf(win.location.host) >= 0) {
            win.__KHAFAR_DRAFT_SHIELD_SOCKETS__.push(ws);
            ws.addEventListener("open", refreshNetworkState);
            ws.addEventListener("close", refreshNetworkState);
            ws.addEventListener("error", refreshNetworkState);
          }
        } catch (eSock) {}
        return ws;
      }
      Wrapped.prototype = Orig.prototype;
      Wrapped.CONNECTING = Orig.CONNECTING;
      Wrapped.OPEN = Orig.OPEN;
      Wrapped.CLOSING = Orig.CLOSING;
      Wrapped.CLOSED = Orig.CLOSED;
      win.WebSocket = Wrapped;
    } catch (eWrap) {}
  }

  function openDb() {
    return new Promise(function (resolve) {
      try {
        if (!root.indexedDB) { resolve(null); return; }
        var req = root.indexedDB.open(DB_NAME, 1);
        req.onupgradeneeded = function () {
          var db = req.result;
          if (!db.objectStoreNames.contains(DB_STORE)) db.createObjectStore(DB_STORE);
        };
        req.onsuccess = function () { resolve(req.result); };
        req.onerror = function () { resolve(null); };
      } catch (eDb) { resolve(null); }
    });
  }

  function idbPut(formName, payload) {
    return openDb().then(function (db) {
      if (!db || !formName) return;
      return new Promise(function (resolve) {
        try {
          var tx = db.transaction(DB_STORE, "readwrite");
          tx.objectStore(DB_STORE).put(payload, formName);
          tx.oncomplete = function () { resolve(); };
          tx.onerror = function () { resolve(); };
        } catch (ePut) { resolve(); }
      });
    });
  }

  function idbGet(formName) {
    return openDb().then(function (db) {
      if (!db || !formName) return null;
      return new Promise(function (resolve) {
        try {
          var tx = db.transaction(DB_STORE, "readonly");
          var req = tx.objectStore(DB_STORE).get(formName);
          req.onsuccess = function () { resolve(req.result || null); };
          req.onerror = function () { resolve(null); };
        } catch (eGet) { resolve(null); }
      });
    });
  }

  function idbDel(formName) {
    return openDb().then(function (db) {
      if (!db || !formName) return;
      return new Promise(function (resolve) {
        try {
          var tx = db.transaction(DB_STORE, "readwrite");
          tx.objectStore(DB_STORE).delete(formName);
          tx.oncomplete = function () { resolve(); };
          tx.onerror = function () { resolve(); };
        } catch (eDel) { resolve(); }
      });
    });
  }

  function localKey(formName) {
    return STORE_PREFIX + String(formName || "");
  }

  function readLocalDraft(formName) {
    try { return safeParse(root.localStorage.getItem(localKey(formName))); } catch (e) { return null; }
  }

  function writeLocalDraft(formName, payload) {
    try { root.localStorage.setItem(localKey(formName), JSON.stringify(payload)); } catch (e) {}
    try { root.localStorage.setItem(LAST_FORM_KEY, formName); } catch (e2) {}
  }

  function deleteDraft(formName) {
    try { root.localStorage.removeItem(localKey(formName)); } catch (e) {}
    return idbDel(formName);
  }

  function loadDraft(formName) {
    return idbGet(formName).then(function (idbVal) {
      if (idbVal && idbVal.fields) return idbVal;
      return readLocalDraft(formName);
    });
  }

  function draftHasContent(draft) {
    if (!draft || !draft.fields) return false;
    var keys = Object.keys(draft.fields);
    for (var i = 0; i < keys.length; i++) {
      var item = draft.fields[keys[i]] || {};
      if (item.kind === "checkbox" || item.kind === "radio" || item.kind === "select") continue;
      var val = item.value;
      if (Array.isArray(val) && val.length) return true;
      if (normalizeText(val)) return true;
    }
    return false;
  }

  function inPrintSurface(el) {
    try {
      return !!(el && el.closest && el.closest("#a4Sheet, .a4-sheet, .a4-paper, .a4-page-frame, .khafar-print-portal"));
    } catch (e) { return false; }
  }

  function widgetRoot(el) {
    if (!el || !el.closest) return null;
    return el.closest(
      '[data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"],' +
      '[data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"],' +
      '[data-testid="stTimeInput"], [data-testid="stRadio"], [data-testid="stCheckbox"],' +
      '[data-testid="stSlider"], .stTextInput, .stTextArea, .stSelectbox, .stMultiSelect, .stRadio, .stCheckbox'
    );
  }

  function arabicLabel(el) {
    var rootW = widgetRoot(el);
    if (rootW) {
      var lab = rootW.querySelector('[data-testid="stWidgetLabel"], label');
      if (lab) {
        var txt = normalizeText(lab.innerText || lab.textContent || "");
        if (txt) return txt;
      }
    }
    return normalizeText(
      (el && (el.getAttribute("aria-label") || el.getAttribute("placeholder") || el.name)) || ""
    );
  }

  function uniqueLabel(base, used) {
    var label = base || "حقل بدون عنوان";
    if (!used[label]) {
      used[label] = 1;
      return label;
    }
    used[label] += 1;
    return label + " · " + used[label];
  }

  function fieldKind(el, rootW) {
    var testId = rootW ? String(rootW.getAttribute("data-testid") || "") : "";
    if (testId === "stTextArea" || (el && el.tagName === "TEXTAREA")) return "textarea";
    if (testId === "stMultiSelect") return "multiselect";
    if (testId === "stSelectbox") return "select";
    if (testId === "stRadio") return "radio";
    if (testId === "stCheckbox") return "checkbox";
    return "text";
  }

  function readWidgetValue(rootW, el, kind) {
    if (kind === "multiselect") {
      var chips = rootW.querySelectorAll('[aria-label="Selected values"] span, [data-baseweb="tag"] span');
      var vals = [];
      for (var i = 0; i < chips.length; i++) {
        var t = normalizeText(chips[i].textContent || "");
        if (t && vals.indexOf(t) < 0) vals.push(t);
      }
      return vals;
    }
    if (kind === "select") {
      var shown = rootW.querySelector('[data-baseweb="select"] [class*="value"], [data-baseweb="select"] span, [role="combobox"]');
      return normalizeText((shown && (shown.textContent || shown.value)) || (el && el.value) || "");
    }
    if (kind === "radio") {
      var checked = rootW.querySelector('input[type="radio"]:checked');
      if (!checked) return "";
      var lab = checked.closest("label");
      return normalizeText((lab && lab.textContent) || checked.value || "");
    }
    if (kind === "checkbox") {
      var box = rootW.querySelector('input[type="checkbox"]') || el;
      return !!(box && box.checked);
    }
    return el ? String(el.value || "") : "";
  }

  function collectFields() {
    var used = {};
    var fields = {};
    var widgets = doc.querySelectorAll(
      '[data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"],' +
      '[data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"],' +
      '[data-testid="stTimeInput"], [data-testid="stRadio"], [data-testid="stCheckbox"]'
    );
    for (var i = 0; i < widgets.length; i++) {
      var rootW = widgets[i];
      if (inPrintSurface(rootW)) continue;
      var el = rootW.querySelector("textarea, input, [role='combobox']") || rootW;
      if (!el) continue;
      var typeAttr = String(el.getAttribute("type") || "").toLowerCase();
      if (typeAttr === "password" || typeAttr === "file" || typeAttr === "hidden") continue;
      var label = uniqueLabel(arabicLabel(el), used);
      var kind = fieldKind(el, rootW);
      fields[label] = { kind: kind, value: readWidgetValue(rootW, el, kind) };
    }
    return fields;
  }

  function persistNow() {
    if (root.__KHAFAR_DRAFT_SHIELD_RESTORING__) return;
    var ctx = readCtx();
    if (!ctx.capture || !ctx.formName) return;
    var payload = {
      formName: ctx.formName,
      gate: ctx.gate,
      savedAt: Date.now(),
      fields: collectFields()
    };
    writeLocalDraft(ctx.formName, payload);
    idbPut(ctx.formName, payload);
  }

  function nativeSetValue(el, value, fireEvents) {
    if (!el) return;
    var proto = (el.tagName === "TEXTAREA")
      ? root.HTMLTextAreaElement.prototype
      : root.HTMLInputElement.prototype;
    var desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && desc.set) desc.set.call(el, value);
    else el.value = value;
    if (fireEvents === false) return;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
  }

  function clickOptionByText(wanted) {
    var needle = normalizeText(wanted);
    if (!needle) return false;
    var opts = doc.querySelectorAll('[role="option"], li[role="option"], div[role="option"]');
    for (var i = 0; i < opts.length; i++) {
      if (normalizeText(opts[i].textContent || "") === needle) {
        opts[i].click();
        return true;
      }
    }
    return false;
  }

  function restoreSelectLike(rootW, wanted, multi) {
    return new Promise(function (resolve) {
      try {
        var opener = rootW.querySelector('[data-baseweb="select"], [role="combobox"], input');
        if (opener) opener.click();
      } catch (eOpen) {}
      root.setTimeout(function () {
        try {
          if (multi && Array.isArray(wanted)) {
            for (var i = 0; i < wanted.length; i++) clickOptionByText(wanted[i]);
          } else {
            clickOptionByText(wanted);
          }
        } catch (eClick) {}
        resolve();
      }, 180);
    });
  }

  function restoreRadio(rootW, wanted) {
    var needle = normalizeText(wanted);
    var labels = rootW.querySelectorAll("label");
    for (var i = 0; i < labels.length; i++) {
      if (normalizeText(labels[i].textContent || "") === needle) {
        var inp = labels[i].querySelector("input") || labels[i];
        inp.click();
        return;
      }
    }
  }

  function restoreCheckbox(rootW, wanted) {
    var box = rootW.querySelector('input[type="checkbox"]');
    if (!box) return;
    if (!!box.checked !== !!wanted) box.click();
  }

  function widgetMap() {
    var used = {};
    var map = {};
    var widgets = doc.querySelectorAll(
      '[data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"],' +
      '[data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"],' +
      '[data-testid="stTimeInput"], [data-testid="stRadio"], [data-testid="stCheckbox"]'
    );
    for (var i = 0; i < widgets.length; i++) {
      var rootW = widgets[i];
      if (inPrintSurface(rootW)) continue;
      var el = rootW.querySelector("textarea, input, [role='combobox']") || rootW;
      var typeAttr = String((el && el.getAttribute("type")) || "").toLowerCase();
      if (typeAttr === "password" || typeAttr === "file" || typeAttr === "hidden") continue;
      var label = uniqueLabel(arabicLabel(el), used);
      map[label] = { root: rootW, el: el, kind: fieldKind(el, rootW) };
    }
    return map;
  }

  function saveRestoreJob(job) {
    try { root.sessionStorage.setItem(RESTORE_JOB_KEY, JSON.stringify(job)); } catch (e) {}
  }

  function readRestoreJob() {
    try { return safeParse(root.sessionStorage.getItem(RESTORE_JOB_KEY)); } catch (e) { return null; }
  }

  function clearRestoreJob() {
    try { root.sessionStorage.removeItem(RESTORE_JOB_KEY); } catch (e) {}
  }

  function restoreDraft(draft) {
    if (!draft || !draft.fields) return;
    if (root.__KHAFAR_DRAFT_SHIELD_RESTORING__) return;
    root.__KHAFAR_DRAFT_SHIELD_RESTORING__ = true;
    var map = widgetMap();
    var labels = Object.keys(draft.fields);
    var index = 0;
    function restoreNext() {
      if (index >= labels.length) {
        root.__KHAFAR_DRAFT_SHIELD_RESTORING__ = false;
        persistNow();
        hideRestoreBar();
        return;
      }
      var label = labels[index++];
      var item = draft.fields[label] || {};
      var target = map[label];
      var waitMs = 220;
      try {
        if (target && (target.kind === "text" || target.kind === "textarea")) {
          nativeSetValue(target.el, item.value == null ? "" : String(item.value), true);
        } else if (target && target.kind === "select") {
          waitMs = 280;
          restoreSelectLike(target.root, item.value, false).then(function () {
            root.setTimeout(restoreNext, waitMs);
          });
          return;
        } else if (target && target.kind === "multiselect") {
          waitMs = 280;
          restoreSelectLike(target.root, item.value, true).then(function () {
            root.setTimeout(restoreNext, waitMs);
          });
          return;
        } else if (target && target.kind === "radio") {
          restoreRadio(target.root, item.value);
        } else if (target && target.kind === "checkbox") {
          restoreCheckbox(target.root, item.value);
        }
      } catch (eRestore) {}
      root.setTimeout(restoreNext, waitMs);
    }
    restoreNext();
  }

  function hideRestoreBar() {
    var bar = doc.getElementById("khafar-draft-restore-bar");
    if (bar && bar.parentNode) bar.parentNode.removeChild(bar);
  }

  function formAnchor() {
    return doc.querySelector(".khafar-form-header-card, .sec-heading-green, .hero-shift-card, [data-testid='stMainBlockContainer'], .block-container");
  }

  function showRestoreBar(formName) {
    if (doc.getElementById("khafar-draft-restore-bar")) return;
    var bar = doc.createElement("div");
    bar.id = "khafar-draft-restore-bar";
    bar.className = "compact-status-bar";
    bar.innerHTML = '<div>🔄 استعادة العمل المحفوظ قبل انقطاع الشبكة</div>' +
      '<div class="khafar-draft-restore-actions">' +
      '<button type="button" class="khafar-draft-restore-go">🔄 استعادة العمل المحفوظ قبل انقطاع الشبكة</button>' +
      '<button type="button" class="khafar-draft-clear">مسح المسودة</button>' +
      "</div>";
    var goBtn = bar.querySelector(".khafar-draft-restore-go");
    var clearBtn = bar.querySelector(".khafar-draft-clear");
    goBtn.addEventListener("click", function () {
      loadDraft(formName).then(function (draft) {
        if (!draftHasContent(draft)) return;
        saveRestoreJob({ formName: formName, pending: true });
        restoreDraft(draft);
        clearRestoreJob();
      });
    });
    clearBtn.addEventListener("click", function () {
      deleteDraft(formName).then(function () {
        hideRestoreBar();
        clearRestoreJob();
      });
    });
    var anchor = formAnchor();
    if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(bar, anchor);
    else (doc.body || doc.documentElement).appendChild(bar);
  }

  function maybeShowRestoreBar() {
    var ctx = readCtx();
    if (!ctx.capture || !ctx.formName) {
      hideRestoreBar();
      return;
    }
    loadDraft(ctx.formName).then(function (draft) {
      if (draftHasContent(draft)) showRestoreBar(ctx.formName);
      else hideRestoreBar();
    });
  }

  function onFieldEvent(ev) {
    var t = ev && ev.target;
    if (!t) return;
    if (inPrintSurface(t)) return;
    var tag = String(t.tagName || "").toUpperCase();
    var role = String(t.getAttribute && t.getAttribute("role") || "");
    var isField = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || role === "combobox" || role === "option" || role === "radio" || role === "checkbox";
    if (!isField && !(t.closest && t.closest('[data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stRadio"], [data-testid="stCheckbox"]'))) {
      return;
    }
    persistNow();
  }

  function bindListeners() {
    if (root.__KHAFAR_DRAFT_SHIELD_BOUND__) return;
    root.__KHAFAR_DRAFT_SHIELD_BOUND__ = true;
    doc.addEventListener("input", onFieldEvent, true);
    doc.addEventListener("change", onFieldEvent, true);
    doc.addEventListener("click", function (ev) {
      var t = ev && ev.target;
      if (!t || !t.closest) return;
      var btn = t.closest("button");
      if (btn) {
        var btxt = normalizeText(btn.innerText || btn.textContent || "");
        if (/(حفظ.*(الأرشيف|وتفريغ)|بدء محضر|رقم جديد|تفريغ النموذج)/.test(btxt)) {
          var cNow = readCtx();
          if (cNow.formName) { deleteDraft(cNow.formName); hideRestoreBar(); clearRestoreJob(); }
          return;
        }
      }
      if (t.closest('[data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stRadio"], [data-testid="stCheckbox"], [role="option"]')) {
        root.setTimeout(persistNow, 40);
      }
    }, true);
    root.addEventListener("online", refreshNetworkState);
    root.addEventListener("offline", refreshNetworkState);
    root.addEventListener("pageshow", function () {
      refreshNetworkState();
      maybeShowRestoreBar();
    });
    try {
      var obsTimer = 0;
      var obs = new MutationObserver(function () {
        if (obsTimer) return;
        obsTimer = root.setTimeout(function () {
          obsTimer = 0;
          if (!doc.getElementById("khafar-net-shield-bar")) ensureStatusBar();
          maybeShowRestoreBar();
        }, 220);
      });
      obs.observe(doc.documentElement, { childList: true, subtree: true });
      root.__KHAFAR_DRAFT_SHIELD_OBS__ = obs;
    } catch (eObs) {}
    root.setInterval(refreshNetworkState, 2500);
  }

  var CSS_TEXT = root.__KHAFAR_DRAFT_SHIELD_CSS__ || "";

  wrapWebSocket(root);
  try { wrapWebSocket(window); } catch (eSelf) {}
  plantCss();
  ensureStatusBar();
  bindListeners();
  refreshNetworkState();
  maybeShowRestoreBar();

  var pendingJob = readRestoreJob();
  if (pendingJob && pendingJob.pending && pendingJob.formName) {
    loadDraft(pendingJob.formName).then(function (draft) {
      if (draftHasContent(draft)) restoreDraft(draft);
      clearRestoreJob();
    });
  }

  root.__KHAFAR_DRAFT_SHIELD__ = {
    refresh: function () {
      plantCss();
      refreshNetworkState();
      maybeShowRestoreBar();
    }
  };
})();
"""


def _inject_html(markup: str) -> None:
    """شغّل سكربت الدرع داخل إطار مخفي ثم احقنه في window.parent."""
    components.html(markup, height=0, scrolling=False)


def boot_draft_shield() -> None:
    """يزرع درع الشبكة والحفظ المحلي مبكراً على نافذة الشاشة."""
    css_json = json.dumps(_SCREEN_CSS)
    boot = (
        "<style id=\"khafar-draft-shield-boot-css\">"
        + _SCREEN_CSS
        + "</style>"
        + "<script>\n"
        + "try { window.__KHAFAR_DRAFT_SHIELD_CSS__ = "
        + css_json
        + "; if (window.parent) window.parent.__KHAFAR_DRAFT_SHIELD_CSS__ = "
        + css_json
        + "; } catch (e) {}\n"
        + _SHIELD_JS
        + "\n</script>"
    )
    _inject_html(boot)
    st.session_state[_SHIELD_BOOT_FLAG] = True


def sync_draft_shield_context(*, form_name: str = "", gate: str = "", capture: bool = False) -> None:
    """يحدّث اسم النموذج الحالي ويعيد إظهار شريط الاستعادة عند وجود مسودة."""
    if not st.session_state.get(_SHIELD_BOOT_FLAG):
        boot_draft_shield()
    form_attr = html.escape(str(form_name or ""), quote=True)
    gate_attr = html.escape(str(gate or ""), quote=True)
    capture_attr = "1" if capture else "0"
    marker = (
        '<div id="khafar-draft-shield-ctx" class="compact-status-bar"'
        f' data-form="{form_attr}"'
        f' data-gate="{gate_attr}"'
        f' data-capture="{capture_attr}"></div>'
    )
    try:
        st.markdown(marker, unsafe_allow_html=True)
    except Exception:
        pass
    boot = (
        "<script>\n"
        "(function(){\n"
        "  try {\n"
        "    var root = window.parent && window.parent.document ? window.parent : window;\n"
        "    var doc = root.document;\n"
        "    var node = doc.getElementById('khafar-draft-shield-ctx');\n"
        "    if (!node) {\n"
        "      node = doc.createElement('div');\n"
        "      node.id = 'khafar-draft-shield-ctx';\n"
        "      node.className = 'compact-status-bar';\n"
        "      (doc.body || doc.documentElement).appendChild(node);\n"
        "    }\n"
        f"    node.setAttribute('data-form', {json.dumps(str(form_name or ''))});\n"
        f"    node.setAttribute('data-gate', {json.dumps(str(gate or ''))});\n"
        f"    node.setAttribute('data-capture', {json.dumps(capture_attr)});\n"
        "    if (root.__KHAFAR_DRAFT_SHIELD__ && root.__KHAFAR_DRAFT_SHIELD__.refresh) {\n"
        "      root.__KHAFAR_DRAFT_SHIELD__.refresh();\n"
        "    }\n"
        "  } catch (e) {}\n"
        "})();\n"
        "</script>"
    )
    _inject_html(boot)


def resolve_field_gate_context(
    *,
    nav_tab: str,
    gate: str,
    opened_form_id: str | None,
    form_title: str = "",
    sair_tool: str = "",
    sair_tool_title: str = "",
) -> tuple[str, str, bool]:
    """يحدد اسم النموذج والبوابة دون الاعتماد على معرّف جلسة المتصفح."""
    if str(nav_tab or "") != "النماذج الميدانية":
        return "", "", False
    gate_now = str(gate or "").strip()
    if gate_now not in ("الحوادث", "السير"):
        return "", "", False
    if opened_form_id:
        title = str(form_title or opened_form_id).strip()
        return title, gate_now, True
    if gate_now == "السير":
        if str(sair_tool or "").strip():
            return str(sair_tool_title or sair_tool).strip(), gate_now, True
        return "منظومة أعمال ومحاضر قسم السير الميدانية", gate_now, True
    return "بوابة وحدة الحوادث", gate_now, True
