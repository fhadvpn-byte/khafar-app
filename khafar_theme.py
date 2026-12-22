from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-clean-emerald-white">
@media screen {
    /* 1) Soft ivory page background — screen only, never print/A4 */
    html:not(#_k1),
    html:not(#_k1) body:not(#_k2),
    html:not(#_k1) body:not(#_k2) .stApp,
    html:not(#_k1) body:not(#_k2) [data-testid="stAppViewContainer"],
    html:not(#_k1) body:not(#_k2) [data-testid="stAppViewContainer"] > .main,
    html:not(#_k1) body:not(#_k2) [data-testid="stMain"],
    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"],
    html:not(#_k1) body:not(#_k2) [data-testid="stBottom"],
    html:not(#_k1) body:not(#_k2) [data-testid="stBottom"] > div {
        background: linear-gradient(180deg, #EEF2ED 0%, #E6ECE6 100%) !important;
        background-color: #EAEFE9 !important;
        background-image: linear-gradient(180deg, #EEF2ED 0%, #E6ECE6 100%) !important;
    }

    /* Balanced top inset on screen only — gold header border stays fully visible */
    html:not(#_k1) body:not(#_k2) .stApp :is(
        .block-container,
        [data-testid="stMainBlockContainer"],
        [data-testid="stAppViewBlockContainer"]
    ) {
        padding-top: max(0.5rem, env(safe-area-inset-top, 0px)) !important;
        margin-top: 0 !important;
    }
    html:not(#_k1) body:not(#_k2) .stApp .khafar-top-header {
        margin-top: 0 !important;
    }
    html:not(#_k1) body:not(#_k2) .stApp :is(
        [data-testid="stElementContainer"],
        .element-container,
        [data-testid="element-container"]
    ):has(.khafar-top-header) {
        margin-top: 0 !important;
        padding-top: 0 !important;
        overflow: visible !important;
    }
    /* Style/script-only wrappers must not reserve a flex gap above the header */
    html:not(#_k1) body:not(#_k2) .stApp :is(
        [data-testid="stElementContainer"],
        .element-container,
        [data-testid="element-container"]
    ):has([data-testid="stMarkdownContainer"] > :is(style, script)):not(:has([data-testid="stMarkdownContainer"] > :not(style):not(script))) {
        display: none !important;
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
    }
    /* Zero-height slots and script-only html stay loaded, but leave the flex flow */
    html:not(#_k1) body:not(#_k2) .stApp :is(
        [data-testid="stElementContainer"],
        .element-container,
        [data-testid="element-container"]
    ):is(
        [height="0"],
        [height="0px"],
        :has([data-testid="stHtml"] > script):not(:has([data-testid="stHtml"] > :not(script)))
    ):not(:has(:is(
        .khafar-top-header, .compact-status-bar, .khafar-nav-capsule, .a4-sheet, .a4-paper, .a4-page-frame, canvas
    ))),
    html:not(#_k1) body:not(#_k2) .stApp :is(
        [data-testid="stElementContainer"],
        .element-container,
        [data-testid="element-container"]
    ):has(:is(iframe[height="0"], iframe[height="0px"])):not(:has(iframe:not([height="0"]):not([height="0px"]))):not(:has(:is(
        .khafar-top-header, .compact-status-bar, .khafar-nav-capsule, .a4-sheet, .a4-paper, .a4-page-frame, canvas
    ))) {
        position: fixed !important;
        top: -9999px !important;
        left: 0 !important;
        width: 0 !important;
        height: 0 !important;
        min-height: 0 !important;
        max-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
        border: 0 !important;
        pointer-events: none !important;
    }
    /* Welcome splash is a fixed overlay; its checkbox must not reserve a flex gap */
    html:not(#_k1) body:not(#_k2) .stApp :is(
        [data-testid="stElementContainer"],
        .element-container
    ):has(#kh-royal-splash) {
        position: absolute !important;
        width: 0 !important;
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: visible !important;
        border: 0 !important;
    }
    html:not(#_k1) body:not(#_k2) #kh-rs-dismiss-chk {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"] :is(button, svg),
    html:not(#_k1) body:not(#_k2) [data-testid="stToolbar"] * {
        color: #0A211A !important;
        fill: #064E3B !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"],
    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"] > div {
        background: #F4F6F3 !important;
        background-image: none !important;
        border-left: 2px solid #B8860B !important;
    }

    html:not(#_k1) body:not(#_k2) .stApp {
        color: #0A211A !important;
    }

    /* 2) Plain Root Markdown Headings/Paragraphs on White Page ONLY (NEVER touches inner elements of green HTML cards!) */
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > :is(h1, h2, h3, h4, h5, h6, p, ul, ol, blockquote, small):not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > :is(h1, h2, h3, h4, h5, h6, p, ul, ol, blockquote, small):not([class]):not([style*="background" i]) :is(strong, b, em, i, small, code, li, span:not([class]):not([style*="background" i])),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdownContainer"] > div:not([class]):not([style*="background" i]) {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        text-shadow: none !important;
        opacity: 1 !important;
    }

    /* Translucent inline boxes -> Solid Official Emerald & Gold (keeps all inner White & Gold text crisp!) */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] :is([style*="rgba(255, 255, 255, 0.0"], [style*="rgba(255,255,255,0.0"], [style*="rgba(255, 255, 255, 0.1"], [style*="rgba(255,255,255,0.1"], [style*="rgba(0, 0, 0, 0."], [style*="rgba(0,0,0,0."]) {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border-color: #EAB308 !important;
        color: #F8FAFC !important;
    }

    html:not(#_k1) body:not(#_k2) iframe[title*="mobile_uploader"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        background-color: #064E3B !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdownContainer'] > :is(.hint, .khafar-splash-title, .ok, .title):not([style*='background' i]) {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        text-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.khafar-splash-bar, .khafar-splash-scan, .wrap) {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #F8FAFC !important;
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
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]) * {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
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
        background: #F4F6F3 !important;
        background-image: none !important;
        border: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        margin-bottom: 6px !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label * {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, #064E3B 0%, #0E7A5B 100%) !important;
        border: 2.5px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) * {
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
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
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [role="group"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [role="group"] {
        background: #ffffff !important;
        background-color: #ffffff !important;
        border: 1.5px solid #166534 !important;
        border-radius: 10px !important;
        box-shadow: 0 1px 4px rgba(6, 78, 59, 0.08) !important;
        color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) div[data-baseweb="select"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) div[data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] input[role="combobox"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] input {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        caret-color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [aria-label="Selected values"] span,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [data-baseweb="tag"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [data-baseweb="tag"] span {
        background-color: #0B5D46 !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        direction: rtl !important;
        white-space: normal !important;
        max-width: 100% !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [aria-label="Selected values"] span * {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [role="listbox"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [role="option"] {
        direction: rtl !important;
        text-align: right !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [role="option"] {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.75 !important;
        padding: 10px 14px !important;
        font-size: 0.95rem !important;
        height: auto !important;
        min-height: 46px !important;
        max-height: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMultiSelect"] [aria-label="Selected values"] {
        flex-wrap: wrap !important;
        gap: 6px !important;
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
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        caret-color: #0A211A !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(input::placeholder, textarea::placeholder) {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.82 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-baseweb="input"], [data-baseweb="select"]) svg {
        fill: #064E3B !important;
        color: #0A211A !important;
        pointer-events: none !important;
    }

    /* بوابة القوائم المنبثقة — استقبال النقر فوق أي عنصر خلفها */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(
        div[data-baseweb="layer"],
        div[data-baseweb="popover"],
        div[data-baseweb="menu"],
        ul[role="listbox"],
        li[role="option"]
    ),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(
        div[data-baseweb="layer"] *,
        div[data-baseweb="popover"] *,
        div[data-baseweb="menu"] *,
        ul[role="listbox"] *,
        li[role="option"] *
    ) {
        pointer-events: auto !important;
        z-index: 999999 !important;
        cursor: pointer !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(
        div[data-baseweb="layer"],
        div[data-baseweb="popover"],
        div[data-baseweb="menu"],
        ul[role="listbox"],
        [role="listbox"],
        div:has(> [role="listbox"])
    ) {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 1.5px solid #166534 !important;
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.12) !important;
        color-scheme: light !important;
        overflow-x: hidden !important;
        direction: rtl !important;
        text-align: right !important;
        min-width: min(92vw, 28rem) !important;
        max-width: min(96vw, 36rem) !important;
        width: max-content !important;
        max-height: 320px !important;
        overflow-y: auto !important;
        box-shadow: 0 10px 25px rgba(0,0,0,0.14) !important;
        z-index: 99999 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(
        [data-baseweb="popover"] div,
        ul[role="listbox"],
        li[role="option"],
        li[role="option"] *,
        [role="option"],
        [role="option"] *
    ) {
        background-color: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        opacity: 1 !important;
        font-weight: 800 !important;
        direction: rtl !important;
        text-align: right !important;
        white-space: normal !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([role="option"]:hover, [role="option"][aria-selected="true"], [role="option"][data-focused="true"], [role="option"]:hover *, [role="option"][aria-selected="true"] *, [role="option"][data-focused="true"] *) {
        background-color: #ecfdf5 !important;
        color: #064e3b !important;
        -webkit-text-fill-color: #064e3b !important;
        opacity: 1 !important;
        font-weight: 800 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] {
        overflow: visible !important;
        pointer-events: auto !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] span {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        height: auto !important;
        max-width: 100% !important;
        line-height: 1.65 !important;
        min-height: 46px !important;
        padding-top: 6px !important;
        padding-bottom: 6px !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
        min-height: 46px !important;
        height: auto !important;
        padding-top: 6px !important;
        padding-bottom: 6px !important;
        white-space: normal !important;
        line-height: 1.65 !important;
        overflow: visible !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) input {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        caret-color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
        background: transparent !important;
        overflow: visible !important;
        text-overflow: clip !important;
        min-width: 0 !important;
        width: 100% !important;
    }

    /* 5) ALL Buttons, Tabs, Expanders & Metrics = Official Emerald Green + Gold Frame + Pure White Text */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button, div.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="baseButton-secondary"], [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button, [data-testid="stPopoverButton"], [data-testid="stLinkButton"] a, [data-testid="stFileUploaderDropzone"] button, [data-testid="stNumberInput"] button) {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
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
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #F8FAFC !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] * {
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        border: 2.5px solid #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] {
        background: #F4F6F3 !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary * {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
        fill: #FACC15 !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stExpanderDetails"], [data-testid="stPopoverBody"]) {
        background: #F4F6F3 !important;
        color: #0A211A !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] * {
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stAlert"] {
        background-color: #ECFDF5 !important;
        border: 1.5px solid #0E7A5B !important;
        border-radius: 10px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stAlert"] * {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table th {
        background: #0B5D46 !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table td {
        background: #F4F6F3 !important;
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        border-bottom: 1px solid #D1FAE5 !important;
    }

    /* === 6) Category Icons & Main Buttons Anti-Fade Fix (.stApp universal) === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stVerticalBlockBorderWrapper'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stVerticalBlockBorderWrapper'] [data-testid='stColumn'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stVerticalBlockBorderWrapper'] [data-testid='column'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stVerticalBlockBorderWrapper'] [data-testid='stElementContainer'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stVerticalBlockBorderWrapper'] .element-container,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stButtonGroup'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stPills'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stSegmentedControl'] {
        opacity: 1 !important;
        filter: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(section.main, [data-testid='stMain'], [data-testid='stAppViewContainer']) button:not([data-baseweb='tab']):not([data-baseweb='input'] button):not([data-baseweb='select'] button),
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stButtonGroup'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stPills'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stSegmentedControl'] button,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp button[kind='tertiary'],
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp [data-testid='stBaseButton-tertiary'] {
        --text-color: #F8FAFC !important;
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
        font-weight: 700 !important;
        opacity: 1 !important;
        filter: none !important;
        box-shadow: 0 3px 10px rgba(11, 93, 70, 0.18) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(section.main, [data-testid='stMain'], [data-testid='stAppViewContainer']) :is(button[kind='primary'], [data-testid='stBaseButton-primary'], [data-testid='baseButton-primary'], [data-testid='stBaseButton-pillsActive'], [data-testid='stBaseButton-segmented_controlActive'], button[aria-pressed='true'], button[aria-checked='true']) {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.36), 0 4px 14px rgba(5, 150, 105, 0.30) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(section.main, [data-testid='stMain'], [data-testid='stAppViewContainer']) button:not([data-baseweb='input'] button):not([data-baseweb='select'] button) * {
        --text-color: #F8FAFC !important;
        color: #F8FAFC !important;
        -webkit-text-fill-color: #F8FAFC !important;
        -webkit-background-clip: border-box !important;
        background-clip: border-box !important;
        opacity: 1 !important;
        filter: none !important;
        font-weight: 700 !important;
    }

    /* === 7) Verification Headings Contrast Fix === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is([data-testid='stHeading'], [data-testid='stHeadingWithActionElements']),
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is([data-testid='stHeading'], [data-testid='stHeadingWithActionElements']) * {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        text-shadow: none !important;
        opacity: 1 !important;
    }

    /* عناوين الشاشة الفاتحة: زيتي غامق مع خط ذهبي — لا يشمل أوراق A4 */
    html:not(#_k1) body:not(#_k2) :is(.khafar-field-gates-title, .sec-heading-green, .sec-heading-gold, .sec-heading-med) {
        color: #0D4A35 !important;
        -webkit-text-fill-color: #0D4A35 !important;
        border-right: 4px solid #B8860B !important;
    }
    html:not(#_k1) body:not(#_k2) :is(.khafar-field-gates-title, .sec-heading-green, .sec-heading-gold, .sec-heading-med) :is(span, strong, b) {
        color: #0D4A35 !important;
        -webkit-text-fill-color: #0D4A35 !important;
        border: none !important;
    }

    /* Tactile 3D press — screen only, never print/A4 */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        div.stButton > button,
        div.stDownloadButton > button,
        .gps-locate-btn,
        button[data-baseweb="tab"],
        [data-testid="stTab"]
    ) {
        box-shadow: 0 4px 0 #083526, 0 6px 14px rgba(0, 0, 0, 0.18) !important;
        transition: transform 0.08s cubic-bezier(0.2, 0, 0, 1), box-shadow 0.08s ease, filter 0.1s ease, border-color 0.12s ease !important;
        -webkit-tap-highlight-color: transparent !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        div.stButton > button,
        div.stDownloadButton > button,
        .gps-locate-btn,
        button[data-baseweb="tab"],
        [data-testid="stTab"]
    ):hover:not(:disabled) {
        transform: translateY(-2px) !important;
        filter: brightness(1.06) !important;
        border-color: #E5C158 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        div.stButton > button,
        div.stDownloadButton > button,
        .gps-locate-btn,
        button[data-baseweb="tab"],
        [data-testid="stTab"]
    ):is(:active, .khafar-btn-pressed):not(:disabled) {
        transform: translateY(3px) scale(0.975) !important;
        box-shadow: 0 1px 0 #083526, inset 0 3px 8px rgba(0, 0, 0, 0.38) !important;
        filter: brightness(0.92) !important;
        border-color: #FFD700 !important;
    }

    /* Dark emerald cards stay light-on-dark. Screen only — never print/A4. */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .hero-shift-card,
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .hero-shift-card :is(div, span, p, small) {
        color: #F1F5F9 !important;
        -webkit-text-fill-color: #F1F5F9 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .hero-shift-card :is(h1, h2, h3, h4, .hero-title) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .hero-shift-card :is(.hero-eyebrow, .hero-meta, [class*="badge-"]) {
        color: #F5D77F !important;
        -webkit-text-fill-color: #F5D77F !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .legal-dark-box,
        .lock-emerald-banner,
        .settlement-party-banner,
        .khafar-top-header,
        .khafar-stats-kpi,
        .khafar-stats-card
    ) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .lock-emerald-banner {
        background: linear-gradient(135deg, #064E3B 0%, #0A211A 100%) !important;
        border: 1px solid #F5D77F !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .legal-dark-box,
        .legal-dark-box :is(.legal-body, .legal-addr, .legal-salam, .legal-letter-body, p, span, div),
        .lock-emerald-banner,
        .settlement-party-banner,
        .khafar-top-header,
        .khafar-top-header .official-line-1,
        .khafar-stats-kpi,
        .khafar-stats-kpi .k-val,
        .khafar-stats-card,
        .khafar-stats-card .khafar-stats-subtitle
    ) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .legal-dark-box .legal-title,
        .settlement-party-banner .party-role,
        .khafar-top-header :is(.official-line-2, .header-ui-title),
        .khafar-stats-kpi .k-label,
        .khafar-stats-kpi .k-sub,
        .khafar-stats-card .khafar-stats-title
    ) {
        color: #F5D77F !important;
        -webkit-text-fill-color: #F5D77F !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .settlement-party-banner .party-num {
        background: #F5D77F !important;
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .auth-panel :is(
        [data-testid="stWidgetLabel"],
        [data-testid="stWidgetLabel"] *,
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] *,
        [data-testid="stMarkdownContainer"],
        [data-testid="stMarkdownContainer"] *,
        h1, h2, h3, h4
    ) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .auth-panel :is(
        input,
        textarea,
        [data-baseweb="select"] *,
        [data-baseweb="input"] *,
        [data-baseweb="textarea"] *
    ) {
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
    }

    /* فك الارتفاع الثابت والتموضع المطلق لخيارات القوائم المنسدلة */
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(
        div[data-baseweb="popover"],
        div[data-baseweb="menu"],
        ul[role="listbox"],
        [role="listbox"],
        div:has(> [role="listbox"])
    ) {
        max-height: 320px !important;
        height: auto !important;
        overflow-y: auto !important;
        background-color: #FFFFFF !important;
        box-shadow: 0 10px 25px rgba(0,0,0,0.14) !important;
        z-index: 99999 !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] > div[role="option"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) div[data-baseweb="popover"] [role="listbox"] > div[role="option"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) ul[role="listbox"] > li[role="option"] {
        height: auto !important;
        max-height: none !important;
        position: static !important;
        transform: none !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] > [role="presentation"] {
        position: relative !important;
        transform: none !important;
        max-height: none !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"]),
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"]) :is(div, span) {
        position: static !important;
        top: auto !important;
        left: auto !important;
        transform: none !important;
        height: auto !important;
        min-height: 0 !important;
        max-height: none !important;
        white-space: normal !important;
        word-wrap: break-word !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.75 !important;
        direction: rtl !important;
        text-align: right !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        background-color: #FFFFFF !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"]) {
        min-height: 46px !important;
        padding: 10px 14px !important;
        border-bottom: 1px solid #EEF2F6 !important;
        box-sizing: border-box !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] [role="presentation"] [role="option"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] [role="presentation"] [role="option"] :is(div, span) {
        min-height: 0 !important;
        height: auto !important;
        max-height: none !important;
        line-height: 1.65 !important;
        overflow: visible !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] [role="presentation"] [role="option"] {
        min-height: 40px !important;
        height: 40px !important;
        max-height: 40px !important;
        padding: 4px 12px !important;
        box-sizing: border-box !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"]):hover,
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"])[aria-selected="true"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"])[data-focused="true"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"]):hover :is(div, span),
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"])[aria-selected="true"] :is(div, span),
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is(li[role="option"], div[role="option"])[data-focused="true"] :is(div, span) {
        background-color: #ECFDF5 !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) div[data-baseweb="select"] > div,
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) div[data-baseweb="select"] > div :is(div, span),
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"],
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"] :is(div, span),
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox,
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox > div {
        height: auto !important;
        min-height: 46px !important;
        padding-top: 6px !important;
        padding-bottom: 6px !important;
        white-space: normal !important;
        line-height: 1.65 !important;
        overflow: visible !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] {
        max-height: 320px !important;
        height: auto !important;
        overflow-x: hidden !important;
        overflow-y: auto !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) div:has(> [role="listbox"]) {
        max-height: 320px !important;
        height: auto !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
    }
    html:not(#_khList1):not(#_khList2):not(#_khList3) body:not(#_khList4) [role="listbox"] [role="presentation"] {
        max-height: none !important;
        contain: none !important;
        overflow: visible !important;
    }
}
</style>
'''

_SAIR_STATIC_RESTORE_MAP: dict[str, object] = {
    "nav_tab": "النماذج الميدانية",
    "forms_category_tab": " السير",
    "active_category_tab": " السير",
}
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

  var PY_CUR_NAV = __PY_CUR_NAV__;
  var PY_CUR_CAT = __PY_CUR_CAT__;
  var PY_CUR_TOOL = __PY_CUR_TOOL__;
  var PY_CUR_FORM = __PY_CUR_FORM__;

  var CHECKS = [
    function(s) { return s.indexOf('\u0627\u0644\u0625\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629') !== -1 || s.indexOf('\u0627\u0644\u0627\u0642\u0631\u0627\u0631\u0627\u062a \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a\u0629') !== -1; },
    function(s) { return s.indexOf('\u0627\u0644\u0645\u062d\u0627\u0636\u0631 \u0627\u0644\u0646\u0638\u0627\u0645\u064a\u0629') !== -1; },
    function(s) { return s.indexOf('\u0627\u0644\u0637\u0628\u064a\u0629 \u0648\u0627\u0644\u062c\u0646\u0627\u0626\u064a\u0629') !== -1; },
    function(s) { return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u062a\u0643\u0645\u064a\u0644(?:\s*\(\d+\))?$/.test(s); },
    function(s) { return /^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u0633\u064a\u0631(?:\s*\(\d+\))?$/.test(s); }
  ];

  function countMatches(txt) {
    if (!txt || txt.length > 46) return 0;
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
    var inp = el.querySelector && el.querySelector('input[type="radio"], input[type="checkbox"]');
    if (inp && inp.checked) return true;
    if (/\b(active|selected|current)\b/.test(cls)) return true;
    return false;
  }

  function fixCategoryCards(doc) {
    if (!doc || !doc.querySelectorAll) return;
    var cands = doc.querySelectorAll('button, [role="button"], [role="tab"], [role="option"], [role="radio"], a, label, div');
    var touched = [];
    for (var i = 0; i < cands.length; i++) {
      var node = cands[i];
      if (node.tagName === 'DIV' && node.children && node.children.length > 5) continue;
      if (node.closest && node.closest('#khafar-sair-print-mount, [data-baseweb="select"], [data-baseweb="popover"], ul[role="listbox"]')) continue;
      var txt = (node.textContent || '').replace(/\s+/g, ' ').trim();
      if (countMatches(txt) !== 1) continue;

      var target = (node.closest && node.closest('button, [role="button"], [role="tab"], [role="option"], a, label')) || null;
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
      setImp(target, 'color', '#F8FAFC');
      setImp(target, '-webkit-text-fill-color', '#F8FAFC');
      setImp(target, 'opacity', '1');

      var kids = target.querySelectorAll('*');
      for (var k = 0; k < kids.length; k++) {
        var kd = kids[k];
        setImp(kd, 'color', '#F8FAFC');
        setImp(kd, '-webkit-text-fill-color', '#F8FAFC');
        setImp(kd, '-webkit-background-clip', 'border-box');
        setImp(kd, 'background-clip', 'border-box');
        setImp(kd, 'background', 'transparent');
        setImp(kd, 'opacity', '1');
        setImp(kd, 'filter', 'none');
        setImp(kd, 'font-weight', '800');
      }

      var anc = target.parentElement;
      for (var up = 0; up < 6 && anc && anc !== doc.body; up++) {
        if (anc.classList && anc.classList.contains('stApp')) break;
        setImp(anc, 'opacity', '1');
        setImp(anc, 'filter', 'none');
        var ancTxt = (anc.textContent || '').replace(/\s+/g, ' ').trim();
        if (ancTxt.length < 220 && countMatches(ancTxt) >= 4) {
          setImp(anc, 'background', 'linear-gradient(135deg, #064E3B 0%, #0B5D46 100%)');
          setImp(anc, 'border', '2px solid #EAB308');
          setImp(anc, 'border-radius', '16px');
        }
        anc = anc.parentElement;
      }
    }
  }

  function syncNavToBrowser(pw, navVal, catVal, toolVal, formVal) {
    try {
      var u = new URL(pw.location.href);
      var changed = false;
      if (navVal) {
        pw.sessionStorage.setItem('kh_nav', navVal);
        if (u.searchParams.get('kh_nav') !== navVal) { u.searchParams.set('kh_nav', navVal); changed = true; }
      }
      if (catVal) {
        pw.sessionStorage.setItem('kh_cat', catVal);
        if (u.searchParams.get('kh_cat') !== catVal) { u.searchParams.set('kh_cat', catVal); changed = true; }
      }
      if (toolVal) {
        pw.sessionStorage.setItem('kh_tool', toolVal);
        if (u.searchParams.get('kh_tool') !== toolVal) { u.searchParams.set('kh_tool', toolVal); changed = true; }
      }
      if (formVal !== null && formVal !== undefined) {
        if (formVal) {
          pw.sessionStorage.setItem('kh_form', formVal);
          if (u.searchParams.get('kh_form') !== formVal) { u.searchParams.set('kh_form', formVal); changed = true; }
        } else {
          pw.sessionStorage.removeItem('kh_form');
          if (u.searchParams.has('kh_form')) { u.searchParams.delete('kh_form'); changed = true; }
        }
      }
      if (u.searchParams.has('kh_sair')) { u.searchParams.delete('kh_sair'); changed = true; }
      pw.sessionStorage.removeItem('kh_sair_active');
      if (changed) pw.history.replaceState({}, '', u.toString());
    } catch (e) {}
  }

  try {
    var pw = window.parent;
    var pdoc = pw && pw.document;
    if (pdoc && pdoc.body) {
      if (PY_CUR_NAV || PY_CUR_CAT) {
        syncNavToBrowser(pw, PY_CUR_NAV, PY_CUR_CAT, PY_CUR_TOOL, PY_CUR_FORM);
      }
      fixCategoryCards(pdoc);
      [80, 260, 750].forEach(function(ms) {
        setTimeout(function() { fixCategoryCards(pdoc); }, ms);
      });

      if (pw.__khCatObs) {
        try { pw.__khCatObs.disconnect(); } catch (e) {}
      }
      var timer = null;
      var obs = new MutationObserver(function() {
        if (timer) return;
        timer = setTimeout(function() {
          timer = null;
          fixCategoryCards(pdoc);
        }, 320);
      });
      obs.observe(pdoc.body, { childList: true, subtree: true });
      pw.__khCatObs = obs;

      if (!pw.__khWorkLockInstalled) {
        pw.__khWorkLockInstalled = true;
        var markBusy = function(ev) {
          var tEl = ev && ev.target;
          if (tEl && tEl.id === 'khafar-gps-btn') return;
          pw.__khOfficerWorking = true;
        };
        pdoc.addEventListener('pointerdown', markBusy, { capture: true, passive: true });
        pdoc.addEventListener('keydown', markBusy, { capture: true, passive: true });
      }
      if (!pw.__khBtnPressInstalled) {
        pw.__khBtnPressInstalled = true;
        var pressBtn = function(ev) {
          var t = ev && ev.target;
          if (!t || !t.closest) return;
          var btn = t.closest('button');
          if (!btn || btn.disabled) return;
          btn.classList.add('khafar-btn-pressed');
        };
        var releaseBtn = function() {
          var held = pdoc.querySelectorAll('button.khafar-btn-pressed');
          for (var i = 0; i < held.length; i++) held[i].classList.remove('khafar-btn-pressed');
        };
        pdoc.addEventListener('pointerdown', pressBtn, { capture: true, passive: true });
        pdoc.addEventListener('pointerup', releaseBtn, { capture: true, passive: true });
        pdoc.addEventListener('pointercancel', releaseBtn, { capture: true, passive: true });
      }
      if (!pw.__khNavTrackerP1Installed) {
        pw.__khNavTrackerP1Installed = true;
        pdoc.addEventListener('click', function(ev) {
          var btn = ev.target && ev.target.closest ? ev.target.closest('button, [role="button"], a, label, div') : null;
          if (!btn) return;
          var t = (btn.textContent || '').replace(/\s+/g, ' ').trim();
          if (!t || t.length > 48) return;
          setTimeout(function() { fixCategoryCards(pdoc); }, 50);

          if (/^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u0633\u064a\u0631(?:\s*\(\d+\))?$/.test(t)) {
            syncNavToBrowser(pw, 'النماذج الميدانية', 'السير', pw.sessionStorage.getItem('kh_tool') || 'takmeel_v', '');
          } else if (t.indexOf('الإقرارات الميدانية') !== -1 || t.indexOf('الاقرارات الميدانية') !== -1) {
            syncNavToBrowser(pw, 'النماذج الميدانية', 'إقرار', '', '');
          } else if (t.indexOf('المحاضر النظامية') !== -1) {
            syncNavToBrowser(pw, 'النماذج الميدانية', 'محضر', '', '');
          } else if (t.indexOf('الطبية والجنائية') !== -1) {
            syncNavToBrowser(pw, 'النماذج الميدانية', 'إحالة طبية', '', '');
          } else if (/^[^\u0600-\u06FFA-Za-z0-9]*\u0627\u0644\u062a\u0643\u0645\u064a\u0644(?:\s*\(\d+\))?$/.test(t)) {
            syncNavToBrowser(pw, 'النماذج الميدانية', 'تكميل', '', '');
          } else if (t.indexOf('الأرشيف') !== -1 && t.length < 25) {
            syncNavToBrowser(pw, 'الأرشيف المحلي', '', '', '');
          } else if (t.indexOf('الإحصائيات') !== -1 && t.length < 22) {
            syncNavToBrowser(pw, 'الإحصائيات', '', '', '');
          } else if (t.indexOf('الإعدادات') !== -1 && t.length < 22) {
            syncNavToBrowser(pw, 'الإعدادات والبصمة', '', '', '');
          } else if (t.indexOf('النماذج') !== -1 && t.length < 18) {
            syncNavToBrowser(pw, 'النماذج الميدانية', '', '', '');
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
    import json as _json
    if not st.session_state.get("_kh_ws_session_alive"):
        st.session_state["_kh_ws_session_alive"] = True
        try:
            qp = st.query_params
            if str(qp.get("kh_sair") or "") == "1" or str(qp.get("kh_cat") or "") in ("السير", " السير"):
                for _k, _v in {**_SAIR_STATIC_RESTORE_MAP, **_SAIR_RUNTIME_RESTORE_MAP}.items():
                    st.session_state[_k] = _v
                _saved_tool = str(qp.get("kh_tool") or "").strip()
                if _saved_tool:
                    st.session_state["_sff_active_tool"] = _saved_tool
        except Exception:
            pass

    st.markdown(_THEME_CSS, unsafe_allow_html=True)
    try:
        import streamlit.components.v1 as _stc
        cur_nav = str(st.session_state.get("nav_tab") or "")
        cur_cat = str(st.session_state.get("forms_category_tab") or st.session_state.get("active_category_tab") or "")
        cur_tool = str(st.session_state.get("_sff_active_tool") or "")
        cur_form = str(st.session_state.get("opened_form_id") or "")
        guard_doc = (
            _FAST_CAT_AND_NAV_GUARD_HTML
            .replace("__PY_CUR_NAV__", _json.dumps(cur_nav, ensure_ascii=False))
            .replace("__PY_CUR_CAT__", _json.dumps(cur_cat, ensure_ascii=False))
            .replace("__PY_CUR_TOOL__", _json.dumps(cur_tool, ensure_ascii=False))
            .replace("__PY_CUR_FORM__", _json.dumps(cur_form, ensure_ascii=False))
        )
        _stc.html(guard_doc, height=0, scrolling=False)
    except Exception:
        pass
