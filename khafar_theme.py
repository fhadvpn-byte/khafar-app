from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-white-green-gold">
@media screen {
    /* === TIER 1 (P3): Pure White Background & Clear Dark-Green Text === */
    html:not(#_k1):not(#_k2),
    html:not(#_k1):not(#_k2) body:not(#_k3),
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stAppViewContainer"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stAppViewContainer"] > .main,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stHeader"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stBottom"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stBottom"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        background-image: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stHeader"] button,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stHeader"] svg,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stToolbar"] * {
        color: #064E3B !important;
        fill: #064E3B !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stSidebar"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stSidebar"] > div {
        background: #F8FAF9 !important;
        background-image: none !important;
        border-left: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stWidgetLabel"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCaptionContainer"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCaptionContainer"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCheckbox"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stRadio"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stToggle"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h1,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h2,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h3,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h4,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h5,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > h6,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > p,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > small,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > ul,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > ol,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > li,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] > div:not([class]):not([style*="background"]) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] hr {
        border-color: rgba(14, 122, 91, 0.28) !important;
    }

    /* === TIER 2 (P4): Official Green & Yellow/Gold Cards, Tabs, Expanders & Metrics === */
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border-color: #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab-list"] {
        background: transparent !important;
        gap: 8px !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        padding: 8px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #064E3B 0%, #10946E 100%) !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 3px 10px rgba(234, 179, 8, 0.30) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stExpander"] {
        background: #FFFFFF !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stExpander"] summary {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        padding: 10px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stExpander"] summary *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stExpander"] summary svg {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FACC15 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMetric"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
        padding: 12px 14px !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMetric"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table th {
        background: #0B5D46 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table th * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .khafar-splash-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .ok,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .form-open-hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .gps-map-link,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .header-ui-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-desc,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-eyebrow,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-bar-lab,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-val,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-subtitle,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li b,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-addr,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-body,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-letter-body,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-salam,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact .dept-line,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-1,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-2,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .settlement-party-banner .party-role,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stCaption,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stMarkdown small,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="input"] input,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="tab-list"] button[data-baseweb="tab"][aria-selected="true"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="textarea"] textarea,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stSelectbox"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTabs"] button[data-baseweb="tab"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTabs"] button[data-baseweb="tab"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextArea"] textarea,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextInput"] input,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp small,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid='stMarkdownContainer'] .title,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#fff" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #fff" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:white" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: white" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:rgba(255" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: rgba(255" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#f8f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #f8f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#f1f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #f1f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#e2e" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #e2e" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#cbd" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #cbd" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#94a" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #94a" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#d1f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #d1f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#ecf" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #ecf" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#a7f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #a7f" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#6ee" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #6ee" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#fef" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #fef" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#fde" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color: #fde" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#d4a853" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#f3cc7a" i]:not([style*="background" i]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdownContainer"] [style*="color:#ffffff" i]:not([style*="background" i]) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(6, 78, 59, 0.14) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] *:not(input):not(textarea):not(select),
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] *:not(input):not(textarea):not(select) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-welcome-splash [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] button.primary [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] [style*="color:#d4a853" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#eab308" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#eab308" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#facc15" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#facc15" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fbbf24" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fbbf24" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fde047" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fde047" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#f59e0b" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#f59e0b" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#ffd700" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#ffd700" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fef08a" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#fef08a" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#d4af37" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#d4af37" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="color:#d4a853" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="color:#d4a853" i] * {
        color: #FACC15 !important;
        -webkit-text-fill-color: #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#fff" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #fff" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#fff" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #fff" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:white" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: white" i],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-glow,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#fff" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #fff" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#fff" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #fff" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:white" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: white" i] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-glow * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    /* === TIER 3 (P5): Clean White Inputs, Search, Placeholders, Alerts, Dropdowns & Tables === */
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stExpanderDetails"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stPopoverBody"] {
        background: #FFFFFF !important;
        color: #064E3B !important;
        border: 2px solid #EAB308 !important;
        border-radius: 12px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="base-input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="textarea"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 1.8px solid #0E7A5B !important;
        border-radius: 10px !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="input"]:focus-within,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="textarea"]:focus-within,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] > div:focus-within {
        border: 2px solid #EAB308 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.22) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] span,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] div {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        caret-color: #0B5D46 !important;
        background-color: transparent !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input:disabled,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea:disabled {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input::placeholder,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea::placeholder,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input::-webkit-input-placeholder,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea::-webkit-input-placeholder {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.80 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="input"] svg,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] svg {
        fill: #0B5D46 !important;
        color: #0B5D46 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="popover"] div,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) ul[role="listbox"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"] * {
        background-color: #FFFFFF !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"]:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"][aria-selected="true"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"]:hover *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) li[role="option"][aria-selected="true"] * {
        background-color: #FEF9C3 !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stFileUploaderDropzone"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stAudioInput"] {
        background: #F8FAF9 !important;
        border: 2px dashed #0E7A5B !important;
        border-radius: 12px !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stFileUploaderDropzoneInstructions"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stFileUploader"] small,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stFileUploaderFile"] * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stAlert"] {
        background-color: #F0FDF4 !important;
        border: 1.5px solid #0E7A5B !important;
        border-radius: 10px !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stAlert"] * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table td,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table td * {
        background: #FFFFFF !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        border-bottom: 1px solid #D1FAE5 !important;
    }

    /* === TIER 4 (P6): All Action Buttons, Icons & Number Steppers = Green + Gold + White Text === */
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton > button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] > button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFormSubmitButton"] > button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopoverButton"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stLinkButton"] > a,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFileUploaderDropzone"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stNumberInput"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-baseweb="tag"] {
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

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton > button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] > button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFormSubmitButton"] > button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopoverButton"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stLinkButton"] > a *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFileUploaderDropzone"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stNumberInput"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-baseweb="tag"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FACC15 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton > button[kind="primary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #064E3B 0%, #10946E 100%) !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.30), 0 4px 14px rgba(6, 78, 59, 0.24) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton > button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] > button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopoverButton"]:hover {
        background: linear-gradient(135deg, #0E7A5B 0%, #12A379 100%) !important;
        border-color: #FACC15 !important;
        box-shadow: 0 5px 14px rgba(234, 179, 8, 0.28) !important;
        transform: translateY(-1px) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton > button:disabled {
        background: #5B8C7D !important;
        border: 1.5px solid #EAB308 !important;
        opacity: 0.72 !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
