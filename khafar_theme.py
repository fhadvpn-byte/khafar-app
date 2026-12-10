from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-clean-emerald-white">
@media screen {
    /* 1) Pure White Page Background */
    html:not(#_k1),
    html:not(#_k1) body:not(#_k2),
    html:not(#_k1) body:not(#_k2) .stApp,
    html:not(#_k1) body:not(#_k2) [data-testid="stAppViewContainer"],
    html:not(#_k1) body:not(#_k2) [data-testid="stAppViewContainer"] > .main,
    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"],
    html:not(#_k1) body:not(#_k2) [data-testid="stBottom"],
    html:not(#_k1) body:not(#_k2) [data-testid="stBottom"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        background-image: none !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"] :is(button, svg),
    html:not(#_k1) body:not(#_k2) [data-testid="stToolbar"] * {
        color: #064E3B !important;
        fill: #064E3B !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"],
    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"] > div {
        background: #F8FAF9 !important;
        background-image: none !important;
        border-left: 2px solid #EAB308 !important;
    }

    html:not(#_k1) body:not(#_k2) .stApp {
        color: #064E3B !important;
    }

    /* 2) Plain Root Markdown Headings/Paragraphs on White Page ONLY (NEVER touches inner elements of green HTML cards!) */
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > :is(h1, h2, h3, h4, h5, h6, p, ul, ol, blockquote, small):not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > :is(h1, h2, h3, h4, h5, h6, p, ul, ol, blockquote, small):not([class]):not([style*="background" i]) :is(strong, b, em, i, small, code, li, span:not([class]):not([style*="background" i])),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > div:not([class]):not([style*="background" i]) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
        opacity: 1 !important;
    }

    /* Translucent inline boxes -> Solid Official Emerald & Gold (keeps all inner White & Gold text crisp!) */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] :is([style*="rgba(255, 255, 255, 0.0"], [style*="rgba(255,255,255,0.0"], [style*="rgba(255, 255, 255, 0.1"], [style*="rgba(255,255,255,0.1"], [style*="rgba(0, 0, 0, 0."], [style*="rgba(0,0,0,0."]) {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border-color: #EAB308 !important;
        color: #FFFFFF !important;
    }

    html:not(#_k1) body:not(#_k2) iframe[title*="mobile_uploader"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        background-color: #064E3B !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdownContainer'] > :is(.hint, .khafar-splash-title, .ok, .title):not([style*='background' i]) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.khafar-splash-bar, .khafar-splash-scan, .wrap) {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(6, 78, 59, 0.14) !important;
    }

    /* 3) Form Field Labels, Radio Title (وسيلة التوثيق المعتمدة) & Captions: Transparent BG + Crisp Dark-Green Text */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"] > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] > label,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] > [data-testid="stWidgetLabel"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"], [data-testid="stTimeInput"], [data-testid="stFileUploader"]) > label {
        background: transparent !important;
        background-color: transparent !important;
        background-image: none !important;
        border: none !important;
        box-shadow: none !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]) * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 700 !important;
        opacity: 1 !important;
        text-shadow: none !important;
    }

    /* Radio Verification Options */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] {
        background: transparent !important;
        background-image: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label {
        background: #F8FAF9 !important;
        background-image: none !important;
        border: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        margin-bottom: 6px !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, #064E3B 0%, #0E7A5B 100%) !important;
        border: 2.5px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    /* 4) Clean White Inputs, Disabled Fields, Selectboxes & Dropdowns */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInput"], [data-testid="stSelectbox"], [data-testid="stNumberInput"], [data-testid="stTextArea"]) * {
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stTextInputRootElement"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stNumberInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stDateInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stTimeInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="textarea"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
        box-shadow: 0 1px 4px rgba(6, 78, 59, 0.08) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stTextInputRootElement"] :is([data-baseweb="input"], [data-baseweb="base-input"]) {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInputRootElement"], [data-baseweb="textarea"], [data-baseweb="select"] > div):focus-within {
        border: 2px solid #EAB308 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.24) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(input, input:disabled, textarea, textarea:disabled, [data-baseweb="select"] span, [data-baseweb="select"] div) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        caret-color: #0B5D46 !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(input::placeholder, textarea::placeholder) {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.82 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-baseweb="input"], [data-baseweb="select"]) svg {
        fill: #064E3B !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-baseweb="popover"] div, ul[role="listbox"], li[role="option"], li[role="option"] *) {
        background-color: #FFFFFF !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(li[role="option"]:hover, li[role="option"][aria-selected="true"], li[role="option"]:hover *, li[role="option"][aria-selected="true"] *) {
        background-color: #FEF9C3 !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    /* 5) ALL Buttons, Tabs, Expanders & Metrics = Official Emerald Green + Gold Frame + Pure White Text */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button, div.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="baseButton-secondary"], [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button, [data-testid="stPopoverButton"], [data-testid="stLinkButton"] a, [data-testid="stFileUploaderDropzone"] button, [data-testid="stNumberInput"] button) {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 10px rgba(11, 93, 70, 0.16) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button[kind="primary"], div.stButton button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="baseButton-primary"]) {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.32), 0 4px 14px rgba(5, 150, 105, 0.25) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button, div.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"], [data-testid="baseButton-secondary"], [data-testid="baseButton-primary"], [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button, [data-testid="stPopoverButton"], [data-testid="stLinkButton"] a, [data-testid="stFileUploaderDropzone"] button, [data-testid="stNumberInput"] button) * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        border: 2.5px solid #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] {
        background: #FFFFFF !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary * {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FACC15 !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stExpanderDetails"], [data-testid="stPopoverBody"]) {
        background: #FFFFFF !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stAlert"] {
        background-color: #ECFDF5 !important;
        border: 1.5px solid #0E7A5B !important;
        border-radius: 10px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stAlert"] * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table th {
        background: #0B5D46 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table td {
        background: #FFFFFF !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        border-bottom: 1px solid #D1FAE5 !important;
    }

    /* === 6) Category Icons Exact Contrast & Anti-Fade Fix === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stVerticalBlockBorderWrapper'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stVerticalBlockBorderWrapper'] [data-testid='stColumn'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stVerticalBlockBorderWrapper'] [data-testid='column'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stVerticalBlockBorderWrapper'] [data-testid='stElementContainer'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stVerticalBlockBorderWrapper'] .element-container {
        opacity: 1 !important;
        filter: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stAppViewContainer'] [data-testid='stMain'] button:not([data-baseweb='tab']):not([data-baseweb='input'] button):not([data-baseweb='select'] button) {
        --text-color: #FFFFFF !important;
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
        filter: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stAppViewContainer'] [data-testid='stMain'] :is(button[kind='primary'], [data-testid='stBaseButton-primary'], [data-testid='baseButton-primary']) {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.35), 0 4px 14px rgba(5, 150, 105, 0.28) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8) body:not(#_k4) [data-testid='stAppViewContainer'] [data-testid='stMain'] button:not([data-baseweb='input'] button):not([data-baseweb='select'] button) * {
        --text-color: #FFFFFF !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        -webkit-background-clip: border-box !important;
        background-clip: border-box !important;
        opacity: 1 !important;
        filter: none !important;
    }

    /* === 7) Verification Headings & Texts Contrast Fix === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7) body:not(#_k4) [data-testid='stHeading'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7) body:not(#_k4) [data-testid='stHeading'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7) body:not(#_k4) [data-testid='stHeadingWithActionElements'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7) body:not(#_k4) [data-testid='stHeadingWithActionElements'] * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        -webkit-background-clip: border-box !important;
        background-clip: border-box !important;
        text-shadow: none !important;
        opacity: 1 !important;
    }
}
</style>
'''

_SAIR_STATIC_RESTORE_MAP: dict[str, object] = {}
_SAIR_RUNTIME_RESTORE_MAP: dict[str, object] = {}

_FAST_CAT_AND_NAV_GUARD_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"></head><body>
<script>
(function() {
  try {
    var fe = window.frameElement;
    if (fe) {
      fe.style.cssText = 'position:fixed!important;width:0!important;height:0!important;border:0!important;opacity:0!important;pointer-events:none!important;';
      var wr = fe.closest('[data-testid="stElementContainer"], .element-container');
      if (wr) {
        wr.style.cssText = 'position:fixed!important;top:-9999px!important;left:-9999px!important;width:0!important;height:0!important;margin:0!important;padding:0!important;overflow:hidden!important;pointer-events:none!important;';
      }
    }
  } catch (e) {}

  var CHECKS = [
    function(s) { return s.indexOf('\u0627\u0644\u0625\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629') !== -1 || s.indexOf('\u0627\u0644\u0627\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629') !== -1; },
    function(s) { return s.indexOf('\u0627\u0644\u0645\u062d\u0627\u0636\u0631 \u0627\u0644\u0646\u0638\u0627\u0645\u064a\u0629') !== -1; },
    function(s) { return s.indexOf('\u0627\u0644\u0637\u0628\u064a\u0629 \u0648\u0627\u0644\u062c\u0646\u0627\u0626\u064a\u0629') !== -1; },
    function(s) { return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u062a\u0643\u0645\u064a\u0644(?:\s*\(\d+\))?$/.test(s); },
    function(s) { return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u0633\u064a\u0631(?:\s*\(\d+\))?$/.test(s); }
  ];

  var LEAVE_SAIR_WORDS = [
    '\u0627\u0644\u0625\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629',
    '\u0627\u0644\u0627\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629',
    '\u0627\u0644\u0645\u062d\u0627\u0636\u0631 \u0627\u0644\u0646\u0638\u0627\u0645\u064a\u0629',
    '\u0627\u0644\u0637\u0628\u064a\u0629 \u0648\u0627\u0644\u062c\u0646\u0627\u0626\u064a\u0629',
    '\u0627\u0644\u0623\u0631\u0634\u064a\u0641',
    '\u0627\u0644\u0625\u062d\u0635\u0627\u0626\u064a\u0627\u062a',
    '\u0627\u0644\u0625\u0639\u062f\u0627\u062f\u0627\u062a'
  ];

  function isSairCatLabel(txt) {
    return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u0633\u064a\u0631(?:\s*\(\d+\))?$/.test(txt);
  }

  function isTakmeelCatLabel(txt) {
    return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u062a\u0643\u0645\u064a\u0644(?:\s*\(\d+\))?$/.test(txt);
  }

  function countMatches(txt) {
    if (!txt || txt.length > 42) return 0;
    var c = 0;
    for (var i = 0; i < CHECKS.length; i++) {
      if (CHECKS[i](txt)) c++;
    }
    return c;
  }

  function setImp(el, prop, val) {
    if (!el || !el.style) return;
    if (el.style.getPropertyValue(prop) !== val || el.style.getPropertyPriority(prop) !== 'important') {
      el.style.setProperty(prop, val, 'important');
    }
  }

  function isCardActive(el) {
    var k = (el.getAttribute('kind') || '').toLowerCase();
    var tid = (el.getAttribute('data-testid') || '').toLowerCase();
    var cls = (typeof el.className === 'string' ? el.className : '').toLowerCase();
    if (k === 'primary' || k.indexOf('active') !== -1) return true;
    if (tid.indexOf('primary') !== -1 || tid.indexOf('active') !== -1) return true;
    if (el.getAttribute('aria-pressed') === 'true' || el.getAttribute('aria-selected') === 'true' || el.getAttribute('aria-checked') === 'true') return true;
    if (/\b(active|selected|current)\b/.test(cls)) return true;
    return false;
  }

  function setSairPersistence(pw, active, toolKey) {
    try {
      if (active) {
        pw.sessionStorage.setItem('kh_sair_active', '1');
        if (toolKey) pw.sessionStorage.setItem('kh_sair_tool', toolKey);
        var u = new URL(pw.location.href);
        var savedT = toolKey || pw.sessionStorage.getItem('kh_sair_tool') || 'takmeel_v';
        if (u.searchParams.get('kh_sair') !== '1' || u.searchParams.get('kh_tool') !== savedT) {
          u.searchParams.set('kh_sair', '1');
          u.searchParams.set('kh_tool', savedT);
          pw.history.replaceState({}, '', u.toString());
        }
      } else {
        pw.sessionStorage.removeItem('kh_sair_active');
        pw.sessionStorage.removeItem('kh_sair_tool');
        var u2 = new URL(pw.location.href);
        if (u2.searchParams.has('kh_sair') || u2.searchParams.has('kh_tool')) {
          u2.searchParams.delete('kh_sair');
          u2.searchParams.delete('kh_tool');
          pw.history.replaceState({}, '', u2.toString());
        }
      }
    } catch (e) {}
  }

  function findSairButton(doc) {
    var btns = doc.querySelectorAll('[data-testid="stMain"] button, [data-testid="stMain"] [role="button"], [data-testid="stMain"] label');
    for (var i = 0; i < btns.length; i++) {
      var t = (btns[i].textContent || '').replace(/\s+/g, ' ').trim();
      if (isSairCatLabel(t)) return btns[i];
    }
    return null;
  }

  function autoRecoverSairIfResetByGPS(pw, pdoc) {
    try {
      if (pw.sessionStorage.getItem('kh_sair_active') !== '1') return;
      if (pdoc.getElementById('kh-sair-suite-active-marker')) {
        setSairPersistence(pw, true, pw.sessionStorage.getItem('kh_sair_tool') || '');
        return;
      }
      var sairBtn = findSairButton(pdoc);
      if (sairBtn && !isCardActive(sairBtn)) {
        var nowTs = Date.now();
        if (!pw.__khLastAutoRecoverTs || (nowTs - pw.__khLastAutoRecoverTs) > 1600) {
          pw.__khLastAutoRecoverTs = nowTs;
          setSairPersistence(pw, true, pw.sessionStorage.getItem('kh_sair_tool') || 'takmeel_v');
          sairBtn.click();
        }
      }
    } catch (e) {}
  }

  function styleCategoryButtons(doc) {
    var btns = doc.querySelectorAll('[data-testid="stMain"] button, [data-testid="stMain"] [role="button"], [data-testid="stMain"] a');
    for (var i = 0; i < btns.length; i++) {
      var btn = btns[i];
      var txt = (btn.textContent || '').replace(/\s+/g, ' ').trim();
      if (countMatches(txt) !== 1) continue;
      var act = isCardActive(btn);
      setImp(btn, 'background', act ? 'linear-gradient(135deg, #059669 0%, #10B981 100%)' : 'linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%)');
      setImp(btn, 'background-color', act ? '#059669' : '#0B5D46');
      setImp(btn, 'border', act ? '2.5px solid #FACC15' : '2px solid #EAB308');
      setImp(btn, 'border-radius', '12px');
      setImp(btn, 'color', '#FFFFFF');
      setImp(btn, '-webkit-text-fill-color', '#FFFFFF');
      setImp(btn, 'opacity', '1');
      var kids = btn.querySelectorAll('*');
      for (var k = 0; k < kids.length; k++) {
        setImp(kids[k], 'color', '#FFFFFF');
        setImp(kids[k], '-webkit-text-fill-color', '#FFFFFF');
        setImp(kids[k], 'opacity', '1');
        setImp(kids[k], 'font-weight', '700');
      }
    }
  }

  try {
    var pw = window.parent;
    var pdoc = pw && pw.document;
    if (pdoc && pdoc.body) {
      styleCategoryButtons(pdoc);
      setTimeout(function() { styleCategoryButtons(pdoc); autoRecoverSairIfResetByGPS(pw, pdoc); }, 120);
      setTimeout(function() { styleCategoryButtons(pdoc); autoRecoverSairIfResetByGPS(pw, pdoc); }, 550);

      if (pw.__khCatObs) {
        try { pw.__khCatObs.disconnect(); } catch (e) {}
      }
      var timer = null;
      var obs = new MutationObserver(function() {
        if (timer) return;
        timer = setTimeout(function() {
          timer = null;
          styleCategoryButtons(pdoc);
          autoRecoverSairIfResetByGPS(pw, pdoc);
        }, 180);
      });
      obs.observe(pdoc.body, { childList: true, subtree: true });
      pw.__khCatObs = obs;

      if (!pw.__khNavGuardV3Installed) {
        pw.__khNavGuardV3Installed = true;
        pdoc.addEventListener('click', function(ev) {
          var btn = ev.target && ev.target.closest ? ev.target.closest('button, [role="button"], a, label') : null;
          if (!btn) return;
          var t = (btn.textContent || '').replace(/\s+/g, ' ').trim();
          if (!t || t.length > 50) return;

          if (isSairCatLabel(t)) {
            setSairPersistence(pw, true, pw.sessionStorage.getItem('kh_sair_tool') || 'takmeel_v');
            return;
          }
          if (isTakmeelCatLabel(t)) {
            setSairPersistence(pw, false, '');
            return;
          }
          for (var i = 0; i < LEAVE_SAIR_WORDS.length; i++) {
            if (t.indexOf(LEAVE_SAIR_WORDS[i]) !== -1) {
              setSairPersistence(pw, false, '');
              return;
            }
          }
        }, true);

        pdoc.addEventListener('input', function(ev) {
          var inp = ev.target;
          if (inp && inp.placeholder && inp.placeholder.indexOf('\u0628\u062d\u062b \u0633\u0631\u064a\u0639') !== -1 && inp.value) {
            setSairPersistence(pw, false, '');
          }
        }, true);
      }
    }
  } catch (e) {}
})();
</script>
</body></html>"""


def register_sair_runtime_state(state_dict: dict[str, object]) -> None:
    if isinstance(state_dict, dict):
        _SAIR_RUNTIME_RESTORE_MAP.update(state_dict)


def apply_theme() -> None:
    if not st.session_state.get("_kh_ws_session_alive"):
        st.session_state["_kh_ws_session_alive"] = True
        try:
            qp = st.query_params
            if str(qp.get("kh_sair") or "") == "1":
                merged_map = {**_SAIR_STATIC_RESTORE_MAP, **_SAIR_RUNTIME_RESTORE_MAP}
                for _k, _v in merged_map.items():
                    st.session_state[_k] = _v
                _saved_tool = str(qp.get("kh_tool") or "").strip()
                if _saved_tool:
                    st.session_state["_sff_active_tool"] = _saved_tool
        except Exception:
            pass

    st.markdown(_THEME_CSS, unsafe_allow_html=True)
    try:
        import streamlit.components.v1 as _stc
        _stc.html(_FAST_CAT_AND_NAV_GUARD_HTML, height=0, scrolling=False)
    except Exception:
        pass
