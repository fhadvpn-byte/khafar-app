from __future__ import annotations
import streamlit as st

_THEME_CSS = r'''
<style id="khafar-main-white-green-gold-v3">
@media screen {
    /* === LEVEL 1 (P3): Pure White Page & Dark-Green Text for ALL Form Labels, Headings & Fields === */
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
        color-scheme: light !important;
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

    /* ALL Form Field Labels, Radio/Checkbox Options, Captions & Markdown Text on White Background -> Dark Green #064E3B */
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp,
    html:not(#_k1):not(#_k2) body:not(#_k3) label,
    html:not(#_k1):not(#_k2) body:not(#_k3) label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stWidgetLabel"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextInput"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTextArea"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stSelectbox"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMultiSelect"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stNumberInput"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stDateInput"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stTimeInput"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stRadio"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCheckbox"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stToggle"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCaptionContainer"],
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stCaptionContainer"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"]:not([class*="print"]):not([class*="a4"]),
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h1,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h2,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h3,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h4,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h5,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] h6,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] span:not([style*="background"]),
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] strong,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] b,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] small,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] li,
    html:not(#_k1):not(#_k2) body:not(#_k3) div.stMarkdown [data-testid="stMarkdownContainer"] div:not([class*="print"]):not([class*="a4"]):not([class*="paper"]):not([style*="background"]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] h1,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] h2,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] h3,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] h4,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] span:not([style*="background"]),
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] strong,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] b,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] small,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] li,
    html:not(#_k1):not(#_k2) body:not(#_k3) [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] div:not([class*="print"]):not([class*="a4"]):not([class*="paper"]):not([style*="background"]) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3) .hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) .hint *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-splash-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-splash-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-splash-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-splash-title *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-welcome-splash,
    html:not(#_k1):not(#_k2) body:not(#_k3) .khafar-welcome-splash *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .ok,
    html:not(#_k1):not(#_k2) body:not(#_k3) .ok *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-gold,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-gold *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-green,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-green *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-med,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-med *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-tak,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .badge-tak *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .form-open-hint,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .form-open-hint *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .gps-map-link,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .gps-map-link *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .header-ui-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .header-ui-title *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-desc,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-desc *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-eyebrow,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-eyebrow *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .hero-title *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-bar-lab,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-bar-lab *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-sub,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-sub *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-val,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-kpi .k-val *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-subtitle,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-subtitle *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-title *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li b,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .khafar-stats-top li b *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-addr,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-addr *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-body,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-body *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-letter-body,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-letter-body *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-salam,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-salam *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .legal-dark-box .legal-title *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .lock-emerald-banner,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .lock-emerald-banner *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact .dept-line,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-5lines-compact .dept-line *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-1,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-1 *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-2,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .official-line-2 *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .settlement-party-banner .party-role,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .settlement-party-banner .party-role *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stCaption,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stCaption *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stMarkdown small,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp .stMarkdown small *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stCaptionContainer"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp [data-testid="stWidgetLabel"] span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="input"] input,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="input"] input *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] div *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="select"] span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="textarea"] textarea,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-baseweb="textarea"] textarea *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] label span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stRadio"] span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stSelectbox"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stSelectbox"] div *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextArea"] textarea,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextArea"] textarea *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextInput"] input,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[data-testid="stTextInput"] input *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"],
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] div,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] div *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] label span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] p,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] p *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] span,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp div[role="radiogroup"] span *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp small,
    html:not(#_k1):not(#_k2) body:not(#_k3) .stApp small *,
    html:not(#_k1):not(#_k2) body:not(#_k3) .title,
    html:not(#_k1):not(#_k2) body:not(#_k3) .title * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        text-shadow: none !important;
    }

    /* === LEVEL 2 (P4): Official Emerald Green & Gold Cards, Headers, Bordered Panels, Tabs & Metrics -> White & Gold Text === */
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

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 14px !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] label,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] label *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCaptionContainer"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stVerticalBlockBorderWrapper"] div.stMarkdown [data-testid="stMarkdownContainer"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"] {
        background: linear-gradient(135deg, #0B5D46 0%, #0E7A5B 100%) !important;
        border: 2px solid #EAB308 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        padding: 8px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        border: 2.5px solid #FACC15 !important;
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
        padding: 10px 14px !important;
        font-weight: 700 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stExpander"] summary * {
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

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table th,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table th * {
        background: #0B5D46 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-bottom: 2px solid #EAB308 !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap {
        background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%) !important;
        border: 1.5px solid #EAB308 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        box-shadow: 0 3px 10px rgba(6, 78, 59, 0.14) !important;
    }

    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-bar *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .khafar-splash-scan *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid='stMarkdownContainer'] .wrap *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.0"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.0"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255, 255, 255, 0.1"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(255,255,255,0.1"] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0, 0, 0, 0."] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="rgba(0,0,0,0."] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background:#0" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background: #0" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color:#0" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="background-color: #0" i] *,
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i],
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] * {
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
    html:not(#_k1):not(#_k2) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] [style*="linear-gradient" i][style*="#0" i] [style*="#d4af37" i] * {
        background: none !important;
        background-image: none !important;
        -webkit-background-clip: initial !important;
        background-clip: initial !important;
        color: #FACC15 !important;
        -webkit-text-fill-color: #FACC15 !important;
    }

    /* === LEVEL 3 (P5): Clean White Form Boxes, Inputs, Selectboxes, stForm, Expander Body & Tables -> Dark Green #064E3B === */
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stForm"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stForm"] > [data-testid="stVerticalBlockBorderWrapper"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stExpanderDetails"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stPopoverBody"] {
        background: #FFFFFF !important;
        background-image: none !important;
        border-color: #0E7A5B !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stForm"] label *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stForm"] [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stExpanderDetails"] label *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stExpanderDetails"] [data-testid="stWidgetLabel"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stExpanderDetails"] div.stMarkdown [data-testid="stMarkdownContainer"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stPopoverBody"] label *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stPopoverBody"] [data-testid="stWidgetLabel"] * {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stTextInputRootElement"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stNumberInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stDateInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stTimeInput"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="textarea"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border-top: 2px solid #0E7A5B !important;
        border-right: 2px solid #0E7A5B !important;
        border-bottom: 2px solid #0E7A5B !important;
        border-left: 2px solid #0E7A5B !important;
        border-radius: 10px !important;
        box-shadow: 0 1px 4px rgba(6, 78, 59, 0.08) !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stTextInputRootElement"] [data-baseweb="input"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stTextInputRootElement"] [data-baseweb="base-input"] {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stTextInputRootElement"]:focus-within,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="textarea"]:focus-within,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] > div:focus-within {
        border-color: #EAB308 !important;
        box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.24) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input:disabled,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea:disabled,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] span,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] div {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        caret-color: #0B5D46 !important;
        font-weight: 600 !important;
        opacity: 1 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input:-webkit-autofill,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input:-webkit-autofill:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input:-webkit-autofill:focus,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea:-webkit-autofill {
        -webkit-box-shadow: 0 0 0 1000px #FFFFFF inset !important;
        -webkit-text-fill-color: #064E3B !important;
        color: #064E3B !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input::placeholder,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea::placeholder {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.80 !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) input::-webkit-input-placeholder,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) textarea::-webkit-input-placeholder {
        color: #0E7A5B !important;
        -webkit-text-fill-color: #0E7A5B !important;
        opacity: 0.80 !important;
        font-weight: 600 !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="select"] svg,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-baseweb="input"] svg {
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
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stFileUploaderDropzone"] * {
        background-color: #F8FAF9 !important;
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

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table:not([class*="print"]):not([class*="a4"]) td,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4) [data-testid="stMarkdownContainer"] table:not([class*="print"]):not([class*="a4"]) td * {
        background: #FFFFFF !important;
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        border-bottom: 1px solid #D1FAE5 !important;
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

    /* === LEVEL 4 (P6): ALL Buttons & Action Icons Everywhere = Emerald Green + Gold Frame + Crisp White Text === */
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stButton"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stBaseButton-secondary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="baseButton-secondary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFormSubmitButton"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopoverButton"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stLinkButton"] a,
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

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stButton"] button[kind="primary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton button[kind="primary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stBaseButton-primary"],
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 100%) !important;
        background-color: #059669 !important;
        border: 2.5px solid #FACC15 !important;
        box-shadow: 0 0 0 2px rgba(250, 204, 21, 0.32), 0 4px 14px rgba(5, 150, 105, 0.25) !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stBaseButton-secondary"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stBaseButton-primary"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="baseButton-secondary"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="baseButton-primary"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFormSubmitButton"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopoverButton"] *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stLinkButton"] a *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stFileUploaderDropzone"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stNumberInput"] button *,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-baseweb="tag"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stButton"] button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) div.stButton button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stDownloadButton"] button:hover,
    html:not(#_k1):not(#_k2):not(#_k5) body:not(#_k3):not(#_k4):not(#_k6) [data-testid="stPopover"] button:hover {
        background: linear-gradient(135deg, #0E7A5B 0%, #10B981 100%) !important;
        border-color: #FACC15 !important;
        box-shadow: 0 5px 14px rgba(234, 179, 8, 0.30) !important;
        transform: translateY(-1px) !important;
    }
}
</style>
'''


def apply_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)
