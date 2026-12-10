from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-high-contrast">
@media screen {
    /* === 1) Pure White Page Background === */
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
        color: #043927 !important;
        fill: #043927 !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"],
    html:not(#_k1) body:not(#_k2) [data-testid="stSidebar"] > div {
        background: #F8FAF9 !important;
        background-image: none !important;
        border-left: 2px solid #EAB308 !important;
    }

    /* === 2) Eliminate ALL Fading (بهتان) on Markdown, Subtitles, Hints & Archive Details (P2 = 2 IDs) === */
    html:not(#_k1) body:not(#_k2) .stApp,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] :is(h1, h2, h3, h4, h5, h6, p, span, div, strong, b, small, li, label, code):not([class*="print"]):not([class*="a4"]):not([class*="paper"]):not([class*="sheet"]) {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        opacity: 1 !important;
        text-shadow: none !important;
    }

    /* Fix mobile_uploader iframe washed-out background by placing solid Deep Emerald behind it */
    html:not(#_k1) body:not(#_k2) iframe[title*="mobile_uploader"] {
        background: linear-gradient(135deg, #043927 0%, #064E3B 100%) !important;
        background-color: #043927 !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 12px rgba(4, 57, 39, 0.18) !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdownContainer'] :is(.khafar-splash-bar) {
        background: #ECFDF5 !important;
        border: 1.5px solid #065F46 !important;
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.wrap) {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        border: 1.8px solid #EAB308 !important;
        box-shadow: 0 3px 10px rgba(4, 57, 39, 0.16) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]) *:not(input):not(textarea):not(select) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]) :is(.khafar-splash-bar) {
        background: rgba(4, 57, 39, 0.78) !important;
        border-color: #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]) :is(.khafar-splash-sub, [style*="#eab308" i], [style*="#facc15" i], [style*="#fbbf24" i], [style*="#fde047" i], [style*="#ffd700" i], [style*="#d4af37" i]),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]) :is(.khafar-splash-sub, [style*="#eab308" i], [style*="#facc15" i], [style*="#fbbf24" i], [style*="#fde047" i], [style*="#ffd700" i], [style*="#d4af37" i]) * {
        color: #FACC15 !important;
        -webkit-text-fill-color: #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid='stMarkdownContainer'] :is(.wrap, [style*="background:#0" i], [style*="background: #0" i], [style*="background-color:#0" i], [style*="background-color: #0" i], [style*="linear-gradient" i][style*="#0" i]) :is([style*='background:#fff' i], [style*='background: #fff' i], [style*='background-color:#fff' i], [style*='background-color: #fff' i], [style*='background:white' i], [style*='background: white' i]) * {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
    }

    /* === 3) High-Contrast Labels, Inputs, Disabled Fields, Selectboxes & Placeholders (P4 = 4 IDs) === */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF !important;
        background-image: none !important;
        border: 2px solid #065F46 !important;
        border-radius: 14px !important;
        box-shadow: 0 2px 8px rgba(4, 57, 39, 0.07) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"], [data-testid="stTimeInput"], [data-testid="stFileUploader"]) label,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stNumberInput"], [data-testid="stDateInput"], [data-testid="stTimeInput"], [data-testid="stFileUploader"]) label *,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]),
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stCheckbox"], [data-testid="stToggle"], [data-testid="stCaptionContainer"]) * {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 700 !important;
        opacity: 1 !important;
        text-shadow: none !important;
    }

    /* Reset BaseWeb disabled wrapper opacity so disabled fields (e.g. مستلم الخفر المناوب) are razor-sharp */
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
        border-top: 2px solid #065F46 !important;
        border-right: 2px solid #065F46 !important;
        border-bottom: 2px solid #065F46 !important;
        border-left: 2px solid #065F46 !important;
        border-radius: 10px !important;
        box-shadow: 0 1px 4px rgba(4, 57, 39, 0.08) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stTextInputRootElement"] :is([data-baseweb="input"], [data-baseweb="base-input"]) {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stTextInputRootElement"], [data-baseweb="textarea"], [data-baseweb="select"] > div):focus-within {
        border-color: #D97706 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.28) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(input, input:disabled, textarea, textarea:disabled, [data-baseweb="select"] span, [data-baseweb="select"] div) {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        caret-color: #064E3B !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(input::placeholder, textarea::placeholder, input::-webkit-input-placeholder, textarea::-webkit-input-placeholder) {
        color: #065F46 !important;
        -webkit-text-fill-color: #065F46 !important;
        opacity: 0.78 !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-baseweb="input"], [data-baseweb="select"]) svg {
        fill: #043927 !important;
        color: #043927 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-baseweb="popover"] div, ul[role="listbox"], li[role="option"], li[role="option"] *) {
        background-color: #FFFFFF !important;
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is(li[role="option"]:hover, li[role="option"][aria-selected="true"], li[role="option"]:hover *, li[role="option"][aria-selected="true"] *) {
        background-color: #FEF9C3 !important;
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
    }

    /* === 4) Fix Radio Boxes (وسيلة التوثيق المعتمدة & مستلم الخفر): White Card + Crisp Checked/Unchecked Contrast === */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"],
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] {
        background: #FFFFFF !important;
        background-image: none !important;
        border-color: #065F46 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] > label,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] > label *,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] [data-testid="stWidgetLabel"] * {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 800 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label {
        background: #F8FAF9 !important;
        background-image: none !important;
        border: 2px solid #065F46 !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        margin-bottom: 6px !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label * {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        border: 2.5px solid #EAB308 !important;
        box-shadow: 0 2px 8px rgba(4, 57, 39, 0.22) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        opacity: 1 !important;
    }

    /* === 5) Archive Expander Details & Alerts -> Razor-Sharp Dark Green Text === */
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] {
        background: #FFFFFF !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary,
    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpander"] summary * {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FACC15 !important;
        font-weight: 800 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stExpanderDetails"], [data-testid="stPopoverBody"]) {
        background: #FFFFFF !important;
        color: #043927 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stExpanderDetails"] [data-testid="stMarkdownContainer"] :is(div, p, span, strong, b, small, code, li):not([class*="print"]):not([class*="a4"]):not([class*="paper"]) {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stAlert"], [data-baseweb="notification"], div[role="alert"]) {
        background-color: #ECFDF5 !important;
        background-image: none !important;
        border: 2px solid #065F46 !important;
        border-right: 6px solid #EAB308 !important;
        border-radius: 10px !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) :is([data-testid="stAlert"], [data-baseweb="notification"], div[role="alert"]) * {
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        font-weight: 700 !important;
        opacity: 1 !important;
    }

    /* === 6) ALL Buttons & Tabs -> Deep Rich Traffic Emerald (#043927 -> #065F46) + Gold Frame + Bold Pure White Text === */
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button, div.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="baseButton-secondary"], [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button, [data-testid="stPopoverButton"], [data-testid="stLinkButton"] a, [data-testid="stFileUploaderDropzone"] button, [data-testid="stNumberInput"] button) {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        background-color: #064E3B !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 800 !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.28) !important;
        box-shadow: 0 3px 10px rgba(4, 57, 39, 0.20) !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button[kind="primary"], div.stButton button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="baseButton-primary"]) {
        background: linear-gradient(135deg, #065F46 0%, #047857 100%) !important;
        background-color: #047857 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.38), 0 4px 14px rgba(4, 57, 39, 0.28) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button, div.stButton button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"], [data-testid="baseButton-secondary"], [data-testid="baseButton-primary"], [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button, [data-testid="stPopover"] button, [data-testid="stPopoverButton"], [data-testid="stLinkButton"] a, [data-testid="stFileUploaderDropzone"] button, [data-testid="stNumberInput"] button) * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5) body:not(#_k4) :is([data-testid="stButton"] button:disabled, div.stButton button:disabled) {
        background: #2D5A4C !important;
        border: 1.5px solid #EAB308 !important;
        opacity: 0.85 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #065F46 0%, #047857 100%) !important;
        border: 2.5px solid #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #043927 0%, #065F46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMetric"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table th {
        background: #043927 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k3) body:not(#_k4) [data-testid="stMarkdownContainer"] table td {
        background: #FFFFFF !important;
        color: #043927 !important;
        -webkit-text-fill-color: #043927 !important;
        border-bottom: 1px solid #A7F3D0 !important;
        font-weight: 600 !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
