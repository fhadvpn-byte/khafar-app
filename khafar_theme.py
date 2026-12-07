from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-white-green-gold-theme">
@media screen {
    /* 1) Pure White Page Background */
    html:not(#_kh1),
    html:not(#_kh1) body:not(#_kh2),
    html:not(#_kh1) body:not(#_kh2) .stApp,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stAppViewContainer"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stAppViewContainer"] > .main,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stHeader"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stBottom"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stBottom"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        background-image: none !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stSidebar"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stSidebar"] > div {
        background: #F8FAF9 !important;
        background-image: none !important;
        border-left: 2px solid #EAB308 !important;
    }

    /* 2) Clear Dark-Green Typography & Labels on the White Background */
    html:not(#_kh1) body:not(#_kh2) .stApp {
        color: #064E3B !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stWidgetLabel"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stWidgetLabel"] p,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stWidgetLabel"] span,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stCaptionContainer"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stCaptionContainer"] p,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stCheckbox"] label span,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stRadio"] label p,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > h1,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > h2,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > h3,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > h4,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > p,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > ul,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > ol,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] > div:not([class]):not([style*="background"]) {
        color: #064E3B !important;
        text-shadow: none !important;
    }

    /* Upgrade inline translucent glass cards to solid Green & Yellow */
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border-color: #EAB308 !important;
        color: #FFFFFF !important;
    }

    /* 3) ALL Icons, Buttons, Popovers & Action Cards = Official Green & Yellow/Gold */
    html:not(#_kh1) body:not(#_kh2) div.stButton > button,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stDownloadButton"] > button,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stFormSubmitButton"] > button,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopover"] button,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopoverButton"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stLinkButton"] > a,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stFileUploaderDropzone"] button {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 10px rgba(11, 93, 70, 0.16) !important;
        transition: all 0.16s ease-in-out !important;
    }

    html:not(#_kh1) body:not(#_kh2) div.stButton > button *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stDownloadButton"] > button *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stFormSubmitButton"] > button *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopover"] button *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopoverButton"] *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stLinkButton"] > a *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stFileUploaderDropzone"] button * {
        color: #FFFFFF !important;
        fill: #FACC15 !important;
    }

    /* Active / Primary Buttons: Rich Emerald + Bright Yellow Frame */
    html:not(#_kh1) body:not(#_kh2) div.stButton > button[kind="primary"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #064E3B 0%, #10946E 100%) !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.30), 0 4px 14px rgba(6, 78, 59, 0.24) !important;
    }

    html:not(#_kh1) body:not(#_kh2) div.stButton > button:hover,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stDownloadButton"] > button:hover,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopover"] button:hover,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopoverButton"]:hover {
        background: linear-gradient(135deg, #0E7A5B 0%, #12A379 100%) !important;
        border-color: #FACC15 !important;
        box-shadow: 0 5px 14px rgba(234, 179, 8, 0.28) !important;
        transform: translateY(-1px) !important;
    }

    html:not(#_kh1) body:not(#_kh2) div.stButton > button:disabled {
        background: #5B8C7D !important;
        border: 1.5px solid #EAB308 !important;
        opacity: 0.72 !important;
    }

    /* 4) Tabs & Expanders = Green & Yellow Bars with Clean White Content Area */
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="tab-list"] {
        background: transparent !important;
        gap: 8px !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        padding: 8px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #064E3B 0%, #10946E 100%) !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 3px 10px rgba(234, 179, 8, 0.30) !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stExpander"] {
        background: #FFFFFF !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stExpander"] summary {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        color: #FFFFFF !important;
        padding: 10px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stExpander"] summary *,
    html:not(#_kh1) body:not(#_kh2) [data-testid="stExpander"] summary svg {
        color: #FFFFFF !important;
        fill: #FACC15 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stExpanderDetails"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stPopoverBody"] {
        background: #FFFFFF !important;
        color: #064E3B !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
    }

    /* 5) Clean White Form Inputs with Green & Yellow Borders */
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="input"],
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="base-input"],
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="textarea"],
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 1.8px solid #0E7A5B !important;
        border-radius: 10px !important;
        color: #064E3B !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-baseweb="input"]:focus-within,
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="textarea"]:focus-within,
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="select"] > div:focus-within {
        border: 2px solid #EAB308 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.22) !important;
    }

    html:not(#_kh1) body:not(#_kh2) input,
    html:not(#_kh1) body:not(#_kh2) textarea,
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="select"] span,
    html:not(#_kh1) body:not(#_kh2) [data-baseweb="select"] div {
        color: #064E3B !important;
        caret-color: #0B5D46 !important;
        font-weight: 600 !important;
    }

    html:not(#_kh1) body:not(#_kh2) input::placeholder,
    html:not(#_kh1) body:not(#_kh2) textarea::placeholder {
        color: #64748B !important;
        opacity: 1 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-baseweb="popover"] div,
    html:not(#_kh1) body:not(#_kh2) ul[role="listbox"],
    html:not(#_kh1) body:not(#_kh2) li[role="option"] {
        background-color: #FFFFFF !important;
        color: #064E3B !important;
    }

    html:not(#_kh1) body:not(#_kh2) li[role="option"]:hover,
    html:not(#_kh1) body:not(#_kh2) li[role="option"][aria-selected="true"] {
        background-color: #FEF9C3 !important;
        color: #064E3B !important;
    }

    /* Uploader, Audio Input, Metrics, Alerts & Tables */
    html:not(#_kh1) body:not(#_kh2) [data-testid="stFileUploaderDropzone"],
    html:not(#_kh1) body:not(#_kh2) [data-testid="stAudioInput"] {
        background: #F8FAF9 !important;
        border: 2px dashed #0E7A5B !important;
        border-radius: 12px !important;
        color: #064E3B !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stMetric"] * {
        color: #FFFFFF !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] table th {
        background: #0B5D46 !important;
        color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid="stMarkdownContainer"] table td {
        background: #FFFFFF !important;
        color: #064E3B !important;
        border-bottom: 1px solid #D1FAE5 !important;
    }

    html:not(#_kh1) body:not(#_kh2) [data-testid='stMarkdownContainer'] .khafar-splash-bar {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(6, 78, 59, 0.14) !important;
    }
    html:not(#_kh1) body:not(#_kh2) [data-testid='stMarkdownContainer'] .khafar-splash-title,
    html:not(#_kh1) body:not(#_kh2) [data-testid='stMarkdownContainer'] .title {
        color: #064E3B !important;
        text-shadow: none !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
