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

_CAT_AND_VERIFY_FIX_HTML = """<!DOCTYPE html>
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
    if (!el.hasAttribute('kind') && !el.hasAttribute('data-testid')) {
      if (!el.dataset.khOrigChecked) {
        var inl = (el.getAttribute('style') || '').toLowerCase();
        el.dataset.khOrigActive = (inl.indexOf('#10b981') !== -1 || inl.indexOf('#059669') !== -1 || inl.indexOf('#facc15') !== -1) ? '1' : '0';
        el.dataset.khOrigChecked = '1';
      }
      return el.dataset.khOrigActive === '1';
    }
    return false;
  }

  function parseRGBA(str) {
    if (!str) return null;
    var m = str.match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*[,/]\s*([0-9.]+))?\s*\)/i);
    if (!m) return null;
    var r = parseInt(m[1], 10), g = parseInt(m[2], 10), b = parseInt(m[3], 10);
    var a = (m[4] !== undefined && m[4] !== '') ? parseFloat(m[4]) : 1.0;
    return { r: r, g: g, b: b, a: a, lum: (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0 };
  }

  function isOnPureWhiteSurface(el, win, rootStop) {
    var chain = [];
    var cur = el;
    while (cur && cur !== rootStop && cur.nodeType === 1) {
      var tag = cur.tagName;
      if (tag === 'BUTTON' || tag === 'SUMMARY' || tag === 'CANVAS' || tag === 'SVG') return false;
      var role = cur.getAttribute('role') || '';
      if (role === 'button' || role === 'tab') return false;
      var tid = cur.getAttribute('data-testid') || '';
      if (tid === 'stMetric' || tid === 'stButton' || tid === 'stDownloadButton' || tid === 'stPopover') return false;
      var cls = (typeof cur.className === 'string' ? cur.className : '').toLowerCase();
      if (cls.indexOf('print') !== -1 || cls.indexOf('a4') !== -1 || cls.indexOf('paper') !== -1 || cls.indexOf('sheet') !== -1) return false;

      var cs = win.getComputedStyle(cur);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') {
        var bClip = (cs.webkitBackgroundClip || cs.backgroundClip || '').toLowerCase();
        if (bClip.indexOf('text') === -1) return false;
      }
      chain.push(cs.backgroundColor);
      cur = cur.parentElement;
    }
    var br = 255.0, bg = 255.0, bb = 255.0;
    for (var i = chain.length - 1; i >= 0; i--) {
      var c = parseRGBA(chain[i]);
      if (c && c.a > 0.01) {
        br = c.a * c.r + (1.0 - c.a) * br;
        bg = c.a * c.g + (1.0 - c.a) * bg;
        bb = c.a * c.b + (1.0 - c.a) * bb;
      }
    }
    var bgLum = (0.2126 * br + 0.7152 * bg + 0.0722 * bb) / 255.0;
    return bgLum > 0.80;
  }

  function fixWhiteTextsOnWhiteSurface(doc) {
    var win = doc.defaultView;
    if (!win) return;
    var mainEl = doc.querySelector('[data-testid="stMain"]') || doc.body;
    if (!mainEl) return;

    var nodes = mainEl.querySelectorAll(
      '[data-testid="stHeading"] *, [data-testid="stHeadingWithActionElements"] *, ' +
      '[data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2, ' +
      '[data-testid="stMarkdownContainer"] h3, [data-testid="stMarkdownContainer"] h4, ' +
      '[data-testid="stMarkdownContainer"] h5, [data-testid="stMarkdownContainer"] h6, ' +
      '[data-testid="stMarkdownContainer"] div, [data-testid="stMarkdownContainer"] p, ' +
      '[data-testid="stMarkdownContainer"] span, [data-testid="stMarkdownContainer"] small, ' +
      '[data-testid="stMarkdownContainer"] strong, [data-testid="stMarkdownContainer"] b, ' +
      '[data-testid="stMarkdownContainer"] label'
    );

    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (!el.textContent || !el.textContent.trim()) continue;
      if (!isOnPureWhiteSurface(el, win, mainEl)) continue;

      var cs = win.getComputedStyle(el);
      var bClip = (cs.webkitBackgroundClip || cs.backgroundClip || '').toLowerCase();
      var col = parseRGBA(cs.color);
      var fillCol = parseRGBA(cs.webkitTextFillColor);

      var needsFix = false;
      if (bClip.indexOf('text') !== -1) needsFix = true;
      if (col && (col.lum > 0.46 || col.a < 0.65)) needsFix = true;
      if (fillCol && (fillCol.lum > 0.46 || (fillCol.a > 0.01 && fillCol.a < 0.65))) needsFix = true;

      if (needsFix) {
        if (bClip.indexOf('text') !== -1) {
          setImp(el, 'background-image', 'none');
          setImp(el, '-webkit-background-clip', 'border-box');
          setImp(el, 'background-clip', 'border-box');
        }
        setImp(el, 'color', '#064E3B');
        var afterFill = parseRGBA(win.getComputedStyle(el).webkitTextFillColor);
        if (afterFill && (afterFill.lum > 0.46 || afterFill.a < 0.65)) {
          setImp(el, '-webkit-text-fill-color', '#064E3B');
        }
        setImp(el, 'opacity', '1');
        setImp(el, 'text-shadow', 'none');
      }
    }
  }

  function fixCategoryCards(doc) {
    var cands = doc.querySelectorAll('button, [role="button"], [role="tab"], [role="option"], a, label, div');
    var touched = [];
    for (var i = 0; i < cands.length; i++) {
      var node = cands[i];
      if (node.closest && node.closest('[data-baseweb="select"], [data-baseweb="popover"], ul[role="listbox"]')) continue;
      var txt = (node.textContent || '').replace(/\s+/g, ' ').trim();
      if (countMatches(txt) !== 1) continue;

      var target = (node.closest && node.closest('button, [role="button"], [role="tab"], [role="option"], a')) || null;
      if (!target) {
        if (node.tagName === 'DIV') {
          var cs = doc.defaultView ? doc.defaultView.getComputedStyle(node) : null;
          if (!cs || (cs.cursor !== 'pointer' && cs.borderStyle === 'none')) continue;
          target = node;
        } else {
          target = node;
        }
      }
      var tTxt = (target.textContent || '').replace(/\s+/g, ' ').trim();
      if (countMatches(tTxt) !== 1) continue;
      if (touched.indexOf(target) !== -1) continue;
      touched.push(target);

      var act = isCardActive(target);
      setImp(target, 'background', act ? 'linear-gradient(135deg, #059669 0%, #10B981 100%)' : 'linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%)');
      setImp(target, 'background-color', act ? '#059669' : '#0B5D46');
      setImp(target, 'border', act ? '2.5px solid #FACC15' : '2px solid #EAB308');
      setImp(target, 'border-radius', '12px');
      setImp(target, 'color', '#FFFFFF');
      setImp(target, '-webkit-text-fill-color', '#FFFFFF');
      setImp(target, 'opacity', '1');
      setImp(target, 'filter', 'none');
      setImp(target, 'box-shadow', act ? '0 0 0 2px rgba(250, 204, 21, 0.35), 0 4px 14px rgba(5, 150, 105, 0.28)' : '0 3px 10px rgba(11, 93, 70, 0.18)');

      var kids = target.querySelectorAll('*');
      for (var k = 0; k < kids.length; k++) {
        var kd = kids[k];
        setImp(kd, 'color', '#FFFFFF');
        setImp(kd, '-webkit-text-fill-color', '#FFFFFF');
        setImp(kd, '-webkit-background-clip', 'border-box');
        setImp(kd, 'background-clip', 'border-box');
        setImp(kd, 'background', 'transparent');
        setImp(kd, 'opacity', '1');
        setImp(kd, 'filter', 'none');
        setImp(kd, 'font-weight', '700');
      }

      var anc = target.parentElement;
      for (var up = 0; up < 6 && anc && anc !== doc.body; up++) {
        var tidA = anc.getAttribute('data-testid') || '';
        if (tidA === 'stMainBlockContainer' || tidA === 'stAppViewContainer') break;
        setImp(anc, 'opacity', '1');
        setImp(anc, 'filter', 'none');
        anc = anc.parentElement;
      }
    }
  }

  function runAll() {
    try {
      var pdoc = window.parent && window.parent.document;
      if (!pdoc) return;
      fixCategoryCards(pdoc);
      fixWhiteTextsOnWhiteSurface(pdoc);
    } catch (e) {}
  }

  runAll();
  [60, 180, 450, 1000, 2200].forEach(function(ms) { setTimeout(runAll, ms); });

  try {
    var pdoc = window.parent && window.parent.document;
    if (pdoc && pdoc.body) {
      if (window.parent.__khCatObs) {
        try { window.parent.__khCatObs.disconnect(); } catch (e) {}
      }
      var timer = null;
      var obs = new MutationObserver(function() {
        if (timer) clearTimeout(timer);
        timer = setTimeout(runAll, 40);
      });
      obs.observe(pdoc.body, { childList: true, subtree: true });
      window.parent.__khCatObs = obs;
      pdoc.addEventListener('click', function() {
        setTimeout(runAll, 45);
        setTimeout(runAll, 200);
      }, true);
    }
  } catch (e) {}
})();
</script>
</body></html>"""


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
    try:
        import streamlit.components.v1 as _stc
        _stc.html(_CAT_AND_VERIFY_FIX_HTML, height=0, scrolling=False)
    except Exception:
        pass
