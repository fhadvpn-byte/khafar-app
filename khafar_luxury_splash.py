from __future__ import annotations

import base64
import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parent
_HARDCODED_LOGO_URI = ''
_BAR_DUR = '1.35s'
_FADE_DELAY = '1.50s'
_FADE_DUR = '0.46s'

_S12 = "#kh-royal-splash" * 12

_LATTICE_BG_URI = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='64' height='64' viewBox='0 0 64 64'%3E"
    "%3Cpath d='M32 0 L64 32 L32 64 L0 32 Z' fill='none' stroke='%23D4AF37' stroke-width='0.6' stroke-opacity='0.12'/%3E"
    "%3Cpath d='M32 11 L53 32 L32 53 L11 32 Z' fill='none' stroke='%23D4AF37' stroke-width='0.45' stroke-opacity='0.09'/%3E"
    "%3Ccircle cx='32' cy='32' r='2' fill='none' stroke='%23F6DF96' stroke-width='0.5' stroke-opacity='0.14'/%3E"
    "%3C/svg%3E"
)


def _normalize_image_candidate(val: object) -> str:
    if not isinstance(val, str):
        return ""
    s = val.strip()
    if s.startswith(("https://", "http://")) and any(ext in s.lower() for ext in (".png", ".jpg", ".jpeg", ".webp", ".svg")):
        return s
    if len(s) < 160:
        return ""
    if s.startswith("data:image/"):
        return s
    head = s[:80]
    if " " not in head and "\n" not in head[:20]:
        if s.startswith("iVBORw0KGgo"):
            return f"data:image/png;base64,{s}"
        if s.startswith("/9j/"):
            return f"data:image/jpeg;base64,{s}"
        if s.startswith("UklGR"):
            return f"data:image/webp;base64,{s}"
        if s.startswith(("PHN2Zy", "PD94bWw")):
            return f"data:image/svg+xml;base64,{s}"
    return ""


def _resolve_emblem_uri(candidates: tuple[object, ...]) -> str:
    for c in candidates:
        uri = _normalize_image_candidate(c)
        if uri:
            return uri

    if _HARDCODED_LOGO_URI:
        return _HARDCODED_LOGO_URI

    for mod_name in ("__main__", "app", "sair_field_forms", "sair"):
        mod = sys.modules.get(mod_name)
        if mod is None:
            continue
        disc = getattr(mod, "_discover_logo_data_uri", None)
        if callable(disc):
            try:
                res = _normalize_image_candidate(disc())
                if res:
                    return res
            except Exception:
                pass
        for attr, val in list(vars(mod).items()):
            if any(k in attr.lower() for k in ("logo", "icon", "emblem", "shiar", "badge")):
                uri = _normalize_image_candidate(val)
                if uri:
                    return uri

    for pat in ("*khafar*logo*", "*traffic*logo*", "*logo*", "*icon*", "*emblem*", "*.png", "*.webp", "*.jpg"):
        for p in sorted(_APP_DIR.glob(pat)):
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and 500 < p.stat().st_size < 1_500_000:
                b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                ext = p.suffix.lower().lstrip(".")
                mime = "image/jpeg" if ext == "jpg" else f"image/{ext}"
                return f"data:{mime};base64,{b64}"
    return ""


_ROYAL_SPLASH_TEMPLATE = r"""<style id="kh-royal-splash-style">
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@500;700;800;900&display=swap');
@keyframes khRsCardRise {
  0% { opacity: 0; transform: translateY(16px) scale(0.965); }
  100% { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes khRsCrestPop {
  0% { opacity: 0; transform: scale(0.88); }
  100% { opacity: 1; transform: scale(1); }
}
@keyframes khRsTextFade {
  0% { opacity: 0; transform: translateY(7px); }
  100% { opacity: 1; transform: translateY(0); }
}
@keyframes khRsGoldSheen {
  0% { transform: translateX(140%) rotate(25deg); }
  100% { transform: translateX(-160%) rotate(25deg); }
}
@keyframes khRsBarFillRTL {
  0% { transform: scaleX(0.04); }
  100% { transform: scaleX(1); }
}
@keyframes khRsCurtainExit {
  0% { opacity: 1; transform: scale(1); visibility: visible; }
  100% { opacity: 0; transform: scale(1.016); visibility: hidden; pointer-events: none; }
}
#kh-rs-dismiss-chk:checked + __S12__ {
  opacity: 0 !important;
  visibility: hidden !important;
  pointer-events: none !important;
  transition: opacity 0.22s ease, visibility 0.22s ease !important;
}
__S12__.kh-rs-overlay {
  position: fixed !important;
  inset: 0 !important;
  margin: 0 !important;
  width: 100vw !important;
  height: 100dvh !important;
  z-index: 2147483000 !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  direction: rtl !important;
  padding: 20px !important;
  overflow: hidden !important;
  cursor: pointer !important;
  font-family: 'Tajawal', 'Cairo', sans-serif !important;
  background-color: #03261C !important;
  background-image:
    url("__LATTICE_URI__"),
    radial-gradient(circle at 50% 36%, rgba(212, 175, 55, 0.17) 0%, rgba(212, 175, 55, 0.03) 36%, transparent 66%),
    radial-gradient(118% 88% at 50% 28%, #0E6E52 0%, #064E3B 48%, #022118 100%) !important;
  background-repeat: repeat, no-repeat, no-repeat !important;
  animation: khRsCurtainExit __FADE_DUR__ cubic-bezier(0.4, 0, 0.2, 1) __FADE_DELAY__ forwards !important;
  -webkit-user-select: none !important;
  user-select: none !important;
}
__S12__ .kh-rs-frame {
  position: absolute !important;
  inset: 14px !important;
  border: 1px solid rgba(212, 175, 55, 0.28) !important;
  border-radius: 22px !important;
  background: transparent !important;
  pointer-events: none !important;
}
__S12__ .kh-rs-corner {
  position: absolute !important;
  width: 22px !important;
  height: 22px !important;
  border-color: rgba(238, 203, 108, 0.80) !important;
  border-style: solid !important;
  background: transparent !important;
  pointer-events: none !important;
}
__S12__ .kh-rs-c-tr { top: 21px !important; right: 21px !important; border-width: 2px 2px 0 0 !important; border-top-right-radius: 8px !important; }
__S12__ .kh-rs-c-tl { top: 21px !important; left: 21px !important; border-width: 2px 0 0 2px !important; border-top-left-radius: 8px !important; }
__S12__ .kh-rs-c-br { bottom: 21px !important; right: 21px !important; border-width: 0 2px 2px 0 !important; border-bottom-right-radius: 8px !important; }
__S12__ .kh-rs-c-bl { bottom: 21px !important; left: 21px !important; border-width: 0 0 2px 2px !important; border-bottom-left-radius: 8px !important; }
__S12__ .kh-rs-card {
  position: relative !important;
  z-index: 2 !important;
  width: 100% !important;
  max-width: 430px !important;
  padding: 32px 22px 28px 22px !important;
  border-radius: 26px !important;
  text-align: center !important;
  background: linear-gradient(165deg, rgba(11, 93, 70, 0.62) 0%, rgba(3, 38, 28, 0.86) 100%) !important;
  border: 1.5px solid rgba(218, 178, 72, 0.46) !important;
  box-shadow: 0 26px 64px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.14) !important;
  backdrop-filter: blur(12px) !important;
  -webkit-backdrop-filter: blur(12px) !important;
  animation: khRsCardRise 0.50s cubic-bezier(0.16, 1, 0.3, 1) both !important;
}
__S12__ .kh-rs-kicker {
  display: inline-block !important;
  padding: 4.5px 13px !important;
  margin: 0 auto 16px auto !important;
  border-radius: 999px !important;
  background: rgba(212, 175, 55, 0.13) !important;
  border: 1px solid rgba(212, 175, 55, 0.36) !important;
  color: #F6DF96 !important;
  -webkit-text-fill-color: #F6DF96 !important;
  font-size: clamp(10px, 2.75vw, 11.8px) !important;
  font-weight: 700 !important;
  white-space: nowrap !important;
  animation: khRsTextFade 0.44s ease-out 0.08s both !important;
}
__S12__ .kh-rs-medallion {
  position: relative !important;
  width: 116px !important;
  height: 116px !important;
  margin: 0 auto 18px auto !important;
  padding: 3.5px !important;
  border-radius: 28px !important;
  background: linear-gradient(135deg, #FFF3C4 0%, #D4AF37 34%, #9A7617 68%, #F4DC92 100%) !important;
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.42), 0 0 32px rgba(212, 175, 55, 0.22) !important;
  overflow: hidden !important;
  animation: khRsCrestPop 0.54s cubic-bezier(0.16, 1, 0.3, 1) 0.04s both !important;
}
__S12__ .kh-rs-medallion::after {
  content: "" !important;
  position: absolute !important;
  top: -40% !important;
  left: -30% !important;
  width: 55% !important;
  height: 180% !important;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.56), transparent) !important;
  animation: khRsGoldSheen 1.2s ease-out 0.20s 1 both !important;
  pointer-events: none !important;
}
__S12__ .kh-rs-plate {
  width: 100% !important;
  height: 100% !important;
  border-radius: 24.5px !important;
  background: #FFFFFF !important;
  border: 1px solid rgba(6, 78, 59, 0.10) !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  padding: 6px !important;
  overflow: hidden !important;
}
__S12__ .kh-rs-logo {
  width: 100% !important;
  height: 100% !important;
  object-fit: contain !important;
  display: block !important;
}
__S12__ .kh-rs-title {
  margin: 0 !important;
  background: transparent !important;
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
  font-size: clamp(24px, 6.3vw, 30px) !important;
  font-weight: 900 !important;
  line-height: 1.26 !important;
  letter-spacing: 0.2px !important;
  text-shadow: 0 2px 14px rgba(0, 0, 0, 0.32) !important;
  animation: khRsTextFade 0.45s ease-out 0.14s both !important;
}
__S12__ .kh-rs-ornament {
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 8px !important;
  margin: 10px auto 10px auto !important;
  width: 155px !important;
  background: transparent !important;
  animation: khRsTextFade 0.45s ease-out 0.18s both !important;
}
__S12__ .kh-rs-orn-line {
  flex: 1 !important;
  height: 1.5px !important;
  background: linear-gradient(90deg, transparent, rgba(229, 193, 88, 0.85), transparent) !important;
}
__S12__ .kh-rs-orn-gem {
  width: 6px !important;
  height: 6px !important;
  background: #F3D785 !important;
  transform: rotate(45deg) !important;
  box-shadow: 0 0 8px rgba(243, 215, 133, 0.65) !important;
}
__S12__ .kh-rs-region {
  margin: 0 0 2px 0 !important;
  background: transparent !important;
  color: #E7C873 !important;
  -webkit-text-fill-color: #E7C873 !important;
  font-size: clamp(13px, 3.5vw, 14.5px) !important;
  font-weight: 700 !important;
  line-height: 1.4 !important;
  animation: khRsTextFade 0.45s ease-out 0.22s both !important;
}
__S12__ .kh-rs-dept {
  margin: 0 0 10px 0 !important;
  background: transparent !important;
  color: #FDE68A !important;
  -webkit-text-fill-color: #FDE68A !important;
  font-size: clamp(15px, 4.1vw, 17px) !important;
  font-weight: 800 !important;
  line-height: 1.4 !important;
  animation: khRsTextFade 0.45s ease-out 0.25s both !important;
}
__S12__ .kh-rs-sub {
  margin: 0 0 20px 0 !important;
  background: transparent !important;
  color: rgba(236, 253, 245, 0.84) !important;
  -webkit-text-fill-color: rgba(236, 253, 245, 0.84) !important;
  font-size: clamp(11.5px, 3.1vw, 13px) !important;
  font-weight: 500 !important;
  line-height: 1.5 !important;
  animation: khRsTextFade 0.45s ease-out 0.29s both !important;
}
__S12__ .kh-rs-track {
  width: 176px !important;
  height: 3.5px !important;
  margin: 0 auto !important;
  border-radius: 999px !important;
  background: rgba(255, 255, 255, 0.15) !important;
  overflow: hidden !important;
  position: relative !important;
}
__S12__ .kh-rs-bar {
  width: 100% !important;
  height: 100% !important;
  border-radius: 999px !important;
  background: linear-gradient(90deg, #B88917 0%, #FCE9A6 52%, #D4AF37 100%) !important;
  box-shadow: 0 0 10px rgba(246, 223, 150, 0.55) !important;
  transform-origin: right center !important;
  animation: khRsBarFillRTL __BAR_DUR__ cubic-bezier(0.22, 1, 0.36, 1) 0.08s both !important;
}
@media print {
  #kh-royal-splash, #kh-rs-dismiss-chk { display: none !important; }
}
</style>
<input type="checkbox" id="kh-rs-dismiss-chk" style="display:none!important;" />
<label for="kh-rs-dismiss-chk" id="kh-royal-splash" class="kh-rs-overlay">
<div class="kh-rs-frame"></div>
<div class="kh-rs-corner kh-rs-c-tr"></div>
<div class="kh-rs-corner kh-rs-c-tl"></div>
<div class="kh-rs-corner kh-rs-c-br"></div>
<div class="kh-rs-corner kh-rs-c-bl"></div>
<div class="kh-rs-card">
<div><span class="kh-rs-kicker">المملكة العربية السعودية &nbsp;&nbsp; وزارة الداخلية &nbsp;&nbsp; الأمن العام</span></div>
<div class="kh-rs-medallion"><div class="kh-rs-plate">__LOGO_HTML__</div></div>
<div class="kh-rs-title">منظومة ميدان الخفر</div>
<div class="kh-rs-ornament"><span class="kh-rs-orn-line"></span><span class="kh-rs-orn-gem"></span><span class="kh-rs-orn-line"></span></div>
<div class="kh-rs-region">إدارة مرور منطقة جازان</div>
<div class="kh-rs-dept">قسم مرور محافظة العارضة</div>
<div class="kh-rs-sub">المنصة الرقمية الموحدة للضبط والمحاضر الميدانية</div>
<div class="kh-rs-track"><div class="kh-rs-bar"></div></div>
</div>
</label>"""


def build_luxury_splash_html(*candidates: object) -> str:
    try:
        import streamlit as _st
        _qp = _st.query_params
        if any(_k in _qp for _k in ('gps_auto_done', 'gps_lat', 'gps_lon', 'live_gps', 'kh_cat', 'kh_nav', 'kh_form')):
            return ''
    except Exception:
        pass
    logo_uri = _resolve_emblem_uri(candidates)
    if logo_uri:
        logo_html = f'<img class="kh-rs-logo" src="{logo_uri}" alt="شعار ميدان الخفر" />'
    else:
        logo_html = (
            '<svg viewBox="0 0 80 80" width="76" height="76" xmlns="http://www.w3.org/2000/svg">'
            '<path d="M40 6 L68 18 V42 C68 58 55 70 40 75 C25 70 12 58 12 42 V18 Z" fill="#064E3B" stroke="#D4AF37" stroke-width="3"/>'
            '<text x="40" y="46" text-anchor="middle" fill="#FFFFFF" font-size="14" font-weight="800" font-family="Tajawal,Arial">المرور</text>'
            "</svg>"
        )
    raw_out = (
        _ROYAL_SPLASH_TEMPLATE
        .replace("__S12__", _S12)
        .replace("__LATTICE_URI__", _LATTICE_BG_URI)
        .replace("__LOGO_HTML__", logo_html)
        .replace("__BAR_DUR__", _BAR_DUR)
        .replace("__FADE_DELAY__", _FADE_DELAY)
        .replace("__FADE_DUR__", _FADE_DUR)
    )
    # Strip leading spaces and blank lines so CommonMark (st.markdown) never creates <pre><code> blocks
    return "\n".join(ln.strip() for ln in raw_out.splitlines() if ln.strip())
