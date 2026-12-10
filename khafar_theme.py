from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-white-green-gold-v2">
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

    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"] button,
    html:not(#_k1) body:not(#_k2) [data-testid="stHeader"] svg,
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

    /* 2) Dark-Green Text ONLY on Page Labels & Root Markdown (NEVER inside buttons or green cards, NO -webkit-text-fill-color leak!) */
    html:not(#_k1) body:not(#_k2) .stApp {
        color: #064E3B !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid="stWidgetLabel"],
    html:not(#_k1) body:not(#_k2) [data-testid="stWidgetLabel"] p,
    html:not(#_k1) body:not(#_k2) [data-testid="stWidgetLabel"] span,
    html:not(#_k1) body:not(#_k2) [data-testid="stCaptionContainer"],
    html:not(#_k1) body:not(#_k2) [data-testid="stCaptionContainer"] p,
    html:not(#_k1) body:not(#_k2) [data-testid="stCaptionContainer"] span,
    html:not(#_k1) body:not(#_k2) [data-testid="stCheckbox"] label span,
    html:not(#_k1) body:not(#_k2) [data-testid="stCheckbox"] label p,
    html:not(#_k1) body:not(#_k2) [data-testid="stRadio"] label p,
    html:not(#_k1) body:not(#_k2) [data-testid="stToggle"] label p,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > h1,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > h2,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > h3,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > h4,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > p,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > ul,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > ol,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > small,
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > div:not([class]):not([style*="background"]) {
        color: #064E3B !important;
        text-shadow: none !important;
    }

    /* Root-only inline white text directly on white page (never touches inner elements of green cards) */
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color:#fff" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color: #fff" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color:white" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color: white" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color:#e2e" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color: #e2e" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color:#cbd" i]:not([class]):not([style*="background" i]),
    html:not(#_k1) body:not(#_k2) [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] > [style*="color: #cbd" i]:not([class]):not([style*="background" i]) {
        color: #064E3B !important;
        text-shadow: none !important;
    }

    /* Inline translucent glass boxes -> Emerald Green & Gold */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border-color: #EAB308 !important;
        color: #FFFFFF !important;
    }

    /* Bordered Streamlit containers (e.g. category wrapper if st.container(border=True)) */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stVerticalBlockBorderWrapper"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
    }

    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdown'] > [data-testid='stMarkdownContainer'] .hint,
    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdown'] > [data-testid='stMarkdownContainer'] .khafar-splash-title,
    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdown'] > [data-testid='stMarkdownContainer'] .ok,
    html:not(#_k1) body:not(#_k2) [data-testid='stMarkdown'] > [data-testid='stMarkdownContainer'] .title {
        color: #064E3B !important;
        text-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(6, 78, 59, 0.14) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap {
        color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar .hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar .khafar-splash-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar .ok,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-bar .title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan .hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan .khafar-splash-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan .ok,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-scan .title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap .hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap .khafar-splash-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap .ok,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .wrap .title {
        color: #FFFFFF !important;
    }

    /* 3) Search Box & All Form Inputs: Crisp White Box + Clear Emerald/Gold Frame + Dark-Green Text */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextInputRootElement"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="textarea"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
        box-shadow: 0 1px 4px rgba(6, 78, 59, 0.08) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextInputRootElement"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextInputRootElement"] [data-baseweb="base-input"] {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stNumberInput"] [data-baseweb="input"] {
        background: #FFFFFF !important;
        border: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextInputRootElement"]:focus-within,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="textarea"]:focus-within,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="select"] > div:focus-within {
        border: 2px solid #EAB308 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.24) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) input,
    html:not(#_k1):not(#_k2) body:not(#_k3) textarea,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="select"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="select"] div {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        caret-color: #0B5D46 !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) input::placeholder,
    html:not(#_k1):not(#_k2) body:not(#_k3) textarea::placeholder,
    html:not(#_k1):not(#_k2) body:not(#_k3) input::-webkit-input-placeholder,
    html:not(#_k1):not(#_k2) body:not(#_k3) textarea::-webkit-input-placeholder {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.88 !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="popover"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) ul[role="listbox"],
    html:not(#_k1):not(#_k2) body:not(#_k3) li[role="option"],
    html:not(#_k1):not(#_k2) body:not(#_k3) li[role="option"] * {
        background-color: #FFFFFF !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) li[role="option"]:hover,
    html:not(#_k1):not(#_k2) body:not(#_k3) li[role="option"][aria-selected="true"] {
        background-color: #FEF9C3 !important;
        color: #064E3B !important;
    }

    /* 4) ALL Buttons (Nav, Category Buttons, Form Cards, Popovers, Downloads) = Green + Gold + Crisp White Text */
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stButton"] button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) div.stButton button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stBaseButton-secondary"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="baseButton-secondary"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stDownloadButton"] button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stFormSubmitButton"] button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stPopover"] button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stPopoverButton"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stLinkButton"] a,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stFileUploaderDropzone"] button,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stNumberInput"] button {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        background-color: #0B5D46 !important;
        border: 2px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 10px rgba(11, 93, 70, 0.16) !important;
        transition: all 0.16s ease-in-out !important;
    }

    /* Active / Primary Selected Button (e.g. active tab or active category like الإقرارات الميدانية) */
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stButton"] button[kind="primary"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) div.stButton button[kind="primary"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stBaseButton-primary"],
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.32), 0 4px 14px rgba(5, 150, 105, 0.25) !important;
    }

    /* Force ALL inner text/paragraphs/spans inside EVERY button to stay Pure Crisp White */
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) div.stButton button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stBaseButton-secondary"] *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stBaseButton-primary"] *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="baseButton-secondary"] *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="baseButton-primary"] *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stDownloadButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stFormSubmitButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stPopover"] button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stPopoverButton"] *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stLinkButton"] a *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stFileUploaderDropzone"] button *,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stNumberInput"] button * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stButton"] button:hover,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) div.stButton button:hover,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stDownloadButton"] button:hover,
    html:not(#_k1):not(#_k2):not(#_k4) body:not(#_k3) [data-testid="stPopover"] button:hover {
        background: linear-gradient(135deg, #0E7A5B 0%, #10B981 100%) !important;
        border-color: #FACC15 !important;
        box-shadow: 0 5px 14px rgba(234, 179, 8, 0.30) !important;
        transform: translateY(-1px) !important;
    }

    /* 5) Tabs, Expanders, Metrics & Tables */
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        padding: 8px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        border: 2.5px solid #FACC15 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stExpander"] {
        background: #FFFFFF !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stExpander"] summary {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        color: #FFFFFF !important;
        padding: 10px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stExpander"] summary * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FACC15 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stExpanderDetails"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stPopoverBody"] {
        background: #FFFFFF !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMetric"] * {
        color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stFileUploaderDropzone"] {
        background: #F8FAF9 !important;
        border: 2px dashed #0E7A5B !important;
        border-radius: 12px !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] table th {
        background: #0B5D46 !important;
        color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] table td {
        background: #FFFFFF !important;
        color: #064E3B !important;
        border-bottom: 1px solid #D1FAE5 !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
