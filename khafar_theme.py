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

    /* === 6) Category Icons & Pill/Link Buttons Fix === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
        padding: 10px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stPills'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stSegmentedControl'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid^='stBaseButton-pills'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid^='stBaseButton-segmented'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind^='pills'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind^='segmented'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMainBlockContainer'] [data-testid='stBaseButton-tertiary'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMainBlockContainer'] button[kind='tertiary'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[class],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[style*='background' i],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[style*='border' i] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        text-decoration: none !important;
        opacity: 1 !important;
        box-shadow: 0 3px 10px rgba(11, 93, 70, 0.16) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stBaseButton-pillsActive'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stBaseButton-segmented_controlActive'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind='pillsActive'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind='segmented_controlActive'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-pressed='true'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-checked='true'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-selected='true'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[class*='active' i],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] button[class*='active' i] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.34), 0 4px 14px rgba(5, 150, 105, 0.28) !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stPills'] button *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stSegmentedControl'] button *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid^='stBaseButton-pills'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid^='stBaseButton-segmented'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind^='pills'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind^='segmented'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMainBlockContainer'] [data-testid='stBaseButton-tertiary'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMainBlockContainer'] button[kind='tertiary'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] button *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[class] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[style*='background' i] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[style*='border' i] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stBaseButton-pillsActive'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stBaseButton-segmented_controlActive'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind='pillsActive'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) button[kind='segmented_controlActive'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-pressed='true'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-checked='true'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stButtonGroup'] button[aria-selected='true'] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] a[class*='active' i] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] button[class*='active' i] *,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] [style*='background' i] a,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6) body:not(#_k4) [data-testid='stMarkdownContainer'] [style*='background' i] a * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        text-decoration: none !important;
        opacity: 1 !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
