import streamlit as st
import streamlit.components.v1 as components
import sqlite3
import json
import base64
import gc
import io
import html
from html.parser import HTMLParser
import os
import tempfile
import random
import hashlib
import re
import uuid
import logging
import khafar_box_fix
from pathlib import Path
from datetime import datetime, timezone, timedelta
from abu_arish_impound import ABU_ARISH_IMPOUND_TEMPLATE
# أعد تحميل قواعد الخيارات قبل الاستيراد حتى لا تبقى نسخة قديمة في ذاكرة السيرفر بعد سحب GitHub.
import importlib as _khafar_importlib_boot
import khafar_choice_rules as _khafar_choice_rules_boot
_khafar_choice_rules_boot = _khafar_importlib_boot.reload(_khafar_choice_rules_boot)
from khafar_choice_rules import (
    ABSENT_DRIVER_SIGNATURE,
    ACCIDENT_DRIVER_STATUS,
    ACCIDENT_INSURANCE_STATUS,
    ACCIDENT_KIND_OPTIONS,
    ACCIDENT_LICENSE_STATUS,
    ACCIDENT_PLATE_STATUS,
    ACCIDENT_RESULT_OPTIONS,
    ACCIDENT_SEIZE_REASONS,
    MULTISELECT_PLACEHOLDER,
    NO_PLATE_VALUE,
    NO_VEHICLE_ROLE_TOKENS,
    SELECT_PLACEHOLDER,
    WALL_BASIS_OPTIONS,
    WALL_CAPACITY_OPTIONS,
    WALL_DAMAGE_OPTIONS,
    WALL_HOME_ROLE,
    WALL_HOME_WAIVER,
    WALL_OWNERSHIP_OPTIONS,
    WALL_SHOP_ROLE,
    WALL_SHOP_WAIVER,
    WALL_WAIVER_SUBJECTS,
    HIT_RUN_ACCIDENT_KINDS,
    HIT_RUN_FLEE_DIRS,
    HIT_RUN_KROKY_ATTACH,
    HIT_RUN_KROKY_BLANK,
    HIT_RUN_KROKY_INTERACTIVE,
    HIT_RUN_KROKY_METHODS,
    HIT_RUN_PARTY_ROLES,
    HIT_RUN_PATROL_OPTIONS,
    HIT_RUN_VEHICLE_KINDS,
    absent_driver_fill,
    annotate_conditional_fields,
    apply_conditional_form_values,
    display_choice,
    driver_is_absent,
    no_vehicle_fill,
    party_has_no_vehicle,
    party_is_pedestrian,
    wall_party_has_no_vehicle,
    wall_waiver_kind,
    wall_waiver_missing_fields,
    wall_waiving_party_index,
    speaker_is_non_driver,
    sanitize_generated_text,
    migrate_multiselect_value,
    migrate_select_value,
    plates_are_absent,
    required_choice_errors,
    stringify_fields_map,
    with_placeholder,
)
_ARCHIVE_LOG = logging.getLogger("khafar.archive")


def _khafar_ensure_fresh_module(mod_name: str) -> None:
    """يعيد تحميل وحدة بايثون إذا تغيّر ملفها على القرص بعد سحب GitHub."""
    try:
        import importlib as _il, os as _os, sys as _sys
        _mod = _sys.modules.get(mod_name)
        _mfile = getattr(_mod, "__file__", None) if _mod is not None else None
        if _mod is None or not _mfile or not _os.path.isfile(_mfile):
            return
        _cur_mt = _os.path.getmtime(_mfile)
        if getattr(_mod, "_KHAFAR_HOT_MTIME", None) == _cur_mt:
            return
        setattr(_mod, "_KHAFAR_HOT_MTIME", _cur_mt)
        _mod = _il.reload(_mod)
        setattr(_mod, "_KHAFAR_HOT_MTIME", _cur_mt)
    except Exception:
        pass


def _khafar_stamp_module_mtime(mod_name: str) -> None:
    try:
        import os as _os, sys as _sys
        _mod = _sys.modules.get(mod_name)
        _mfile = getattr(_mod, "__file__", None) if _mod is not None else None
        if _mod is not None and _mfile and _os.path.isfile(_mfile):
            setattr(_mod, "_KHAFAR_HOT_MTIME", _os.path.getmtime(_mfile))
    except Exception:
        pass


SAIR_FORM_ID = "sair_case_report"


def _load_sair_module():
    _khafar_ensure_fresh_module("sair")
    import sair as _sair_mod

    _khafar_stamp_module_mtime("sair")
    return _sair_mod


def _load_takmeel_module():
    import takmeel as _takmeel_mod

    return _takmeel_mod


def _ensure_preview_studio():
    global _kps
    if _kps is None:
        import khafar_preview_studio as _kps_mod

        _kps = _kps_mod
    return _kps


_kps = None
from khafar_print_portal import KHAFAR_PRINT_PORTAL_CSS
import importlib, khafar_bail; khafar_bail = importlib.reload(khafar_bail) if getattr(khafar_bail, "_KHAFAR_BAIL_VER", "") != "v5" else khafar_bail; khafar_bail.reset_run_state()
import importlib, khafar_med_age; khafar_med_age = importlib.reload(khafar_med_age) if getattr(khafar_med_age, "_KHAFAR_MED_AGE_VER", "") != "v5" else khafar_med_age; khafar_med_age.reset_run_state()

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False

KSA_TZ = timezone(timedelta(hours=3))
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_KHAFAR_APP_LOGO_PATH = os.path.join(_APP_DIR, "khafar_app_logo.jpg")
_PAGE_ICON = _KHAFAR_APP_LOGO_PATH if os.path.exists(_KHAFAR_APP_LOGO_PATH) else "🛡️"

st.set_page_config(
    page_title="قسم مرور العارضة | الإقرارات والمحاضر",
    page_icon=_PAGE_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={"Get Help": None, "Report a bug": None, "About": None},
)
try:
    import khafar_ram_guard as _khafar_ram_guard
    _khafar_ram_guard.enforce_ram_guard()
except Exception:
    _khafar_ram_guard = None

# إخفاء شريط وأزرار وشعارات منصة Streamlit على الشاشة فقط — دون المساس بالطباعة أو ألوان المنظومة.
_KHAFAR_HIDE_ST_PLATFORM_CSS = """
@media screen {
  [data-testid="stDecoration"] { display: none !important; height: 0 !important; visibility: hidden !important; }
  #MainMenu, [data-testid="stMainMenu"], [data-testid="stToolbar"], [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], .stDeployButton, .stAppDeployButton, [data-testid="stStatusWidget"], #GithubIcon { display: none !important; visibility: hidden !important; pointer-events: none !important; }
  footer, [data-testid="stFooter"], [class*="viewerBadge"], [class*="_viewerBadge_"], [data-testid="manage-app-button"], a[href*="streamlit.io/cloud"] { display: none !important; visibility: hidden !important; pointer-events: none !important; }
  header[data-testid="stHeader"] { background: transparent !important; box-shadow: none !important; height: 0 !important; min-height: 0 !important; overflow: hidden !important; }
}
"""
@st.cache_data(show_spinner=False, max_entries=8, ttl=300)
def _cached_platform_hide_css() -> str:
    return '<style id="hide-st-platform-ui">' + _KHAFAR_HIDE_ST_PLATFORM_CSS + "</style>"


st.markdown(_cached_platform_hide_css(), unsafe_allow_html=True)
st.html(
    "<script>\n"
    "(function () {\n"
    "  try {\n"
    "    var cssText = " + json.dumps(_KHAFAR_HIDE_ST_PLATFORM_CSS) + ";\n"
    "    function plant(doc) {\n"
    "      try {\n"
    "        if (!doc || !doc.head) return;\n"
    "        if (doc.getElementById(\"hide-st-platform-ui\")) return;\n"
    "        var styleEl = doc.createElement(\"style\");\n"
    "        styleEl.id = \"hide-st-platform-ui\";\n"
    "        styleEl.textContent = cssText;\n"
    "        doc.head.appendChild(styleEl);\n"
    "      } catch (ePlant) {}\n"
    "    }\n"
    "    plant(document);\n"
    "    plant(window.parent && window.parent.document);\n"
    "  } catch (e) {}\n"
    "})();\n"
    "</script>",
    unsafe_allow_javascript=True,
)

# === KHAFAR_WHITE_GREEN_GOLD_THEME ===
try:
    _khafar_ensure_fresh_module("khafar_theme")
    import khafar_theme as _khafar_theme
    _khafar_theme.apply_theme()
except Exception:
    pass
try:
    st.markdown(
        "<style id=\"khafar-print-portal-css\">" + KHAFAR_PRINT_PORTAL_CSS + "</style>",
        unsafe_allow_html=True,
    )
except Exception:
    pass
# درع الحفظ المحلي وشريط الاتصال — شاشة فقط، بلا مساس بالطباعة أو البصمة.
try:
    _khafar_ensure_fresh_module("khafar_draft_shield")
    import khafar_draft_shield as _khafar_draft_shield
    _shield_boot_done = _khafar_draft_shield.boot_draft_shield()
    del _shield_boot_done
    _khafar_stamp_module_mtime("khafar_draft_shield")
except Exception:
    pass
_khafar_ensure_fresh_module("sig_pad_component")
import sig_pad_component as _sig_pad_module
_sig_pad_component = _sig_pad_module.sig_pad
_khafar_stamp_module_mtime("sig_pad_component")
try:
    import sair as _sair_sig_mod
    _sair_sig_mod.sig_pad = _sig_pad_component
except Exception:
    pass


_KHAFAR_PDF_REV = "khafar_pdf_v54"


def sig_pad(*args, **kwargs):
    """استدعِ لوحة التوقيع بعد إعادة تحميل الوحدة إذا بقيت نسخة قديمة في الذاكرة."""
    _khafar_ensure_fresh_module("sig_pad_component")
    import sig_pad_component as _fresh_sig_pad_module
    return _fresh_sig_pad_module.sig_pad(*args, **kwargs)


from mobile_uploader import khafar_file_uploader
from khafar_device_sync import device_sync
from khafar_gps_bridge import gps_bridge
import khafar_hit_run_kroky as _khafar_hit_run_kroky_boot
_khafar_hit_run_kroky_boot = _khafar_importlib_boot.reload(_khafar_hit_run_kroky_boot)
from khafar_hit_run_kroky import hit_run_kroky
import khafar_hit_run as _hit_run_mod
_hit_run_mod = _khafar_importlib_boot.reload(_hit_run_mod)
import khafar_cloud_vault
_khafar_ensure_fresh_module("khafar_cloud_vault")
import khafar_cloud_vault
import khafar_secugen
khafar_secugen = importlib.reload(khafar_secugen)
import khafar_archive_sections as _kh_arch_sec
_khafar_ensure_fresh_module("khafar_archive_sections")
import khafar_archive_sections as _kh_arch_sec


def _fallback_blank_text(val) -> bool:
    text = str(val or "").strip()
    return text in ("", "-", "—", "–", "None", "none", "null", "{}", "[]", "undefined")


def _fallback_parse_fields_obj(raw) -> dict:
    if isinstance(raw, dict):
        return dict(raw)
    text = str(raw or "").strip()
    if not text.startswith("{"):
        return {}
    try:
        parsed = json.loads(text)
    except Exception:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _fallback_fields_json_blank(raw) -> bool:
    fields = _fallback_parse_fields_obj(raw)
    if not fields:
        return True
    for _key, value in fields.items():
        if not _fallback_blank_text(value):
            return False
    return True


def _vault_fields_json_blank(raw) -> bool:
    fn = getattr(khafar_cloud_vault, "_fields_json_blank", _fallback_fields_json_blank)
    if not callable(fn):
        fn = _fallback_fields_json_blank
    try:
        return bool(fn(raw))
    except Exception:
        return _fallback_fields_json_blank(raw)


def _vault_parse_fields_obj(raw) -> dict:
    fn = getattr(khafar_cloud_vault, "_parse_fields_obj", _fallback_parse_fields_obj)
    if not callable(fn):
        fn = _fallback_parse_fields_obj
    try:
        parsed = fn(raw)
        return parsed if isinstance(parsed, dict) else _fallback_parse_fields_obj(raw)
    except Exception:
        return _fallback_parse_fields_obj(raw)


def _vault_blank_text(val) -> bool:
    fn = getattr(khafar_cloud_vault, "_blank_text", _fallback_blank_text)
    if not callable(fn):
        fn = _fallback_blank_text
    try:
        return bool(fn(val))
    except Exception:
        return _fallback_blank_text(val)


def _load_stats_module():
    import khafar_stats as _stats_mod

    return _stats_mod


def safe_rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()


@st.cache_resource(show_spinner=False)
def get_khafar_app_logo_b64() -> str:
    """هوية التطبيق فقط (khafar_app_logo.jpg) — لا تُستخدم في تقارير/طباعة المرور."""
    if not os.path.exists(_KHAFAR_APP_LOGO_PATH):
        return ""
    try:
        return base64.b64encode(Path(_KHAFAR_APP_LOGO_PATH).read_bytes()).decode("utf-8")
    except Exception:
        return ""


@st.cache_resource(show_spinner=False)
def khafar_build_id() -> str:
    """معرّف الإصدار الحي: آخر Git Commit، مع بديل مستقر إن غاب المستودع."""
    for env_key in ("KHAFAR_BUILD_ID", "STREAMLIT_GIT_SHA", "GITHUB_SHA"):
        env_val = str(os.environ.get(env_key) or "").strip()
        if env_val:
            return env_val[:40]
    try:
        import subprocess

        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=_APP_DIR,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        sha = out.decode("utf-8", errors="ignore").strip()
        if sha:
            return sha[:40]
    except Exception:
        pass
    try:
        stamp = Path(__file__).resolve()
        raw = f"{stamp.stat().st_mtime_ns}:{stamp.stat().st_size}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16]
    except Exception:
        return "khafar-live"


def render_khafar_boot_chrome() -> None:
    """يثبّت خلفية الإقلاع ويخفي شريط المطور قبل اكتمال واجهة Streamlit."""
    st.html(
        """
<style>
[data-testid="stToolbar"], [data-testid="stStatusWidget"], header[data-testid="stHeader"] {
  visibility: hidden;
}
[data-stale="true"], [data-testid="stAppViewBlockContainer"] [data-stale="true"] {
  transition: none !important;
}
#maydan-splash,
#maydan-splash *,
:has(#maydan-splash),
[data-testid="stElementContainer"]:has(#maydan-splash),
[data-testid="stHtml"]:has(#maydan-splash),
[data-stale="true"]:has(#maydan-splash) {
  opacity: 1 !important;
}
</style>
"""
    )


def _running_inside_android_apk() -> bool:
    """اعرف فوراً أن الواجهة تعمل داخل تطبيق الأندرويد عبر الرابط أو User-Agent."""
    try:
        if str(st.query_params.get("apk") or "").strip() == "1":
            return True
    except Exception:
        pass
    try:
        headers = st.context.headers
        user_agent = str(headers.get("User-Agent") or headers.get("user-agent") or "")
        if "KhafarAndroidAPK" in user_agent:
            return True
    except Exception:
        pass
    return False


def render_khafar_welcome_splash() -> None:
    """شاشة تهيئة افتتاحية لمرة واحدة في الجلسة — CSS خالص بدون sleep."""
    if _running_inside_android_apk():
        st.session_state["welcome_splash_done"] = True
        return
    if st.session_state.get("welcome_splash_done"):
        return
    splash_skip_keys = ("gps_lat", "gps_lon", "gps_auto_done", "kh_nav", "kh_cat", "kh_form", "kh_tool")
    now = datetime.now(timezone.utc).timestamp()
    if "welcome_splash_until" not in st.session_state:
        skipped = False
        try:
            skipped = any(k in st.query_params for k in splash_skip_keys)
        except Exception:
            skipped = False
        st.session_state["welcome_splash_shown"] = True
        st.session_state["welcome_splash_until"] = 0.0 if skipped else (now + 5.0)
    if now >= float(st.session_state.get("welcome_splash_until") or 0):
        st.session_state["welcome_splash_done"] = True
        return
    splash_logo = get_khafar_app_logo_b64()
    splash_img = (
        f"<img src='data:image/jpeg;base64,{splash_logo}' alt='شعار منظومة ميدان الخفر' />"
        if splash_logo
        else "<span style='font-size:34px;line-height:1;'>🛡️</span>"
    )
    st.html(
        f"""
<style id="maydan-splash-style">
#maydan-splash-src {{ display: none !important; }}
#maydan-splash {{
  position: fixed; inset: 0; z-index: 999999;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  background: radial-gradient(circle at 50% 42%, #0f5c3a 0%, #073621 72%, #042415 100%);
  direction: rtl; text-align: center;
  font-family: 'Cairo', Tahoma, sans-serif;
  animation: maydanSplashOut 0.6s ease 4.2s forwards;
  opacity: 1 !important;
}}
#maydan-splash img {{
  width: 130px; height: 130px; object-fit: contain; display: block;
  border-radius: 18px;
  box-shadow: 0 6px 20px rgba(0,0,0,0.35);
  filter: drop-shadow(0 0 16px rgba(167, 243, 208, 0.48));
  animation: maydanLogoIn 0.6s ease forwards;
}}
#maydan-splash .kh-by-title {{
  margin: 18px 0 0; padding: 0 18px;
  color: #6ee7b7; font-weight: 800; font-size: 28px; line-height: 1.4;
}}
#maydan-splash .kh-by-sub {{
  margin: 8px 0 0; padding: 0 18px;
  color: #f1f5f9; font-weight: 500; font-size: 16px; line-height: 1.5;
}}
#maydan-splash .kh-by-track {{
  width: 270px; height: 8px; margin-top: 22px;
  border-radius: 999px; background: rgba(255,255,255,0.12);
  overflow: visible; direction: rtl;
}}
#maydan-splash .kh-by-fill {{
  display: block; height: 100%; width: 6%; margin-left: auto; margin-right: 0;
  border-radius: 999px;
  background: linear-gradient(90deg, #a7f3d0 0%, #34d399 45%, #059669 100%);
  box-shadow: 0 0 14px rgba(52, 211, 153, 0.55);
  animation: khBayyinahFill 3.6s ease 0.25s forwards;
}}
@keyframes khBayyinahFill {{
  0% {{ width: 6%; }}
  30% {{ width: 35%; }}
  65% {{ width: 72%; }}
  88% {{ width: 92%; }}
  100% {{ width: 100%; }}
}}
@keyframes maydanLogoIn {{
  from {{ opacity: 0; transform: scale(0.86); }}
  to {{ opacity: 1; transform: scale(1); }}
}}
@keyframes maydanSplashOut {{
  from {{ opacity: 1; visibility: visible; }}
  to {{ opacity: 0; visibility: hidden; pointer-events: none; }}
}}
@media print {{
  #maydan-splash, #maydan-splash-src {{ display: none !important; }}
}}
</style>
<div id="maydan-splash-src" hidden>
  {splash_img}
  <div class="kh-by-title">منظومة ميدان الخفر</div>
  <div class="kh-by-sub">جاري تهيئة المنظومة...</div>
  <div class="kh-by-track"><span class="kh-by-fill"></span></div>
</div>
<script>
(function () {{
  var doc = document;
  var store = sessionStorage;
  try {{
    if (window.parent && window.parent.document && window.parent.document.body) {{
      doc = window.parent.document;
      store = window.parent.sessionStorage || sessionStorage;
    }}
  }} catch (eParent) {{}}
  var doneKey = "maydan_splash_done";
  var atKey = "maydan_splash_at";
  function removeSplash() {{
    try {{
      var old = doc.getElementById("maydan-splash");
      if (old) old.remove();
    }} catch (eRemove) {{}}
  }}
  try {{
    if (store.getItem(doneKey) === "1") {{
      removeSplash();
      return;
    }}
  }} catch (eDone) {{}}
  if (doc.getElementById("maydan-splash")) return;
  var src = document.getElementById("maydan-splash-src");
  if (!src) return;
  var localStyle = document.getElementById("maydan-splash-style");
  if (localStyle && doc !== document && !doc.getElementById("maydan-splash-style")) {{
    (doc.head || doc.documentElement).appendChild(localStyle.cloneNode(true));
  }}
  var el = doc.createElement("div");
  el.id = "maydan-splash";
  el.className = "khafar-welcome-splash";
  el.setAttribute("role", "status");
  el.setAttribute("aria-live", "polite");
  el.innerHTML = src.innerHTML;
  doc.body.appendChild(el);
  var started = 0;
  try {{ started = Number(store.getItem(atKey) || 0); }} catch (eAt) {{}}
  if (!started) {{
    started = Date.now();
    try {{ store.setItem(atKey, String(started)); }} catch (eSet) {{}}
  }}
  var elapsed = Math.max(0, (Date.now() - started) / 1000);
  if (elapsed >= 4.8) {{
    try {{ store.setItem(doneKey, "1"); }} catch (eLate) {{}}
    removeSplash();
    return;
  }}
  var img = el.querySelector("img");
  var fill = el.querySelector(".kh-by-fill");
  el.style.animationDelay = Math.max(0, 4.2 - elapsed) + "s";
  if (img) img.style.animationDelay = (-Math.min(elapsed, 0.6)) + "s";
  if (fill) fill.style.animationDelay = (0.25 - elapsed) + "s";
  var remain = Math.max(0, 4800 - elapsed * 1000);
  setTimeout(function () {{
    try {{ store.setItem(doneKey, "1"); }} catch (eEnd) {{}}
    removeSplash();
  }}, remain);
}})();
</script>
""",
        unsafe_allow_javascript=True,
    )


render_khafar_boot_chrome()
render_khafar_welcome_splash()

from PIL import Image, ImageDraw, ImageOps


@st.cache_resource(show_spinner=False)
def _cached_traffic_logo_file_b64() -> str:
    base_dir = Path(__file__).resolve().parent
    for fname in (
        "traffic_logo.png", "traffic_logo.PNG", "traffic_logo.jpg", "traffic_logo.jpeg",
        "passer_logo.png", "moi_logo.png",
    ):
        fpath = base_dir / fname
        if fpath.exists():
            return base64.b64encode(fpath.read_bytes()).decode("utf-8")
    return ""


_LOGO_OPT_CACHE = {}


def get_traffic_logo_b64(*args, **kwargs) -> str:
    """قراءة شعار المرور الرسمي للتقارير/A4 فقط، مع التصغير المعتمد مسبقاً."""
    _ck = (args, tuple(sorted((kwargs or {}).items())))
    if _ck in _LOGO_OPT_CACHE:
        return _LOGO_OPT_CACHE[_ck]
    cached_logo = _cached_traffic_logo_file_b64()
    if cached_logo:
        _raw = cached_logo
    else:
        try:
            img = Image.new("RGBA", (180, 180), (255, 255, 255, 0))
            draw = ImageDraw.Draw(img)
            draw.ellipse((8, 8, 172, 172), fill=(15, 61, 46, 255), outline=(212, 168, 83, 255), width=6)
            draw.ellipse((28, 28, 152, 152), outline=(255, 255, 255, 230), width=3)
            draw.text((52, 68), "المرور", fill=(255, 255, 255, 255))
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            _raw = base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception:
            _raw = ""
    if not _raw or len(_raw) < 30000:
        _LOGO_OPT_CACHE[_ck] = _raw
        return _raw
    try:
        _im = Image.open(io.BytesIO(base64.b64decode(_raw)))
        _rs = getattr(Image, "Resampling", Image).LANCZOS
        _im.thumbnail((180, 180), _rs)
        _buf = io.BytesIO()
        _im.save(_buf, format="PNG", optimize=True)
        _res = base64.b64encode(_buf.getvalue()).decode("ascii")
    except Exception:
        _res = _raw
    _LOGO_OPT_CACHE[_ck] = _res
    return _res


def format_entity(role_label: str, optional_name: str) -> str:
    r = (role_label or "").strip()
    n = (optional_name or "").strip()
    return f"{r} / {n}" if (r and n) else (r or n)


ATTACH_MAX_PX = 1400
ATTACH_JPEG_QUALITY = 78
SIG_UPLOAD_MAX_PX = 1400
PDF_ATTACH_MAX_BYTES = 4 * 1024 * 1024
MAX_DOCUMENT_ATTACHMENTS = 6
UPLOAD_HELP_CAPTION = "المعرض أو الكاميرا أو ملف PDF — جاهز للجوال والكمبيوتر."


class _NormalizedUpload:
    """واجهة متوافقة مع UploadedFile بعد تطبيع بايتات الجوال."""

    def __init__(self, data: bytes, name: str, mime: str):
        self._buf = io.BytesIO(data or b"")
        self.name = name or "مرفق.bin"
        self.type = mime or "application/octet-stream"
        self.size = len(data or b"")

    def getvalue(self) -> bytes:
        return self._buf.getvalue()

    def read(self, *args, **kwargs):
        return self._buf.read(*args, **kwargs)

    def seek(self, *args, **kwargs):
        return self._buf.seek(*args, **kwargs)

    def tell(self):
        return self._buf.tell()


def _read_upload_bytes(uploaded_file) -> bytes:
    if uploaded_file is None:
        return b""
    try:
        if hasattr(uploaded_file, "getvalue"):
            raw = uploaded_file.getvalue()
        else:
            raw = uploaded_file.read()
    except Exception:
        raw = b""
    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
    except Exception:
        pass
    return raw or b""


def _safe_stem(name: str, fallback: str = "مرفق") -> str:
    stem = Path(str(name or "").strip() or fallback).stem.strip() or fallback
    # أسماء content:// الرقمية أو الفارغة
    if not stem or stem in {".", ".."} or stem.lower() in {"image", "blob", "upload"}:
        return fallback
    return stem[:80]


def _image_to_rgb_white(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in (img.info or {})):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _document_attachment_count(existing_count: int | None = None) -> int:
    if existing_count is not None:
        try:
            return max(0, int(existing_count))
        except Exception:
            return 0
    items = st.session_state.get("attachments")
    if isinstance(items, list):
        return len([a for a in items if isinstance(a, dict)])
    try:
        return len(parse_attachments(st.session_state.get("attachment_b64")))
    except Exception:
        return 0


def normalize_mobile_upload(uploaded_file, *, purpose: str = "attachment", existing_count: int | None = None):
    """
    تطبيع مرفقات الجوال اعتماداً على البايتات الفعلية (لا الامتداد فقط).
    purpose: attachment | signature
    يعيد (ملف_مطبَّع | None, رسالة_خطأ_عربية | None).
    """
    raw = b""
    try:
        if uploaded_file is None:
            return None, "لم يتم اختيار ملف."
        orig_name = (getattr(uploaded_file, "name", None) or "مرفق").strip() or "مرفق"
        raw = _read_upload_bytes(uploaded_file)
        if not raw:
            return None, "الملف فارغ أو تعذّرت قراءته من معرض الجوال."

        if purpose == "attachment" and _document_attachment_count(existing_count) >= MAX_DOCUMENT_ATTACHMENTS:
            return None, "⚠️ يمكن إرفاق 6 ملفات كحد أقصى لكل وثيقة. احذف مرفقاً ثم أعد المحاولة بلطف."

        # PDF عبر البصمة السحرية — حتى لو الاسم بلا امتداد
        if raw[:5] == b"%PDF-" or raw[:4] == b"%PDF":
            if purpose == "signature":
                return None, "⚠️ رفع التوقيع يقبل الصور فقط (وليس PDF)."
            if len(raw) > PDF_ATTACH_MAX_BYTES:
                return None, "⚠️ حجم ملف PDF أكبر من 4 ميغابايت. يرجى إرفاق ملف أصغر حتى يبقى التطبيق خفيفاً."
            stem = _safe_stem(orig_name, "مرفق")
            return _NormalizedUpload(raw, f"{stem}.pdf", "application/pdf"), None

        try:
            img = Image.open(io.BytesIO(raw))
            img = ImageOps.exif_transpose(img)
        except Exception:
            return None, "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF."

        stem = _safe_stem(orig_name, "صورة" if purpose == "attachment" else "توقيع")
        try:
            import khafar_images
            if purpose == "signature":
                # توقيع شفاف أو بخلفية بيضاء — لا يُحوَّل إلى JPEG حتى لا تسود الخلفية في A4
                out = khafar_images.compress_signature_bytes(raw, max_px=SIG_UPLOAD_MAX_PX)
                if not out:
                    return None, "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF."
                return _NormalizedUpload(out, f"{stem}.png", "image/png"), None
            out = khafar_images.compress_photo_bytes(raw, max_px=ATTACH_MAX_PX, quality=ATTACH_JPEG_QUALITY)
            if not out:
                return None, "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF."
            return _NormalizedUpload(out, f"{stem}.jpg", "image/jpeg"), None
        except Exception:
            return None, "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF."
    finally:
        raw = b""
        gc.collect()


def parse_attachments(raw) -> list:
    """قراءة المرفقات من الجلسة أو قاعدة البيانات (يدعم الصيغة القديمة: صورة واحدة Base64)."""
    if not raw:
        return []
    if isinstance(raw, list):
        return [a for a in raw if isinstance(a, dict) and a.get("b64")]
    if not isinstance(raw, str):
        return []
    s = raw.strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            data = json.loads(s)
            if isinstance(data, list):
                return [a for a in data if isinstance(a, dict) and a.get("b64")]
        except Exception:
            return []
    return [{"name": "مرفق.png", "mime": "image/png", "b64": s, "kind": "image"}]


def serialize_attachments(items: list) -> str:
    return json.dumps(items or [], ensure_ascii=False)


def resolve_record_attachments(rec: dict | None) -> list:
    """استخراج المرفقات من أي مصدر متاح في السجل (موحّد للنماذج التي تدعم المرفقات)."""
    rec = rec or {}
    items = parse_attachments(rec.get("attachment_b64"))
    if items:
        return items
    items = parse_attachments(rec.get("attachments"))
    if items:
        return items
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
    return parse_attachments(fields.get("attachment_b64") or fields.get("attachments"))


def build_attachment_section_html(att_items: list | None, *, show: bool = True) -> tuple[str, int]:
    """
    مولّد HTML موحّد لقسم «المرفقات المصورة المعتمدة في التقرير» لكل النماذج.
    صور مباشرة بـ inline-block (أبعاد صريحة) لتظهر في الطباعة/PDF دون انهيار flex/grid.
    يعيد (html, image_count).
    """
    if not show or not att_items:
        return "", 0
    collected: list[tuple[str, str, str]] = []
    image_count = 0
    for att in att_items:
        if not isinstance(att, dict):
            continue
        kind = (att.get("kind") or "image").lower()
        if kind == "pdf":
            collected.append(("pdf", "", ""))
            continue
        b64 = str(att.get("b64") or "").strip()
        if b64.startswith("data:") and "," in b64:
            b64 = b64.split(",", 1)[-1]
        if not b64:
            continue
        image_count += 1
        mime = html.escape(str(att.get("mime") or "image/png"))
        collected.append(("image", mime, b64))
    if not collected:
        return "", 0
    single_image = image_count == 1
    img_w, img_h = ("280px", "175px") if single_image else ("185px", "122px")
    rendered: list[str] = []
    for kind, mime, b64 in collected:
        if kind == "pdf":
            rendered.append(
                '<span class="att-pdf-card">'
                '<span class="att-pdf-icon">📄</span>'
                '<span class="att-pdf-note">مرفق PDF</span>'
                "</span>"
            )
            continue
        rendered.append(
            f'<img class="att-img" src="data:{mime};base64,{b64}" alt="" '
            'style="display:inline-block;vertical-align:middle;'
            f'width:{img_w} !important;height:{img_h} !important;max-height:{img_h} !important;object-fit:contain !important;background:#F8FAFC !important;'
            'padding:4px !important;border:1.5px solid #CBD5E1 !important;border-radius:8px !important;margin:0 !important;'
            'visibility:visible;opacity:1;" />'
        )
    block = (
        '<div class="attachment-section report-attachments page-keep">'
        '<div class="attachment-title">● المرفقات المصورة المعتمدة في التقرير</div>'
        '<div class="attachments-box attachment-grid" '
        'style="display:flex !important;flex-wrap:wrap !important;justify-content:space-evenly !important;align-items:center !important;'
        'gap:18px !important;padding:10px 14px !important;width:100% !important;box-sizing:border-box !important;'
        'page-break-inside:avoid;break-inside:avoid;">'
        f'{"".join(rendered)}</div>'
        "</div>"
    )
    return block, image_count


def rotate_attachment_image_90(att: dict | None) -> dict | None:
    """تدوير مرفق مصور 90° عبر Pillow ROTATE_270 وتحديث البايتات."""
    if not isinstance(att, dict):
        return None
    if (att.get("kind") or "image").lower() == "pdf":
        return None
    try:
        raw = base64.b64decode(str(att.get("b64") or ""), validate=False)
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        img = img.transpose(Image.Transpose.ROTATE_270)
        if img.mode not in ("RGB", "L"):
            img = _image_to_rgb_white(img) if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
        elif img.mode == "L":
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90, optimize=True)
        out = dict(att)
        out["b64"] = base64.b64encode(buf.getvalue()).decode("ascii")
        out["mime"] = "image/jpeg"
        out["kind"] = "image"
        name = str(out.get("name") or "مرفق.jpg")
        stem = name.rsplit(".", 1)[0] if "." in name else name
        out["name"] = f"{stem}.jpg"
        return out
    except Exception:
        return None


def process_uploaded_attachment(uploaded_file, *, purpose: str = "attachment", existing_count: int | None = None) -> dict | None:
    """معالجة مرفق جوال بعد التطبيع: PDF كما هو أو صورة JPEG مضغوطة."""
    if uploaded_file is None:
        return None
    normalized, err = normalize_mobile_upload(uploaded_file, purpose=purpose, existing_count=existing_count)
    if err or normalized is None:
        return None
    raw = normalized.getvalue()
    if not raw:
        return None
    mime = (normalized.type or "").lower()
    fname = normalized.name
    kind = "pdf" if mime == "application/pdf" or fname.lower().endswith(".pdf") else "image"
    return {
        "name": fname,
        "mime": mime or ("application/pdf" if kind == "pdf" else "image/jpeg"),
        "b64": base64.b64encode(raw).decode("utf-8"),
        "kind": kind,
        "orig_name": getattr(uploaded_file, "name", None) or fname,
    }


def process_uploaded_attachment_with_status(
    uploaded_file,
    *,
    purpose: str = "attachment",
    existing_count: int | None = None,
) -> tuple[dict | None, str | None]:
    """مثل process_uploaded_attachment مع رسالة خطأ عربية واضحة."""
    if uploaded_file is None:
        return None, "لم يتم اختيار ملف."
    item = process_uploaded_attachment(uploaded_file, purpose=purpose, existing_count=existing_count)
    if not item:
        # أعد رسالة أوضح من التطبيع
        _, err = normalize_mobile_upload(uploaded_file, purpose=purpose, existing_count=existing_count)
        return None, err or "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF."
    return item, None


def attachment_fingerprint(item: dict) -> str:
    return hashlib.sha1(f"{item.get('orig_name') or item.get('name')}|{item.get('b64', '')[:64]}".encode("utf-8")).hexdigest()


# =====================================================================
# 1. الهوية البصرية الخضراء الداكنة والذهبية
# =====================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700;800;900&family=Tajawal:wght@700;800;900&family=JetBrains+Mono:wght@600&display=swap');

:root {
    --bg-main: #071A14;
    --bg-card: #0E2920;
    --bg-emerald-dark: #0A211A;
    --bg-emerald-mid: #0D4A35;
    --emerald-accent: #146C4E;
    --emerald-bright: #1A8A62;
    --gold-main: #D4AF37;
    --gold-soft: #E5C158;
    --med-main: #146C4E;
    --med-soft: #E5C158;
    --text-light: #FFFFFF;
    --text-muted: #D1D5DB;
}

/* حماية الطباعة العامة — لا تتسرب ألوان الواجهة الداكنة */
@media print {
    html, body, .stApp {
        background: #ffffff !important;
        overflow: visible !important;
        height: auto !important;
        min-height: 0 !important;
        -webkit-text-size-adjust: 100% !important;
        text-size-adjust: 100% !important;
        -webkit-print-color-adjust: exact !important;
        print-color-adjust: exact !important;
    }
    @page { size: A4 portrait; margin: 5mm; }
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, .block-container {
        direction: rtl !important;
        transform: none !important;
        width: 100% !important;
        height: auto !important;
        min-height: 0 !important;
        max-height: none !important;
        overflow: visible !important;
        padding: 0 !important;
        margin: 0 !important;
        background: #ffffff !important;
        color: #000000 !important;
    }
    .stButton, [data-testid="stHorizontalBlock"], [data-testid="stVerticalBlockBorderWrapper"],
    .stTabs, header, footer, [data-testid="stHeader"], [data-testid="stToolbar"],
    [data-testid="stSidebar"], [data-testid="stDecoration"],
    .khafar-top-header, .compact-status-bar, .khafar-nav-capsule,
    .khafar-welcome-splash, .khafar-welcome-splash *,
    .khafar-splash-scan, .khafar-splash-glow, .khafar-splash-bar,
    .khafar-top-header::before, .khafar-top-header::after,
    .status-chip.status-ready .status-dot, .status-chip.status-ready::before {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        animation: none !important;
        background: none !important;
        box-shadow: none !important;
    }
}

@media screen {
html, body, .stApp {
    font-family: 'Cairo', sans-serif !important;
    direction: rtl;
    text-align: right;
    color-scheme: light !important;
}
.stApp {
    color: #0F172A !important;
    background-color: #F4F7F5 !important;
    background-image: none !important;
}
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] span,
.stApp [data-testid="stMarkdownContainer"] li {
    color: inherit;
}

header[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="manage-app-button"],
.stDeployButton,
#MainMenu,
footer,
footer[data-testid="stFooter"],
.stAppDeployButton,
[class*="viewerBadge"],
[class*="_viewerBadge"],
[class*="_link_gzau3"],
[class*="profileContainer"],
[class*="_profileContainer"],
[class*="profilePreview"],
[class*="_profilePreview"],
a[href*="streamlit.io"],
a[href*="share.streamlit.io/user"],
img[src*="avatars.githubusercontent.com"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    height: 0 !important;
    min-height: 0 !important;
    width: 0 !important;
}
.stApp iframe[height="0"] {
    height: 0px !important;
    margin: -1rem 0 0 0 !important;
    display: block !important;
    border: none !important;
    overflow: hidden !important;
}
.stApp [data-testid="stHtml"]:has(> script),
.stApp [data-testid="stElementContainer"]:has([data-testid="stHtml"] > script):not(:has(canvas)):not(:has(iframe:not([height="0"]))) {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
}
.stApp [data-testid="collapsedControl"] { display: none !important; }
.stApp section[data-testid="stSidebar"] { display: none !important; }
.stApp .block-container,
.stApp [data-testid="stMainBlockContainer"],
.stApp [data-testid="stAppViewBlockContainer"] {
    padding-top: max(0.5rem, env(safe-area-inset-top, 0px)) !important;
    margin-top: 0 !important;
    padding-bottom: 1.4rem !important;
    padding-left: 12px !important;
    padding-right: 12px !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    overflow-x: hidden !important;
}
.stApp :is([data-testid="stElementContainer"], .element-container, [data-testid="element-container"]):has([data-testid="stMarkdownContainer"] > :is(style, script)):not(:has([data-testid="stMarkdownContainer"] > :not(style):not(script))) {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
}
.stApp :is([data-testid="stElementContainer"], .element-container, [data-testid="element-container"]):is([height="0"], [height="0px"], :has([data-testid="stHtml"] > script):not(:has([data-testid="stHtml"] > :not(script)))):not(:has(:is(.khafar-top-header, .compact-status-bar, .khafar-nav-capsule, .a4-sheet, .a4-paper, .a4-page-frame, canvas))),
.stApp :is([data-testid="stElementContainer"], .element-container, [data-testid="element-container"]):has(:is(iframe[height="0"], iframe[height="0px"])):not(:has(iframe:not([height="0"]):not([height="0px"]))):not(:has(:is(.khafar-top-header, .compact-status-bar, .khafar-nav-capsule, .a4-sheet, .a4-paper, .a4-page-frame, canvas))) {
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
.stApp :is([data-testid="stElementContainer"], .element-container):has(.khafar-top-header) {
    margin-top: 0 !important;
    padding-top: 0 !important;
    overflow: visible !important;
}
.stApp :is([data-testid="stElementContainer"], .element-container):has(#kh-royal-splash),
.stApp :is([data-testid="stElementContainer"], .element-container, [data-testid="stHtml"]):has(#maydan-splash) {
    position: absolute !important;
    width: 0 !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
    border: 0 !important;
}
#kh-rs-dismiss-chk {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
@media only screen and (max-width: 820px) {
    .stApp .block-container,
    .stApp .block-container h1,
    .stApp .block-container h2,
    .stApp .block-container h3,
    .stApp .block-container label,
    .stApp .block-container p,
    .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stWidgetLabel"],
    .stApp [data-testid="stWidgetLabel"] p {
        max-width: 100% !important;
        box-sizing: border-box !important;
        overflow-wrap: anywhere !important;
        word-break: normal !important;
        margin-left: 0 !important;
        margin-right: 0 !important;
    }
    .stApp .main, .stApp [data-testid="stAppViewContainer"], .stApp [data-testid="stMain"] {
        overflow-x: hidden !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
    }
}

.stApp, .stApp [data-testid="stAppViewContainer"], .stApp [data-testid="stAppViewBlockContainer"] {
    background-color: #F4F7F5 !important;
    color: #0F172A !important;
}

.stApp .khafar-top-header {
    position: relative;
    margin-top: 0 !important;
    overflow: hidden;
    background-color: #0B5D3B;
    background-image: none;
    border: 1.5px solid #C5A059;
    border-radius: 14px 14px 0 0;
    padding: 12px 14px 10px 14px;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.28);
    height: auto !important;
    min-height: 0 !important;
    max-height: none;
}
.stApp .khafar-top-header > * {
    position: relative;
    z-index: 1;
}
.stApp .header-brand-row {
    display: flex;
    justify-content: flex-start;
    align-items: center;
    gap: 10px;
    flex-wrap: nowrap;
}
.stApp .header-brand-inline {
    display: flex;
    align-items: center;
    gap: 10px;
    flex: 1 1 auto;
    min-width: 0;
}
.stApp .header-text-stack {
    display: flex;
    flex-direction: column;
    gap: 2px;
    flex: 1 1 auto;
    min-width: 0;
    text-align: right;
}
.stApp .official-line-1,
.stApp .official-line-2 {
    line-height: 1.35;
    font-weight: 800;
    color: #FFFFFF;
    font-size: 12px;
    text-align: right;
    white-space: normal;
    overflow-wrap: normal;
    word-break: keep-all;
}
.stApp .official-line-2 {
    color: #E5C158;
    font-size: 12.5px;
}
.stApp .official-5lines,
.stApp .official-5lines-compact {
    line-height: 1.35;
    font-weight: 800;
    color: #FFFFFF;
    font-size: 11.5px;
    text-align: right;
    flex: 1;
    min-width: 0;
}
.stApp .official-5lines-compact .dept-line {
    color: #E5C158;
    font-size: 12.5px;
    margin-top: 2px;
}
.stApp .header-ui-title {
    display: block;
    flex: 0 1 auto;
    height: auto !important;
    min-height: 0 !important;
    margin: 2px 0 0 0;
    padding: 0;
    font-weight: 900;
    font-size: 1.2rem;
    line-height: 1.25;
    color: #E5C158;
    text-align: right;
    white-space: normal;
}
.stApp .header-status-inline { display: none !important; }
.stApp .logo-frame {
    width: 54px;
    height: 54px;
    min-width: 54px;
    border-radius: 12px;
    background: #ffffff;
    border: 2px solid #D4AF37;
    padding: 2px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.22);
    flex-shrink: 0;
}
@media (max-width: 768px) {
    .stApp .khafar-top-header {
        padding: 10px 12px !important;
        height: auto !important;
        min-height: 0 !important;
        max-height: 135px;
    }
    .stApp .header-brand-row {
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
        gap: 6px !important;
    }
    .stApp .header-brand-inline { gap: 8px !important; }
    .stApp .logo-frame {
        width: 48px !important;
        height: 48px !important;
        min-width: 48px !important;
    }
    .stApp .official-line-1 { font-size: 11px !important; }
    .stApp .official-line-2 { font-size: 11.5px !important; }
    .stApp .header-ui-title {
        font-size: 1.02rem !important;
        margin-top: 3px !important;
    }
    .stApp .compact-status-bar {
        padding: 6px 8px !important;
        gap: 5px !important;
    }
    .stApp .compact-status-bar .status-chip {
        font-size: 10.5px !important;
        padding: 2px 7px !important;
    }
}
.stApp .logo-frame img {
    width: 100%;
    height: 100%;
    max-width: none;
    max-height: none;
    object-fit: cover;
    transform: scale(1.15);
    display: block;
}

.stApp .compact-status-bar {
    background: #0A211A;
    border-left: 1px solid rgba(212, 175, 55, 0.25);
    border-right: 1px solid rgba(212, 175, 55, 0.25);
    border-bottom: 2px solid #D4AF37;
    border-radius: 0 0 12px 12px;
    padding: 7px 10px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    margin-bottom: 10px;
}
.stApp .compact-status-bar .status-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.25);
    color: #FFFFFF;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    line-height: 1.35;
}
.stApp .compact-status-bar .status-chip.status-ready .status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #22c55e;
    box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.55);
    animation: khafarStatusPulse 2.2s ease-out infinite;
    flex-shrink: 0;
}
@keyframes khafarStatusPulse {
    0% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.55); }
    70% { box-shadow: 0 0 0 8px rgba(34, 197, 94, 0); }
    100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0); }
}

/* ===== شاشة ترحيب تقنية لمرة واحدة (CSS خالص — بدون sleep/rerun) ===== */
.khafar-welcome-splash {
    position: fixed;
    inset: 0;
    z-index: 999999;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 14px;
    text-align: center;
    color: #f8fafc;
    font-family: 'Cairo', 'Tajawal', Tahoma, sans-serif;
    pointer-events: none !important;
    overflow: hidden;
    background-color: #022c22;
    background-image:
        linear-gradient(165deg, #022c22 0%, #064e3b 58%, #022c22 100%),
        linear-gradient(rgba(212, 175, 55, 0.09) 1px, transparent 1px),
        linear-gradient(90deg, rgba(212, 175, 55, 0.09) 1px, transparent 1px),
        linear-gradient(135deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
    background-size: auto, 32px 32px, 32px 32px, 64px 64px;
    animation: khafarWelcomeSplash 2s ease forwards;
}
.khafar-splash-scan {
    position: absolute;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, rgba(212, 175, 55, 0.55), transparent);
    box-shadow: 0 0 12px rgba(212, 175, 55, 0.35);
    animation: khafarSplashScan 1.6s linear infinite;
    pointer-events: none;
}
.khafar-splash-glow {
    width: 145px;
    height: 145px;
    border-radius: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #ffffff;
    padding: 6px;
    box-sizing: border-box;
    border: 2px solid rgba(212, 175, 55, 0.85);
    box-shadow:
        0 0 0 6px rgba(212, 175, 55, 0.12),
        0 0 0 10px rgba(6, 78, 59, 0.18),
        0 0 28px rgba(212, 175, 55, 0.35);
    animation: khafarSplashGlow 1.6s ease-in-out infinite;
    overflow: hidden;
}
.khafar-splash-glow img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
    border-radius: 18px;
    background: #ffffff;
}
.khafar-splash-title {
    margin: 0;
    padding: 0 18px;
    font-size: clamp(15px, 3.6vw, 20px);
    font-weight: 800;
    line-height: 1.45;
    color: #f8fafc;
    text-shadow: 0 1px 8px rgba(0, 0, 0, 0.35);
    max-width: 92vw;
}
.khafar-splash-sub {
    margin: 0;
    font-size: 12.5px;
    font-weight: 600;
    color: rgba(229, 193, 88, 0.92);
    letter-spacing: 0.02em;
}
.khafar-splash-bar {
    width: min(220px, 56vw);
    height: 3px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.12);
    overflow: hidden;
    margin-top: 2px;
}
.khafar-splash-bar > span {
    display: block;
    height: 100%;
    width: 0;
    border-radius: inherit;
    background: linear-gradient(90deg, #a37a2c, #d4af37, #f5e6a8);
    animation: khafarSplashBar 1.55s ease-out forwards;
}
@keyframes khafarWelcomeSplash {
    0%, 80% { opacity: 1; visibility: visible; }
    100% { opacity: 0; visibility: hidden; pointer-events: none; }
}
@keyframes khafarSplashScan {
    0% { top: 8%; opacity: 0; }
    15% { opacity: 1; }
    85% { opacity: 1; }
    100% { top: 92%; opacity: 0; }
}
@keyframes khafarSplashGlow {
    0%, 100% {
        box-shadow:
            0 0 0 6px rgba(212, 175, 55, 0.10),
            0 0 0 10px rgba(6, 78, 59, 0.14),
            0 0 22px rgba(212, 175, 55, 0.28);
    }
    50% {
        box-shadow:
            0 0 0 10px rgba(212, 175, 55, 0.16),
            0 0 0 14px rgba(6, 78, 59, 0.22),
            0 0 34px rgba(212, 175, 55, 0.42);
    }
}
@keyframes khafarSplashBar {
    from { width: 0%; }
    to { width: 100%; }
}
.stApp .compact-status-bar .status-chip.gold {
    background: #13382B;
    border-color: rgba(212, 175, 55, 0.45);
    color: #E5C158;
}
.stApp .compact-status-bar .status-chip.gps {
    font-family: 'JetBrains Mono', monospace !important;
    direction: ltr;
    unicode-bidi: isolate;
    color: #FFFFFF;
    background: #0E2920;
}
.stApp .compact-status-bar .status-chip.time {
    background: #0E2920;
    border-color: rgba(212, 175, 55, 0.25);
    color: #FFFFFF;
}
.stApp .gps-locate-btn {
    border: 1px solid rgba(212, 175, 55, 0.7);
    background: #0E2920;
    color: #E5C158;
    border-radius: 999px;
    font-family: 'Cairo', sans-serif;
    font-weight: 800;
    font-size: 11px;
    line-height: 1.35;
    padding: 3px 10px;
    cursor: pointer;
    max-width: 100%;
    white-space: normal;
    text-align: center;
}
.stApp .gps-locate-btn:disabled { opacity: 0.7; cursor: wait; }
.stApp .gps-map-link {
    color: #E5C158;
    font-size: 11px;
    font-weight: 800;
    text-decoration: none;
    padding: 2px 4px;
}
.stApp .gps-mono-box {
    font-family: 'JetBrains Mono', monospace !important;
    direction: ltr;
    display: inline-block;
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.25);
    color: #FFFFFF;
    padding: 2px 10px;
    border-radius: 6px;
    font-size: 12.5px;
}
.stApp .time-auto-box {
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.25);
    color: #FFFFFF;
    padding: 2px 10px;
    border-radius: 6px;
    font-size: 12px;
}

/* بطاقات أطراف إقرار الصلح والتنازل — تمييز بصري فقط */
.stApp div[data-testid="stVerticalBlockBorderWrapper"]:has(.settlement-party-banner) {
    border: 1.5px solid rgba(251, 191, 36, 0.65) !important;
    background: rgba(0, 0, 0, 0.14) !important;
    border-radius: 12px !important;
    padding: 12px 14px 14px 14px !important;
    margin: 0 0 20px 0 !important;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}
.stApp .settlement-party-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    background: linear-gradient(90deg, #0b1f18 0%, #123528 55%, #0b1f18 100%);
    border: 1px solid rgba(212, 175, 55, 0.55);
    border-right: 5px solid #D4AF37;
    border-radius: 10px;
    padding: 10px 14px;
    margin: 0 0 12px 0;
    color: #FFFFFF;
    font-weight: 800;
    font-size: 15px;
    line-height: 1.45;
    direction: rtl;
}
.stApp .settlement-party-banner .party-num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 28px;
    height: 28px;
    border-radius: 8px;
    background: #D4AF37;
    color: #0b1f18;
    font-weight: 900;
    font-size: 14px;
}
.stApp .settlement-party-banner .party-role {
    color: #F3E0A8;
    font-size: 13px;
    font-weight: 700;
}

.stApp .hero-shift-card,
.stApp .khafar-form-header-card {
    background: #F8FAFC !important;
    border: 1.5px solid #CBD5E1 !important;
    border-right: 5px solid #047857 !important;
    border-radius: 14px;
    padding: 16px 20px;
    margin-bottom: 18px;
    box-shadow: none;
    color: #064E3B !important;
}
.stApp .hero-eyebrow,
.stApp .khafar-form-header-sub { color: #334155 !important; font-size: 13.5px; font-weight: 600 !important; margin-bottom: 4px; }
.stApp .hero-title,
.stApp .khafar-form-header-title { color: #064E3B !important; font-size: 22px; font-weight: 800 !important; margin: 0 0 8px 0; }
.stApp .hero-desc { color: #334155; font-size: 13.5px; line-height: 1.75; margin-bottom: 14px; }
.stApp .khafar-form-header-badge,
.stApp .hero-shift-card [class*="badge-"] {
    background: #DCFCE7 !important;
    border: 1px solid #86EFAC !important;
    color: #065F46 !important;
    font-weight: 700 !important;
}
.stApp .shift-summary-inner {
    background: rgba(7, 26, 20, 0.65);
    border: 1px solid rgba(212, 175, 55, 0.25);
    border-radius: 12px;
    padding: 12px 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
}

.stApp .sec-heading-green {
    border-right: 4px solid #D4AF37;
    padding-right: 12px;
    margin: 20px 0 12px 0;
    display: flex;
    align-items: center;
    gap: 12px;
}
@media only screen {
    .stApp .kh-arch-filter-mark { display: none !important; height: 0 !important; }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 8px !important;
        width: 100% !important;
        max-width: 100% !important;
        overflow-x: hidden !important;
        direction: rtl !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] > div,
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stColumn"],
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="column"] {
        flex: 1 1 156px !important;
        min-width: min(100%, 148px) !important;
        max-width: 100% !important;
        width: auto !important;
        box-sizing: border-box !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton {
        width: 100% !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton > button {
        width: 100% !important;
        min-height: 58px !important;
        border-radius: 14px !important;
        border: 1.5px solid #86EFAC !important;
        background: #FFFFFF !important;
        color: #064E3B !important;
        font-weight: 800 !important;
        font-size: 13px !important;
        line-height: 1.35 !important;
        white-space: normal !important;
        text-align: center !important;
        padding: 8px 10px !important;
        overflow-wrap: anywhere !important;
        direction: rtl !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton > button p {
        white-space: normal !important;
        text-align: center !important;
        overflow-wrap: anywhere !important;
        color: inherit !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton > button[kind="primary"],
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton > button[data-testid="stBaseButton-primary"] {
        background: linear-gradient(180deg, #0B5D3B 0%, #064E3B 100%) !important;
        border-color: #C5A059 !important;
        color: #FACC15 !important;
    }
}
@media only screen and (max-width: 820px) {
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
        overflow-x: hidden !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] > div,
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stColumn"] {
        flex: none !important;
        min-width: 0 !important;
        max-width: 100% !important;
        width: 100% !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.kh-arch-filter-mark) + div [data-testid="stHorizontalBlock"] div.stButton > button {
        min-height: 62px !important;
        font-size: 12.4px !important;
    }
}
.stApp .sec-heading-gold {
    border-right: 4px solid #D4AF37;
    padding-right: 12px;
    margin: 24px 0 12px 0;
    display: flex;
    align-items: center;
    gap: 12px;
}
.stApp .sec-heading-med {
    border-right: 4px solid #D4AF37;
    padding-right: 12px;
    margin: 24px 0 12px 0;
    display: flex;
    align-items: center;
    gap: 12px;
}
.stApp .badge-green, .stApp .badge-gold, .stApp .badge-med, .stApp .badge-tak {
    background: #DCFCE7;
    border: 1px solid #86EFAC;
    color: #065F46;
    font-size: 12px;
    font-weight: 700;
    padding: 2px 11px;
    border-radius: 20px;
}

.stApp .form-item-card {
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 12px;
    padding: 8px 12px;
    margin-bottom: 4px;
    transition: all 0.2s ease;
}
.stApp .form-item-card:hover {
    border-color: #0B5D3B;
    background: #F4F7F5;
}
.stApp .form-open-hint { font-size: 11px; color: #0F172A; margin: 0 0 2px 0; }

/* شريط التنقل الرئيسي — Segmented Capsule (4 تبويبات) */
.stApp .khafar-nav-capsule {
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 999px;
    padding: 6px 8px;
    margin: 4px 0 10px 0;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22);
}
.stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"],
.stApp .khafar-nav-row [data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 6px !important;
    width: 100% !important;
}
.stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] > div,
.stApp .khafar-nav-row [data-testid="stHorizontalBlock"] > div,
.stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="column"],
.stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stColumn"] {
    flex: 1 1 0 !important;
    min-width: 0 !important;
    width: auto !important;
    max-width: 25% !important;
}
.stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] div.stButton > button {
    min-height: 42px !important;
    border-radius: 999px !important;
    font-weight: 800 !important;
    font-size: 13.5px !important;
    padding: 0.4rem 0.35rem !important;
    white-space: nowrap !important;
}
@media (min-width: 769px) {
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"],
    .stApp .khafar-nav-row [data-testid="stHorizontalBlock"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] > div {
        max-width: 25% !important;
    }
}
@media (max-width: 768px) {
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"],
    .stApp .khafar-nav-row [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
        width: 100% !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] > div,
    .stApp .khafar-nav-row [data-testid="stHorizontalBlock"] > div {
        flex: none !important;
        min-width: 0 !important;
        max-width: 100% !important;
        width: 100% !important;
    }
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] div.stButton > button,
    .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] div.stButton > button p {
        font-size: 12.5px !important;
        min-height: 44px !important;
        line-height: 1.25 !important;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
    }
}
/* لوحة الإحصائيات — شاشة فقط */
.stApp .khafar-stats-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin: 8px 0 14px 0;
}
.stApp .khafar-stats-kpi {
    background: linear-gradient(160deg, #0E2920 0%, #071A14 100%);
    border: 1.5px solid rgba(212, 175, 55, 0.45);
    border-radius: 14px;
    padding: 12px 12px 10px;
    color: #ffffff;
    min-height: 104px;
}
.stApp .khafar-stats-kpi .k-label { font-size: 12.5px; font-weight: 800; color: #E5C158; margin-bottom: 6px; }
.stApp .khafar-stats-kpi .k-val { font-size: 28px; font-weight: 900; color: #ffffff; line-height: 1.1; }
.stApp .khafar-stats-kpi .k-sub { font-size: 12px; font-weight: 700; color: #D1D5DB; margin-top: 6px; }
.stApp .khafar-stats-card {
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.35);
    border-radius: 14px;
    padding: 12px;
    margin: 0 0 12px 0;
    color: #ffffff;
}
.stApp .khafar-stats-title { font-size: 14px; font-weight: 900; color: #E5C158; margin: 0 0 10px 0; }
.stApp .khafar-stats-subtitle { font-size: 13px; font-weight: 800; color: #ffffff; margin: 12px 0 8px 0; }
.stApp .khafar-stats-bar-row { margin: 0 0 10px 0; }
.stApp .khafar-stats-bar-lab {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 12.5px; font-weight: 700; color: #F3F4F6; margin-bottom: 4px; gap: 8px;
}
.stApp .khafar-stats-bar-track {
    height: 10px; border-radius: 999px; background: rgba(10, 33, 26, 0.9);
    border: 1px solid rgba(212, 175, 55, 0.25); overflow: hidden;
}
.stApp .khafar-stats-bar-fill {
    height: 100%; border-radius: 999px;
    background: linear-gradient(90deg, #146C4E 0%, #D4AF37 100%);
}
.stApp .khafar-stats-bar-fill.alt {
    background: linear-gradient(90deg, #0D4A35 0%, #E5C158 100%);
}
.stApp .khafar-stats-top { list-style: none; margin: 0; padding: 0; }
.stApp .khafar-stats-top li {
    display: flex; justify-content: space-between; gap: 10px;
    padding: 7px 0; border-bottom: 1px solid rgba(212, 175, 55, 0.18);
    font-size: 12.5px; font-weight: 700; color: #F9FAFB;
}
.stApp .khafar-stats-top li b { color: #D4AF37; }
.stApp .khafar-stats-peak {
    display: inline-block; margin-right: 6px; padding: 1px 7px;
    border-radius: 999px; background: #D4AF37; color: #071A14;
    font-size: 10px; font-weight: 900;
}
@media (max-width: 768px) {
    .stApp .khafar-stats-kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
    }
    .stApp .khafar-stats-kpi { min-height: 96px; padding: 10px; }
    .stApp .khafar-stats-kpi .k-val { font-size: 24px; }
}
.stApp .khafar-form-grid div.stButton > button,
.stApp div[data-testid="stTabs"] div.stButton > button {
    background: #FFFFFF !important;
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
    border: 2px solid #0B5D3B !important;
    border-right: 4px solid #C5A059 !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    font-size: 16px !important;
    min-height: 54px !important;
    height: auto !important;
    text-align: right !important;
    justify-content: flex-start !important;
    align-items: flex-start !important;
    padding: 12px 16px !important;
    white-space: normal !important;
    line-height: 1.45 !important;
    box-shadow: none !important;
    overflow: visible !important;
    text-overflow: unset !important;
}
.stApp .khafar-form-grid div.stButton > button p,
.stApp .khafar-form-grid div.stButton > button span,
.stApp div[data-testid="stTabs"] div.stButton > button p,
.stApp div[data-testid="stTabs"] div.stButton > button span {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
    text-align: right !important;
    line-height: 1.4 !important;
    font-size: inherit !important;
    margin: 0 !important;
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
}
.stApp .khafar-form-grid div.stButton > button:hover,
.stApp div[data-testid="stTabs"] div.stButton > button:hover {
    background: #F4F7F5 !important;
    border-color: #09482E !important;
    border-right: 4px solid #C5A059 !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 14px rgba(0, 0, 0, 0.22) !important;
}
.stApp .khafar-form-grid div.stButton > button[kind="primary"],
.stApp div[data-testid="stTabs"] div.stButton > button[kind="primary"] {
    background: #0B5D3B !important;
    border: 2px solid #C5A059 !important;
    border-right: 4px solid #C5A059 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
.stApp .khafar-form-grid div.stButton > button[kind="primary"] p,
.stApp .khafar-form-grid div.stButton > button[kind="primary"] span,
.stApp div[data-testid="stTabs"] div.stButton > button[kind="primary"] p,
.stApp div[data-testid="stTabs"] div.stButton > button[kind="primary"] span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

div[data-testid="stHorizontalBlock"] div.stButton > button {
    padding: 0.48rem 0.55rem !important;
    font-size: 13px !important;
    min-height: 2.55rem !important;
    white-space: normal !important;
    line-height: 1.35 !important;
}

/* تبويبات الأقسام الأربعة — هوية موحدة بدون سماوي/بنفسجي */
.stApp div[data-baseweb="tab-list"],
.stApp [data-testid="stTabs"] [role="tablist"] {
    display: grid !important;
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 12px !important;
    width: 100% !important;
    background: #0A211A !important;
    padding: 10px !important;
    border-radius: 16px !important;
    border: 1.5px solid rgba(212, 175, 55, 0.28) !important;
    margin: 14px 0 18px 0 !important;
}
.stApp div[data-baseweb="tab-highlight"],
.stApp [data-testid="stTabs"] .react-aria-SelectionIndicator {
    display: none !important;
}
.stApp div[data-testid="stTabs"] button[data-baseweb="tab"],
.stApp [data-testid="stTabs"] [data-testid="stTab"] {
    display: flex !important;
    align-items: center !important;
    min-height: 74px !important;
    width: 100% !important;
    border-radius: 12px !important;
    padding: 12px 10px !important;
    background: #0E2920 !important;
    border: 1px solid rgba(212, 175, 55, 0.25) !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    justify-content: center !important;
    text-align: center !important;
    white-space: normal !important;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25) !important;
    transition: all 0.2s ease-in-out !important;
    font-weight: 700 !important;
}
.stApp div[data-testid="stTabs"] button[data-baseweb="tab"] p,
.stApp div[data-testid="stTabs"] button[data-baseweb="tab"] span,
.stApp [data-testid="stTabs"] [data-testid="stTab"] p {
    font-size: 16px !important;
    font-weight: 800 !important;
    line-height: 1.35 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    text-align: center !important;
    white-space: normal !important;
    margin: 0 !important;
}
.stApp div[data-baseweb="tab-list"] button[data-baseweb="tab"],
.stApp [data-testid="stTabs"] [role="tablist"] > [data-testid="stTab"] {
    border: 1px solid rgba(212, 175, 55, 0.25) !important;
}
.stApp div[data-baseweb="tab-list"] button[data-baseweb="tab"][aria-selected="true"],
.stApp [data-testid="stTabs"] [role="tablist"] > [data-testid="stTab"][aria-selected="true"] {
    background: linear-gradient(135deg, #146C4E 0%, #0D4A35 100%) !important;
    border: 1.5px solid #D4AF37 !important;
    color: #FFFFFF !important;
    box-shadow: 0 0 0 1px rgba(212, 175, 55, 0.35), 0 8px 18px rgba(13, 74, 53, 0.4) !important;
}
.stApp div[data-baseweb="tab-list"] button[data-baseweb="tab"]:hover,
.stApp [data-testid="stTabs"] [role="tablist"] > [data-testid="stTab"]:hover {
    background: #13382B !important;
    border-color: #E5C158 !important;
}
.stApp div[data-baseweb="tab-list"] button[data-baseweb="tab"][aria-selected="true"] p,
.stApp [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
@media (max-width: 768px) {
    .stApp div[data-testid="stTabs"] button[data-baseweb="tab"],
    .stApp [data-testid="stTabs"] [data-testid="stTab"] {
        min-height: 64px !important;
        padding: 8px 6px !important;
    }
    .stApp div[data-testid="stTabs"] button[data-baseweb="tab"] p,
    .stApp [data-testid="stTabs"] [data-testid="stTab"] p {
        font-size: 13px !important;
    }
    .stApp div[data-baseweb="tab-list"],
    .stApp [data-testid="stTabs"] [role="tablist"] {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 8px !important;
    }
    .stApp .khafar-form-grid div.stButton > button,
    .stApp div[data-testid="stTabs"] div.stButton > button {
        font-size: 14.5px !important;
        padding: 10px 14px !important;
        min-height: 52px !important;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
    }
}

.stApp .legal-dark-box {
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.25);
    border-right: 5px solid #D4AF37;
    border-radius: 12px;
    padding: 14px 16px !important;
    margin: 14px 0;
    color: #FFFFFF;
    font-size: 14.5px;
    line-height: 1.75 !important;
    direction: rtl !important;
    text-align: right !important;
    text-align-last: right !important;
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    overflow-wrap: break-word !important;
    word-break: normal !important;
    white-space: normal !important;
    word-spacing: normal !important;
}
.stApp .legal-dark-box .legal-title {
    direction: rtl !important;
    text-align: right !important;
    color: #D4AF37 !important;
    font-weight: 800 !important;
    margin-bottom: 8px !important;
    white-space: normal !important;
}
.stApp .legal-dark-box .legal-body {
    direction: rtl !important;
    unicode-bidi: embed !important;
    text-align: right !important;
    text-align-last: right !important;
    line-height: 1.75 !important;
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    overflow-wrap: break-word !important;
    word-break: normal !important;
    white-space: normal !important;
    word-spacing: normal !important;
    color: #FFFFFF !important;
}
.stApp .legal-dark-box .legal-addr {
    text-align: center !important;
    text-align-last: center !important;
    font-weight: 800 !important;
    line-height: 1.35 !important;
    margin: 0 0 4px 0 !important;
    word-spacing: normal !important;
    color: #FFFFFF !important;
}
.stApp .legal-dark-box .legal-salam {
    text-align: right !important;
    text-align-last: right !important;
    font-weight: 700 !important;
    line-height: 1.35 !important;
    margin: 0 0 6px 0 !important;
    word-spacing: normal !important;
    color: #FFFFFF !important;
}
.stApp .legal-dark-box .legal-letter-body {
    direction: rtl !important;
    text-align: justify !important;
    text-justify: inter-word !important;
    text-align-last: right !important;
    line-height: 1.75 !important;
    word-spacing: normal !important;
    overflow-wrap: break-word !important;
    white-space: normal !important;
    color: #FFFFFF !important;
}
.stApp .lock-emerald-banner {
    background: rgba(20, 108, 78, 0.22);
    border: 1px solid #D4AF37;
    color: #FFFFFF;
    padding: 12px 16px;
    border-radius: 12px;
    font-weight: 700;
    margin-bottom: 14px;
}
.stApp .auth-panel {
    background: #0E2920;
    border: 1px solid rgba(212, 175, 55, 0.25);
    border-radius: 14px;
    padding: 16px;
    height: 100%;
}

.stApp div[data-testid="stTextInput"] div[data-baseweb="input"] > div,
.stApp div[data-testid="stTextArea"] div[data-baseweb="textarea"] > div,
.stApp div[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
.stApp div[data-baseweb="input"] > div,
.stApp div[data-baseweb="textarea"] > div,
.stApp div[data-baseweb="select"] > div {
    background-color: #0E2920 !important;
    background: #0E2920 !important;
    border: 1px solid rgba(212, 175, 55, 0.25) !important;
    border-radius: 10px !important;
    color: #FFFFFF !important;
}
.stApp div[data-baseweb="input"] input,
.stApp div[data-baseweb="textarea"] textarea,
.stApp div[data-baseweb="select"] span,
.stApp div[data-baseweb="select"] div,
.stApp div[data-testid="stTextInput"] input,
.stApp div[data-testid="stTextArea"] textarea,
.stApp div[data-testid="stSelectbox"] [data-baseweb="select"] div,
.stApp div[data-testid="stSelectbox"] [data-baseweb="select"] span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    caret-color: #FFFFFF !important;
    font-family: 'Cairo', sans-serif !important;
    font-size: 14.5px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stApp [data-testid="stSelectbox"] [data-baseweb="select"] svg {
    pointer-events: none !important;
}
.stApp div[data-baseweb="input"] input::placeholder,
.stApp div[data-baseweb="textarea"] textarea::placeholder {
    color: #D1D5DB !important;
    -webkit-text-fill-color: #D1D5DB !important;
    opacity: 1 !important;
    font-size: 14.5px !important;
}
.stApp div[data-testid="stTextInput"] input,
.stApp div[data-testid="stTextArea"] textarea {
    font-size: 14.5px !important;
}
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stWidgetLabel"] span,
.stApp [data-testid="stWidgetLabel"] label,
.stApp .stCaption, .stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stCaptionContainer"] p,
.stApp small, .stApp .stMarkdown small {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stApp label[data-testid="stWidgetLabel"] p,
.stApp [data-testid="stWidgetLabel"] p {
    font-size: 15.5px !important;
    font-weight: 700 !important;
    line-height: 1.45 !important;
}

.stApp div.stButton > button {
    background: #FFFFFF !important;
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
    border: 2px solid #0B5D3B !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    padding: 0.5rem 1rem !important;
    transition: 0.2s all !important;
    opacity: 1 !important;
}
.stApp div.stButton > button:hover {
    background: #F4F7F5 !important;
    border-color: #09482E !important;
    color: #09482E !important;
    transform: translateY(-1px);
}
.stApp div.stButton > button[kind="primary"] {
    background: #0B5D3B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 2px solid #C5A059 !important;
    box-shadow: 0 4px 14px rgba(11, 93, 59, 0.22) !important;
}
.stApp div.stButton > button[kind="primary"]:hover {
    background: #09482E !important;
    border-color: #C5A059 !important;
}
/* بوابتا النماذج: أخضر الهوية + إطار ذهبي — الشاشة فقط */
.stApp .khafar-field-gates-title {
    border-right: 4px solid #B8860B;
    padding-right: 12px;
    margin: 8px 0 14px 0;
    color: #0D4A35;
    font-size: 18px;
    font-weight: 800;
}
.stApp .st-key-khafar_field_gates div.stButton > button,
.stApp .st-key-khafar_field_gates div.stButton > button[kind="primary"] {
    background: #0B5D3B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 2px solid #C5A059 !important;
    border-radius: 16px !important;
    font-weight: 800 !important;
    font-size: 22px !important;
    min-height: 96px !important;
    height: auto !important;
    padding: 18px 16px !important;
    box-shadow: 0 6px 18px rgba(20, 108, 78, 0.4) !important;
    justify-content: center !important;
    text-align: center !important;
}
.stApp .st-key-khafar_field_gates div.stButton > button p,
.stApp .st-key-khafar_field_gates div.stButton > button span {
    font-size: 22px !important;
    font-weight: 800 !important;
    text-align: center !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
.stApp .st-key-khafar_field_gates div.stButton > button:hover {
    background: #09482E !important;
    border-color: #C5A059 !important;
    transform: translateY(-1px);
}
.stApp .st-key-khafar_field_gate_back div.stButton > button {
    background: #FFFFFF !important;
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
    border: 2px solid #0B5D3B !important;
    border-radius: 12px !important;
    font-size: 16px !important;
    font-weight: 800 !important;
    min-height: 52px !important;
    padding: 10px 16px !important;
    box-shadow: 0 4px 12px rgba(212, 175, 55, 0.18) !important;
}
.stApp .st-key-khafar_field_gate_back div.stButton > button p,
.stApp .st-key-khafar_field_gate_back div.stButton > button span {
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
    font-size: 16px !important;
    font-weight: 800 !important;
}
.stApp .st-key-khafar_field_gate_back div.stButton > button:hover {
    background: #F4F7F5 !important;
    border-color: #09482E !important;
    color: #09482E !important;
}
.stApp div.stDownloadButton > button {
    background: #FFFFFF !important;
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
    border: 2px solid #0B5D3B !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
}
.stApp div.stDownloadButton > button p,
.stApp div.stDownloadButton > button span {
    color: #0B5D3B !important;
    -webkit-text-fill-color: #0B5D3B !important;
}

.stApp div[data-testid="stRadio"],
.stApp div[data-testid="stRadio"] label,
.stApp div[data-testid="stRadio"] label p,
.stApp div[data-testid="stRadio"] label span,
.stApp div[data-testid="stRadio"] p,
.stApp div[data-testid="stRadio"] span,
.stApp div[role="radiogroup"],
.stApp div[role="radiogroup"] *,
.stApp div[role="radiogroup"] label,
.stApp div[role="radiogroup"] label p,
.stApp div[role="radiogroup"] label span,
.stApp div[role="radiogroup"] p,
.stApp div[role="radiogroup"] span,
.stApp div[role="radiogroup"] div {
    color: #0F172A !important;
    -webkit-text-fill-color: #0F172A !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stApp div[role="radiogroup"] {
    background: #FFFFFF !important;
    padding: 8px !important;
    border-radius: 12px !important;
    border: 1px solid #CBD5E1 !important;
    display: flex !important;
    flex-direction: column !important;
    gap: 8px !important;
}
.stApp div[role="radiogroup"] > label,
.stApp div[data-testid="stRadio"] label {
    background: #FFFFFF !important;
    border: 2px solid #0B5D3B !important;
    border-radius: 8px !important;
    padding: 8px 12px !important;
    margin: 0 !important;
    width: 100% !important;
    box-sizing: border-box !important;
}
.stApp div[role="radiogroup"] > label:has(input:checked),
.stApp div[data-testid="stRadio"] label:has(input:checked) {
    border: 2px solid #C5A059 !important;
    background: #0B5D3B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    box-shadow: none !important;
}
.stApp div[role="radiogroup"] > label:has(input:checked) *,
.stApp div[data-testid="stRadio"] label:has(input:checked) * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* حماية iframe الطباعة/التواقيع من قواعد الواجهة */
.stApp iframe[title="components.a4"],
.stApp iframe[data-testid="stIFrame"],
.stApp [data-testid="stCustomComponentV1"],
.stApp [data-testid="element-container"] iframe,
.stApp .stElementContainer iframe {
    color-scheme: normal !important;
    background: transparent !important;
}
.stApp iframe[title="معاينة الوثيقة A4"],
.stApp iframe[data-testid="stIFrame"][title="معاينة الوثيقة A4"] {
    display: block !important;
    visibility: visible !important;
    opacity: 1 !important;
    width: 100% !important;
    min-height: 420px !important;
    height: auto !important;
    max-height: none !important;
    background: #e5e7eb !important;
    border: 0 !important;
    overflow: visible !important;
}
/* mobile_uploader: ارتفاع ديناميكي من setFrameHeight — بلا قص للأزرار العلوية */
.stApp iframe[title*="khafar_mobile_uploader"],
.stApp iframe[title*="mobile_uploader"] {
    min-height: 0 !important;
    max-height: none !important;
    overflow: visible !important;
    vertical-align: top !important;
}

.stApp [data-testid="stAppViewContainer"],
.stApp [data-testid="stMarkdownContainer"],
.stApp .stMarkdown { direction: rtl !important; text-align: right !important; }
.stApp .official-5lines, .stApp .official-5lines div,
.stApp .official-5lines-compact, .stApp .official-5lines-compact div { text-align: right !important; }
.stApp .auth-panel:empty { display: none !important; }

/* ضغطة زر ثلاثية الأبعاد — الشاشة فقط */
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
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(.hero-shift-card, .khafar-form-header-card) {
        background: #F8FAFC !important;
        border: 1.5px solid #CBD5E1 !important;
        border-right: 5px solid #047857 !important;
        border-radius: 14px !important;
        color: #064E3B !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(h1, h2, h3, h4, .hero-title, .khafar-form-header-title) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 800 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(.hero-eyebrow, .hero-meta, .khafar-form-header-sub) {
        color: #334155 !important;
        -webkit-text-fill-color: #334155 !important;
        font-weight: 600 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(.khafar-form-header-badge, [class*="badge-"]) {
        background: #DCFCE7 !important;
        border: 1px solid #86EFAC !important;
        color: #065F46 !important;
        -webkit-text-fill-color: #065F46 !important;
        font-weight: 700 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .lock-emerald-banner {
        background: linear-gradient(135deg, #064E3B 0%, #0A211A 100%) !important;
        border: 1px solid #F5D77F !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .legal-dark-box,
        .legal-dark-box :is(.legal-body, .legal-addr, .legal-salam, .legal-letter-body, p, span, div),
        .settlement-party-banner,
        .khafar-top-header,
        .khafar-top-header .official-line-1
    ) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .legal-dark-box .legal-title,
        .settlement-party-banner .party-role,
        .khafar-top-header :is(.official-line-2, .header-ui-title)
    ) {
        color: #F5D77F !important;
        -webkit-text-fill-color: #F5D77F !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(.khafar-stats-kpi, .khafar-stats-card) {
        background: #FFFFFF !important;
        background-image: none !important;
        border: 1px solid #CBD5E1 !important;
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .khafar-stats-kpi .k-label,
        .khafar-stats-card .khafar-stats-title
    ) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 800 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .khafar-stats-kpi .k-val,
        .khafar-stats-kpi .k-sub,
        .khafar-stats-card .khafar-stats-subtitle,
        .khafar-stats-bar-lab
    ) {
        color: #334155 !important;
        -webkit-text-fill-color: #334155 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .settlement-party-banner .party-num {
        background: #F5D77F !important;
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .khafar-top-header :is(h1, h2, h3, h4),
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .auth-panel :is(
        [data-testid="stWidgetLabel"],
        [data-testid="stWidgetLabel"] *,
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] *,
        [data-testid="stMarkdownContainer"],
        [data-testid="stMarkdownContainer"] *
    ) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp .auth-panel :is(h1, h2, h3, h4) {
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

    /* قوائم st.selectbox المنبثقة — الشاشة فقط */
    div[data-baseweb="layer"],
    div[data-baseweb="popover"],
    div[data-baseweb="menu"],
    ul[role="listbox"],
    li[role="option"],
    div[data-baseweb="layer"] *,
    div[data-baseweb="popover"] *,
    div[data-baseweb="menu"] *,
    ul[role="listbox"] *,
    li[role="option"] * {
        pointer-events: auto !important;
        z-index: 999999 !important;
        cursor: pointer !important;
    }
    div[data-baseweb="layer"],
    div[data-baseweb="popover"],
    div[data-baseweb="menu"],
    ul[role="listbox"] {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color-scheme: light !important;
    }
    div[data-baseweb="popover"] div,
    ul[role="listbox"],
    li[role="option"],
    li[role="option"] * {
        background-color: #FFFFFF !important;
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        opacity: 1 !important;
        font-weight: 700 !important;
    }
    li[role="option"]:hover,
    li[role="option"][aria-selected="true"],
    li[role="option"]:hover *,
    li[role="option"][aria-selected="true"] * {
        background-color: #FEF9C3 !important;
        color: #0A211A !important;
        -webkit-text-fill-color: #0A211A !important;
        opacity: 1 !important;
        font-weight: 700 !important;
    }
    [data-testid="stSelectbox"] [data-baseweb="select"] svg {
        pointer-events: none !important;
    }

    /* قوائم منسدلة بيضاء — الحقل المغلق والقائمة المفتوحة */
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] div[data-baseweb="select"] > div,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stSelectbox"] [role="group"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] [role="group"] {
        background: #ffffff !important;
        background-color: #ffffff !important;
        border: 1.5px solid #166534 !important;
        color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-baseweb="select"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-baseweb="select"] > div {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stSelectbox"] input[role="combobox"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] input,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stSelectbox"] div[data-baseweb="select"] > div :is(span, div, input, p) {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        caret-color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] [aria-label="Selected values"] span,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] [data-baseweb="tag"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] [data-baseweb="tag"] span {
        background-color: #0B5D46 !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        direction: rtl !important;
        white-space: normal !important;
        max-width: 100% !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-testid="stMultiSelect"] [aria-label="Selected values"] span * {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is(div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"], [role="listbox"]),
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div:has(> [role="listbox"]) {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        border: 1.5px solid #166534 !important;
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.12) !important;
        color-scheme: light !important;
        direction: rtl !important;
        text-align: right !important;
        min-width: min(92vw, 28rem) !important;
        max-width: min(96vw, 36rem) !important;
        width: max-content !important;
        max-height: 320px !important;
        height: auto !important;
        overflow-y: auto !important;
        box-shadow: 0 10px 25px rgba(0,0,0,0.14) !important;
        z-index: 99999 !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) ul[role="listbox"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) ul[role="listbox"] * {
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"] * {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        font-weight: 800 !important;
        opacity: 1 !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"]:hover,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"][aria-selected="true"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"][data-focused="true"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"]:hover *,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"][aria-selected="true"] *,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"][data-focused="true"] * {
        background: #ecfdf5 !important;
        background-color: #ecfdf5 !important;
        color: #064e3b !important;
        -webkit-text-fill-color: #064e3b !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) {
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"] {
        direction: rtl !important;
        min-height: 46px !important;
        height: auto !important;
        padding: 6px 10px !important;
        overflow: visible !important;
        white-space: normal !important;
        line-height: 1.65 !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [data-testid="stSelectbox"] [data-baseweb="select"] span {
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
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) .react-aria-ComboBox > div {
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
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) input {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        caret-color: #111827 !important;
        direction: rtl !important;
        text-align: right !important;
        background: transparent !important;
        overflow: visible !important;
        text-overflow: clip !important;
        white-space: normal !important;
        min-width: 0 !important;
        width: 100% !important;
        line-height: 1.65 !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) input[role="combobox"] {
        direction: rtl !important;
        text-align: right !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        font-size: 0.95rem !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [data-testid="stMultiSelect"] [aria-label="Selected values"] {
        direction: rtl !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="option"] {
        direction: rtl !important;
        text-align: right !important;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        line-height: 1.75 !important;
        padding: 10px 14px !important;
        font-size: 0.95rem !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        background-color: #FFFFFF !important;
        height: auto !important;
        min-height: 46px !important;
        max-height: none !important;
        position: static !important;
        top: auto !important;
        left: auto !important;
        transform: none !important;
        overflow: visible !important;
        text-overflow: unset !important;
        white-space: normal !important;
        word-wrap: break-word !important;
        border-bottom: 1px solid #EEF2F6 !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] > div[role="option"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div[data-baseweb="popover"] [role="listbox"] > div[role="option"] {
        height: auto !important;
        position: static !important;
        transform: none !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] > [role="presentation"] {
        position: relative !important;
        transform: none !important;
        max-height: none !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is(li[role="option"], div[role="option"]) :is(div, span) {
        position: static !important;
        top: auto !important;
        left: auto !important;
        transform: none !important;
        height: auto !important;
        max-height: none !important;
        white-space: normal !important;
        word-wrap: break-word !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.75 !important;
        direction: rtl !important;
        text-align: right !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] {
        max-height: 320px !important;
        height: auto !important;
        overflow-x: hidden !important;
        overflow-y: auto !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) div:has(> [role="listbox"]) {
        max-height: 320px !important;
        height: auto !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] [role="presentation"] {
        max-height: none !important;
        contain: none !important;
        overflow: visible !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] [role="presentation"] [role="option"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] [role="presentation"] [role="option"] :is(div, span) {
        min-height: 0 !important;
        height: auto !important;
        max-height: none !important;
        line-height: 1.65 !important;
        overflow: visible !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) [role="listbox"] [role="presentation"] [role="option"] {
        min-height: 46px !important;
        height: auto !important;
        max-height: none !important;
        padding: 10px 14px !important;
        box-sizing: border-box !important;
        white-space: normal !important;
        overflow: visible !important;
    }
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is(li[role="option"], div[role="option"]):hover,
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is(li[role="option"], div[role="option"])[aria-selected="true"],
    html:not(#_khDrop1):not(#_khDrop2):not(#_khDrop3):not(#_khDrop4) body:not(#_khDrop5) :is(li[role="option"], div[role="option"])[data-focused="true"] {
        background-color: #ECFDF5 !important;
    }

    /* الألوان الرسمية المعتمدة — شاشة فقط */
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: #F4F7F5 !important;
        background-color: #F4F7F5 !important;
        color: #0F172A !important;
    }
    .stApp .khafar-top-header {
        background: #0B5D3B !important;
        background-color: #0B5D3B !important;
        background-image: none !important;
        border-color: #C5A059 !important;
        color: #FFFFFF !important;
    }
    .stApp :is(.form-item-card, .khafar-stats-card, .khafar-stats-kpi) {
        background: #FFFFFF !important;
        background-image: none !important;
        border: 1px solid #CBD5E1 !important;
        color: #0F172A !important;
    }
    .stApp :is(.hero-shift-card, .khafar-form-header-card) {
        background: #F8FAFC !important;
        background-image: none !important;
        border: 1.5px solid #CBD5E1 !important;
        border-right: 5px solid #047857 !important;
        border-radius: 14px !important;
        color: #064E3B !important;
    }
    .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(h1, h2, h3, h4, .hero-title, .khafar-form-header-title) {
        color: #064E3B !important;
        -webkit-text-fill-color: #064E3B !important;
        font-weight: 800 !important;
    }
    .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(.hero-eyebrow, .hero-meta, .khafar-form-header-sub) {
        color: #334155 !important;
        -webkit-text-fill-color: #334155 !important;
        font-weight: 600 !important;
    }
    .stApp :is(.hero-shift-card, .khafar-form-header-card) :is(.khafar-form-header-badge, [class*="badge-"]) {
        background: #DCFCE7 !important;
        border: 1px solid #86EFAC !important;
        color: #065F46 !important;
        -webkit-text-fill-color: #065F46 !important;
        font-weight: 700 !important;
    }
    [data-testid="stHeaderActionElements"],
    .stMarkdown a.anchor-link {
        display: none !important;
    }
    .stApp div.stButton > button[kind="primary"],
    .stApp .st-key-khafar_field_gates div.stButton > button {
        background: #0B5D3B !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border: 2px solid #C5A059 !important;
    }
    .stApp div.stButton > button[kind="primary"] p,
    .stApp div.stButton > button[kind="primary"] span,
    .stApp .st-key-khafar_field_gates div.stButton > button p,
    .stApp .st-key-khafar_field_gates div.stButton > button span {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    .stApp div.stButton > button[kind="primary"]:hover,
    .stApp .st-key-khafar_field_gates div.stButton > button:hover {
        background: #09482E !important;
        border-color: #C5A059 !important;
    }
    .stApp div.stButton > button:not([kind="primary"]),
    .stApp .st-key-khafar_field_gate_back div.stButton > button,
    .stApp [data-testid="stDownloadButton"] button {
        background: #FFFFFF !important;
        color: #0B5D3B !important;
        -webkit-text-fill-color: #0B5D3B !important;
        border: 2px solid #0B5D3B !important;
    }
    .stApp div.stButton > button:not([kind="primary"]) p,
    .stApp div.stButton > button:not([kind="primary"]) span,
    .stApp .st-key-khafar_field_gate_back div.stButton > button p,
    .stApp .st-key-khafar_field_gate_back div.stButton > button span,
    .stApp [data-testid="stDownloadButton"] button p,
    .stApp [data-testid="stDownloadButton"] button span,
    .stApp [data-testid="stLinkButton"] a:not([kind="primary"]),
    .stApp [data-testid="stLinkButton"] a:not([kind="primary"]) p,
    .stApp [data-testid="stLinkButton"] a:not([kind="primary"]) span {
        color: #0B5D3B !important;
        -webkit-text-fill-color: #0B5D3B !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        .form-item-card,
        .khafar-stats-card,
        .khafar-stats-kpi,
        [data-testid="stExpanderDetails"],
        [data-testid="stMetric"]
    ) :is(span, p) {
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
        opacity: 1 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        [data-testid="stButton"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]),
        [data-testid="stBaseButton-secondary"],
        [data-testid="stDownloadButton"] button:not([kind="primary"]),
        [data-testid="stLinkButton"] a:not([kind="primary"]),
        [data-testid="stBaseLinkButton-secondary"],
        .st-key-khafar_field_gate_back button
    ) :is(span, p, div, svg, svg *) {
        color: #0B5D3B !important;
        -webkit-text-fill-color: #0B5D3B !important;
        fill: #0B5D3B !important;
        opacity: 1 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stBaseButton-primary"],
        button[kind="primary"],
        .st-key-khafar_field_gates button,
        [data-testid="stLinkButton"] a[kind="primary"],
        [data-testid="stBaseLinkButton-primary"],
        [data-testid="stDownloadButton"] button[kind="primary"],
        #khPdfPrintA4
    ) {
        background: #0B5D3B !important;
        background-color: #0B5D3B !important;
        background-image: none !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp #khPdfShareOfficial {
        background: #1E3A5F !important;
        background-color: #1E3A5F !important;
        background-image: none !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        a.khafar-apk-direct-link,
        a[href*="Maydan-Khafar-AlAridah.apk"],
        [data-testid="stMarkdownContainer"] a[style*="0f5c3a"],
        [data-testid="stMarkdownContainer"] a[style*="0B5D3B"],
        [data-testid="stMarkdownContainer"] a[style*="1E3A5F"]
    ),
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        a.khafar-apk-direct-link,
        a[href*="Maydan-Khafar-AlAridah.apk"],
        [data-testid="stMarkdownContainer"] a[style*="0f5c3a"],
        [data-testid="stMarkdownContainer"] a[style*="0B5D3B"],
        [data-testid="stMarkdownContainer"] a[style*="1E3A5F"]
    ) * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
    }
    html:not(#_k1):not(#_k2):not(#_k3):not(#_k5):not(#_k6):not(#_k7):not(#_k8):not(#_k9) body:not(#_k4) .stApp :is(
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stBaseButton-primary"],
        button[kind="primary"],
        .st-key-khafar_field_gates button,
        [data-testid="stLinkButton"] a[kind="primary"],
        [data-testid="stBaseLinkButton-primary"],
        [data-testid="stDownloadButton"] button[kind="primary"],
        #khPdfPrintA4,
        #khPdfShareOfficial
    ) :is(span, p, div, svg, svg *) {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        fill: #FFFFFF !important;
        opacity: 1 !important;
    }
    @media only screen and (max-width: 640px) {
        .stApp [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
        }
        .stApp [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
        .stApp [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            min-width: 100% !important;
            width: 100% !important;
            flex: 1 1 100% !important;
        }
        .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
        .stApp div[data-testid="stVerticalBlock"] > div:has(.khafar-nav-capsule) + div [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            min-width: 0 !important;
            width: auto !important;
            flex: 1 1 calc(50% - 8px) !important;
        }
        .stApp [data-testid="stRadio"],
        .stApp [data-testid="stRadio"] label,
        .stApp [data-testid="stCustomComponentV1"],
        .stApp [data-testid="stCustomComponentV1"] iframe,
        .stApp iframe[title*="khafar_sig_pad"] {
            width: 100% !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
        }
    }
    @media screen and (max-width: 768px) {
        .stApp [data-testid="stHorizontalBlock"]:has(.auth-panel) {
            flex-direction: column !important;
            flex-wrap: wrap !important;
            align-items: stretch !important;
            gap: 10px !important;
        }
        .stApp [data-testid="stHorizontalBlock"]:has(.auth-panel) > [data-testid="stColumn"],
        .stApp [data-testid="stHorizontalBlock"]:has(.auth-panel) > [data-testid="column"],
        .stApp [data-testid="stHorizontalBlock"]:has(.auth-panel) > div {
            width: 100% !important;
            min-width: 100% !important;
            max-width: 100% !important;
            flex: 1 1 100% !important;
        }
        .stApp .auth-panel {
            width: 100% !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
        }
    }
    .stApp iframe[title*="khafar_gps_bridge"],
    .stApp [data-testid="stCustomComponentV1"]:has(iframe[title*="khafar_gps_bridge"]) {
        height: 1px !important;
        min-height: 0 !important;
        max-height: 1px !important;
        overflow: hidden !important;
        border: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    .stApp .khafar-form-grid div.stButton > button,
    .stApp .khafar-form-grid div.stButton > button p,
    .stApp .khafar-form-grid div.stButton > button span {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        height: auto !important;
        max-height: none !important;
        word-break: break-word !important;
        overflow-wrap: anywhere !important;
    }
    .stApp [data-testid="stTextInput"] label p,
    .stApp [data-testid="stWidgetLabel"] p {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        word-break: break-word !important;
    }
    .stApp .st-key-arch_search_q input,
    .stApp .st-key-arch_search_q input::placeholder {
        text-overflow: clip !important;
        overflow: visible !important;
        white-space: nowrap !important;
        font-size: 13px !important;
    }
} /* end @media screen */
</style>
""", unsafe_allow_html=True)


# =====================================================================
# 2. تعريف النماذج الـ 12 والصيغ النظامية المحكمة
# =====================================================================
def _rtl_isolate(text: str, *, as_html: bool = True) -> str:
    """عزل القيم المختلطة (لوحة/هوية) لمنع انعكاس الأقواس في PDF — بنفس حجم خط النص العربي."""
    v = str(text or "").strip()
    if not v:
        return "...................."
    if not as_html:
        return "\u200f" + v + "\u200f"
    return (
        '<span class="rtl-iso" dir="ltr" style="direction:ltr;unicode-bidi:isolate;'
        'white-space:normal;font-size:inherit;line-height:inherit;font-weight:inherit;font-family:inherit;">'
        + html.escape(v)
        + "</span>"
    )


# قواعد طباعة موحّدة: صفحة واحدة على iOS بدون أبعاد mm صلبة / flex
_KHAFAR_IOS_SAFE_PRINT_CSS = """
@page { size: A4 portrait; margin: 5mm; }
html, body {
  margin: 0 !important; padding: 0 !important; width: 100% !important;
  height: auto !important; min-height: 0 !important;
  -webkit-text-size-adjust: 100% !important; text-size-adjust: 100% !important;
  -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
  background: #ffffff !important;
}
@media print {
  html, body {
    margin: 0 !important; padding: 0 !important; width: 100% !important;
    height: auto !important; min-height: 0 !important; overflow: visible !important;
    -webkit-text-size-adjust: 100% !important; text-size-adjust: 100% !important;
    -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
    background: #ffffff !important;
  }
  .a4-page-frame, .a4-sheet, .a4-paper, .a4-page, .a4, .print-area, .report-container,
  #a4Sheet, #a4PageFrame, #khafarZoomViewport, #khafarZoomSizer, #khafarZoomCanvas {
    display: block !important; width: 100% !important; max-width: 100% !important;
    min-width: 0 !important; height: auto !important; min-height: 0 !important;
    max-height: none !important; margin: 0 !important; padding: 3mm 4mm !important;
    box-sizing: border-box !important; overflow: visible !important; box-shadow: none !important;
    transform: none !important;
  }
  table.sig-tbl, .sig-tbl, .sig-footer, .signatures, .sig-grid, .footer-qr,
  .attachment-section, .report-attachments, .attachments-box {
    page-break-inside: avoid !important; break-inside: avoid !important;
  }
}
"""

_KHAFAR_IOS_AUTOFIT_JS = r"""
function khafarDetectIOS(){
  return /iPad|iPhone|iPod/.test(navigator.userAgent)
    || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}
function khafarReleasePrintHeights(root){
  var doc = root || document;
  var nodes = doc.querySelectorAll(
    ".a4-page-frame,.a4-sheet,.a4-paper,.a4-page,.a4,.print-area,.report-container,#a4Sheet,#a4PageFrame,#khafarZoomViewport,#khafarZoomSizer,#khafarZoomCanvas"
  );
  Array.prototype.forEach.call(nodes, function(el){
    try {
      el.style.setProperty("display", "block", "important");
      el.style.setProperty("width", "100%", "important");
      el.style.setProperty("max-width", "100%", "important");
      el.style.setProperty("min-width", "0", "important");
      el.style.setProperty("height", "auto", "important");
      el.style.setProperty("min-height", "0", "important");
      el.style.setProperty("max-height", "none", "important");
      el.style.setProperty("overflow", "visible", "important");
      el.style.setProperty("margin", "0", "important");
      el.style.setProperty("box-sizing", "border-box", "important");
      el.style.setProperty("box-shadow", "none", "important");
      el.style.setProperty("transform", "none", "important");
    } catch (e) {}
  });
}
function khafarIosAutoFitToOnePage(){
  if (!khafarDetectIOS()) return 1;
  try {
    document.documentElement.style.zoom = "1";
    document.body.style.zoom = "1";
    khafarReleasePrintHeights(document);
    void document.body.offsetHeight;
    var contentH = document.documentElement.scrollHeight || document.body.scrollHeight || 0;
    if (contentH > 900) {
      var scale = Math.max(0.72, Math.min(1, 900 / contentH));
      document.body.style.zoom = String(scale);
      return scale;
    }
  } catch (e2) {}
  return 1;
}
function khafarWaitImagesThen(fn){
  var imgs = Array.prototype.slice.call(document.images || []);
  var pending = imgs.length;
  var done = false;
  function finish(){ if (done) return; done = true; try { fn(); } catch (e) {} }
  var timer = setTimeout(finish, 280);
  if (!pending) { clearTimeout(timer); setTimeout(finish, 280); return; }
  imgs.forEach(function(im){
    if (im.complete) {
      pending -= 1;
      if (pending <= 0) { clearTimeout(timer); setTimeout(finish, 60); }
      return;
    }
    var tick = function(){
      pending -= 1;
      if (pending <= 0) { clearTimeout(timer); setTimeout(finish, 60); }
    };
    im.addEventListener("load", tick);
    im.addEventListener("error", tick);
  });
}
"""


_LEGAL_ADDR_CLS = "legal-addr"
_LEGAL_SALAM_CLS = "legal-salam"
_LEGAL_BODY_CLS = "legal-letter-body"
_LEGAL_SALAM_TXT = "السلام عليكم ورحمة الله وبركاته"
_LEGAL_LETTER_SPLIT_RE = re.compile(
    r"^(?P<addr>سعادة[\s\S]{0,220}?المحترم)\s*[,،]?\s*"
    r"(?P<salam>السلام عليكم ورحمة الله وبركاته)\s*[.．…]*\s*"
    r"(?P<body>[\s\S]+)$",
    re.UNICODE,
)


def _legal_addr_html(heading_html: str) -> str:
    return (
        f'<div class="{_LEGAL_ADDR_CLS}" dir="rtl">'
        f"{heading_html}</div>"
    )


def _legal_salam_html() -> str:
    return (
        f'<div class="{_LEGAL_SALAM_CLS}" dir="rtl">'
        f"{_LEGAL_SALAM_TXT}</div>"
    )


def _legal_body_html(body_html: str) -> str:
    body = str(body_html or "").strip()
    return (
        f'<div class="{_LEGAL_BODY_CLS}" dir="rtl">'
        f"{body}</div>"
    )


def structure_official_legal_html(text: str) -> str:
    """افصل المخاطبة والسلام عن المتن حتى لا يتشوّه justify على الأسطر القصيرة."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    # بنية الخطاب الطبي/الرسمي الجاهزة
    if f'class="{_LEGAL_ADDR_CLS}"' in raw or f"class='{_LEGAL_ADDR_CLS}'" in raw:
        if f'class="{_LEGAL_BODY_CLS}"' not in raw and f"class='{_LEGAL_BODY_CLS}'" not in raw:
            # غلاف احتياطي إن نقصت حاوية المتن
            return raw
        return raw
    if f'class="{_LEGAL_BODY_CLS}"' in raw or f"class='{_LEGAL_BODY_CLS}'" in raw:
        return raw

    plain = re.sub(r"<br\s*/?>", " ", raw, flags=re.I)
    plain = re.sub(r"</?div[^>]*>", " ", plain, flags=re.I)
    plain = re.sub(r"</?p[^>]*>", " ", plain, flags=re.I)
    plain = re.sub(r"\s+", " ", plain).strip()
    m = _LEGAL_LETTER_SPLIT_RE.match(plain)
    if m:
        addr = html.escape(m.group("addr").strip())
        body = m.group("body").strip()
        # الجسم قد يحتوي عزل RTL/HTML من _val — إن كان بلا وسوم اهربه
        if "<" not in body:
            body = html.escape(body)
        return _legal_addr_html(addr) + _legal_salam_html() + _legal_body_html(body)
    # إقرار/متن واحد: حاوية متن فقط بضبط كامل متوازن
    if "<" not in plain:
        return _legal_body_html(html.escape(plain))
    return _legal_body_html(plain)


def normalize_official_legal_text(text: str) -> str:
    """وحّد المسافات والصق الأقواس بالنص حتى لا تنفصل على الجوال أو داخل A4."""
    raw = sanitize_generated_text(text)
    if not raw.strip():
        return ""
    # خطابات معالجة المصابين: أزل «رقم (...)» من مطلع المتن أينما وُجدت (معاينة/طباعة/أرشيف قديم)
    raw = re.sub(
        r"إشارةً?\s*إلى\s+الحادث\s+المروري\s+رقم\s*\([^)]*\)\s*،\s*",
        "إشارةً إلى الحادث المروري الواقع لدينا، ",
        raw,
    )
    raw = (
        raw.replace("\xa0", " ")
        .replace("\u202f", " ")
        .replace("\u200b", "")
        .replace("&nbsp;", " ")
        .replace("&#160;", " ")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    chunks = re.split(r"(<[^>]+>)", raw)
    cleaned = []
    for chunk in chunks:
        if not chunk:
            continue
        if chunk.startswith("<") and chunk.endswith(">"):
            cleaned.append(chunk)
            continue
        # ادمج فواصل الأسطر اليدوية داخل الجملة الواحدة بمسافة (بدون قطع منتصف الجملة)
        part = " ".join(chunk.splitlines())
        part = re.sub(r"[ \t\f\v]+", " ", part)
        # الصق القوس المفتوح بأول كلمة والمغلق بآخر كلمة
        part = re.sub(r"\(\s+", "(", part)
        part = re.sub(r"\s+\)", ")", part)
        part = re.sub(r"（\s+", "（", part)
        part = re.sub(r"\s+）", "）", part)
        # امنع انفصال القوس عن الكلمة المجاورة عند الالتفاف
        part = re.sub(r"\((\S)", lambda m: "(\u2060" + m.group(1), part)
        part = re.sub(r"(\S)\)", lambda m: m.group(1) + "\u2060)", part)
        cleaned.append(part)
    out = "".join(cleaned)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\s+([،,.؛;:!؟?])", r"\1", out)
    return structure_official_legal_html(out.strip())


def _val(values: dict, key: str) -> str:
    raw = (values or {}).get(key, "")
    v = display_choice(raw)
    if v == SELECT_PLACEHOLDER:
        v = ""
    return _rtl_isolate(v, as_html=True) if v else "...................."


OTHER_OPTION = "أخرى (تحديد يدوي)"


def _sel(values: dict, key: str, other_key: str | None = None) -> str:
    """قيمة القائمة مع اعتماد النص اليدوي عند اختيار أخرى، وصياغة الأسباب المتعددة."""
    raw = (values or {}).get(key, "")
    v = display_choice(raw)
    ok = other_key or f"{key}_other"
    if "أخرى" in v:
        other = str((values or {}).get(ok, "") or "").strip()
        if other:
            return _rtl_isolate(other, as_html=True)
    return _rtl_isolate(v, as_html=True) if v else "...................."


def _other_field(select_key: str, label: str = "التحديد اليدوي (أخرى)") -> dict:
    return {
        "key": f"{select_key}_other",
        "label": label,
        "type": "text",
        "sample": "",
        "placeholder": "اكتب التفاصيل هنا",
        "visible_if": {"key": select_key, "contains_any": ["أخرى"]},
        "a4_hidden": True,
        "stack_under": True,
    }


def _resolve_select_display(fields_map: dict, key: str, shown: str) -> str:
    text = display_choice(shown) if not isinstance(shown, str) else str(shown or "").strip()
    if isinstance(shown, str):
        text = display_choice(shown) or text
    if "أخرى" in text:
        other = str((fields_map or {}).get(f"{key}_other", "") or "").strip()
        if other:
            return other
    return text or "-"


def _should_normalize_digits(field: dict) -> bool:
    if field.get("normalize_digits"):
        return True
    key = str(field.get("key") or "")
    label = str(field.get("label") or "")
    hints = ("_id", "phone", "incident_no", "wakala", "viol", "جوال", "هوية", "وكالة", "مخالف")
    return any(h in key for h in ("_id", "phone", "incident_no", "wakala", "viol")) or any(
        h in label for h in ("جوال", "هوية", "وكالة", "رقم الحادث", "رقم المخالف", "رقم البلاغ")
    )


_ARABIC_INDIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_western_digits(text: str) -> str:
    """تحويل الأرقام العربية/الفارسية الهندية إلى إنجليزية مع الإبقاء على الحروف والرموز."""
    return str(text or "").translate(_ARABIC_INDIC_DIGITS)


_REF_FIELD_KEYS = {"incident_no", "ref_no", "reference_no", "case_no", "report_no"}
_REF_LABEL_TOKENS = (
    "رقم مرجعي",
    "الرقم المرجعي",
    "رقم الحادث",
    "رقم البلاغ",
    "رقم المحضر",
    "رقم المخالف",
    "رقم المعاملة",
    "رقم الواقعة",
)

# نماذج إقرار ميدانية بلا خانة رقم مرجعي/رقم حادث (الرقم الداخلي KH- يبقى للأرشيف فقط)
_NO_REF_FIELD_FORMS = frozenset({
    "decl_handover",      # إقرار تسليم مركبة
    "decl_hit_run",       # إقرار صدم وهروب
    "decl_settlement",    # إقرار صلح وتنازل
    "decl_animal_hit",    # نموذج صدم حيوان
    "decl_fault",         # إقرار بنسبة خطأ
    "decl_statement",     # أقوال سريعة في موقع الحادث
    "decl_flee_waiver",   # تنازل واقعة صدم وهروب
})


def _resolve_traffic_form_id(form_def: dict | None, form_id: str | None = None) -> str:
    fid = str(form_id or "").strip()
    if fid:
        return fid
    if not form_def:
        return ""
    try:
        for k, v in TRAFFIC_FORMS.items():
            if v is form_def:
                return str(k)
    except NameError:
        pass
    return str(form_def.get("form_id") or form_def.get("id") or "").strip()


def form_uses_reference_number(form_def: dict | None, form_id: str | None = None) -> bool:
    """هل النموذج يعتمد رقماً مرجعياً (حادث/بلاغ/محضر/إحالة)؟"""
    if not form_def:
        return False
    fid = _resolve_traffic_form_id(form_def, form_id)
    if fid in _NO_REF_FIELD_FORMS:
        return False
    if form_def.get("category") == "تكميل":
        return False
    # جميع نماذج الإحالة الطبية إلزامية الرقم المرجعي (تنسيق)
    if form_def.get("category") == "إحالة طبية":
        return True
    for fld in form_def.get("fields") or []:
        key = str(fld.get("key") or "")
        label = str(fld.get("label") or "")
        if key in _REF_FIELD_KEYS:
            return True
        if any(tok in label for tok in _REF_LABEL_TOKENS):
            return True
    return False


def form_primary_ref_field_key(form_def: dict | None) -> str:
    """مفتاح حقل الرقم المرجعي الأساسي داخل النموذج (غالباً incident_no)."""
    if not form_def:
        return "incident_no"
    for fld in form_def.get("fields") or []:
        key = str(fld.get("key") or "")
        if key in _REF_FIELD_KEYS:
            return key
    for fld in form_def.get("fields") or []:
        label = str(fld.get("label") or "")
        if any(tok in label for tok in _REF_LABEL_TOKENS):
            return str(fld.get("key") or "incident_no")
    return "incident_no"


def apply_manual_reference(values: dict | None, manual_ref: str, form_def: dict | None = None) -> dict:
    """دمج الرقم المرجعي اليدوي في قيم النموذج دون طمس الإدخال إن كان فارغاً."""
    out = dict(values or {})
    ref = normalize_western_digits(str(manual_ref or "").strip())
    out["manual_ref_no"] = ref
    if ref:
        primary = form_primary_ref_field_key(form_def)
        out[primary] = ref
        out["incident_no"] = ref
    return out


def sync_doc_no_with_manual_ref(manual_ref: str) -> str:
    """اعتماد الرقم اليدوي كـ doc_no عند تعبئته، وإلا الإبقاء على الرقم التلقائي المخزّن."""
    ref = normalize_western_digits(str(manual_ref or "").strip())
    st.session_state["manual_ref_no"] = ref
    auto = str(st.session_state.get("auto_doc_no") or "").strip()
    if not auto:
        auto = str(st.session_state.get("doc_no") or "").strip() or f"KH-{datetime.now(KSA_TZ).strftime('%y%m%d-%H%M%S')}"
        st.session_state["auto_doc_no"] = auto
    if ref:
        st.session_state.doc_no = ref
        return ref
    st.session_state.doc_no = auto
    return auto


def _is_agent_role(value: str) -> bool:
    text = str(value or "")
    return ("وكيل" in text) or ("وكالة" in text)


def _is_kin_receiver_role(value: str) -> bool:
    return "قريب المالك" in str(value or "")


def _field_rule_matches(rule: dict, fields_map: dict) -> bool:
    if not rule:
        return False
    nested = rule.get("all")
    if isinstance(nested, list):
        return bool(nested) and all(_field_rule_matches(part, fields_map) for part in nested)
    nested_any = rule.get("any")
    if isinstance(nested_any, list):
        return bool(nested_any) and any(_field_rule_matches(part, fields_map) for part in nested_any)
    source = display_choice(fields_map.get(rule.get("key"), ""))
    if "min_count" in rule:
        try:
            m = re.search(r"\d+", source)
            n = int(m.group()) if m else 0
            return n >= int(rule["min_count"])
        except Exception:
            return False
    if "equals" in rule:
        return source.strip() == str(rule.get("equals") or "").strip()
    tokens = rule.get("contains_any") or []
    return any(token in source for token in tokens)


def _field_is_visible(field: dict, fields_map: dict) -> bool:
    if _field_rule_matches(field.get("hide_if") or {}, fields_map):
        return False
    if _field_rule_matches(field.get("ui_hide_if") or {}, fields_map):
        return False
    rule = field.get("visible_if") or {}
    if rule and not _field_rule_matches(rule, fields_map):
        return False
    return True


_DEMO_SCENE_OFFICER = "الرقيب أول / سالم بن أحمد بن يحيى المالكي — دورية ميدانية 14"
_DEMO_AGE_BY_FORM = {
    "med_injury": "28",
    "med_morgue": "38",
    "med_toxicology": "29",
}
_DEMO_CLASS_BY_FORM = {
    "med_injury": ("injured_count", "2"),
    "med_morgue": ("deceased_count", "عدة جثامين (أكثر من متوفى في الحادث)"),
}
_DEMO_OTHER_DECEASED = (
    "2- فهد بن حسن بن علي القحطاني | هوية: 1075544332 - سعودي - 41 عاماً | مرافق بالمركبة."
)
_DEMO_KEY_FALLBACKS = {
    "scene_officer": _DEMO_SCENE_OFFICER,
    "other_deceased": _DEMO_OTHER_DECEASED,
    "incident_loc": "تقاطع طريق الملك فهد مع شارع السوق بمحافظة العارضة",
    "party_phone": "0553319082",
    "party_id": "1087654321",
    "party_name": "عبدالرحمن بن محمد بن علي السبيعي",
}


def apply_demo_fill_to_open_form(fid: str, form_def: dict) -> None:
    """تعبئة كل مفاتيح session_state الظاهرة للنموذج المفتوح ببيانات مرورية مترابطة."""
    import khafar_bail

    assigned = {}
    age_val = _DEMO_AGE_BY_FORM.get(fid, "30")
    class_key, class_val = _DEMO_CLASS_BY_FORM.get(fid, (None, None))

    for fld in form_def.get("fields") or []:
        key = str(fld.get("key") or "")
        if not key:
            continue
        sample = fld.get("sample")
        label = str(fld.get("label") or "")
        if sample in (None, ""):
            if key in _DEMO_KEY_FALLBACKS:
                sample = _DEMO_KEY_FALLBACKS[key]
            elif key.endswith("_person_age") or key.endswith("_age") or "عمر" in label:
                sample = age_val
            else:
                sample = ""
        if key == "other_deceased" and str(sample).strip() in ("", "2- ...", "2-…", "2-"):
            sample = _DEMO_OTHER_DECEASED
        opts = list(fld.get("options") or [])
        ftype = str(fld.get("type") or "")
        if class_key and key == class_key and class_val:
            sample = class_val
        if ftype == "multiselect":
            if isinstance(sample, str):
                sample = migrate_multiselect_value(sample, opts) or ([sample] if sample in opts else [])
            elif not isinstance(sample, list):
                sample = []
        if ftype == "select" and opts and sample not in opts:
            sample = opts[0] if not fld.get("require_choice") else (sample if sample in opts else opts[0])
        assigned[key] = sample

    for fld in form_def.get("fields") or []:
        rule = fld.get("visible_if") or {}
        contains = str(rule.get("contains_any") or "")
        if "أخرى" in contains:
            parent_val = str(assigned.get(rule.get("key"), "") or "")
            if "أخرى" not in parent_val:
                assigned[fld["key"]] = ""

    for key, sample in assigned.items():
        st.session_state[f"inp_{fid}_{key}"] = sample

    if fid in _DEMO_AGE_BY_FORM or any(
        str(fld.get("key") or "").endswith(("_person_age", "_age"))
        or "عمر" in str(fld.get("label") or "")
        for fld in (form_def.get("fields") or [])
    ):
        for extra_key in (f"{fid}_person_age", "med_person_age", "person_age"):
            st.session_state[f"inp_{fid}_{extra_key}"] = age_val
        for sk in list(st.session_state.keys()):
            s = str(sk)
            if s.startswith(f"inp_{fid}_") and s.endswith(("_person_age", "_age")):
                st.session_state[sk] = age_val
            if s.startswith("_kh_imp_med_age_") or s.startswith("_kh_med_age_fb_"):
                st.session_state[sk] = age_val

    bail_id = getattr(khafar_bail, "BAIL_ID", "decl_accident_bail")
    if fid == bail_id or "كفالة" in str(form_def.get("title") or ""):
        for spec in khafar_bail.BAIL_SPECS:
            key, dflt = spec[0], spec[3]
            val = assigned.get(key)
            if val in (None, ""):
                val = dflt
            st.session_state[f"inp_{fid}_{key}"] = val
            st.session_state[f"_bi_{key}"] = val
        for _bail_key, _bail_sample in (
            ("bail_kind", "كفالة حضورية"),
            ("bail_party_status", "الطرف الأول بنسبة خطأ 100%"),
            ("bail_license_status", "يحمل رخصة قيادة سارية المفعول"),
            ("bail_plate_status", "تحمل لوحات رسمية مطابقة"),
            ("bail_insurance_status", "يوجد تأمين ساري المفعول"),
        ):
            st.session_state[f"inp_{fid}_{_bail_key}"] = _bail_sample
            st.session_state[f"_bi_{_bail_key}"] = _bail_sample


_PARTY_ORDINALS = ["", "الأول", "الثاني", "الثالث", "الرابع", "الخامس"]
_COUNT_TOKEN = {1: "(2)", 2: "(2)", 3: "(3)", 4: "(4)", 5: "(5)"}


def _count_parties(values: dict) -> int:
    label = str((values or {}).get("party_count") or "")
    for count in (5, 4, 3, 2):
        if _COUNT_TOKEN[count] in label:
            return count
    return 2


def _count_visible_tokens(index: int) -> list[str]:
    return [_COUNT_TOKEN[n] for n in range(index, 6)]


_MED_INJURY_HEALTH_OPTS = ["خفيفة", "متوسطة", "بليغة"]
_MED_INJURY_ROLE_OPTS = [
    "سائق", "راكب", "مشاة", "سقوط", "دهس",
    "قائد دباب", "قائد سكوتر", "قائد دراجة هوائية",
]
_MED_INJURY_COUNT_OPTS = [str(n) for n in range(1, 11)]
_MED_INJURY_SAMPLES = [
    {},
    {"name": "موسى بن يحيى بن أحمد خبراني", "nationality": "سعودي", "age": "28", "nid": "1098877665", "health": "متوسطة", "role": "سائق"},
    {"name": "ريان بن موسى خبراني", "nationality": "سعودي", "age": "19", "nid": "1123344556", "health": "خفيفة", "role": "راكب"},
    {"name": "عادل محمد علي", "nationality": "يمني", "age": "34", "nid": "2456677889", "health": "بليغة", "role": "سائق"},
    {"name": "سعيد بن فهد العسيري", "nationality": "سعودي", "age": "41", "nid": "1045566778", "health": "خفيفة", "role": "مشاة"},
    {"name": "ماجد بن سالم القحطاني", "nationality": "سعودي", "age": "22", "nid": "1088990011", "health": "متوسطة", "role": "قائد دباب"},
]


def _injured_count(values: dict | None) -> int:
    """عدد المصابين المحالين (1–10) من الحقل الجديد أو الحقول inj*_name."""
    values = values or {}
    raw = str(values.get("injured_count") or "").strip()
    m = re.search(r"\d+", raw)
    if m:
        try:
            return max(1, min(10, int(m.group())))
        except Exception:
            pass
    named = 0
    for i in range(1, 11):
        if str(values.get(f"inj{i}_name") or "").strip():
            named = i
    if named:
        return named
    # توافق السجلات القديمة
    if _extra_people_listed(values.get("other_injured")) or _text_suggests_plural(values.get("cases_mode")) is True:
        return 2
    return 1


def _sync_med_injury_aliases(values: dict | None) -> dict:
    """مزامنة مفاتيح الأرشيف/التوافق مع الحقول الجديدة للمصابين."""
    v = dict(values or {})
    # ترحيل سجل قديم لمرة واحدة إن لم تُملأ الحقول الجديدة
    if not str(v.get("inj1_name") or "").strip() and str(v.get("party_name") or "").strip():
        v["inj1_name"] = str(v.get("party_name") or "").strip()
        legacy_id = str(v.get("party_id") or "").strip()
        if " - " in legacy_id:
            nid_part, nat_part = legacy_id.split(" - ", 1)
            v.setdefault("inj1_id", nid_part.strip())
            v.setdefault("inj1_nationality", nat_part.strip())
        else:
            v.setdefault("inj1_id", legacy_id)
        plate = str(v.get("plate_no") or "").strip()
        if plate and not str(v.get("inj1_role") or "").strip():
            for opt in _MED_INJURY_ROLE_OPTS:
                if opt in plate:
                    v["inj1_role"] = opt
                    break
    n = _injured_count(v)
    v["injured_count"] = str(n)
    v["cases_mode"] = f"{n} مصابين محالين" if n >= 2 else "مصاب واحد في حادث مروري"
    v["party_name"] = str(v.get("inj1_name") or v.get("party_name") or "").strip()
    v["party_id"] = str(v.get("inj1_id") or v.get("party_id") or "").strip()
    v["plate_no"] = str(v.get("inj1_role") or v.get("plate_no") or "").strip() or "-"
    return v


def _injured_person_block(index: int, sample: dict | None = None) -> list[dict]:
    sample = sample or {}
    count_rule = {"key": "injured_count", "min_count": index}
    pfx = f"inj{index}_"
    return [
        {"key": f"{pfx}name", "label": "الاسم", "type": "text",
         "sample": sample.get("name", ""), "visible_if": count_rule, "a4_hidden": True},
        {"key": f"{pfx}nationality", "label": "الجنسية", "type": "text",
         "sample": sample.get("nationality", "سعودي"), "visible_if": count_rule, "a4_hidden": True},
        {"key": f"{pfx}age", "label": "العمر", "type": "text",
         "sample": sample.get("age", "30"), "visible_if": count_rule, "a4_hidden": True},
        {"key": f"{pfx}id", "label": "رقم الهوية", "type": "text",
         "sample": sample.get("nid", ""), "visible_if": count_rule, "a4_hidden": True, "normalize_digits": True},
        {"key": f"{pfx}health", "label": "الحالة الصحية", "type": "select",
         "options": list(_MED_INJURY_HEALTH_OPTS),
         "sample": sample.get("health", "خفيفة"), "visible_if": count_rule, "a4_hidden": True},
        {"key": f"{pfx}role", "label": "نوع المشاركة", "type": "select",
         "options": list(_MED_INJURY_ROLE_OPTS),
         "sample": sample.get("role", "سائق"), "visible_if": count_rule, "a4_hidden": True},
    ]


def _med_injury_fields() -> list[dict]:
    fields = [
        {"key": "incident_no", "label": "رقم الحادث وتاريخه", "type": "text",
         "sample": "460986112 - 1448/06/08 هـ"},
        {"key": "hospital_name", "label": "المستشفى / الجهة الصحية الموجه لها", "type": "text",
         "sample": "مستشفى العارضة العام - قسم الطوارئ"},
        {"key": "injured_count", "label": "عدد المصابين المحالين", "type": "select",
         "options": list(_MED_INJURY_COUNT_OPTS), "sample": "1", "a4_keep_pair": True},
    ]
    for index in range(1, 11):
        sample = _MED_INJURY_SAMPLES[index] if index < len(_MED_INJURY_SAMPLES) else {}
        fields.extend(_injured_person_block(index, sample))
    fields.extend([
        {"key": "transport_way", "label": "وسيلة الوصول للمستشفى والحالة الأولية", "type": "select", "options": [
            "نُقل بواسطة فرقة الهلال الأحمر السعودي من موقع الحادث",
            "راجع الطوارئ عن طريق ذويه إثر الحادث",
            "راجع الطوارئ بنقل خاص إثر الحادث",
            "حضر برفقة الدورية المرورية المباشرة للموقع",
            OTHER_OPTION,
        ], "sample": "نُقل بواسطة فرقة الهلال الأحمر السعودي من موقع الحادث",
         "a4_compose": {"fmt": "{value}", "append_if": "transport_way_other", "append_fmt": " — {extra}"}},
        _other_field("transport_way", "اكتب وسيلة النقل يدوياً"),
        {"key": "security_hold", "label": "التوجيه الأمني بعد تلقي العلاج", "type": "select", "options": [
            "يُطلق سراحه بعد تلقي العلاج اللازم ما لم يكن مطلوباً لجهة أخرى",
            "يُتحفظ عليه أمنياً ويُشعر قسم مرور العارضة قبل خروجه لاستكمال التحقيق",
            "يبقى تحت الملاحظة الطبية مع تزويدنا بالتقرير الطبي العاجل",
            OTHER_OPTION,
        ], "sample": "يُطلق سراحه بعد تلقي العلاج اللازم ما لم يكن مطلوباً لجهة أخرى",
         "a4_compose": {"fmt": "{value}", "append_if": "security_hold_other", "append_fmt": " — {extra}"}},
        _other_field("security_hold", "اكتب التوجيه الأمني يدوياً"),
    ])
    return fields


def _med_injury_persons_table_html(fields_map: dict) -> str:
    """جدول رسمي لجميع المصابين داخل ورقة A4."""
    n = _injured_count(fields_map)
    head = (
        "<tr>"
        "<th style='width:5%'>م</th>"
        "<th style='width:22%'>الاسم</th>"
        "<th style='width:12%'>الجنسية</th>"
        "<th style='width:8%'>العمر</th>"
        "<th style='width:16%'>رقم الهوية</th>"
        "<th style='width:18%'>نوع المشاركة</th>"
        "<th style='width:19%'>الحالة الصحية</th>"
        "</tr>"
    )
    body_rows = []
    for i in range(1, n + 1):
        pfx = f"inj{i}_"
        cells = [
            str(i),
            str(fields_map.get(f"{pfx}name") or "-").strip() or "-",
            str(fields_map.get(f"{pfx}nationality") or "-").strip() or "-",
            str(fields_map.get(f"{pfx}age") or "-").strip() or "-",
            str(fields_map.get(f"{pfx}id") or "-").strip() or "-",
            str(fields_map.get(f"{pfx}role") or "-").strip() or "-",
            str(fields_map.get(f"{pfx}health") or "-").strip() or "-",
        ]
        body_rows.append(
            "<tr>"
            + "".join(
                f"<td class='val'>{html.escape(c)}</td>"
                for c in cells
            )
            + "</tr>"
        )
    inner = (
        '<table class="data-tbl injured-persons-tbl" style="width:100%;max-width:100%;'
        'border-collapse:collapse;table-layout:fixed;margin:2px 0 4px 0;box-sizing:border-box;">'
        f"<thead>{head}</thead><tbody>{''.join(body_rows)}</tbody></table>"
    )
    return (
        '<tr><td colspan="4" style="padding:2px 0 !important;border:1px solid #000 !important;'
        'background:#fff !important;">'
        '<div style="font-size:12.5px;font-weight:700;margin:2px 4px 4px;text-align:right;">'
        "بيانات المصابين المحالين</div>"
        f"{inner}</td></tr>"
    )


def _agr(singular: str, plural: str, is_plural: bool) -> str:
    """اختيار صياغة المفرد أو الجمع."""
    return plural if is_plural else singular


def _text_suggests_plural(text: str) -> bool | None:
    """True=جمع، False=مفرد، None=غير محسوم من النص."""
    raw = str(text or "").strip()
    if not raw:
        return None
    if any(tok in raw for tok in ("عدة", "أكثر من", "مصابين", "جثامين", "أطراف", "متعددين", "جماعة")):
        if "واحد" in raw and "عدة" not in raw and "أكثر" not in raw:
            return False
        return True
    if any(tok in raw for tok in ("واحد", "واحدة", "فرد", "مفرد", "جثمان واحد", "مصاب واحد", "طرف واحد")):
        return False
    return None
_text_suggests_plural = khafar_med_age.wrap_catalog_fn(_text_suggests_plural)


def _extra_people_listed(text: str) -> bool:
    raw = str(text or "").strip()
    if not raw:
        return False
    lowered = raw.replace("لا يوجد", "").replace("-", "").strip()
    if not lowered or lowered in {".", "لا", "بدون"}:
        return False
    return len(lowered) > 2


def _detect_people_count(values: dict, form_id: str = "") -> int:
    """استنتاج عدد الأشخاص/الأطراف لصياغة المفرد والجمع في الخطاب والحقول."""
    values = values or {}
    fid = str(form_id or "")

    if fid == "decl_settlement" or values.get("party_count"):
        return max(1, _count_parties(values))

    if fid == "med_injury" or values.get("injured_count") or values.get("cases_mode"):
        if values.get("injured_count") or any(str(k).startswith("inj") and str(k).endswith("_name") for k in values):
            return max(1, _injured_count(values))
        hint = _text_suggests_plural(values.get("cases_mode"))
        if hint is True or _extra_people_listed(values.get("other_injured")):
            return 2
        return 1

    if fid == "med_morgue" or values.get("deceased_count"):
        hint = _text_suggests_plural(values.get("deceased_count"))
        if hint is True or _extra_people_listed(values.get("other_deceased")):
            return 2
        return 1

    if fid == "decl_flee_waiver":
        return 2 if _flee_is_present(values) else 1

    if fid == "decl_animal_hit":
        return 2 if _animal_owner_present(values) else 1

    # نماذج الطرف الواحد افتراضياً (إقرار/محضر/تحليل سموم)
    for key in ("party_count", "cases_mode", "deceased_count", "people_count", "violators_count"):
        hint = _text_suggests_plural(values.get(key))
        if hint is True:
            return 2
        if hint is False:
            return 1
    return 1
_detect_people_count = khafar_med_age.wrap_catalog_fn(_detect_people_count)


def _is_plural_case(values: dict, form_id: str = "") -> bool:
    return _detect_people_count(values, form_id) >= 2


def _field_display_label(form_id: str, field: dict, values: dict) -> str:
    """تبديل تسميات الحقول بين المفرد والجمع حسب العدد الفعلي."""
    base = str((field or {}).get("label") or "")
    key = str((field or {}).get("key") or "")
    plural = _is_plural_case(values, form_id)
    if form_id == "med_injury":
        mapping = {
            "injured_count": ("عدد المصابين المحالين",) * 2,
            "security_hold": ("التوجيه الأمني بعد تلقي العلاج", "التوجيه الأمني بعد تلقي العلاج للمصابين"),
        }
        if key in mapping:
            return mapping[key][1] if plural else mapping[key][0]
    if form_id == "med_morgue":
        mapping = {
            "party_name": ("اسم المتوفى (أو مجهول الهوية مع أوصافه)", "اسم المتوفى الأول (أو مجهول الهوية مع أوصافه)"),
            "party_id": ("رقم الهوية / الإقامة والجنسية والعمر", "رقم الهوية / الإقامة والجنسية والعمر للمتوفى الأول"),
            "plate_no": ("المركبة ورقم اللوحة وصفة المتوفى بالحادث", "المركبة ورقم اللوحة وصفة المتوفى الأول بالحادث"),
            "forensic_order": ("التوجيه النظامي حيال التحفظ والكشف الطبي", "التوجيه النظامي حيال التحفظ والكشف الطبي للجثامين"),
            "other_deceased": ("بيانات الجثامين الإضافية عند تعدد الوفيات (الاسم، الهوية، الصفة)",) * 2,
        }
        if key in mapping:
            return mapping[key][1] if plural else mapping[key][0]
    if form_id == "decl_settlement" and key == "party_count":
        return base
    return base


def _form_display_title(form_def: dict, values: dict, form_id: str = "") -> str:
    title = str((form_def or {}).get("title") or "")
    fid = str(form_id or (form_def or {}).get("id") or "")
    plural = _is_plural_case(values, fid)
    if fid == "med_injury" or "مصاب / مصابين" in title:
        return "نموذج معالجة مصابين" if plural else "نموذج معالجة مصاب"
    if fid == "med_morgue" or "جثمان / جثامين" in title:
        return "نموذج إيداع جثامين" if plural else "نموذج إيداع جثمان"
    return title
_form_display_title = khafar_med_age.wrap_catalog_fn(_form_display_title)


def _official_recipient_heading(raw_name: str) -> str:
    """عنوان المخاطبة الرسمي: سعادة مدير … المحترم — بلا أقواس وبلا تكرار الألقاب."""
    name = str(raw_name or "").strip()
    name = re.sub(r"^[\s\(\（\[]+", "", name)
    name = re.sub(r"[\s\)\）\]]+$", "", name).strip()
    name = re.sub(r"^[(\（]\s*", "", name)
    name = re.sub(r"\s*[)\）]$", "", name).strip()
    if not name:
        name = "...................."
    has_saada = name.startswith("سعادة")
    has_mudir = bool(re.match(r"^(سعادة\s+)?مدير\b", name))
    if has_saada and has_mudir:
        heading = name
    elif has_mudir:
        heading = f"سعادة {name}"
    elif has_saada:
        rest = name[len("سعادة"):].strip()
        heading = f"سعادة مدير {rest}" if rest else "سعادة مدير ...................."
    else:
        heading = f"سعادة مدير {name}"
    if "المحترم" not in heading:
        heading = f"{heading} المحترم"
    return html.escape(heading)


def _format_medical_letter_html(recipient_raw: str, body_html: str) -> str:
    """خطاب طبي/جنائي رسمي: مخاطبة + سلام (بلا justify) ثم متن بضبط كامل متوازن."""
    heading = _official_recipient_heading(recipient_raw)
    body = str(body_html or "").strip()
    return _legal_addr_html(heading) + _legal_salam_html() + _legal_body_html(body)


def _med_injury_legal(m: dict) -> str:
    m = _sync_med_injury_aliases(m or {})
    n = _injured_count(m)
    plural = n >= 2
    mode_text = f"{n} مصابين محالين للعلاج" if plural else "مصاباً واحداً محالاً للعلاج"
    mode = _rtl_isolate(mode_text, as_html=True)
    if plural:
        aid_clause = "وإسعافهم ومعالجتهم وتنويم من تستدعي حالته الصحية ذلك"
        report_clause = "وموافاتنا بتقرير طبي مفصل ومعتمد لكل حالة يوضح نوع الإصابات ومدة الشفاء المقررة"
        exit_clause = "حيال خروجهم"
        arrive_clause = "والواصلين إليكم"
    else:
        aid_clause = "وإسعافه ومعالجته وتنويمه إن تستدعي حالته الصحية ذلك"
        report_clause = "وموافاتنا بتقرير طبي مفصل ومعتمد يوضح نوع الإصابة ومدة الشفاء المقررة"
        exit_clause = "حيال خروجه"
        arrive_clause = "والواصل إليكم"
    # بيانات المصابين تُعرض في جدول A4 — المتن يذكر الإحالة ووسيلة الوصول والتوجيه فقط
    body = (
        f"إشارةً إلى الحادث المروري الواقع لدينا، نبعث لسعادتكم ({mode})، "
        f"{arrive_clause} ({_sel(m, 'transport_way')}). "
        f"نأمل الأمر بإجراء الكشف الطبي اللازم {aid_clause}، {report_clause}، "
        f"مع اعتماد التوجيه الأمني التالي {exit_clause}: ({_sel(m, 'security_hold')})."
    )
    return _format_medical_letter_html(str((m or {}).get("hospital_name") or ""), body)


def _med_morgue_legal(m: dict) -> str:
    plural = _is_plural_case(m, "med_morgue")
    mode = _val(m, "deceased_count")
    extras = ""
    if plural and str(m.get("other_deceased") or "").strip():
        extras = f"، والبيان الإضافي للوفيات: ({_val(m, 'other_deceased')})"
    body_label = _agr("وبيانات الجثمان", "وبيانات الجثمان الأول", plural)
    import khafar_med_age; khafar_med_age.register_catalog(locals(), globals())
    receive_clause = _agr(
        "استلام وإيداع الجثمان في الثلاجة رسمياً",
        "استلام وإيداع الجثامين في الثلاجة رسمياً",
        plural,
    )
    import khafar_med_age; khafar_med_age.register_catalog(locals(), globals())
    report_clause = _agr(
        "وإجراء الكشف الطبي اللازم وموافاتنا بتقرير الوفاة المعتمد",
        "وإجراء الكشف الطبي اللازم وموافاتنا بتقارير الوفاة المعتمدة لكل حالة",
        plural,
    )
    body = (
        f"على إثر الحادث المروري الجسيم رقم ({_val(m, 'incident_no')})، جرى بعث ({mode}) للإيداع بثلاجة الموتى طرفكم، "
        f"{body_label}: ({_val(m, 'party_name')} - هوية: {_val(m, 'party_id')} - {_val(m, 'plate_no')})"
        f"{extras}، حيث كانت واقعة الوفاة والنقل: ({_sel(m, 'transport_death')}). "
        f"نأمل من سعادتكم الأمر بـ{receive_clause}، {report_clause}، "
        f"مع التقيد التام بالتوجيه النظامي التالي: ({_sel(m, 'forensic_order')})."
    )
    return _format_medical_letter_html(str((m or {}).get("hospital_name") or ""), body)
_med_morgue_legal = khafar_med_age.wrap_catalog_fn(_med_morgue_legal)


def _wall_optional_clause(label: str, value) -> str:
    text = str(value or "").strip()
    if not text or text in {"-", "—", "...................."}:
        return ""
    return f"، {label} ({text})"


def _wall_settlement_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_settlement", values)
    kind = wall_waiver_kind(values)
    wall_index = wall_waiving_party_index(values) or 1
    cause_index = 2 if wall_index == 1 else 1
    wall_role = WALL_HOME_ROLE if kind == "home" else WALL_SHOP_ROLE
    location = str(values.get("wall_location") or "").strip()
    shop = str(values.get("wall_shop_name") or "").strip()
    if kind == "shop":
        wall_phrase = f"السور التجاري التابع لـ ({shop}) الكائن في ({location})"
    else:
        wall_phrase = f"سور المنزل الكائن في ({location})"
    capacity = display_choice(values.get("wall_capacity")) or ""
    auth_clause = ""
    if "وكيل" in capacity or "مفوض" in capacity:
        auth_clause = _wall_optional_clause("مستند الصفة", values.get("wall_auth_doc"))
    deed_clause = _wall_optional_clause("رقم المستند", values.get("wall_deed_no"))
    cr_clause = _wall_optional_clause("السجل التجاري", values.get("wall_cr_no")) if kind == "shop" else ""
    damages = display_choice(values.get("wall_damage")) or ""
    detail = str(values.get("wall_damage_detail") or "").strip()
    damage_clause = f" وقد لحقت بالسور التلفيات التالية: ({damages})"
    if detail:
        damage_clause += f"، وتفاصيل المعاينة: ({detail})"
    damage_clause += "."
    basis = display_choice(values.get("wall_waiver_basis")) or ""
    basis_extra = str(values.get("wall_compensation") or "").strip()
    basis_clause = f" وأساس التنازل: ({basis})"
    if basis_extra:
        basis_clause += f"، وبيان ذلك: ({basis_extra})"
    basis_clause += "."
    return (
        f"أقر أنا الطرف المتنازل ({_val(values, f'p{wall_index}_name')})، "
        f"هوية رقم ({_val(values, f'p{wall_index}_id')})، "
        f"جوال ({_val(values, f'p{wall_index}_phone')})، "
        f"بصفتي ({wall_role})، وصفتي النظامية ({capacity}){auth_clause}، "
        f"ومستند إثبات الملكية والإشغال ({display_choice(values.get('wall_ownership')) or ''}){deed_clause}{cr_clause}، "
        f"وذلك عن {wall_phrase}.{damage_clause} "
        f"وقع الحادث المروري في ({_val(values, 'incident_loc')})، "
        f"وقائد المركبة المتسببة ({_val(values, f'p{cause_index}_name')})، "
        f"هوية رقم ({_val(values, f'p{cause_index}_id')})، "
        f"جوال ({_val(values, f'p{cause_index}_phone')})، "
        f"والمركبة المتسببة ({_val(values, f'p{cause_index}_vehicle')})."
        f"{basis_clause} "
        "وبموجب هذا الإقرار أتنازل تنازلاً نهائياً لا رجعة فيه عن مطالبتي الخاصة بتلفيات السور المذكور، "
        "وأبرئ ذمة الطرف المتسبب في الحادث وقائد المركبة المتسببة من المطالبة الخاصة بهذه التلفيات، "
        "دون إخلال بما تقضي به التعليمات النظامية في شأن الحق العام."
    )


def _settlement_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_settlement", values or {})
    if wall_waiver_kind(values):
        return _wall_settlement_legal(values)
    count = _count_parties(values)
    clauses = []
    for index in range(1, count + 1):
        ordinal = _PARTY_ORDINALS[index]
        role = str(values.get(f"p{index}_role") or "")
        if "مبلغ مالي" in role:
            role_text = f"بصفته في الإقرار (صلح وتنازل عن مبلغ مالي وقدره: {_val(values, f'p{index}_amount')})"
        else:
            role_text = f"صفته ({_val(values, f'p{index}_role')})"
        vehicle_text = (
            no_vehicle_fill(role)
            if party_has_no_vehicle(role)
            else _val(values, f"p{index}_vehicle")
        )
        clause = (
            f"الطرف {ordinal}: ({_val(values, f'p{index}_name')})، هوية رقم ({_val(values, f'p{index}_id')})، "
            f"جوال ({_val(values, f'p{index}_phone')})، مركبة ({vehicle_text})، "
            f"{role_text}، وتوقيعه ({_val(values, f'p{index}_capacity')})"
        )
        if "وكيل" in str(values.get(f"p{index}_capacity") or ""):
            clause += (
                f"، بموجب الوكالة الشرعية المخولة بالصلح والتنازل رقم ({_val(values, f'p{index}_wakala_no')}) "
                f"وتاريخ ({_val(values, f'p{index}_wakala_date')})، والوكيل الحاضر ({_val(values, f'p{index}_agent')})"
            )
        clauses.append(clause)
    compensation = ""
    compensation_raw = str((values or {}).get("compensation") or "").strip()
    if compensation_raw and compensation_raw not in {"-", "—", "...................."}:
        compensation = f" وتفاصيل العوض أو الإصلاح: ({_val(values, 'compensation')})."
    if count <= 1:
        opener = (
            f"أقر أنا الطرف الموقع أدناه في الحادث المروري الواقع في ({_val(values, 'incident_loc')})، "
            f"بصفتي الطرف الوحيد المشمول بهذا الصلح، وهو: "
        )
        closer = (
            f". وأساس الصلح والتنازل: ({_val(values, 'settlement_basis')}).{compensation} "
            f"وأقر بأن ({_val(values, 'injury_statement')}). "
            "وبموجب هذا الإقرار أُسقط مطالبتي بالحق الخاص إسقاطاً نهائياً لا رجعة فيه أمام قسم مرور العارضة "
            "وأمام الجهات القضائية، وأُبرئ الذمة فيما شمله هذا الصلح من التلفيات المادية."
        )
    else:
        opener = (
            f"نقر نحن الأطراف الموقعة أدناه في الحادث المروري الواقع في ({_val(values, 'incident_loc')})، "
            f"وعدد الأطراف المشمولين بهذا الصلح ({count})، وهم: "
        )
        closer = (
            f". وأساس الصلح والتنازل: ({_val(values, 'settlement_basis')}).{compensation} "
            f"ونقر بأن ({_val(values, 'injury_statement')}). "
            "وبموجب هذا الإقرار نُسقط مطالبتنا بالحق الخاص إسقاطاً نهائياً لا رجعة فيه أمام قسم مرور العارضة "
            "وأمام الجهات القضائية، ونُبرئ ذمة بعضنا فيما شمله هذا الصلح من التلفيات المادية."
        )
    return opener + "؛ ".join(clauses) + closer


def _refresh_settlement_legal_text(rec: dict) -> dict:
    """أعد توليد متن إقرار الصلح من الحقول حتى يدخل العوض في الفقرة القانونية."""
    out = dict(rec or {})
    if str(out.get("form_id") or "") != "decl_settlement":
        return out
    fields = out.get("fields") if isinstance(out.get("fields"), dict) else {}
    if not fields:
        try:
            fields = json.loads(out.get("fields_json") or "{}")
        except Exception:
            fields = {}
    if not isinstance(fields, dict):
        fields = {}
    out["legal_text"] = normalize_official_legal_text(_settlement_legal(fields))
    return out


def _flee_is_present(values: dict) -> bool:
    return "حضور" in str((values or {}).get("waiver_status") or "")


def _animal_owner_present(values: dict) -> bool:
    return "حضور مالك" in str((values or {}).get("legal_mode") or "")


def _animal_type_text(values: dict) -> str:
    kind = str((values or {}).get("animal_type") or "").strip()
    if "أخرى" in kind:
        custom = str((values or {}).get("animal_type_other") or "").strip()
        return custom or kind
    return kind or "-"


def _animal_hit_legal(values: dict) -> str:
    animal = _rtl_isolate(_animal_type_text(values), as_html=True)
    count = _val(values, "animal_count")
    damages = _val(values, "vehicle_damage")
    health = _val(values, "health_status")
    animal_state = _val(values, "animal_state")
    mode = str(values.get("legal_mode") or "")
    harm_line = f"{damages} — الحالة الصحية: {health}"
    if "مجهول المالك" in mode or "سائب" in mode:
        return (
            f"أقر أنا السائق الموضح اسمي وهويتي أعلاه، وأنا بكامل أهليتي المعتبرة شرعاً ونظاماً، "
            f"بأنه أثناء قيادتي للمركبة المذكورة في الموقع والتاريخ المحددين أعلاه وقع لي حادث صدم حيوان من نوع "
            f"({animal} - العدد: {count}) خرج فجأة إلى نهر الطريق، ونتج عن الحادث ({harm_line}) "
            f"وحالة الحيوان ({animal_state}). كما أقر بعد المعاينة عدم وجود وسم ظاهر أو معرفة بمالك للحيوان في حينه، "
            f"ولا أتهم أحداً بالتسبب العمد، وأطلب استكمال الإجراءات النظامية ومنحي إذن إصلاح للمركبة، "
            f"مع احتفاظي بحقي النظامي في حال ظهور مالك للحيوان يثبت تفريطه وفق نظام المرور ولائحته التنفيذية، "
            f"وعلى ذلك أقر وأوقع."
        )
    if "صلح" in mode and "تنازل" in mode:
        return (
            f"نقر نحن الطرفين الموقعين أدناه: السائق المقر ({_val(values, 'party_name')}) هوية رقم ({_val(values, 'party_id')}) "
            f"جوال ({_val(values, 'party_phone')}) قائد المركبة ({_val(values, 'vehicle_desc')}) لوحة ({_val(values, 'plate_no')})، "
            f"ومالك الحيوان ({_val(values, 'owner_name')}) هوية رقم ({_val(values, 'owner_id')}) جوال ({_val(values, 'owner_phone')})، "
            f"بوقوع حادث صدم حيوان من نوع ({animal} - العدد: {count}) "
            f"بتاريخ ({_val(values, 'incident_datetime')}) بموقع ({_val(values, 'incident_loc')}) وحالة الطريق ({_val(values, 'road_condition')})، "
            f"وحالة الحيوان ({animal_state}) ووسمه/شريحته ({_val(values, 'tag_status')} — {_val(values, 'tag_detail')})، "
            f"ونتج عن الحادث ({harm_line}). وقد تصالحنا تصالحاً تاماً بـ ({_val(values, 'settlement_detail')})، "
            f"وتنازل كل طرف عن الآخر تنازلاً نهائياً مبرئاً للذمة في الحق الخاص المتعلق بالمركبة والحيوان، "
            f"دون الإخلال بما تقضي به التعليمات النظامية بشأن الحق العام، وعلى ذلك نقر ونوقع."
        )
    return (
        f"جري إثبات واقعة صدم حيوان رسمياً بين السائق المقر ({_val(values, 'party_name')}) هوية رقم ({_val(values, 'party_id')}) "
        f"جوال ({_val(values, 'party_phone')}) قائد المركبة ({_val(values, 'vehicle_desc')}) لوحة ({_val(values, 'plate_no')})، "
        f"ومالك الحيوان ({_val(values, 'owner_name')}) هوية رقم ({_val(values, 'owner_id')}) جوال ({_val(values, 'owner_phone')})، "
        f"وذلك بتاريخ ({_val(values, 'incident_datetime')}) "
        f"بموقع ({_val(values, 'incident_loc')}) وحالة الطريق ({_val(values, 'road_condition')})، "
        f"ونوع الحيوان ({animal} - العدد: {count}) وحالته ({animal_state}) ووسمه/شريحته "
        f"({_val(values, 'tag_status')} — {_val(values, 'tag_detail')})، وما نتج عن الحادث ({harm_line}). "
        f"وأقوال الطرفين وتفاصيل المطالبة بالحق الخاص: ({_val(values, 'settlement_detail')}). "
        f"ويُوثَّق ذلك لاستكمال إجراءات الفصل في الحق الخاص وفق نظام المرور ولائحته التنفيذية، دون إخلال بالحق العام."
    )


def _flee_waiver_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_flee_waiver", values)
    capacity = str(values.get("signer_capacity") or "")
    if "وكيل" in capacity:
        capacity_text = (
            f"بصفتي وكيلاً شرعياً مخولاً بالتنازل بموجب الوكالة رقم ({_val(values, 'wakala_no')}) "
            f"وتاريخ ({_val(values, 'wakala_date')})، والوكيل الحاضر ({_val(values, 'agent_present')})،"
        )
    else:
        capacity_text = "بصفتي أصالة عن نفسي،"
    if _flee_is_present(values):
        branch = (
            f"وذلك بعد حضور الطرف المتسبب ({_val(values, 'cause_name')})، هوية رقم ({_val(values, 'cause_id')})، "
            f"جوال ({_val(values, 'cause_phone')})، ومركبته ({_val(values, 'cause_vehicle')})، "
            f"وتفاصيل التسوية أو العوض المستلم: ({_val(values, 'settlement_detail')}). "
        )
    else:
        branch = f"وأطلب حفظ وإقفال البلاغ بسبب ({_val(values, 'close_reason')}). "
    return (
        f"أقر أنا المُبلّغ المتضرر ({_val(values, 'party_name')})، هوية رقم ({_val(values, 'party_id')})، "
        f"جوال ({_val(values, 'party_phone')})، "
        + (
            f"بصفتي ({_sel(values, 'reporter_role')})، "
            if party_has_no_vehicle(values.get("reporter_role"))
            else f"والمركبة المتضررة ({_val(values, 'plate_no')})، "
        )
        + f"{capacity_text} "
        f"بشأن بلاغ الصدم والهروب الواقع في ({_val(values, 'incident_loc')})، "
        f"وحالة التنازل: ({_val(values, 'waiver_status')}). {branch}"
        "وبموجب هذا الإقرار أتنازل تنازلاً نهائياً لا رجعة فيه عن حقي الخاص في واقعة الصدم والهروب المشار إليها، "
        "وأُبرئ ذمة الطرف الآخر من التلفيات المادية محل هذا التنازل. "
        "(علماً بأن هذا التنازل يقتصر على الحق الخاص فقط ولا يخل بتطبيق الإجراءات النظامية المقررة بالحق العام "
        "حيال مخالفة الهروب من موقع الحادث وفق نظام المرور ولائحته التنفيذية)."
    )


def _waiver_signers(form_id: str, fields_map: dict) -> list[dict]:
    fields_map = fields_map or {}
    form_id = str(form_id or "")
    if form_id == "decl_settlement":
        signers = []
        for index in range(1, _count_parties(fields_map) + 1):
            ordinal = _PARTY_ORDINALS[index]
            name = str(fields_map.get(f"p{index}_name") or "").strip()
            capacity = str(fields_map.get(f"p{index}_capacity") or "").strip()
            agent = str(fields_map.get(f"p{index}_agent") or "").strip()
            if wall_waiver_kind(fields_map) and index == (wall_waiving_party_index(fields_map) or 1):
                wall_capacity = str(fields_map.get("wall_capacity") or "").strip()
                auth_doc = str(fields_map.get("wall_auth_doc") or "").strip()
                role = f"{wall_capacity} — {auth_doc}" if (wall_capacity and auth_doc) else (wall_capacity or capacity)
            else:
                role = f"{capacity} — {agent}" if ("وكيل" in capacity and agent) else capacity
            signers.append({
                "pad": f"p{index}",
                "header": f"توقيع الطرف {ordinal}",
                "name": name,
                "role": role,
                "pad_title": f"لوحة توقيع: الطرف {ordinal}",
                "sub": " — ".join(part for part in (name, role) if part) or f"الطرف {ordinal}",
            })
        return signers
    if form_id == "decl_flee_waiver":
        name = str(fields_map.get("party_name") or "").strip()
        capacity = str(fields_map.get("signer_capacity") or "").strip()
        agent = str(fields_map.get("agent_present") or "").strip()
        role = f"{capacity} — {agent}" if ("وكيل" in capacity and agent) else capacity
        signers = [{
            "pad": "p1",
            "header": "توقيع المُبلّغ المتنازل",
            "name": name,
            "role": role,
            "pad_title": "لوحة توقيع: المُبلّغ المتنازل",
            "sub": " — ".join(part for part in (name, role) if part) or "المُبلّغ المتنازل",
        }]
        if _flee_is_present(fields_map):
            cause_name = str(fields_map.get("cause_name") or "").strip()
            signers.append({
                "pad": "p2",
                "header": "توقيع الطرف المتسبب",
                "name": cause_name,
                "role": "الطرف المتسبب الحاضر",
                "pad_title": "لوحة توقيع: الطرف المتسبب",
                "sub": cause_name or "الطرف المتسبب",
            })
        return signers
    if form_id == "decl_animal_hit":
        driver = str(fields_map.get("party_name") or "").strip()
        signers = [{
            "pad": "p1",
            "header": "توقيع وبصمة السائق المقر",
            "name": driver,
            "role": "السائق المقر",
            "pad_title": "لوحة توقيع: السائق المقر",
            "sub": driver or "السائق المقر",
        }]
        if _animal_owner_present(fields_map):
            owner = str(fields_map.get("owner_name") or "").strip()
            signers.append({
                "pad": "p2",
                "header": "توقيع وبصمة مالك الحيوان",
                "name": owner,
                "role": "مالك الحيوان",
                "pad_title": "لوحة توقيع: مالك الحيوان",
                "sub": owner or "مالك الحيوان",
            })
        return signers
    # كفالة: الكفيل + المكفول (خانتان مستقلتان)
    if form_id in ("decl_accident_bail", "decl_bail") or "كفالة" in form_id:
        from khafar_choice_rules import bail_is_personal_undertaking
        bailed = str(fields_map.get("bailed_name") or "").strip()
        if bail_is_personal_undertaking(fields_map.get("bail_kind")):
            return [{
                "pad": "bailed",
                "header": "إقرار وتوقيع المتعهد شخصياً",
                "name": bailed,
                "role": "المتعهد شخصياً",
                "pad_title": "لوحة توقيع: المتعهد شخصياً",
                "sub": bailed or "المتعهد شخصياً",
            }]
        guarantor = str(fields_map.get("guarantor_name") or "").strip()
        return [
            {
                "pad": "guarantor",
                "header": "إقرار وتوقيع الكفيل الضامن",
                "name": guarantor,
                "role": "الكفيل الضامن",
                "pad_title": "لوحة توقيع: الكفيل الضامن",
                "sub": guarantor or "الكفيل الضامن",
            },
            {
                "pad": "bailed",
                "header": "إقرار وتوقيع المكفول (طرف الحادث)",
                "name": bailed,
                "role": "المكفول",
                "pad_title": "لوحة توقيع: المكفول",
                "sub": bailed or "المكفول",
            },
        ]
    return []


def _party_block(index: int, sample: dict) -> list[dict]:
    ordinal = _PARTY_ORDINALS[index]
    count_rule = {"key": "party_count", "contains_any": _count_visible_tokens(index)}
    agent_rule = {"all": [count_rule, {"key": f"p{index}_capacity", "contains_any": ["وكيل"]}]}
    money_rule = {"all": [count_rule, {"key": f"p{index}_role", "contains_any": ["مبلغ مالي"]}]}
    prefix = f"p{index}_"
    return [
        {"key": f"{prefix}name", "label": f"الاسم الرباعي للطرف {ordinal}", "type": "text", "sample": sample["name"],
         "visible_if": count_rule, "a4_label": f"الطرف {ordinal}", "a4_keep_pair": True,
         "a4_compose": {"keys": [f"{prefix}id"], "fmt": "{value} — هوية: {" + prefix + "id}"}},
        {"key": f"{prefix}id", "label": f"رقم الهوية أو الإقامة للطرف {ordinal}", "type": "text", "sample": sample["nid"],
         "visible_if": count_rule, "a4_hidden": True},
        {"key": f"{prefix}phone", "label": f"رقم جوال الطرف {ordinal}", "type": "text", "sample": sample["phone"],
         "visible_if": count_rule, "a4_label": f"جوال الطرف {ordinal}", "a4_keep_pair": True},
        {"key": f"{prefix}role", "label": f"صفته في الإقرار — الطرف {ordinal}", "type": "select",
         "options": ["متنازل ومبرئ للذمة", "متنازل له", "صلح وتنازل متبادل", "صلح وتنازل عن مبلغ مالي", "مشاة", "صاحب منزل متضرر", "صاحب محل تجاري متضرر", "صاحب ممتلكات ثابتة متضررة", WALL_HOME_ROLE, WALL_SHOP_ROLE],
         "sample": sample["role"],
         "visible_if": count_rule, "a4_label": f"صفة الطرف {ordinal}", "a4_keep_pair": True,
         "a4_compose": {
             "keys": [f"{prefix}capacity"],
             "fmt": "{value} — التوقيع: {" + prefix + "capacity}",
             "append_if": f"{prefix}amount",
             "append_fmt": " — وقدره: {extra}",
         }},
        {"key": f"{prefix}vehicle", "label": f"نوع المركبة ورقم لوحتها — الطرف {ordinal}", "type": "text", "sample": sample["vehicle"],
         "visible_if": count_rule, "a4_label": f"مركبة الطرف {ordinal}", "a4_keep_pair": True,
         "ui_hide_if": {"any": [
             {"key": f"{prefix}role", "contains_any": list(NO_VEHICLE_ROLE_TOKENS)},
             {"all": [
                 {"key": "waiver_subject", "contains_any": ["سور منزل", "سور تجاري"]},
                 {"key": "party_count", "contains_any": _count_visible_tokens(index)},
             ]} if index == 1 else {"key": f"{prefix}role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
         ]}},
        {"key": f"{prefix}amount", "label": f"💰 مقدار المبلغ المالي — الطرف {ordinal}", "type": "text",
         "placeholder": "اكتب المبلغ رقماً أو كتابة (مثال: 5000 ريال سعودي)",
         "sample": "5000 ريال سعودي", "visible_if": money_rule, "stack_under": True, "a4_hidden": True},
        {"key": f"{prefix}capacity", "label": f"صفة التوقيع — الطرف {ordinal}", "type": "select",
         "options": ["أصالة عن نفسه", "وكيل شرعي مخول بالتنازل"], "sample": sample["cap"],
         "visible_if": count_rule, "a4_hidden": True,
         **({"ui_hide_if": {"key": "waiver_subject", "contains_any": ["سور منزل", "سور تجاري"]}} if index == 1 else {})},
        {"key": f"{prefix}wakala_no", "label": f"رقم الوكالة الشرعية المخولة بالصلح والتنازل — الطرف {ordinal}", "type": "text",
         "sample": sample.get("wakala", "461829405"), "visible_if": agent_rule, "a4_label": f"وكالة الطرف {ordinal}", "a4_keep_pair": True,
         "a4_compose": {"keys": [f"{prefix}wakala_date", f"{prefix}agent"], "fmt": "رقم {value} بتاريخ {" + prefix + "wakala_date} — الوكيل: {" + prefix + "agent}"}},
        {"key": f"{prefix}wakala_date", "label": f"تاريخ الوكالة — الطرف {ordinal}", "type": "text",
         "sample": sample.get("wakala_date", "1448/04/15 هـ"), "visible_if": agent_rule, "a4_hidden": True},
        {"key": f"{prefix}agent", "label": f"اسم وهوية الوكيل الحاضر — الطرف {ordinal}", "type": "text",
         "sample": sample.get("agent", "فهد بن سعيد القحطاني — هوية 1099887766"), "visible_if": agent_rule, "a4_hidden": True},
    ]


_SETTLEMENT_PARTY_SAMPLES = [
    {},
    {"name": "محمد بن علي بن سعد السبيعي", "nid": "1023456789", "phone": "0551112233", "vehicle": "تويوتا كامري أبيض - ح ط ر 4512", "role": "صلح وتنازل متبادل", "cap": "أصالة عن نفسه"},
    {"name": "عبدالرحمن بن محمد بن علي السبيعي", "nid": "1087654321", "phone": "0551234567", "vehicle": "هيونداي سوناتا رمادي - ب د ع 8821", "role": "صلح وتنازل متبادل", "cap": "وكيل شرعي مخول بالتنازل", "wakala": "461829405", "wakala_date": "1448/04/15 هـ", "agent": "فهد بن سعيد القحطاني — هوية 1099887766"},
    {"name": "خالد بن سعيد بن أحمد الزهراني", "nid": "1065432189", "phone": "0509876543", "vehicle": "كيا سيراتو أبيض - ع م ن 2039", "role": "متنازل ومبرئ للذمة", "cap": "أصالة عن نفسه"},
    {"name": "سلطان بن فهد بن ناصر الحربي", "nid": "1092233445", "phone": "0543322110", "vehicle": "فورد تورس أسود - د ص ق 7740", "role": "متنازل له", "cap": "أصالة عن نفسه"},
    {"name": "ياسر بن إبراهيم بن حمد الشهري", "nid": "1078899001", "phone": "0567788990", "vehicle": "نيسان باترول بيج - أ ك س 1190", "role": "صلح وتنازل متبادل", "cap": "أصالة عن نفسه"},
]


def _settlement_fields() -> list[dict]:
    wall_rule = {"any": [
        {"key": "waiver_subject", "contains_any": ["سور منزل", "سور تجاري"]},
        {"key": "p1_role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
        {"key": "p2_role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
        {"key": "p3_role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
        {"key": "p4_role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
        {"key": "p5_role", "contains_any": [WALL_HOME_ROLE, WALL_SHOP_ROLE]},
    ]}
    shop_rule = {"any": [
        {"key": "waiver_subject", "contains_any": ["سور تجاري"]},
        {"key": "p1_role", "contains_any": [WALL_SHOP_ROLE]},
        {"key": "p2_role", "contains_any": [WALL_SHOP_ROLE]},
        {"key": "p3_role", "contains_any": [WALL_SHOP_ROLE]},
        {"key": "p4_role", "contains_any": [WALL_SHOP_ROLE]},
        {"key": "p5_role", "contains_any": [WALL_SHOP_ROLE]},
    ]}
    wall_auth_rule = {"all": [wall_rule, {"key": "wall_capacity", "contains_any": ["وكيل", "مفوض"]}]}
    fields = [
        {"key": "incident_loc", "label": "موقع الحادث", "type": "text", "sample": "تقاطع طريق الملك فهد مع شارع السوق بالعارضة", "a4_keep_pair": True},
        {"key": "waiver_subject", "label": "موضوع التنازل", "type": "select",
         "options": list(WALL_WAIVER_SUBJECTS), "sample": "تنازل بين مركبات الأطراف",
         "require_choice": True, "a4_keep_pair": True},
        {"key": "party_count", "label": "عدد أطراف الحادث المشمولين بالتنازل", "type": "select",
         "options": ["طرفان (2)", "ثلاثة أطراف (3)", "أربعة أطراف (4)", "خمسة أطراف (5)"],
         "sample": "طرفان (2)", "a4_keep_pair": True},
        {"key": "wall_location", "label": "موقع السور المتضرر (الحي - الشارع - المعلم القريب)", "type": "text",
         "sample": "حي الروضة، شارع الأمير سلطان، مقابل جامع الروضة", "visible_if": wall_rule, "a4_keep_pair": True},
        {"key": "wall_capacity", "label": "صفة المتنازل النظامية", "type": "select",
         "options": with_placeholder(list(WALL_CAPACITY_OPTIONS)), "sample": "مالك العقار أصالة عن نفسه",
         "require_choice": True, "visible_if": wall_rule, "a4_keep_pair": True},
        {"key": "wall_auth_doc", "label": "رقم الوكالة وخطاب التفويض وتاريخه", "type": "text",
         "sample": "وكالة 461829405 بتاريخ 1448/04/15 هـ", "visible_if": wall_auth_rule, "a4_keep_pair": True},
        {"key": "wall_ownership", "label": "مستند إثبات الملكية والإشغال", "type": "select",
         "options": with_placeholder(list(WALL_OWNERSHIP_OPTIONS)), "sample": "صك ملكية عقاري",
         "require_choice": True, "visible_if": wall_rule, "a4_keep_pair": True},
        {"key": "wall_deed_no", "label": "رقم الصك والمستند (اختياري عند عدم توفره لحظة المباشرة)", "type": "text",
         "sample": "", "visible_if": wall_rule, "a4_keep_pair": True},
        {"key": "wall_shop_name", "label": "اسم المنشأة التجارية والعقار التجاري", "type": "text",
         "sample": "مؤسسة الواحة للمواد الغذائية", "visible_if": shop_rule, "a4_keep_pair": True},
        {"key": "wall_cr_no", "label": "رقم السجل التجاري (اختياري ميدانياً)", "type": "text",
         "sample": "", "visible_if": shop_rule, "a4_keep_pair": True},
        {"key": "wall_damage", "label": "وصف التلفيات اللاحقة بالسور", "type": "multiselect",
         "options": list(WALL_DAMAGE_OPTIONS), "sample": ["تضرر البلوك واللياسة"],
         "require_choice": True, "visible_if": wall_rule},
        {"key": "wall_damage_detail", "label": "تفاصيل معاينة تلفيات السور", "type": "textarea",
         "sample": "تضرر ثلاثة مداميك من البلوك مع تشقق اللياسة بطول مترين.",
         "visible_if": wall_rule},
        {"key": "wall_waiver_basis", "label": "أساس التنازل", "type": "select",
         "options": with_placeholder(list(WALL_BASIS_OPTIONS)),
         "sample": "تنازل تام لوجه الله تعالى دون مقابل",
         "require_choice": True, "visible_if": wall_rule, "a4_keep_pair": True},
        {"key": "wall_compensation", "label": "بيان قيمة الإصلاح المستلمة وخطاب الالتزام", "type": "textarea",
         "sample": "", "visible_if": {"all": [wall_rule, {"key": "wall_waiver_basis", "contains_any": ["استلام", "التزام"]}]},
         "a4_keep_pair": True},
    ]
    for index in range(1, 6):
        fields.extend(_party_block(index, _SETTLEMENT_PARTY_SAMPLES[index]))
    fields.extend([
        {"key": "settlement_basis", "label": "أساس الصلح والتنازل", "type": "select", "options": [
            "صلح وتنازل متبادل بين الأطراف وإصلاح كل طرف لمركبته على حسابه الخاص",
            "تنازل تام بدون مقابل إبراءً للذمة",
            "تنازل بعد استلام عوض مالي",
            "تنازل بعد اتفاق إصلاح التلفيات",
        ], "sample": "صلح وتنازل متبادل بين الأطراف وإصلاح كل طرف لمركبته على حسابه الخاص",
         "ui_hide_if": {"key": "waiver_subject", "contains_any": ["سور منزل", "سور تجاري"]}},
        {"key": "compensation", "label": "مقدار العوض المالي المستلم أو تفاصيل اتفاق الإصلاح", "type": "textarea",
         "sample": "استلم الطرف الأول مبلغ (1500) ريال مقابل إصلاح الصدام، وأصلح الطرف الثاني مركبته على حسابه.",
             "visible_if": {"key": "settlement_basis", "contains_any": ["عوض", "إصلاح التلفيات"]}},
        {"key": "accident_result", "label": "نتيجة الحادث", "type": "select",
         "options": ACCIDENT_RESULT_OPTIONS, "sample": "تلفيات مادية فقط", "require_choice": True},
        {"key": "hospital_name", "label": "المستشفى / الجهة الصحية", "type": "text",
         "sample": "مستشفى العارضة العام",
         "ui_hide_if": {"key": "accident_result", "contains_any": ["تلفيات مادية فقط"]}},
        {"key": "medical_report", "label": "التقرير الطبي أو رقم الإحالة", "type": "text",
         "sample": "",
         "ui_hide_if": {"key": "accident_result", "contains_any": ["تلفيات مادية فقط"]}},
        {"key": "injury_detail", "label": "بيان الإصابات أو الوفاة", "type": "textarea",
         "sample": "",
         "ui_hide_if": {"key": "accident_result", "contains_any": ["تلفيات مادية فقط"]}},
        {"key": "injury_statement", "label": "الإقرار المروري", "type": "textarea", "prefill_sample": True,
         "sample": "الحادث تلفيات مادية فقط ولا توجد أي إصابات بشرية أو وفيات أو تلفيات في الممتلكات العامة"},
    ])
    return fields


def _toxicology_legal(values: dict) -> str:
    awtar = normalize_western_digits(str((values or {}).get("awtar_no") or "").strip())
    awtar_clause = (
        f" والمقيد بمنصة (أوتار) برقم: ({_rtl_isolate(awtar, as_html=True)})"
        if awtar
        else ""
    )
    body = (
        f"استناداً إلى أحكام نظام المرور ولائحته التنفيذية وإجراءات الاستدلال في الحادث/المحضر رقم ({_val(values, 'incident_no')})"
        f"{awtar_clause}، "
        f"نبعث لسعادتكم المدعو ({_val(values, 'party_name')})، حامل الهوية رقم ({_val(values, 'party_id')})، وصفته ({_sel(values, 'party_role')})"
        + (
            f"، وبيانات مركبته ({_val(values, 'plate_no')})"
            if ("سائق" in str((values or {}).get("party_role") or "") or "قائد" in str((values or {}).get("party_role") or ""))
            else ""
        )
        + "، "
        f"وذلك بناءً على المسوغ النظامي: ({_sel(values, 'suspicion_signs')}). نأمل توجيه المختصين بإجراء ({_sel(values, 'sample_type')}) وفق الأصول الفنية المعتمدة "
        f"وتوثيق وقت أخذ العينة وسلسلة الحيازة النظامية، وموافاتنا بالتقرير المخبري القطعي السري في مظروف رسمي مختوم، مع مراعاة الترتيب الأمني: ({_val(values, 'escort_info')})."
    )
    return _format_medical_letter_html(str((values or {}).get("lab_dest") or ""), body)


def _decl_fault_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_fault", values)
    kind = display_choice(values.get("accident_kind"))
    party_role = str(values.get("party_role") or "")
    pedestrian = "مشاة" in kind or party_has_no_vehicle(party_role)
    single = accident_is_single_party_safe(values)
    if "مشاة" in kind or party_is_pedestrian(party_role):
        party_bit = "بصفتي طرفاً من المشاة"
    elif party_has_no_vehicle(party_role):
        party_bit = f"بصفتي ({_sel(values, 'party_role')})"
    else:
        party_bit = f"قائد المركبة ({_val(values, 'plate_no')})"
    other_bit = (
        "في الحادث المروري المفرد دون طرف آخر"
        if single
        else f"في الحادث المروري الواقع مع الطرف الآخر ({_val(values, 'other_party')})"
    )
    license_bit = (
        ""
        if pedestrian
        else f"وحالة رخصة القيادة ({_sel(values, 'driver_license_status')}) وحالة اللوحات ({_sel(values, 'vehicle_plate_status')})، "
    )
    insurance_bit = ""
    if not pedestrian:
        insurance_bit = f"وحالة التأمين ({_sel(values, 'insurance_status')})، "
        if not insurance_is_absent_safe(values.get("insurance_status")):
            company = str(values.get("insurance_company") or "").strip()
            policy = str(values.get("insurance_policy") or "").strip()
            if company or policy:
                insurance_bit += f"شركة التأمين ({company or '....................'}) ورقم الوثيقة ({policy or '....................'})، "
    result_bit = f"ونتيجة الحادث ({_sel(values, 'accident_result')})، "
    injury_bit = ""
    if display_choice(values.get("accident_result")) and display_choice(values.get("accident_result")) != "تلفيات مادية فقط":
        injury_bit = (
            f"والمستشفى ({_val(values, 'hospital_name')}) والتقرير الطبي ({_val(values, 'medical_report')}) "
            f"وبيان الإصابات ({_val(values, 'injury_detail')})، "
        )
    return (
        f"أقر أنا ({_val(values, 'party_name')})، حامل الهوية رقم ({_val(values, 'party_id')})، {party_bit}، "
        f"وأنا بكامل أهليتي المعتبرة شرعاً ونظاماً، باطلاعي وموافقتي واقتناعي التام بنسبة الخطأ المقررة عليّ وقدرها ({_val(values, 'fault_ratio')}) "
        f"{other_bit} نتيجة ({_sel(values, 'fault_cause')})، "
        f"{license_bit}{insurance_bit}{result_bit}{injury_bit}"
        f"والمبنية على المعاينة الميدانية للآثار المادية وأحكام نظام المرور ولائحته التنفيذية، مع احتفاظ الأطراف بحقوقهم التأمينية والنظامية."
    )


def accident_is_single_party_safe(values: dict) -> bool:
    from khafar_choice_rules import accident_is_single_party
    return accident_is_single_party(values)


def insurance_is_absent_safe(status) -> bool:
    from khafar_choice_rules import insurance_is_absent
    return insurance_is_absent(status)


def _min_inspection_legal(values: dict) -> str:
    values = apply_conditional_form_values("min_inspection", values)
    absent = driver_is_absent(values)
    party_bit = (
        f"وحالة القائد ({_sel(values, 'driver_status')}) وبيانات القائد ({absent_driver_fill(values)})"
        if absent
        else f"العائدة لـ ({_val(values, 'party_name')} - هوية: {_val(values, 'party_id')})، وحالة رخصة القيادة ({_sel(values, 'driver_license_status')})"
    )
    return (
        f"إنه في الزمان والمكان المثبتين آلياً بترويسة هذا المحضر، واستناداً للمسوغ النظامي ({_sel(values, 'legal_reason')}) في المعاملة رقم ({_val(values, 'incident_no')})، "
        f"جرى بمعرفتنا تفتيش المركبة ({_val(values, 'plate_no')}) {party_bit}، وحالة اللوحات ({_sel(values, 'vehicle_plate_status')}) ورقم اللوحة ({_val(values, 'plate_no')})، وحالتها الخارجية: ({_val(values, 'body_state')})، "
        f"وأسفر الجرد الفعلي لمحتوياتها عن وجود: ({_val(values, 'inventory_list')})، وقد جرى اتخاذ الإجراء التالي حيالها: ({_sel(values, 'items_action')}). "
        + (f" ومباشر الواقعة الميدانية: ({_val(values, 'scene_officer')}). " if str(values.get('scene_officer') or '').strip() else "")
        + "حُرر هذا المحضر الرسمي إثباتاً للحالة وصوناً للأمانات ومنعاً لأي ادعاء لاحق."
    )


def _min_seizure_legal(values: dict) -> str:
    values = apply_conditional_form_values("min_seizure", values)
    absent = driver_is_absent(values)
    plate_status = display_choice(values.get("vehicle_plate_status"))
    plate_no = str(values.get("plate_no") or "").strip() or (NO_PLATE_VALUE if plates_are_absent(plate_status) else "")
    if absent:
        seize_bit = (
            f"ضبط المركبة ({_rtl_isolate(plate_no, as_html=True) if plate_no else '....................'}) وسحبها دون قائد متواجد وقت الضبط، "
            f"وحالة القائد ({_sel(values, 'driver_status')}) وبيانات القائد ({absent_driver_fill(values)})، "
            f"وحالة اللوحات ({_sel(values, 'vehicle_plate_status')})"
        )
    else:
        seize_bit = (
            f"ضبط المركبة ({_rtl_isolate(plate_no, as_html=True) if plate_no else '....................'}) وقائدها ({_val(values, 'party_name')} - هوية: {_val(values, 'party_id')})، "
            f"وحالة رخصة القيادة ({_sel(values, 'driver_license_status')})، وحالة اللوحات ({_sel(values, 'vehicle_plate_status')})"
        )
    return (
        f"بناءً على الصلاحيات النظامية المخولة لرجال المرور بموجب نظام المرور ولائحته التنفيذية، جرى في الزمان والمكان الموضحين بترويسة المحضر رقم ({_val(values, 'incident_no')}) "
        f"{seize_bit}، وأسباب الضبط والحجز النظامي: ({_sel(values, 'seize_reason')}). "
        f"وبمعاينة المركبة قبل الرفع تبين ({_val(values, 'pre_tow_state')})، وسُلمت ميدانياً إلى ({_val(values, 'tow_truck')}) لإيداعها في ({_val(values, 'impound_loc')}) لاستكمال المقتضى النظامي."
        + (f" ومباشر الواقعة الميدانية: ({_val(values, 'scene_officer')})." if str(values.get('scene_officer') or '').strip() else "")
    )


def _hit_run_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_hit_run", values)
    return _hit_run_mod.hit_run_legal_text(values)


def _statement_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_statement", values)
    role = str((values or {}).get("speaker_role") or "")
    name = _val(values, "party_name")
    nid = _val(values, "party_id")
    statement = _val(values, "statement_text")
    plate = str((values or {}).get("plate_no") or "").strip()
    lane = str((values or {}).get("lane_speed") or "").strip()
    non_driver = speaker_is_non_driver(role) or party_has_no_vehicle(role)
    if non_driver:
        plate_ok = plate and "لا ينطبق" not in plate
        plate_clause = f"، وبخصوص المركبة/العين ({_rtl_isolate(plate, as_html=True)})" if plate_ok else ""
        lane_clause = f"، وموضعي/ملاحظتي مرتبطة بـ ({_rtl_isolate(lane, as_html=True)})" if lane else ""
        return (
            f"أقر أنا ({name})، حامل الهوية رقم ({nid})، بصفتي ({_val(values, 'speaker_role')})"
            f"{plate_clause}{lane_clause}، "
            f"بأن إفادتي الفورية بالموقع تتلخص في الآتي: \"{statement}\". "
            f"وقد أدليت بهذه الأقوال طواعية وبكامل أهليتي فور مباشرة الحادث ودون إكراه لاعتمادها ضمن محاضر الاستدلال المروري."
        )
    lane_txt = _rtl_isolate(lane, as_html=True) if lane else "...................."
    insurance_bit = f"وحالة التأمين ({_sel(values, 'insurance_status')})"
    if not insurance_is_absent_safe(values.get("insurance_status")):
        company = str(values.get("insurance_company") or "").strip()
        policy = str(values.get("insurance_policy") or "").strip()
        if company or policy:
            insurance_bit += f" وشركة التأمين ({company or '....................'}) ورقم الوثيقة ({policy or '....................'})"
    return (
        f"أقر أنا ({name})، حامل الهوية رقم ({nid})، بصفتي ({_val(values, 'speaker_role')}) للمركبة ({_val(values, 'plate_no')})، "
        f"وحالة رخصة القيادة ({_sel(values, 'driver_license_status')}) وحالة اللوحات ({_sel(values, 'vehicle_plate_status')}) ورقم اللوحة ({_val(values, 'plate_no')})، "
        f"{insurance_bit}، "
        f"بأنني كنت أسير في ({lane_txt})، وتتلخص إفادتي الفورية بالموقع في الآتي: "
        f"\"{statement}\". وقد أدليت بهذه الأقوال طواعية وبكامل أهليتي فور مباشرة الحادث ودون إكراه لاعتمادها ضمن محاضر الاستدلال المروري."
    )


def _handover_legal(values: dict) -> str:
    values = apply_conditional_form_values("decl_handover", values)
    plate_phrase = (
        f"حالة اللوحات ({_sel(values, 'vehicle_plate_status')}) ورقم اللوحة ({_val(values, 'plate_no')})"
    )
    closing = (
        " وبكامل مقتنياتها الشخصية دون نقص، "
        "وبموجبه أخلي مسؤولية قسم مرور العارضة والفرقة المباشرة من سحب المركبة أو حجزها، "
        "وأتعهد بعدم قيادتها في حال وجود أي خلل يؤثر على السلامة العامة."
    )
    if _is_agent_role(values.get("receiver_role")):
        return (
            f"أقر أنا الموقع أدناه ({_val(values, 'agent_name')})، هوية رقم ({_val(values, 'agent_id')})، "
            f"جوال رقم ({_val(values, 'party_phone')})، "
            f"بصفتي وكيلاً شرعياً عن مالك المركبة ({_val(values, 'principal_name')} - هوية رقم: {_val(values, 'principal_id')}) "
            f"بموجب الوكالة الشرعية السارية رقم ({_val(values, 'wakala_no')}) وتاريخ ({_val(values, 'wakala_date')})، "
            f"بأنني استلمت المركبة ({_val(values, 'vehicle_desc')}) و{plate_phrase} "
            f"في موقع الحادث بحالتها الراهنة ({_sel(values, 'vehicle_state')})"
            + closing
        )
    if _is_kin_receiver_role(values.get("receiver_role")):
        return (
            f"أقر أنا الموقع والمبصم أدناه ({_val(values, 'party_name')})، حامل الهوية رقم ({_val(values, 'party_id')})، "
            f"جوال رقم ({_val(values, 'party_phone')})، "
            f"بصفتي ({_sel(values, 'kin_relation')}) لقائد/مالك المركبة ({_val(values, 'owner_absent_name')} — {_val(values, 'handover_reason')})، "
            f"بأنني استلمت المركبة ({_val(values, 'vehicle_desc')}) و{plate_phrase} "
            f"في موقع الحادث بحالتها الراهنة ({_sel(values, 'vehicle_state')}) وبكامل مقتنياتها الشخصية دون نقص؛ "
            f"وذلك لحفظها وصيانتها لتعذر حضور صاحبها، وأتحمل كامل المسؤولية الشرعية والنظامية تجاه مالكها أو ورثته أو أي مطالبات لاحقة، "
            f"مع التزامي بعدم التصرف بها أو قيادتها في حال وجود خلل يؤثر على السلامة العامة، "
            f"وبموجبه أخلي مسؤولية قسم مرور العارضة والفرقة المباشرة من سحب المركبة أو حجزها."
        )
    return (
        f"أقر أنا الموقع والمبصم أدناه ({_val(values, 'party_name')})، حامل الهوية رقم ({_val(values, 'party_id')})، "
        f"بصفتي ({_sel(values, 'receiver_role')})، بأنني استلمت المركبة ({_val(values, 'vehicle_desc')}) و{plate_phrase} "
        f"في موقع الحادث مباشرةً بحالتها الراهنة ({_sel(values, 'vehicle_state')})"
        + closing
    )


def _include_field_on_a4(field: dict, fields_map: dict) -> bool:
    if field.get("a4_hidden"):
        return False
    if _field_rule_matches(field.get("hide_if") or {}, fields_map):
        return False
    rule = field.get("visible_if") or {}
    if not rule:
        return True
    if not _field_rule_matches(rule, fields_map):
        return False
    return field.get("key") in fields_map


def _minutes_form_from_template(src: dict) -> dict:
    """يحوّل قالب abu_arish_impound إلى نموذج محضر بنفس محرك الحقول والخطاب."""
    fields = []
    for raw in src["fields"]:
        item = {
            "key": raw["key"],
            "label": raw["label"],
            "type": raw.get("type") or "text",
            "sample": raw.get("default", raw.get("sample", "")),
        }
        if raw.get("options"):
            item["options"] = list(raw["options"])
        for extra_key in ("require_choice", "visible_if", "hide_if", "ui_hide_if", "placeholder"):
            if extra_key in raw:
                item[extra_key] = raw[extra_key]
        fields.append(item)
    statement = src["statement_template"]
    field_keys = [item["key"] for item in fields]

    def legal_fn(values, template=statement, keys=tuple(field_keys)):
        values = apply_conditional_form_values(str(src.get("id") or ""), values, {"fields": fields})
        mapped = {}
        for key in keys:
            mapped[key] = _val(values, key)
        plate_status = display_choice(values.get("vehicle_plate_status"))
        plate_no = display_choice(values.get("vehicle_plate_type"))
        mapped["vehicle_plate_type"] = (
            f"حالة اللوحة ({plate_status or '....................'}) ورقم اللوحة ({plate_no or '....................'})"
        )
        return template.format_map(mapped)

    return {
        "title": src["title"],
        "official_title": src["official_title"],
        "icon": src.get("icon") or "🅿️",
        "subtitle": src["subtitle"],
        "category": "محضر",
        "allow_absence": True,
        "require_image": False,
        "is_official_letter": True,
        "recipient_role_title": src["recipient_role_title"],
        "fields": fields,
        "legal_fn": legal_fn,
    }


_ABSENT_DRIVER_UI_HIDE = {
    "any": [
        {"key": "driver_status", "contains_any": [
            "ضبط المركبة دون قائد",
            "هروب القائد قبل الضبط",
            "هروب القائد من موقع الضبط",
            "مركبة متوقفة دون سائق",
            "طرف هارب أو مجهول",
        ]},
        {"key": "legal_reason", "contains_any": ["متروكة", "وفاة قائد"]},
        {"key": "seize_reason", "contains_any": [
            "السائق هارب من موقع الضبط",
            "السائق غير متواجد وقت الضبط",
        ]},
    ]
}
_NO_VEHICLE_PARTY_TOKENS = [
    "مشاة",
    "صاحب منزل متضرر",
    "صاحب محل تجاري متضرر",
    "صاحب ممتلكات ثابتة متضررة",
    "ممثل جهة حكومية متضررة",
]
_PEDESTRIAN_OR_NON_DRIVER_HIDE = {
    "any": [
        {"key": "speaker_role", "contains_any": ["مشاة", "عابر", "شاهد", "راكب", "مرافق", "مالك مركبة متوقفة", "عين متضررة", "صاحب منزل متضرر", "صاحب محل تجاري متضرر", "صاحب ممتلكات ثابتة متضررة", "ممثل جهة حكومية متضررة"]},
        {"key": "accident_kind", "contains_any": ["مشاة"]},
        {"key": "party_role", "contains_any": _NO_VEHICLE_PARTY_TOKENS},
    ]
}
_FAULT_NO_VEHICLE_HIDE = {
    "any": [
        {"key": "accident_kind", "contains_any": ["مشاة"]},
        {"key": "party_role", "contains_any": _NO_VEHICLE_PARTY_TOKENS},
    ]
}
_SINGLE_PARTY_HIDE = {
    "any": [
        {"key": "accident_kind", "contains_any": ["طرف واحد", "مشاة"]},
        {"key": "fault_cause", "contains_any": ["لا يوجد طرف آخر", "حادث مفرد"]},
    ]
}
_NO_INSURANCE_HIDE = {
    "any": [
        {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
        {"key": "bail_insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
    ]
}
_DAMAGE_ONLY_HIDE = {"key": "accident_result", "contains_any": ["تلفيات مادية فقط"]}

TRAFFIC_FORMS = {
    # ==================== أولاً: قائمة الإقرارات الميدانية ====================
    "decl_handover": {
        "title": "إقرار تسليم مركبة في الموقع",
        "icon": "🚗",
        "subtitle": "توثيق تسليم المركبة لمالكها أو المفوض بالموقع وإخلاء مسؤولية الفرقة من السحب",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "receiver_role", "label": "صفة المستلم", "type": "select", "options": [
                "مالك المركبة بموجب رخصة السير",
                "مفوض رسمي بقيادة المركبة",
                "وكيل شرعي بموجب وكالة سارية",
                "مندوب جهة حكومية بموجب تفويض رسمي",
                "مندوب شركة بموجب تفويض رسمي",
                "مندوب مكتب تأجير بموجب تفويض رسمي",
                "قريب المالك لحفظ المركبة بسبب إصابة",
                "قريب المالك لحفظ المركبة بسبب وفاة",
                OTHER_OPTION,
            ], "sample": "مالك المركبة بموجب رخصة السير"},
            {"key": "party_name", "label": "اسم المستلم الرباعي", "type": "text", "sample": "عبدالرحمن بن محمد بن علي السبيعي",
             "hide_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]}},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1087654321",
             "hide_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]}},
            {"key": "agent_name", "label": "اسم الوكيل الشرعي (المستلم)", "type": "text", "sample": "عبدالرحمن بن محمد بن علي السبيعي", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_label": "الوكيل الشرعي (المستلم)",
             "a4_compose": {"keys": ["agent_id"], "fmt": "{value} — هوية: {agent_id}"}},
            {"key": "agent_id", "label": "رقم هوية الوكيل", "type": "text", "sample": "1087654321", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_hidden": True},
            {"key": "principal_name", "label": "اسم الموكّل (مالك المركبة الأصلي)", "type": "text", "sample": "محمد بن علي بن سعد السبيعي", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_label": "الموكّل (مالك المركبة)",
             "a4_compose": {"keys": ["principal_id"], "fmt": "{value} — هوية: {principal_id}"}},
            {"key": "principal_id", "label": "رقم هوية / إقامة الموكّل", "type": "text", "sample": "1023456789", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_hidden": True},
            {"key": "wakala_no", "label": "رقم الوكالة الشرعية / الإلكترونية", "type": "text", "sample": "461829405", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_label": "الوكالة الشرعية",
             "a4_compose": {"keys": ["wakala_date"], "fmt": "رقم {value} بتاريخ {wakala_date}"}},
            {"key": "wakala_date", "label": "تاريخ إصدار الوكالة", "type": "text", "sample": "1448/04/15 هـ", "prefill_sample": True,
             "visible_if": {"key": "receiver_role", "contains_any": ["وكيل", "وكالة"]},
             "a4_hidden": True},
            {"key": "kin_relation", "label": "صلة القرابة بالمالك", "type": "select", "options": [
                "أخ", "أب", "ابن", "عم", "خال", "ابن عم", OTHER_OPTION,
            ], "sample": "أخ",
             "visible_if": {"key": "receiver_role", "contains_any": ["قريب المالك"]}},
            {"key": "kin_relation_other", "label": "حدد صلة القرابة يدوياً", "type": "text", "sample": "",
             "visible_if": {"all": [
                 {"key": "receiver_role", "contains_any": ["قريب المالك"]},
                 {"key": "kin_relation", "contains_any": ["أخرى"]},
             ]},
             "a4_hidden": True},
            {"key": "handover_reason", "label": "سبب تعذر حضور المالك", "type": "select", "options": [
                "منوم إثر الحادث",
                "مصاب إثر الحادث",
                "متوفى إثر الحادث (رحمه الله)",
                "ظرف صحي طارئ يمنع حضوره",
            ], "sample": "مصاب إثر الحادث",
             "visible_if": {"key": "receiver_role", "contains_any": ["قريب المالك"]}},
            {"key": "owner_absent_name", "label": "اسم المالك / السائق (المصاب أو المتوفى)", "type": "text",
             "sample": "محمد بن علي بن سعد السبيعي",
             "visible_if": {"key": "receiver_role", "contains_any": ["قريب المالك"]}},
            {"key": "receiver_role_other", "label": "اكتب صفة المستلم يدوياً", "type": "text", "sample": "",
             "visible_if": {"key": "receiver_role", "contains_any": ["أخرى"]},
             "a4_hidden": True},
            {"key": "party_phone", "label": "رقم الجوال", "type": "text", "sample": "0551234567"},
            {"key": "vehicle_desc", "label": "نوع المركبة وموديلها ولونها", "type": "text", "sample": "تويوتا كامري 2024 - أبيض"},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True},
            {"key": "plate_no", "label": "رقم اللوحة", "type": "text", "sample": "ح ط ر 4512"},
            {"key": "vehicle_state", "label": "حالة المركبة عند التسليم بالموقع", "type": "select", "options": [
                "أضرار سطحية لا تمنع السير الآمن",
                "صالحة للسير دون عوائق ميكانيكية ظاهرة",
                "سليمة ظاهرياً ولا يوجد ما يوجب حجزها",
                "غير صالحة للسير وتُنقل بسطحة خاصة بمعرفة المستلم",
                OTHER_OPTION,
            ], "sample": "أضرار سطحية لا تمنع السير الآمن"},
            {"key": "vehicle_state_other", "label": "اكتب حالة المركبة يدوياً", "type": "text", "sample": "",
             "visible_if": {"key": "vehicle_state", "contains_any": ["أخرى"]},
             "a4_hidden": True},
        ],
        "legal_fn": _handover_legal,
    },

    "decl_fault": {
        "title": "إقرار بنسبة خطأ في حادث مروري",
        "icon": "⚖️",
        "subtitle": "موافقة الطرف المقر على نسبة المسؤولية المرورية المقررة ميدانياً وفق نظام المرور",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "accident_kind", "label": "نوع الحادث والأطراف", "type": "select",
             "options": ACCIDENT_KIND_OPTIONS, "sample": "حادث بين طرفين أو أكثر", "require_choice": True},
            {"key": "party_role", "label": "صفة الطرف المقر", "type": "select",
             "options": [
                 SELECT_PLACEHOLDER,
                 "قائد المركبة المقر",
                 "طرف من المشاة",
                 "صاحب منزل متضرر",
                 "صاحب محل تجاري متضرر",
                 "صاحب ممتلكات ثابتة متضررة",
                 "ممثل جهة حكومية متضررة",
             ], "sample": "قائد المركبة المقر", "require_choice": True},
            {"key": "accident_result", "label": "نتيجة الحادث", "type": "select",
             "options": ACCIDENT_RESULT_OPTIONS, "sample": "تلفيات مادية فقط", "require_choice": True},
            {"key": "party_name", "label": "اسم الطرف المقر الرباعي", "type": "text", "sample": "خالد بن سعيد بن أحمد الزهراني"},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1065432189"},
            {"key": "party_phone", "label": "رقم الجوال", "type": "text", "sample": "0509876543"},
            {"key": "plate_no", "label": "مركبة الطرف المقر ورقم اللوحة", "type": "text", "sample": "هيونداي سوناتا - ب د ع 8821",
             "ui_hide_if": _FAULT_NO_VEHICLE_HIDE},
            {"key": "driver_license_status", "label": "حالة رخصة قيادة المقر", "type": "select",
             "options": ACCIDENT_LICENSE_STATUS, "sample": "يحمل رخصة قيادة سارية المفعول", "require_choice": True,
             "ui_hide_if": _FAULT_NO_VEHICLE_HIDE},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True,
             "ui_hide_if": _FAULT_NO_VEHICLE_HIDE},
            {"key": "insurance_status", "label": "حالة التأمين", "type": "select",
             "options": ACCIDENT_INSURANCE_STATUS, "sample": "يوجد تأمين ساري المفعول", "require_choice": True,
             "ui_hide_if": _FAULT_NO_VEHICLE_HIDE},
            {"key": "insurance_company", "label": "اسم شركة التأمين", "type": "text", "sample": "",
             "ui_hide_if": {"any": [
                 _FAULT_NO_VEHICLE_HIDE,
                 {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
             ]}},
            {"key": "insurance_policy", "label": "رقم وثيقة التأمين", "type": "text", "sample": "",
             "ui_hide_if": {"any": [
                 _FAULT_NO_VEHICLE_HIDE,
                 {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
             ]}},
            {"key": "other_party", "label": "بيانات الطرف الآخر ومركبته", "type": "text", "sample": "ماجد بن حسن العتيبي - نيسان باترول (أ ك س 1190)",
             "ui_hide_if": _SINGLE_PARTY_HIDE},
            {"key": "hospital_name", "label": "المستشفى / الجهة الصحية", "type": "text", "sample": "",
             "ui_hide_if": _DAMAGE_ONLY_HIDE},
            {"key": "medical_report", "label": "التقرير الطبي أو رقم الإحالة", "type": "text", "sample": "",
             "ui_hide_if": _DAMAGE_ONLY_HIDE},
            {"key": "injury_detail", "label": "بيان الإصابات أو الوفاة", "type": "textarea", "sample": "",
             "ui_hide_if": _DAMAGE_ONLY_HIDE},
            {"key": "fault_ratio", "label": "نسبة الخطأ المعتمدة على المقر", "type": "select", "options": ["100%", "75%", "50%", "25%", "0%"], "sample": "75%"},
            {"key": "fault_cause", "label": "المخالفة / السبب المباشر للحادث", "type": "select", "options": [
                "الانحراف المفاجئ دون التأكد من خلو المسار",
                "عدم ترك مسافة آمنة بين المركبات",
                "الدخول لطريق رئيسي دون إعطاء الأفضلية",
                "التجاوز الخاطئ في مسار غير مسموح",
                "الرجوع إلى الخلف دون انتباه وحذر",
                "عدم التقيد بإشارات وتنظيمات المرور",
                "السير عكس الاتجاه",
                "قطع الإشارة الحمراء",
                "السرعة الزائدة وعدم السيطرة",
                "الدوران غير النظامي",
                "عدم إعطاء أفضلية المشاة",
                "الوقوف الخاطئ دون تحذير",
                "الانشغال بالجوال",
                "لا يوجد طرف آخر - حادث مفرد",
                OTHER_OPTION,
            ], "sample": "الانحراف المفاجئ دون التأكد من خلو المسار",
             "a4_compose": {"fmt": "{value}", "append_if": "fault_cause_other", "append_fmt": " — {extra}"}},
            _other_field("fault_cause", "اكتب سبب الخطأ يدوياً"),
        ],
        "legal_fn": lambda m: _decl_fault_legal(m),
    },

    "decl_hit_run": {
        "title": "إقرار صدم وهروب",
        "official_title": "إقرار صدم وهروب",
        "icon": "🚨",
        "subtitle": "الاستمارة الرسمية لقسم مرور العارضة مع كروكي تفاعلي لواقعة الصدم والهروب",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "reporter_role", "label": "نوع الطرف المتضرر", "type": "select",
             "options": HIT_RUN_PARTY_ROLES, "sample": "قائد مركبة", "require_choice": True},
            {"key": "party_name", "label": "الاسم الرباعي للمبلّغ", "type": "text", "sample": "سلطان بن فهد بن ناصر الحربي"},
            {"key": "party_id", "label": "رقم الهوية", "type": "text", "sample": "1092233445"},
            {"key": "party_nationality", "label": "الجنسية", "type": "text", "sample": "سعودي"},
            {"key": "party_phone", "label": "رقم الجوال", "type": "text", "sample": "0543322110"},
            {"key": "vehicle_type", "label": "نوع مركبة المبلّغ", "type": "select",
             "options": HIT_RUN_VEHICLE_KINDS, "sample": "سيارة سيدان", "require_choice": True,
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "سور منزل", "محل تجاري", "ملكية عامة"]}},
            {"key": "plate_no", "label": "رقم لوحة مركبة المبلّغ", "type": "text", "sample": "د ص ق 7740",
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "سور منزل", "محل تجاري", "ملكية عامة"]}},
            {"key": "vehicle_color", "label": "لون مركبة المبلّغ", "type": "text", "sample": "أبيض",
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "سور منزل", "محل تجاري", "ملكية عامة"]}},
            {"key": "vehicle_model", "label": "موديل مركبة المبلّغ", "type": "text", "sample": "2022",
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "سور منزل", "محل تجاري", "ملكية عامة"]}},
            {"key": "impact_spot", "label": "مكان الصدمة", "type": "text", "sample": "الرفرف الخلفي الأيسر",
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["سور منزل", "محل تجاري", "ملكية عامة"]}},
            {"key": "property_desc", "label": "وصف العين المتضررة", "type": "textarea",
             "sample": "تضرر سور المنزل الأمامي وتهشم جزء من البلوك عند المدخل.",
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["قائد مركبة", "مشاة"]}},
            {"key": "flee_vehicle_type", "label": "نوع المركبة الهاربة", "type": "select",
             "options": HIT_RUN_VEHICLE_KINDS, "sample": "مركبة بيك أب", "require_choice": True},
            {"key": "flee_plate_no", "label": "رقم اللوحة المرصود للمركبة الهاربة", "type": "text", "sample": "ح ط ك 3412"},
            {"key": "flee_color", "label": "لون المركبة الهاربة", "type": "text", "sample": "أبيض"},
            {"key": "flee_model", "label": "موديل المركبة الهاربة", "type": "text", "sample": "2019"},
            {"key": "incident_time", "label": "ساعة الحادث", "type": "text", "sample": "21:40"},
            {"key": "incident_date", "label": "تاريخ الحادث", "type": "text", "sample": "1448/07/10"},
            {"key": "incident_loc", "label": "موقع الحادث", "type": "text", "sample": "طريق الملك فهد جنوب العارضة"},
            {"key": "accident_kind", "label": "نوع الحادث", "type": "select",
             "options": HIT_RUN_ACCIDENT_KINDS, "sample": "صدم مركبة متحركة", "require_choice": True},
            {"key": "flee_dir", "label": "اتجاه الهروب", "type": "select",
             "options": HIT_RUN_FLEE_DIRS, "sample": "شمالاً", "require_choice": True},
            {"key": "witness_1", "label": "الشاهد الأول", "type": "text", "sample": "ماجد بن سالم القحطاني"},
            {"key": "witness_2", "label": "الشاهد الثاني", "type": "text", "sample": ""},
            {"key": "patrol_attended", "label": "حضور الدورية للموقع", "type": "select",
             "options": HIT_RUN_PATROL_OPTIONS, "sample": "نعم", "require_choice": True},
            {"key": "kroky_method", "label": "طريقة الكروكي", "type": "select",
             "options": HIT_RUN_KROKY_METHODS, "sample": "رسم كروكي تفاعلي ذكي", "require_choice": True},
            {"key": "incident_narrative", "label": "شرح مفصل عن كيفية وقوع الحادث", "type": "textarea",
             "sample": "أثناء سيري النظامي فوجئت بمركبة تصدم مركبتي ثم تغادر الموقع دون توقف."},
        ],
        "legal_fn": lambda m: _hit_run_legal(m),
    },

    "decl_statement": {
        "title": "نموذج أقوال سريعة في موقع الحادث",
        "icon": "🗣️",
        "subtitle": "تدوين الإفادة الأولية الفورية للأطراف أو الشهود لحظة مباشرة الحادث في الميدان",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "speaker_role", "label": "صفة المدلي بالأقوال", "type": "select", "options": [
                "طرف أول (قائد مركبة)",
                "طرف ثاني (قائد مركبة)",
                "طرف ثالث",
                "راكب",
                "مرافق",
                "عابر طريق من المشاة",
                "مالك مركبة متوقفة",
                "مالك عين متضررة",
                "صاحب منزل متضرر",
                "صاحب محل تجاري متضرر",
                "صاحب ممتلكات ثابتة متضررة",
                "ممثل جهة حكومية متضررة",
                "شاهد عيان حاضر بالموقع",
            ], "sample": "طرف أول (قائد مركبة)"},
            {"key": "party_name", "label": "الاسم الرباعي للمدلي بالأقوال", "type": "text", "sample": "ياسر بن إبراهيم بن حمد الشهري"},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1078899001"},
            {"key": "party_phone", "label": "رقم الجوال", "type": "text", "sample": "0567788990"},
            {"key": "plate_no", "label": "المركبة ورقم اللوحة (إن وجدت)", "type": "text", "sample": "كيا K5 رصاصي - ع م ن 2039",
             "ui_hide_if": _PEDESTRIAN_OR_NON_DRIVER_HIDE},
            {"key": "driver_license_status", "label": "حالة رخصة القيادة", "type": "select",
             "options": ACCIDENT_LICENSE_STATUS, "sample": "يحمل رخصة قيادة سارية المفعول", "require_choice": True,
             "ui_hide_if": _PEDESTRIAN_OR_NON_DRIVER_HIDE},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True,
             "ui_hide_if": _PEDESTRIAN_OR_NON_DRIVER_HIDE},
            {"key": "insurance_status", "label": "حالة التأمين", "type": "select",
             "options": ACCIDENT_INSURANCE_STATUS, "sample": "يوجد تأمين ساري المفعول", "require_choice": True,
             "ui_hide_if": _PEDESTRIAN_OR_NON_DRIVER_HIDE},
            {"key": "insurance_company", "label": "اسم شركة التأمين", "type": "text", "sample": "",
             "ui_hide_if": {"any": [
                 _PEDESTRIAN_OR_NON_DRIVER_HIDE,
                 {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
             ]}},
            {"key": "insurance_policy", "label": "رقم وثيقة التأمين", "type": "text", "sample": "",
             "ui_hide_if": {"any": [
                 _PEDESTRIAN_OR_NON_DRIVER_HIDE,
                 {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
             ]}},
            {"key": "lane_speed", "label": "المسار والاتجاه والسرعة التقديرية قبل الحادث (اختياري للشاهد)", "type": "text", "sample": "المسار الأيمن متجهاً شرقاً بسرعة تقارب 70 كم/س"},
            {"key": "statement_text", "label": "نص الإفادة الميدانية الفورية", "type": "textarea", "sample": "أثناء سيري النظامي في مساري فوجئت بدخول المركبة الأخرى من الفتحة الجانبية دون توقف أو إعطاء أفضلية، وحاولت التهدئة وتلافيها إلا أن ضيق المسافة أدى لوقوع الاصطدام."},
        ],
        "legal_fn": lambda m: _statement_legal(m),
    },

    "decl_settlement": {
        "title": "إقرار صلح وتنازل بين أطراف الحادث",
        "icon": "🤝",
        "subtitle": "صلح ميداني متعدد الأطراف وإسقاط الحق الخاص أمام قسم مرور العارضة",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": _settlement_fields(),
        "legal_fn": _settlement_legal,
    },

    "decl_flee_waiver": {
        "title": "إقرار تنازل في واقعة صدم وهروب",
        "icon": "🔄",
        "subtitle": "تنازل المبلّغ عن الحق الخاص دون الإخلال بإجراءات الحق العام في الهروب",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "incident_loc", "label": "موقع الواقعة", "type": "text", "sample": "الطريق العام جنوب العارضة باتجاه أحد المسارحة", "a4_keep_pair": True},
            {"key": "waiver_status", "label": "حالة التنازل في البلاغ", "type": "select", "options": [
                "تنازل عن الحق الخاص بعد حضور الطرف المتسبب والتصالح معه",
                "تنازل المُبلّغ وطلب حفظ وإقفال بلاغ الصدم والهروب",
            ], "sample": "تنازل عن الحق الخاص بعد حضور الطرف المتسبب والتصالح معه"},
            {"key": "reporter_role", "label": "صفة المبلّغ المتضرر", "type": "select", "options": [
                SELECT_PLACEHOLDER,
                "مالك المركبة المتضررة",
                "قائد المركبة المتضررة",
                "طرف من المشاة",
                "صاحب منزل متضرر",
                "صاحب محل تجاري متضرر",
                "صاحب ممتلكات ثابتة متضررة",
            ], "sample": "مالك المركبة المتضررة", "require_choice": True, "a4_keep_pair": True},
            {"key": "party_name", "label": "الاسم الرباعي للمُبلّغ المتضرر", "type": "text", "sample": "سلطان بن فهد بن ناصر الحربي", "a4_keep_pair": True,
             "a4_label": "المُبلّغ المتنازل",
             "a4_compose": {"keys": ["party_id"], "fmt": "{value} — هوية: {party_id}"}},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1092233445", "a4_hidden": True},
            {"key": "party_phone", "label": "رقم الجوال", "type": "text", "sample": "0543322110", "a4_keep_pair": True},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة المتضررة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True, "a4_keep_pair": True,
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "صاحب منزل متضرر", "صاحب محل تجاري متضرر", "صاحب ممتلكات ثابتة متضررة"]}},
            {"key": "plate_no", "label": "نوع المركبة المتضررة ورقم لوحتها", "type": "text", "sample": "فورد تورس (د ص ق 7740) - صدم بالرفرف الخلفي الأيسر", "a4_keep_pair": True,
             "ui_hide_if": {"key": "reporter_role", "contains_any": ["مشاة", "صاحب منزل متضرر", "صاحب محل تجاري متضرر", "صاحب ممتلكات ثابتة متضررة"]}},
            {"key": "signer_capacity", "label": "صفة المتنازل", "type": "select", "options": [
                "أصالة عن نفسه",
                "وكيل شرعي مخول بالتنازل",
            ], "sample": "أصالة عن نفسه", "a4_keep_pair": True},
            {"key": "wakala_no", "label": "رقم الوكالة الشرعية المخولة بالتنازل", "type": "text", "sample": "461829405", "a4_keep_pair": True,
             "visible_if": {"key": "signer_capacity", "contains_any": ["وكيل"]},
             "a4_label": "الوكالة الشرعية",
             "a4_compose": {"keys": ["wakala_date"], "fmt": "رقم {value} بتاريخ {wakala_date}"}},
            {"key": "wakala_date", "label": "تاريخ الوكالة", "type": "text", "sample": "1448/04/15 هـ", "a4_hidden": True,
             "visible_if": {"key": "signer_capacity", "contains_any": ["وكيل"]}},
            {"key": "agent_present", "label": "اسم وهوية الوكيل الحاضر", "type": "text", "sample": "فهد بن سعيد القحطاني — هوية 1099887766", "a4_keep_pair": True,
             "visible_if": {"key": "signer_capacity", "contains_any": ["وكيل"]}},
            {"key": "cause_name", "label": "الاسم الرباعي للطرف المتسبب", "type": "text", "sample": "ماجد بن حسن العتيبي", "a4_keep_pair": True,
             "visible_if": {"key": "waiver_status", "contains_any": ["حضور"]},
             "a4_label": "الطرف المتسبب",
             "a4_compose": {"keys": ["cause_id"], "fmt": "{value} — هوية: {cause_id}"}},
            {"key": "cause_id", "label": "رقم هوية / إقامة الطرف المتسبب", "type": "text", "sample": "1109876543", "a4_hidden": True,
             "visible_if": {"key": "waiver_status", "contains_any": ["حضور"]}},
            {"key": "cause_phone", "label": "رقم جوال الطرف المتسبب", "type": "text", "sample": "0501122334", "a4_keep_pair": True,
             "visible_if": {"key": "waiver_status", "contains_any": ["حضور"]}},
            {"key": "cause_vehicle", "label": "نوع المركبة المتسببة ورقم لوحتها", "type": "text", "sample": "هايلوكس غمارتين أبيض - ر س ل 5500", "a4_keep_pair": True,
             "visible_if": {"key": "waiver_status", "contains_any": ["حضور"]}},
            {"key": "settlement_detail", "label": "تفاصيل التسوية أو العوض المستلم", "type": "textarea",
             "sample": "تصالح الطرفان على إصلاح التلفيات ودفع مبلغ (800) ريال، وتم التنازل عن الحق الخاص.",
             "visible_if": {"key": "waiver_status", "contains_any": ["حضور"]}},
            {"key": "close_reason", "label": "سبب طلب إقفال البلاغ والتنازل", "type": "textarea",
             "sample": "أضرار سطحية لا يرغب بمتابعتها",
             "visible_if": {"key": "waiver_status", "contains_any": ["إقفال"]}},
        ],
        "legal_fn": _flee_waiver_legal,
    },

    "decl_review_visit": {
        "title": "إقرار وتعهد مراجعة قسم مرور محافظة العارضة",
        "icon": "📝",
        "subtitle": "تبليغ رسمي للمقر بموعد مراجعة القسم والتعهد بالحضور وإحضار الوثائق",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "custom_ui": True,
        "fields": [],
        "legal_fn": lambda m: "",
    },

    "decl_animal_hit": {
        "title": "نموذج وإقرار صدم حيوان",
        "icon": "🐪",
        "subtitle": "توثيق صدم حيوان سائب أو مملوك مع الصلح الميداني أو إثبات الواقعة وإذن الإصلاح",
        "category": "إقرار",
        "allow_absence": False,
        "require_image": False,
        "fields": [
            {"key": "incident_datetime", "label": "تاريخ ووقت الحادث", "type": "text",
             "sample": "2026/11/20 - 19:30", "prefill_now": True, "a4_keep_pair": True},
            {"key": "incident_loc", "label": "موقع الحادث واسم الطريق", "type": "text",
             "sample": "الطريق العام جنوب العارضة باتجاه أحد المسارحة", "prefill_shift_gps": True, "a4_keep_pair": True,
             "placeholder": "اكتب اسم الطريق وموقع الحادث"},
            {"key": "road_condition", "label": "وقت الحادث وحالة الطريق", "type": "select", "options": [
                "ليلي - طريق عام خارج النطاق العمراني",
                "نهاري - طريق عام خارج النطاق العمراني",
                "ليلي - داخل النطاق العمراني",
                "نهاري - داخل النطاق العمراني",
            ], "sample": "ليلي - طريق عام خارج النطاق العمراني", "a4_keep_pair": True},
            {"key": "animal_type", "label": "نوع الحيوان", "type": "select", "options": [
                "جمل",
                "ناقة",
                "حمار",
                "بقرة",
                "ضأن",
                "ماعز",
                "خيل",
                "فرس",
                "كلب",
                "قط",
                "حيوان بري",
                "قردة",
                "أخرى (تحديد يدوي)",
            ], "sample": "جمل", "a4_keep_pair": True,
             "a4_compose": {"fmt": "{value}", "append_if": "animal_type_other", "append_fmt": " — {extra}"}},
            {"key": "animal_type_other", "label": "اكتب نوع الحيوان", "type": "text",
             "sample": "ظبي بري", "placeholder": "اكتب نوع الحيوان بدقة",
             "visible_if": {"key": "animal_type", "contains_any": ["أخرى"]}, "a4_hidden": True},
            {"key": "animal_count", "label": "عدد الحيوانات المصطدمة", "type": "text", "sample": "1",
             "prefill_sample": True, "a4_keep_pair": True},
            {"key": "animal_state", "label": "حالة الحيوان بعد الصدم", "type": "select", "options": [
                "نفوق في الموقع",
                "مصاب في الموقع",
                "هروب الحيوان بعد الصدم",
            ], "sample": "نفوق في الموقع", "a4_keep_pair": True},
            {"key": "tag_status", "label": "حالة الوسم أو الشريحة الإلكترونية", "type": "select", "options": [
                "لا يوجد وسم ولا شريحة (مجهول المالك)",
                "يوجد وسم موضح بالبيان",
                "توجد شريحة إلكترونية موضحة بالبيان",
                "حيوان غير مملوك بطبيعته",
            ], "sample": "لا يوجد وسم ولا شريحة (مجهول المالك)", "a4_keep_pair": True},
            {"key": "legal_mode", "label": "الوضع النظامي للإقرار", "type": "select", "options": [
                "حيوان سائب مجهول المالك — طلب إذن إصلاح وإنهاء إجراء",
                "حضور مالك الحيوان — صلح وتنازل ميداني عن الحق الخاص",
                "حضور مالك الحيوان — إثبات واقعة مع بقاء المطالبة بالحق الخاص",
            ], "sample": "حيوان سائب مجهول المالك — طلب إذن إصلاح وإنهاء إجراء", "a4_keep_pair": True},
            {"key": "party_name", "label": "اسم السائق المقر الرباعي", "type": "text",
             "sample": "فهد بن سعيد بن علي القحطاني", "a4_keep_pair": True,
             "a4_label": "السائق المقر",
             "a4_compose": {"keys": ["party_id"], "fmt": "{value} — هوية: {party_id}"}},
            {"key": "party_id", "label": "رقم الهوية / الإقامة للسائق", "type": "text",
             "sample": "1099887766", "a4_hidden": True},
            {"key": "party_phone", "label": "رقم جوال السائق", "type": "text",
             "sample": "0551122334", "a4_keep_pair": True},
            {"key": "party_nationality", "label": "جنسية السائق", "type": "text",
             "sample": "سعودي", "prefill_sample": True, "a4_keep_pair": True},
            {"key": "vehicle_desc", "label": "نوع المركبة وطرازها ولونها", "type": "text",
             "sample": "تويوتا لاندكروزر 2022 - أبيض", "a4_keep_pair": True},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True, "a4_keep_pair": True},
            {"key": "plate_no", "label": "رقم اللوحة", "type": "text",
             "sample": "أ ب ج 1234", "a4_keep_pair": True},
            {"key": "vehicle_damage", "label": "الأضرار الظاهرة بالمركبة", "type": "textarea",
             "sample": "كسر بالصدام الأمامي وتشوه بغطاء المحرك دون تسرب سوائل ظاهر"},
            {"key": "health_status", "label": "الحالة الصحية للسائق والركاب", "type": "text",
             "sample": "سليم ولله الحمد ولا توجد إصابات", "prefill_sample": True, "a4_keep_pair": True},
            {"key": "owner_name", "label": "اسم مالك الحيوان الرباعي", "type": "text",
             "sample": "سعيد بن محمد بن أحمد المالكي",
             "visible_if": {"key": "legal_mode", "contains_any": ["حضور مالك"]},
             "a4_keep_pair": True, "a4_label": "مالك الحيوان",
             "a4_compose": {"keys": ["owner_id"], "fmt": "{value} — هوية: {owner_id}"}},
            {"key": "owner_id", "label": "رقم هوية / إقامة مالك الحيوان", "type": "text",
             "sample": "1044556677",
             "visible_if": {"key": "legal_mode", "contains_any": ["حضور مالك"]}, "a4_hidden": True},
            {"key": "owner_phone", "label": "رقم جوال مالك الحيوان", "type": "text",
             "sample": "0509988776",
             "visible_if": {"key": "legal_mode", "contains_any": ["حضور مالك"]}, "a4_keep_pair": True},
            {"key": "tag_detail", "label": "وصف الوسم / الشريحة الإلكترونية", "type": "text",
             "sample": "وسم أذن أيمن برقم عارضة-4821",
             "visible_if": {"key": "legal_mode", "contains_any": ["حضور مالك"]}, "a4_keep_pair": True},
            {"key": "settlement_detail", "label": "تفاصيل الصلح أو المطالبة بالحق الخاص", "type": "textarea",
             "sample": "تصالح الطرفان على تحمل كل طرف تلفياته دون مطالبة مالية إضافية.",
             "visible_if": {"key": "legal_mode", "contains_any": ["حضور مالك"]}},
        ],
        "legal_fn": _animal_hit_legal,
    },

    # ==================== ثانياً: قائمة المحاضر الرسمية (5 محاضر نظامية) ====================
    "min_inspection": {
        "title": "محضر تفتيش مركبة وجرد مقتنيات",
        "icon": "🔍",
        "subtitle": "توثيق حالة المركبة وجرد الأمانات الشخصية قبل الرفع للحجز أو عند نقل السائق للمستشفى",
        "category": "محضر",
        "allow_absence": True,
        "require_image": False,
        "fields": [
            {"key": "incident_no", "label": "رقم الحادث / المعاملة", "type": "text", "sample": "460984120"},
            {"key": "driver_status", "label": "حالة القائد / الطرف وقت الإجراء", "type": "select",
             "options": ACCIDENT_DRIVER_STATUS, "sample": "تم ضبطه في الموقع", "require_choice": True},
            {"key": "legal_reason", "label": "المسوغ النظامي للتفتيش والجرد", "type": "select", "options": [
                "نقل قائد المركبة للمستشفى بالهلال الأحمر إثر حادث مروري",
                "جرد وقائي إلزامي قبل سحب المركبة لساحة الحجز",
                "مركبة متروكة في موقع يعيق الحركة المرورية",
                "تفتيش احترازي لوجود شبهة مرورية بالموقع",
                "تفتيش احترازي لوجود شبهة أمنية بالموقع",
                "وفاة قائد المركبة في الحادث",
                OTHER_OPTION,
            ], "sample": "نقل قائد المركبة للمستشفى بالهلال الأحمر إثر حادث مروري",
             "a4_compose": {"fmt": "{value}", "append_if": "legal_reason_other", "append_fmt": " — {extra}"}},
            _other_field("legal_reason", "اكتب المسوغ يدوياً"),
            {"key": "plate_no", "label": "بيانات المركبة ورقم اللوحة", "type": "text", "sample": "جيب لكزس أبيض - ر س ل 5500"},
            {"key": "driver_license_status", "label": "حالة رخصة قيادة القائد", "type": "select",
             "options": ACCIDENT_LICENSE_STATUS, "sample": "يحمل رخصة قيادة سارية المفعول", "require_choice": True,
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True},
            {"key": "party_name", "label": "اسم القائد / المالك (أو الشاهد الحاضر)", "type": "text", "sample": "نايف بن عبدالله القحطاني",
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1054433221",
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "body_state", "label": "حالة الهيكل الخارجي والزجاج", "type": "text", "sample": "تلفيات بالمقدمة وتهشم الزجاج الأمامي وسلامة المقصورة الخلفية"},
            {"key": "inventory_list", "label": "جرد المقتنيات الشخصية والأمانات المرصودة", "type": "textarea", "sample": "محفظة شخصية بداخلها الهوية الوطنية ومبلغ (450) ريال + جوال آيفون أسود + الإطار الاحتياطي وعدة المركبة."},
            {"key": "items_action", "label": "التصرف النظامي بالمقتنيات", "type": "select", "options": [
                "حُفظت المقتنيات الثمينة بصندوق أمانات القسم بموجب سند رسمي",
                "سُلمت المقتنيات الشخصية كاملة للمالك في الموقع",
                "سُلمت المقتنيات الشخصية كاملة لذوي المالك في الموقع",
                "سُلمت لجهة الاختصاص بموجب محضر رسمي",
                "لا توجد مقتنيات ثمينة وبقيت التجهيزات العادية داخل المركبة المقفلة",
                OTHER_OPTION,
            ], "sample": "حُفظت المقتنيات الثمينة بصندوق أمانات القسم بموجب سند رسمي",
             "a4_compose": {"fmt": "{value}", "append_if": "items_action_other", "append_fmt": " — {extra}"}},
            _other_field("items_action", "اكتب التصرف يدوياً"),
            {"key": "scene_officer", "label": "رتبة واسم مباشر الواقعة / الدورية الميدانية (اختياري)", "type": "text",
             "sample": "الرقيب أول / سالم بن أحمد بن يحيى المالكي — دورية ميدانية 14", "placeholder": "يُذكر عند اختلافه عن مستلم الخفر المناوب"},
        ],
        "legal_fn": lambda m: _min_inspection_legal(m),
    },

    "min_seizure": {
        "title": "محضر ضبط وحجز مركبة مخالفة",
        "icon": "🚓",
        "subtitle": "ضبط المركبات المرتكبة لمخالفات موجبة للحجز وتوثيق تسليمها لسطحة الحجز المعتمدة",
        "category": "محضر",
        "allow_absence": True,
        "require_image": False,
        "fields": [
            {"key": "incident_no", "label": "رقم محضر الضبط", "type": "text", "sample": "99012458"},
            {"key": "driver_status", "label": "حالة القائد وقت الضبط", "type": "select",
             "options": ACCIDENT_DRIVER_STATUS, "sample": "تم ضبطه في الموقع", "require_choice": True},
            {"key": "seize_reason", "label": "المخالفات الموجبة للضبط والحجز النظامي", "type": "multiselect",
             "options": ACCIDENT_SEIZE_REASONS + [OTHER_OPTION],
             "sample": ["طمس معالم لوحة المركبة بقصد التمويه"],
             "require_choice": True,
             "a4_compose": {"fmt": "{value}", "append_if": "seize_reason_other", "append_fmt": " — {extra}"}},
            _other_field("seize_reason", "اكتب سبب الضبط يدوياً"),
            {"key": "driver_license_status", "label": "حالة رخصة قيادة القائد", "type": "select",
             "options": ACCIDENT_LICENSE_STATUS, "sample": "يحمل رخصة قيادة سارية المفعول", "require_choice": True,
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "vehicle_plate_status", "label": "حالة لوحات المركبة", "type": "select",
             "options": ACCIDENT_PLATE_STATUS, "sample": "تحمل لوحات رسمية مطابقة", "require_choice": True},
            {"key": "plate_no", "label": "نوع المركبة ورقم اللوحة / الهيكل", "type": "text", "sample": "شيفروليه كابرس أسود - ك هـ ي 9012"},
            {"key": "party_name", "label": "اسم قائد المركبة عند الضبط", "type": "text", "sample": "تركي بن منصور الدوسري",
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1109876543",
             "ui_hide_if": _ABSENT_DRIVER_UI_HIDE},
            {"key": "tow_truck", "label": "بيانات سطحة السحب واسم السائق", "type": "text", "sample": "سطحة الحجز المعتمدة رقم (14) - السائق: رفيق أحمد"},
            {"key": "impound_loc", "label": "ساحة الحجز المودعة بها المركبة", "type": "text", "sample": "ساحة حجز المرور بالعارضة"},
            {"key": "pre_tow_state", "label": "حالة الهيكل الخارجي قبل الرفع على السطحة", "type": "text", "sample": "خدوش سابقة بالصدام الخلفي والزجاج سليم والأبواب مقفلة"},
            {"key": "scene_officer", "label": "رتبة واسم مباشر الواقعة / الدورية الميدانية (اختياري)", "type": "text",
             "sample": "الرقيب أول / سالم بن أحمد بن يحيى المالكي — دورية ميدانية 14", "placeholder": "يُذكر عند اختلافه عن مستلم الخفر المناوب"},
        ],
        "legal_fn": lambda m: _min_seizure_legal(m),
    },

    "min_wrong_viol": {
        "title": "محضر مخالفة مرصودة بالخطأ",
        "icon": "📋",
        "subtitle": "محضر إيضاحي محوكم مرفق بصورة الإشعار للعرض على الهيئة المرورية لإلغاء المخالفة",
        "category": "محضر",
        "allow_absence": True,
        "require_image": True,
        "fields": [
            {"key": "incident_no", "label": "رقم المخالفة المقيدة بالخطأ", "type": "text", "sample": "31009876542"},
            {"key": "viol_datetime", "label": "تاريخ ووقت تسجيل المخالفة", "type": "text", "sample": "1448/05/28 هـ - 09:15 صباحاً"},
            {"key": "plate_no", "label": "رقم اللوحة المسجلة بالخطأ", "type": "text", "sample": "أ ب ج 1234"},
            {"key": "party_name", "label": "اسم المستفيد المتضرر / اللوحة الصحيحة", "type": "text", "sample": "عمر بن صالح المالكي (اللوحة الصحيحة للمخالف: أ ب ح 1234)"},
            {"key": "party_id", "label": "رقم هوية المتضرر أو السجل المرجعي", "type": "text", "sample": "1045678912"},
            {"key": "error_reason", "label": "سبب الخطأ (حوكمة العرض على الهيئة المرورية)", "type": "select", "options": [
                "خطأ مطبعي غير مقصود في أحرف اللوحة أثناء الرصد الميداني",
                "خطأ مطبعي غير مقصود في أرقام اللوحة أثناء الرصد الميداني",
                "تشابه مركبتين في ذات الموقع لحظة تحرير المخالفة",
                "اختيار بند مخالفة غير مطابق للواقعة بالخطأ",
                "اختيار وصف مخالفة غير مطابق للواقعة بالخطأ",
                "تكرار تقني مزدوج لذات المخالفة في وقت واحد بجهاز الرصد",
                OTHER_OPTION,
            ], "sample": "خطأ مطبعي غير مقصود في أحرف اللوحة أثناء الرصد الميداني",
             "a4_compose": {"fmt": "{value}", "append_if": "error_reason_other", "append_fmt": " — {extra}"}},
            _other_field("error_reason", "اكتب سبب الخطأ يدوياً"),
            {"key": "observer_name", "label": "رتبة واسم راصد المخالفة", "type": "text",
             "sample": "العريف سعيد بن محمد العسيري", "prefill_sample": True},
            {"key": "officer_note", "label": "إفادة راصد المخالفة التفصيلية", "type": "textarea", "sample": "أثناء مباشرة تنظيم الحركة المرورية جرى إدخال حرف (ج) بدلاً من (ح) بالخطأ للوحة المركبة المخالفة الفعلية، والمركبة المسجل عليها الإشعار لم تكن بالموقع."},
            {"key": "scene_officer", "label": "رتبة واسم مباشر الواقعة / الدورية الميدانية (اختياري)", "type": "text",
             "sample": "الرقيب أول / سالم بن أحمد بن يحيى المالكي — دورية ميدانية 14", "placeholder": "يُذكر عند اختلافه عن مستلم الخفر المناوب"},
        ],
        "legal_fn": lambda m: (
            f"نرفع هذا المحضر الرسمي بشأن المخالفة المرورية رقم ({_val(m, 'incident_no')}) المقيدة بتاريخ ({_val(m, 'viol_datetime')}) على اللوحة ({_val(m, 'plate_no')})، "
            f"حيث تبين بعد المراجعة والتدقيق وقوع خطأ في الرصد ناتج عن ({_sel(m, 'error_reason')})، والبيانات المرجعية هي ({_val(m, 'party_name')} - {_val(m, 'party_id')}). "
            f"وراصد المخالفة: ({_val(m, 'observer_name')}). وإيضاح الراصد الميداني كالآتي: ({_val(m, 'officer_note')}). "
            f"وعليه حُرر هذا المحضر مرفقاً به صورة المخالفة ومعتمداً للعرض على الهيئة المرورية لإلغاء المخالفة نظاماً."
        ),
    },

    "min_incident": {
        "title": "محضر إثبات واقعة ميدانية",
        "icon": "🛡️",
        "subtitle": "توثيق الوقائع الميدانية العارضة أو تلف الممتلكات العامة أو الامتناع عن إبراز الهوية",
        "category": "محضر",
        "allow_absence": True,
        "require_image": False,
        "fields": [
            {"key": "incident_no", "label": "الرقم المرجعي للواقعة", "type": "text", "sample": "460985007"},
            {"key": "party_status", "label": "حالة الطرف ذي العلاقة", "type": "select", "options": [
                SELECT_PLACEHOLDER,
                "الطرف حاضر ومعلوم الهوية",
                "طرف هارب أو مجهول",
                "لا يوجد طرف بشري",
            ], "sample": "الطرف حاضر ومعلوم الهوية", "require_choice": True},
            {"key": "incident_kind", "label": "تصنيف الواقعة الميدانية", "type": "select", "options": [
                "تلف عمود إنارة جراء حادث",
                "تلف لوحة إرشادية جراء حادث",
                "تلف سياج جراء حادث",
                "امتناع قائد مركبة عن إبراز الهوية",
                "امتناع قائد مركبة عن التجاوب مع الفرقة",
                "وجود عائق مروري خطر على الطريق العام",
                "انسكاب مواد على الطريق العام",
                "خلاف ميداني بين أطراف حادث مروري والسيطرة عليه بالموقع",
                "واقعة ميدانية مرورية عارضة تستوجب التوثيق الرسمي",
                OTHER_OPTION,
            ], "sample": "تلف عمود إنارة جراء حادث",
             "a4_compose": {"fmt": "{value}", "append_if": "incident_kind_other", "append_fmt": " — {extra}"}},
            _other_field("incident_kind", "اكتب تصنيف الواقعة يدوياً"),
            {"key": "party_name", "label": "اسم الطرف ذي العلاقة (إن وجد)", "type": "text", "sample": "فيصل بن راشد الغامدي"},
            {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "sample": "1081122334"},
            {"key": "plate_no", "label": "بيانات المركبة / العين المتضررة بالموقع", "type": "text", "sample": "جمس سييرا (ط ك ل 6610) - عمود إنارة رقم 48"},
            {"key": "facts_detail", "label": "تفاصيل الوقائع المشاهدة عياناً بالموقع", "type": "textarea", "sample": "عند مباشرة الموقع تبين ارتطام المركبة المذكورة بعمود الإنارة رقم (48) بالجزيرة الوسطية مما أدى لميلان العمود وانكشاف الكيبل الأرضي دون إصابات بشرية."},
            {"key": "taken_measure", "label": "الإجراء الفوري المتخذ في الموقع", "type": "textarea", "sample": "تأمين الموقع بالدورية التحذيرية وإشعار طوارئ البلدية والكهرباء لمباشرة العمود واستكمال إجراءات الحادث."},
            {"key": "scene_officer", "label": "رتبة واسم مباشر الواقعة / الدورية الميدانية (اختياري)", "type": "text",
             "sample": "الرقيب أول / سالم بن أحمد بن يحيى المالكي — دورية ميدانية 14", "placeholder": "يُذكر عند اختلافه عن مستلم الخفر المناوب"},
        ],
        "legal_fn": lambda m: (
            f"إنه في الزمان والمكان المثبتين آلياً بترويسة المحضر رقم ({_val(m, 'incident_no')})، وأثناء قيامنا بمهام العمل الميداني باشرنا واقعة ({_sel(m, 'incident_kind')}) "
            f"المرتبطة بـ ({_val(apply_conditional_form_values('min_incident', m), 'party_name')} - هوية: {_val(apply_conditional_form_values('min_incident', m), 'party_id')}) والمركبة / الموقع ({_val(m, 'plate_no')}). "
            f"وقد ثبت لنا بالمعاينة المباشرة الآتي: ({_val(m, 'facts_detail')})، وجرى اتخاذ الإجراء الفوري التالي: ({_val(m, 'taken_measure')}). "
            + (f" ومباشر الواقعة الميدانية: ({_val(m, 'scene_officer')}). " if str(m.get('scene_officer') or '').strip() else "")
            + "وعليه حُرر هذا المحضر الرسمي إثباتاً للواقعة على الطبيعة ورفعه لمستلم الخفر المناوب لاستكمال اللازم نظاماً."
        ),
    },

    "min_patrol_breakdown": {
        "title": "محضر وخطاب تعطل دورية رسمية",
        "icon": "🚓",
        "subtitle": "خطاب رسمي من قائد الدورية إلى مدير قسم مرور العارضة ووحدة التموين لتوثيق عطل الدورية وطلب الصيانة والبديل",
        "category": "محضر",
        "allow_absence": True,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
        "custom_ui": True,
    },

    # ==================== ثالثاً: النماذج الطبية والجنائية (3) ====================
    "med_injury": {
        "title": "نموذج معالجة مصاب",
        "icon": "🚑",
        "subtitle": "إحالة مصاب أو عدة مصابين في حادث مروري للمستشفى وطلب التقرير الطبي وتحديد وضع التحفظ",
        "category": "إحالة طبية",
        "allow_absence": True,
        "require_image": False,
        "fields": _med_injury_fields(),
        "legal_fn": _med_injury_legal,
    },

    "letter_body_release": {
        "title": "خطاب تسليم جثمان",
        "icon": "📜",
        "subtitle": "خطاب رسمي من وحدة الحوادث إلى مدير المستشفى لتسليم الجثمان لمستلمه المعتمد",
        "category": "إحالة طبية",
        "allow_absence": False,
        "require_image": False,
        "custom_ui": True,
        "fields": [],
        "legal_fn": lambda m: "",
    },

    "med_morgue": {
        "title": "نموذج إيداع جثمان",
        "icon": "🏥",
        "subtitle": "إيداع جثمان متوفى أو عدة جثامين بثلاجة الموتى إثر حادث مروري وطلب تقرير الوفاة وعدم التسليم إلا بفسح",
        "category": "إحالة طبية",
        "allow_absence": True,
        "require_image": False,
        "fields": [
            {"key": "incident_no", "label": "رقم الحادث الجسيم وموقعه", "type": "text", "sample": "460986450 - الطريق العام"},
            {"key": "hospital_name", "label": "المستشفى / ثلاجة الموتى المودع بها", "type": "text", "sample": "ثلاجة الموتى بمستشفى العارضة العام"},
            {"key": "deceased_count", "label": "تصنيف حالة الإيداع والعدد", "type": "select", "options": [
                "جثمان واحد (متوفى واحد)",
                "عدة جثامين (أكثر من متوفى في الحادث)"
            ], "sample": "عدة جثامين (أكثر من متوفى في الحادث)"},
            {"key": "party_name", "label": "اسم المتوفى الأول (أو مجهول الهوية مع أوصافه)", "type": "text", "sample": "عبدالله بن حسن بن علي"},
            {"key": "party_id", "label": "رقم الهوية / الإقامة والجنسية والعمر", "type": "text", "sample": "1043322110 - سعودي - 38 عاماً"},
            {"key": "plate_no", "label": "المركبة ورقم اللوحة وصفة المتوفى بالحادث", "type": "text", "sample": "صالون لاندكروزر (ب ح ط 9879) - قائد المركبة"},
            {"key": "transport_death", "label": "جهة إعلان الوفاة ووسيلة نقل الجثمان", "type": "select", "options": [
                "وفاة في موقع الحادث ونُقل الجثمان عبر النقل المجهز (الشرشورة) بعد المعاينة",
                "توفي في قسم الطوارئ بالمستشفى متأثراً بإصاباته البالغة بالحادث",
                "نُقل بواسطة إسعاف الهلال الأحمر وتأكدت الوفاة طبياً عند الوصول",
                OTHER_OPTION,
            ], "sample": "وفاة في موقع الحادث ونُقل الجثمان عبر النقل المجهز (الشرشورة) بعد المعاينة",
             "a4_compose": {"fmt": "{value}", "append_if": "transport_death_other", "append_fmt": " — {extra}"}},
            _other_field("transport_death", "اكتب وسيلة النقل يدوياً"),
            {"key": "forensic_order", "label": "التوجيه النظامي حيال التحفظ والكشف الطبي", "type": "select", "options": [
                "إيداع الجثمان بالثلاجة والتحفظ عليه وعدم تسليمه إلا بخطاب فسح رسمي من قسم مرور العارضة",
                "إجراء الكشف الطبي الظاهري وتزويدنا بتقرير الوفاة الرسمي وأسبابها المباشرة",
                "إبقاء الجثمان رهن الفحص الطبي الشرعي بناءً على توجيه النيابة العامة",
                OTHER_OPTION,
            ], "sample": "إيداع الجثمان بالثلاجة والتحفظ عليه وعدم تسليمه إلا بخطاب فسح رسمي من قسم مرور العارضة",
             "a4_compose": {"fmt": "{value}", "append_if": "forensic_order_other", "append_fmt": " — {extra}"}},
            _other_field("forensic_order", "اكتب التوجيه يدوياً"),
            {"key": "other_deceased", "label": "بيانات الجثامين الإضافية عند تعدد الوفيات (الاسم، الهوية، الصفة)", "type": "textarea",
             "sample": "2- فهد بن حسن بن علي القحطاني | هوية: 1075544332 - سعودي - 41 عاماً | مرافق بالمركبة.",
             "visible_if": {"key": "deceased_count", "contains_any": ["عدة جثامين"]}},
        ],
        "legal_fn": _med_morgue_legal,
    },

    "med_toxicology": {
        "title": "نموذج إحالة وطلب تحليل سموم",
        "icon": "🧪",
        "subtitle": "طلب سحب عينات حيوية وفحص مخبري للسموم والمسكرات والمؤثرات العقلية وتوثيق سلسلة الحيازة",
        "category": "إحالة طبية",
        "allow_absence": True,
        "require_image": False,
        "fields": [
            {"key": "incident_no", "label": "رقم الحادث / المحضر المرجعي", "type": "text", "sample": "460986890",
             "a4_keep_pair": True},
            {"key": "awtar_no", "label": "رقم طلب (أوتار)", "type": "text", "sample": "AWT-2026-88412",
             "placeholder": "أدخل رقم الطلب في منصة أوتار", "normalize_digits": True,
             "a4_label": "رقم (أوتار)", "a4_keep_pair": True},
            {"key": "lab_dest", "label": "الجهة المحال إليها (المستشفى / مركز مراقبة السموم)", "type": "text", "sample": "قسم الطوارئ والمختبر / مركز مراقبة السموم والكيمياء الشرعية"},
            {"key": "party_name", "label": "اسم الشخص المحال للفحص رباعياً", "type": "text", "sample": "ماجد بن سالم بن عوض القحطاني"},
            {"key": "party_id", "label": "رقم الهوية / الإقامة والجنسية", "type": "text", "sample": "1089911223 - سعودي"},
            {"key": "party_role", "label": "صفة الشخص المحال", "type": "select", "options": [
                SELECT_PLACEHOLDER,
                "قائد المركبة",
                "راكب",
                "مشاة",
                "طرف آخر في الواقعة",
            ], "sample": "قائد المركبة", "require_choice": True},
            {"key": "plate_no", "label": "بيانات المركبة", "type": "text", "sample": "هيونداي إلنترا (ط س ع 6120)",
             "visible_if": {"key": "party_role", "contains_any": ["قائد", "سائق"]}},
            {"key": "suspicion_signs", "label": "المسوغ النظامي والقرائن الميدانية لطلب التحليل", "type": "select", "options": [
                "الاشتباه بالقيادة تحت تأثير مسكر لقرائن المعاينة الميدانية",
                "الاشتباه بالقيادة تحت تأثير مخدر لقرائن المعاينة الميدانية",
                "الاشتباه بالقيادة تحت تأثير مؤثر عقلي لقرائن المعاينة الميدانية",
                "حادث مروري جسيم نتج عنه وفاة يستوجب الفحص النظامي الشامل",
                "حادث مروري جسيم نتج عنه إصابة بالغة يستوجب الفحص النظامي الشامل",
                "ظهور علامات غير طبيعية واضطراب في التوازن والنطق",
                "العثور على مواد يشتبه بها",
                "سحب عينة حيوية احترازية لحالة منومة لتحديد المسببات السمية",
                "سحب عينة حيوية احترازية لحالة متوفاة لتحديد المسببات السمية",
                OTHER_OPTION,
            ], "sample": "الاشتباه بالقيادة تحت تأثير مسكر لقرائن المعاينة الميدانية",
             "a4_compose": {"fmt": "{value}", "append_if": "suspicion_signs_other", "append_fmt": " — {extra}"}},
            _other_field("suspicion_signs", "اكتب المسوغ يدوياً"),
            {"key": "sample_type", "label": "نوع العينات والفحص المخبري المطلوب", "type": "select", "options": [
                "سحب عينتي دم وبول للكشف الكمي والنوعي عن الكحول والمخدرات والمؤثرات العقلية",
                "سحب عينة دم وريدية عاجلة لقياس نسبة الكحول والسموم لحالة طوارئ",
                "سحب عينة دم وريدية عاجلة لقياس نسبة الكحول والسموم لحالة منومة",
                "فحص سموم جنائي شامل للعينات الحيوية مع تحريزها بأختام رسمية",
                OTHER_OPTION,
            ], "sample": "سحب عينتي دم وبول للكشف الكمي والنوعي عن الكحول والمخدرات والمؤثرات العقلية",
             "a4_compose": {"fmt": "{value}", "append_if": "sample_type_other", "append_fmt": " — {extra}"}},
            _other_field("sample_type", "اكتب نوع العينات يدوياً"),
            {"key": "escort_info", "label": "بيانات المرافق الأمني وإجراء التسليم والتحريز", "type": "textarea", "sample": "مبعوث برفقة الدورية المرورية المستلمة — يُسحب الفحص تحت الإشراف المباشر مع توثيق سلسلة الحيازة وإعادة المذكور برفقة المرافق الأمني فور الانتهاء."},
        ],
        "legal_fn": _toxicology_legal,
    },
}
import khafar_med_age; khafar_med_age.register_catalog(locals(), globals())
import khafar_bail; khafar_bail.register_catalog(locals(), globals())

# المحضر الخامس داخل قائمة المحاضر الرسمية — البيانات من ABU_ARISH_IMPOUND_TEMPLATE
TRAFFIC_FORMS[ABU_ARISH_IMPOUND_TEMPLATE["id"]] = _minutes_form_from_template(ABU_ARISH_IMPOUND_TEMPLATE)


def _ensure_takmeel_forms_registered() -> None:
    TRAFFIC_FORMS.update(_load_takmeel_module().TAKMEEL_FORMS)


def _normalize_opened_form_id(fid) -> str:
    return str(fid or "").strip()


def _is_sair_form_id(fid) -> bool:
    fid_s = _normalize_opened_form_id(fid)
    return bool(fid_s) and (fid_s == SAIR_FORM_ID or fid_s.startswith("sair_"))


def _form_is_officer_led_archive(fid: str | None = None, form_def: dict | None = None) -> bool:
    """محاضر نظامية وإحالات طبية ووحدة السير: الاعتماد والحفظ بتوقيع رجل المرور دون إلزام ختم الطرف."""
    fid_s = str(fid or "").strip()
    form_def = form_def if isinstance(form_def, dict) else {}
    cat = str(form_def.get("category") or "")
    if not cat and fid_s:
        cat = str((TRAFFIC_FORMS.get(fid_s) or {}).get("category") or "")
        if not form_def:
            form_def = TRAFFIC_FORMS.get(fid_s) or {}
    if cat in ("محضر", "إحالة طبية", "السير"):
        return True
    if bool(form_def.get("is_official_letter")):
        return True
    return _is_sair_form_id(fid_s)


def _is_takmeel_form_id(fid) -> bool:
    fid_s = _normalize_opened_form_id(fid)
    if not fid_s:
        return False
    if fid_s.startswith("tak_"):
        return True
    _ensure_takmeel_forms_registered()
    return str((TRAFFIC_FORMS.get(fid_s) or {}).get("category") or "") == "تكميل"


def _lookup_traffic_form(fid):
    """فحص آمن لقاموس النماذج بعد تسجيل وحدات التكميل."""
    _ensure_takmeel_forms_registered()
    fid_s = _normalize_opened_form_id(fid)
    if not fid_s:
        return None
    form_def = TRAFFIC_FORMS.get(fid_s)
    return form_def if isinstance(form_def, dict) else None


def _redirect_unknown_form_to_catalog(*, gate: str = "") -> None:
    st.session_state.opened_form_id = None
    st.session_state.nav_tab = "النماذج الميدانية"
    if gate in ("الحوادث", "السير"):
        st.session_state.field_forms_gate = gate
    st.session_state["_kh_home_runtime_clean"] = False
    st.session_state["_unknown_form_redirect"] = True
    safe_rerun()

_REQUIRE_CHOICE_KEYS = {
    "driver_license_status",
    "vehicle_plate_status",
    "seize_reason",
    "impound_reason_cat",
    "bail_kind",
    "bail_party_status",
    "bail_license_status",
    "bail_plate_status",
    "bail_insurance_status",
    "driver_status",
    "accident_kind",
    "accident_result",
    "insurance_status",
    "party_role",
}
for _form_id, _form_def in TRAFFIC_FORMS.items():
    _form_def["fields"] = annotate_conditional_fields(_form_id, _form_def.get("fields") or [])
    for _fld in _form_def.get("fields") or []:
        _ftype = str(_fld.get("type") or "")
        _fkey = str(_fld.get("key") or "")
        if _ftype == "multiselect" or _fkey in _REQUIRE_CHOICE_KEYS:
            _fld["require_choice"] = True


# =====================================================================
# 3. محرك البصمة الصوري ورمز التحقق QR
# =====================================================================
@st.cache_data(show_spinner=False, max_entries=8, ttl=300)
def generate_qr_png_b64(data_text: str) -> str:
    buf = io.BytesIO()
    try:
        if HAS_QRCODE:
            qr = qrcode.QRCode(box_size=4, border=1)
            qr.add_data(data_text)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#0f3d2e", back_color="white")
            if hasattr(img, "get_image"):
                img.get_image().save(buf, format="PNG")
            else:
                img.save(buf, format="PNG")
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        pass

    img = Image.new("RGB", (130, 130), "white")
    draw = ImageDraw.Draw(img)
    rng = random.Random(data_text)
    for r in range(13):
        for c in range(13):
            if (r < 3 and c < 3) or (r < 3 and c > 9) or (r > 9 and c < 3) or rng.choice([True, False]):
                draw.rectangle([c * 10, r * 10, c * 10 + 8, r * 10 + 8], fill="#0f3d2e")
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


# =====================================================================
# 4. قاعدة البيانات المحلية SQLite
# =====================================================================
_DB_PRIMARY = khafar_cloud_vault.get_unified_db_path()
_DB_FALLBACK = os.path.join(tempfile.gettempdir(), "khafar_unified_writable.db")
DB_PATH = _DB_PRIMARY


BLANK_SHIFT = {
    "dept_name": "قسم مرور العارضة",
    "officer_rank": "مستلم الخفر المناوب",
    "officer_name": "",
    "duty_rank": "وحدة الحوادث",
    "duty_name": "",
    "default_gps": "بانتظار رصد الموقع",
}
# مفتاح صورة توقيع مستلم الخفر المناوب — يُحفظ في SQLite وlocalStorage فقط (ليس في الكوكيز)
DUTY_SIG_KEY = "duty_sig_b64"
DUTY_SIG_LS_KEY = "khafar_duty_sig"
MANAGER_SIG_BACKUP = "manager_sig_backup.json"
MANAGER_SIG_PNG = "manager_signature.png"
MANAGER_AUTH_MODE = "توقيع مدير وحدة الحوادث المعتمد مركزياً"
DEFAULT_MANAGER_TITLE = "مدير وحدة الحوادث بقسم مرور العارضة"
# اعتماد خطاب تحليل السموم فقط — لا يُستخدم في نماذج وحدة الحوادث الأخرى
TOX_AUTH_ENTITY = "إدارة مرور منطقة جازان"
TOX_AUTH_NAME = "عقيد / محمد بن عبدالله آل هادي"
TOX_OFFICER_SECTION = "إجراء قسم مرور العارضة / ضابط الخفر"
TOX_AUTH_SEAL = "اعتماد إلكتروني — رئيس وحدة الحوادث فهد بن أحمد مجرشي"
DEVICE_COOKIE = "khafar_device_uid"
SHIFT_COOKIE = "khafar_shift"
_SHIFT_TEXT_KEYS = ("dept_name", "officer_rank", "officer_name", "duty_rank", "duty_name", "default_gps")
_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def _manager_pin() -> str:
    try:
        pin = st.secrets.get("MANAGER_PIN", "4411")
    except Exception:
        pin = "4411"
    return str(pin or "4411").strip() or "4411"


@st.cache_resource(show_spinner=False)
def _cached_sqlite_path(path: str) -> str:
    """ثبّت مسار قاعدة البيانات بين دورات الصفحة دون فتح اتصال مشترك."""
    return str(path)


def db_connect(db_path: str | None = None):
    """اتصال SQLite موحّد وآمن مع مهلة انتظار ومنع تعارض الخيوط."""
    path = _cached_sqlite_path(str(db_path or DB_PATH))
    conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
    try:
        conn.execute("PRAGMA busy_timeout = 30000")
    except Exception:
        pass
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except Exception:
        pass
    try:
        conn.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    return conn


def _ensure_table_columns(cursor, table_name: str, columns: dict[str, str]) -> None:
    """إضافة الأعمدة الناقصة تلقائياً عبر PRAGMA table_info."""
    try:
        existing = {row[1] for row in cursor.execute(f"PRAGMA table_info({table_name})").fetchall()}
    except Exception:
        existing = set()
    for col_name, col_type in columns.items():
        if col_name in existing:
            continue
        try:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")
            existing.add(col_name)
        except Exception:
            pass


def _clear_stale_sqlite_sidecars(db_path: str) -> None:
    for suffix in ("-wal", "-shm", "-journal"):
        side = f"{db_path}{suffix}"
        try:
            if os.path.exists(side):
                os.remove(side)
        except Exception:
            pass


def _init_db_at(path: str) -> str:
    conn = None
    try:
        parent = os.path.dirname(path) or "."
        os.makedirs(parent, exist_ok=True)
        conn = db_connect(path)
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS shift_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                dept_name TEXT,
                officer_rank TEXT,
                officer_name TEXT,
                duty_rank TEXT,
                duty_name TEXT,
                default_gps TEXT
            )
            """
        )
        _ensure_table_columns(
            c,
            "shift_settings",
            {
                "dept_name": "TEXT",
                "officer_rank": "TEXT",
                "officer_name": "TEXT",
                "duty_rank": "TEXT",
                "duty_name": "TEXT",
                "default_gps": "TEXT",
            },
        )
        row_count = c.execute("SELECT COUNT(*) FROM shift_settings").fetchone()[0]
        if int(row_count or 0) == 0:
            c.execute(
                """
                INSERT INTO shift_settings (id, dept_name, officer_rank, officer_name, duty_rank, duty_name, default_gps)
                VALUES (1, 'قسم مرور العارضة', 'مستلم الخفر المناوب', '', 'وحدة الحوادث', '', 'بانتظار رصد الموقع')
                """
            )
        else:
            # حدّث العناوين العامة فقط دون مسح الأسماء المحفوظة بعد التهيئة الأولى
            c.execute(
                """
                UPDATE shift_settings
                SET dept_name=COALESCE(NULLIF(TRIM(dept_name), ''), ?),
                    officer_rank=COALESCE(NULLIF(TRIM(officer_rank), ''), ?),
                    duty_rank=COALESCE(NULLIF(TRIM(duty_rank), ''), ?)
                WHERE id=1
                """,
                ("قسم مرور العارضة", "مستلم الخفر المناوب", "وحدة الحوادث"),
            )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS device_shifts (
                device_hash TEXT PRIMARY KEY,
                dept_name TEXT,
                officer_rank TEXT,
                officer_name TEXT,
                duty_rank TEXT,
                duty_name TEXT,
                default_gps TEXT
            )
            """
        )
        _ensure_table_columns(
            c,
            "device_shifts",
            {
                "dept_name": "TEXT",
                "officer_rank": "TEXT",
                "officer_name": "TEXT",
                "duty_rank": "TEXT",
                "duty_name": "TEXT",
                "default_gps": "TEXT",
                "duty_sig_b64": "TEXT",
            },
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS manager_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                manager_name TEXT,
                manager_title TEXT,
                manager_sig_b64 TEXT,
                auto_insert INTEGER DEFAULT 1,
                updated_at TEXT
            )
            """
        )
        _ensure_table_columns(
            c,
            "manager_settings",
            {
                "manager_name": "TEXT",
                "manager_title": "TEXT",
                "manager_sig_b64": "TEXT",
                "auto_insert": "INTEGER DEFAULT 1",
                "updated_at": "TEXT",
            },
        )
        if c.execute("SELECT COUNT(*) FROM manager_settings").fetchone()[0] == 0:
            c.execute(
                """
                INSERT INTO manager_settings (id, manager_name, manager_title, manager_sig_b64, auto_insert, updated_at)
                VALUES (1, ?, ?, '', 1, ?)
                """,
                ("", DEFAULT_MANAGER_TITLE, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_no TEXT,
                form_id TEXT,
                form_title TEXT,
                category TEXT,
                party_name TEXT,
                party_id TEXT,
                plate_no TEXT,
                gps_coords TEXT,
                created_at TEXT,
                fields_json TEXT,
                legal_text TEXT,
                citizen_stamp_b64 TEXT,
                citizen_auth_mode TEXT,
                officer_stamp_b64 TEXT,
                attachment_b64 TEXT,
                officer_full TEXT,
                duty_full TEXT,
                dept_name TEXT,
                verify_hash TEXT,
                officer_auth_mode TEXT,
                duty_auth_mode TEXT,
                duty_stamp_b64 TEXT
            )
            """
        )
        _ensure_table_columns(
            c,
            "records",
            {
                "officer_auth_mode": "TEXT",
                "duty_auth_mode": "TEXT",
                "duty_stamp_b64": "TEXT",
                "receiver_name": "TEXT",
                "receiver_role": "TEXT",
                "device_hash": "TEXT",
                "signatures_json": "TEXT",
                "archived_html": "TEXT",
            },
        )
        conn.commit()
        return path
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass



@st.cache_resource
def _cached_boot_cloud_vault(db_path: str) -> dict:
    """دمج ملفات الشهور السحابية مرة واحدة عند إقلاع حاوية السيرفر حتى لو كانت القاعدة المحلية ممتلئة."""
    try:
        khafar_cloud_vault.merge_legacy_databases_into(db_path)
    except Exception:
        _ARCHIVE_LOG.warning("archive boot legacy merge failed", exc_info=True)
    try:
        out = khafar_cloud_vault.restore_vault_if_needed(db_path, force=True)
        return out if isinstance(out, dict) else {"restored": False, "reason": "bad_result", "configured": False}
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive boot vault restore failed: %s", exc)
        return {"restored": False, "reason": f"boot_error:{exc}", "configured": False}


@st.cache_resource
def _cached_vault_full_resync_v2(db_path: str) -> dict:
    """أول إقلاع للسيرفر: ادمج كل شهور الخزنة مرة واحدة بغض النظر عن عدد السجلات المحلية."""
    try:
        out = khafar_cloud_vault.restore_vault_if_needed(str(db_path or ""), force=True)
        return out if isinstance(out, dict) else {"restored": False, "reason": "bad_result", "configured": False}
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive vault full resync failed: %s", exc)
        return {"restored": False, "reason": f"resync_guard:{exc}", "configured": False}


def _boot_cloud_vault() -> dict:
    """استرجاع الخزنة السحابية مرة واحدة عند إقلاع حاوية السيرفر."""
    try:
        return _cached_boot_cloud_vault(str(DB_PATH or ""))
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive boot vault outer failed: %s", exc)
        return {"restored": False, "reason": f"boot_outer:{exc}", "configured": False}


def _vault_restore_failed_by_exception(result: dict | None) -> bool:
    checker = getattr(khafar_cloud_vault, "restore_failed_by_exception", None)
    if callable(checker):
        try:
            return bool(checker(result))
        except Exception:
            pass
    reason = str((result or {}).get("reason") or "")
    return (
        reason.startswith("boot_guard:")
        or reason.startswith("restore_guard:")
        or reason.startswith("wrapper_guard:")
        or reason.startswith("failsafe")
        or reason.startswith("fetch_exc:")
        or reason.startswith("boot_error:")
        or reason.startswith("boot_outer:")
        or reason.startswith("resync_guard:")
    )


def _clear_archive_count_caches(*, clear_all_data: bool = False) -> None:
    """امسح كاش زر الأرشيف وقائمة البحث. العدّاد يعتمد على count_records_db لا على search_records_db."""
    if clear_all_data:
        try:
            st.cache_data.clear()
        except Exception:
            pass
    for fn_name in ("search_records_db", "count_records_db", "count_archive_sections_db"):
        fn = globals().get(fn_name)
        clearer = getattr(fn, "clear", None) if fn is not None else None
        if callable(clearer):
            try:
                clearer()
            except Exception:
                pass


def _store_vault_resync_diag(result: dict | None) -> dict:
    diag = dict(result or {})
    try:
        extra = khafar_cloud_vault.get_last_shard_diag()
        if isinstance(extra, dict) and extra:
            diag["shard_diag"] = extra
    except Exception:
        pass
    try:
        st.session_state["_kh_vault_resync_diag"] = diag
    except Exception:
        pass
    return diag


def _run_kh_vault_full_resync_v2(*, force: bool = False) -> dict:
    """مرة واحدة: اسحب كل شهور الخزنة وادمجها ثم امسح كاش العدّاد والقائمة."""
    try:
        if (not force) and st.session_state.get("_kh_vault_full_resync_v2"):
            return {"restored": False, "reason": "already_resynced", "configured": True}
    except Exception:
        pass
    try:
        if force:
            result = khafar_cloud_vault.restore_vault_if_needed(str(DB_PATH or ""), force=True)
        else:
            result = _cached_vault_full_resync_v2(str(DB_PATH or ""))
        if not isinstance(result, dict):
            result = {"restored": False, "reason": "bad_result", "configured": False}
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive vault resync runner failed: %s", exc)
        result = {"restored": False, "reason": f"resync_guard:{exc}", "configured": False}
    _store_vault_resync_diag(result)
    if _vault_restore_failed_by_exception(result):
        return result
    _clear_archive_count_caches(clear_all_data=bool(force))
    try:
        st.session_state["_kh_vault_full_resync_v2"] = True
    except Exception:
        pass
    return result


def _render_vault_resync_diag(diag: dict | None) -> None:
    data = dict(diag or {})
    shard = data.get("shard_diag") if isinstance(data.get("shard_diag"), dict) else {}
    months = shard.get("months") if isinstance(shard.get("months"), list) else []
    errors = list(shard.get("errors") or data.get("errors") or [])
    reason = str(data.get("reason") or "")
    configured = bool(data.get("configured") if "configured" in data else shard.get("configured"))
    unique_n = shard.get("unique_docs")
    raw_n = shard.get("raw_total")
    index_n = shard.get("index_records_count")
    local_after = data.get("local_after")
    remote_n = data.get("remote_count")
    st.caption(
        "تشخيص المزامنة: "
        + f"سبب الاسترجاع ({reason or '—'})"
        + (f" · فريد من الشهور ({unique_n})" if unique_n is not None else "")
        + (f" · خام ({raw_n})" if raw_n is not None else "")
        + (f" · فهرس السحابة ({index_n})" if index_n is not None else "")
        + (f" · بعد الدمج محلياً ({local_after})" if local_after is not None else "")
        + (f" · المسترجع للدمج ({remote_n})" if remote_n is not None else "")
        + ("" if configured else " · الخزنة غير مُعدّة")
    )
    if months:
        rows = []
        for item in months:
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "ملف الشهر": item.get("file") or "—",
                    "سجلات الملف": item.get("raw") if item.get("raw") is not None else "—",
                    "أرقام فريدة": item.get("unique_docs") if item.get("unique_docs") is not None else "—",
                    "سبب الفشل": item.get("error") or "لا يوجد",
                }
            )
        if rows:
            st.table(rows)
    if errors:
        st.error("فشل جلب بعض ملفات الخزنة: " + " | ".join(str(err) for err in errors[:12]))
    elif _vault_restore_failed_by_exception(data):
        st.error(f"فشل الاسترجاع بسبب استثناء: {reason}")
    elif reason in {"unconfigured", "empty_remote", "import_failed"}:
        st.warning(f"لم تكتمل المزامنة: {reason}")
    elif reason in {"merged", "history_seed_only"} or data.get("restored"):
        st.success("اكتملت مزامنة الخزنة. يُحدَّث عدّاد زر الأرشيف من count_records_db بعد مسح الكاش.")


@st.cache_resource
def _cached_init_db() -> str:
    """تهيئة القاعدة مرة واحدة لكل عملية سيرفر — لا تعاد مع كل rerun."""
    primary = _DB_PRIMARY
    try:
        return _init_db_at(primary)
    except sqlite3.Error:
        _clear_stale_sqlite_sidecars(primary)
        try:
            return _init_db_at(primary)
        except sqlite3.Error:
            _clear_stale_sqlite_sidecars(_DB_FALLBACK)
            return _init_db_at(_DB_FALLBACK)


def init_db():
    """درع استعادة: يهيّئ القاعدة مرة واحدة ويحوّل إلى /tmp عند تعذّر الكتابة."""
    global DB_PATH
    try:
        DB_PATH = _cached_init_db()
        return
    except Exception:
        pass
    try:
        _clear_stale_sqlite_sidecars(_DB_PRIMARY)
        DB_PATH = _init_db_at(_DB_PRIMARY)
        return
    except sqlite3.Error:
        pass
    except Exception:
        pass
    try:
        _clear_stale_sqlite_sidecars(_DB_FALLBACK)
        DB_PATH = _init_db_at(_DB_FALLBACK)
    except Exception:
        # لا نوقف التطبيق — تُترك DB_PATH قابلة للكتابة قدر الإمكان
        DB_PATH = _DB_FALLBACK


RECEIVER_ROLE_OPTIONS = [
    "المختص المناوب بالطوارئ",
    "الطبيب المناوب",
    "المسعف المستلم",
    "مأمور ثلاجة الموتى",
    "أخصائي المختبر المناوب",
]


def _blank_shift() -> dict:
    blank = dict(BLANK_SHIFT)
    blank[DUTY_SIG_KEY] = ""
    return blank


def _clean_shift(data: dict | None) -> dict:
    cleaned = _blank_shift()
    if not isinstance(data, dict):
        return cleaned
    for key in _SHIFT_TEXT_KEYS:
        if data.get(key) is None:
            continue
        cleaned[key] = str(data.get(key) or "")[:180]
    cleaned["dept_name"] = "قسم مرور العارضة"
    if not cleaned["officer_rank"].strip():
        cleaned["officer_rank"] = "مستلم الخفر المناوب"
    if not cleaned["duty_rank"].strip():
        cleaned["duty_rank"] = "وحدة الحوادث"
    if not cleaned["default_gps"].strip():
        cleaned["default_gps"] = "بانتظار رصد الموقع"
    # صورة التوقيع قد تكون كبيرة — لا تُقطع بحد 180 ولا تُمرَّر للكوكيز
    raw_sig = str(data.get(DUTY_SIG_KEY) or "").strip()
    if raw_sig.startswith("data:"):
        raw_sig = raw_sig.split(",", 1)[-1].strip()
    cleaned[DUTY_SIG_KEY] = raw_sig[:250000] if raw_sig else ""
    return cleaned


def shift_light_payload(data: dict | None) -> dict:
    """بيانات المناوبة النصية الخفيفة فقط (بدون Base64 التوقيع) للكوكيز."""
    cleaned = _clean_shift(data)
    return {key: cleaned.get(key, "") for key in _SHIFT_TEXT_KEYS}


# حبر أزرق رسمي غامق وحاد لتواقيع المناوب ومدير وحدة الحوادث
OFFICIAL_INK_RGB = (14, 58, 138)  # #0E3A8A
_INK_DENSITY_MIN = 25.0


def _pixel_ink_density(r: int, g: int, b: int, a: int) -> float:
    """كثافة الحبر الفعلية: تعزل الخلفية البيضاء/الشفافة 100%."""
    return (float(a) / 255.0) * float(255 - min(r, g, b))


def _harden_signature_ink_rgba(img: Image.Image, ink: tuple[int, int, int] = OFFICIAL_INK_RGB) -> Image.Image:
    """أعد تطبيق معادلة فصل الحبر بعد التصغير (بدون طلاء الخلفية البيضاء)."""
    out = img.convert("RGBA")
    px = out.load()
    w, h = out.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            density = _pixel_ink_density(r, g, b, a)
            if density < _INK_DENSITY_MIN:
                px[x, y] = (255, 255, 255, 0)
            else:
                kept = min(255, max(18, int(round(density))))
                px[x, y] = (ink[0], ink[1], ink[2], kept)
    return out


def make_ink_transparent_b64(raw_b64: str, max_w: int = 520, max_h: int = 180) -> str:
    """توقيع حبري رسمي: فصل آمن للحبر عن الأبيض + قص تلقائي + أزرق #0038A8."""
    payload = str(raw_b64 or "").strip()
    if not payload:
        return ""
    if payload.startswith("data:"):
        payload = payload.split(",", 1)[-1]
    try:
        # مستطيل أزرق تالف محفوظ سابقاً — لا تُعد معالجته
        if _signature_is_solid_blue_blob(payload):
            return ""
        ink = OFFICIAL_INK_RGB
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        w, h = img.size
        src = img.load()
        out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        out_px = out.load()
        ink_count = 0
        for y in range(h):
            for x in range(w):
                r, g, b, a = src[x, y]
                density = _pixel_ink_density(r, g, b, a)
                if density < _INK_DENSITY_MIN:
                    out_px[x, y] = (255, 255, 255, 0)
                    continue
                kept = min(255, max(18, int(round(density))))
                out_px[x, y] = (ink[0], ink[1], ink[2], kept)
                ink_count += 1

        if ink_count <= 0:
            return ""
        bbox = out.split()[-1].getbbox()
        if not bbox:
            return ""
        margin = 8
        left = max(0, bbox[0] - margin)
        top = max(0, bbox[1] - margin)
        right = min(w, bbox[2] + margin)
        bottom = min(h, bbox[3] + margin)
        out = out.crop((left, top, right, bottom))
        if out.size[0] > max_w or out.size[1] > max_h:
            out.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            out = _harden_signature_ink_rgba(out, ink)

        buf = io.BytesIO()
        out.save(buf, format="PNG", optimize=True)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return ""


def compress_signature_b64(raw_b64: str) -> str:
    """ضغط توقيع مستلم الخفر إلى PNG خفيف (أقصى عرض 450) بحبر أزرق وخلفية شفافة."""
    return make_ink_transparent_b64(raw_b64, max_w=450, max_h=160)


def _signature_is_solid_blue_blob(raw_b64: str) -> bool:
    """يكشف المستطيل الأزرق المصمت التالف (أكثر من 60% من المساحة حبر مصمت)."""
    payload = str(raw_b64 or "").strip()
    if not payload:
        return False
    if payload.startswith("data:"):
        payload = payload.split(",", 1)[-1]
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload))).convert("RGBA")
        w, h = img.size
        total = max(1, w * h)
        px = img.load()
        solid = 0
        step = max(1, total // 12000)
        sampled = 0
        for i in range(0, total, step):
            x, y = i % w, i // w
            r, g, b, a = px[x, y]
            sampled += 1
            # بكسل أزرق غامق شبه مصمت (نتيجة تلوين الخلفية البيضاء خطأً)
            if a >= 180 and r <= 40 and g <= 90 and b >= 120:
                solid += 1
            elif a >= 200 and min(r, g, b) < 40 and b >= 100:
                solid += 1
        return sampled > 0 and (solid / sampled) > 0.55
    except Exception:
        return False


def _manager_sig_is_light_background(r: int, g: int, b: int, a: int) -> bool:
    """خلفية بيضاء أو رمادية خفيفة تُفرَّغ إلى شفافية."""
    if a < 18:
        return True
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mn >= 228 and (mx - mn) <= 24:
        return True
    if mn >= 208 and (mx - mn) <= 16:
        return True
    return False


_SIG_INK_RGB = (14, 58, 138)  # #0E3A8A
_FP_INK_RGB = (13, 62, 158)  # #0D3E9E
_SIG_PRINT_MAX = (1200, 480)
_FP_PRINT_MAX = (360, 440)


def _fingerprint_pixel_lum(r: int, g: int, b: int) -> int:
    return (int(r) * 77 + int(g) * 150 + int(b) * 29) >> 8


def _fingerprint_is_glass_gap(r: int, g: int, b: int, a: int) -> bool:
    if a < 26:
        return True
    lum = _fingerprint_pixel_lum(r, g, b)
    if lum >= 242:
        return True
    mn = min(r, g, b)
    mx = max(r, g, b)
    return mn >= 236 and (mx - mn) <= 18


def _fingerprint_already_official(img: Image.Image) -> bool:
    """البصمة المحسّنة مسبقاً لا تُعاد عليها منحنى التقوية حتى لا يتكتل الحبر."""
    work = img.convert("RGBA")
    px = work.load()
    w, h = work.size
    ink = 0
    official = 0
    step = max(1, (w * h) // 8000)
    for i in range(0, w * h, step):
        x, y = i % w, i // w
        r, g, b, a = px[x, y]
        if _fingerprint_is_glass_gap(r, g, b, a):
            continue
        ink += 1
        if abs(r - _FP_INK_RGB[0]) <= 8 and abs(g - _FP_INK_RGB[1]) <= 8 and abs(b - _FP_INK_RGB[2]) <= 8:
            official += 1
    return ink > 0 and (official / float(ink)) >= 0.85


def _fingerprint_visible_pixels(img: Image.Image) -> int:
    """عدّ بكسلات الحبر الظاهرة حتى لا تُحفظ بصمة فارغة بعد التنظيف."""
    work = img.convert("RGBA")
    px = work.load()
    w, h = work.size
    visible = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 26 and not _fingerprint_is_glass_gap(r, g, b, a):
                visible += 1
    return visible


def _fingerprint_ridge_alpha(r: int, g: int, b: int, a: int) -> float:
    """أبقِ حبر البصمة الأزرق حتى لو كانت شفافيته أقل من عتبة الظل القديمة."""
    if a < 26:
        return 0.0
    official = abs(r - _FP_INK_RGB[0]) <= 18 and abs(g - _FP_INK_RGB[1]) <= 22 and abs(b - _FP_INK_RGB[2]) <= 28
    if official:
        return float(a)
    if a >= 240:
        lum = _fingerprint_pixel_lum(r, g, b)
        if lum >= 232:
            return 0.0
        norm = (232.0 - float(lum)) / 232.0
        return float(min(255, max(35, int(round((norm ** 0.70) * 255.0)))))
    if _fingerprint_is_glass_gap(r, g, b, a):
        return 0.0
    return float(a)


def clean_fingerprint_noise(img: Image.Image) -> Image.Image:
    """أزل ظل المنشور والنقاط المتطايرة مع إبقاء خطوط البصمة بحبر #0D3E9E."""
    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    src = work.load()
    official_src = _fingerprint_already_official(work)
    alpha = [[0.0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            alpha[y][x] = _fingerprint_ridge_alpha(int(r), int(g), int(b), int(a))
    top_cut = 0.06 * h
    top_feather = 0.11 * h
    side_x = 0.04 * w
    side_y = 0.04 * h
    cx = (w - 1) / 2.0
    cy = (h - 1) / 2.0
    rx = max(1.0, w * 0.46)
    ry = max(1.0, h * 0.46)
    for y in range(h):
        for x in range(w):
            edge = 1.0
            if y < top_cut:
                edge = 0.0
            elif y < top_feather:
                edge = (y - top_cut) / max(1.0, top_feather - top_cut)
            if x < side_x:
                edge *= x / max(1.0, side_x)
            elif x > (w - 1 - side_x):
                edge *= (w - 1 - x) / max(1.0, side_x)
            if y > (h - 1 - side_y):
                edge *= (h - 1 - y) / max(1.0, side_y)
            nx = (x - cx) / rx
            ny = (y - cy) / ry
            ell = nx * nx + ny * ny
            if ell > 1.08:
                edge = 0.0
            elif ell > 0.92:
                edge *= (1.08 - ell) / 0.16
            alpha[y][x] *= edge
    # البصمة الزرقاء القادمة من القارئ أُزيل ظلها مسبقاً؛ القبعة العلوية تمسح الخطوط الفاتحة.
    if not official_src:
        radius = 6
        y_limit = int(0.22 * h)
        hat = [row[:] for row in alpha]
        for y in range(y_limit):
            for x in range(w):
                local_min = 255.0
                for yy in range(max(0, y - radius), min(h, y + radius + 1)):
                    row = alpha[yy]
                    for xx in range(max(0, x - radius), min(w, x + radius + 1)):
                        if row[xx] < local_min:
                            local_min = row[xx]
                hat[y][x] = max(0.0, alpha[y][x] - local_min)
        alpha = hat
    active = [[alpha[y][x] >= 28.0 for x in range(w)] for y in range(h)]
    keep = [[False] * w for _ in range(h)]
    seen = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if not active[y][x] or seen[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            cells = []
            while stack:
                cx0, cy0 = stack.pop()
                cells.append((cx0, cy0))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx2, ny2 = cx0 + dx, cy0 + dy
                        if nx2 < 0 or ny2 < 0 or nx2 >= w or ny2 >= h:
                            continue
                        if seen[ny2][nx2] or not active[ny2][nx2]:
                            continue
                        seen[ny2][nx2] = True
                        stack.append((nx2, ny2))
            if len(cells) >= 10:
                for cx0, cy0 in cells:
                    keep[cy0][cx0] = True
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            neighbors = 0
            if active[y][x]:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        sx, sy = x + dx, y + dy
                        if sx < 0 or sy < 0 or sx >= w or sy >= h:
                            continue
                        if active[sy][sx]:
                            neighbors += 1
            # خطوط البصمة رفيعة؛ اشتراط الجيران كان يقطّع الحبر إلى نقاط باهتة.
            na = alpha[y][x] if keep[y][x] else 0.0
            if na < 28:
                dst[x, y] = (255, 255, 255, 0)
            else:
                solid = max(210, min(255, int(round(na))))
                dst[x, y] = (_FP_INK_RGB[0], _FP_INK_RGB[1], _FP_INK_RGB[2], solid)
    if _fingerprint_visible_pixels(out) < 40 and _fingerprint_visible_pixels(work) >= 40:
        return _fingerprint_darken_ink(work)
    return out


def _fingerprint_darken_ink(img: Image.Image) -> Image.Image:
    """ارفع كثافة حبر البصمة إلى أزرق رسمي واضح دون ملء الفراغات."""
    work = img.convert("RGBA")
    w, h = work.size
    src = work.load()
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if a < 28 or _fingerprint_is_glass_gap(r, g, b, a):
                continue
            dst[x, y] = (_FP_INK_RGB[0], _FP_INK_RGB[1], _FP_INK_RGB[2], max(210, min(255, int(a))))
    return out


def enhance_fingerprint_ink(img: Image.Image) -> Image.Image:
    """قوِّ حبر البصمة على مستوى البكسل دون تعريض هندسي، بلون ختم رسمي #0D3E9E."""
    work = clean_fingerprint_noise(img)
    w, h = work.size
    if w < 2 or h < 2:
        return work
    src = work.load()
    if _fingerprint_already_official(work):
        return _fingerprint_darken_ink(work)
    densities: list[float] = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _fingerprint_is_glass_gap(r, g, b, a):
                continue
            densities.append((float(a) / 255.0) * float(255 - _fingerprint_pixel_lum(r, g, b)))
    peak = 95.0
    if densities:
        ordered = sorted(densities)
        p90 = ordered[int(round(0.90 * (len(ordered) - 1)))]
        if p90 > peak:
            peak = float(p90)
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _fingerprint_is_glass_gap(r, g, b, a):
                continue
            density = (float(a) / 255.0) * float(255 - _fingerprint_pixel_lum(r, g, b))
            normalized = min(1.0, max(0.0, density / peak))
            boosted = int(round((normalized ** 0.68) * 255.0))
            if boosted <= 0:
                continue
            dst[x, y] = (_FP_INK_RGB[0], _FP_INK_RGB[1], _FP_INK_RGB[2], min(255, boosted))
    return out


def enhance_signature_ink(img: Image.Image) -> Image.Image:
    """فرّغ الخلفية البيضاء وأبقِ كثافة خط القلم بلون أزرق رسمي #0E3A8A."""
    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    if _stamp_looks_like_fingerprint(work):
        return enhance_fingerprint_ink(work)
    src = work.load()
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    dst = out.load()
    ink_count = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _manager_sig_is_light_background(r, g, b, a):
                continue
            kept = min(255, max(0, int(a)))
            if kept < 18:
                kept = min(255, max(kept, 255 - min(r, g, b)))
            if kept < 18:
                continue
            dst[x, y] = (_SIG_INK_RGB[0], _SIG_INK_RGB[1], _SIG_INK_RGB[2], kept)
            ink_count += 1
    if ink_count <= 0:
        return out
    alpha = out.getchannel("A")
    solid = Image.new("RGBA", out.size, (*_SIG_INK_RGB, 0))
    solid.putalpha(alpha)
    bbox = solid.getchannel("A").point(lambda v: 255 if v >= 18 else 0).getbbox()
    if not bbox:
        return solid
    bw = max(1, bbox[2] - bbox[0])
    bh = max(1, bbox[3] - bbox[1])
    margin_x = max(2, int(round(bw * 0.16)))
    margin_y = max(2, int(round(bh * 0.16)))
    left = max(0, bbox[0] - margin_x)
    top = max(0, bbox[1] - margin_y)
    right = min(solid.size[0], bbox[2] + margin_x)
    bottom = min(solid.size[1], bbox[3] + margin_y)
    cropped = solid.crop((left, top, right, bottom))
    if cropped.size[0] > _SIG_PRINT_MAX[0] or cropped.size[1] > _SIG_PRINT_MAX[1]:
        cropped.thumbnail(_SIG_PRINT_MAX, Image.Resampling.LANCZOS)
    return cropped


def enhance_manager_signature_image(img: Image.Image) -> Image.Image:
    """اقصص فراغ توقيع رئيس وحدة الحوادث وطبّع كثافة خط القلم للطباعة."""
    work = ImageOps.exif_transpose(img).convert("RGBA")
    w, h = work.size
    if w < 2 or h < 2:
        return work
    src = work.load()
    ink_pixels: list[tuple[int, int, int]] = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if _manager_sig_is_light_background(r, g, b, a):
                continue
            kept = min(255, max(0, int(a)))
            if kept < 18:
                kept = min(255, max(kept, 255 - min(r, g, b)))
            if kept < 18:
                continue
            ink_pixels.append((x, y, kept))
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    if not ink_pixels:
        return out
    alphas = [item[2] for item in ink_pixels]
    amin = min(alphas)
    amax = max(alphas)
    span = max(1, amax - amin)
    dst = out.load()
    for x, y, kept in ink_pixels:
        norm = (kept - amin) / float(span)
        alpha = int(round(210 + (norm * 45.0)))
        dst[x, y] = (_SIG_INK_RGB[0], _SIG_INK_RGB[1], _SIG_INK_RGB[2], min(255, max(210, alpha)))
    bbox = out.getchannel("A").point(lambda v: 255 if v >= 18 else 0).getbbox()
    if not bbox:
        return out
    bw = max(1, bbox[2] - bbox[0])
    bh = max(1, bbox[3] - bbox[1])
    margin_x = max(2, int(round(bw * 0.06)))
    margin_y = max(2, int(round(bh * 0.06)))
    cropped = out.crop((
        max(0, bbox[0] - margin_x),
        max(0, bbox[1] - margin_y),
        min(out.size[0], bbox[2] + margin_x),
        min(out.size[1], bbox[3] + margin_y),
    ))
    if cropped.size[0] > _SIG_PRINT_MAX[0] or cropped.size[1] > _SIG_PRINT_MAX[1]:
        cropped.thumbnail(_SIG_PRINT_MAX, Image.Resampling.LANCZOS)
    return cropped


def enhance_manager_signature_b64(raw_b64: str, max_w: int = 1200, max_h: int = 480) -> str:
    """قصّ توقيع رئيس/مدير الحوادث وقوِّ حبره قبل المعاينة والطباعة."""
    payload = strip_signature_data_url(raw_b64)
    if not payload:
        return ""
    if _signature_is_solid_blue_blob(payload):
        return ""
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        out = enhance_manager_signature_image(img)
        if out.size[0] > max_w or out.size[1] > max_h:
            out.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, format="PNG", compress_level=3)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return ""


def _stamp_looks_like_fingerprint(img: Image.Image) -> bool:
    """يميّز ختم البصمة عن توقيع القلم حتى لو كانت الصورة أعرض من طولها."""
    w, h = img.size
    if w < 2 or h < 2:
        return False
    if h >= int(w * 1.12):
        return True
    work = img.convert("RGBA")
    px = work.load()
    ink = 0
    official = 0
    step = max(1, (w * h) // 6000)
    for i in range(0, w * h, step):
        x, y = i % w, i // w
        r, g, b, a = px[x, y]
        if a < 24:
            continue
        ink += 1
        if abs(r - 13) <= 18 and abs(g - 62) <= 22 and abs(b - 158) <= 28:
            official += 1
    return ink > 12 and (official / float(ink)) >= 0.55


def prepare_declaration_stamp_b64(raw_b64: str, *, fingerprint: bool | None = None) -> str:
    """فرّغ الخلفية الفاتحة، واقصص فراغ التوقيع بهامش 4px، وقوِّ خط القلم قبل الحفظ والعرض."""
    payload = strip_signature_data_url(raw_b64)
    if not payload:
        return ""
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        w, h = img.size
        if w < 2 or h < 2:
            return payload
        is_fp = _stamp_looks_like_fingerprint(img) if fingerprint is None else bool(fingerprint)
        if is_fp:
            source_fp = img
            img = enhance_fingerprint_ink(img)
            if _fingerprint_visible_pixels(img) < 40 and _fingerprint_visible_pixels(source_fp) >= 40:
                img = source_fp
            bbox = img.split()[-1].point(lambda v: 255 if v >= 18 else 0).getbbox()
            if not bbox:
                return payload
            margin = 4
            left = max(0, bbox[0] - margin)
            top = max(0, bbox[1] - margin)
            right = min(img.size[0], bbox[2] + margin)
            bottom = min(img.size[1], bbox[3] + margin)
            cropped = img.crop((left, top, right, bottom))
            cropped = _shrink_print_stamp_image(cropped, fingerprint=True)
        else:
            cropped = enhance_signature_ink(img)
        buf = io.BytesIO()
        cropped.save(buf, format="PNG", compress_level=3)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return payload


def _shrink_print_stamp_image(img: Image.Image, *, fingerprint: bool) -> Image.Image:
    """اضبط دقة ختم الطباعة دون تغيير مقاس الخانة على ورقة A4."""
    if img is None:
        return img
    work = img
    if work.mode not in ("RGBA", "RGB"):
        work = work.convert("RGBA")
    if fingerprint:
        work = enhance_fingerprint_ink(work)
        work.thumbnail(_FP_PRINT_MAX, getattr(Image, "Resampling", Image).LANCZOS)
        return work
    return enhance_signature_ink(work)


def _stamp_b64_visible_pixels(raw_b64: str) -> int:
    """عدّ حبر الختم الظاهر حتى لا تُدرج في المستند صورة شفافة فارغة."""
    payload = strip_signature_data_url(raw_b64)
    if not payload:
        return 0
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        return _fingerprint_visible_pixels(img)
    except Exception:
        return 40 if len(payload) > 32 else 0


def _first_visible_stamp_b64(*candidates) -> str:
    """اختر أول ختم فيه حبر ظاهر، مع الإبقاء على أول قيمة غير فارغة إن تعذّر الفحص."""
    fallback = ""
    for item in candidates:
        text = str(item or "").strip()
        if not text:
            continue
        if not fallback:
            fallback = text
        if _stamp_b64_visible_pixels(text) >= 40:
            return text
    return fallback


def _keep_visible_print_stamp(source_b64: str, prepared_b64: str) -> str:
    """إذا أفرغ تجهيز الطباعة بصمة ظاهرة فأعد المصدر بعد تقوية الحبر."""
    source = strip_signature_data_url(source_b64)
    prepared = strip_signature_data_url(prepared_b64)
    if _stamp_b64_visible_pixels(prepared) >= 40:
        return prepared
    if _stamp_b64_visible_pixels(source) < 40:
        return prepared or source
    try:
        img = Image.open(io.BytesIO(base64.b64decode(source)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        kept = _fingerprint_darken_ink(img) if _stamp_looks_like_fingerprint(img) else img
        if _fingerprint_visible_pixels(kept) < 40:
            kept = img
        buf = io.BytesIO()
        kept.save(buf, format="PNG", compress_level=3)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return source


def _shrink_print_stamp_b64(raw_b64: str) -> str:
    payload = strip_signature_data_url(raw_b64)
    if not payload:
        return ""
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        is_fp = _stamp_looks_like_fingerprint(img)
        shrunk = _shrink_print_stamp_image(img, fingerprint=is_fp)
        buf = io.BytesIO()
        shrunk.save(buf, format="PNG", compress_level=3)
        prepared = base64.b64encode(buf.getvalue()).decode("utf-8")
        if is_fp:
            return _keep_visible_print_stamp(payload, prepared)
        return prepared
    except Exception:
        return payload


def strip_signature_data_url(raw: str) -> str:
    text = str(raw or "").strip()
    if text.startswith("data:") and "," in text:
        return text.split(",", 1)[-1].strip()
    return text


def _sig_pad_image_arg(raw: str) -> str:
    """حوّل قيمة الجلسة إلى data URL صالح لتمريره إلى sig_pad كـ initial_image."""
    text = str(raw or "").strip()
    if not text or text == "__CLEARED__":
        return ""
    if text.startswith("data:image/"):
        return text
    if len(text) > 32:
        return "data:image/png;base64," + text
    return ""


def _sig_pad_scale_zoom(scale) -> float | None:
    text = str(scale or "").strip()
    if not text:
        return None
    try:
        if text.endswith("%"):
            return float(text[:-1]) / 100.0
        value = float(text)
    except (TypeError, ValueError):
        return None
    if value > 3:
        return value / 100.0
    return value


def consume_sig_pad_result(result, *, kind: str) -> dict | None:
    """يعيد نتيجة اللوحة مرة واحدة لكل ختم زمني حتى لا تُعاد معالجة نفس الحفظ."""
    if result is None or result == "":
        return None
    cleared_token = "__CLEARED__"
    if isinstance(result, str) and str(result).strip() == cleared_token:
        result = {"action": "clear", "data_url": cleared_token, "ts": cleared_token}
    elif isinstance(result, str):
        result = {"action": "save", "data_url": result, "ts": ""}
    if not isinstance(result, dict):
        return None
    if (
        "image" in result
        or "b64" in result
        or "dataUrl" in result
        or "data_url" in result
        or str(result.get("mode") or "") in ("fingerprint", "signature", "cleared")
        or bool(result.get("cleared"))
    ):
        mode = str(result.get("mode") or result.get("authKind") or result.get("auth_kind") or "").strip().lower()
        image = str(
            result.get("image")
            or result.get("data_url")
            or result.get("dataUrl")
            or result.get("b64")
            or ""
        ).strip()
        cleared = mode == "cleared" or image == cleared_token or bool(result.get("cleared"))
        if not cleared and not image:
            return None
        result = {
            "action": "clear" if cleared else "save",
            "data_url": cleared_token if cleared else image,
            "auth_kind": "fingerprint" if mode in ("fingerprint", "fp") else "signature",
            "mode": "cleared" if cleared else ("fingerprint" if mode in ("fingerprint", "fp") else (mode or "signature")),
            "scale": result.get("scale"),
            "pad_id": result.get("pad_id") or "",
            "form_id": result.get("form_id") or "",
            "state_key": result.get("state_key") or "",
            "ts": str(result.get("ts") or "") or (
                ("cleared" if cleared else mode or "signature")
                + ":"
                + str(result.get("scale") or "")
                + ":"
                + str(len(image))
                + ":"
                + image[:48]
            ),
        }
    ts = str(result.get("ts") or "")
    data_url = str(result.get("data_url") or "").strip()
    action = str(result.get("action") or "")
    if data_url == cleared_token:
        action = "clear"
        result = dict(result)
        result["action"] = "clear"
        result["data_url"] = cleared_token
        ts = ts or cleared_token
    marker_key = f"_sigpad_ts_{kind}"
    marker_val = ts or (action + ":" + data_url[:48])
    if marker_val and st.session_state.get(marker_key) == marker_val:
        return None
    if marker_val:
        st.session_state[marker_key] = marker_val
    return result


def _apply_sig_pad_event_to_session(pad_id: str, event: dict | None) -> None:
    """يدمج نتيجة sig_pad ثنائي الاتجاه في session_state (Base64 PNG)."""
    if not event or not pad_id:
        return
    # فضّل pad_id القادم من المكوّن إن وُجد
    pad_from_event = str(event.get("pad_id") or "").strip()
    pad_id = pad_from_event or str(pad_id).strip()
    action = str(event.get("action") or "")
    data_url_raw = str(event.get("data_url") or "").strip()
    if data_url_raw == "__CLEARED__":
        action = "clear"
    live = dict(st.session_state.get("live_sig_pads") or {})
    party = dict(st.session_state.get("party_stamps") or {})
    if action == "clear":
        for alias in _party_stamp_aliases(pad_id) or (pad_id,):
            live.pop(alias, None)
            party.pop(alias, None)
        state_key_event = str(event.get("state_key") or "").strip()
        form_id_event = str(event.get("form_id") or "").strip()
        if state_key_event:
            st.session_state[state_key_event] = ""
        if form_id_event:
            st.session_state.pop(f"_khafar_auth_kind_{form_id_event}_{pad_id}", None)
            try:
                st.session_state[khafar_secugen.party_capture_state_key(form_id_event, pad_id)] = ""
                legacy_clear = khafar_secugen.party_capture_legacy_state_key(form_id_event, pad_id)
                if legacy_clear:
                    st.session_state[legacy_clear] = ""
            except Exception:
                pass
        if pad_id in ("citizen", "p1", "party_1"):
            st.session_state.citizen_stamp_b64 = (
                party.get("party_1") or party.get("p1") or party.get("citizen") or ""
            )
            st.session_state.citizen_sig_b64 = st.session_state.citizen_stamp_b64
        if pad_id == "officer":
            st.session_state.officer_stamp_b64 = ""
        if pad_id == "duty":
            st.session_state.duty_stamp_b64 = ""
        st.session_state["_khafar_sig_dirty"] = True
    else:
        raw_payload = strip_signature_data_url(
            event.get("data_url") or event.get("image") or event.get("dataUrl") or event.get("b64") or ""
        )
        is_fp = str(event.get("auth_kind") or event.get("authKind") or event.get("mode") or "").strip().lower() in (
            "fingerprint",
            "fp",
        )
        if raw_payload and not is_fp and pad_id not in ("officer", "duty", "manager", "officer_personal", "sair_officer"):
            try:
                probe = Image.open(io.BytesIO(base64.b64decode(raw_payload)))
                is_fp = _stamp_looks_like_fingerprint(probe)
            except Exception:
                is_fp = False
        if is_fp:
            payload = prepare_declaration_stamp_b64(raw_payload, fingerprint=True) or raw_payload
        else:
            payload = compress_signature_b64(raw_payload) or raw_payload
            if payload:
                payload = prepare_declaration_stamp_b64(payload, fingerprint=False) or payload
        if not payload:
            return
        live[pad_id] = payload
        form_id_event = str(event.get("form_id") or "").strip()
        state_key_event = str(event.get("state_key") or "").strip()
        if state_key_event:
            st.session_state[state_key_event] = payload
        if form_id_event and pad_id not in ("officer", "duty", "manager", "officer_personal", "sair_officer"):
            try:
                st.session_state[khafar_secugen.party_capture_state_key(form_id_event, pad_id)] = payload
                legacy_key = khafar_secugen.party_capture_legacy_state_key(form_id_event, pad_id)
                if legacy_key:
                    st.session_state[legacy_key] = payload
            except Exception:
                pass
        if form_id_event:
            st.session_state[f"_khafar_auth_kind_{form_id_event}_{pad_id}"] = (
                "fingerprint" if is_fp else "signature"
            )
            if is_fp:
                st.session_state[f"_khafar_form_auth_kind_{form_id_event}"] = "fingerprint"
            zoom_value = _sig_pad_scale_zoom(event.get("scale"))
            if zoom_value is not None:
                st.session_state[f"_khafar_sig_zoom_{form_id_event}_{pad_id}"] = zoom_value
        if pad_id == "officer":
            st.session_state.officer_stamp_b64 = payload
            if bool(st.session_state.get("_khafar_pin_officer_shift", True)):
                st.session_state["_khafar_shift_officer_sig"] = payload
        elif pad_id == "duty":
            st.session_state.duty_stamp_b64 = payload
        else:
            for alias in _party_stamp_aliases(pad_id) or (pad_id,):
                party[alias] = payload
                live[alias] = payload
            if pad_id in ("citizen", "p1", "party_1"):
                st.session_state.citizen_stamp_b64 = payload
                st.session_state.citizen_sig_b64 = payload
            elif pad_id == "guarantor":
                party["guarantor"] = payload
                live["guarantor"] = payload
            elif pad_id == "bailed":
                party["bailed"] = payload
                live["bailed"] = payload
        st.session_state["_khafar_sig_dirty"] = True
    st.session_state.live_sig_pads = live
    st.session_state.party_stamps = party


@st.fragment
def _render_live_party_signature_pads(
    fid: str,
    signers: list,
    fingerprint_selected: bool,
    party_nonce: str,
) -> None:
    """ارسم لوحات الطرف داخل جزء مستقل حتى لا يعيد رفع الإصبع تحميل الصفحة كاملة."""
    for signer in list(signers or []):
        pad_id = str((signer or {}).get("pad") or "party_1")
        label = str((signer or {}).get("label") or (signer or {}).get("name") or pad_id)
        state_key = khafar_secugen.party_capture_state_key(fid, pad_id)
        frozen_key = f"_sig_pad_frozen_img_{fid}_{pad_id}"
        if frozen_key not in st.session_state:
            st.session_state[frozen_key] = _sig_pad_image_arg(_session_party_mark(fid, pad_id))
        frozen_image = str(st.session_state.get(frozen_key) or "")
        pad_value = sig_pad(
            key=f"party_auth_pad_{fid}_{pad_id}",
            title=str((signer or {}).get("pad_title") or f"توثيق {label}"),
            subtitle=str((signer or {}).get("sub") or label),
            saved=frozen_image,
            initial_image=frozen_image,
            ls_key=f"khafar_doc_sig::{party_nonce}::{fid}::{pad_id}",
            pad_id=pad_id,
            form_id=fid,
            accent="#0038A8",
            allow_fingerprint=bool(fingerprint_selected),
            show_fingerprint=bool(fingerprint_selected),
            state_key=state_key,
            auth_kind=str(st.session_state.get(f"_khafar_auth_kind_{fid}_{pad_id}") or ""),
            zoom=st.session_state.get(f"_khafar_sig_zoom_{fid}_{pad_id}"),
        )
        pad_event = consume_sig_pad_result(
            pad_value,
            kind=f"party_auth_{fid}_{pad_id}_{party_nonce}",
        )
        if not pad_event:
            continue
        pad_event = dict(pad_event)
        pad_event["pad_id"] = pad_id
        pad_event["form_id"] = fid
        pad_event["state_key"] = state_key
        _apply_sig_pad_event_to_session(pad_id, pad_event)
        if str(pad_event.get("action") or "") == "clear":
            st.session_state[state_key] = ""
            st.session_state[frozen_key] = ""
            continue
        stored = str(
            (st.session_state.get("party_stamps") or {}).get(pad_id)
            or (st.session_state.get("live_sig_pads") or {}).get(pad_id)
            or ""
        ).strip()
        if stored:
            st.session_state[state_key] = stored


def consume_batch_approve(*needles: str) -> bool:
    return khafar_secugen.consume_batch_approve(*needles)


def _is_primary_party_pad(pad: str) -> bool:
    return str(pad or "").strip() in ("p1", "party_1", "citizen")


def _fallback_party_stamp_aliases(pad: str) -> tuple[str, ...]:
    """مرادفات طرف واحد إذا بقيت نسخة قديمة من khafar_secugen في الذاكرة."""
    key = str(pad or "").strip()
    if not key:
        return ()
    aliases = [key]
    lowered = key.lower()
    number = 0
    if lowered in ("p1", "citizen", "party_1", "1"):
        number = 1
    elif lowered.startswith("party_p") and lowered[7:].isdigit():
        number = int(lowered[7:])
    elif lowered.startswith("party_") and lowered[6:].isdigit():
        number = int(lowered[6:])
    elif lowered.startswith("p") and lowered[1:].isdigit():
        number = int(lowered[1:])
    elif lowered.isdigit():
        number = int(lowered)
    if number == 1:
        for item in ("p1", "party_1", "citizen"):
            if item not in aliases:
                aliases.append(item)
    elif number >= 2:
        for item in (f"p{number}", f"party_{number}", f"party_p{number}"):
            if item not in aliases:
                aliases.append(item)
    return tuple(aliases)


def _party_stamp_aliases(pad: str) -> tuple[str, ...]:
    """أعد مرادفات الطرف من الوحدة المحدّثة، أو من الاحتياطي إذا غاب الاسم."""
    getter = getattr(khafar_secugen, "party_stamp_aliases", None)
    if not callable(getter):
        try:
            globals()["khafar_secugen"] = importlib.reload(khafar_secugen)
        except Exception:
            getter = None
        else:
            getter = getattr(khafar_secugen, "party_stamp_aliases", None)
    if callable(getter):
        try:
            aliases = tuple(str(item) for item in (getter(pad) or ()) if str(item).strip())
        except Exception:
            aliases = ()
        if aliases:
            return aliases
    return _fallback_party_stamp_aliases(pad)


def _session_party_mark(form_id: str, pad: str) -> str:
    """اقرأ ختم طرف واحد من مفتاحه المستقل دون خلطه بختم طرف آخر."""
    pad = str(pad or "").strip()
    party = dict(st.session_state.get("party_stamps") or {})
    live = dict(st.session_state.get("live_sig_pads") or {})
    keys = [khafar_secugen.party_capture_state_key(form_id, pad)]
    legacy = khafar_secugen.party_capture_legacy_state_key(form_id, pad)
    if legacy:
        keys.append(legacy)
    candidates = [
        party.get(pad),
        live.get(pad),
        *[st.session_state.get(key) for key in keys],
    ]
    for alias in _party_stamp_aliases(pad):
        candidates.extend([party.get(alias), live.get(alias)])
    for item in candidates:
        text = str(item or "").strip()
        if text:
            return text
    if _is_primary_party_pad(pad):
        return (
            str(st.session_state.get("citizen_stamp_b64") or "").strip()
            or str(st.session_state.get("citizen_sig_b64") or "").strip()
            or str(party.get("party_1") or party.get("p1") or party.get("citizen") or "").strip()
            or str(live.get("party_1") or live.get("p1") or live.get("citizen") or "").strip()
        )
    return ""


def _sync_party_marks_from_pads(form_id: str, values: dict | None) -> None:
    """ثبّت ختم كل طرف في مفتاحه قبل الاعتماد اعتماداً على قيمة اللوحة المباشرة."""
    signers = _waiver_signers(form_id, values or {}) or [{"pad": "party_1"}]
    party = dict(st.session_state.get("party_stamps") or {})
    live = dict(st.session_state.get("live_sig_pads") or {})
    for signer in signers:
        pad = str(signer.get("pad") or "party_1")
        mark = _session_party_mark(form_id, pad)
        if not mark:
            continue
        for alias in _party_stamp_aliases(pad) or (pad,):
            party[alias] = mark
            live[alias] = mark
        st.session_state[khafar_secugen.party_capture_state_key(form_id, pad)] = mark
        legacy_sync = khafar_secugen.party_capture_legacy_state_key(form_id, pad)
        if legacy_sync:
            st.session_state[legacy_sync] = mark
        if _is_primary_party_pad(pad):
            st.session_state.citizen_stamp_b64 = mark
            st.session_state.citizen_sig_b64 = mark
    st.session_state.party_stamps = party
    st.session_state.live_sig_pads = live


def _party_auth_marks_ready(form_id: str, values: dict | None) -> bool:
    """هل وُجدت بصمة أو توقيع لكل طرف مطلوب من مفتاحه المستقل؟"""
    return not _party_auth_missing_labels(form_id, values)


def _party_signer_label(signer: dict, index: int) -> str:
    label = str(signer.get("label") or signer.get("header") or "").strip()
    if label:
        return label.replace("توقيع ", "").replace("وبصمة ", "").strip() or label
    pad = str(signer.get("pad") or "")
    if pad.startswith("p") and pad[1:].isdigit():
        ordinal_index = int(pad[1:])
        if 0 < ordinal_index < len(_PARTY_ORDINALS):
            return f"الطرف {_PARTY_ORDINALS[ordinal_index]}"
    name = str(signer.get("name") or "").strip()
    return name or f"الطرف {index}"


def _party_auth_missing_labels(form_id: str, values: dict | None) -> list[str]:
    """أسماء الأطراف التي لم يصل ختمها إلى مفتاح الجلسة الذي يفحصه الاعتماد."""
    if _form_is_officer_led_archive(form_id):
        return []
    signers = _waiver_signers(form_id, values or {}) or [{"pad": "party_1", "label": "الطرف المعني"}]
    missing: list[str] = []
    for index, signer in enumerate(signers, start=1):
        pad = str(signer.get("pad") or "party_1")
        if not _session_party_mark(form_id, pad):
            missing.append(_party_signer_label(signer, index))
    return missing


def collect_signatures_map(rec: dict | None = None, *, include_session: bool = True) -> dict:
    """يجمع كل تواقيع الأطراف من السجل و/أو session_state كقاموس pad_id → Base64."""
    out: dict[str, str] = {}

    def _put(key: str, raw) -> None:
        b64 = strip_signature_data_url(raw)
        if key and b64:
            out[str(key)] = b64

    rec = rec or {}
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
    sources = [
        rec.get("party_stamps"),
        rec.get("live_sig_pads"),
        fields.get("__party_stamps") if isinstance(fields, dict) else None,
        fields.get("__live_sig_pads") if isinstance(fields, dict) else None,
    ]
    if include_session and hasattr(st, "session_state"):
        sources.extend([
            st.session_state.get("party_stamps"),
            st.session_state.get("live_sig_pads"),
        ])
    for src in sources:
        if isinstance(src, dict):
            for k, v in src.items():
                _put(str(k), v)
    if isinstance(fields, dict):
        for k, v in fields.items():
            if str(k).startswith("__sig_") and v:
                _put(str(k)[6:], v)
    raw_json = rec.get("signatures_json")
    if isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    _put(str(k), v)
        except Exception:
            pass
    elif isinstance(raw_json, dict):
        for k, v in raw_json.items():
            _put(str(k), v)
    _put("citizen", rec.get("citizen_stamp_b64") or "")
    _put("officer", rec.get("officer_stamp_b64") or "")
    _put("duty", rec.get("duty_stamp_b64") or "")
    if include_session and hasattr(st, "session_state"):
        _put("citizen", st.session_state.get("citizen_stamp_b64"))
        _put("officer", st.session_state.get("officer_stamp_b64"))
        _put("duty", st.session_state.get("duty_stamp_b64"))
    receiver = _first_visible_stamp_b64(
        out.get("citizen"),
        out.get("p1"),
        out.get("party_1"),
    )
    if not receiver and not any(
        str(out.get(key) or "").strip()
        for key in out
        if key not in ("officer", "duty", "guarantor", "citizen", "p1", "party_1")
    ):
        receiver = _first_visible_stamp_b64(out.get("guarantor"))
    if receiver and _stamp_b64_visible_pixels(out.get("citizen") or "") < 40:
        out["citizen"] = receiver
    return out


def embed_signatures_in_html(html: str, signatures: dict | None) -> str:
    """يدمج صور التواقيع Base64 داخل خانات slot_* في HTML المحفوظ/المعاينة."""
    if not html or not signatures:
        return html or ""
    style = (
        "max-height:48px; max-width:95%; object-fit:contain; "
        "display:block; margin:4px auto 0;"
    )
    out = html
    # مرادفات شائعة: citizen ↔ p1 / guarantor في بعض النماذج
    aliases = dict(signatures)
    receiver = _first_visible_stamp_b64(
        aliases.get("citizen"),
        aliases.get("p1"),
        aliases.get("party_1"),
        aliases.get("guarantor"),
    )
    if receiver and _stamp_b64_visible_pixels(aliases.get("citizen") or "") < 40:
        aliases["citizen"] = receiver
    if aliases.get("p1") and not aliases.get("citizen"):
        aliases["citizen"] = aliases["p1"]
    if aliases.get("citizen") and not aliases.get("p1"):
        aliases["p1"] = aliases["citizen"]
    if aliases.get("guarantor") and not aliases.get("citizen"):
        aliases.setdefault("citizen", aliases["guarantor"])
    for pad, raw in aliases.items():
        b64 = strip_signature_data_url(raw)
        if not b64:
            continue
        pad_key = str(pad).strip()
        if pad_key in ("officer", "duty"):
            # تُحقن أيضاً في خاناتها الرسمية
            pass
        slot_id = pad_key if pad_key.startswith("slot_") else f"slot_{pad_key}"
        b64 = _prepare_print_slot_b64(b64, slot_id) or b64
        img = (
            f'<img id="{slot_id}" class="sig-slot-img" '
            f'src="data:image/png;base64,{b64}" style="{style}" />'
        )
        pattern = rf'<img[^>]*\bid=["\']{re.escape(slot_id)}["\'][^>]*>'
        if re.search(pattern, out, flags=re.I):
            out = re.sub(pattern, img, out, count=1, flags=re.I)
    return out


def _default_manager_settings() -> dict:
    return {
        "manager_name": "",
        "manager_title": DEFAULT_MANAGER_TITLE,
        "manager_sig_b64": "",
        "auto_insert": True,
        "updated_at": "",
        "display_name": DEFAULT_MANAGER_TITLE,
    }


def _manager_sig_from_secrets() -> dict:
    """نسخة دائمة من secrets لا تُمسح عند إعادة تشغيل Streamlit Cloud."""
    out = {}
    try:
        b64 = str(st.secrets.get("MANAGER_SIGNATURE_B64", "") or "").strip()
    except Exception:
        b64 = ""
    if b64:
        if b64.startswith("data:"):
            b64 = b64.split(",", 1)[-1]
        out["manager_sig_b64"] = b64
    try:
        name = str(st.secrets.get("MANAGER_NAME", "") or "").strip()
    except Exception:
        name = ""
    try:
        title = str(st.secrets.get("MANAGER_TITLE", "") or "").strip()
    except Exception:
        title = ""
    if name:
        out["manager_name"] = name
    if title:
        out["manager_title"] = title
    return out


def _read_manager_sig_png_file() -> str:
    try:
        if not os.path.exists(MANAGER_SIG_PNG):
            return ""
        with open(MANAGER_SIG_PNG, "rb") as fh:
            raw = fh.read()
        if not raw:
            return ""
        return base64.b64encode(raw).decode("utf-8")
    except Exception:
        return ""


def get_manager_signature_settings() -> dict:
    """اقرأ توقيع المدير: SQLite → ملف JSON/PNG → st.secrets (دائم)."""
    out = _default_manager_settings()
    try:
        conn = db_connect()
        row = conn.execute(
            "SELECT manager_name, manager_title, manager_sig_b64, auto_insert, updated_at "
            "FROM manager_settings WHERE id=1"
        ).fetchone()
        conn.close()
        if row:
            out["manager_name"] = str(row[0] or "")
            out["manager_title"] = str(row[1] or DEFAULT_MANAGER_TITLE) or DEFAULT_MANAGER_TITLE
            out["manager_sig_b64"] = str(row[2] or "")
            out["auto_insert"] = bool(int(row[3] if row[3] is not None else 1))
            out["updated_at"] = str(row[4] or "")
    except Exception:
        pass

    if not out["manager_sig_b64"]:
        try:
            if os.path.exists(MANAGER_SIG_BACKUP):
                with open(MANAGER_SIG_BACKUP, "r", encoding="utf-8") as fh:
                    backup = json.load(fh)
                if isinstance(backup, dict) and backup.get("manager_sig_b64"):
                    out["manager_name"] = str(backup.get("manager_name") or out["manager_name"])
                    out["manager_title"] = str(backup.get("manager_title") or out["manager_title"]) or DEFAULT_MANAGER_TITLE
                    out["manager_sig_b64"] = str(backup.get("manager_sig_b64") or "")
                    out["auto_insert"] = bool(backup.get("auto_insert", out["auto_insert"]))
                    out["updated_at"] = str(backup.get("updated_at") or out["updated_at"])
                    save_manager_signature_settings(
                        out["manager_name"],
                        out["manager_title"],
                        out["manager_sig_b64"],
                        out["auto_insert"],
                        write_backup=False,
                    )
        except Exception:
            pass

    if not out["manager_sig_b64"]:
        png_b64 = _read_manager_sig_png_file()
        if png_b64:
            out["manager_sig_b64"] = png_b64
            try:
                save_manager_signature_settings(
                    out["manager_name"],
                    out["manager_title"],
                    png_b64,
                    out["auto_insert"],
                    write_backup=True,
                )
            except Exception:
                pass

    if not out["manager_sig_b64"]:
        secrets_data = _manager_sig_from_secrets()
        if secrets_data.get("manager_sig_b64"):
            out["manager_name"] = str(secrets_data.get("manager_name") or out["manager_name"])
            out["manager_title"] = str(secrets_data.get("manager_title") or out["manager_title"]) or DEFAULT_MANAGER_TITLE
            out["manager_sig_b64"] = str(secrets_data.get("manager_sig_b64") or "")
            out["updated_at"] = out.get("updated_at") or "from secrets"
            try:
                save_manager_signature_settings(
                    out["manager_name"],
                    out["manager_title"],
                    out["manager_sig_b64"],
                    out["auto_insert"],
                    write_backup=True,
                )
            except Exception:
                pass
    else:
        # املأ الاسم/المسمى من secrets إن كانا فارغين محلياً
        secrets_data = _manager_sig_from_secrets()
        if not out["manager_name"] and secrets_data.get("manager_name"):
            out["manager_name"] = secrets_data["manager_name"]
        if (not out["manager_title"] or out["manager_title"] == DEFAULT_MANAGER_TITLE) and secrets_data.get("manager_title"):
            out["manager_title"] = secrets_data["manager_title"]

    # تنظيف المستطيل الأزرق التالف أو تعزيز التوقيع الباهت بأمان
    raw_sig = str(out.get("manager_sig_b64") or "").strip()
    if raw_sig and _signature_is_solid_blue_blob(raw_sig):
        out["manager_sig_b64"] = ""
        try:
            save_manager_signature_settings(
                out.get("manager_name", ""),
                out.get("manager_title", DEFAULT_MANAGER_TITLE),
                "",
                bool(out.get("auto_insert", True)),
                write_backup=True,
            )
        except Exception:
            pass
        st.session_state.pop("manager_stamp_b64", None)
    elif raw_sig:
        cleaned_now = enhance_manager_signature_b64(raw_sig)
        if cleaned_now:
            out["manager_sig_b64"] = cleaned_now
            if cleaned_now != strip_signature_data_url(raw_sig):
                try:
                    save_manager_signature_settings(
                        out.get("manager_name", ""),
                        out.get("manager_title", DEFAULT_MANAGER_TITLE),
                        cleaned_now,
                        bool(out.get("auto_insert", True)),
                        write_backup=True,
                    )
                except Exception:
                    pass
        else:
            out["manager_sig_b64"] = ""

    name = (out["manager_name"] or "").strip()
    title = (out["manager_title"] or DEFAULT_MANAGER_TITLE).strip()
    out["display_name"] = f"{name} — {title}".strip(" —") if name else title
    return out


def _signature_has_dark_or_teal_bg(raw_b64: str) -> bool:
    """يكشف الخلفية الكحلية/الداكنة في التوقيع المحفوظ سابقاً لإعادة تنظيفه مرة واحدة."""
    payload = str(raw_b64 or "").strip()
    if not payload:
        return False
    if payload.startswith("data:"):
        payload = payload.split(",", 1)[-1]
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload))).convert("RGBA")
        img.thumbnail((160, 80), Image.Resampling.NEAREST)
        pixels = list(img.getdata())
        if not pixels:
            return False
        darkish = 0
        for r, g, b, a in pixels:
            if a < 40:
                # شفافية فوق واجهة داكنة تظهر كحليّة في المعاينة
                darkish += 1
                continue
            if r < 90 and g < 120 and b < 160:
                darkish += 1
            elif r < 60 and g < 90 and b > 80:
                darkish += 1
        return (darkish / max(len(pixels), 1)) > 0.12
    except Exception:
        return True


def _write_manager_sig_backup(data: dict) -> None:
    payload = {
        "manager_name": str(data.get("manager_name") or ""),
        "manager_title": str(data.get("manager_title") or DEFAULT_MANAGER_TITLE),
        "manager_sig_b64": str(data.get("manager_sig_b64") or ""),
        "auto_insert": bool(data.get("auto_insert", True)),
        "updated_at": str(data.get("updated_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    }
    with open(MANAGER_SIG_BACKUP, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    # ملف PNG ثابت على السيرفر لاستعادة سريعة
    try:
        raw_b64 = str(payload.get("manager_sig_b64") or "").strip()
        if raw_b64:
            if raw_b64.startswith("data:"):
                raw_b64 = raw_b64.split(",", 1)[-1]
            with open(MANAGER_SIG_PNG, "wb") as fh:
                fh.write(base64.b64decode(raw_b64))
        elif os.path.exists(MANAGER_SIG_PNG):
            os.remove(MANAGER_SIG_PNG)
    except Exception:
        pass


def save_manager_signature_settings(
    manager_name: str,
    manager_title: str,
    manager_sig_b64: str,
    auto_insert: bool = True,
    write_backup: bool = True,
) -> dict:
    cleaned_sig = enhance_manager_signature_b64(manager_sig_b64) if manager_sig_b64 else ""
    if manager_sig_b64 and not cleaned_sig:
        cleaned_sig = strip_signature_data_url(manager_sig_b64)[:350000]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    name = str(manager_name or "")[:180]
    title = str(manager_title or DEFAULT_MANAGER_TITLE)[:180] or DEFAULT_MANAGER_TITLE
    conn = db_connect()
    conn.execute(
        """
        INSERT INTO manager_settings (id, manager_name, manager_title, manager_sig_b64, auto_insert, updated_at)
        VALUES (1, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            manager_name=excluded.manager_name,
            manager_title=excluded.manager_title,
            manager_sig_b64=excluded.manager_sig_b64,
            auto_insert=excluded.auto_insert,
            updated_at=excluded.updated_at
        """,
        (name, title, cleaned_sig[:350000], 1 if auto_insert else 0, now),
    )
    conn.commit()
    conn.close()
    data = {
        "manager_name": name,
        "manager_title": title,
        "manager_sig_b64": cleaned_sig,
        "auto_insert": bool(auto_insert),
        "updated_at": now,
    }
    if write_backup:
        try:
            _write_manager_sig_backup(data)
        except Exception:
            pass
    try:
        khafar_cloud_vault.trigger_vault_backup(immediate=True)
    except Exception:
        pass
    data["display_name"] = f"{name} — {title}".strip(" —") if name.strip() else title
    return data


def ingest_manager_signature_bytes(
    raw_bytes: bytes,
    manager_name: str,
    manager_title: str,
    auto_insert: bool = True,
) -> dict:
    """اعتماد توقيع من ملف مرفوع مباشرة إلى SQLite + الملفات الثابتة."""
    if not raw_bytes:
        raise ValueError("ملف التوقيع فارغ")
    b64 = base64.b64encode(raw_bytes).decode("utf-8")
    return save_manager_signature_settings(
        manager_name,
        manager_title or DEFAULT_MANAGER_TITLE,
        b64,
        auto_insert=auto_insert,
    )


def manager_secrets_snippet(data: dict | None = None) -> str:
    cfg = data or get_manager_signature_settings()
    b64 = str(cfg.get("manager_sig_b64") or "").strip()
    name = str(cfg.get("manager_name") or "").replace('"', '\\"')
    title = str(cfg.get("manager_title") or DEFAULT_MANAGER_TITLE).replace('"', '\\"')
    return (
        "# ألصق هذا في Streamlit Secrets مرة واحدة للأبد\n"
        f'MANAGER_PIN = "{_manager_pin()}"\n'
        f'MANAGER_NAME = "{name}"\n'
        f'MANAGER_TITLE = "{title}"\n'
        f'MANAGER_SIGNATURE_B64 = """{b64}"""\n'
    )


def export_manager_signature_backup_bytes() -> bytes:
    data = get_manager_signature_settings()
    payload = {
        "manager_name": data.get("manager_name", ""),
        "manager_title": data.get("manager_title", DEFAULT_MANAGER_TITLE),
        "manager_sig_b64": data.get("manager_sig_b64", ""),
        "auto_insert": bool(data.get("auto_insert", True)),
        "updated_at": data.get("updated_at", ""),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def import_manager_signature_backup(raw: bytes | str) -> dict:
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="ignore")
    else:
        text = str(raw or "")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("ملف النسخة الاحتياطية غير صالح")
    return save_manager_signature_settings(
        str(data.get("manager_name") or ""),
        str(data.get("manager_title") or DEFAULT_MANAGER_TITLE),
        str(data.get("manager_sig_b64") or ""),
        bool(data.get("auto_insert", True)),
    )


def manager_auto_signature_active() -> tuple[bool, dict]:
    mgr = get_manager_signature_settings()
    active = bool(mgr.get("auto_insert")) and bool(str(mgr.get("manager_sig_b64") or "").strip())
    return active, mgr


def device_hash_for(uid: str) -> str:
    return hashlib.sha256(uid.encode("utf-8")).hexdigest()


def read_request_cookie(name: str) -> str:
    try:
        cookies = st.context.cookies
    except Exception:
        return ""
    if not cookies:
        return ""
    try:
        value = cookies.get(name, "")
    except Exception:
        return ""
    return str(value or "").strip().strip('"')


def read_device_uid() -> str:
    uid = read_request_cookie(DEVICE_COOKIE)
    return uid if _UUID4_RE.match(uid) else ""


def ensure_device_identity(*, allow_new: bool = True) -> tuple[str, str]:
    """ يضمن وجود معرّف جهاز: كوكي، ثم ?duid=، ثم ما استُرجع من المتصفح.
    لا يُولَّد معرّف عشوائي جديد قبل اكتمال قراءة khafar_device_sync إلا إذا allow_new.
    """
    cookie_uid = read_device_uid()
    if cookie_uid:
        st.session_state["device_uid"] = cookie_uid
        st.session_state.pop("device_uid_pending", None)
        hashed = device_hash_for(cookie_uid)
        st.session_state["device_hash"] = hashed
        return cookie_uid, hashed

    # مسار مساند للآيفون عندما تكون الكوكيز فارغة داخل iframe / ITP
    try:
        # === KHAFAR_EARLY_QP_STASH ===
        for _qp_k, _ss_k in (('kh_nav', '_kh_stash_nav'), ('kh_cat', '_kh_stash_cat'), ('kh_tool', '_kh_stash_tool'), ('kh_form', '_kh_stash_form')):
            _qp_v = str(st.query_params.get(_qp_k) or '').strip()
            if _qp_v:
                st.session_state[_ss_k] = _qp_v
        # === END_KHAFAR_EARLY_QP_STASH ===
        q_uid = str(st.query_params.get("duid") or "").strip()
    except Exception:
        q_uid = ""
    if q_uid and _UUID4_RE.match(q_uid):
        st.session_state["device_uid"] = q_uid
        st.session_state["device_uid_pending"] = q_uid
        hashed = device_hash_for(q_uid)
        st.session_state["device_hash"] = hashed
        return q_uid, hashed

    synced = str(st.session_state.get("_kh_device_sync_uid") or "").strip()
    if synced and _UUID4_RE.match(synced):
        st.session_state["device_uid"] = synced
        st.session_state["device_uid_pending"] = synced
        hashed = device_hash_for(synced)
        st.session_state["device_hash"] = hashed
        return synced, hashed

    pending = str(
        st.session_state.get("device_uid_pending")
        or st.session_state.get("device_uid")
        or ""
    ).strip()
    if pending and _UUID4_RE.match(pending):
        st.session_state["device_uid"] = pending
        hashed = device_hash_for(pending)
        st.session_state["device_hash"] = hashed
        return pending, hashed

    if not allow_new:
        st.session_state["device_uid"] = ""
        st.session_state["device_hash"] = ""
        return "", ""

    pending = str(uuid.uuid4())
    st.session_state["device_uid_pending"] = pending
    st.session_state["device_uid"] = pending
    hashed = device_hash_for(pending)
    st.session_state["device_hash"] = hashed
    return pending, hashed


def _device_sync_payload(uid: str, shift_data: dict | None) -> dict:
    cleaned = _clean_shift(shift_data or {})
    return {
        "duid": str(uid or ""),
        "dept_name": cleaned.get("dept_name") or "قسم مرور العارضة",
        "officer_rank": cleaned.get("officer_rank") or "",
        "officer_name": cleaned.get("officer_name") or "",
        "duty_rank": cleaned.get("duty_rank") or "",
        "duty_name": cleaned.get("duty_name") or "",
        "default_gps": cleaned.get("default_gps") or "",
        DUTY_SIG_KEY: cleaned.get(DUTY_SIG_KEY) or "",
    }


def _bump_device_sync_nonce() -> None:
    st.session_state["_kh_device_sync_nonce"] = int(st.session_state.get("_kh_device_sync_nonce") or 0) + 1


def _adopt_device_sync_result(val) -> str:
    """يسترجع duid والاسم والتوقيع من مخزن المتصفح إلى الجلسة وdevice_shifts."""
    if not isinstance(val, dict) or not val.get("ready"):
        return ""
    uid = str(val.get("duid") or "").strip()
    if not uid or not _UUID4_RE.match(uid):
        return ""
    st.session_state["device_uid"] = uid
    st.session_state["device_uid_pending"] = uid
    st.session_state["_kh_device_sync_uid"] = uid
    hashed = device_hash_for(uid)
    st.session_state["device_hash"] = hashed
    incoming = {
        "dept_name": val.get("dept_name") or "قسم مرور العارضة",
        "officer_rank": val.get("officer_rank") or "مستلم الخفر المناوب",
        "officer_name": val.get("officer_name") or "",
        "duty_rank": val.get("duty_rank") or "وحدة الحوادث",
        "duty_name": val.get("duty_name") or "",
        "default_gps": val.get("default_gps") or "",
        DUTY_SIG_KEY: str(val.get(DUTY_SIG_KEY) or "").strip(),
    }
    current = get_device_shift(hashed) if device_shift_exists(hashed) else _blank_shift()
    merged = dict(current)
    for key in ("officer_rank", "officer_name", "duty_rank", "duty_name", "default_gps"):
        if str(incoming.get(key) or "").strip() and not str(merged.get(key) or "").strip():
            merged[key] = incoming[key]
        elif str(incoming.get(key) or "").strip() and key in ("officer_name", "duty_name"):
            merged[key] = incoming[key]
    sig = str(incoming.get(DUTY_SIG_KEY) or "").strip()
    if sig:
        merged[DUTY_SIG_KEY] = sig
        st.session_state[DUTY_SIG_KEY] = sig
    if hashed and (not device_shift_exists(hashed) or str(merged.get("officer_name") or "").strip() or sig):
        save_device_shift(hashed, merged)
    return uid


def _persist_officer_device_profile(
    *,
    officer_name: str,
    duty_name: str,
    officer_rank: str,
    duty_rank: str,
    signature_b64: str = "",
    gps: str = "",
) -> str:
    """يحفظ الاسم والمرافق والتوقيع معاً في device_shifts ويطلب كتابة مخزن المتصفح."""
    _, hash_now = ensure_device_identity()
    sig = str(signature_b64 or st.session_state.get(DUTY_SIG_KEY) or "").strip()
    payload = {
        "dept_name": "قسم مرور العارضة",
        "officer_rank": officer_rank or "مستلم الخفر المناوب",
        "officer_name": officer_name or "",
        "duty_rank": duty_rank or "وحدة الحوادث",
        "duty_name": duty_name or "",
        "default_gps": gps or "",
        DUTY_SIG_KEY: sig,
    }
    if hash_now:
        save_device_shift(hash_now, payload)
        if sig:
            remember_personal_signature(sig)
            persist_device_signature(hash_now, sig)
    _bump_device_sync_nonce()
    return hash_now


def get_device_shift(device_hash: str) -> dict:
    if not device_hash:
        return _blank_shift()
    sig_ready = bool(st.session_state.get("_kh_device_sig_bootstrapped"))
    cols = "dept_name, officer_rank, officer_name, duty_rank, duty_name, default_gps"
    if not sig_ready:
        cols += ", duty_sig_b64"
    conn = db_connect()
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        f"SELECT {cols} FROM device_shifts WHERE device_hash=?",
        (device_hash,),
    ).fetchone()
    conn.close()
    if not row:
        return _blank_shift()
    cleaned = _clean_shift(dict(row))
    if sig_ready:
        cleaned[DUTY_SIG_KEY] = str(st.session_state.get(DUTY_SIG_KEY) or "")
    return cleaned


def persist_device_signature(device_hash: str, signature_b64: str) -> None:
    """يكتب توقيع هذا الجهاز في SQLite المحلي فقط. لا يرفع ولا يسحب من GitHub."""
    if not device_hash:
        return
    payload = str(signature_b64 or "")[:250000]
    conn = db_connect()
    found = conn.execute(
        "SELECT 1 FROM device_shifts WHERE device_hash=?",
        (device_hash,),
    ).fetchone()
    if found:
        conn.execute(
            "UPDATE device_shifts SET duty_sig_b64=? WHERE device_hash=?",
            (payload, device_hash),
        )
    else:
        conn.execute(
            """INSERT INTO device_shifts (
                device_hash, dept_name, officer_rank, officer_name, duty_rank, duty_name, default_gps, duty_sig_b64
            ) VALUES (?, 'قسم مرور العارضة', 'مستلم الخفر المناوب', '', 'وحدة الحوادث', '', '', ?)""",
            (device_hash, payload),
        )
    conn.commit()
    conn.close()


def remember_personal_signature(payload: str) -> str:
    """Write-through: التوقيع يصبح مرئياً للنماذج في نفس الدورة عبر session_state."""
    text = str(payload or "").strip()
    st.session_state[DUTY_SIG_KEY] = text
    st.session_state["_duty_sig_draft"] = ""
    st.session_state["_duty_sig_editing"] = False
    st.session_state["_kh_device_sig_bootstrapped"] = True
    mode = str(st.session_state.get("officer_auth_mode") or "")
    if (not mode) or ("محفوظ" in mode) or (not str(st.session_state.get("officer_stamp_b64") or "").strip()):
        st.session_state["officer_stamp_b64"] = text
    return text


def device_shift_exists(device_hash: str) -> bool:
    if not device_hash:
        return False
    conn = db_connect()
    found = conn.execute("SELECT 1 FROM device_shifts WHERE device_hash=?", (device_hash,)).fetchone()
    conn.close()
    return bool(found)


def save_device_shift(device_hash: str, data: dict) -> dict:
    cleaned = _clean_shift(data)
    if not device_hash:
        return cleaned
    conn = db_connect()
    conn.execute("""
        INSERT INTO device_shifts (
            device_hash, dept_name, officer_rank, officer_name, duty_rank, duty_name, default_gps, duty_sig_b64
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(device_hash) DO UPDATE SET
            dept_name=excluded.dept_name,
            officer_rank=excluded.officer_rank,
            officer_name=excluded.officer_name,
            duty_rank=excluded.duty_rank,
            duty_name=excluded.duty_name,
            default_gps=excluded.default_gps,
            duty_sig_b64=excluded.duty_sig_b64
    """, (
        device_hash, cleaned["dept_name"], cleaned["officer_rank"], cleaned["officer_name"],
        cleaned["duty_rank"], cleaned["duty_name"], cleaned["default_gps"], cleaned.get(DUTY_SIG_KEY, ""),
    ))
    conn.commit()
    conn.close()
    try:
        khafar_cloud_vault.trigger_vault_backup(immediate=True)
    except Exception:
        pass
    return cleaned


def clear_device_shift(device_hash: str) -> None:
    if not device_hash:
        return
    conn = db_connect()
    conn.execute("DELETE FROM device_shifts WHERE device_hash=?", (device_hash,))
    conn.commit()
    conn.close()


def shift_from_cookie() -> dict | None:
    raw = read_request_cookie(SHIFT_COOKIE)
    if not raw:
        return None
    parsed = None
    try:
        parsed = json.loads(raw)
    except Exception:
        try:
            from urllib.parse import unquote
            parsed = json.loads(unquote(raw))
        except Exception:
            return None
    return _clean_shift(parsed) if isinstance(parsed, dict) else None


_LIVE_GPS_PAIR = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
_DISPLAY_GPS = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*°\s*([NSns])\s*,\s*(\d+(?:\.\d+)?)\s*°\s*([EWew])\s*$"
)


def format_live_gps(lat: float, lng: float) -> str:
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError("gps out of range")
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lng >= 0 else "W"
    return f"{abs(lat):.5f}° {ns}, {abs(lng):.5f}° {ew}"


def signed_gps_pair(text: str) -> tuple[float, float] | None:
    raw = normalize_western_digits(str(text or "")).strip()
    raw = raw.replace("\u2212", "-").replace("٫", ".")
    live = _LIVE_GPS_PAIR.match(raw)
    if live:
        lat, lng = float(live.group(1)), float(live.group(2))
    else:
        shown = _DISPLAY_GPS.match(raw)
        if not shown:
            return None
        lat = float(shown.group(1)) * (1 if shown.group(2).upper() == "N" else -1)
        lng = float(shown.group(3)) * (1 if shown.group(4).upper() == "E" else -1)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None
    return lat, lng


def google_maps_url(text: str) -> str:
    pair = signed_gps_pair(text)
    if not pair:
        return ""
    lat, lng = pair
    return f"https://www.google.com/maps?q={lat:.5f},{lng:.5f}"


def update_default_gps(device_hash: str, gps: str) -> None:
    current = get_device_shift(device_hash)
    current["default_gps"] = gps
    save_device_shift(device_hash, current)


def parse_gps_paste(text: str) -> tuple[float, float] | None:
    """يستخرج خط العرض والطول من رابط Google Maps أو إحداثيات خام، مع الأرقام العربية/الهندية."""
    from urllib.parse import unquote

    raw = normalize_western_digits(str(text or "")).strip()
    if not raw:
        return None
    raw = unquote(unquote(raw.replace("+", " ")))
    for src, dst in (
        ("\u2212", "-"),
        ("٫", "."),
        ("،", ","),
        ("؛", ","),
        ("%2C", ","),
        ("%2c", ","),
        ("&amp;", "&"),
    ):
        raw = raw.replace(src, dst)
    raw = re.sub(r"\s+", " ", raw).strip()

    direct = signed_gps_pair(raw)
    if direct:
        return direct

    patterns = (
        r"[?&/#](?:q|ll|sll|center|query|daddr|saddr|destination)=(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        r"[?&]q=(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        r"/maps(?:/place|/search)?[^@\s]*@(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        r"@(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        r"!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)",
        r"destination=(-?\d+(?:\.\d+)?)(?:,|%2[Cc])(-?\d+(?:\.\d+)?)",
        r"(-?\d+(?:\.\d+)?)\s*°\s*([NSns])\s*,\s*(-?\d+(?:\.\d+)?)\s*°\s*([EWew])",
        r"(-?\d+(?:\.\d+)?)\s*[,/]\s*(-?\d+(?:\.\d+)?)",
    )
    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)
        if not match:
            continue
        try:
            if match.lastindex == 4:
                lat = float(match.group(1)) * (1 if match.group(2).upper() == "N" else -1)
                lng = float(match.group(3)) * (1 if match.group(4).upper() == "E" else -1)
            else:
                lat, lng = float(match.group(1)), float(match.group(2))
        except (ValueError, TypeError):
            continue
        if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
            return lat, lng
    return None


def _query_gps_pair() -> tuple[float, float] | None:
    lat_raw = normalize_western_digits(str(st.query_params.get("gps_lat") or "")).strip()
    lon_raw = normalize_western_digits(str(st.query_params.get("gps_lon") or "")).strip()
    if lat_raw and lon_raw:
        try:
            lat, lng = float(lat_raw), float(lon_raw)
            if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
                return lat, lng
        except ValueError:
            pass
    legacy = str(st.query_params.get("live_gps") or "").strip()
    if legacy:
        return signed_gps_pair(legacy)
    return None


def consume_live_gps_query(device_hash: str) -> None:
    pair = _query_gps_pair()
    if not pair:
        pair = signed_gps_pair(read_request_cookie("khafar_live_gps"))
    hash_now = device_hash or str(st.session_state.get("device_hash") or "").strip()
    auto_done_flag = str(st.query_params.get("gps_auto_done") or "").strip() in ("1", "true", "yes")
    if not auto_done_flag:
        auto_done_flag = read_request_cookie("khafar_gps_auto_done") in ("1", "true", "yes")
    if pair:
        formatted = format_live_gps(*pair)
        already = bool(st.session_state.get("gps_live_ok")) and str(st.session_state.get("gps_live_value") or "") == formatted
        st.session_state["gps_live_ok"] = True
        st.session_state["gps_live_value"] = formatted
        st.session_state["auto_gps_done"] = True
        if hash_now:
            if not already:
                update_default_gps(hash_now, formatted)
            st.session_state.pop("pending_live_gps", None)
        else:
            st.session_state["pending_live_gps"] = formatted
        if not already:
            st.session_state["gps_toast"] = formatted
    elif any(k in st.query_params for k in ("gps_lat", "gps_lon", "live_gps")):
        st.session_state["gps_toast_err"] = "تعذر قراءة إحداثي الموقع."
        st.session_state["auto_gps_done"] = True
    elif auto_done_flag:
        # رفض الصلاحية / انتهاء المهلة من المحاولة التلقائية — قفل بدون إحداثيات
        st.session_state["auto_gps_done"] = True
    if any(k in st.query_params for k in ("gps_lat", "gps_lon", "gps_ts", "live_gps", "gps_auto_done")):
        for key in ("gps_lat", "gps_lon", "gps_ts", "live_gps", "gps_auto_done"):
            st.query_params.pop(key, None)


def adopt_gps_bridge_result(val, device_hash: str) -> None:
    """يعتمد نتيجة الرصد القادمة من المتصفح دون إعادة تحميل الرابط."""
    if not isinstance(val, dict):
        return
    pair = signed_gps_pair(str(val.get("gps") or ""))
    hash_now = device_hash or str(st.session_state.get("device_hash") or "").strip()
    if pair:
        formatted = format_live_gps(*pair)
        already = bool(st.session_state.get("gps_live_ok")) and str(st.session_state.get("gps_live_value") or "") == formatted
        st.session_state["gps_live_ok"] = True
        st.session_state["gps_live_value"] = formatted
        st.session_state["auto_gps_done"] = True
        if hash_now and not already:
            update_default_gps(hash_now, formatted)
            st.session_state.pop("pending_live_gps", None)
        elif not hash_now:
            st.session_state["pending_live_gps"] = formatted
        if not already:
            st.session_state["gps_toast"] = formatted
        return
    if val.get("fail") or val.get("auto_done"):
        if not st.session_state.get("gps_live_ok"):
            st.session_state["auto_gps_done"] = True


def gps_header_line(coords: str) -> str:
    safe = html.escape(str(coords or "—"))
    maps = google_maps_url(coords)
    if not maps:
        return f"<p>إحداثيات الموقع: {safe}</p>"
    href = html.escape(maps, quote=True)
    return (
        f"<p>إحداثيات الموقع: {safe} "
        f"<a class='no-print' href='{href}' target='_blank' rel='noopener noreferrer' "
        f"style='font-size:11.5px; font-weight:600; color:#000000; margin-right:6px;'>خرائط</a></p>"
    )


def doc_exists_in_archive(doc_no: str, device_hash: str = "", form_id: str = "") -> bool:
    """هل الرقم المرجعي (ونوع النموذج إن حُدّد) محفوظ وحيّ في الأرشيف؟"""
    ref = str(doc_no or "").strip()
    if not ref:
        return False
    conn = db_connect()
    try:
        try:
            del_idx = khafar_cloud_vault._deleted_index_from_conn(conn)
        except Exception:
            del_idx = {"docs": set(), "ids": set(), "vhs": set()}
        fid = str(form_id or "").strip()
        if fid:
            rows = conn.execute(
                "SELECT id, doc_no, verify_hash FROM records WHERE doc_no=? AND COALESCE(form_id,'')=?",
                (ref, fid),
            ).fetchall()
        elif device_hash:
            rows = conn.execute(
                "SELECT id, doc_no, verify_hash FROM records WHERE device_hash=? AND doc_no=?",
                (device_hash, ref),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, doc_no, verify_hash FROM records WHERE doc_no=?",
                (ref,),
            ).fetchall()
        for r in rows:
            if not khafar_cloud_vault._row_is_deleted({"id": r[0], "doc_no": r[1], "verify_hash": r[2]}, del_idx):
                return True
        return False
    finally:
        conn.close()


def _archive_safe_text(value, fallback: str = "-") -> str:
    """قيمة نصية آمنة للأرشيف/البحث — لا None ولا سلسلة 'None'."""
    if isinstance(value, (list, tuple, set)):
        value = display_choice(value)
    text = str(value if value is not None else "").strip()
    if not text or text.lower() == "none":
        return fallback
    return text


def _pure_archive_ref(value) -> str:
    """اعرض الرقم المرجعي أرقاماً فقط عند وجود بادئة إنجليزية."""
    text = _archive_safe_text(value, "")
    if not text:
        return ""
    if re.search(r"(?i)(KH-OFF-|KH-|PB-A-)", text) or re.search(r"[A-Za-z]", text):
        digits = re.sub(r"\D+", "", text)
        return digits or text
    return text


def _bind_offline_officer_identity(rec: dict | None) -> dict:
    """اربط رتبة رجل المرور واسمه بمفاتيح قوالب A4 وقوالب السير."""
    out = dict(rec or {})
    fields = _record_fields_map(out)
    if not isinstance(fields, dict):
        fields = {}
    rank = _archive_safe_text(
        fields.get("off_rank")
        or fields.get("officer_rank")
        or fields.get("sair_officer_rank")
        or out.get("officer_rank"),
        "",
    )
    name = _archive_safe_text(
        fields.get("off_name")
        or fields.get("officer_name")
        or fields.get("sair_officer_name")
        or out.get("officer_name"),
        "",
    )
    full = _archive_safe_text(out.get("officer_full"), "")
    if (not rank or not name) and "/" in full:
        left, right = [part.strip() for part in full.split("/", 1)]
        rank = rank or left
        name = name or right
    if rank:
        fields["off_rank"] = rank
        fields["officer_rank"] = rank
        fields["sair_officer_rank"] = rank
        out["officer_rank"] = rank
    if name:
        fields["off_name"] = name
        fields["officer_name"] = name
        fields["sair_officer_name"] = name
        out["officer_name"] = name
    bound_full = format_entity(rank, name) or full
    if bound_full:
        out["officer_full"] = bound_full
    out["fields"] = fields
    return out


def _normalize_archive_list_record(rec: dict | None) -> dict:
    """نظّف صف الأرشيف من None ومن البادئات الإنجليزية في الرقم المرجعي."""
    out = dict(rec or {})
    for key, value in list(out.items()):
        if value is None or str(value).strip() == "None":
            out[key] = ""
    raw_doc = _archive_safe_text(out.get("doc_no"), "")
    pure_doc = _pure_archive_ref(raw_doc)
    if pure_doc:
        out["doc_no_raw"] = raw_doc
        out["doc_no"] = pure_doc
    out["party_name"] = _archive_safe_text(out.get("party_name"), "غير محدد")
    out["party_id"] = _archive_safe_text(out.get("party_id"))
    out["plate_no"] = _archive_safe_text(out.get("plate_no"))
    out["form_title"] = _archive_safe_text(out.get("form_title"), out.get("form_id") or "وثيقة")
    out["category"] = _archive_safe_text(out.get("category"), "-")
    out["created_at"] = _archive_safe_text(out.get("created_at"))
    out["citizen_auth_mode"] = _archive_safe_text(out.get("citizen_auth_mode"), "-")
    out["verify_hash"] = _archive_safe_text(out.get("verify_hash"), "-")
    return out


_ARCHIVE_BLANK_TOKENS = {
    "",
    "-",
    "—",
    "–",
    "none",
    "null",
    "undefined",
    "................",
    "....................",
    "-- حدد الخيار بدقة --",
}
_FIELD_KEY_SYNONYMS = {
    "party_name": (
        "الاسم", "الاسم الرباعي", "الاسم الرباعي للمدلي بالأقوال", "اسم الطرف",
        "اسم المستلم", "اسم المقر", "party", "name",
    ),
    "party_id": (
        "الهوية", "رقم الهوية", "رقم الهوية / الإقامة", "رقم الإقامة", "هوية", "id_no", "nid",
    ),
    "party_phone": (
        "الجوال", "رقم الجوال", "جوال", "الهاتف", "رقم الهاتف", "phone", "mobile", "tel",
    ),
    "plate_no": (
        "المركبة", "رقم اللوحة", "اللوحة", "المركبة ورقم اللوحة", "المركبة ورقم اللوحة (إن وجدت)",
        "لوحة المركبة", "plate", "vehicle",
    ),
    "speaker_role": (
        "الصفة", "صفة المدلي بالأقوال", "صفة الطرف", "صفة المقر", "role",
    ),
    "driver_license_status": (
        "حالة رخصة القيادة", "حالة الرخصة", "رخصة القيادة", "license_status",
    ),
    "vehicle_plate_status": (
        "حالة لوحات المركبة", "حالة اللوحات", "حالة اللوحة", "plate_status",
    ),
    "insurance_status": (
        "حالة التأمين", "التأمين", "insurance",
    ),
    "insurance_company": (
        "شركة التأمين", "اسم شركة التأمين", "شركة", "bail_insurance_company",
    ),
    "insurance_policy": (
        "رقم وثيقة التأمين", "وثيقة التأمين", "رقم الوثيقة", "bail_insurance_policy",
    ),
    "lane_speed": (
        "المسار", "المسار والاتجاه والسرعة", "المسار والاتجاه والسرعة التقديرية قبل الحادث",
        "المسار والاتجاه والسرعة التقديرية قبل الحادث (اختياري للشاهد)",
    ),
    "statement_text": (
        "نص الإفادة", "نص الإفادة الميدانية الفورية", "الإفادة", "الأقوال", "statement",
    ),
    "receiver_role": ("صفة المستلم",),
    "party_role": ("صفة الطرف المقر", "صفة الطرف"),
    "fault_ratio": ("نسبة الخطأ", "نسبة الخطأ المعتمدة على المقر"),
    "fault_cause": ("سبب الخطأ", "المخالفة / السبب المباشر للحادث"),
    "other_party": ("الطرف الآخر", "بيانات الطرف الآخر ومركبته"),
    "incident_loc": ("موقع الحادث", "موقع الواقعة", "الموقع"),
    "incident_no": ("رقم الحادث", "رقم البلاغ", "رقم مرجعي", "الرقم المرجعي"),
}
_PROTECTED_ARCHIVE_COLS = (
    "citizen_stamp_b64",
    "officer_stamp_b64",
    "duty_stamp_b64",
    "signatures_json",
    "created_at",
    "gps_coords",
    "doc_no",
    "verify_hash",
)


def _is_blank_archive_value(value) -> bool:
    if value is None:
        return True
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    text = str(value).strip()
    if not text:
        return True
    if text.lower() in _ARCHIVE_BLANK_TOKENS:
        return True
    if set(text) <= {".", "…", "-", "—", "–", " "}:
        return True
    return False


def _parse_fields_blob(raw) -> dict:
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def _norm_field_alias(value: object) -> str:
    text = str(value or "").strip().casefold()
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    text = re.sub(r"[\s_\-:/\\|()\[\]{}،,]+", "", text)
    return text


def _record_fields_map(rec: dict | None) -> dict:
    rec = rec or {}
    merged: dict = {}
    parsed = _parse_fields_blob(rec.get("fields_json"))
    merged.update(parsed)
    raw_fields = rec.get("fields")
    extra = raw_fields if isinstance(raw_fields, dict) else _parse_fields_blob(raw_fields)
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key not in merged or _is_blank_archive_value(merged.get(key)):
                merged[key] = value
            elif not _is_blank_archive_value(value) and str(key).startswith("__"):
                merged[key] = value
    return merged


def _form_def_for_record(rec: dict | None) -> dict:
    rec = rec or {}
    fid = str(rec.get("form_id") or "").strip()
    try:
        _ensure_takmeel_forms_registered()
    except Exception:
        pass
    form_def = TRAFFIC_FORMS.get(fid) if "TRAFFIC_FORMS" in globals() else None
    if isinstance(form_def, dict):
        return form_def
    try:
        if _is_takmeel_form_id(fid):
            tak = _load_takmeel_module().TAKMEEL_FORMS.get(fid)
            if isinstance(tak, dict):
                return tak
    except Exception:
        pass
    return {}


def _field_alias_lookup(form_id: str, form_def: dict | None = None) -> dict[str, str]:
    lookup: dict[str, str] = {}
    form_def = form_def if isinstance(form_def, dict) else (TRAFFIC_FORMS.get(form_id) or {})
    for field in form_def.get("fields") or []:
        key = str(field.get("key") or "").strip()
        if not key:
            continue
        lookup[_norm_field_alias(key)] = key
        for label_key in ("label", "a4_label"):
            label = str(field.get(label_key) or "").strip()
            if label:
                lookup[_norm_field_alias(label)] = key
    for key, aliases in _FIELD_KEY_SYNONYMS.items():
        lookup.setdefault(_norm_field_alias(key), key)
        for alias in aliases:
            lookup.setdefault(_norm_field_alias(alias), key)
    return lookup


def _fill_blank_field(fields: dict, key: str, value) -> bool:
    if not key or str(key).startswith("__"):
        return False
    if _is_blank_archive_value(value):
        return False
    if not _is_blank_archive_value(fields.get(key)):
        return False
    fields[key] = value if not isinstance(value, str) else str(value).strip()
    return True


def _canonicalize_fields_to_form_keys(form_id: str, fields: dict | None, form_def: dict | None = None) -> dict:
    src = dict(fields or {})
    lookup = _field_alias_lookup(form_id, form_def)
    out = dict(src)
    for raw_key, value in src.items():
        key_s = str(raw_key or "")
        if not key_s or key_s.startswith("__"):
            continue
        canon = lookup.get(_norm_field_alias(key_s))
        if not canon or canon == key_s:
            continue
        _fill_blank_field(out, canon, value)
    return out


def _plain_archive_text(raw: object) -> str:
    text = str(raw or "")
    text = re.sub(r"(?is)<script\b[^>]*>.*?</script>", " ", text)
    text = re.sub(r"(?is)<style\b[^>]*>.*?</style>", " ", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\u2060", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


class _ArchiveDataTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_data = False
        self.depth = 0
        self.in_cell = False
        self.cell = ""
        self.row: list[str] | None = None
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag, attrs):
        attrs_d = dict(attrs or [])
        cls = str(attrs_d.get("class") or "")
        if tag == "table" and "data-tbl" in cls:
            self.in_data = True
            self.depth = 1
            return
        if self.in_data and tag == "table":
            self.depth += 1
        if self.in_data and tag == "tr":
            self.row = []
        if self.in_data and tag in ("td", "th"):
            self.in_cell = True
            self.cell = ""
        if self.in_data and tag == "br" and self.in_cell:
            self.cell += "\n"

    def handle_endtag(self, tag):
        if self.in_data and tag in ("td", "th") and self.in_cell:
            self.in_cell = False
            if self.row is not None:
                self.row.append(re.sub(r"\s+", " ", self.cell).strip())
        if self.in_data and tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None
        if tag == "table" and self.in_data:
            self.depth -= 1
            if self.depth <= 0:
                self.in_data = False

    def handle_data(self, data):
        if self.in_cell:
            self.cell += data


def _extract_data_tbl_pairs(raw_html: str) -> list[tuple[str, str]]:
    parser = _ArchiveDataTableParser()
    try:
        parser.feed(str(raw_html or ""))
        parser.close()
    except Exception:
        return []
    pairs: list[tuple[str, str]] = []
    for row in parser.rows:
        idx = 0
        while idx < len(row):
            label = str(row[idx] or "").strip()
            value = str(row[idx + 1] or "").strip() if idx + 1 < len(row) else ""
            if label:
                pairs.append((label, value))
            idx += 2
    return pairs


def _extract_after_marker(text: str, start: str, end_markers: tuple[str, ...]) -> str:
    blob = str(text or "")
    pos = blob.find(start)
    if pos < 0:
        return ""
    pos += len(start)
    ends = [blob.find(marker, pos) for marker in end_markers]
    ends = [item for item in ends if item >= 0]
    chunk = blob[pos: min(ends)] if ends else blob[pos:]
    return chunk.strip(" \t\r\n()،,.:")


def _extract_paren_value(text: str, marker: str) -> str:
    blob = str(text or "")
    pos = blob.find(marker)
    if pos < 0:
        return ""
    idx = pos + len(marker)
    depth = 1
    chars: list[str] = []
    while idx < len(blob) and depth:
        ch = blob[idx]
        if ch == "(":
            depth += 1
            chars.append(ch)
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
            chars.append(ch)
        else:
            chars.append(ch)
        idx += 1
    return "".join(chars).strip()


def _extract_decl_statement_from_legal(legal_text: str) -> dict:
    text = _plain_archive_text(legal_text)
    out: dict = {}
    if not text:
        return out
    name = _extract_paren_value(text, "أقر أنا (")
    nid = _extract_paren_value(text, "حامل الهوية رقم (")
    role = _extract_paren_value(text, "بصفتي (")
    plate = _extract_paren_value(text, "للمركبة (")
    if not plate:
        plate = _extract_paren_value(text, "المركبة/العين (")
    license_st = _extract_paren_value(text, "حالة رخصة القيادة (")
    plates_st = _extract_paren_value(text, "حالة اللوحات (")
    ins_st = _extract_paren_value(text, "حالة التأمين (")
    company = _extract_paren_value(text, "شركة التأمين (")
    policy = _extract_paren_value(text, "رقم الوثيقة (")
    lane = _extract_paren_value(text, "كنت أسير في (")
    if not lane:
        lane = _extract_paren_value(text, "مرتبطة بـ (")
    statement = ""
    quote = re.search(r"[\"«“](.+?)[\"»”]", text)
    if quote:
        statement = quote.group(1).strip()
    phone = ""
    phone_m = re.search(r"(?:جوال|هاتف)\s*(?:رقم)?\s*\(?\s*(05\d{8}|5\d{8})\s*\)?", text)
    if phone_m:
        phone = phone_m.group(1)
    mapping = {
        "party_name": name,
        "party_id": nid,
        "party_phone": phone,
        "speaker_role": role,
        "plate_no": plate,
        "driver_license_status": license_st,
        "vehicle_plate_status": plates_st,
        "insurance_status": ins_st,
        "insurance_company": company,
        "insurance_policy": policy,
        "lane_speed": lane,
        "statement_text": statement,
    }
    for key, value in mapping.items():
        if not _is_blank_archive_value(value) and "...................." not in str(value):
            out[key] = str(value).strip()
    return out


def _extract_generic_legal_fields(legal_text: str, form_def: dict | None) -> dict:
    text = _plain_archive_text(legal_text)
    out: dict = {}
    if not text or not isinstance(form_def, dict):
        return out
    for field in form_def.get("fields") or []:
        key = str(field.get("key") or "").strip()
        label = str(field.get("label") or "").strip()
        if not key or not label:
            continue
        for marker in (f"{label} (", f"{label}:", f"{label}："):
            value = _extract_after_marker(text, marker, ("(", "،", ".", " وحالة", " و"))
            if marker.endswith("("):
                value = _extract_after_marker(text, marker, (")",))
            if not _is_blank_archive_value(value):
                out[key] = value
                break
    quote = re.search(r"[\"«“](.+?)[\"»”]", text)
    if quote and "statement_text" not in out:
        out["statement_text"] = quote.group(1).strip()
    return out


def _archive_media_payloads(rec: dict | None) -> dict[str, str]:
    rec = rec or {}
    payloads: dict[str, str] = {}
    rid = int(rec.get("id") or 0)
    if rid <= 0:
        return payloads
    conn = None
    try:
        conn = db_connect()
        khafar_cloud_vault._ensure_archive_media(conn)
        rows = conn.execute(
            "SELECT slot, payload FROM archive_media WHERE record_id=?",
            (rid,),
        ).fetchall()
        for slot, payload in rows:
            payloads[str(slot or "")] = str(payload or "")
    except Exception:
        payloads = {}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return payloads


def _heal_record_fields_in_memory(rec: dict | None) -> dict:
    """رمّم خلايا الجدول من الحقول الخام والنص والأعمدة، بلا شبكة وبلا بناء HTML."""
    out = dict(rec or {})
    form_id = str(out.get("form_id") or "").strip()
    form_def = _form_def_for_record(out)
    fields = _canonicalize_fields_to_form_keys(form_id, _record_fields_map(out), form_def)
    legal_text = str(out.get("legal_text") or "")
    extracted = {}
    if form_id == "decl_statement" or "أقوال سريعة" in str(out.get("form_title") or ""):
        extracted.update(_extract_decl_statement_from_legal(legal_text))
    extracted_generic = _extract_generic_legal_fields(legal_text, form_def)
    for key, value in extracted_generic.items():
        extracted.setdefault(key, value)
    for key, value in extracted.items():
        _fill_blank_field(fields, key, value)
    _fill_blank_field(fields, "party_name", out.get("party_name") if str(out.get("party_name") or "") != "غير محدد" else "")
    _fill_blank_field(fields, "party_id", out.get("party_id"))
    _fill_blank_field(fields, "plate_no", out.get("plate_no"))
    fields = _canonicalize_fields_to_form_keys(form_id, fields, form_def)
    out["fields"] = fields
    out["fields_json"] = json.dumps(fields, ensure_ascii=False)
    return out


_LOCAL_ARCHIVE_HEAL_DONE = False


def _heal_local_archive_fields_once() -> int:
    """ترميم صامت لنصوص SQLite المحلي مرة واحدة، ثم دفعة شهرية واحدة إن لزم."""
    global _LOCAL_ARCHIVE_HEAL_DONE
    if _LOCAL_ARCHIVE_HEAL_DONE:
        return 0
    _LOCAL_ARCHIVE_HEAL_DONE = True
    changed_months: set[str] = set()
    changed = 0
    conn = None
    try:
        conn = db_connect()
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, form_id, form_title, party_name, party_id, plate_no,
                   fields_json, legal_text, created_at
            FROM records
            """
        ).fetchall()
        for row in rows:
            rec = dict(row)
            before_fields = _parse_fields_blob(rec.get("fields_json"))
            healed = _heal_record_fields_in_memory(rec)
            after_fields = healed.get("fields") if isinstance(healed.get("fields"), dict) else {}
            after = str(healed.get("fields_json") or "")
            gained = False
            for field_key, field_val in after_fields.items():
                if str(field_key).startswith("__"):
                    continue
                if _is_blank_archive_value(before_fields.get(field_key)) and not _is_blank_archive_value(field_val):
                    gained = True
                    break
            lost = False
            for field_key, field_val in before_fields.items():
                if str(field_key).startswith("__"):
                    continue
                if not _is_blank_archive_value(field_val) and _is_blank_archive_value(after_fields.get(field_key)):
                    lost = True
                    break
            if gained and not lost and after and not (
                _vault_fields_json_blank(after)
                and not _vault_fields_json_blank(rec.get("fields_json"))
            ):
                conn.execute(
                    "UPDATE records SET fields_json=? WHERE id=?",
                    (after, int(rec.get("id") or 0)),
                )
                changed += 1
                changed_months.add(khafar_cloud_vault._month_key(str(rec.get("created_at") or "")))
        if changed:
            conn.commit()
    except Exception:
        return 0
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    if changed_months:
        try:
            khafar_cloud_vault.schedule_month_text_shards_push(sorted(changed_months), DB_PATH)
        except Exception:
            pass
        try:
            search_records_db.clear()
        except Exception:
            pass
    return changed


def restore_archive_table_fields(rec: dict | None, *, fetch_media: bool = True) -> dict:
    """استعد خلايا الجدول الناقصة دون الكتابة فوق أي قيمة موجودة."""
    out = dict(rec or {})
    form_id = str(out.get("form_id") or "").strip()
    form_def = _form_def_for_record(out)
    fields = _canonicalize_fields_to_form_keys(form_id, _record_fields_map(out), form_def)

    media = {}
    if fetch_media:
        try:
            media = _archive_media_payloads(out)
        except Exception:
            media = {}
        heavy = _parse_fields_blob(media.get("fields_heavy"))
        if heavy:
            for key, value in heavy.items():
                if str(key).startswith("__"):
                    if key not in fields:
                        fields[key] = value
                else:
                    _fill_blank_field(fields, str(key), value)
            fields = _canonicalize_fields_to_form_keys(form_id, fields, form_def)
        media_fields = _parse_fields_blob(media.get("fields_json"))
        if media_fields:
            for key, value in media_fields.items():
                if str(key).startswith("__"):
                    fields.setdefault(key, value)
                else:
                    _fill_blank_field(fields, str(key), value)
            fields = _canonicalize_fields_to_form_keys(form_id, fields, form_def)

    html_doc = str(out.get("archived_html") or media.get("archived_html") or "")
    if html_doc:
        lookup = _field_alias_lookup(form_id, form_def)
        for label, value in _extract_data_tbl_pairs(html_doc):
            if _is_blank_archive_value(value):
                continue
            canon = lookup.get(_norm_field_alias(label))
            if canon:
                _fill_blank_field(fields, canon, value)

    legal_text = str(out.get("legal_text") or "")
    extracted = {}
    if form_id == "decl_statement" or "أقوال سريعة" in str(out.get("form_title") or ""):
        extracted.update(_extract_decl_statement_from_legal(legal_text))
    extracted_generic = _extract_generic_legal_fields(legal_text, form_def)
    for key, value in extracted_generic.items():
        extracted.setdefault(key, value)
    for key, value in extracted.items():
        _fill_blank_field(fields, key, value)

    _fill_blank_field(fields, "party_name", out.get("party_name") if str(out.get("party_name") or "") != "غير محدد" else "")
    _fill_blank_field(fields, "party_id", out.get("party_id"))
    _fill_blank_field(fields, "plate_no", out.get("plate_no"))

    fields = _canonicalize_fields_to_form_keys(form_id, fields, form_def)
    out["fields"] = fields
    out["fields_json"] = json.dumps(fields, ensure_ascii=False)
    if _is_blank_archive_value(out.get("party_name")) or str(out.get("party_name") or "") == "غير محدد":
        if not _is_blank_archive_value(fields.get("party_name")):
            out["party_name"] = fields.get("party_name")
    if _is_blank_archive_value(out.get("party_id")) and not _is_blank_archive_value(fields.get("party_id")):
        out["party_id"] = fields.get("party_id")
    if _is_blank_archive_value(out.get("plate_no")) and not _is_blank_archive_value(fields.get("plate_no")):
        out["plate_no"] = fields.get("plate_no")
    return out


def _public_fields_have_data(fields: dict | None) -> bool:
    if not isinstance(fields, dict):
        return False
    for key, value in fields.items():
        if str(key).startswith("__"):
            continue
        if not _is_blank_archive_value(value):
            return True
    return False


def _snapshot_protected_archive_cols(rec: dict | None) -> dict:
    rec = rec or {}
    snap = {col: rec.get(col) for col in _PROTECTED_ARCHIVE_COLS}
    media = {}
    try:
        media = _archive_media_payloads(rec)
    except Exception:
        media = {}
    for col in ("citizen_stamp_b64", "officer_stamp_b64", "duty_stamp_b64", "signatures_json"):
        current = str(snap.get(col) or "")
        stored = str(media.get(col) or "")
        if len(stored) > len(current):
            snap[col] = stored
    return snap


def _persist_restored_archive_fields(rec: dict | None) -> bool:
    """حدّث fields_json والمعاينة فقط مع الإبقاء على التوثيق الأصلي."""
    if not isinstance(rec, dict):
        return False
    rid = int(rec.get("id") or 0)
    if rid <= 0:
        return False
    protected_before = _snapshot_protected_archive_cols(rec)
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else _record_fields_map(rec)
    archived_html = str(rec.get("archived_html") or "")
    conn = db_connect()
    try:
        conn.execute(
            "UPDATE records SET fields_json=? WHERE id=?",
            (json.dumps(fields, ensure_ascii=False), rid),
        )
        if archived_html.strip():
            conn.execute(
                "UPDATE records SET archived_html=? WHERE id=?",
                (archived_html, rid),
            )
        conn.commit()
        try:
            khafar_cloud_vault.spill_record_heavy(conn, rid)
            conn.commit()
        except Exception:
            pass
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM records WHERE id=? LIMIT 1", (rid,)).fetchone()
        after = dict(row) if row is not None else {}
        try:
            khafar_cloud_vault.hydrate_record_media(conn, after)
        except Exception:
            pass
    except Exception:
        return False
    finally:
        conn.close()
    protected_after = _snapshot_protected_archive_cols({**after, "id": rid})
    for col in _PROTECTED_ARCHIVE_COLS:
        before_val = str(protected_before.get(col) or "")
        after_val = str(protected_after.get(col) or "")
        if col in ("created_at", "gps_coords", "doc_no", "verify_hash"):
            if before_val != after_val:
                return False
        elif before_val and before_val != after_val and len(after_val) < len(before_val):
            return False
    cloud = khafar_cloud_vault.push_record_now(
        int(rid or 0),
        str(protected_before.get("doc_no") or rec.get("doc_no") or ""),
        str(protected_before.get("created_at") or rec.get("created_at") or ""),
    )
    try:
        st.cache_data.clear()
    except Exception:
        pass
    _clear_archive_count_caches(clear_all_data=True)
    _remember_archive_save_result(
        {
            "ok": bool(isinstance(cloud, dict) and cloud.get("ok")),
            "error": "" if (isinstance(cloud, dict) and cloud.get("ok")) else str((cloud or {}).get("error") or "فشل الرفع إلى الخزنة السحابية"),
            "total_count": _archive_total_count_now(),
            "local_ok": True,
            "cloud_ok": bool(isinstance(cloud, dict) and cloud.get("ok")),
            "record_id": int(rid or 0),
            "doc_no": str(protected_before.get("doc_no") or rec.get("doc_no") or ""),
        }
    )
    return bool(isinstance(cloud, dict) and cloud.get("ok"))


def _rebuild_archive_preview_html(rec: dict) -> str:
    form_def = _form_def_for_record(rec)
    try:
        logo = get_traffic_logo_b64()
    except Exception:
        logo = ""
    try:
        html_doc = build_official_a4_html(rec, form_def or None, logo, interactive_sig=False)
        sigs = collect_signatures_map(rec, include_session=False)
        return embed_signatures_in_html(html_doc, sigs)
    except Exception:
        return str(rec.get("archived_html") or "")


def restore_and_persist_archive_record(rec: dict | None, *, rebuild_html: bool = True) -> dict:
    original = dict(rec or {})
    restored = restore_archive_table_fields(original)
    rid = int(original.get("id") or restored.get("id") or 0)
    stored_fields = _parse_fields_blob(original.get("fields_json"))
    if rid > 0:
        conn = None
        try:
            conn = db_connect()
            row = conn.execute("SELECT fields_json FROM records WHERE id=? LIMIT 1", (rid,)).fetchone()
            if row is not None:
                stored_fields = _parse_fields_blob(row[0])
        except Exception:
            stored_fields = _parse_fields_blob(original.get("fields_json"))
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    after_fields = restored.get("fields") if isinstance(restored.get("fields"), dict) else {}
    stored_public = {
        str(k): stored_fields.get(k)
        for k in stored_fields
        if not str(k).startswith("__")
    }
    after_public = {
        str(k): after_fields.get(k)
        for k in after_fields
        if not str(k).startswith("__")
    }
    changed = json.dumps(stored_public, ensure_ascii=False, sort_keys=True) != json.dumps(
        after_public, ensure_ascii=False, sort_keys=True
    )
    if changed and rebuild_html:
        preview = dict(restored)
        preview["fields"] = after_fields
        rebuilt = _rebuild_archive_preview_html(preview)
        if rebuilt.strip():
            restored["archived_html"] = rebuilt
    if changed and int(restored.get("id") or 0) > 0:
        _persist_restored_archive_fields(restored)
    return restored


def restore_all_archive_table_fields() -> int:
    """ترميم محلي صامت بلا شبكة وبلا بناء HTML."""
    return _heal_local_archive_fields_once()


def _forced_archive_category(fid: str, current: str = "") -> str:
    """ثبّت تصنيف الأرشيف من معرّف النموذج حتى يظهر السجل تحت فلتر قسمه فوراً."""
    fid_s = str(fid or "").strip()
    form_def_cat = ""
    try:
        form_def_cat = str((_lookup_traffic_form(fid_s) or {}).get("category") or "")
    except Exception:
        form_def_cat = str(((TRAFFIC_FORMS.get(fid_s) if "TRAFFIC_FORMS" in globals() else {}) or {}).get("category") or "")
    if form_def_cat:
        return form_def_cat
    mapped = _CUSTOM_LOCK_FORM_MAP.get(fid_s) if "_CUSTOM_LOCK_FORM_MAP" in globals() else None
    if isinstance(mapped, dict) and mapped.get("category"):
        return str(mapped.get("category") or "")
    if fid_s == SAIR_FORM_ID or fid_s.startswith("sair_"):
        return "السير"
    if fid_s.startswith("tak_"):
        return "تكميل"
    if fid_s.startswith("med_") or fid_s == "letter_body_release":
        return "إحالة طبية"
    if fid_s.startswith("min_"):
        return "محضر"
    return _archive_safe_text(current, "إقرار")


def _session_doc_no_for_archive(fid: str = "") -> str:
    """اجمع الرقم المرجعي من الجلسة دون رفض صيغة التاريخ المرافقة."""
    keys = []
    fid_s = str(fid or "").strip()
    if fid_s:
        keys.extend((f"manual_ref_inp_{fid_s}", f"_sff_stable_ref_{fid_s}"))
    keys.extend(("manual_ref_no", "doc_no", "auto_doc_no"))
    try:
        opened = str(st.session_state.get("opened_form_id") or "").strip()
    except Exception:
        opened = ""
    if opened and opened != fid_s:
        keys.insert(0, f"manual_ref_inp_{opened}")
    for key in keys:
        try:
            val = str(st.session_state.get(key) or "").strip()
        except Exception:
            val = ""
        if val:
            return val
    return ""


def _prepare_archive_record(rec: dict) -> dict:
    """توحيد حقول السجل قبل الحفظ (بحث الأرشيف + منع KeyError)."""
    out = dict(rec or {})
    fid = str(out.get("form_id") or "").strip()
    fields = _record_fields_map(out)
    if not _public_fields_have_data(fields):
        restored = restore_archive_table_fields({**out, "fields": fields}, fetch_media=False)
        fields = restored.get("fields") if isinstance(restored.get("fields"), dict) else fields
    else:
        fields = _canonicalize_fields_to_form_keys(fid, fields, _form_def_for_record(out))
    out["fields"] = fields
    # كفالة: املأ حقول البحث من بيانات الكفيل/المكفول
    if fid in ("decl_accident_bail", "decl_bail") or "كفالة" in str(out.get("form_title") or ""):
        out["party_name"] = _archive_safe_text(
            out.get("party_name") or fields.get("guarantor_name") or fields.get("bailed_name"),
            "غير محدد",
        )
        out["party_id"] = _archive_safe_text(
            out.get("party_id") or fields.get("guarantor_id") or fields.get("bailed_id_nat"),
        )
        out["plate_no"] = _archive_safe_text(
            out.get("plate_no") or fields.get("bailed_vehicle") or fields.get("plate_no"),
        )
    out["category"] = _forced_archive_category(fid, out.get("category"))
    # نماذج التكميل الإحصائية
    if str(out.get("category") or "") == "تكميل":
        out["party_name"] = _archive_safe_text(out.get("party_name") or fields.get("prepared_by"), "تكميل إحصائي")
        out["party_id"] = _archive_safe_text(out.get("party_id") or fields.get("phone"))
        out["plate_no"] = _archive_safe_text(out.get("plate_no"))
    out["doc_no"] = _archive_safe_text(out.get("doc_no"), "")
    out["form_id"] = fid
    out["form_title"] = _archive_safe_text(out.get("form_title"), fid or "وثيقة")
    if not str(out.get("doc_no") or "").strip():
        out["doc_no"] = _session_doc_no_for_archive(fid)
    out["party_name"] = _archive_safe_text(out.get("party_name"), "غير محدد")
    out["party_id"] = _archive_safe_text(out.get("party_id"))
    out["plate_no"] = _archive_safe_text(out.get("plate_no"))
    out["gps_coords"] = _archive_safe_text(out.get("gps_coords"), "بانتظار رصد الموقع")
    out["created_at"] = _archive_safe_text(out.get("created_at"), datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M"))
    out["legal_text"] = str(out.get("legal_text") or "")
    out["citizen_auth_mode"] = _archive_safe_text(out.get("citizen_auth_mode"), "")
    out["officer_full"] = _archive_safe_text(out.get("officer_full"), "")
    out["duty_full"] = _archive_safe_text(out.get("duty_full"), "")
    out["dept_name"] = _archive_safe_text(out.get("dept_name"), "قسم مرور العارضة")
    out["verify_hash"] = _archive_safe_text(out.get("verify_hash"), "")
    out["attachment_b64"] = out.get("attachment_b64") if out.get("attachment_b64") is not None else ""
    out["citizen_stamp_b64"] = out.get("citizen_stamp_b64") or ""
    out["officer_stamp_b64"] = out.get("officer_stamp_b64") or ""
    out["duty_stamp_b64"] = out.get("duty_stamp_b64") or ""
    out["officer_auth_mode"] = out.get("officer_auth_mode") or ""
    out["duty_auth_mode"] = out.get("duty_auth_mode") or ""
    out["receiver_name"] = out.get("receiver_name") or ""
    out["receiver_role"] = out.get("receiver_role") or ""
    out["signatures_json"] = out.get("signatures_json") or "{}"
    out["archived_html"] = out.get("archived_html") or ""
    if not isinstance(out.get("fields"), dict):
        out["fields"] = fields if isinstance(fields, dict) else {}
    out["fields"] = stringify_fields_map(out.get("fields") or {})
    fields_out = dict(out.get("fields") or {})
    uid = str(out.get("record_uid") or fields_out.get("__record_uid") or fields_out.get("record_uid") or "").strip()
    if uid:
        out["record_uid"] = uid
        fields_out["__record_uid"] = uid
        fields_out["record_uid"] = uid
    fields_out["form_title"] = str(out.get("form_title") or fields_out.get("form_title") or "")
    fields_out["unit"] = str(out.get("dept_name") or fields_out.get("unit") or "قسم مرور العارضة")
    fields_out["category"] = str(out.get("category") or fields_out.get("category") or "")
    fields_out["ref_no"] = str(out.get("doc_no") or fields_out.get("ref_no") or "")
    fields_out["officer_name"] = str(out.get("officer_full") or fields_out.get("officer_name") or "")
    fields_out["closed_at"] = str(out.get("created_at") or fields_out.get("closed_at") or "")
    out["fields"] = stringify_fields_map(fields_out)
    return out


def _empty_archive_save_result(*, error: str = "", total_count: int = 0) -> dict:
    return {
        "ok": False,
        "error": str(error or ""),
        "total_count": int(total_count or 0),
        "local_ok": False,
        "cloud_ok": False,
        "record_id": 0,
        "doc_no": "",
    }


def _remember_archive_save_result(result: dict | None) -> dict:
    data = dict(result or _empty_archive_save_result(error="نتيجة الحفظ غير متاحة"))
    try:
        st.session_state["_kh_last_archive_save"] = data
    except Exception:
        pass
    return data


def _store_archive_save_banner(result: dict | None) -> dict:
    data = dict(result or _empty_archive_save_result(error="نتيجة الحفظ غير متاحة"))
    try:
        st.session_state["_archive_save_banner"] = data
        st.session_state["_kh_last_archive_save"] = data
    except Exception:
        pass
    return data


def _render_archive_save_banner() -> str:
    data = st.session_state.get("_archive_save_banner")
    if not isinstance(data, dict) or not data:
        return ""
    total_now = int(data.get("total_count") or 0)
    if data.get("ok"):
        if data.get("cloud_pending"):
            st.success(f"✅ تم الحفظ في الأرشيف المحلي — الإجمالي الآن: {total_now}. الرفع السحابي يجري في الخلفية.")
        elif data.get("cloud_ok"):
            st.success(f"✅ تم حفظ المحضر في الأرشيف والسحابة — الإجمالي الآن: {total_now}")
        else:
            st.success(f"✅ تم الحفظ في الأرشيف المحلي — الإجمالي الآن: {total_now}")
            note = str(data.get("cloud_note") or "").strip()
            if note:
                st.caption(note)
        return ""
    err = str(data.get("error") or "").strip() or "سبب غير محدد"
    st.error(f"❌ تعذر الحفظ في الأرشيف: {err}")
    return ""


def _render_archive_save_notice() -> str:
    return _render_archive_save_banner()


def _save_archive_after_lock(fid: str, form_def: dict, current_values: dict, shift: dict | None) -> dict:
    """احفظ بعد تثبيت القفل أو الاعتماد. أي فشل هنا لا يلغي حالة النموذج ولا معاينة A4."""
    try:
        result = _save_closed_form_before_rerun(fid, form_def, current_values, shift)
        return result if isinstance(result, dict) else {}
    except Exception as save_exc:
        _ARCHIVE_LOG.exception("archive save after lock failed: %s", save_exc)
        try:
            st.session_state["_archive_save_banner"] = {
                "ok": False,
                "local_ok": False,
                "cloud_ok": False,
                "error": str(save_exc),
                "total_count": 0,
            }
        except Exception:
            _ARCHIVE_LOG.warning("archive save banner store failed", exc_info=True)
        return {"ok": False, "local_ok": False, "error": str(save_exc)}


def _archive_total_count_now() -> int:
    try:
        return int(count_records_db() or 0)
    except Exception:
        try:
            conn = db_connect()
            try:
                row = conn.execute("SELECT COUNT(*) FROM records").fetchone()
                return int((row[0] if row else 0) or 0)
            finally:
                conn.close()
        except Exception:
            return 0


def _remember_archive_edit_identity(rec: dict | None) -> None:
    rec = rec if isinstance(rec, dict) else {}
    try:
        recalled_id = int(rec.get("id") or 0)
    except Exception:
        recalled_id = 0
    if recalled_id <= 0:
        return
    st.session_state["_kh_archive_edit_id"] = recalled_id
    recalled_uid = ""
    try:
        recalled_uid = khafar_cloud_vault.record_uid_of(rec)
    except Exception:
        recalled_uid = ""
    if recalled_uid:
        st.session_state["_kh_close_record_uid"] = recalled_uid
        st.session_state["_kh_close_record_id"] = recalled_id


def _clear_archive_edit_identity() -> None:
    for key in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
        try:
            st.session_state.pop(key, None)
        except Exception:
            pass


def _archive_close_identity_matches(record_id: int, payload: dict) -> bool:
    """أعد استخدام سجل الإقفال السابق فقط إذا كان لنفس النموذج ونفس الرقم."""
    if int(record_id or 0) <= 0:
        return False
    try:
        conn = db_connect()
        try:
            row = conn.execute(
                "SELECT form_id, doc_no FROM records WHERE id=? LIMIT 1",
                (int(record_id),),
            ).fetchone()
        finally:
            conn.close()
    except Exception:
        return False
    if not row:
        return False
    existing_fid = str(row[0] or "").strip()
    existing_doc = str(row[1] or "").strip()
    new_fid = str((payload or {}).get("form_id") or "").strip()
    new_doc = str((payload or {}).get("doc_no") or "").strip()
    if existing_fid and new_fid and existing_fid != new_fid:
        return False
    if existing_doc and new_doc and existing_doc != new_doc:
        return False
    return True


def _bind_archive_save_identity(payload: dict) -> dict:
    """كل إقفال جديد يأخذ record_uid فريداً. التعديل فقط يعيد استخدام سجل الأرشيف المفتوح."""
    out = dict(payload or {})
    edit_id = 0
    close_id = 0
    try:
        edit_id = int(st.session_state.get("_kh_archive_edit_id") or 0)
    except Exception:
        edit_id = 0
    try:
        close_id = int(st.session_state.get("_kh_close_record_id") or 0)
    except Exception:
        close_id = 0
    uid = ""
    try:
        uid = str(st.session_state.get("_kh_close_record_uid") or "").strip()
    except Exception:
        uid = ""
    if edit_id > 0:
        out["archive_edit_id"] = edit_id
        out["is_new_record"] = False
        if not uid:
            uid = uuid.uuid4().hex
    elif close_id > 0 and _archive_close_identity_matches(close_id, out):
        out["archive_edit_id"] = close_id
        out["is_new_record"] = False
        if not uid:
            uid = uuid.uuid4().hex
    else:
        if close_id > 0:
            _clear_archive_edit_identity()
            uid = ""
        out["archive_edit_id"] = 0
        out["is_new_record"] = True
        uid = uuid.uuid4().hex
    out["record_uid"] = uid
    fields = out.get("fields") if isinstance(out.get("fields"), dict) else {}
    fields = dict(fields)
    fields["__record_uid"] = uid
    fields["record_uid"] = uid
    out["fields"] = fields
    seal_src = f"{uid}|{out.get('form_id') or ''}|{out.get('doc_no') or ''}|{out.get('created_at') or ''}"
    out["verify_hash"] = "KHF-" + hashlib.sha256(seal_src.encode("utf-8")).hexdigest()[:16].upper()
    try:
        st.session_state["_kh_close_record_uid"] = uid
    except Exception:
        pass
    return out


def _save_archive_record_local(rec: dict, device_hash: str) -> dict:
    _khafar_ensure_fresh_module("khafar_cloud_vault")
    if not device_hash:
        device_hash = (
            str(st.session_state.get("device_hash") or "").strip()
            or ensure_device_identity(allow_new=True)[1]
            or "KHAFAR-LOCAL"
        )
    init_db()
    rec = _prepare_archive_record(rec)
    signatures = collect_signatures_map(rec)
    # مزامنة أعمدة التواقيع الفردية من القاموس الشامل
    receiver_stamp = _first_visible_stamp_b64(
        signatures.get("citizen"),
        signatures.get("p1"),
        signatures.get("party_1"),
        signatures.get("guarantor"),
        rec.get("citizen_stamp_b64"),
    )
    if receiver_stamp:
        rec["citizen_stamp_b64"] = receiver_stamp
    if signatures.get("officer"):
        rec["officer_stamp_b64"] = signatures["officer"]
    if signatures.get("duty"):
        rec["duty_stamp_b64"] = signatures["duty"]
    fields_map = dict(rec.get("fields") or {})
    party_only = {k: v for k, v in signatures.items() if k not in ("officer", "duty") and v}
    if party_only:
        fields_map["__party_stamps"] = party_only
        rec["party_stamps"] = party_only
    if signatures:
        fields_map["__live_sig_pads"] = dict(signatures)
        rec["live_sig_pads"] = dict(signatures)
        for pad_key, pad_b64 in signatures.items():
            fields_map[f"__sig_{pad_key}"] = pad_b64
    rec["fields"] = stringify_fields_map(fields_map)
    rec = restore_archive_table_fields(rec, fetch_media=False)
    fields_map = rec.get("fields") if isinstance(rec.get("fields"), dict) else fields_map
    if (not _public_fields_have_data(fields_map)) and (
        str(rec.get("legal_text") or "").strip()
        or not _is_blank_archive_value(rec.get("party_name"))
        or not _is_blank_archive_value(rec.get("party_id"))
        or not _is_blank_archive_value(rec.get("plate_no"))
    ):
        rec = restore_archive_table_fields(rec, fetch_media=False)
        fields_map = rec.get("fields") if isinstance(rec.get("fields"), dict) else fields_map
        rec["fields"] = fields_map
    rec["fields"] = stringify_fields_map(rec.get("fields") or fields_map)
    rec["signatures_json"] = json.dumps(signatures, ensure_ascii=False)
    rec = khafar_cloud_vault.compress_record_photos(rec)

    # دمج <img> داخل HTML المحفوظ قبل التخزين
    form_def = TRAFFIC_FORMS.get(rec.get("form_id")) if "TRAFFIC_FORMS" in globals() else None
    try:
        logo = get_traffic_logo_b64() if "get_traffic_logo_b64" in globals() else ""
    except Exception:
        logo = ""
    _fid_arch = str(rec.get("form_id") or "")
    _cat_arch = str(rec.get("category") or "")
    # قوالب مستقلة (تكملة / سير / خطابات مخصصة): الإبقاء على archived_html الجاهز دون إعادة بناء A4 العام
    if (
        _cat_arch in ("تكميل", "السير")
        or _fid_arch.startswith("tak_")
        or _fid_arch.startswith("sair_")
        or _fid_arch == SAIR_FORM_ID
        or _fid_arch in {"letter_body_release", "decl_review_visit", "min_patrol_breakdown"}
    ):
        archived_html = str(rec.get("archived_html") or "")
        if not archived_html.strip():
            archived_html = _rebuild_missing_archive_html(
                rec,
                rec.get("fields") if isinstance(rec.get("fields"), dict) else {},
                logo,
            )
    elif rec.get("_kh_a4_prebuilt") and str(rec.get("archived_html") or "").strip():
        archived_html = str(rec.get("archived_html") or "")
    else:
        try:
            rec = _refresh_settlement_legal_text(rec)
            archived_html = build_official_a4_html(rec, form_def, logo, interactive_sig=False)
            archived_html = embed_signatures_in_html(archived_html, signatures)
        except Exception:
            _ARCHIVE_LOG.warning("archive save A4 rebuild failed; keeping existing html", exc_info=True)
            archived_html = str(rec.get("archived_html") or "")
    rec["archived_html"] = archived_html

    doc_no = str(rec.get("doc_no") or "").strip()
    fid_for_lookup = str(rec.get("form_id") or "").strip()
    conn = db_connect()
    if hasattr(khafar_cloud_vault, "revive_deleted_record"):
        khafar_cloud_vault.revive_deleted_record(
            conn,
            doc_no="",
            verify_hash=str(rec.get("verify_hash") or ""),
        )
    existing_id = None
    edit_id = 0
    try:
        edit_id = int(rec.get("archive_edit_id") or 0)
    except Exception:
        edit_id = 0
    if edit_id > 0:
        row = conn.execute("SELECT id FROM records WHERE id=? LIMIT 1", (edit_id,)).fetchone()
        if row:
            existing_id = int(row[0])
    if existing_id is None:
        uid = str(rec.get("record_uid") or "").strip()
        if uid:
            conn.row_factory = sqlite3.Row
            for cand in conn.execute("SELECT id, fields_json FROM records"):
                fields_now = _vault_parse_fields_obj(cand["fields_json"] if isinstance(cand, sqlite3.Row) else cand[1])
                if str((fields_now or {}).get("__record_uid") or (fields_now or {}).get("record_uid") or "").strip() == uid:
                    existing_id = int((cand["id"] if isinstance(cand, sqlite3.Row) else cand[0]) or 0)
                    break
            conn.row_factory = None

    values = (
        rec["doc_no"], rec["form_id"], rec["form_title"], rec["category"],
        rec["party_name"], rec["party_id"], rec["plate_no"], rec["gps_coords"],
        rec["created_at"], json.dumps(rec["fields"], ensure_ascii=False),
        rec["legal_text"], rec.get("citizen_stamp_b64") or "", rec["citizen_auth_mode"],
        rec.get("officer_stamp_b64") or "", rec["attachment_b64"], rec["officer_full"],
        rec["duty_full"], rec["dept_name"], rec["verify_hash"],
        rec.get("officer_auth_mode", ""), rec.get("duty_auth_mode", ""),
        rec.get("duty_stamp_b64", ""),
        rec.get("receiver_name", ""), rec.get("receiver_role", ""),
        device_hash,
        rec.get("signatures_json") or "{}",
        rec.get("archived_html") or "",
    )

    if existing_id is not None:
        try:
            prev = conn.execute(
                """
                SELECT fields_json, citizen_stamp_b64, officer_stamp_b64, duty_stamp_b64,
                       signatures_json, created_at, gps_coords, doc_no, verify_hash,
                       archived_html, attachment_b64
                FROM records WHERE id=? LIMIT 1
                """,
                (existing_id,),
            ).fetchone()
        except Exception:
            prev = None
        if prev is not None:
            prev_fields = prev[0]
            incoming_fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
            if (
                _vault_fields_json_blank(incoming_fields)
                and not _vault_fields_json_blank(prev_fields)
                and not str(rec.get("form_title") or "").strip()
                and not str(rec.get("legal_text") or "").strip()
            ):
                rec["fields"] = _vault_parse_fields_obj(prev_fields)
            else:
                merged_fields = dict(_vault_parse_fields_obj(prev_fields))
                for field_key, field_val in dict(incoming_fields).items():
                    if not _vault_blank_text(field_val) or field_key not in merged_fields:
                        merged_fields[field_key] = field_val
                rec["fields"] = merged_fields
            if _vault_blank_text(rec.get("citizen_stamp_b64")) and not _vault_blank_text(prev[1]):
                rec["citizen_stamp_b64"] = prev[1]
            if _vault_blank_text(rec.get("officer_stamp_b64")) and not _vault_blank_text(prev[2]):
                rec["officer_stamp_b64"] = prev[2]
            if _vault_blank_text(rec.get("duty_stamp_b64")) and not _vault_blank_text(prev[3]):
                rec["duty_stamp_b64"] = prev[3]
            if _vault_blank_text(rec.get("signatures_json")) and not _vault_blank_text(prev[4]):
                rec["signatures_json"] = prev[4]
            if not _vault_blank_text(prev[5]):
                rec["created_at"] = prev[5]
            if not _vault_blank_text(prev[6]):
                rec["gps_coords"] = prev[6]
            if not _vault_blank_text(prev[7]):
                rec["doc_no"] = prev[7]
            if not _vault_blank_text(prev[8]):
                rec["verify_hash"] = prev[8]
            if _vault_blank_text(rec.get("archived_html")) and not _vault_blank_text(prev[9]):
                rec["archived_html"] = prev[9]
            if _vault_blank_text(rec.get("attachment_b64")) and not _vault_blank_text(prev[10]):
                rec["attachment_b64"] = prev[10]
        conn.execute(
            """
            UPDATE records SET
                form_id=?, form_title=?, category=?, party_name=?, party_id=?, plate_no=?,
                gps_coords=?, created_at=?, fields_json=?, legal_text=?, citizen_stamp_b64=?,
                citizen_auth_mode=?, officer_stamp_b64=?, attachment_b64=?, officer_full=?,
                duty_full=?, dept_name=?, verify_hash=?, officer_auth_mode=?, duty_auth_mode=?,
                duty_stamp_b64=?, receiver_name=?, receiver_role=?, device_hash=?,
                signatures_json=?, archived_html=?
            WHERE id=?
            """,
            (
                rec["form_id"], rec["form_title"], rec["category"],
                rec["party_name"], rec["party_id"], rec["plate_no"], rec["gps_coords"],
                rec["created_at"], json.dumps(rec["fields"], ensure_ascii=False),
                rec["legal_text"], rec.get("citizen_stamp_b64") or "", rec["citizen_auth_mode"],
                rec.get("officer_stamp_b64") or "", rec["attachment_b64"], rec["officer_full"],
                rec["duty_full"], rec["dept_name"], rec["verify_hash"],
                rec.get("officer_auth_mode", ""), rec.get("duty_auth_mode", ""),
                rec.get("duty_stamp_b64", ""),
                rec.get("receiver_name", ""), rec.get("receiver_role", ""),
                device_hash,
                rec.get("signatures_json") or "{}",
                rec.get("archived_html") or "",
                existing_id,
            ),
        )
    else:
        conn.execute(
            """
            INSERT INTO records (
                doc_no, form_id, form_title, category, party_name, party_id, plate_no,
                gps_coords, created_at, fields_json, legal_text, citizen_stamp_b64,
                citizen_auth_mode, officer_stamp_b64, attachment_b64, officer_full,
                duty_full, dept_name, verify_hash, officer_auth_mode, duty_auth_mode,
                duty_stamp_b64, receiver_name, receiver_role, device_hash,
                signatures_json, archived_html
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
    conn.commit()
    rid = int(existing_id or 0)
    rid = existing_id or int((conn.execute("SELECT last_insert_rowid()").fetchone() or [0])[0] or 0)
    if rid:
        khafar_cloud_vault.spill_record_heavy(conn, rid)
        conn.commit()
    conn.close()
    try:
        _load_stats_module().log_document_certified(rec)
    except Exception:
        _ARCHIVE_LOG.warning("archive save stats log failed", exc_info=True)
    return {
        "ok": True,
        "error": "",
        "total_count": 0,
        "local_ok": True,
        "cloud_ok": False,
        "record_id": int(rid or 0),
        "doc_no": str(rec.get("doc_no") or doc_no or ""),
        "created_at": str(rec.get("created_at") or ""),
    }


def save_archive_record_now(rec: dict, device_hash: str) -> dict:
    """احفظ السجل محلياً، ارفعه فوراً للخزنة، امسح الكاش، وأعد {ok, error, total_count}."""
    payload = dict(rec or {})
    if not str(payload.get("doc_no") or "").strip():
        payload["doc_no"] = _session_doc_no_for_archive(str(payload.get("form_id") or ""))
    payload = _bind_archive_save_identity(payload)
    try:
        before_count = len(search_records_db())
    except Exception:
        _ARCHIVE_LOG.warning("archive save pre-count via search failed", exc_info=True)
        before_count = _archive_total_count_now()
    if not str(payload.get("form_id") or "").strip():
        result = _empty_archive_save_result(
            error="تعذر الحفظ: form_id غير موجود في سجل الإقفال.",
            total_count=_archive_total_count_now(),
        )
        return _store_archive_save_banner(result)
    try:
        local = _save_archive_record_local(payload, device_hash)
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive local save failed: %s", exc)
        result = _empty_archive_save_result(error=f"فشل الحفظ المحلي: {exc}", total_count=_archive_total_count_now())
        return _store_archive_save_banner(result)
    if not isinstance(local, dict) or not local.get("local_ok"):
        result = _empty_archive_save_result(
            error=str((local or {}).get("error") or "فشل الحفظ المحلي"),
            total_count=_archive_total_count_now(),
        )
        return _store_archive_save_banner(result)

    _clear_archive_count_caches(clear_all_data=False)
    cloud = khafar_cloud_vault.push_record_in_background(
        int(local.get("record_id") or 0),
        str(local.get("doc_no") or ""),
        str(local.get("created_at") or ""),
    )
    cache_err = ""
    new_record_id = int(local.get("record_id") or 0)
    try:
        st.session_state["_kh_close_record_id"] = new_record_id
        if payload.get("is_new_record"):
            st.session_state["_kh_archive_edit_id"] = 0
    except Exception:
        _ARCHIVE_LOG.warning("archive save session identity update failed", exc_info=True)
    try:
        after_records = search_records_db()
    except Exception as search_exc:
        _ARCHIVE_LOG.warning("archive save post-search failed: %s", search_exc, exc_info=True)
        after_records = []
        search_err = str(search_exc)
    else:
        search_err = ""
    after_count = len(after_records)
    found = any(int((row or {}).get("id") or 0) == new_record_id for row in after_records if isinstance(row, dict))
    total = after_count
    cloud_pending = bool(isinstance(cloud, dict) and cloud.get("pending"))
    cloud_ok = bool(isinstance(cloud, dict) and cloud.get("ok")) and not cloud_pending
    error = ""
    cloud_note = ""
    verified = True
    if search_err:
        verified = False
        error = f"تعذر التحقق بعد الحفظ عبر search_records_db: {search_err}"
    elif not new_record_id or not found:
        verified = False
        error = (
            f"السجل {new_record_id or 0} غير موجود في search_records_db بعد الحفظ "
            f"(قبل={before_count} بعد={after_count})"
        )
    elif bool(payload.get("is_new_record")) and after_count <= before_count:
        verified = False
        error = (
            f"العدد لم يزد بعد حفظ سجل جديد: قبل={before_count} بعد={after_count} "
            f"record_id={new_record_id}"
        )
    elif cloud_pending:
        cloud_note = "الرفع إلى الخزنة السحابية يجري في الخلفية."
    elif not cloud_ok:
        cloud_note = str((cloud or {}).get("error") if isinstance(cloud, dict) else "") or "فشل الرفع إلى الخزنة السحابية"
    result = {
        "ok": bool(verified),
        "error": error,
        "cloud_note": cloud_note,
        "cloud_pending": cloud_pending,
        "total_count": int(total or 0),
        "local_ok": bool(verified),
        "cloud_ok": cloud_ok,
        "record_id": new_record_id,
        "doc_no": str(local.get("doc_no") or ""),
        "form_id": str(payload.get("form_id") or ""),
        "category": str(payload.get("category") or ""),
        "before_count": int(before_count or 0),
        "after_count": int(after_count or 0),
    }
    return _store_archive_save_banner(result)


def save_record_to_db(rec: dict, device_hash: str) -> bool:
    """غلاف توافقي يستدعي مسار الحفظ المركزي لكل الأزرار القديمة."""
    result = save_archive_record_now(rec, device_hash)
    # True إذا ثُبّت السجل محلياً حتى لا تسلك النماذج مساراً احتياطياً بلا رفع سحابي.
    return bool(result.get("local_ok"))


def _party_fields_for_archive(fid: str, form_def: dict, current_values: dict) -> tuple[str, str, str]:
    values = dict(current_values or {})
    if fid == "decl_handover" and _is_agent_role(values.get("receiver_role")):
        party_name = values.get("agent_name") or "غير محدد"
        party_id = values.get("agent_id") or "-"
        plate = values.get("plate_no") or "-"
    elif fid == "decl_settlement":
        party_name = values.get("p1_name") or "غير محدد"
        party_id = values.get("p1_id") or "-"
        plate = values.get("p1_vehicle") or "-"
    elif fid == "med_injury":
        values = _sync_med_injury_aliases(values)
        party_name = values.get("inj1_name") or values.get("party_name") or "غير محدد"
        party_id = values.get("inj1_id") or values.get("party_id") or "-"
        plate = values.get("inj1_role") or values.get("plate_no") or "-"
    elif fid in ("decl_accident_bail", "decl_bail") or "كفالة" in str((form_def or {}).get("title") or ""):
        party_name = values.get("guarantor_name") or values.get("bailed_name") or values.get("party_name") or "غير محدد"
        party_id = values.get("guarantor_id") or values.get("bailed_id_nat") or values.get("party_id") or "-"
        plate = values.get("bailed_vehicle") or values.get("plate_no") or "-"
    else:
        party_name = values.get("party_name") or values.get("driver_name") or "غير محدد"
        party_id = values.get("party_id") or values.get("driver_id_nat") or "-"
        plate = values.get("plate_no") or values.get("vehicle_plate_type") or "-"
    return (
        _archive_safe_text(party_name, "غير محدد"),
        _archive_safe_text(party_id),
        _archive_safe_text(plate),
    )


def _build_close_archive_record(
    fid: str,
    form_def: dict,
    current_values: dict,
    shift: dict | None,
) -> dict:
    """ابنِ سجل الإقفال من حالة النموذج الحالية قبل إعادة الرسم."""
    form_def = form_def or {}
    values = dict(current_values or {})
    if fid == "med_injury":
        values = _sync_med_injury_aliases(values)
    values = apply_conditional_form_values(fid, values, form_def)
    if fid == "decl_hit_run":
        values = _hit_run_mod.inject_kroky_into_fields(values, st.session_state)
    party_name, party_id, plate = _party_fields_for_archive(fid, form_def, values)
    doc_no = str(
        st.session_state.get("manual_ref_no")
        or st.session_state.get("doc_no")
        or values.get("incident_no")
        or values.get("manual_ref_no")
        or ""
    ).strip()
    created_at = str(st.session_state.get("doc_time") or datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M"))
    raw_seal = f"{doc_no}|{fid}|{party_id}|{created_at}"
    verify_hash = "KHF-" + hashlib.sha256(raw_seal.encode("utf-8")).hexdigest()[:16].upper()
    sync_attachments_to_session()
    atts = list(st.session_state.get("attachments") or [])
    if not atts and st.session_state.get("attachment_b64"):
        atts = parse_attachments(st.session_state.attachment_b64)
    _consume_live_sig_bridge()
    collected = collect_signatures_map()
    live_pads = dict(st.session_state.get("live_sig_pads") or {})
    party_stamps = dict(st.session_state.get("party_stamps") or {})
    for pad_key, pad_b64 in (collected or {}).items():
        if not pad_b64:
            continue
        live_pads[pad_key] = pad_b64
        if pad_key not in ("officer", "duty"):
            party_stamps[pad_key] = pad_b64
    fields_for_save = stringify_fields_map(values)
    if party_stamps:
        fields_for_save["__party_stamps"] = party_stamps
    if live_pads:
        fields_for_save["__live_sig_pads"] = live_pads
        for pad_key, pad_b64 in live_pads.items():
            if pad_b64:
                fields_for_save[f"__sig_{pad_key}"] = pad_b64
    legal_fn = form_def.get("legal_fn")
    try:
        legal_text = normalize_official_legal_text(legal_fn(values)) if callable(legal_fn) else ""
    except Exception as legal_exc:
        legal_text = str(legal_exc)
    officer_full = str(st.session_state.get("officer_full_override") or "").strip() or str(
        (shift or {}).get("officer_name") or ""
    )
    rec = {
        "doc_no": doc_no,
        "auto_doc_no": st.session_state.get("auto_doc_no") or doc_no,
        "form_id": fid,
        "form_title": form_def.get("official_title") or form_def.get("title") or fid,
        "category": form_def.get("category") or "",
        "party_name": party_name,
        "party_id": party_id,
        "plate_no": plate,
        "gps_coords": (shift or {}).get("default_gps") or "",
        "created_at": created_at,
        "fields": fields_for_save,
        "legal_text": legal_text,
        "citizen_stamp_b64": st.session_state.get("citizen_stamp_b64") or "",
        "citizen_auth_mode": st.session_state.get("citizen_auth_mode") or "",
        "officer_stamp_b64": st.session_state.get("officer_stamp_b64") or live_pads.get("officer") or "",
        "attachment_b64": st.session_state.get("attachment_b64") or serialize_attachments(atts),
        "attachments": atts,
        "show_attachments_in_print": bool(st.session_state.get("show_attachments_in_print", True)),
        "officer_full": officer_full,
        "duty_full": str((shift or {}).get("duty_name") or ""),
        "dept_name": (shift or {}).get("dept_name") or "قسم مرور العارضة",
        "verify_hash": verify_hash,
        "officer_auth_mode": st.session_state.get("officer_auth_mode") or "",
        "duty_auth_mode": st.session_state.get("duty_auth_mode") or "",
        "duty_stamp_b64": st.session_state.get("duty_stamp_b64") or live_pads.get("duty") or "",
        "receiver_name": st.session_state.get("receiver_name") or "",
        "receiver_role": st.session_state.get("receiver_role") or "",
        "party_stamps": party_stamps,
        "live_sig_pads": live_pads,
        "signatures_json": json.dumps(collected or {}, ensure_ascii=False),
        "archived_html": "",
    }
    return rec


def _save_closed_form_before_rerun(
    fid: str,
    form_def: dict,
    current_values: dict,
    shift: dict | None,
) -> dict:
    """احفظ سجل زر الإقفال فوراً قبل st.rerun، وثبّت الشريط في الجلسة."""
    values = dict(current_values or {})
    for fld in (form_def or {}).get("fields") or []:
        key = str(fld.get("key") or "")
        widget_key = f"inp_{fid}_{key}"
        if key and widget_key in st.session_state:
            values[key] = st.session_state.get(widget_key)
    rec = _build_close_archive_record(fid, form_def, values, shift)
    if not str(rec.get("doc_no") or "").strip():
        rec["doc_no"] = _session_doc_no_for_archive(fid)
    rec["category"] = _forced_archive_category(fid, rec.get("category") or (form_def or {}).get("category") or "")
    _, ens_hash = ensure_device_identity(allow_new=True)
    hash_now = DEVICE_HASH or ens_hash or str(st.session_state.get("device_hash") or "") or "KHAFAR-LOCAL"
    result = save_archive_record_now(rec, hash_now)
    return _store_archive_save_banner(result)


_CUSTOM_LOCK_FORM_MAP = {
    "br_acc": {"form_id": "letter_body_release", "form_title": "خطاب تسليم جثمان", "category": "إحالة طبية"},
    "rd_accidents": {"form_id": "decl_review_visit", "form_title": "إقرار وتعهد مراجعة قسم مرور محافظة العارضة", "category": "إقرار"},
    "rd_sair": {"form_id": "sair_review_decl", "form_title": "إقرار مراجعة وحدة السير", "category": "السير"},
    "pb_accidents": {"form_id": "min_patrol_breakdown", "form_title": "محضر وخطاب تعطل دورية رسمية", "category": "محضر"},
    "pb_sair": {"form_id": "sair_patrol_breakdown", "form_title": "محضر تعطل دورية السير", "category": "السير"},
    "orig_sair": {"form_id": "sair_case_report", "form_title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)", "category": "السير"},
    "wrong_v": {"form_id": "sair_wrong_v", "form_title": "محضر مخالفة مرورية مسجلة بالخطأ", "category": "السير"},
    "seizure": {"form_id": "sair_seizure", "form_title": "محضر قبض وحجز مركبة", "category": "السير"},
    "checkpoint": {"form_id": "sair_checkpoint", "form_title": "تقرير نقطة تفتيش وحملة ضبط مروري", "category": "السير"},
    "fleeing": {"form_id": "sair_fleeing", "form_title": "محضر هروب مركبة", "category": "السير"},
    "refusal": {"form_id": "sair_refusal", "form_title": "محضر إثبات حالة امتناع سائق", "category": "السير"},
    "hazard": {"form_id": "sair_hazard", "form_title": "محضر رصد عائق وخطر على الطريق", "category": "السير"},
    "takmeel_v": {"form_id": "sair_takmeel_v", "form_title": "تكميل مخالفات السير", "category": "السير"},
    "daily52": {"form_id": "sair_daily52", "form_title": "التكميل اليومي للمخالفات", "category": "السير"},
    "sair_case_report": {"form_id": "sair_case_report", "form_title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)", "category": "السير"},
}


def save_locked_custom_form_now(lock_form_id: str, ref_no: str = "") -> dict:
    """احفظ نموذج الإقفال المخصص (سير/خطاب/مراجعة/دورية) قبل st.rerun."""
    lock_id = str(lock_form_id or "").strip()
    mapped = dict(_CUSTOM_LOCK_FORM_MAP.get(lock_id) or {})
    if not mapped:
        if lock_id.startswith("sair_") or lock_id == SAIR_FORM_ID:
            mapped = {
                "form_id": lock_id if lock_id != "orig_sair" else SAIR_FORM_ID,
                "form_title": lock_id,
                "category": "السير",
            }
        else:
            mapped = {
                "form_id": lock_id or "custom_locked_form",
                "form_title": lock_id or "وثيقة مقفلة",
                "category": _forced_archive_category(lock_id, ""),
            }
    last_ready = st.session_state.get("_sff_last_ready_doc")
    last_ready = dict(last_ready) if isinstance(last_ready, dict) else {}
    doc_no = str(
        ref_no
        or last_ready.get("ref_no")
        or _session_doc_no_for_archive(mapped.get("form_id") or lock_id)
        or ""
    ).strip()
    last_ref = str(last_ready.get("ref_no") or "").strip()
    if doc_no and last_ref and last_ref != doc_no:
        last_ready = {}
    fields = {}
    extra_vals = last_ready.get("values")
    if isinstance(extra_vals, dict):
        fields.update(stringify_fields_map(extra_vals))
    prefixes = (
        f"_sff_{lock_id}_",
        "_kbr_",
        "_krd_acc_",
        "_krd_sair_",
        "_kpb_acc_",
        "_kpb_sair_",
        "sair_",
    )
    try:
        session_items = list(st.session_state.items())
    except Exception:
        session_items = []
    stamps = {}
    for key, value in session_items:
        key_s = str(key or "")
        if key_s.startswith(f"_sff_uri_{lock_id}_") and str(value or "").startswith("data:image/"):
            stamps[key_s] = value
            continue
        if any(key_s.startswith(pfx) for pfx in prefixes) and not key_s.startswith("_sff_uri_"):
            if isinstance(value, (str, int, float, bool)) or value is None:
                fields[key_s] = "" if value is None else str(value)
    fields["الرقم المرجعي"] = doc_no
    fields["ref_no"] = doc_no
    officer_full = " / ".join(
        part for part in (
            str(last_ready.get("officer_rank") or "").strip(),
            str(last_ready.get("officer_name") or "").strip(),
        ) if part
    )
    created_at = str(
        st.session_state.get("doc_time")
        or datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M")
    )
    rec = {
        "doc_no": doc_no,
        "form_id": mapped.get("form_id") or lock_id,
        "form_title": last_ready.get("title") or mapped.get("form_title") or lock_id,
        "category": mapped.get("category") or _forced_archive_category(mapped.get("form_id") or lock_id, ""),
        "party_name": last_ready.get("party_name") or fields.get("party_name") or officer_full or "غير محدد",
        "party_id": last_ready.get("party_id") or fields.get("party_id") or "-",
        "plate_no": last_ready.get("plate_no") or fields.get("plate_no") or "-",
        "gps_coords": str(st.session_state.get("sair_coords") or st.session_state.get("gps_coords") or ""),
        "created_at": created_at,
        "fields": stringify_fields_map(fields),
        "legal_text": str(last_ready.get("wa_text") or last_ready.get("legal_text") or ""),
        "officer_full": officer_full,
        "duty_full": officer_full,
        "dept_name": "قسم مرور العارضة",
        "verify_hash": "KHF-" + hashlib.sha256(f"{doc_no}|{mapped.get('form_id')}|{created_at}".encode("utf-8")).hexdigest()[:16].upper(),
        "officer_stamp_b64": next(iter(stamps.values()), ""),
        "archived_html": str(st.session_state.get("_sff_last_ready_html") or ""),
        "signatures_json": json.dumps(stamps, ensure_ascii=False),
        "live_sig_pads": stamps,
    }
    _, ens_hash = ensure_device_identity(allow_new=True)
    hash_now = DEVICE_HASH or ens_hash or str(st.session_state.get("device_hash") or "") or "KHAFAR-LOCAL"
    return save_archive_record_now(rec, hash_now)





# === KHAFAR_MANUAL_ARCHIVE_START ===
_KHAFAR_ORIG_FUNCS = {}
_KHAFAR_ALLOW_WRITE = False
_KHAFAR_READER_FN_NAMES = ['get_traffic_logo_b64']

def _khafar_caller_is_manual_gate() -> bool:
    """يتعرّف على مسار زر الحفظ من نص الاستدعاء، لا من رقم السطر."""
    import linecache as _linecache
    import sys as _sys
    for _depth in range(1, 6):
        try:
            _frame = _sys._getframe(_depth)
        except Exception:
            break
        _filename = str(getattr(_frame.f_code, "co_filename", "") or "")
        _lineno = int(getattr(_frame, "f_lineno", 0) or 0)
        if _lineno <= 0 or not _filename:
            continue
        _window = []
        for _n in range(max(1, _lineno - 6), _lineno + 4):
            _window.append(_linecache.getline(_filename, _n))
        _blob = "".join(_window)
        if "auto_save_to_archive(" in _blob and (
            "_khafar_sig_update" in _blob or "_khafar_pending_archive_rec" in _blob
        ):
            return True
    return False

def _khafar_clear_archive_caches():
    import streamlit as _st
    try:
        _clear_archive_count_caches()
    except Exception:
        pass
    for _rname in _KHAFAR_READER_FN_NAMES:
        _rfn = globals().get(_rname)
        if _rfn is not None and hasattr(_rfn, "clear"):
            try:
                _rfn.clear()
            except Exception:
                pass
    # مسح أي بصمة منع تكرار داخلية حتى يسمح بالحفظ والتحديث في كل ضغطة زر
    for _k in list(_st.session_state.keys()):
        _kl = str(_k).lower()
        if not _kl.startswith("_khafar_") and any(_w in _kl for _w in ("last_arch", "arch_hash", "arch_sig", "auto_arch", "arch_fp", "saved_sig", "saved_hash")):
            _st.session_state.pop(_k, None)

def _khafar_arm_manual_save():
    import streamlit as _st
    _st.session_state["_khafar_save_requested"] = True

def _khafar_wrap_manual_archive(_orig_fn, _fn_name=""):
    import sys as _sys
    _KHAFAR_ORIG_FUNCS[_fn_name] = _orig_fn

    def _wrapped(*args, **kwargs):
        global _KHAFAR_ALLOW_WRITE
        import streamlit as _st

        if _KHAFAR_ALLOW_WRITE:
            return _orig_fn(*args, **kwargs)

        if not _khafar_caller_is_manual_gate():
            return _orig_fn(*args, **kwargs)

        # تنفيذ الحفظ الفعلي: زر الأرشيف اليدوي أو تحديث تلقائي بعد توقيع أي طرف
        _manual = bool(_st.session_state.pop("_khafar_save_requested", False))
        _sig_upd = bool(_st.session_state.pop("_khafar_sig_update", False))
        if _manual or _sig_upd:
            _KHAFAR_ALLOW_WRITE = True
            try:
                _khafar_clear_archive_caches()
                # استخدم أحدث سجل معلّق + تواقيع session (لا تعتمد على نسخة قديمة قبل التوقيع)
                _args = list(args)
                _pending = _st.session_state.get("_khafar_pending_archive_rec")
                if isinstance(_pending, dict) and _pending.get("doc_no"):
                    _args[0] = dict(_pending)
                if _args and isinstance(_args[0], dict):
                    _rec = dict(_args[0])
                    _sigs = collect_signatures_map(_rec, include_session=True)
                    _fields = dict(_rec.get("fields") or {})
                    _party = {k: v for k, v in _sigs.items() if k not in ("officer", "duty") and v}
                    if _party:
                        _fields["__party_stamps"] = _party
                        _rec["party_stamps"] = _party
                    if _sigs:
                        _fields["__live_sig_pads"] = dict(_sigs)
                        _rec["live_sig_pads"] = dict(_sigs)
                        for _pk, _pb in _sigs.items():
                            _fields[f"__sig_{_pk}"] = _pb
                        _rec["signatures_json"] = json.dumps(_sigs, ensure_ascii=False)
                    _receiver_stamp = _first_visible_stamp_b64(
                        _sigs.get("citizen"),
                        _sigs.get("p1"),
                        _sigs.get("party_1"),
                        _sigs.get("guarantor"),
                        _rec.get("citizen_stamp_b64"),
                    )
                    if _receiver_stamp:
                        _rec["citizen_stamp_b64"] = _receiver_stamp
                    if _sigs.get("officer"):
                        _rec["officer_stamp_b64"] = _sigs["officer"]
                    if _sigs.get("duty"):
                        _rec["duty_stamp_b64"] = _sigs["duty"]
                    _rec["fields"] = stringify_fields_map(_fields)
                    _args[0] = _rec
                _res_saved = _orig_fn(*_args, **kwargs)
                _khafar_clear_archive_caches()
                if _manual:
                    _st.session_state["_khafar_manual_save_flash"] = True
                _st.session_state.pop("_khafar_manual_save_err", None)
            except Exception as _exc:
                _ARCHIVE_LOG.exception("manual archive save failed: %s", _exc)
                _st.session_state["_khafar_manual_save_err"] = str(_exc)
                _res_saved = None
            finally:
                _KHAFAR_ALLOW_WRITE = False
            if _manual:
                try:
                    _st.rerun(scope="app")
                except TypeError:
                    _st.rerun()
            return _res_saved

        # حفظ نسخة احتياطية من المعاملات وعرض الزر الرسمي
        _st.session_state["_khafar_last_op"] = (_fn_name, args, kwargs)
        try:
            _st.markdown(
                '<div style="background:linear-gradient(135deg,#0d3b2e 0%,#07231b 100%);'
                'border:1.5px solid #d4a853;border-radius:10px;padding:8px 14px;margin:8px 0 6px 0;'
                'direction:rtl;text-align:right;color:#fef3c7;font-size:13px;font-weight:700;">'
                ' <b>حفظ الوثيقة في الأرشيف:</b> تم إيقاف الحفظ التلقائي للمسودات  اضغط الزر أدناه لاعتماد وحفظ الوثيقة في الأرشيف.'
                '</div>',
                unsafe_allow_html=True,
            )
            _st.button(
                " حفظ واعتماد الوثيقة في الأرشيف الرسمي",
                key="_khafar_manual_arch_btn_main",
                type="primary",
                use_container_width=True,
                on_click=_khafar_arm_manual_save,
            )
            if _st.session_state.pop("_khafar_manual_save_flash", False):
                _save_now = _st.session_state.get("_kh_last_archive_save") or {}
                if isinstance(_save_now, dict) and _save_now.get("ok"):
                    _st.success(
                        f"تم الحفظ السحابي بنجاح. عدد سجلات الأرشيف الآن: {int(_save_now.get('total_count') or 0)}"
                    )
                    try:
                        _st.toast("تم الحفظ السحابي بنجاح", icon="")
                    except Exception:
                        pass
                else:
                    _st.error(str((_save_now or {}).get("error") or "تعذر الحفظ في الأرشيف السحابي."))
            _err = _st.session_state.pop("_khafar_manual_save_err", None)
            if _err:
                _st.error(f" تعذر الحفظ في الأرشيف: {_err}")
        except Exception:
            pass

        return None

    return _wrapped

# --- BEGIN_KHAFAR_TAKMEEL_ARCHIVE_BYPASS ---
_KHAFAR_FORCE_DIRECT_SAVE = False

def _khafar_unwrap_raw_fn(_fn):
    _seen = set()
    _cur = _fn
    while callable(_cur) and id(_cur) not in _seen:
        _seen.add(id(_cur))
        if hasattr(_cur, '_khafar_orig_fn') and callable(getattr(_cur, '_khafar_orig_fn')):
            _cur = getattr(_cur, '_khafar_orig_fn')
            continue
        if hasattr(_cur, '__wrapped__') and callable(getattr(_cur, '__wrapped__')):
            _cur = getattr(_cur, '__wrapped__')
            continue
        _cn = getattr(_cur, '__name__', '')
        if _cn in ('_wrapped', '_takmeel_safe_wrapped', 'wrapper') and getattr(_cur, '__closure__', None):
            _inner = None
            for _cell in _cur.__closure__:
                try:
                    _v = _cell.cell_contents
                except Exception:
                    continue
                if callable(_v) and _v is not _cur and getattr(_v, '__name__', '') in ('save_record_to_archive', '_archive_sair_to_official_vault', '_wrapped', '_orig_fn'):
                    _inner = _v
                    break
            if _inner is not None:
                _cur = _inner
                continue
        break
    return _cur

def _khafar_is_takmeel_archive_call(args=(), kwargs=None):
    if globals().get('_KHAFAR_FORCE_DIRECT_SAVE'):
        return True
    try:
        import inspect as _insp
        for _fi in _insp.stack()[1:22]:
            _fnm = str(getattr(_fi, 'filename', '') or '').lower()
            _fnc = str(getattr(_fi, 'function', '') or '').lower()
            if 'takmeel' in _fnm or 'takmeel' in _fnc:
                return True
    except Exception:
        pass
    try:
        _kw = kwargs or {}
        _cand = args[0] if args else (_kw.get('record') or _kw.get('rec'))
        if isinstance(_cand, dict):
            _dno = str(_cand.get('doc_no') or _cand.get('id') or '').strip().upper()
            _meta = ' '.join(str(_cand.get(_k) or '') for _k in ('category', 'portal', 'form_id', 'doc_type', 'type', 'title', 'form_title'))
            if _dno.startswith('TAK-') or _dno.startswith('TAK_') or _dno.startswith('TK-') or 'takmeel' in _meta.lower() or '\u062a\u0643\u0645\u064a\u0644' in _meta or '\u0627\u0644\u0648\u0642\u0648\u0639\u0627\u062a' in _meta:
                return True
    except Exception:
        pass
    return False

if '_khafar_caller_is_manual_gate' in globals():
    _orig_kh_caller_gate_v2 = _khafar_unwrap_raw_fn(_khafar_caller_is_manual_gate)
    def _khafar_caller_is_manual_gate(*args, **kwargs):
        if _khafar_is_takmeel_archive_call((), {}):
            return False
        return _orig_kh_caller_gate_v2(*args, **kwargs)

if '_khafar_wrap_manual_archive' in globals():
    _orig_kh_wrap_gate_v2 = _khafar_wrap_manual_archive
    def _khafar_wrap_manual_archive(_orig_fn, *_wa, **_wk):
        _raw = _khafar_unwrap_raw_fn(_orig_fn)
        _inner_w = _orig_kh_wrap_gate_v2(_raw, *_wa, **_wk)
        def _takmeel_safe_wrapped(*args, **kwargs):
            if _khafar_is_takmeel_archive_call(args, kwargs):
                return _raw(*args, **kwargs)
            return _inner_w(*args, **kwargs)
        _takmeel_safe_wrapped._khafar_orig_fn = _raw
        return _takmeel_safe_wrapped
# --- END_KHAFAR_TAKMEEL_ARCHIVE_BYPASS ---


import khafar_bail; khafar_bail.bind_functions(globals()); khafar_bail.ensure_bail_rendered(globals())
import khafar_med_age; khafar_med_age.bind_functions(globals())
def _khafar_flush_fallback_save():
    global _KHAFAR_ALLOW_WRITE
    import streamlit as _st
    if _st.session_state.pop("_khafar_save_requested", False):
        _op = _st.session_state.get("_khafar_last_op")
        if _op:
            _fn_name, _a, _kw = _op
            _real_fn = _KHAFAR_ORIG_FUNCS.get(_fn_name)
            if _real_fn is not None:
                _KHAFAR_ALLOW_WRITE = True
                try:
                    _khafar_clear_archive_caches()
                    _real_fn(*_a, **_kw)
                    _khafar_clear_archive_caches()
                    _st.session_state["_khafar_manual_save_flash"] = True
                finally:
                    _KHAFAR_ALLOW_WRITE = False
                try:
                    _st.rerun(scope="app")
                except TypeError:
                    _st.rerun()
# === KHAFAR_MANUAL_ARCHIVE_END ===

def auto_save_to_archive(rec: dict, device_hash: str) -> bool:
    """حفظ/تحديث السجل بنفس الرقم المرجعي KH-... (بما فيها التواقيع الجديدة)."""
    ref = str((rec or {}).get("doc_no") or "").strip()
    if not ref or not device_hash:
        return False
    signatures = collect_signatures_map(rec)
    sig_fp = hashlib.sha256(
        json.dumps(signatures, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:20]
    archived = st.session_state.setdefault("auto_archived_refs", set())
    if not isinstance(archived, set):
        archived = set(archived or [])
        st.session_state.auto_archived_refs = archived
    close_uid = str(st.session_state.get("_kh_close_record_uid") or "").strip()
    last_fp_key = f"_arch_sig_fp_{close_uid or ref}"
    already = bool(close_uid) and close_uid in archived
    if already and st.session_state.get(last_fp_key) == sig_fp:
        archived.add(close_uid)
        return False
    _auto_save = save_archive_record_now(rec, device_hash)
    ok = bool(_auto_save.get("ok") or _auto_save.get("local_ok"))
    if ok:
        saved_uid = str(st.session_state.get("_kh_close_record_uid") or close_uid or "").strip()
        if saved_uid:
            archived.add(saved_uid)
        st.session_state.auto_archived_refs = archived
        st.session_state.last_auto_archive_ref = ref
        st.session_state[last_fp_key] = sig_fp
    return ok
auto_save_to_archive = _khafar_wrap_manual_archive(auto_save_to_archive, 'auto_save_to_archive')


# أعمدة خفيفة لقائمة الأرشيف — الصور والتواقيع تُستدعى لاحقاً من archive_media.
_MEDIA_LIST_MARK = "1" * 48
_RECORDS_LIST_COLS = (
    "id, doc_no, form_id, form_title, category, party_name, party_id, plate_no, "
    "gps_coords, created_at, fields_json, legal_text, "
    "citizen_auth_mode, officer_auth_mode, duty_auth_mode, verify_hash, device_hash, "
    "officer_full, duty_full, dept_name, receiver_name, receiver_role, "
    "max(length(COALESCE(citizen_stamp_b64,'')), CASE WHEN EXISTS (SELECT 1 FROM archive_media m "
    "WHERE m.record_id = records.id AND m.slot = 'citizen_stamp_b64' AND length(m.payload) > 40) "
    "THEN 64 ELSE 0 END) AS _len_citizen_stamp, "
    "max(length(COALESCE(officer_stamp_b64,'')), CASE WHEN EXISTS (SELECT 1 FROM archive_media m "
    "WHERE m.record_id = records.id AND m.slot = 'officer_stamp_b64' AND length(m.payload) > 40) "
    "THEN 64 ELSE 0 END) AS _len_officer_stamp, "
    "max(length(COALESCE(duty_stamp_b64,'')), CASE WHEN EXISTS (SELECT 1 FROM archive_media m "
    "WHERE m.record_id = records.id AND m.slot = 'duty_stamp_b64' AND length(m.payload) > 40) "
    "THEN 64 ELSE 0 END) AS _len_duty_stamp, "
    "max(length(COALESCE(attachment_b64,'')), CASE WHEN EXISTS (SELECT 1 FROM archive_media m "
    "WHERE m.record_id = records.id AND m.slot = 'attachment_b64' AND length(m.payload) > 40) "
    "THEN 64 ELSE 0 END) AS _len_attachment"
)


def _fallback_local_archive_list() -> list:
    """قراءة محلية احتياطية حتى لا تختفي قائمة الأرشيف عند أي خطأ."""
    conn = None
    try:
        conn = db_connect()
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, doc_no, form_id, form_title, category, party_name, party_id, plate_no,
                   gps_coords, created_at, fields_json, legal_text, citizen_auth_mode,
                   officer_auth_mode, duty_auth_mode, verify_hash, device_hash,
                   officer_full, duty_full, dept_name, receiver_name, receiver_role
            FROM records
            ORDER BY id DESC
            """
        ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["archived_html"] = ""
            out.append(item)
        return out
    except Exception:
        _ARCHIVE_LOG.warning("fallback local archive list failed", exc_info=True)
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def search_records_db(q: str = "", device_hash: str = "", *, all_devices: bool = False) -> list:
    """كل المحاضر النصية لكل الشهور والسنوات. بلا LIMIT وبلا حصر بالشهر. الصور تُحمَّل لاحقاً."""
    conn = None
    try:
        conn = db_connect()
        try:
            (
                khafar_cloud_vault.ensure_archive_media(conn)
                if hasattr(khafar_cloud_vault, "ensure_archive_media")
                else khafar_cloud_vault._ensure_archive_media(conn)
            )
        except Exception:
            _ARCHIVE_LOG.warning("archive search media ensure failed", exc_info=True)
        conn.row_factory = sqlite3.Row
    except Exception:
        _ARCHIVE_LOG.warning("archive search connect failed; using fallback list", exc_info=True)
        return _fallback_local_archive_list()
    q = (q or "").strip()
    cols = _RECORDS_LIST_COLS
    try:
        if all_devices or not device_hash:
            if not q:
                rows = conn.execute(f"SELECT {cols} FROM records ORDER BY id DESC").fetchall()
            else:
                like = f"%{q}%"
                rows = conn.execute(
                    f"""
                    SELECT {cols} FROM records
                    WHERE party_id LIKE ? OR plate_no LIKE ? OR party_name LIKE ? OR doc_no LIKE ? OR form_title LIKE ? OR fields_json LIKE ?
                    ORDER BY id DESC
                    """,
                    (like, like, like, like, like, like),
                ).fetchall()
        else:
            if not q:
                rows = conn.execute(
                    f"SELECT {cols} FROM records WHERE device_hash=? ORDER BY id DESC",
                    (device_hash,),
                ).fetchall()
            else:
                like = f"%{q}%"
                rows = conn.execute(
                    f"""
                    SELECT {cols} FROM records
                    WHERE device_hash=? AND (
                        party_id LIKE ? OR plate_no LIKE ? OR party_name LIKE ? OR doc_no LIKE ? OR form_title LIKE ? OR fields_json LIKE ?
                    )
                    ORDER BY id DESC
                    """,
                    (device_hash, like, like, like, like, like, like),
                ).fetchall()
        try:
            deleted_index = khafar_cloud_vault._deleted_index_from_conn(conn)
        except Exception:
            _ARCHIVE_LOG.warning("archive search deleted-index load failed", exc_info=True)
            deleted_index = {"docs": set(), "ids": set(), "vhs": set()}
        out = []
        for r in rows:
            d = dict(r)
            if khafar_cloud_vault._row_is_deleted(d, deleted_index):
                continue
            # المحضر المقفل يبقى ظاهراً حتى لو تُركت حقول اختيارية فارغة.
            # مؤشرات خفيفة للإحصائيات بدل سحب Base64 الكامل.
            if int(d.pop("_len_citizen_stamp", 0) or 0) > 40:
                d["citizen_stamp_b64"] = _MEDIA_LIST_MARK
            if int(d.pop("_len_officer_stamp", 0) or 0) > 40:
                d["officer_stamp_b64"] = _MEDIA_LIST_MARK
            if int(d.pop("_len_duty_stamp", 0) or 0) > 40:
                d["duty_stamp_b64"] = _MEDIA_LIST_MARK
            if int(d.pop("_len_attachment", 0) or 0) > 40:
                d["attachment_b64"] = _MEDIA_LIST_MARK
            d["archived_html"] = ""
            out.append(d)
        return out
    except Exception:
        _ARCHIVE_LOG.warning("archive search query failed; using fallback list", exc_info=True)
        return _fallback_local_archive_list()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _drop_stale_archive_preview(keep_id: int) -> None:
    """يفرغ HTML المعاينة المؤقت لمحاضر أخرى عند التبديل."""
    try:
        stale = [
            key for key in list(st.session_state.keys())
            if str(key).startswith("_arch_dl_html_") and not str(key).endswith(f"_{int(keep_id)}")
        ]
        for key in stale:
            st.session_state.pop(key, None)
            st.session_state.pop(str(key).replace("_arch_dl_html_", "_arch_dl_name_"), None)
    except Exception:
        pass


def _enforce_single_archive_a4_preview() -> None:
    """معاينة A4 واحدة فقط في الأرشيف حتى لا تتراكم ملفات PDF في الذاكرة."""
    try:
        open_keys = [
            str(key)
            for key in list(st.session_state.keys())
            if str(key).startswith("chk_prev_") and bool(st.session_state.get(key))
        ]
        if len(open_keys) <= 1:
            st.session_state["_arch_active_prev"] = open_keys[0] if open_keys else ""
            return
        prev_active = str(st.session_state.get("_arch_active_prev") or "")
        newcomers = [key for key in open_keys if key != prev_active]
        keep = newcomers[-1] if newcomers else open_keys[-1]
        for key in open_keys:
            if key != keep:
                st.session_state[key] = False
        st.session_state["_arch_active_prev"] = keep
        gc.collect()
    except Exception:
        pass


def _rebuild_missing_archive_html(full: dict, arch_fields: dict | None, logo: str) -> str:
    """أعد توليد HTML للمعاينة والطباعة إذا كان archived_html فارغاً."""
    rec = dict(full or {})
    fields = arch_fields if isinstance(arch_fields, dict) else {}
    if not fields and isinstance(rec.get("fields"), dict):
        fields = rec.get("fields") or {}
    fid = str(rec.get("form_id") or "")
    logo_b64 = str(logo or "")
    try:
        if fid in {"sair_daily52", "daily52"} or str(rec.get("doc_no") or "").startswith("D52-"):
            from datetime import date as _date
            from sair_daily52 import build_daily52_a4, date_bundle

            g_iso = str(fields.get("g_iso") or fields.get("period_key") or "").strip()
            doc_no = str(rec.get("doc_no") or "")
            if not g_iso and doc_no.startswith("D52-") and len(doc_no) >= 12:
                raw = "".join(ch for ch in doc_no[4:] if ch.isdigit())
                if len(raw) >= 8:
                    g_iso = f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
            day = None
            if g_iso:
                try:
                    day = _date.fromisoformat(g_iso[:10])
                except Exception:
                    day = None
            dates = date_bundle(day, str(fields.get("hijri_override") or fields.get("hijri_date") or "") or None)
            return str(build_daily52_a4(fields, dates, logo_b64) or "")
        if fid.startswith("tak_"):
            import takmeel as _tk

            prepared = str(fields.get("prepared_by") or rec.get("party_name") or "")
            phone = str(fields.get("phone") or rec.get("party_id") or "")
            dates = fields.get("dates") if isinstance(fields.get("dates"), dict) else {}
            rows = fields.get("rows") if isinstance(fields.get("rows"), list) else []
            if fid == "tak_daily_incidents":
                payload = dict(fields)
                payload.setdefault("dates", dates)
                payload.setdefault("prepared_by", prepared)
                payload.setdefault("phone", phone)
                return str(_tk.build_daily_incidents_a4(payload, logo_b64) or "")
            if fid == "tak_accidents_daily":
                return str(_tk.build_accidents_a4(rows, dates, prepared, phone, logo_b64) or "")
            if fid == "tak_violations_daily":
                return str(_tk.build_violations_a4(rows, dates, prepared, phone, logo_b64) or "")
            if fid == "tak_injured_monthly":
                month_ar = str(fields.get("month_ar") or "")
                year = int(fields.get("year") or 0) or 2026
                return str(_tk.build_monthly_injured_a4(fields, month_ar, year, prepared, phone, logo_b64) or "")
            if fid == "tak_positive_tox_monthly":
                cases = fields.get("cases") if isinstance(fields.get("cases"), list) else []
                summary = fields.get("summary") if isinstance(fields.get("summary"), dict) else fields
                month_ar = str(fields.get("month_ar") or "")
                year = int(fields.get("year") or 0) or 2026
                return str(_tk.build_positive_tox_a4(cases, summary, month_ar, year, logo_b64) or "")
        if fid in {"min_patrol_breakdown", "sair_patrol_breakdown"}:
            from khafar_patrol_breakdown import _cfg, build_patrol_breakdown_a4

            unit = "accidents" if fid == "min_patrol_breakdown" else "sair"
            cfg = _cfg(unit)
            data = {
                "patrol_no": str(fields.get("patrol_no") or fields.get("رقم / نداء الدورية") or ""),
                "veh_model": str(fields.get("veh_model") or fields.get("نوع وطراز المركبة") or ""),
                "plate_no": str(fields.get("plate_no") or fields.get("رقم اللوحة الرسمية") or rec.get("plate_no") or ""),
                "odometer": str(fields.get("odometer") or fields.get("قراءة العداد") or ""),
                "hijri_dt": str(fields.get("hijri_dt") or fields.get("التاريخ الهجري") or ""),
                "tm": str(fields.get("tm") or fields.get("وقت حدوث التعطل") or ""),
                "location": str(fields.get("location") or fields.get("موقع التعطل") or ""),
                "fault_type": str(fields.get("fault_type") or ""),
                "fault_other": str(fields.get("fault_other") or ""),
                "veh_status": str(fields.get("veh_status") or fields.get("حالة المركبة") or ""),
                "alt_status": str(fields.get("alt_status") or fields.get("التغطية الميدانية") or ""),
            }
            return str(
                build_patrol_breakdown_a4(
                    cfg=cfg,
                    ref_no=str(rec.get("doc_no") or ""),
                    hijri_dt=data["hijri_dt"],
                    d=data,
                    off_rank=str(fields.get("off_rank") or fields.get("رتبة قائد الدورية") or ""),
                    off_name=str(fields.get("off_name") or fields.get("اسم قائد الدورية") or ""),
                    off_contact=str(fields.get("off_contact") or fields.get("رقم الجوال / الرقم العسكري") or ""),
                    narrative=str(fields.get("narrative") or fields.get("نص المحضر") or rec.get("legal_text") or ""),
                    sig_blocks=[],
                    seal_info=None,
                )
                or ""
            )
        if fid == "sair_report" or fid.startswith("sair_"):
            from sair import build_sair_a4_html

            if fid in {"sair_report", ""} or str(rec.get("form_title") or "").find("محضر سير") >= 0:
                return str(build_sair_a4_html(data=fields, logo_b64=logo_b64) or "")
    except Exception:
        pass
    try:
        form_def = TRAFFIC_FORMS.get(fid) if "TRAFFIC_FORMS" in globals() else None
        rebuilt = build_official_a4_html({**rec, "fields": fields}, form_def, logo_b64, interactive_sig=False)
        return str(rebuilt or "")
    except Exception:
        return ""


def get_record_by_id(rec_id: int) -> dict | None:
    """جلب سجل واحد كاملاً (بما فيه archived_html) عند المعاينة/الطباعة فقط."""
    conn = db_connect()
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM records WHERE id=? LIMIT 1", (int(rec_id),)).fetchone()
        if not row:
            return None
        record = dict(row)
        try:
            khafar_cloud_vault.hydrate_record_media(conn, record)
        except Exception:
            _ARCHIVE_LOG.warning("archive recall media hydrate failed", exc_info=True)
        _drop_stale_archive_preview(int(record.get("id") or 0))
    except Exception:
        _ARCHIVE_LOG.warning("archive recall get_record_by_id failed", exc_info=True)
        return None
    finally:
        conn.close()
    try:
        record = _heal_record_fields_in_memory(record)
    except Exception:
        _ARCHIVE_LOG.warning("archive recall field heal failed", exc_info=True)
    return record


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def count_archive_sections_db() -> dict:
    """عدّادات أقسام الأرشيف من نفس مصدر زر الأرشيف، دون سحب الصور."""
    counts = _kh_arch_sec.empty_archive_section_counts()
    conn = db_connect()
    try:
        try:
            khafar_cloud_vault._ensure_deleted_ids(conn)
            rows = conn.execute(
                """
                SELECT r.form_id, r.form_title, r.category
                FROM records r
                WHERE NOT EXISTS (
                    SELECT 1 FROM deleted_ids d
                    WHERE (COALESCE(d.record_id, '') != '' AND d.record_id = CAST(r.id AS TEXT))
                       OR (
                            COALESCE(d.record_id, '') = ''
                            AND COALESCE(d.verify_hash, '') != ''
                            AND d.verify_hash = r.verify_hash
                       )
                )
                """
            ).fetchall()
        except Exception:
            _ARCHIVE_LOG.warning("archive section counts with deleted_ids failed; using raw rows", exc_info=True)
            rows = conn.execute("SELECT form_id, form_title, category FROM records").fetchall()
        recs = [
            {"form_id": row[0], "form_title": row[1], "category": row[2]}
            for row in (rows or [])
        ]
        return _kh_arch_sec.tally_archive_sections(recs)
    except Exception:
        _ARCHIVE_LOG.warning("archive section counts failed", exc_info=True)
        return counts
    finally:
        conn.close()


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def count_records_db() -> int:
    """عدّ خفيف لزر الأرشيف دون تحميل صفوف السجلات أو الصور."""
    conn = db_connect()
    try:
        try:
            khafar_cloud_vault._ensure_deleted_ids(conn)
            row = conn.execute(
                """
                SELECT COUNT(*) FROM records r
                WHERE NOT EXISTS (
                    SELECT 1 FROM deleted_ids d
                    WHERE (COALESCE(d.record_id, '') != '' AND d.record_id = CAST(r.id AS TEXT))
                       OR (
                            COALESCE(d.record_id, '') = ''
                            AND COALESCE(d.verify_hash, '') != ''
                            AND d.verify_hash = r.verify_hash
                       )
                )
                """
            ).fetchone()
            return int((row[0] if row else 0) or 0)
        except Exception:
            _ARCHIVE_LOG.warning("archive live count with deleted_ids failed; using raw count", exc_info=True)
            row = conn.execute("SELECT COUNT(*) FROM records").fetchone()
            return int((row[0] if row else 0) or 0)
    finally:
        conn.close()


def _forget_archive_session(rec_key: str, doc_no: str = "") -> None:
    """يمسح معاينة هذا السجل من ذاكرة الجلسة حتى لا تُعاد قراءته بعد الحذف."""
    key = str(rec_key or "").strip()
    doc = str(doc_no or "").strip()
    if key:
        for prefix in (
            "_arch_dl_html_",
            "_arch_dl_name_",
            "confirm_del_",
            "prep_dl_",
        ):
            st.session_state.pop(f"{prefix}{key}", None)
    pending = st.session_state.get("_khafar_pending_archive_rec")
    if isinstance(pending, dict) and doc and str(pending.get("doc_no") or "").strip() == doc:
        st.session_state.pop("_khafar_pending_archive_rec", None)
    st.session_state.pop("_kh_vault_shard_index", None)
    st.session_state["_kh_archive_index_epoch"] = uuid.uuid4().hex


def delete_record_db(rec_id: int | str, device_hash: str = "", *, force: bool = False) -> bool:
    """يحذف السجل ووسائطه حسب id أو doc_no، ويسجّل شاهد حذف حتى لا تعيده السحابة."""
    conn = db_connect()
    removed = 0
    rid = 0
    doc_no = ""
    created_at = ""
    ok = False
    try:
        khafar_cloud_vault._ensure_archive_media(conn)
        khafar_cloud_vault._ensure_deleted_ids(conn)
        doc_hint = ""
        try:
            rid_lookup: int | None = int(rec_id)
        except (TypeError, ValueError):
            rid_lookup = None
            doc_hint = str(rec_id or "").strip()
        row = None
        if rid_lookup is not None:
            row = conn.execute(
                "SELECT id, doc_no, verify_hash, created_at, device_hash FROM records WHERE id=? LIMIT 1",
                (rid_lookup,),
            ).fetchone()
        if row is None and doc_hint:
            row = conn.execute(
                "SELECT id, doc_no, verify_hash, created_at, device_hash FROM records WHERE doc_no=? ORDER BY id DESC LIMIT 1",
                (doc_hint,),
            ).fetchone()
        if row is None:
            return False
        rid = int(row[0] or 0)
        doc_no = str(row[1] or "").strip()
        verify_hash = str(row[2] or "").strip()
        created_at = str(row[3] or "")
        owner = str(row[4] or "")
        if not force and device_hash and owner and owner != device_hash:
            return False
        khafar_cloud_vault.note_deleted_record(
            conn, doc_no="", record_id=rid, verify_hash=verify_hash
        )
        if rid:
            conn.execute("DELETE FROM archive_media WHERE record_id=?", (rid,))
        cur = conn.execute("DELETE FROM records WHERE id=?", (rid,))
        removed = int(cur.rowcount or 0)
        if removed < 1:
            conn.rollback()
            return False
        conn.commit()
        ok = True
    except Exception:
        _ARCHIVE_LOG.exception("archive delete failed")
        try:
            conn.rollback()
        except Exception:
            pass
        return False
    finally:
        try:
            conn.close()
        except Exception:
            pass
    if not ok:
        return False
    try:
        _clear_archive_count_caches()
    except Exception:
        pass
    try:
        khafar_cloud_vault.schedule_record_cloud_delete(rid, doc_no, created_at, DB_PATH)
    except Exception:
        pass
    return removed > 0


def render_device_bootstrap(
    server_has_uid: bool,
    shift_payload: dict | None,
    wipe: bool,
    duty_sig_b64: str = "",
    preferred_uid: str = "",
) -> None:
    """يبقي معرّف الجهاز في الكوكيز والتخزين المحلي دون إضافته إلى الرابط.
    التوقيع (duty_sig_b64) يُحفظ في localStorage فقط — وليس في الكوكيز — لتفادي حد 4KB.
    preferred_uid: معرّف الجلسة الاحتياطي يُعتمد فوراً إن لم يوجد معرّف في المتصفح.
    """
    light = shift_light_payload(shift_payload) if shift_payload else None
    shift_js = json.dumps(light, ensure_ascii=True) if light else "null"
    sig_js = json.dumps(str(duty_sig_b64 or ""), ensure_ascii=True)
    preferred_js = json.dumps(str(preferred_uid or ""), ensure_ascii=True)
    st.html(
        f"""
<script>
(function () {{
  var uidKey = "khafar_device_uid";
  var shiftKey = "khafar_shift";
  var dutySigKey = "{DUTY_SIG_LS_KEY}";
  var serverHasUid = {"true" if server_has_uid else "false"};
  var wipe = {"true" if wipe else "false"};
  var officialShift = {shift_js};
  var officialDutySig = {sig_js};
  var preferredUid = {preferred_js};
  function readCookie(name) {{
    var parts = (document.cookie || "").split("; ");
    for (var i = 0; i < parts.length; i++) {{
      var pair = parts[i].split("=");
      if (pair[0] === name) return decodeURIComponent(pair.slice(1).join("=") || "");
    }}
    return "";
  }}
  function writeCookie(name, value, maxAge) {{
    var line = name + "=" + encodeURIComponent(value) + "; max-age=" + maxAge + "; path=/; SameSite=Lax";
    try {{ document.cookie = line; }} catch (e) {{}}
    try {{
      if (window.parent && window.parent.document) window.parent.document.cookie = line;
    }} catch (e2) {{}}
  }}
  function uuid4() {{
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var bytes = new Uint8Array(16);
    if (window.crypto && crypto.getRandomValues) crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    var hex = [];
    for (var i = 0; i < 16; i++) hex.push(bytes[i].toString(16).padStart(2, "0"));
    return hex.slice(0, 4).join("") + "-" + hex.slice(4, 6).join("") + "-" + hex.slice(6, 8).join("") + "-" + hex.slice(8, 10).join("") + "-" + hex.slice(10).join("");
  }}
  function isUuid(v) {{
    return /^[0-9a-f]{{8}}-[0-9a-f]{{4}}-4[0-9a-f]{{3}}-[89ab][0-9a-f]{{3}}-[0-9a-f]{{12}}$/i.test(String(v || ""));
  }}
  function isIOS() {{
    try {{
      return /iPad|iPhone|iPod/i.test(navigator.userAgent || "")
        || (navigator.platform === "MacIntel" && (navigator.maxTouchPoints || 0) > 1);
    }} catch (e) {{ return false; }}
  }}
  function readQuery(name) {{
    try {{ return new URLSearchParams(window.location.search || "").get(name) || ""; }} catch (e) {{ return ""; }}
  }}
  function softReload() {{}}
  var uid = "";
  try {{ uid = localStorage.getItem(uidKey) || ""; }} catch (e) {{}}
  if (!uid) uid = readCookie(uidKey);
  var qUid = readQuery("duid");
  if (!isUuid(uid) && isUuid(qUid)) uid = qUid;
  if (!isUuid(uid) && isUuid(preferredUid)) uid = preferredUid;
  if (isUuid(uid)) {{
    try {{ localStorage.setItem(uidKey, uid); }} catch (e) {{}}
    writeCookie(uidKey, uid, 31536000);
  }}
  if (wipe) {{
    try {{ localStorage.removeItem(shiftKey); }} catch (e) {{}}
    try {{ localStorage.removeItem(dutySigKey); }} catch (e) {{}}
    writeCookie(shiftKey, "", 0);
    try {{
      if (!sessionStorage.getItem("khafar_wiped")) {{
        sessionStorage.setItem("khafar_wiped", "1");
        softReload();
        return;
      }}
      sessionStorage.removeItem("khafar_wiped");
    }} catch (e) {{}}
  }} else if (officialShift) {{
    var packed = JSON.stringify(officialShift);
    try {{ localStorage.setItem(shiftKey, packed); }} catch (e) {{}}
    writeCookie(shiftKey, packed, 31536000);
    if (officialDutySig) {{
      try {{ localStorage.setItem(dutySigKey, officialDutySig); }} catch (e) {{}}
    }}
  }} else {{
    var localShift = "";
    try {{ localShift = localStorage.getItem(shiftKey) || ""; }} catch (e) {{}}
    try {{
      if (localShift && !readCookie(shiftKey) && !sessionStorage.getItem("khafar_shift_sync")) {{
        sessionStorage.setItem("khafar_shift_sync", "1");
        try {{
          var parsed = JSON.parse(localShift);
          if (parsed && typeof parsed === "object") {{
            delete parsed.duty_sig_b64;
            localShift = JSON.stringify(parsed);
            try {{ localStorage.setItem(shiftKey, localShift); }} catch (e3) {{}}
          }}
        }} catch (e2) {{}}
        writeCookie(shiftKey, localShift, 31536000);
        softReload();
        return;
      }}
      sessionStorage.removeItem("khafar_shift_sync");
    }} catch (e) {{}}
  }}
  try {{
    if (!serverHasUid && !sessionStorage.getItem("khafar_uid_boot")) {{
      sessionStorage.setItem("khafar_uid_boot", "1");
      softReload();
    }}
  }} catch (e) {{}}
}})();
</script>
""",
        unsafe_allow_javascript=True,
    )
    # إخفاء شارات Streamlit Cloud (التاج / GitHub) من الغلاف الخارجي دون فراغ في الواجهة
    render_hide_st_cloud_badges()


def render_hide_st_cloud_badges() -> None:
    """يزرع CSS مرة واحدة في parent/top لإخفاء شارات Streamlit Cloud فقط (بدون Observer/Interval)."""
    components.html(
        """<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>html,body{margin:0;padding:0;width:0;height:0;overflow:hidden;}</style>
</head><body>
<script>
(function () {
  var STYLE_ID = "hide-st-cloud-badges";
  var CSS_TEXT = [
    '[class*="viewerBadge"], [class*="_viewerBadge"], [class*="_link_gzau3"],',
    '[class*="profileContainer"], [class*="_profileContainer"],',
    '[class*="profilePreview"], [class*="_profilePreview"],',
    'a[href*="streamlit.io"], a[href*="share.streamlit.io/user"],',
    'img[src*="avatars.githubusercontent.com"],',
    '[data-testid="manage-app-button"], [data-testid="stToolbar"],',
    'header[data-testid="stHeader"], footer',
    '{ display: none !important; visibility: hidden !important; opacity: 0 !important;',
    '  pointer-events: none !important; width: 0 !important; height: 0 !important; }',
    'iframe[height="0"]{height:0px!important;margin:-1rem 0 0 0!important;display:block!important;border:none!important;}'
  ].join("\\n");

  function plant(doc) {
    try {
      if (!doc || !doc.head) return;
      var style = doc.getElementById(STYLE_ID);
      if (!style) {
        style = doc.createElement("style");
        style.id = STYLE_ID;
        doc.head.appendChild(style);
      }
      style.textContent = CSS_TEXT;
    } catch (e) {}
  }

  try { plant(window.parent && window.parent.document); } catch (e) {}
  try { plant(window.top && window.top.document); } catch (e) {}
})();
</script>
</body></html>""",
        height=0,
        scrolling=False,
    )


# =====================================================================
# 5. قالب الطباعة الرسمي مقاس A4 بالترويسة الخماسية المعتمدة وشعار المرور
# =====================================================================
_PRINT_CROP_SLOTS = {
    "slot_duty",
    "slot_officer",
    "slot_citizen",
    "slot_p1",
    "slot_p2",
    "slot_p3",
    "slot_p4",
    "slot_p5",
    "slot_guarantor",
    "slot_bailed",
}


def tight_crop_print_stamp_b64(raw_b64: str, *, margin: int = 4) -> str:
    """قصّ الهوامش الفارغة والشفافة لصورة التوقيع أو البصمة قبل إدراجها في الطباعة."""
    payload = strip_signature_data_url(raw_b64)
    if not payload:
        return ""
    try:
        img = Image.open(io.BytesIO(base64.b64decode(payload)))
        img = ImageOps.exif_transpose(img).convert("RGBA")
        w, h = img.size
        if w < 2 or h < 2:
            return payload
        px = img.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 18 or (min(r, g, b) >= 242 and max(r, g, b) - min(r, g, b) <= 18):
                    px[x, y] = (255, 255, 255, 0)
        bbox = img.split()[-1].point(lambda v: 255 if v >= 18 else 0).getbbox()
        if not bbox:
            return payload
        left = max(0, bbox[0] - margin)
        top = max(0, bbox[1] - margin)
        right = min(w, bbox[2] + margin)
        bottom = min(h, bbox[3] + margin)
        cropped = img.crop((left, top, right, bottom))
        buf = io.BytesIO()
        cropped.save(buf, format="PNG", optimize=True)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return payload


def _slot_is_party_fingerprint(slot_id: str) -> bool:
    slot = str(slot_id or "")
    return slot.startswith("slot_p") or slot in {
        "slot_citizen",
        "slot_guarantor",
        "slot_bailed",
        "slot_party",
    }


def _stamp_prep_cache_get(cache_id: str) -> str:
    try:
        cache = st.session_state.get("_kh_stamp_prep_cache")
    except Exception:
        return ""
    if not isinstance(cache, dict):
        return ""
    return str(cache.get(cache_id) or "")


def _stamp_prep_cache_put(cache_id: str, value: str) -> None:
    if not cache_id or not value:
        return
    try:
        cache = st.session_state.get("_kh_stamp_prep_cache")
        if not isinstance(cache, dict):
            cache = {}
        if len(cache) > 24:
            cache = {}
        cache[cache_id] = value
        st.session_state["_kh_stamp_prep_cache"] = cache
    except Exception:
        pass


def _approved_document_cache_key(rec: dict) -> str:
    """بصمة خفيفة لمعرّف الوثيقة وأطوال/تجزئة التواقيع المعتمدة."""
    parts = [str((rec or {}).get("doc_no") or ""), str((rec or {}).get("form_id") or "")]
    signatures = collect_signatures_map(rec or {}, include_session=False)
    for key in sorted(signatures):
        value = str(signatures.get(key) or "")
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:12] if value else "0"
        parts.append(f"{key}:{len(value)}:{digest}")
    parts.append(str(len(str((rec or {}).get("legal_text") or ""))))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:24]


def _cached_active_doc_html(cache_key: str) -> str:
    try:
        cached = st.session_state.get("_kh_active_doc_cache")
    except Exception:
        return ""
    if not isinstance(cached, dict) or str(cached.get("key") or "") != str(cache_key or ""):
        return ""
    return str(cached.get("html") or "")


def _store_active_doc_html(cache_key: str, html: str, doc_no: str = "") -> None:
    if not cache_key or not str(html or "").strip():
        return
    try:
        previous = st.session_state.get("_kh_active_doc_cache")
        if isinstance(previous, dict) and str(previous.get("key") or "") != cache_key:
            st.session_state.pop("_kh_pdf_bytes_acc_live", None)
            st.session_state.pop("_kh_pdf_bytes_fp_acc_live", None)
        st.session_state["_kh_active_doc_cache"] = {
            "key": cache_key,
            "html": html,
            "doc_no": str(doc_no or ""),
        }
    except Exception:
        pass


def _prepare_print_slot_b64(b64: str, slot_id: str) -> str:
    raw = strip_signature_data_url(b64)
    if not raw:
        return ""
    cache_id = hashlib.sha256(f"{slot_id}|{raw}".encode("utf-8")).hexdigest()[:20]
    cached = _stamp_prep_cache_get(cache_id)
    if cached:
        return cached
    prepared_slot = _prepare_print_slot_b64_uncached(raw, slot_id)
    _stamp_prep_cache_put(cache_id, prepared_slot)
    return prepared_slot


def _prepare_print_slot_b64_uncached(raw: str, slot_id: str) -> str:
    looks_fp = False
    probe = None
    try:
        probe = Image.open(io.BytesIO(base64.b64decode(raw)))
        looks_fp = _stamp_looks_like_fingerprint(probe)
    except Exception:
        looks_fp = False
        probe = None
    if slot_id == "slot_duty":
        prepared = enhance_manager_signature_b64(raw) or raw
        saved_manager = str((get_manager_signature_settings() or {}).get("manager_sig_b64") or "").strip()
        if not prepared and saved_manager:
            prepared = enhance_manager_signature_b64(saved_manager) or saved_manager
        return prepared
    if slot_id == "slot_officer":
        prepared = prepare_declaration_stamp_b64(raw, fingerprint=False) or raw
    elif _slot_is_party_fingerprint(slot_id) or slot_id in _PRINT_CROP_SLOTS:
        wide_pen = False
        try:
            wide_pen = bool(probe) and probe.size[0] > int(probe.size[1] * 1.35) and not looks_fp
        except Exception:
            wide_pen = False
        force_fp = looks_fp or (_slot_is_party_fingerprint(slot_id) and not wide_pen)
        prepared = prepare_declaration_stamp_b64(raw, fingerprint=True if force_fp else None) or tight_crop_print_stamp_b64(raw)
    else:
        prepared = raw
    shrunk = _shrink_print_stamp_b64(prepared)
    if _slot_is_party_fingerprint(slot_id) or looks_fp:
        return _keep_visible_print_stamp(raw, shrunk or prepared)
    return shrunk


def _sig_slot_img(b64: str, slot_id: str) -> str:
    slot_style = (
        "max-height:48px; max-width:95%; object-fit:contain; "
        "display:block; margin:4px auto 0; background:#ffffff !important; "
        "mix-blend-mode:normal; border:none !important; box-shadow:none !important; "
        "visibility:visible; opacity:1;"
    )
    raw = _prepare_print_slot_b64(b64, slot_id)
    party_fp = _slot_is_party_fingerprint(slot_id)
    if party_fp and _stamp_b64_visible_pixels(raw) < 40 and _stamp_b64_visible_pixels(b64) >= 40:
        raw = _keep_visible_print_stamp(b64, raw)
    if raw and (not party_fp or _stamp_b64_visible_pixels(raw) >= 40):
        return (
            f"<img id='{slot_id}' class='sig-slot-img' "
            f"src='data:image/png;base64,{raw}' "
            f"style='{slot_style}' />"
        )
    return (
        f"<img id='{slot_id}' class='sig-slot-img' src='' alt='' "
        f"style='{slot_style} display:none;' />"
    )


def _stable_form_session_key() -> str:
    """مفتاح جلسة ثابت لا يتغير عند إدخال الرقم المرجعي اليدوي (doc_no)."""
    return str(st.session_state.get("auto_doc_no") or st.session_state.get("doc_no") or "doc")


_PARTY_PAD_IDS = frozenset({
    "citizen", "p1", "p2", "p3", "p4", "p5",
    "guarantor", "bailed", "receiver", "agent", "observer",
})


def ensure_doc_sig_nonce() -> str:
    """معرّف جلسة التوقيع للوثيقة الحالية — ثابت طوال العمل على نفس السجل."""
    nonce = str(st.session_state.get("_doc_sig_nonce") or "").strip()
    if nonce:
        return nonce
    return rotate_doc_sig_nonce(clear_party_sigs=False)


def rotate_doc_sig_nonce(*, clear_party_sigs: bool = True) -> str:
    """
    يولّد `_doc_sig_nonce` جديداً لعزل تواقيع المواطنين بين المعاملات.
    لا يمس توقيع مستلم الخفر / المدير المحفوظ في SQLite.
    """
    nonce = uuid.uuid4().hex[:12]
    st.session_state["_doc_sig_nonce"] = nonce
    if clear_party_sigs:
        st.session_state.citizen_stamp_b64 = ""
        st.session_state.party_stamps = {}
        live = dict(st.session_state.get("live_sig_pads") or {})
        for pad_key in list(live.keys()):
            if str(pad_key) not in ("officer", "duty", "manager"):
                live.pop(pad_key, None)
        st.session_state.live_sig_pads = live
        for state_key in list(st.session_state.keys()):
            sk = str(state_key)
            if sk.startswith("doc_sig_pad_"):
                del st.session_state[state_key]
            elif sk.startswith("_sigpad_ts_doc_"):
                del st.session_state[state_key]
            elif sk.startswith("_sig_pad_frozen_img_"):
                del st.session_state[state_key]
    st.session_state["_doc_sig_storage_purge"] = True
    return nonce


def inject_party_sig_storage_cleanup(nonce: str | None = None) -> None:
    """يمسح مسودات الأطراف فقط عند سجل جديد أو إعادة ضبط صريحة، دون مسح جلسة الاعتماد الحالية."""
    nonce = str(nonce or ensure_doc_sig_nonce() or "").strip()
    if not st.session_state.pop("_doc_sig_storage_purge", False):
        return
    st.session_state["_doc_sig_purge_nonce"] = nonce
    components.html(
        f"""<!DOCTYPE html><html><body><script>
(function () {{
  var NONCE = {json.dumps(nonce)};
  var KEEP = {{
    khafar_duty_sig: 1,
    khafar_manager_sig: 1,
    pad_officer: 1,
    pad_duty: 1,
    pad_manager: 1
  }};
  function shouldKill(k) {{
    if (!k || KEEP[k]) return false;
    if (k.indexOf("khafar_pad_") === 0) return true;
    if (k.indexOf("khafar_doc_sig::") === 0) {{
      return k.indexOf("khafar_doc_sig::" + NONCE + "::") !== 0;
    }}
    if (k.indexOf("khafar_doc_sig_") === 0) return true;
    if (k.indexOf("khafar_draft_sig_") === 0 && k.indexOf("khafar_draft_sig_settings_") !== 0) return true;
    if (/^pad_(citizen|p\\d+|guarantor|bailed|receiver|agent|observer)/.test(k)) return true;
    return false;
  }}
  function wipe(store) {{
    if (!store) return;
    try {{
      var kill = [];
      for (var i = 0; i < store.length; i++) {{
        var k = store.key(i);
        if (shouldKill(k)) kill.push(k);
      }}
      for (var j = 0; j < kill.length; j++) {{
        try {{ store.removeItem(kill[j]); }} catch (e) {{}}
      }}
    }} catch (e2) {{}}
  }}
  wipe(window.localStorage);
  wipe(window.sessionStorage);
  try {{ wipe(window.parent.localStorage); }} catch (e3) {{}}
  try {{ wipe(window.parent.sessionStorage); }} catch (e4) {{}}
}})();
</script></body></html>""",
        height=0,
    )


def purge_closed_form_runtime(*, clear_form_media: bool = True, clear_pdf_keys: bool = True) -> None:
    """امسح مسودات التوقيع المؤقتة وكاش PDF للنموذج المغلق، مع الإبقاء على توقيع المناوب."""
    for key in list(st.session_state.keys()):
        sk = str(key)
        if clear_pdf_keys and (
            sk.startswith("_kh_pdf_bar_")
            or sk.startswith("_kh_pdf_prep_btn_")
            or sk.startswith("_kh_show_a4_prev_")
            or sk.startswith("_kh_pdf_arm_")
            or sk.startswith("_kh_pdf_arm_fp_")
            or sk.startswith("_arch_dl_html_")
            or sk.startswith("_arch_dl_name_")
        ):
            st.session_state.pop(key, None)
        elif clear_form_media and (
            sk in {"attachments", "attachment_b64", "_a4_preview_html", "_last_pdf_bytes"}
            or sk.startswith("attachment_")
            or sk.startswith("_att_")
        ):
            st.session_state.pop(key, None)
    gc.collect()
    components.html(
        """<!DOCTYPE html><html><body><script>
(function () {
  function wipe(store) {
    if (!store) return;
    try {
      var kill = [];
      for (var i = 0; i < store.length; i++) {
        var k = store.key(i);
        if (!k) continue;
        if (k.indexOf("khafar_draft_sig_") === 0 && k.indexOf("khafar_draft_sig_settings_") !== 0) kill.push(k);
      }
      for (var j = 0; j < kill.length; j++) {
        try { store.removeItem(kill[j]); } catch (e) {}
      }
    } catch (e2) {}
  }
  wipe(window.sessionStorage);
  try { wipe(window.parent.sessionStorage); } catch (e3) {}
})();
</script></body></html>""",
        height=0,
    )


def _receiver_widget_keys(form_id: str) -> tuple[str, str]:
    stable = _stable_form_session_key()
    return f"receiver_name_{form_id}_{stable}", f"receiver_role_{form_id}_{stable}"


def _resolve_stamp_b64(*candidates) -> str:
    for item in candidates:
        text = str(item or "").strip()
        if text:
            return text
    return ""


def _live_pad_card(pad_id: str, title: str, subtitle: str) -> str:
    waiting = "✍️ بانتظار التوقيع..."
    return f"""
    <div class="live-pad-card" data-pad="{pad_id}">
        <div class="live-pad-title">{title}</div>
        <div class="live-pad-sub">{subtitle}</div>
        <div class="live-pad-status" id="padStatus_{pad_id}" data-status="waiting">{waiting}</div>
        <canvas id="pad_{pad_id}" class="live-pad-canvas" width="900" height="220"
            style="touch-action:none; user-select:none; -webkit-user-select:none; -webkit-touch-callout:none; cursor:crosshair;"></canvas>
        <div class="live-pad-actions no-print">
            <button type="button" class="clear-sig-btn" onclick="clearLivePad('{pad_id}')">🧹 مسح التوقيع</button>
        </div>
    </div>
    """


def _consume_live_sig_bridge() -> None:
    """مُعطّل عمداً — لا rerun من لوحات التوقيع الحي."""
    if "live_sig_bridge" in st.session_state:
        try:
            st.session_state.live_sig_bridge = ""
        except Exception:
            pass
    return


def _signer_id_for_pad(form_id: str, pad: str, values: dict) -> str:
    values = values or {}
    if form_id == "decl_flee_waiver" and pad == "p2":
        return str(values.get("cause_id") or "").strip()
    if form_id == "decl_animal_hit" and pad == "p2":
        return str(values.get("owner_id") or "").strip()
    if pad.startswith("p") and pad[1:].isdigit():
        return str(values.get(f"{pad}_id") or values.get("party_id") or "").strip()
    return str(
        values.get("agent_id")
        or values.get("party_id")
        or values.get("p1_id")
        or values.get("observer_name")
        or ""
    ).strip()


_WIDE_FIELD_KEYS = {
    "exterior_damages",
    "interior_inventory",
    "tow_truck_info",
    "legal_article",
    "release_condition",
    "impound_reason_cat",
}


def _field_is_wide(field: dict, value: str) -> bool:
    if field.get("a4_keep_pair"):
        return False
    if field.get("type") == "textarea":
        return True
    if field.get("key") in _WIDE_FIELD_KEYS:
        return True
    label = str(field.get("label") or "")
    if len(label) > 56 or len(value) > 96:
        return True
    return False


def _settlement_party_merged_cells(index: int, fields_map: dict) -> str:
    ordinal = _PARTY_ORDINALS[index]
    prefix = f"p{index}_"
    name = str(fields_map.get(f"{prefix}name") or "-").strip() or "-"
    nid = str(fields_map.get(f"{prefix}id") or "-").strip() or "-"
    phone = str(fields_map.get(f"{prefix}phone") or "-").strip() or "-"
    vehicle = str(fields_map.get(f"{prefix}vehicle") or "-").strip() or "-"
    role = str(fields_map.get(f"{prefix}role") or "-").strip() or "-"
    wall_party = wall_party_has_no_vehicle(fields_map, index) and bool(wall_waiver_kind(fields_map))
    capacity = str(fields_map.get(f"{prefix}capacity") or "").strip()
    agent = str(fields_map.get(f"{prefix}agent") or "").strip()
    wakala_no = str(fields_map.get(f"{prefix}wakala_no") or "").strip()
    wakala_date = str(fields_map.get(f"{prefix}wakala_date") or "").strip()
    amount = str(fields_map.get(f"{prefix}amount") or "").strip()
    identity = f"{name} | هوية: {nid} | جوال: {phone}"
    capacity_bits = [capacity] if capacity else []
    if capacity and "وكيل" in capacity:
        if agent:
            capacity_bits.append(agent)
        if wakala_no:
            wakala_line = f"وكالة {wakala_no}"
            if wakala_date:
                wakala_line += f" بتاريخ {wakala_date}"
            capacity_bits.append(wakala_line)
    capacity_text = " — ".join(part for part in capacity_bits if part)
    role_line = role
    if amount and "مبلغ مالي" in role:
        role_line = f"{role} وقدره: {amount}"
    if wall_party:
        location = str(fields_map.get("wall_location") or "").strip()
        wall_capacity = str(fields_map.get("wall_capacity") or "").strip()
        ownership = str(fields_map.get("wall_ownership") or "").strip()
        deed = str(fields_map.get("wall_deed_no") or "").strip()
        shop = str(fields_map.get("wall_shop_name") or "").strip()
        damages = display_choice(fields_map.get("wall_damage")) or ""
        bits = [part for part in (
            location,
            role_line,
            wall_capacity,
            ownership,
            f"مستند {deed}" if deed else "",
            shop,
            damages,
        ) if part]
        vehicle_line = " | ".join(bits) or role_line
        vehicle_label = "العين المتضررة والصفة"
    elif capacity_text:
        vehicle_line = f"{vehicle} — {role_line} ({capacity_text})"
        vehicle_label = "المركبة والصفة"
    else:
        vehicle_line = f"{vehicle} — {role_line}"
        vehicle_label = "المركبة والصفة"
    return (
        f"<td class='lbl half settlement-lbl-id'>{html.escape(f'بيانات الطرف {ordinal}')}</td>"
        f"<td class='val half settlement-val-id'>{html.escape(identity)}</td>"
        f"<td class='lbl half settlement-lbl-veh'>{html.escape(vehicle_label)}</td>"
        f"<td class='val half settlement-val-veh'>{html.escape(vehicle_line)}</td>"
    )


def _settlement_elastic_level(n_parties: int, has_photos: bool) -> str:
    """مستويات التمدد الذكي لإقرار الصلح فقط: a فخم / b متوسط / c مدمج."""
    n = max(2, min(5, int(n_parties or 2)))
    if n == 2 and not has_photos:
        return "a"
    if (n == 3 and not has_photos) or (n == 2 and has_photos):
        return "b"
    return "c"


def _settlement_elastic_css(level: str, n_parties: int, has_photos: bool) -> str:
    """CSS محصور في #a4Sheet.settlement-elastic — لا يؤثر على بقية النماذج."""
    n = max(2, min(5, int(n_parties or 2)))
    if level == "a":
        tbl_pad, tbl_fs, tbl_lh = "11px 12px", "13.5px", "1.55"
        legal_flex, legal_pad, legal_fs, legal_lh = "1 1 auto", "18px 20px", "13.8px", "2.0"
        pad_min, off_h = "55px", "115px"
        sheet_pad_top, sheet_pad_side, sheet_pad_bot = "8mm", "9mm", "8mm"
    elif level == "b":
        tbl_pad, tbl_fs, tbl_lh = "7.5px 10px", "12.5px", "1.45"
        legal_flex = "1 1 auto" if not has_photos else "0 0 auto"
        legal_pad, legal_fs, legal_lh = "12px 16px", "12.8px", "1.75"
        pad_min, off_h = "52px", "100px"
        sheet_pad_top, sheet_pad_side, sheet_pad_bot = "7.5mm", "8.5mm", "7.5mm"
    else:
        tbl_pad, tbl_fs, tbl_lh = "5px 8px", "11.5px", "1.36"
        legal_flex, legal_pad, legal_fs, legal_lh = "0 0 auto", "9px 14px", "11.6px", "1.52"
        pad_min, off_h = "48px", "90px"
        sheet_pad_top, sheet_pad_side, sheet_pad_bot = "7mm", "8mm", "7mm"
    photo_h = "92px" if (has_photos and n >= 4) else ("100px" if has_photos else "118px")
    party_name_fs = "11px" if level != "c" else "10.5px"
    # عرض أولي أوسع لـ 4–5 أطراف حتى تُفرد الجداول أفقياً قبل قص PDF (200×287mm)
    wide_w = "285mm" if n == 4 else ("310mm" if n >= 5 else "")
    wide_css = ""
    if wide_w:
        wide_css = f"""
    #a4Sheet.settlement-elastic.settlement-parties-{n},
    .a4-sheet.settlement-elastic.settlement-parties-{n} {{
      width: {wide_w} !important;
      max-width: none !important;
      min-width: {wide_w} !important;
    }}
"""
    return f"""
    /* ===== إقرار الصلح والتنازل فقط: Smart Elastic Density ===== */
    #a4Sheet.settlement-elastic,
    .a4-sheet.settlement-elastic {{
      min-height: 280mm !important;
      height: auto !important;
      max-height: none !important;
      max-width: none !important;
      overflow: visible !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: flex-start !important;
      box-sizing: border-box !important;
      border: 2px solid #065F46 !important;
      outline: 1px solid #A7F3D0 !important;
      outline-offset: -5px !important;
    }}
    #a4Sheet.settlement-elastic.no-photos,
    .a4-sheet.settlement-elastic.no-photos {{
      min-height: 280mm !important;
      max-height: none !important;
      max-width: none !important;
      height: auto !important;
      overflow: visible !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl,
    #a4Sheet.settlement-elastic .a4-page-frame,
    #a4Sheet.settlement-elastic .legal-box,
    #a4Sheet.settlement-elastic .sig-footer {{
      max-width: none !important;
      width: 100% !important;
    }}
{wide_css}
    #a4Sheet.settlement-elastic .a4-top-cell {{
      padding: {sheet_pad_top} {sheet_pad_side} 0 {sheet_pad_side} !important;
    }}
    #a4Sheet.settlement-elastic .legal-wrap-cell {{
      padding: 0 {sheet_pad_side} !important;
      margin-top: 8px !important;
      margin-bottom: 6px !important;
      flex: {legal_flex} !important;
    }}
    #a4Sheet.settlement-elastic .sig-bottom-cell {{
      padding: 0 {sheet_pad_side} {sheet_pad_bot} {sheet_pad_side} !important;
      margin-top: auto !important;
    }}
    #a4Sheet.settlement-elastic .a4-row-bot,
    #a4Sheet.settlement-elastic .sig-footer {{
      margin-top: auto !important;
      flex: 0 0 auto !important;
      overflow: visible !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.lbl.half.settlement-lbl-id,
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.settlement-lbl-id {{
      width: 13% !important; max-width: 13% !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.val.half.settlement-val-id,
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.settlement-val-id {{
      width: 36% !important; max-width: 36% !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.lbl.half.settlement-lbl-veh,
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.settlement-lbl-veh {{
      width: 12% !important; max-width: 12% !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.val.half.settlement-val-veh,
    #a4Sheet.settlement-elastic table.data-tbl.cols-4 td.settlement-val-veh {{
      width: 39% !important; max-width: 39% !important;
    }}
    #a4Sheet.settlement-elastic table.data-tbl th,
    #a4Sheet.settlement-elastic table.data-tbl td,
    #a4Sheet.settlement-elastic table.data-tbl td.lbl,
    #a4Sheet.settlement-elastic table.data-tbl td.val {{
      padding: {tbl_pad} !important;
      font-size: {tbl_fs} !important;
      line-height: {tbl_lh} !important;
      vertical-align: middle !important;
    }}
    #a4Sheet.settlement-elastic .legal-box {{
      flex: {legal_flex} !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: flex-start !important;
      padding: {legal_pad} !important;
      margin-top: 6px !important;
      margin-bottom: 6px !important;
      box-sizing: border-box !important;
    }}
    #a4Sheet.settlement-elastic .legal-box .legal-body,
    #a4Sheet.settlement-elastic .legal-box .legal-title,
    #a4Sheet.settlement-elastic .legal-box .legal-letter-body {{
      font-size: {legal_fs} !important;
      line-height: {legal_lh} !important;
      text-align: justify !important;
      text-align-last: right !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-block {{
      display: flex !important;
      flex-direction: column !important;
      gap: 6px !important;
      width: 100% !important;
      margin-top: auto !important;
      page-break-inside: avoid !important;
      break-inside: avoid !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-parties,
    #a4Sheet.settlement-elastic .settlement-sig-officials,
    #a4Sheet.settlement-elastic .settlement-sig-row4 {{
      display: grid !important;
      gap: 10px !important;
      width: 100% !important;
      box-sizing: border-box !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-parties {{
      grid-template-columns: repeat({n}, minmax(0, 1fr)) !important;
      gap: 10px !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-officials {{
      grid-template-columns: 1fr 1fr !important;
      gap: 10px !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-row4 {{
      grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-card {{
      border: 1px solid #065F46 !important;
      background: #ffffff !important;
      box-sizing: border-box !important;
      padding: 4px 5px 5px 5px !important;
      display: flex !important;
      flex-direction: column !important;
      min-width: 0 !important;
      overflow: visible !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-card .sig-head {{
      font-size: 11px !important;
      font-weight: 800 !important;
      padding: 3px 5px !important;
      margin: 0 0 3px 0 !important;
      text-align: center !important;
      background: #F0FDF4 !important;
      border: 1px solid #065F46 !important;
      color: #064E3B !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-card .sig-person {{
      font-size: {party_name_fs} !important;
      font-weight: 700 !important;
      line-height: 1.25 !important;
      text-align: center !important;
      margin: 0 0 1px 0 !important;
      color: #000 !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-card .sig-role {{
      font-size: 10.2px !important;
      font-weight: 600 !important;
      line-height: 1.25 !important;
      text-align: center !important;
      margin: 0 0 3px 0 !important;
      color: #111 !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-pad {{
      flex: 1 1 auto !important;
      min-height: {pad_min} !important;
      display: flex !important;
      flex-direction: column !important;
      align-items: center !important;
      justify-content: flex-end !important;
      background: #ffffff !important;
      border: 1px dashed #C5D1C8 !important;
      border-radius: 4px !important;
      padding: 3px 4px 2px 4px !important;
      box-sizing: border-box !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-officials .settlement-sig-pad {{
      min-height: {off_h} !important;
    }}
    #a4Sheet.settlement-elastic.settlement-elastic-a .settlement-sig-pad {{
      min-height: 115px !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-hint {{
      font-size: 9.5px !important;
      font-weight: 600 !important;
      color: #6b7280 !important;
      text-align: center !important;
      margin-top: 2px !important;
      line-height: 1.1 !important;
    }}
    #a4Sheet.settlement-elastic .settlement-sig-pad img.sig-slot-img {{
      height: 44px !important;
      max-height: 46px !important;
      object-fit: contain !important;
      margin: 2px auto 0 auto !important;
    }}
    #a4Sheet.settlement-elastic.has-photos img.att-img,
    #a4Sheet.settlement-elastic.has-photos .report-attachments img {{
      width: 185px !important;
      max-width: 28% !important;
      height: 112px !important;
      object-fit: contain !important;
      background: #F8FAFC !important;
      padding: 4px !important;
      margin: 0 !important;
    }}
    #a4Sheet.settlement-elastic table.sig-tbl,
    #a4Sheet.settlement-elastic .sig-multi {{
      display: none !important;
    }}
    """


def _settlement_sig_card_html(header: str, name: str, role: str, inner: str) -> str:
    name_clean = str(name or "").strip()
    role_clean = _distinct_role(name_clean, str(role or "").strip())
    # لا تكرر عنوان الخانة داخل مربع التوقيع
    if name_clean in {"", "-", "—", "غير محدد"} or name_clean == str(header or "").strip():
        name_clean = ""
    if role_clean in {"", "-", "—"} or role_clean == name_clean or role_clean == str(header or "").strip():
        role_clean = ""
    name_html = f'<div class="sig-person">{html.escape(name_clean)}</div>' if name_clean else ""
    role_html = f'<div class="sig-role">{html.escape(role_clean)}</div>' if role_clean else ""
    return (
        '<div class="settlement-sig-card">'
        f'<div class="sig-head">{html.escape(header)}</div>'
        f"{name_html}{role_html}"
        f'<div class="settlement-sig-pad">{inner}'
        '<div class="settlement-sig-hint">التوقيع / البصمة</div></div></div>'
    )


def _data_table_rows(form_def: dict | None, fields_map: dict, dense: bool, form_id: str = "") -> str:
    def pair_cells(
        label: str,
        value: str,
        wide: bool,
        *,
        isolate: bool = False,
        multiline: bool = False,
    ) -> str:
        safe_label = html.escape(label)
        raw_val = str(value or "")
        if isolate:
            safe_value = (
                '<span class="rtl-iso" dir="ltr" style="direction:ltr;unicode-bidi:isolate;'
                'white-space:normal;display:inline;max-width:100%;overflow-wrap:anywhere;'
                'word-break:break-word;font-size:inherit;line-height:inherit;font-family:inherit;">'
                + html.escape(raw_val)
                + "</span>"
            )
        else:
            safe_value = html.escape(raw_val)
        # textarea: حافظ على فواصل الأسطر في خلية الجدول بعد escape
        if multiline:
            safe_value = safe_value.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
        val_cls = "val plate-val" if isolate else "val"
        if wide:
            return f"<td class='lbl'>{safe_label}</td><td class='{val_cls} span3' colspan='3'>{safe_value}</td>"
        return f"<td class='lbl half'>{safe_label}</td><td class='{val_cls} half'>{safe_value}</td>"

    if not form_def:
        rows = []
        for key, value in fields_map.items():
            shown = str(value or "-")
            rows.append(f"<tr>{pair_cells(str(key), shown, True)}</tr>")
        return "".join(rows)

    compact_settlement = form_id == "decl_settlement"
    compact_injury = form_id == "med_injury"
    if compact_injury:
        fields_map = _sync_med_injury_aliases(fields_map)
    party_count = _count_parties(fields_map) if compact_settlement else 0
    skip_keys = set()
    if compact_settlement:
        for index in range(1, party_count + 1):
            for suffix in (
                "name", "id", "phone", "vehicle", "role", "amount",
                "capacity", "wakala_no", "wakala_date", "agent",
            ):
                skip_keys.add(f"p{index}_{suffix}")
        skip_keys.update({"settlement_basis", "compensation", "injury_statement"})
        if wall_waiver_kind(fields_map):
            skip_keys.update({
                "wall_location", "wall_capacity", "wall_auth_doc", "wall_ownership",
                "wall_deed_no", "wall_shop_name", "wall_cr_no", "wall_damage",
                "wall_damage_detail", "wall_waiver_basis", "wall_compensation",
            })
    if compact_injury:
        # الحقول الفردية للمصابين تُعرض في جدول مستقل
        for index in range(1, 11):
            for suffix in ("name", "nationality", "age", "id", "health", "role"):
                skip_keys.add(f"inj{index}_{suffix}")
        skip_keys.update({"cases_mode", "other_injured", "party_name", "party_id", "plate_no"})

    rows = []
    pending = None
    parties_emitted = False
    injury_table_emitted = False
    for field in form_def["fields"]:
        key = str(field.get("key") or "")
        if key in skip_keys:
            continue
        if not _include_field_on_a4(field, fields_map):
            continue
        # بعد حقل العدد: أدرج جدول المصابين ثم أكمل وسيلة الوصول والتوجيه
        if compact_injury and key == "transport_way" and not injury_table_emitted:
            if pending:
                rows.append(
                    f"<tr>{pair_cells(pending[0], pending[1], True, isolate=pending[2], multiline=pending[3])}</tr>"
                )
                pending = None
            rows.append(_med_injury_persons_table_html(fields_map))
            injury_table_emitted = True
        shown = _resolve_select_display(fields_map, key, display_choice(fields_map.get(key, "-")) or "-")
        label = str(field.get("a4_label") or field["label"])
        # تسميات المفرد/الجمع في جدول A4 (مثل: اسم المصاب بدل المصاب الأول)
        if form_id in {"med_injury", "med_morgue"}:
            label = _field_display_label(form_id, {**field, "label": label}, fields_map)
        if key in _REF_FIELD_KEYS or any(tok in label for tok in _REF_LABEL_TOKENS):
            manual_shown = normalize_western_digits(str(fields_map.get("manual_ref_no") or "").strip())
            raw_shown = normalize_western_digits(str(fields_map.get(key, "") or "").strip())
            shown = manual_shown or raw_shown
            label = "رقم مرجعي" if (manual_shown or raw_shown) else label
            # لا تُعرض نقاط وهمية إن تُرك الرقم فارغاً
            if not shown:
                shown = ""
        sibling_key = field.get("a4_with")
        if sibling_key:
            sibling = str(fields_map.get(sibling_key, "") or "").strip()
            if sibling:
                shown = f"{shown} — {sibling}" if shown else sibling
        compose = field.get("a4_compose") or {}
        if isinstance(compose, dict) and compose.get("fmt"):
            mapping = {"value": shown}
            for compose_key in compose.get("keys") or []:
                mapping[compose_key] = str(fields_map.get(compose_key, "") or "").strip() or "-"
            shown = compose["fmt"].format_map(mapping)
            extra_key = compose.get("append_if")
            extra = str(fields_map.get(extra_key, "") or "").strip() if extra_key else ""
            if extra and compose.get("append_fmt"):
                if "أخرى" in str(fields_map.get(key, "") or ""):
                    shown = extra
                else:
                    shown += str(compose["append_fmt"]).replace("{extra}", extra)
        field = {**field, "label": label}
        isolate = (
            key in {"plate_no", "party_id", "awtar_no"} or key in _REF_FIELD_KEYS
            or "لوحة" in label or "plate" in key.lower() or label == "رقم مرجعي"
        )
        multiline = str(field.get("type") or "") == "textarea"
        wide = dense and _field_is_wide(field, shown)
        if not dense or wide:
            if pending:
                rows.append(
                    f"<tr>{pair_cells(pending[0], pending[1], True, isolate=pending[2], multiline=pending[3])}</tr>"
                )
                pending = None
            rows.append(
                f"<tr>{pair_cells(field['label'], shown, True, isolate=isolate, multiline=multiline)}</tr>"
            )
        elif pending is None:
            pending = (field["label"], shown, isolate, multiline)
        else:
            rows.append(
                "<tr>"
                + pair_cells(pending[0], pending[1], False, isolate=pending[2], multiline=pending[3])
                + pair_cells(field["label"], shown, False, isolate=isolate, multiline=multiline)
                + "</tr>"
            )
            pending = None
        if compact_settlement and key == "party_count" and not parties_emitted:
            if pending:
                rows.append(
                    f"<tr>{pair_cells(pending[0], pending[1], True, isolate=pending[2], multiline=pending[3])}</tr>"
                )
                pending = None
            for index in range(1, party_count + 1):
                rows.append(f"<tr>{_settlement_party_merged_cells(index, fields_map)}</tr>")
            if wall_waiver_kind(fields_map):
                basis = str(fields_map.get("wall_waiver_basis") or "-").strip() or "-"
                injury = display_choice(fields_map.get("wall_damage")) or "-"
                compensation = str(fields_map.get("wall_compensation") or "").strip()
                deed = str(fields_map.get("wall_deed_no") or "").strip()
                summary = f"{basis} | {injury}"
                if deed:
                    summary += f" | رقم المستند: {deed}"
                if compensation:
                    summary += f" | البيان: {compensation}"
            else:
                basis = str(fields_map.get("settlement_basis") or "-").strip() or "-"
                injury = str(fields_map.get("injury_statement") or "-").strip() or "-"
                compensation = str(fields_map.get("compensation") or "").strip()
                summary = f"{basis} | {injury}"
                if compensation:
                    summary += f" | العوض: {compensation}"
            rows.append(
                f"<tr>{pair_cells('أساس الصلح والإقرار المروري', summary, True, multiline=True)}</tr>"
            )
            parties_emitted = True
    if compact_injury and not injury_table_emitted:
        if pending:
            rows.append(
                f"<tr>{pair_cells(pending[0], pending[1], True, isolate=pending[2], multiline=pending[3])}</tr>"
            )
            pending = None
        rows.append(_med_injury_persons_table_html(fields_map))
        injury_table_emitted = True
    if pending:
        rows.append(
            f"<tr>{pair_cells(pending[0], pending[1], True, isolate=pending[2], multiline=pending[3])}</tr>"
        )
    return "".join(rows)


def _distinct_role(name: str, role: str) -> str:
    name = (name or "").strip()
    role = (role or "").strip()
    if not role or role == name:
        return ""
    return role


def _hit_run_sig_meta_html(name: str, detail: str) -> str:
    bits = []
    if name:
        bits.append(f'<div class="sig-person">{html.escape(name)}</div>')
    if detail:
        bits.append(f'<div class="sig-role">{html.escape(detail)}</div>')
    return "".join(bits) or "&nbsp;"


def _hit_run_duty_lines(manager_cfg: dict | None, duty_name_display: str, manager_auto: bool) -> tuple[str, str]:
    """سطر الاسم والرتبة ثم سطر المنصب مرة واحدة لعمود وحدة الحوادث."""
    cfg = manager_cfg if isinstance(manager_cfg, dict) else {}
    title_default = "رئيس وحدة الحوادث بقسم مرور العارضة"
    name = str(cfg.get("manager_name") or "").strip()
    rank = str(cfg.get("manager_rank") or cfg.get("rank") or "").strip()
    title = str(cfg.get("manager_title") or "").strip()
    display = str(duty_name_display or "").strip()
    if not name and "—" in display:
        left, right = display.split("—", 1)
        name = left.strip()
        if not title:
            title = right.strip()
    elif not name and display and display not in {
        title_default,
        "مدير وحدة الحوادث بقسم مرور العارضة",
        "رئيس وحدة الحوادث",
        "وحدة الحوادث",
        DEFAULT_MANAGER_TITLE,
    }:
        name = display
    for phrase in (
        title_default,
        "مدير وحدة الحوادث بقسم مرور العارضة",
        "رئيس وحدة الحوادث",
        "مدير وحدة الحوادث",
        "وحدة الحوادث",
    ):
        if phrase and phrase in name:
            name = name.replace(phrase, "").strip(" —-/")
    if rank and name and not name.startswith(rank):
        name_line = f"{rank}/ {name}"
    else:
        name_line = name
    if manager_auto or "رئيس وحدة الحوادث" in title or "رئيس وحدة الحوادث" in display:
        role_line = title_default
    elif title:
        role_line = title
    else:
        role_line = "وحدة الحوادث"
    if role_line and role_line in name_line:
        name_line = name_line.replace(role_line, "").strip(" —-/")
    return name_line, role_line


def _build_hit_run_sig_table_html(
    *,
    reporter_header: str,
    reporter_name: str,
    reporter_detail: str,
    reporter_inner: str,
    officer_name: str,
    officer_detail: str,
    officer_inner: str,
    duty_name: str = "",
    duty_detail: str = "",
    duty_inner: str = "",
    include_duty: bool = True,
) -> str:
    """جدول تواقيع إقرار الصدم والهروب: ثلاثة صفوف أفقية متوازية على مسطرة واحدة."""
    headers = [reporter_header or "توقيع وبصمة المبلّغ", "توقيع رجل المرور"]
    metas = [
        _hit_run_sig_meta_html(reporter_name, reporter_detail),
        _hit_run_sig_meta_html(officer_name, officer_detail),
    ]
    marks = [reporter_inner or "", officer_inner or ""]
    if include_duty:
        headers.append("وحدة الحوادث")
        metas.append(_hit_run_sig_meta_html(duty_name, duty_detail))
        marks.append(duty_inner or "")
    width = "33.33%" if include_duty else "50%"
    colgroup = "<colgroup>" + "".join(f"<col style='width:{width}'>" for _ in headers) + "</colgroup>"
    head = "".join(f"<th>{html.escape(title)}</th>" for title in headers)
    meta = "".join(f"<td>{cell}</td>" for cell in metas)
    mark = "".join(f"<td>{cell}</td>" for cell in marks)
    cols = 3 if include_duty else 2
    return (
        f"<table class='hit-run-sig-tbl' data-hit-run-sigs='{cols}'>"
        f"{colgroup}<tbody>"
        f"<tr class='hit-run-sig-head'>{head}</tr>"
        f"<tr class='hit-run-sig-meta'>{meta}</tr>"
        f"<tr class='hit-run-sig-mark'>{mark}</tr>"
        "</tbody></table>"
    )


def build_official_a4_html(rec: dict, form_def: dict | None, logo_b64: str, interactive_sig: bool = False) -> str:
    fields_map = rec["fields"] if isinstance(rec.get("fields"), dict) else {}
    parsed_fields = {}
    try:
        raw_fj = rec.get("fields_json")
        parsed_fields = raw_fj if isinstance(raw_fj, dict) else json.loads(raw_fj or "{}")
    except Exception:
        parsed_fields = {}
    if not isinstance(parsed_fields, dict):
        parsed_fields = {}
    if not isinstance(fields_map, dict):
        fields_map = {}
    public_now = any(
        (not str(k).startswith("__")) and str(v or "").strip() not in ("", "-", "None")
        for k, v in fields_map.items()
    )
    if (not public_now) and parsed_fields:
        fields_map = dict(parsed_fields)
    elif parsed_fields:
        for _fk, _fv in parsed_fields.items():
            if _fk not in fields_map or str(fields_map.get(_fk) or "").strip() in ("", "-", "None"):
                if str(_fv or "").strip() not in ("", "-", "None"):
                    fields_map[_fk] = _fv
    if not isinstance(fields_map, dict):
        fields_map = {}
    if str(rec.get("form_id") or "") == "med_injury":
        fields_map = _sync_med_injury_aliases(fields_map)
        rec = {**rec, "fields": fields_map}
        if not str(rec.get("party_name") or "").strip():
            rec["party_name"] = fields_map.get("party_name") or fields_map.get("inj1_name") or ""
        if not str(rec.get("party_id") or "").strip():
            rec["party_id"] = fields_map.get("party_id") or fields_map.get("inj1_id") or ""
        if not str(rec.get("plate_no") or "").strip() or str(rec.get("plate_no") or "").strip() == "-":
            rec["plate_no"] = fields_map.get("plate_no") or fields_map.get("inj1_role") or "-"
    if form_def:
        field_count = sum(1 for field in form_def["fields"] if _include_field_on_a4(field, fields_map))
    else:
        field_count = len(fields_map)
    dense = True
    form_id_early = str(rec.get("form_id") or "")
    if form_id_early == "decl_hit_run":
        rows_html = _hit_run_mod.build_hit_run_a4_tables_html(fields_map)
        data_tbl_cls = "data-tbl"
    else:
        rows_html = _data_table_rows(form_def, fields_map, dense, form_id_early)
        data_tbl_cls = "data-tbl cols-4"

    qr_payload = f"DOC:{rec['doc_no']}|ID:{rec['party_id']}|PLATE:{rec['plate_no']}|SEAL:{rec['verify_hash']}"
    awtar_qr = normalize_western_digits(str(fields_map.get("awtar_no") or "").strip())
    if awtar_qr:
        qr_payload += f"|AWTAR:{awtar_qr}"
    qr_b64 = generate_qr_png_b64(qr_payload)

    _logo = (logo_b64 or "").strip() or get_traffic_logo_b64()
    center_logo_html = (
        f"<img class='hdr-logo' src='data:image/png;base64,{_logo}' "
        f"style='width:88px!important;height:88px!important;max-width:88px!important;"
        f"max-height:88px!important;object-fit:contain!important;display:block;"
        f"margin:0 auto;padding:0;border:none;background:transparent;"
        f"-webkit-print-color-adjust:exact;print-color-adjust:exact;' "
        f"alt='شعار المرور' />"
        if _logo
        else "<div style='font-size:14px;font-weight:800;color:#000000;'>الإدارة العامة للمرور</div>"
    )

    is_medical = rec.get("category") == "إحالة طبية"
    is_letter = bool(form_def and form_def.get("is_official_letter"))
    citizen_mode = rec.get("citizen_auth_mode", "") or ""
    officer_mode = rec.get("officer_auth_mode", "") or ""
    duty_mode = rec.get("duty_auth_mode", "") or ""
    receiver_name = (rec.get("receiver_name") or "").strip()
    receiver_role = (rec.get("receiver_role") or "").strip()

    # فصل اسم المصاب/الحالة عن اسم المناوب المستلم في الإحالات الطبية
    if is_letter:
        recipient_title = (form_def or {}).get("recipient_role_title") or "المختص المستلم بحجز مرور أبو عريش"
        col1_header = "المختص المستلم (حجز مرور أبو عريش)"
        col1_top_name = receiver_name
        col1_role_line = _distinct_role(receiver_name, receiver_role)
        if col1_role_line == recipient_title or "حجز مرور أبو عريش" in col1_role_line:
            col1_role_line = ""
        citizen_pad_title = "لوحة توقيع: المختص المستلم بحجز مرور أبو عريش"
        citizen_pad_sub = " — ".join([x for x in (receiver_name, receiver_role) if x and x != recipient_title]) or recipient_title
    elif is_medical:
        col1_header = "جهة الاستلام (المستشفى / المختبر)"
        col1_top_name = receiver_name
        col1_role_line = _distinct_role(receiver_name or col1_header, receiver_role)
        citizen_pad_title = "لوحة توقيع: المختص المناوب المستلم"
        citizen_pad_sub = " — ".join([x for x in (receiver_name, receiver_role) if x]) or "جهة الاستلام"
    else:
        handover_agent = rec.get("form_id") == "decl_handover" and _is_agent_role(fields_map.get("receiver_role"))
        if handover_agent:
            col1_header = "توقيع المستلم (الوكيل الشرعي)"
            col1_top_name = str(fields_map.get("agent_name") or "").strip()
            agent_id = str(fields_map.get("agent_id") or "").strip()
            col1_role_line = f"هوية رقم: {agent_id}" if agent_id else ""
            citizen_pad_title = "لوحة توقيع: الوكيل الشرعي"
            citizen_pad_sub = " — ".join(part for part in (col1_top_name, col1_role_line) if part) or "الوكيل الشرعي"
        elif rec.get("form_id") == "decl_handover":
            col1_header = "توقيع المستلم"
            col1_top_name = str(fields_map.get("party_name") or rec.get("party_name") or "").strip()
            if col1_top_name in {"", "غير محدد", "-"}:
                col1_top_name = ""
            role_raw = str(fields_map.get("receiver_role") or "")
            role_txt = ""
            if _is_kin_receiver_role(role_raw):
                role_txt = _resolve_select_display(
                    fields_map, "kin_relation", str(fields_map.get("kin_relation") or "")
                )
            elif "أخرى" in role_raw:
                role_txt = _resolve_select_display(fields_map, "receiver_role", role_raw)
            if role_txt in {"", "-"}:
                role_txt = ""
            col1_role_line = role_txt
            citizen_pad_title = "لوحة توقيع: المستلم"
            citizen_pad_sub = " — ".join(part for part in (col1_top_name, col1_role_line) if part) or "المستلم"
        elif rec.get("form_id") == "min_wrong_viol":
            col1_header = "راصد المخالفة (محرر الإشعار)"
            col1_top_name = str(fields_map.get("observer_name") or "").strip() or (rec.get("party_name") or "").strip()
            if col1_top_name in {"", "غير محدد", "-"}:
                col1_top_name = ""
            col1_role_line = ""
            citizen_pad_title = "لوحة توقيع: راصد المخالفة"
            citizen_pad_sub = col1_top_name or "راصد المخالفة"
        elif rec.get("form_id") == "decl_hit_run":
            col1_header = "توقيع وبصمة المبلّغ"
            col1_top_name = str(fields_map.get("party_name") or rec.get("party_name") or "").strip()
            if col1_top_name in {"", "غير محدد", "-"}:
                col1_top_name = ""
            col1_role_line = str(fields_map.get("reporter_role") or "").strip()
            citizen_pad_title = "لوحة توقيع وبصمة: المبلّغ"
            citizen_pad_sub = col1_top_name or "المبلّغ"
        else:
            col1_header = "الطرف المعني"
            col1_top_name = (rec.get("party_name") or "").strip()
            if col1_top_name in {"", "غير محدد", "-"}:
                col1_top_name = ""
            col1_role_line = ""
            citizen_pad_title = "لوحة توقيع: المواطن / المقر / الطرف المعني"
            citizen_pad_sub = col1_top_name or "الطرف المعني"

    col1_name_html = (
        f'<div class="sig-person">{html.escape(col1_top_name)}</div>'
        if col1_top_name else ""
    )
    col1_role_html = (
        f'<div class="sig-role">{html.escape(col1_role_line)}</div>'
        if col1_role_line else ""
    )

    live_pads_early = rec.get("live_sig_pads") or {}
    if not isinstance(live_pads_early, dict):
        live_pads_early = {}
    fields_early = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
    citizen_stamp_now = _resolve_stamp_b64(
        rec.get("citizen_stamp_b64"),
        live_pads_early.get("citizen"),
        fields_early.get("__sig_citizen"),
    )
    officer_stamp_now = _resolve_stamp_b64(
        rec.get("officer_stamp_b64"),
        live_pads_early.get("officer"),
        fields_early.get("__sig_officer"),
        rec.get("saved_officer_sig_b64"),
        rec.get("duty_sig_b64"),
    )
    duty_stamp_now = _resolve_stamp_b64(
        rec.get("duty_stamp_b64"),
        live_pads_early.get("duty"),
        fields_early.get("__sig_duty"),
    )

    # توقيع مدير وحدة الحوادث المعتمد مركزياً يُدرج تلقائياً لجميع الأفراد (غير قابل للتعديل بدون الرمز السري)
    manager_auto, manager_cfg = manager_auto_signature_active()
    manager_duty_full = ""
    if manager_auto:
        duty_stamp_now = str(manager_cfg.get("manager_sig_b64") or "").strip()
        manager_duty_full = str(manager_cfg.get("display_name") or DEFAULT_MANAGER_TITLE)
        duty_mode = MANAGER_AUTH_MODE

    # تبقى لوحة التوقيع ظاهرة أثناء وضع التوقيع الحي حتى لا يُفقد الرسم عند التحديث
    needs_citizen_pad = interactive_sig and ("توقيع حي" in citizen_mode)
    needs_officer_pad = interactive_sig and ("توقيع حي" in officer_mode)
    # لا تُعرض لوحة توقيع وحدة الحوادث للأفراد عند تفعيل التوقيع المركزي للمدير
    needs_duty_pad = (not manager_auto) and interactive_sig and ("توقيع حي" in duty_mode)

    # إرشاد التوقيع يبقى في لوحة الرسم فوق الورقة، لا داخل خلايا المحضر
    guide_hint = ""

    # --- Citizen / receiver cell ---
    if citizen_stamp_now:
        citizen_box_inner = _sig_slot_img(citizen_stamp_now, "slot_citizen")
    elif needs_citizen_pad:
        citizen_box_inner = (
            "<div class='sig-guide'>"
            + _sig_slot_img("", "slot_citizen")
            + guide_hint
            + "</div>"
        )
    elif is_medical and "ختم وتوقيع" in citizen_mode:
        citizen_box_inner = """
        <div class='sig-guide sig-guide-print-clean' style='border:1px dashed #000000; border-radius:6px; padding:8px 6px; margin:3px 4px; font-size:12px; color:#000000; font-weight:600; line-height:1.6;'>
            التوقيع والختم الرسمي لجهة الاستلام
        </div>
        """
    elif "غياب" in citizen_mode or "امتناع" in citizen_mode:
        citizen_box_inner = "<div style='padding:16px 0; font-weight:600; color:#7f1d1d; font-size:12px;'>غياب الطرف / امتناع مثبت بالمحضر</div>"
    else:
        citizen_box_inner = _sig_slot_img("", "slot_citizen")

    # --- Officer cell ---
    if officer_stamp_now:
        officer_box_inner = _sig_slot_img(officer_stamp_now, "slot_officer")
    elif needs_officer_pad:
        officer_box_inner = (
            "<div class='sig-guide'>"
            + _sig_slot_img("", "slot_officer")
            + guide_hint
            + "</div>"
        )
    else:
        officer_box_inner = _sig_slot_img("", "slot_officer")

    form_id_now = str(rec.get("form_id") or "")
    form_title_now = str(rec.get("form_title") or "") + " " + str((form_def or {}).get("title") or "")
    is_toxicology = form_id_now == "med_toxicology" or "تحليل سموم" in form_title_now
    import khafar_med_age; khafar_med_age.register_catalog(locals(), globals())
    settlement_sig_parts = None
    settlement_elastic_css = ""

    # --- Duty cell ---
    if duty_stamp_now:
        # نفس رسمة التوقيع الأصلية (slot_duty) المستخدمة في بقية النماذج
        duty_box_inner = _sig_slot_img(duty_stamp_now, "slot_duty")
        if manager_auto:
            if is_toxicology:
                duty_box_inner += (
                    f'<div class="tox-auth-seal">{html.escape(TOX_AUTH_SEAL)}</div>'
                )
            else:
                duty_box_inner += '<div class="sig-approved-badge">مُصادق ومُعتمد نظاماً</div>'
    elif needs_duty_pad:
        duty_box_inner = (
            "<div class='sig-guide'>"
            + _sig_slot_img("", "slot_duty")
            + guide_hint
            + "</div>"
        )
    elif "ختم" in duty_mode or not duty_mode:
        if is_toxicology:
            duty_box_inner = (
                f'<div class="tox-auth-seal">{html.escape(TOX_AUTH_SEAL)}</div>'
            )
        else:
            duty_box_inner = (
                '<div style="display:inline-block; border:1.5px solid #000000; color:#000000; '
                'padding:3px 10px; border-radius:5px; font-size:12px; font-weight:700;">'
                "مُصادق ومُعتمد نظاماً"
                "</div>"
            )
    else:
        duty_box_inner = _sig_slot_img("", "slot_duty")

    # جدول التوقيعات: 3 أعمدة للنماذج العامة.
    # خطاب تحليل السموم فقط: صف علوي (استلام + ضابط الخفر) ثم مستطيل جازان بعرض كامل فوق QR.
    col_width = "50%" if is_toxicology else "33.3%"
    party_signers = _waiver_signers(form_id_now, fields_map)
    multi_sig = bool(party_signers)
    needs_party_live = multi_sig and interactive_sig and ("توقيع حي" in citizen_mode)

    def _sig_cell(header: str, name: str, role: str, inner: str) -> str:
        name_html = f'<div class="sig-person">{html.escape(name)}</div>' if name else ""
        role_html = f'<div class="sig-role">{html.escape(role)}</div>' if role else ""
        return (
            '<div class="sig-cell">'
            f'<div class="sig-head">{html.escape(header)}</div>'
            f"{name_html}{role_html}{inner}"
            "</div>"
        )

    if multi_sig:
        def _sig_td(header: str, name: str, role: str, inner: str, colspan: int = 1) -> str:
            span = f" colspan='{colspan}'" if colspan > 1 else ""
            name_html = f'<div class="sig-person">{html.escape(name)}</div>' if name else ""
            role_html = f'<div class="sig-role">{html.escape(role)}</div>' if role else ""
            return (
                f"<td class='sig-cell'{span}>"
                f"<div class='sig-head'>{html.escape(header)}</div>"
                f"{name_html}{role_html}{inner}"
                "</td>"
            )

        party_stamps = rec.get("party_stamps") or {}
        if not isinstance(party_stamps, dict):
            party_stamps = {}
        if isinstance(fields_map.get("__party_stamps"), dict):
            party_stamps = {**(fields_map.get("__party_stamps") or {}), **party_stamps}
        live_pads = rec.get("live_sig_pads") or {}
        if not isinstance(live_pads, dict):
            live_pads = {}
        if isinstance(fields_map.get("__live_sig_pads"), dict):
            live_pads = {**(fields_map.get("__live_sig_pads") or {}), **live_pads}
        # دمج signatures_json / party_stamps (مسار الأرشيف والمعاينة)
        _all_sigs = collect_signatures_map(
            rec,
            include_session=not bool(rec.get("_archive_view")),
        )
        for _sk, _sv in _all_sigs.items():
            if _sk in ("officer", "duty"):
                continue
            live_pads.setdefault(_sk, _sv)
            party_stamps.setdefault(_sk, _sv)
        sig_slots = []
        for signer in party_signers:
            pad = signer["pad"]
            pad_b64 = _resolve_stamp_b64(
                party_stamps.get(pad),
                live_pads.get(pad),
                fields_map.get(f"__sig_{pad}"),
                _all_sigs.get(pad),
                rec.get("citizen_stamp_b64") if pad in ("citizen", "p1", "guarantor") else "",
                party_stamps.get("citizen") if pad == "p1" else "",
                party_stamps.get("p1") if pad == "citizen" else "",
            )
            if needs_party_live and not pad_b64:
                inner = "<div class='sig-guide'>" + _sig_slot_img("", f"slot_{pad}") + "</div>"
            elif pad_b64:
                inner = _sig_slot_img(pad_b64, f"slot_{pad}")
            else:
                inner = _sig_slot_img("", f"slot_{pad}")
            sig_slots.append((signer["header"], signer["name"], signer["role"], inner))
        duty_name_now = manager_duty_full or str(rec.get("duty_full") or "")
        duty_name_line, duty_role_line = _hit_run_duty_lines(
            manager_cfg if manager_auto else {},
            duty_name_now,
            bool(manager_auto),
        )
        if is_toxicology:
            # صف علوي: الأطراف/الاستلام + ضابط الخفر — ثم مستطيل جازان بعرض كامل
            tox_top_slots = list(sig_slots)
            officer_name_tox = str(rec.get("officer_full") or "")
            tox_top_slots.append((TOX_OFFICER_SECTION, officer_name_tox, "", officer_box_inner))
            top_cols = min(3, max(2, len(tox_top_slots)))
            top_rows = []
            for start in range(0, len(tox_top_slots), top_cols):
                chunk = tox_top_slots[start:start + top_cols]
                last_span = (top_cols - len(chunk) + 1) if len(chunk) < top_cols else 1
                top_rows.append(
                    "<tr>"
                    + "".join(
                        _sig_td(*slot, last_span if index == len(chunk) - 1 else 1)
                        for index, slot in enumerate(chunk)
                    )
                    + "</tr>"
                )
            top_rows.append(
                "<tr>"
                f"<td class='sig-cell tox-auth-row' colspan='{top_cols}'>"
                f"<div class='sig-head'>{html.escape(TOX_AUTH_ENTITY)}</div>"
                f"<div class='tox-auth-body'>"
                f"<div class='sig-person tox-auth-name'>{html.escape(TOX_AUTH_NAME)}</div>"
                f"{duty_box_inner}"
                f"</div></td></tr>"
            )
            sig_table_html = (
                f"<table class='sig-tbl sig-multi sig-tbl-tox' data-tox-layout='2plus1'><tbody>"
                + "".join(top_rows)
                + "</tbody></table>"
            )
        elif form_id_now == "decl_settlement":
            # شبكة تواقيع ذكية لإقرار الصلح فقط — صف أطراف + صف اعتماد المرور
            # (يُعاد ضبط صف الطرفين+الاعتماد في صف واحد عند has_photos بعد حساب المرفقات)
            officer_print_name = str(rec.get("officer_full") or "").strip()
            if officer_print_name in {"", "-", "—", "غير محدد", "مستلم الخفر المناوب"}:
                officer_print_name = ""
            n_parties_sig = max(2, min(5, len(sig_slots)))
            party_cards = "".join(
                _settlement_sig_card_html(h, nm, role, inn)
                for h, nm, role, inn in sig_slots[:n_parties_sig]
            )
            official_cards = (
                _settlement_sig_card_html("مستلم الخفر المناوب", officer_print_name, "", officer_box_inner)
                + _settlement_sig_card_html(
                    "وحدة الحوادث",
                    duty_name_line if (duty_name_now or manager_auto) else "",
                    duty_role_line if (duty_name_now or manager_auto) else "",
                    duty_box_inner,
                )
            )
            _row4 = ""
            if n_parties_sig == 2 and len(sig_slots) >= 2:
                _row4 = (
                    _settlement_sig_card_html(sig_slots[0][0], sig_slots[0][1], sig_slots[0][2], sig_slots[0][3])
                    + _settlement_sig_card_html(sig_slots[1][0], sig_slots[1][1], sig_slots[1][2], sig_slots[1][3])
                    + _settlement_sig_card_html("مستلم الخفر المناوب", officer_print_name, "", officer_box_inner)
                    + _settlement_sig_card_html(
                        "وحدة الحوادث",
                        duty_name_line if (duty_name_now or manager_auto) else "",
                        duty_role_line if (duty_name_now or manager_auto) else "",
                        duty_box_inner,
                    )
                )
            settlement_sig_parts = {
                "party_cards": party_cards,
                "official_cards": official_cards,
                "n": n_parties_sig,
                "row4": _row4,
            }
            sig_table_html = (
                f'<div class="settlement-sig-block" data-settlement-sigs="{n_parties_sig}">'
                f'<div class="settlement-sig-parties">{party_cards}</div>'
                f'<div class="settlement-sig-officials">{official_cards}</div>'
                "</div>"
            )
        else:
            sig_slots.append(("مستلم الخفر المناوب", str(rec.get("officer_full") or ""), "", officer_box_inner))
            sig_slots.append((
                "وحدة الحوادث",
                duty_name_line if (duty_name_now or manager_auto) else "",
                duty_role_line if (duty_name_now or manager_auto) else "",
                duty_box_inner,
            ))
            grid_cols = 3 if len(sig_slots) <= 3 else 4
            sig_rows = []
            for start in range(0, len(sig_slots), grid_cols):
                chunk = sig_slots[start:start + grid_cols]
                last_span = (grid_cols - len(chunk) + 1) if len(chunk) < grid_cols else 1
                sig_rows.append(
                    "<tr>"
                    + "".join(
                        _sig_td(*slot, last_span if index == len(chunk) - 1 else 1)
                        for index, slot in enumerate(chunk)
                    )
                    + "</tr>"
                )
            colgroup = ""
            multi_cls = "sig-tbl sig-multi"
            if grid_cols == 4:
                multi_cls += " cols-4"
                colgroup = "<colgroup>" + "<col style='width:25%'>" * 4 + "</colgroup>"
            sig_table_html = (
                f"<table class='{multi_cls}'>{colgroup}<tbody>"
                + "".join(sig_rows)
                + "</tbody></table>"
            )
    else:
        duty_name_display = manager_duty_full or str(rec.get("duty_full") or "")
        duty_name_line, duty_role_line = _hit_run_duty_lines(
            manager_cfg if manager_auto else {},
            duty_name_display,
            bool(manager_auto),
        )
        if duty_name_display or manager_auto or duty_name_line:
            duty_name_html = _hit_run_sig_meta_html(duty_name_line, duty_role_line)
        else:
            duty_name_html = ""
        if is_toxicology:
            officer_name_tox = str(rec.get("officer_full") or "")
            officer_name_html = (
                f'<div class="sig-person">{html.escape(officer_name_tox)}</div>'
                if officer_name_tox else ""
            )
            sig_table_html = f"""
                <table class="sig-tbl sig-tbl-tox" data-tox-layout="2plus1">
                    <thead>
                        <tr>
                            <th style="width:50%;">{html.escape(col1_header)}</th>
                            <th style="width:50%;">{html.escape(TOX_OFFICER_SECTION)}</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td style="width:50%;">
                                {col1_name_html}
                                {col1_role_html}
                                {citizen_box_inner}
                            </td>
                            <td style="width:50%;">
                                {officer_name_html}
                                {officer_box_inner}
                            </td>
                        </tr>
                        <tr>
                            <td class="tox-auth-row" colspan="2">
                                <div class="sig-head">{html.escape(TOX_AUTH_ENTITY)}</div>
                                <div class="tox-auth-body">
                                    <div class="sig-person tox-auth-name">{html.escape(TOX_AUTH_NAME)}</div>
                                    {duty_box_inner}
                                </div>
                            </td>
                        </tr>
                    </tbody>
                </table>
            """
        else:
            officer_print_name = str(rec.get("officer_full") or "").strip()
            if form_id_now == "decl_handover" and officer_print_name in {"", "-", "—", "غير محدد", "مستلم الخفر المناوب"}:
                officer_print_name = ""
            officer_name_html = (
                f'<div class="sig-person">{html.escape(officer_print_name)}</div>'
                if officer_print_name else ""
            )
            if form_id_now == "decl_hit_run":
                party_id_now = str(fields_map.get("party_id") or rec.get("party_id") or "").strip()
                if party_id_now in {"", "-", "—", "غير محدد"}:
                    party_id_now = ""
                reporter_detail_bits = []
                if party_id_now:
                    reporter_detail_bits.append(f"هوية: {party_id_now}")
                if col1_role_line:
                    reporter_detail_bits.append(col1_role_line)
                officer_rank_now = str(
                    rec.get("officer_rank")
                    or fields_map.get("officer_rank")
                    or fields_map.get("off_rank")
                    or ""
                ).strip()
                if officer_rank_now in {"", "-", "—", "غير محدد", "مستلم الخفر المناوب"}:
                    officer_rank_now = "رجل المرور"
                duty_name_line, duty_role_line = _hit_run_duty_lines(
                    manager_cfg if manager_auto else {},
                    duty_name_display,
                    bool(manager_auto),
                )
                include_duty = bool(
                    str(duty_mode or "").strip()
                    or manager_auto
                    or duty_stamp_now
                    or duty_name_display
                )
                sig_table_html = _build_hit_run_sig_table_html(
                    reporter_header=col1_header,
                    reporter_name=col1_top_name,
                    reporter_detail=" — ".join(reporter_detail_bits),
                    reporter_inner=citizen_box_inner,
                    officer_name=officer_print_name,
                    officer_detail=officer_rank_now,
                    officer_inner=officer_box_inner,
                    duty_name=duty_name_line,
                    duty_detail=duty_role_line,
                    duty_inner=duty_box_inner,
                    include_duty=include_duty,
                )
            else:
                sig_table_html = f"""
                <table class="sig-tbl">
                    <thead>
                        <tr>
                            <th>{html.escape(col1_header)}</th>
                            <th>مستلم الخفر المناوب</th>
                            <th>وحدة الحوادث</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td style="width:{col_width};">
                                {col1_name_html}
                                {col1_role_html}
                                {citizen_box_inner}
                            </td>
                            <td style="width:{col_width};">
                                {officer_name_html}
                                {officer_box_inner}
                            </td>
                            <td style="width:{col_width};">
                                {duty_name_html}
                                {duty_box_inner}
                            </td>
                        </tr>
                    </tbody>
                </table>
            """

    live_pad_ids = []
    dock_cards = []
    _live_pads_map = rec.get("live_sig_pads") or fields_map.get("__live_sig_pads") or {}
    if not isinstance(_live_pads_map, dict):
        _live_pads_map = {}
    _party_stamps_map = rec.get("party_stamps") or fields_map.get("__party_stamps") or {}
    if not isinstance(_party_stamps_map, dict):
        _party_stamps_map = {}
    if needs_party_live:
        for signer in party_signers:
            live_pad_ids.append(signer["pad"])
            dock_cards.append(_live_pad_card(signer["pad"], signer["pad_title"], signer["sub"]))
    elif needs_citizen_pad:
        live_pad_ids.append("citizen")
        dock_cards.append(_live_pad_card("citizen", citizen_pad_title, citizen_pad_sub))
    if needs_officer_pad:
        live_pad_ids.append("officer")
        officer_pad_title = "لوحة توقيع: ضابط الخفر" if is_toxicology else "لوحة توقيع: مستلم الخفر المناوب"
        dock_cards.append(_live_pad_card("officer", officer_pad_title, rec.get("officer_full", "")))
    if needs_duty_pad:
        live_pad_ids.append("duty")
        duty_pad_title = (
            "لوحة توقيع: مصادقة إدارة مرور منطقة جازان"
            if is_toxicology
            else "لوحة توقيع: مصادقة وحدة الحوادث"
        )
        duty_pad_sub = (
            "إدارة مرور منطقة جازان"
            if is_toxicology
            else rec.get("duty_full", "")
        )
        dock_cards.append(_live_pad_card("duty", duty_pad_title, duty_pad_sub))

    preloaded_live_sigs = {}
    for pad_id in live_pad_ids:
        b64 = (
            str(_live_pads_map.get(pad_id) or "").strip()
            or str(_party_stamps_map.get(pad_id) or "").strip()
            or str(fields_map.get(f"__sig_{pad_id}") or "").strip()
        )
        if not b64 and pad_id == "citizen":
            b64 = citizen_stamp_now
        elif not b64 and pad_id == "officer":
            b64 = officer_stamp_now
        elif not b64 and pad_id == "duty":
            b64 = duty_stamp_now
        if b64:
            preloaded_live_sigs[pad_id] = b64

    live_dock_html = ""
    if dock_cards:
        live_dock_html = (
            '<div class="live-sig-dock no-print">'
            '<div class="live-sig-dock-head">✍️ لوحات التوقيع الحي بالإصبع (ارسم هنا — يُنسخ فوراً إلى خانات A4 محلياً بدون تحديث الصفحة)</div>'
            '<div class="live-sig-dock-grid">'
            + "".join(dock_cards)
            + "</div></div>"
        )

    form_id_now = str(rec.get("form_id") or "")
    show_atts = bool(rec.get("show_attachments_in_print", True))
    att_items = resolve_record_attachments(rec)
    attachment_block, image_count = build_attachment_section_html(att_items, show=show_atts)

    if is_letter:
        legal_box_title = "صيغة الخطاب الرسمي الموجه لحجز مرور محافظة أبو عريش:"
    elif is_medical:
        legal_box_title = ""
    elif str(rec.get("category") or "") == "إقرار":
        # الإقرارات الميدانية (شاملة الكفالة): يبدأ المربع مباشرة بنص الإقرار
        legal_box_title = ""
    else:
        legal_box_title = f"الصيغة النظامية المعتمدة ({rec['category']}):"
    cleaned_legal_text = normalize_official_legal_text(rec.get("legal_text") or "")
    banner_title = (form_def or {}).get("official_title") or rec["form_title"]
    text_len = len(re.sub(r"<[^>]+>", "", cleaned_legal_text or ""))
    rows_cnt = rows_html.count("<tr")
    sigs_cnt = len(party_signers) + (1 if is_toxicology else 2)
    # الصور المضغوطة لا تفرض dense إذا كان النص والجدول قصيرين
    images_force_dense = image_count > 0 and not (rows_cnt <= 5 and text_len <= 480)
    if (
        form_id_now == "decl_settlement"
        or sigs_cnt >= 4
        or rows_cnt >= 8
        or text_len > 620
        or images_force_dense
    ):
        tier = "dense"
    elif rows_cnt <= 5 and text_len <= 420:
        tier = "spacious"
    else:
        tier = "balanced"
    sheet_cls = f"a4-sheet a4-paper a4-page print-area a4-tier-{tier}"
    if tier == "dense":
        sheet_cls += " a4-dense-print"
    sheet_cls += " has-photos" if image_count > 0 else " no-photos"
    # Smart Elastic Density — محصور في إقرار الصلح والتنازل فقط
    if form_id_now == "decl_settlement":
        _n_parties = _count_parties(fields_map)
        _has_photos = image_count > 0
        _elastic = _settlement_elastic_level(_n_parties, _has_photos)
        sheet_cls += f" settlement-elastic settlement-elastic-{_elastic} settlement-parties-{_n_parties}"
        settlement_elastic_css = _settlement_elastic_css(_elastic, _n_parties, _has_photos)
        if (
            settlement_sig_parts
            and int(settlement_sig_parts.get("n") or 0) == 2
            and _has_photos
            and settlement_sig_parts.get("row4")
        ):
            sig_table_html = (
                '<div class="settlement-sig-block" data-settlement-sigs="2-row4">'
                f'<div class="settlement-sig-row4">{settlement_sig_parts["row4"]}</div>'
                "</div>"
            )
    gps_line_html = gps_header_line(str(rec.get("gps_coords") or ""))

    doc = f"""
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="format-detection" content="telephone=no">
<title>{rec['doc_no']} - {banner_title}</title>
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700;800;900&family=Tajawal:wght@500;600;700;800;900&display=swap');
    *, *::before, *::after {{ box-sizing: border-box; font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important; }}
    __SETTLEMENT_ELASTIC_CSS__
    /* ورقة A4 معزولة داخل iframe: نص أسود عريض فوق خلفية بيضاء */
    html, body {{ color-scheme: light; direction: rtl; }}
    body {{ margin: 0; padding: 0; background: #DDE5DF; direction: rtl; text-align: right; color: #111827; }}
    .a4-sheet, .a4-paper,
    .a4-paper table, .a4-sheet table, .a4-paper thead, .a4-paper tbody, .a4-paper tr,
    .a4-sheet thead, .a4-sheet tbody, .a4-sheet tr,
    .a4-paper .hdr, .a4-sheet .hdr,
    .a4-paper .sig-footer, .a4-sheet .sig-footer,
    .a4-paper .sig-tbl, .a4-sheet .sig-tbl,
    .a4-paper .sig-grid, .a4-sheet .sig-grid,
    .a4-paper .footer-qr, .a4-sheet .footer-qr {{
        direction: rtl !important;
    }}
    .a4-paper th, .a4-paper td, .a4-sheet th, .a4-sheet td {{
        text-align: right !important;
    }}
    .a4-paper .sig-tbl th, .a4-paper .sig-tbl td, .a4-sheet .sig-tbl th, .a4-sheet .sig-tbl td,
    .a4-paper .sig-cell, .a4-sheet .sig-cell, .a4-paper .sig-head, .a4-sheet .sig-head {{
        text-align: center !important;
    }}
    .toolbar {{
        max-width: 210mm; margin: 0 auto 8px auto; display: block;
        background: #0f3d2e; border: 1px solid #d4a853; padding: 10px; border-radius: 10px;
        box-sizing: border-box;
    }}
    .print-btn {{
        width: 100% !important; max-width: none !important; display: block; box-sizing: border-box;
        background: linear-gradient(135deg, #d4a853 0%, #a37a2c 100%); color: #fff; border: none;
        padding: 12px 18px; font-size: 15px; font-weight: 800; border-radius: 8px; cursor: pointer;
        text-align: center;
    }}
    .live-sig-dock {{
        max-width: 794px; margin: 0 auto 14px auto; background: #101820; border: 1px solid #1e6b50;
        border-radius: 12px; padding: 12px 14px 16px 14px;
    }}
    .live-sig-dock-head {{
        color: #f3cc7a; font-weight: 800; font-size: 13px; margin-bottom: 10px; text-align: center;
    }}
    .live-sig-dock-grid {{
        display:flex; flex-direction:column; gap:12px;
    }}
    .live-pad-card {{
        background: #0b1218; border: 1px solid #243041; border-radius: 10px; padding: 10px;
    }}
    .live-pad-title {{ color: #e2e8f0; font-weight: 800; font-size: 12.5px; margin-bottom: 2px; }}
    .live-pad-sub {{ color: #94a3b8; font-size: 11px; margin-bottom: 4px; }}
    .live-pad-status {{
        text-align: center; font-size: 12px; font-weight: 800; line-height: 1.35;
        min-height: 18px; margin: 0 0 8px; color: #93c5fd;
    }}
    .live-pad-status[data-status="signing"] {{ color: #f3cc7a; }}
    .live-pad-status[data-status="saved"] {{ color: #34d399; }}
    .live-pad-status[data-status="waiting"] {{ color: #93c5fd; }}
    .live-pad-canvas {{
        width: 100%; height: 220px; border: 1.5px dashed #0d47a1; border-radius: 8px;
        background: #f8fafc; display: block;
        touch-action: none !important;
        user-select: none !important;
        -webkit-user-select: none !important;
        -webkit-touch-callout: none !important;
        -ms-touch-action: none !important;
    }}
    .live-pad-actions {{ margin-top: 6px; text-align: center; }}
    .clear-sig-btn {{
        font-size: 11px; padding: 4px 12px; cursor: pointer; border-radius: 6px;
        border: 1px solid #475569; background: #1e293b; color: #e2e8f0;
    }}
    .sig-guide {{ border: 1px dashed #94a3b8; border-radius: 6px; padding: 4px; min-height: 48px; }}
    .sig-guide-hint, .sig-mode-note {{ display: none !important; }}
    .sig-person {{ font-size: 12px; font-weight: 700; margin-bottom: 2px; }}
    .sig-role {{ font-size: 12px; font-weight: 600; color: #000000 !important; margin-bottom: 3px; }}
    .sig-grid {{
        display: grid; margin-top: 10px; border: 1.4px solid #000000;
        page-break-inside: avoid; break-inside: avoid;
    }}
    .sig-cell {{
        border: 1.4px solid #000000 !important; text-align: center; padding: 4px 6px !important;
        min-height: 78px; line-height: 1.3 !important; color: #000000 !important;
        overflow: visible !important; height: auto !important; max-height: none !important;
    }}
    .sig-head {{
        background: #EEF3F0 !important; color: #064E3B !important; font-size: 11.5px !important; font-weight: 800 !important;
        padding: 5px 8px !important; line-height: 1.3 !important; border: 1.4px solid #000000 !important;
        height: auto !important; min-height: 0 !important; max-height: 28px !important; vertical-align: middle !important;
    }}
    .sig-grid .sig-person {{ font-size: 12px; }}
    .sig-grid .sig-role {{ font-size: 12px; }}
    .sig-grid .sig-slot-img, .sig-multi .sig-slot-img, .sig-tbl .sig-slot-img,
    img.sig-slot-img, img[id^="slot_"], #slot_duty, #slot_officer, #slot_citizen,
    #slot_p1, #slot_p2, #slot_p3, #slot_p4, #slot_p5, #slot_guarantor, #slot_bailed {{
        height: 44px !important; max-height: 46px !important; max-width: 92% !important;
        width: auto !important; object-fit: contain !important; display: block !important;
        margin: 2px auto !important;
        background: #ffffff !important; mix-blend-mode: normal !important;
        border: none !important; box-shadow: none !important; visibility: visible !important; opacity: 1 !important;
        filter: none;
    }}
    table.sig-tbl img#slot_duty, table.sig-tbl img#slot_officer,
    #slot_duty.sig-slot-img, #slot_officer.sig-slot-img,
    img#slot_duty, img#slot_officer {{
        height: 44px !important; max-height: 46px !important; max-width: 92% !important;
        width: auto !important; object-fit: contain !important; display: block !important;
        margin: 2px auto !important; opacity: 1 !important; filter: contrast(1.15);
        visibility: visible !important; background: #ffffff !important; mix-blend-mode: normal !important;
    }}
    .sig-approved-badge {{
        margin-top: 2px !important; margin-bottom: 1px !important; display: inline-block !important;
        border: 1.2px solid #000000 !important; padding: 1px 7px !important; border-radius: 4px !important;
        font-size: 9.5px !important; font-weight: 800 !important; line-height: 1.2 !important;
        color: #000000 !important; background: #ffffff !important;
    }}
    td.sig-cell img.sig-slot-img, .sig-cell img.sig-slot-img, table.sig-tbl td {{
        background: #ffffff !important; mix-blend-mode: normal !important;
        overflow: visible !important;
    }}
    .sig-guide {{ background: #ffffff !important; }}
    .ios-print-hint {{
        display: none; margin: 8px auto; max-width: 210mm; padding: 10px 12px;
        background: #fef2f2; border: 1px solid #f87171; border-radius: 8px;
        color: #b91c1c; font-size: 13px; font-weight: 700; text-align: center;
    }}
    @media print {{
        .sig-tbl .sig-slot-img, .sig-grid .sig-slot-img, .sig-multi .sig-slot-img, img.sig-slot-img {{
            display: inline-block !important; visibility: visible !important; opacity: 1 !important;
            height: 44px !important; max-height: 46px !important;
            background: #ffffff !important; mix-blend-mode: normal !important;
            border: none !important; box-shadow: none !important;
            -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
        }}
        table.sig-tbl img#slot_duty, table.sig-tbl img#slot_officer,
        img#slot_duty, img#slot_officer {{
            height: 44px !important; max-height: 46px !important; max-width: 92% !important;
            margin: 2px auto !important; opacity: 1 !important; filter: contrast(1.15);
            -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
        }}
    }}
    @media screen {{
        body {{ padding: 8px !important; overflow-x: auto; overflow-y: visible !important; height: auto !important; }}
        .toolbar {{ width: 100%; max-width: 100%; padding: 8px; box-sizing: border-box; }}
        .print-btn {{ width: 100% !important; max-width: none !important; font-size: 14px; padding: 12px 14px; }}
        .kh-studio {{
            background: #DDE5DF !important;
            border: 1px solid #C5D1C8 !important;
            border-radius: 14px !important;
            padding: 18px !important;
            box-sizing: border-box !important;
        }}
        {_kps.studio_css()}
        .a4-preview-viewport, #a4PreviewViewport, #kh-preview-viewport {{
            direction: ltr !important;
            text-align: center !important;
            width: 100% !important;
            max-width: 100% !important;
            overflow: auto !important;
            padding: 12px !important;
            margin: 0 !important;
            height: 840px !important;
            min-height: 840px !important;
            max-height: none !important;
            box-sizing: border-box !important;
            background: #DDE5DF !important;
            display: block !important;
        }}
        .a4-page-frame {{
            direction: rtl !important;
            width: 100% !important;
            max-width: 794px !important;
            min-width: 0 !important;
            height: auto !important;
            min-height: 0 !important;
            max-height: 1220px !important;
            padding: 6mm 8mm !important;
            box-sizing: border-box !important;
            margin: 0 auto 12px auto !important;
            overflow: visible !important;
            overflow-x: visible !important;
            overflow-y: auto !important;
            background: #ffffff !important;
            position: relative !important;
            box-shadow: 0 10px 30px rgba(6, 78, 59, 0.12);
            transform-origin: top center !important;
        }}
        .a4-sheet, .a4-paper, #a4Sheet {{
            direction: rtl !important;
            width: 100% !important;
            height: auto !important;
            min-height: 281mm !important;
            max-height: none !important;
            box-sizing: border-box !important;
            margin: 0 auto !important;
            background: #ffffff !important;
            color: #000000 !important;
            padding: 0 !important;
            border: 2px solid #065F46 !important;
            outline: 1px solid #A7F3D0 !important;
            outline-offset: -5px !important;
            border-radius: 0 !important;
            overflow: visible !important;
            display: flex !important;
            flex-direction: column !important;
            justify-content: flex-start !important;
            box-shadow: none !important;
            transform-origin: top center !important;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
            color-adjust: exact !important;
        }}
        .a4-row {{ display: block !important; width: 100% !important; }}
        .a4-cell {{ display: block !important; width: 100% !important; }}
        .a4-row-mid {{ height: auto !important; flex: 0 0 auto !important; }}
        #a4Sheet.no-photos .a4-row-mid,
        .a4-sheet.a4-paper.no-photos .a4-row-mid {{
          flex: 1 1 auto !important;
          display: flex !important;
          flex-direction: column !important;
          min-height: 0 !important;
        }}
        .legal-wrap-cell {{ vertical-align: top !important; padding: 0 !important; margin-top: 12px !important; }}
        #a4Sheet.no-photos .legal-wrap-cell,
        .a4-sheet.a4-paper.no-photos .legal-wrap-cell {{
          flex: 1 1 auto !important;
          display: flex !important;
          flex-direction: column !important;
          margin-top: 12px !important;
          margin-bottom: 12px !important;
        }}
        .a4-row-bot, .sig-bottom-cell, .sig-footer {{ margin-top: auto !important; }}
        .sig-bottom-cell {{ vertical-align: bottom !important; padding: 0 !important; }}
        .sig-footer {{ padding-top: 14px !important; }}
        .a4-fit {{ display: contents !important; }}
        .a4-sheet, .a4-sheet p, .a4-sheet td, .a4-sheet th, .a4-sheet div, .a4-sheet span,
        .a4-paper, .a4-paper p, .a4-paper td, .a4-paper th, .a4-paper div, .a4-paper span {{
            color: #000000 !important;
            opacity: 1 !important;
        }}
        .a4-sheet .doc-banner, .a4-paper .doc-banner,
        .a4-sheet .doc-banner *, .a4-paper .doc-banner * {{
            color: #ffffff !important;
            background-color: #0f3d2e !important;
        }}
    }}
    @media only screen and (max-width: 767px) {{
        .a4-preview-viewport, #a4PreviewViewport, #kh-preview-viewport {{
            direction: ltr !important;
            text-align: center !important;
            width: 100% !important;
            max-width: 100% !important;
            overflow: auto !important;
            height: 540px !important;
            min-height: 520px !important;
            max-height: none !important;
            padding: 10px !important;
            box-sizing: border-box !important;
        }}
        .a4-page-frame {{
            width: 100% !important;
            max-width: 794px !important;
            min-width: 0 !important;
            margin: 0 auto !important;
            padding: 6mm 8mm !important;
            overflow: visible !important;
            box-sizing: border-box !important;
            transform-origin: top center !important;
        }}
        .a4-sheet, .a4-paper {{
            width: 100% !important;
            max-width: none !important;
            direction: rtl !important;
            margin: 0 auto !important;
            transform-origin: top center !important;
        }}
    }}
    .a4-fit {{ display: contents !important; }}
    .hdr, .header, .report-header {{
        display: flex !important;
        justify-content: space-between !important;
        align-items: center !important;
        width: 100% !important;
        gap: 0 !important;
        padding: 2px 0 8px 0 !important;
        margin-bottom: 8px !important;
        border-bottom: 2px solid #0f5132;
        box-sizing: border-box !important;
    }}
    .hdr > div:first-child,
    .hdr > div:last-child,
    .header > div:first-child,
    .header > div:last-child {{
        width: 38% !important;
        max-width: 38% !important;
        box-sizing: border-box !important;
    }}
    .hdr-right {{
        text-align: center !important; line-height: 1.38 !important;
        margin: 0 !important; padding: 0 8px 0 0 !important;
        width: 38% !important; max-width: 38% !important;
    }}
    .hdr-right p {{
        margin: 0 !important; padding: 0 !important;
        font-size: 12.5px !important; font-weight: 700 !important;
        line-height: 1.38 !important; color: #000000 !important;
        text-align: center !important;
    }}
    .hdr-center {{
        text-align: center; display: flex; justify-content: center; align-items: center;
        width: 24% !important; max-width: 24% !important;
        height: 80px; min-width: 80px; min-height: 80px;
        flex: 0 0 24% !important; margin: 0 auto; padding: 0 6px !important;
        background: transparent !important; border: none !important; border-radius: 0 !important; box-shadow: none !important;
    }}
    .hdr-center img, .hdr-logo {{
        width: 80px !important; height: 80px !important;
        max-width: 80px !important; max-height: 80px !important;
        object-fit: contain !important; display: block;
        margin: 0 auto; padding: 0 !important; border: none !important;
        background: transparent !important;
        -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
    }}
    .hdr-left, .hdr > div:last-child, .header > div:last-child {{
        direction: rtl !important;
        text-align: left !important;
        padding-right: 10px !important;
        padding-left: 2px !important;
        overflow: visible !important;
        white-space: normal !important;
        margin: 0 !important;
        line-height: 1.32 !important;
        width: 38% !important; max-width: 38% !important;
        box-sizing: border-box !important;
    }}
    .hdr-left p {{
        margin: 0 !important; padding: 0 !important;
        font-size: 11.5px !important; font-weight: 600 !important;
        line-height: 1.32 !important; color: #000000 !important;
        text-align: left !important;
        overflow-wrap: anywhere !important; word-break: break-word !important;
        white-space: normal !important;
    }}
    .hdr-left p.hdr-nowrap {{
        white-space: normal !important;
    }}
    .doc-banner {{
        background: #0f3d2e; color: #ffffff !important; text-align: center;
        padding: 10px 16px !important; border-radius: 6px; font-size: 16px !important; font-weight: 800;
        margin: 0 0 18px 0 !important;
        -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
    }}
    table.data-tbl td.lbl, table.sig-tbl th, .sig-head {{
        -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
    }}
    table.data-tbl {{
        width: 100% !important; max-width: 100% !important; border-collapse: collapse !important;
        table-layout: fixed !important; margin-bottom: 20px !important; box-sizing: border-box !important;
    }}
    .a4-paper, .a4-paper * {{
        -webkit-print-color-adjust: exact !important;
        print-color-adjust: exact !important;
        color-adjust: exact !important;
    }}
    table.data-tbl th, table.data-tbl td {{
        border: 1px solid #065F46 !important; padding: 8px 10px !important;
        font-size: 13px !important; line-height: 1.45 !important;
        vertical-align: middle !important;
        direction: rtl; text-align: right !important; color: #000000 !important; font-weight: 600 !important;
        white-space: normal !important; word-wrap: break-word !important;
        overflow-wrap: anywhere !important; word-break: break-word !important;
        overflow: visible !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    table.data-tbl td.lbl, table.data-tbl th {{
        width: 20%; background: #F0FDF4 !important;
        font-size: 13px !important; font-weight: 800 !important; color: #064E3B !important;
        vertical-align: middle !important; text-align: right !important;
    }}
    table.data-tbl td.val {{
        width: 30%; background: #ffffff !important; color: #000000 !important;
        font-size: 13px !important; font-weight: 600 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important; word-break: break-word !important; overflow: visible !important;
        font-family: inherit !important;
        vertical-align: middle !important; text-align: right !important;
    }}
    table.data-tbl td.val.plate-val, table.data-tbl td.plate-val {{
        white-space: normal !important; overflow: visible !important;
        word-break: break-word !important; overflow-wrap: anywhere !important;
        font-size: 13px !important; font-weight: 600 !important; font-family: inherit !important;
    }}
    table.data-tbl td *, table.data-tbl th * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    table.data-tbl .rtl-iso, table.data-tbl .mono, table.data-tbl .num,
    table.data-tbl td.val .mono, table.data-tbl td.val code {{
        direction: ltr !important; unicode-bidi: isolate !important;
        white-space: normal !important; display: inline !important;
        overflow-wrap: anywhere !important; word-break: break-word !important;
        font-size: inherit !important; font-weight: inherit !important;
        font-family: inherit !important; line-height: inherit !important;
    }}
    table.data-tbl td span, table.data-tbl td b, table.data-tbl td strong,
    table.sig-tbl td span, table.sig-tbl td b, table.sig-tbl td strong {{
        white-space: normal !important; display: inline !important;
        overflow-wrap: anywhere !important; word-break: break-word !important;
        font-size: inherit !important; font-family: inherit !important; line-height: inherit !important;
    }}
    .legal-box .legal-body, .legal-box .legal-body * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    table.data-tbl.cols-4 td.lbl.half {{ width: 20%; }}
    table.data-tbl.cols-4 td.val.half {{ width: 30%; }}
    table.data-tbl.cols-4 td.lbl {{ width: 20%; }}
    table.data-tbl.cols-4 td.val.span3 {{ width: auto; }}
    .legal-box {{
        background: #ffffff !important; border: 1px solid #94a3b8; border-right: 4px solid #0f3d2e !important;
        border-radius: 4px; padding: 10px 12px !important; margin-bottom: 12px !important;
        font-size: 13px !important; line-height: 1.75 !important;
        text-align: right !important; text-align-last: right !important;
        direction: rtl !important; width: 100% !important; max-width: 100% !important; box-sizing: border-box !important;
        overflow-wrap: break-word !important; word-break: normal !important; white-space: normal !important;
        word-spacing: normal !important; color: #000000 !important; font-weight: 500 !important;
        overflow: visible !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .legal-box > div.legal-title:first-child {{
        margin-bottom: 8px !important; font-weight: 700 !important; text-align: right !important;
        font-size: inherit !important;
    }}
    .legal-box .legal-body {{
        font-size: inherit !important; color: #000000 !important; font-weight: 500 !important;
        line-height: 1.75 !important;
        direction: rtl !important; overflow-wrap: break-word !important; word-break: normal !important;
        white-space: normal !important; word-spacing: normal !important;
    }}
    .legal-box > div.legal-title:first-child {{ text-align: right !important; }}
    /* المخاطبة والسلام: بلا justify حتى لا تتمدد الأسطر القصيرة */
    .legal-box .legal-addr {{
        text-align: center !important; text-align-last: center !important; font-weight: 700 !important;
        font-size: inherit !important; margin: 0 0 4px 0 !important; line-height: 1.35 !important;
        padding: 0 !important; word-spacing: normal !important;
    }}
    .legal-box .legal-salam {{
        text-align: right !important; text-align-last: right !important; font-weight: 500 !important;
        font-size: inherit !important; margin: 0 0 6px 0 !important; line-height: 1.35 !important;
        padding: 0 !important; word-spacing: normal !important;
    }}
    /* فقرة المتن فقط: ضبط كامل متوازن مع بقاء السطر الأخير يميناً */
    .legal-box .legal-letter-body {{
        direction: rtl !important;
        text-align: justify !important; text-justify: inter-word !important; text-align-last: right !important;
        line-height: 1.75 !important; word-spacing: normal !important; overflow-wrap: break-word !important;
        word-break: normal !important; white-space: normal !important;
        margin: 0 !important; padding: 0 !important;
        font-size: inherit !important; color: #000000 !important; font-weight: 500 !important;
    }}
    table.sig-tbl {{
        table-layout: fixed !important; width: 100% !important; max-width: 100% !important;
        border-collapse: collapse; margin-top: 10px; text-align: center;
        page-break-inside: avoid; break-inside: avoid; box-sizing: border-box !important;
    }}
    table.sig-multi.cols-4 > tbody > tr:first-child > td {{ width: 25% !important; }}
    table.sig-multi .sig-person, table.sig-multi .sig-head, table.sig-multi .sig-role {{
        word-break: normal !important; overflow-wrap: break-word; white-space: normal;
        font-size: 12px !important;
    }}
    table.sig-tbl th {{ background: #EEF3F0 !important; border: 1px solid #1e293b !important; padding: 5px 8px !important; font-size: 11.5px !important; line-height: 1.3 !important; color: #064E3B !important; font-weight: 800 !important; height: auto !important; min-height: 0 !important; max-height: 28px !important; vertical-align: middle !important; }}
    table.sig-tbl td {{ border: 1px solid #1e293b !important; padding: 4px 6px !important; width: {col_width}; vertical-align: top; height: 84px !important; min-height: 78px !important; max-height: 88px !important; overflow: visible !important; line-height: 1.3 !important; color: #000000 !important; font-size: 12px !important; font-weight: 600 !important; }}
    /* تخطيط تحليل السموم فقط: صف علوي (استلام + ضابط) + مستطيل جازان بعرض كامل فوق QR */
    table.sig-tbl-tox {{ margin-top: 6px !important; }}
    table.sig-tbl-tox th {{
        padding: 4px 6px !important; font-size: 12px !important; line-height: 1.3 !important;
        background: #eef3f0 !important; font-weight: 700 !important;
    }}
    table.sig-tbl-tox td {{
        padding: 4px 5px !important; min-height: 56px !important; height: auto !important;
        font-size: 12px !important; line-height: 1.35 !important; vertical-align: middle !important;
        font-weight: 600 !important;
    }}
    table.sig-tbl-tox td.tox-auth-row {{
        min-height: 58px !important; padding: 3px 8px 5px !important;
        background: #f7faf8 !important; text-align: center !important;
    }}
    table.sig-tbl-tox .tox-auth-body {{
        display: flex; flex-direction: column; align-items: center; justify-content: center;
        gap: 2px; text-align: center; padding: 2px 0 0;
    }}
    table.sig-tbl-tox .tox-auth-name {{
        font-size: 12px !important; font-weight: 700 !important; color: #0b2e22 !important;
        margin: 1px 0 2px !important; letter-spacing: 0.01em;
    }}
    table.sig-tbl-tox .tox-auth-seal {{
        font-size: 12px !important; font-weight: 600 !important; color: #0f3d2e !important;
        line-height: 1.35 !important; white-space: normal; margin-top: 2px;
    }}
    /* توقيع رئيس الوحدة بنفس مقاس بقية النماذج (خط متصل أصلي) */
    table.sig-tbl-tox img#slot_duty {{
        height: 44px !important; max-height: 46px !important; max-width: 220px !important;
        margin: 2px auto !important; filter: contrast(1.15); object-fit: contain !important;
    }}
    table.sig-tbl-tox img#slot_officer, table.sig-tbl-tox img#slot_citizen {{
        height: 44px !important; max-height: 46px !important; max-width: 88% !important;
        margin: 1px auto !important; object-fit: contain !important;
    }}
    table.sig-tbl-tox .sig-head {{
        padding: 3px 6px !important; font-size: 12px !important; margin-bottom: 2px;
        background: #e8f0ec !important; font-weight: 700 !important;
    }}
    .sig-person {{ color: #000000 !important; font-size: 12px !important; font-weight: 700 !important; }}
    .sig-role {{ color: #000000 !important; font-size: 12px !important; font-weight: 600 !important; }}
    .sig-head {{
        color: #064E3B !important; font-size: 12px !important; font-weight: 800 !important;
        border: 1px solid #065F46 !important; background: #F0FDF4 !important;
    }}
    .sig-cell {{ border: 1px solid #065F46 !important; color: #000000 !important; }}
    .sig-footer {{
        display: flex; flex-direction: column; flex: 0 0 auto;
        gap: 10px !important;
        page-break-inside: avoid; break-inside: avoid;
        width: 100% !important; max-width: 100% !important; box-sizing: border-box !important;
        margin-top: auto !important;
        padding-top: 14px !important;
    }}
    table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td, table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) .sig-cell {{
        position: relative !important;
        height: 84px !important; min-height: 78px !important; max-height: 88px !important;
        padding: 4px 6px 50px 6px !important; vertical-align: top !important; overflow: visible !important;
    }}
    table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td .sig-person,
    table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td .sig-role {{
        display: block !important; min-height: 16px !important; line-height: 1.3 !important; margin: 0 !important;
    }}
    table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td img.sig-slot-img,
    table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td img[id^="slot_"] {{
        position: absolute !important; left: 0 !important; right: 0 !important; bottom: 4px !important;
        margin: 0 auto !important; height: 44px !important; max-height: 46px !important;
        object-fit: contain !important; width: auto !important;
    }}
    table.sig-multi td.sig-cell {{
        position: relative !important; height: auto !important; min-height: 78px !important; max-height: none !important;
        padding: 0 6px 50px 6px !important; vertical-align: top !important; overflow: visible !important;
    }}
    table.sig-multi td.sig-cell img.sig-slot-img,
    table.sig-multi td.sig-cell img[id^="slot_"] {{
        position: absolute !important; left: 0 !important; right: 0 !important; bottom: 4px !important;
        margin: 0 auto !important; height: 44px !important; max-height: 46px !important;
        object-fit: contain !important; width: auto !important;
    }}
    table.sig-tbl th, #a4Sheet.no-photos table.sig-tbl th, .sig-head {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    table.hit-run-sig-tbl {{
        height: auto !important; min-height: 0 !important; flex: 0 0 auto !important;
        width: 100% !important; table-layout: fixed !important; border-collapse: collapse !important;
        margin-top: 8px; text-align: center; page-break-inside: avoid; break-inside: avoid;
        box-sizing: border-box !important;
    }}
    table.hit-run-sig-tbl th, table.hit-run-sig-tbl td {{
        min-height: 0 !important; height: auto !important; border: 1px solid #065F46 !important;
        box-sizing: border-box !important; vertical-align: middle !important; text-align: center !important;
        background: transparent !important;
    }}
    table.hit-run-sig-tbl tr.hit-run-sig-head th {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; text-align: center !important;
        color: #064E3B !important; vertical-align: middle !important;
    }}
    table.hit-run-sig-tbl tr.hit-run-sig-meta td {{
        min-height: 32px !important; height: 34px !important; max-height: 36px !important; padding: 4px 6px !important;
        vertical-align: top !important; text-align: center !important; line-height: 1.3 !important;
    }}
    table.hit-run-sig-tbl tr.hit-run-sig-mark td {{
        height: 50px !important; min-height: 48px !important; max-height: 52px !important;
        vertical-align: middle !important; text-align: center !important; padding: 3px !important;
    }}
    table.hit-run-sig-tbl tr.hit-run-sig-mark img.sig-slot-img,
    table.hit-run-sig-tbl tr.hit-run-sig-mark img[id^="slot_"] {{
        height: 44px !important; max-height: 46px !important; max-width: 85% !important;
        object-fit: contain !important; margin: 0 auto !important; display: block !important;
    }}
    /* بدون صور: flex-start + تمدد صندوق الإقرار لملء الوسط بدون فجوة بيضاء */
    #a4Sheet.no-photos,
    .a4-sheet.a4-paper.no-photos,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)):not(:has(.report-attachments img)),
    .a4-sheet.a4-paper:not(.has-photos):not(:has(img.att-img)):not(:has(.report-attachments img)) {{
        min-height: 281mm !important;
        height: auto !important;
        max-height: 281mm !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: flex-start !important;
    }}
    #a4Sheet.no-photos .a4-row-bot,
    #a4Sheet.no-photos .sig-footer,
    #a4Sheet.no-photos .sig-bottom-cell,
    .a4-sheet.a4-paper.no-photos .a4-row-bot,
    .a4-sheet.a4-paper.no-photos .sig-footer,
    .a4-sheet.a4-paper.no-photos .sig-bottom-cell,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .a4-row-bot,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-footer,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-bottom-cell {{
        margin-top: auto !important;
        padding-top: 0 !important;
    }}
    #a4Sheet.no-photos .sig-footer,
    .a4-sheet.a4-paper.no-photos .sig-footer,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .sig-footer {{
        gap: 10px !important;
        margin-top: auto !important;
        padding-top: 8px !important;
    }}
    #a4Sheet.no-photos table.data-tbl th,
    #a4Sheet.no-photos table.data-tbl td,
    #a4Sheet.no-photos table.data-tbl td.lbl,
    #a4Sheet.no-photos table.data-tbl td.val,
    .a4-sheet.a4-paper.no-photos table.data-tbl th,
    .a4-sheet.a4-paper.no-photos table.data-tbl td,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.data-tbl th,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.data-tbl td {{
        padding: 13px 12px !important;
        font-size: 13.5px !important;
        line-height: 1.55 !important;
    }}
    #a4Sheet.no-photos .legal-box,
    .a4-sheet.a4-paper.no-photos .legal-box,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .legal-box {{
        flex: 1 1 auto !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: flex-start !important;
        margin-top: 12px !important;
        margin-bottom: 12px !important;
        padding: 20px 22px !important;
        box-sizing: border-box !important;
    }}
    #a4Sheet.no-photos .legal-box .legal-body,
    #a4Sheet.no-photos .legal-box .legal-title,
    #a4Sheet.no-photos .legal-box .legal-letter-body,
    .a4-sheet.a4-paper.no-photos .legal-box .legal-body,
    .a4-sheet.a4-paper.no-photos .legal-box .legal-title,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .legal-box .legal-body,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) .legal-box .legal-title {{
        font-size: 14px !important;
        line-height: 2.05 !important;
    }}
    #a4Sheet.no-photos table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td,
    .a4-sheet.a4-paper.no-photos table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
        height: 84px !important;
        min-height: 78px !important;
        max-height: 88px !important;
    }}
    #a4Sheet.no-photos table.sig-tbl th,
    .a4-sheet.a4-paper.no-photos table.sig-tbl th,
    #a4Sheet:not(.has-photos):not(:has(img.att-img)) table.sig-tbl th {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    /* مع صور مرفقة: مقاس مدمج + صور أوضح قليلاً */
    #a4Sheet.has-photos img.att-img,
    #a4Sheet.has-photos .report-attachments img,
    #a4Sheet.has-photos .attachments-box img,
    .a4-sheet.a4-paper.has-photos img.att-img,
    .a4-sheet.a4-paper.has-photos .report-attachments img {{
        height: 118px !important;
        max-height: 118px !important;
        width: 150px !important;
        object-fit: cover !important;
        border-radius: 6px !important;
    }}
    #a4Sheet.has-photos .a4-row-bot,
    #a4Sheet.has-photos .sig-footer,
    #a4Sheet.has-photos .sig-bottom-cell,
    .a4-sheet.a4-paper.has-photos .a4-row-bot,
    .a4-sheet.a4-paper.has-photos .sig-footer {{
        margin-top: auto !important;
        padding-top: 10px !important;
    }}
    .footer-qr {{
        margin-top: 8px !important;
        background: #f4f7f6; border: 1.4px solid #000000; border-radius: 6px;
        padding: 5px 8px !important; display: flex; flex-direction: row; justify-content: space-between; align-items: center;
        direction: rtl !important;
        width: 100% !important; max-width: 100% !important;
        box-sizing: border-box !important;
        page-break-inside: avoid; break-inside: avoid;
        color: #000000 !important; font-weight: 600 !important;
        overflow: visible !important;
    }}
    .footer-qr > div:first-child {{
        flex: 1 1 auto; min-width: 0; text-align: right !important; padding-left: 8px !important;
    }}
    .footer-qr img {{
        flex: 0 0 auto; width: 42px !important; height: 42px !important;
        max-width: 42px !important; max-height: 42px !important;
        display: block !important;
    }}
    .attachment-section {{
        margin-top: 6px; margin-bottom: 4px; border: 1px dashed #94a3b8; border-radius: 6px; padding: 6px 8px;
        background: #f8fafc; page-break-inside: avoid; break-inside: avoid;
        flex: 0 0 auto !important; width: 100% !important; box-sizing: border-box !important;
    }}
    .attachment-title {{
        font-size: 12px; font-weight: 800; color: #000000; margin-bottom: 6px; text-align: right;
    }}
    /* مرفقات الطباعة: inline-block بأبعاد صريحة — بدون flex/grid/calc(%) التي تنهار في PDF */
    .attachment-section.report-attachments,
    .report-attachments,
    .attachments-box,
    .attachment-grid {{
        width: 100% !important; text-align: center !important; padding: 4px 0 !important;
        page-break-inside: avoid !important; break-inside: avoid !important;
        box-sizing: border-box !important; background: transparent !important;
        display: block !important;
    }}
    .report-attachments img,
    .attachments-box img,
    img.att-img {{
        display: inline-block !important; vertical-align: middle !important;
        width: 150px !important; height: 118px !important; margin: 3px !important;
        object-fit: cover !important; border: 1px solid #cbd5e1 !important; border-radius: 6px !important;
        background: #f8fafc !important; visibility: visible !important; opacity: 1 !important;
        page-break-inside: avoid !important; break-inside: avoid !important;
        -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
        box-sizing: border-box !important;
    }}
    .att-caption, .att-pdf-name {{ display: none !important; }}
    .att-pdf-card {{
        display: inline-block !important; vertical-align: middle !important;
        width: 130px !important; height: 88px !important; margin: 3px !important;
        border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px 4px; background: #f8fafc;
        box-sizing: border-box !important; text-align: center;
    }}
    .att-pdf-icon {{ font-size: 16px; line-height: 1; }}
    .att-pdf-note {{ font-size: 12px; color: #000000; font-weight: 600; }}
    @media print {{
        .attachment-section, .report-attachments, .attachments-box, .report-attachments img, .attachments-box img, img.att-img {{
            page-break-inside: avoid !important; break-inside: avoid !important;
        }}
        .report-attachments img, .attachments-box img, img.att-img {{
            display: inline-block !important; width: 39mm !important; height: 26mm !important;
            margin: 3px !important; object-fit: cover !important;
            visibility: visible !important; opacity: 1 !important;
            border: 1px solid #cbd5e1 !important; border-radius: 4px !important;
            -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
        }}
    }}
    .a4-sheet table a, .a4-sheet .legal-box a, a[href^="tel"] {{
        color: #000000 !important; text-decoration: none !important; pointer-events: none !important;
    }}
    /* a4-dense-print / a4-compact: لا تلمس padding الورقة — الإطار الفيزيائي يتحكم */
    .a4-compact, .a4-dense-print {{ padding: 0 !important; }}

    /* ===== إطار A4 فيزيائي ثابت + مستويات كثافة بايثون ===== */
    .a4-page-frame {{
        width: 100%;
        max-width: 794px;
        height: auto;
        padding: 6mm 8mm;
        box-sizing: border-box;
        overflow: visible;
        page-break-after: avoid !important;
        page-break-inside: avoid !important;
        break-after: avoid !important;
        break-inside: avoid !important;
        position: relative;
        background: #ffffff;
        margin: 0 auto;
    }}
    .a4-sheet, .a4-paper, .a4-page, .print-area, #a4Sheet {{
        width: 100% !important;
        max-width: 100% !important;
        height: auto !important;
        min-height: 281mm !important;
        max-height: none !important;
        box-sizing: border-box !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: flex-start !important;
        border: 2px solid #065F46 !important;
        outline: 1px solid #A7F3D0 !important;
        outline-offset: -5px !important;
        border-radius: 0 !important;
        background: #ffffff !important;
        margin: 0 auto !important;
        padding: 0 !important;
        overflow: visible !important;
        page-break-after: avoid !important;
        page-break-inside: avoid !important;
    }}
    .a4-row {{ display: block !important; width: 100% !important; flex: 0 0 auto !important; }}
    .a4-cell {{ display: block !important; width: 100% !important; }}
    .a4-row-top {{ height: auto !important; }}
    .a4-row-mid {{ height: auto !important; flex: 0 0 auto !important; }}
    .a4-row-bot {{
        height: auto !important;
        margin-top: auto !important;
        flex: 0 0 auto !important;
    }}
    .a4-top-cell {{ vertical-align: top !important; padding: 3mm 3.5mm 0 3.5mm !important; }}
    .legal-wrap-cell {{
        vertical-align: top !important;
        padding: 0 3.5mm !important;
        margin-top: 12px !important;
    }}
    .legal-box {{
        margin-top: 0 !important;
    }}
    .sig-bottom-cell {{
        vertical-align: bottom !important;
        padding: 0 3.5mm 3mm 3.5mm !important;
        margin-top: auto !important;
    }}
    .sig-footer {{
        width: 100% !important;
        margin-top: auto !important;
        padding-top: 14px !important;
    }}

    /* spacious — المسافات فقط؛ أحجام الخط موحّدة */
    .a4-tier-spacious .hdr-center, .a4-tier-spacious .hdr-center img, .a4-tier-spacious .hdr-logo {{
        width: 86px !important; height: 86px !important; max-width: 86px !important; max-height: 86px !important;
        min-width: 86px !important; min-height: 86px !important;
    }}
    .a4-tier-spacious .hdr-right p {{ font-size: 12.5px !important; font-weight: 700 !important; line-height: 1.42 !important; }}
    .a4-tier-spacious .hdr-left p {{ font-size: 11.5px !important; font-weight: 600 !important; line-height: 1.4 !important; }}
    .a4-tier-spacious .doc-banner {{
        font-size: 16px !important; padding: 9px 14px !important; margin: 10px 0 14px !important;
    }}
    .a4-tier-spacious table.data-tbl {{ margin-bottom: 12px !important; }}
    .a4-tier-spacious table.data-tbl th, .a4-tier-spacious table.data-tbl td.lbl,
    .a4-tier-spacious table.data-tbl td, .a4-tier-spacious table.data-tbl td.val {{
        font-size: 13px !important; line-height: 1.55 !important; padding: 8px 10px !important;
        vertical-align: middle !important; text-align: right !important;
    }}
    .a4-tier-spacious table.data-tbl th, .a4-tier-spacious table.data-tbl td.lbl {{ font-weight: 700 !important; }}
    .a4-tier-spacious table.data-tbl td, .a4-tier-spacious table.data-tbl td.val {{ font-weight: 600 !important; }}
    .a4-tier-spacious table.data-tbl td *, .a4-tier-spacious table.data-tbl th * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-spacious .legal-box, .a4-tier-spacious .legal-box .legal-body,
    .a4-tier-spacious .legal-box .legal-title, .a4-tier-spacious .legal-box .legal-letter-body {{
        font-size: 13px !important; font-weight: 500 !important; line-height: 1.75 !important;
    }}
    .a4-tier-spacious .legal-box .legal-body * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-spacious .legal-box {{
        padding: 14px 16px !important; margin: 4px 0 10px !important;
    }}
    .a4-tier-spacious .legal-title {{ margin-bottom: 10px !important; }}
    .a4-tier-spacious table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
        height: 84px !important; min-height: 78px !important; max-height: 88px !important; padding: 4px 6px 50px 6px !important; font-size: 12px !important;
    }}
    .a4-tier-spacious table.sig-tbl th, .a4-tier-spacious .sig-head {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    .a4-tier-spacious img.sig-slot-img {{ height: 44px !important; max-height: 46px !important; }}
    .a4-tier-spacious .footer-qr {{ padding: 8px 10px !important; margin-top: 8px !important; }}

    /* balanced — المسافات فقط؛ أحجام الخط موحّدة */
    .a4-tier-balanced .hdr-center, .a4-tier-balanced .hdr-center img, .a4-tier-balanced .hdr-logo {{
        width: 76px !important; height: 76px !important; max-width: 76px !important; max-height: 76px !important;
        min-width: 76px !important; min-height: 76px !important;
    }}
    .a4-tier-balanced .hdr-right p {{ font-size: 12.5px !important; font-weight: 700 !important; }}
    .a4-tier-balanced .hdr-left p {{ font-size: 11.5px !important; font-weight: 600 !important; }}
    .a4-tier-balanced .doc-banner {{
        font-size: 14.5px !important; padding: 7px 12px !important; margin: 8px 0 10px !important;
    }}
    .a4-tier-balanced table.data-tbl {{ margin-bottom: 8px !important; }}
    .a4-tier-balanced table.data-tbl th, .a4-tier-balanced table.data-tbl td.lbl,
    .a4-tier-balanced table.data-tbl td, .a4-tier-balanced table.data-tbl td.val {{
        font-size: 12.5px !important; line-height: 1.45 !important; padding: 5px 8px !important;
        vertical-align: middle !important; text-align: right !important;
    }}
    .a4-tier-balanced table.data-tbl th, .a4-tier-balanced table.data-tbl td.lbl {{ font-weight: 700 !important; }}
    .a4-tier-balanced table.data-tbl td, .a4-tier-balanced table.data-tbl td.val {{ font-weight: 600 !important; }}
    .a4-tier-balanced table.data-tbl td *, .a4-tier-balanced table.data-tbl th * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-balanced .legal-box, .a4-tier-balanced .legal-box .legal-body,
    .a4-tier-balanced .legal-box .legal-title, .a4-tier-balanced .legal-box .legal-letter-body {{
        font-size: 12.5px !important; font-weight: 500 !important; line-height: 1.7 !important;
    }}
    .a4-tier-balanced .legal-box .legal-body * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-balanced .legal-box {{
        padding: 12px 14px !important; margin: 4px 0 8px !important;
    }}
    .a4-tier-balanced table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
        height: 84px !important; min-height: 78px !important; max-height: 88px !important; padding: 4px 6px 50px 6px !important; font-size: 12px !important;
    }}
    .a4-tier-balanced table.sig-tbl th, .a4-tier-balanced .sig-head {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    .a4-tier-balanced img.sig-slot-img {{ height: 44px !important; max-height: 46px !important; }}
    .a4-tier-balanced .footer-qr {{ padding: 6px 8px !important; margin-top: 6px !important; }}

    /* dense — المسافات فقط؛ أحجام الخط موحّدة */
    .a4-tier-dense .hdr-center, .a4-tier-dense .hdr-center img, .a4-tier-dense .hdr-logo,
    .a4-dense-print .hdr-center, .a4-dense-print .hdr-center img, .a4-dense-print .hdr-logo {{
        width: 66px !important; height: 66px !important; max-width: 66px !important; max-height: 66px !important;
        min-width: 66px !important; min-height: 66px !important;
    }}
    .a4-tier-dense .hdr-right p, .a4-dense-print .hdr-right p {{
        font-size: 12.5px !important; font-weight: 700 !important;
    }}
    .a4-tier-dense .hdr-left p, .a4-dense-print .hdr-left p {{
        font-size: 11.5px !important; font-weight: 600 !important;
    }}
    .a4-tier-dense .doc-banner, .a4-dense-print .doc-banner {{
        font-size: 13px !important; padding: 5px 10px !important; margin: 4px 0 6px !important;
    }}
    .a4-tier-dense table.data-tbl, .a4-dense-print table.data-tbl {{ margin-bottom: 5px !important; }}
    .a4-tier-dense table.data-tbl th, .a4-tier-dense table.data-tbl td.lbl,
    .a4-dense-print table.data-tbl th, .a4-dense-print table.data-tbl td.lbl,
    .a4-tier-dense table.data-tbl td, .a4-tier-dense table.data-tbl td.val,
    .a4-dense-print table.data-tbl td, .a4-dense-print table.data-tbl td.val {{
        font-size: 11.5px !important; line-height: 1.4 !important; padding: 4px 6px !important;
        vertical-align: middle !important; text-align: right !important;
    }}
    .a4-tier-dense table.data-tbl th, .a4-tier-dense table.data-tbl td.lbl,
    .a4-dense-print table.data-tbl th, .a4-dense-print table.data-tbl td.lbl {{ font-weight: 700 !important; }}
    .a4-tier-dense table.data-tbl td, .a4-tier-dense table.data-tbl td.val,
    .a4-dense-print table.data-tbl td, .a4-dense-print table.data-tbl td.val {{ font-weight: 600 !important; }}
    .a4-tier-dense table.data-tbl td *, .a4-tier-dense table.data-tbl th *,
    .a4-dense-print table.data-tbl td *, .a4-dense-print table.data-tbl th * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-dense .legal-box, .a4-tier-dense .legal-box .legal-body,
    .a4-tier-dense .legal-box .legal-title, .a4-tier-dense .legal-box .legal-letter-body,
    .a4-dense-print .legal-box, .a4-dense-print .legal-box .legal-body,
    .a4-dense-print .legal-box .legal-title, .a4-dense-print .legal-box .legal-letter-body {{
        font-size: 11.5px !important; font-weight: 500 !important; line-height: 1.65 !important;
    }}
    .a4-tier-dense .legal-box .legal-body *, .a4-dense-print .legal-box .legal-body * {{
        font-size: inherit !important; line-height: inherit !important;
        font-family: "Cairo", "Tajawal", Tahoma, Arial, sans-serif !important;
    }}
    .a4-tier-dense .legal-box, .a4-dense-print .legal-box {{
        padding: 7px 10px !important; margin: 2px 0 5px !important;
    }}
    .a4-tier-dense table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td,
    .a4-dense-print table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
        height: 84px !important; min-height: 78px !important; max-height: 88px !important; padding: 4px 5px 50px 5px !important; font-size: 12px !important;
    }}
    .a4-tier-dense table.sig-tbl th, .a4-tier-dense .sig-head,
    .a4-dense-print table.sig-tbl th, .a4-dense-print .sig-head {{
        height: auto !important; min-height: 0 !important; max-height: 28px !important;
        padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
        font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    .a4-tier-dense table.sig-tbl-tox td, .a4-dense-print table.sig-tbl-tox td,
    .a4-tier-balanced table.sig-tbl-tox td, .a4-tier-spacious table.sig-tbl-tox td {{
        height: auto !important; min-height: 52px !important; padding: 3px 5px !important;
    }}
    .a4-tier-dense table.sig-tbl-tox td.tox-auth-row,
    .a4-dense-print table.sig-tbl-tox td.tox-auth-row {{
        min-height: 54px !important; padding: 2px 6px 4px !important;
    }}
    .a4-tier-dense img.sig-slot-img, .a4-dense-print img.sig-slot-img {{ height: 44px !important; max-height: 46px !important; }}
    .a4-tier-dense img#slot_duty, .a4-tier-dense img#slot_officer,
    .a4-dense-print img#slot_duty, .a4-dense-print img#slot_officer,
    .a4-tier-balanced img#slot_duty, .a4-tier-balanced img#slot_officer,
    .a4-tier-spacious img#slot_duty, .a4-tier-spacious img#slot_officer {{
        height: 38px !important; max-height: 40px !important; max-width: 92% !important;
        margin: 2px auto !important; opacity: 1 !important; filter: contrast(1.15);
    }}
    .a4-tier-dense table.sig-tbl-tox img#slot_officer, .a4-dense-print table.sig-tbl-tox img#slot_officer,
    .a4-tier-dense table.sig-tbl-tox img#slot_citizen, .a4-dense-print table.sig-tbl-tox img#slot_citizen {{
        height: 30px !important; max-height: 32px !important;
    }}
    .a4-tier-dense table.sig-tbl-tox img#slot_duty, .a4-dense-print table.sig-tbl-tox img#slot_duty {{
        height: 36px !important; max-height: 38px !important; max-width: 200px !important;
    }}
    .a4-tier-dense .footer-qr, .a4-dense-print .footer-qr {{
        padding: 4px 7px !important; margin-top: 4px !important;
    }}
    .a4-tier-dense table.sig-tbl-tox + .footer-qr, .a4-dense-print table.sig-tbl-tox + .footer-qr {{
        margin-top: 3px !important; padding: 3px 6px !important;
    }}
    .a4-tier-dense .a4-top-cell {{ padding: 2mm 2.5mm 0 2.5mm !important; }}
    .a4-tier-dense .legal-wrap-cell {{ padding: 1mm 2.5mm !important; }}
    .a4-tier-dense .sig-bottom-cell {{ padding: 0 2.5mm 2mm 2.5mm !important; }}

    @media print {{
        /* iOS-safe: بلا 210mm/297mm وبلا flex — ارتفاع تلقائي + تصغير JS إن لزم */
        @page {{ size: A4 portrait; margin: 5mm; }}
        html, body {{
            width: 100% !important;
            height: auto !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: visible !important;
            background: #ffffff !important;
            direction: rtl !important;
            text-align: right !important;
            transform: none !important;
            -webkit-text-size-adjust: 100% !important;
            text-size-adjust: 100% !important;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
        }}
        .a4-preview-viewport, .a4-preview-wrapper {{
            margin: 0 !important; padding: 0 !important; width: 100% !important; height: auto !important;
            overflow: visible !important; background: #ffffff !important; direction: rtl !important;
            min-width: 0 !important; max-width: 100% !important; display: block !important;
        }}
        .toolbar, .no-print, .zoom-bar, .live-sig-dock, .clear-sig-btn, .sig-guide-hint, .sig-mode-note,
        .live-pad-actions, .live-sig-dock-head, .ios-print-hint {{ display: none !important; }}
        .sig-guide, .sig-guide-print-clean {{
            border: none !important; padding: 0 !important; margin: 0 !important; background: transparent !important;
        }}
        .live-pad-canvas {{ display: none !important; border: none !important; }}

        .a4-page-frame {{
            display: block !important;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            height: auto !important;
            max-height: none !important;
            min-height: 0 !important;
            padding: 5mm 6mm !important;
            box-sizing: border-box !important;
            overflow: visible !important;
            margin: 0 !important;
            position: relative !important;
            background: #ffffff !important;
            page-break-after: avoid !important;
            page-break-inside: avoid !important;
            break-after: avoid !important;
            break-inside: avoid !important;
            box-shadow: none !important;
        }}
        .a4-sheet, .a4-paper, .a4-page, .print-area, .report-container, #a4Sheet {{
            direction: rtl !important;
            transform: none !important;
            display: flex !important;
            flex-direction: column !important;
            justify-content: flex-start !important;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            height: auto !important;
            min-height: 281mm !important;
            max-height: none !important;
            margin: 0 !important;
            box-sizing: border-box !important;
            page-break-after: avoid !important;
            break-after: avoid !important;
            page-break-inside: avoid !important;
            break-inside: avoid !important;
            box-shadow: none !important;
            border: 2px solid #065F46 !important;
            outline: 1px solid #A7F3D0 !important;
            outline-offset: -5px !important;
            border-radius: 0 !important;
            overflow: visible !important;
            background: #ffffff !important;
            padding: 0 !important;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
            color-adjust: exact !important;
        }}
        .a4-row, .a4-cell {{
            display: block !important; width: 100% !important; height: auto !important;
            flex: 0 0 auto !important;
        }}
        .legal-wrap-cell {{
            vertical-align: top !important;
            margin-top: 12px !important;
            padding: 0 3.5mm !important;
        }}
        .a4-row-bot, .sig-bottom-cell, .sig-footer {{
            margin-top: auto !important;
            vertical-align: bottom !important;
        }}
        .sig-footer {{ padding-top: 14px !important; gap: 10px !important; }}
        .sig-bottom-cell {{
            vertical-align: bottom !important;
            padding: 0 3.5mm 3mm 3.5mm !important;
        }}
        .a4-top-cell {{ padding: 3mm 3.5mm 0 3.5mm !important; }}
        table.sig-tbl, .sig-footer, .footer-qr, .signatures, .sig-grid, .attachment-section {{
            page-break-inside: avoid !important; break-inside: avoid !important;
        }}
        table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
            height: 84px !important; min-height: 78px !important; max-height: 88px !important;
        }}
        table.sig-tbl th, #a4Sheet.no-photos table.sig-tbl th, .sig-head {{
            height: auto !important; min-height: 0 !important; max-height: 28px !important;
            padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
            font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
        }}
        #a4Sheet.no-photos,
        .a4-sheet.a4-paper.no-photos {{
            justify-content: space-between !important;
            max-height: 281mm !important;
        }}
        #a4Sheet.no-photos .a4-row-bot,
        #a4Sheet.no-photos .sig-footer,
        #a4Sheet.no-photos .sig-bottom-cell,
        .a4-sheet.a4-paper.no-photos .a4-row-bot,
        .a4-sheet.a4-paper.no-photos .sig-footer {{
            margin-top: 0 !important;
            padding-top: 8px !important;
        }}
        #a4Sheet.no-photos table.data-tbl th,
        #a4Sheet.no-photos table.data-tbl td {{
            padding: 13px 12px !important;
            font-size: 13.5px !important;
            line-height: 1.55 !important;
        }}
        #a4Sheet.no-photos .legal-box {{
            padding: 20px 22px !important;
        }}
        #a4Sheet.no-photos .legal-box .legal-body,
        #a4Sheet.no-photos .legal-box .legal-title {{
            font-size: 14px !important;
            line-height: 2.05 !important;
        }}
        #a4Sheet.no-photos table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
            height: 84px !important;
            min-height: 78px !important;
            max-height: 88px !important;
        }}
        #a4Sheet.no-photos table.sig-tbl th, #a4Sheet.no-photos .sig-head {{
            height: auto !important; min-height: 0 !important; max-height: 28px !important;
            padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
            font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
        }}
        #a4Sheet.has-photos img.att-img,
        #a4Sheet.has-photos .report-attachments img {{
            height: 118px !important;
            width: 150px !important;
            border-radius: 6px !important;
            object-fit: cover !important;
        }}
        .a4-paper, .a4-paper *, .a4-sheet, .a4-sheet * {{
            color: #000000 !important; opacity: 1 !important;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
            color-adjust: exact !important;
        }}
        .a4-paper .doc-banner, .a4-paper .doc-banner *,
        .a4-sheet .doc-banner, .a4-sheet .doc-banner * {{
            color: #ffffff !important;
            background-color: #0f3d2e !important;
        }}
        .a4-paper table.data-tbl, .a4-sheet table.data-tbl,
        .a4-paper table.sig-tbl, .a4-sheet table.sig-tbl {{
            width: 100% !important; border-collapse: collapse !important; table-layout: fixed !important;
        }}
        .a4-paper table.data-tbl th, .a4-paper table.data-tbl td,
        .a4-sheet table.data-tbl th, .a4-sheet table.data-tbl td {{
            border: 1px solid #065F46 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
            padding: 8px 10px !important;
        }}
        .a4-paper table.sig-tbl th, .a4-sheet table.sig-tbl th {{
            border: 1px solid #065F46 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
            height: auto !important; min-height: 0 !important; max-height: 28px !important;
            padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
            font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
        }}
        .a4-paper table.sig-tbl td, .a4-sheet table.sig-tbl td {{
            border: 1px solid #065F46 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
            padding: 4px 6px !important;
        }}
        .a4-paper table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td,
        .a4-sheet table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
            position: relative !important;
            height: 84px !important; min-height: 78px !important; max-height: 88px !important;
            padding: 4px 6px 50px 6px !important; vertical-align: top !important; overflow: visible !important;
        }}
        .a4-paper table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td img.sig-slot-img,
        .a4-sheet table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td img.sig-slot-img,
        .a4-paper table.sig-multi td.sig-cell img.sig-slot-img,
        .a4-sheet table.sig-multi td.sig-cell img.sig-slot-img {{
            position: absolute !important; left: 0 !important; right: 0 !important; bottom: 4px !important;
            margin: 0 auto !important; height: 44px !important; max-height: 46px !important;
            object-fit: contain !important;
        }}
        .a4-paper table.sig-multi td.sig-cell, .a4-sheet table.sig-multi td.sig-cell {{
            position: relative !important; padding: 0 6px 50px 6px !important; overflow: visible !important;
        }}
        .a4-paper table.data-tbl td.lbl, .a4-sheet table.data-tbl td.lbl,
        .a4-paper table.data-tbl th, .a4-sheet table.data-tbl th {{
            width: 20% !important; background: #F0FDF4 !important; color: #064E3B !important; font-weight: 800 !important;
        }}
        .a4-paper table.data-tbl td.val, .a4-sheet table.data-tbl td.val {{
            width: 30% !important; background: #ffffff !important;
        }}
        .a4-paper .legal-box, .a4-sheet .legal-box {{
            background: #ffffff !important;
            border: 1px solid #94a3b8 !important;
            border-right: 4px solid #0f3d2e !important;
            text-align: right !important; text-align-last: right !important;
            direction: rtl !important; white-space: normal !important;
            word-spacing: normal !important;
        }}
        .a4-paper .legal-box .legal-addr, .a4-sheet .legal-box .legal-addr {{
            text-align: center !important; text-align-last: center !important;
            line-height: 1.35 !important; word-spacing: normal !important;
        }}
        .a4-paper .legal-box .legal-salam, .a4-sheet .legal-box .legal-salam {{
            text-align: right !important; text-align-last: right !important;
            line-height: 1.35 !important; word-spacing: normal !important;
        }}
        .a4-paper .legal-box .legal-letter-body, .a4-sheet .legal-box .legal-letter-body {{
            direction: rtl !important;
            text-align: justify !important; text-justify: inter-word !important;
            text-align-last: right !important; line-height: 1.75 !important;
            word-spacing: normal !important; overflow-wrap: break-word !important;
            white-space: normal !important;
        }}
        .a4-paper .hdr, .a4-sheet .hdr {{
            display: flex !important; justify-content: space-between !important; align-items: center !important;
            width: 100% !important; border-bottom: 2px solid #0f5132 !important;
            page-break-inside: avoid !important;
        }}
        .a4-paper .hdr-left, .a4-sheet .hdr-left {{
            width: 38% !important; max-width: 38% !important;
            direction: rtl !important; text-align: left !important;
            padding-right: 10px !important; padding-left: 6px !important;
            box-sizing: border-box !important;
        }}
        .signatures, .sig-footer, table.sig-tbl, .sig-grid, .footer-qr, .attachment-section {{
            page-break-inside: avoid !important; break-inside: avoid !important;
        }}
        .report-attachments, .attachments-box, .attachment-grid {{
            width: 100% !important; text-align: center !important; padding: 4px 0 !important;
            page-break-inside: avoid !important; break-inside: avoid !important; display: block !important;
        }}
        .report-attachments img, .attachments-box img, img.att-img {{
            display: inline-block !important; width: 39mm !important; height: 26mm !important;
            margin: 3px !important; object-fit: cover !important;
            visibility: visible !important; opacity: 1 !important;
            border: 1px solid #cbd5e1 !important; border-radius: 4px !important;
            -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
        }}
        .a4-paper .footer-qr, .a4-sheet .footer-qr, .footer-qr {{
            width: 100% !important; max-width: 100% !important;
            box-sizing: border-box !important; overflow: visible !important;
        }}
        a, a[href^="tel"] {{
            color: #000000 !important; text-decoration: none !important; pointer-events: none !important;
        }}
    }}
    table td, table th, .a4-sheet td, .a4-sheet th {{
        white-space: normal !important;
        word-break: normal !important;
        overflow-wrap: break-word !important;
        overflow: visible !important;
    }}
    .hdr-left, .hdr-left p, .hdr-left p.hdr-nowrap {{
        overflow: visible !important;
        white-space: normal !important;
        padding-left: 2px !important;
    }}
    .toolbar, #printOfficialBtn, .print-btn, #iosPrintHint, #khafarIosShareTray {{
        display: none !important;
    }}
</style>
</head>
<body>
    {live_dock_html}

    <div class="kh-studio">
    {_kps.studio_bar_html(bar_id="zoomBar")}
    <div class="a4-preview-viewport kh-preview-viewport" id="kh-preview-viewport" data-legacy-id="a4PreviewViewport">
    <div id="kh-preview-sizer" class="kh-preview-sizer">
    <div id="kh-preview-paper" class="kh-preview-paper">
    <div id="a4PageFrame" class="a4-page-frame" data-a4-tier="{tier}">
    <div class="{sheet_cls}" id="a4Sheet" data-print-root="1" data-a4-tier="{tier}">
        <div class="a4-row a4-row-top">
            <div class="a4-cell a4-top-cell">
                <div class="hdr">
                    <div class="hdr-right">
                        <p>المملكة العربية السعودية</p>
                        <p>وزارة الداخلية</p>
                        <p>الأمن العام - الإدارة العامة للمرور</p>
                        <p>إدارة مرور منطقة جازان</p>
                        <p>قسم مرور العارضة</p>
                    </div>
                    <div class="hdr-center">
                        {center_logo_html}
                    </div>
                    <div class="hdr-left">
                        <p class="hdr-nowrap">الرقم المرجعي: {html.escape((_pure_archive_ref(rec.get('doc_no')) or str(rec.get('doc_no') or '').strip()) if form_id_now == "decl_hit_run" else str(rec.get('doc_no') or '').strip())}</p>
                        <p class="hdr-nowrap">التاريخ والوقت: {rec['created_at']}</p>
                        {gps_line_html}
                    </div>
                </div>
                <div class="doc-banner">{banner_title}</div>
                {rows_html if form_id_now == "decl_hit_run" else f'<table class="{data_tbl_cls}">{rows_html}</table>'}
            </div>
        </div>
        <div class="a4-row a4-row-mid">
            <div class="a4-cell legal-wrap-cell">
                <div class="legal-box" dir="rtl">
                    {f'<div class="legal-title" dir="rtl">{html.escape(legal_box_title)}</div>' if legal_box_title else ''}
                    <div class="legal-body" dir="rtl">&#8207;{cleaned_legal_text}</div>
                </div>
                {attachment_block}
            </div>
        </div>
        <div class="a4-row a4-row-bot">
            <div class="a4-cell sig-bottom-cell">
                <div class="sig-footer">
                    {sig_table_html}
                    <div class="footer-qr">
                        <div>
                            <div style="font-size:11.5px; font-weight:600; color:#000000;">
                                وثيقة رسمية مقفلة إلكترونياً ضد الكشط أو التعديل اليدوي — قسم مرور العارضة.
                            </div>
                            <div style="font-size:11.5px; font-weight:600; color:#000000;">ختم التحقق الرقمي (SHA-256 Seal): {rec['verify_hash']}</div>
                        </div>
                        <img src="data:image/png;base64,{qr_b64}" style="width:42px; height:42px;" />
                    </div>
                </div>
            </div>
        </div>
    </div>
    </div>
    </div>
    </div>
</div>
</div>
<script>
    const PEN_COLOR = '#0038A8';
    const LIVE_PADS = {json.dumps(live_pad_ids, ensure_ascii=False)};
    const PRELOADED_SIGS = {json.dumps(preloaded_live_sigs, ensure_ascii=False)};
    const DOC_SIG_NONCE = {json.dumps(ensure_doc_sig_nonce(), ensure_ascii=False)};
    const OFFICIAL_PADS = {{ officer: 1, duty: 1, manager: 1 }};
    window.__memPads = window.__memPads || {{}};

    function padStorageKey(padId) {{
        return 'khafar_doc_sig::' + DOC_SIG_NONCE + '::' + padId;
    }}
    function isOfficialPad(padId) {{
        return !!OFFICIAL_PADS[String(padId || '')];
    }}
    function setPadStatus(padId, kind) {{
        var el = document.getElementById('padStatus_' + padId);
        if (!el) return;
        el.setAttribute('data-status', kind || 'waiting');
        if (kind === 'signing') el.textContent = '✍️ جاري التوقيع...';
        else if (kind === 'saved') el.textContent = '✅ تم اعتماد وحفظ التوقيع تلقائياً';
        else el.textContent = '✍️ بانتظار التوقيع...';
    }}
    function purgeStalePartySigStorage() {{
        var KEEP = {{
            khafar_duty_sig: 1,
            khafar_manager_sig: 1,
            pad_officer: 1,
            pad_duty: 1,
            pad_manager: 1
        }};
        function shouldKill(k) {{
            if (!k || KEEP[k]) return false;
            if (k.indexOf('khafar_pad_') === 0) return true;
            if (k.indexOf('khafar_doc_sig::') === 0) {{
                return k.indexOf('khafar_doc_sig::' + DOC_SIG_NONCE + '::') !== 0;
            }}
            if (k.indexOf('khafar_doc_sig_') === 0) return true;
            if (/^pad_(citizen|p\\d+|guarantor|bailed|receiver|agent|observer)/.test(k)) return true;
            return false;
        }}
        function wipe(store) {{
            if (!store) return;
            try {{
                var kill = [];
                for (var i = 0; i < store.length; i++) {{
                    var k = store.key(i);
                    if (shouldKill(k)) kill.push(k);
                }}
                for (var j = 0; j < kill.length; j++) {{
                    try {{ store.removeItem(kill[j]); }} catch (e) {{}}
                }}
            }} catch (e2) {{}}
        }}
        wipe(window.localStorage);
        wipe(window.sessionStorage);
    }}
    purgeStalePartySigStorage();

    function padStoreGet(key) {{
        try {{
            var s = sessionStorage.getItem(key);
            if (s) return s;
        }} catch (e) {{}}
        return window.__memPads[key] || '';
    }}
    function padStoreSet(key, val) {{
        window.__memPads[key] = val || '';
        try {{ sessionStorage.setItem(key, val || ''); }} catch (e) {{}}
    }}
    function padStoreDel(key) {{
        try {{ delete window.__memPads[key]; }} catch (e) {{}}
        try {{ sessionStorage.removeItem(key); }} catch (e2) {{}}
        try {{ localStorage.removeItem(key); }} catch (e3) {{}}
    }}

    // مزامنة محلية فقط داخل نفس إطار HTML — بدون postMessage / بدون Streamlit rerun / بدون كيبورد
    function syncPadToSlot(padId) {{
        const canvas = document.getElementById('pad_' + padId);
        let slot = document.getElementById('slot_' + padId);
        if (!canvas) return;
        if (!slot) {{
            try {{ slot = document.querySelector('img.sig-slot-img#slot_' + padId) || document.querySelector('#slot_' + padId); }} catch (e) {{}}
        }}
        if (!slot) return;
        const blank = document.createElement('canvas');
        blank.width = canvas.width; blank.height = canvas.height;
        const empty = canvas.toDataURL() === blank.toDataURL();
        if (empty) {{
            // للأطراف: أفرغ الخانة دائماً. للرسمي: أبقِ ختماً مسبقاً من الإعدادات إن وُجد.
            if (isOfficialPad(padId)) {{
                try {{
                    const curSrc = (slot.getAttribute('src') || '').trim();
                    if (curSrc.indexOf('data:image') === 0) return;
                }} catch (eKeep) {{}}
            }}
            slot.removeAttribute('src');
            slot.style.display = 'none';
            padStoreDel(padStorageKey(padId));
            setPadStatus(padId, 'waiting');
            return;
        }}
        // خلفية بيضاء صافية + حبر أزرق داكن واضح عند التصدير للطباعة
        const out = document.createElement('canvas');
        out.width = canvas.width;
        out.height = canvas.height;
        const octx = out.getContext('2d');
        octx.fillStyle = '#ffffff';
        octx.fillRect(0, 0, out.width, out.height);
        octx.drawImage(canvas, 0, 0);
        const dataUrl = out.toDataURL('image/png');
        slot.src = dataUrl;
        slot.style.display = 'inline-block';
        slot.style.background = '#ffffff';
        try {{
          const b64 = (dataUrl.split(',')[1] || '');
          if (b64) padStoreSet(padStorageKey(padId), b64);
        }} catch (e) {{}}
        setPadStatus(padId, 'saved');
    }}

    function wireLivePad(padId) {{
        const canvas = document.getElementById('pad_' + padId);
        if (!canvas) return;
        try {{
            canvas.style.touchAction = 'none';
            canvas.style.userSelect = 'none';
            canvas.style.webkitUserSelect = 'none';
            canvas.setAttribute('tabindex', '-1');
        }} catch (e) {{}}
        const ctx = canvas.getContext('2d');
        const dpr = Math.max(window.devicePixelRatio || 1, 1);
        if (!canvas.dataset.dprReady) {{
            const rect = canvas.getBoundingClientRect();
            const displayW = Math.max(rect.width || canvas.width || 900, 1);
            const displayH = Math.max(rect.height || canvas.height || 220, 1);
            canvas.width = Math.round(displayW * dpr);
            canvas.height = Math.round(displayH * dpr);
            canvas.style.width = displayW + 'px';
            canvas.style.height = displayH + 'px';
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            canvas.dataset.dprReady = '1';
        }}
        ctx.strokeStyle = PEN_COLOR;
        ctx.lineWidth = 2.8;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        let drawing = false;
        const getPt = (e) => {{
            const r = canvas.getBoundingClientRect();
            let src = e;
            if (e.touches && e.touches.length) src = e.touches[0];
            else if (e.changedTouches && e.changedTouches.length) src = e.changedTouches[0];
            else if (typeof e.clientX === 'number') src = e;
            // إحداثيات CSS ثابتة مع setTransform(dpr)
            return {{
                x: (src.clientX - r.left),
                y: (src.clientY - r.top)
            }};
        }};
        const startDraw = (e) => {{
            if (e.cancelable) e.preventDefault();
            e.stopPropagation();
            drawing = true;
            setPadStatus(padId, 'signing');
            const p = getPt(e);
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(p.x + 0.1, p.y + 0.1);
            ctx.stroke();
        }};
        const moveDraw = (e) => {{
            if (!drawing) return;
            if (e.cancelable) e.preventDefault();
            e.stopPropagation();
            const p = getPt(e);
            ctx.lineTo(p.x, p.y);
            ctx.stroke();
        }};
        const endDraw = (e) => {{
            if (e && e.cancelable) e.preventDefault();
            if (!drawing) {{
                syncPadToSlot(padId);
                return;
            }}
            drawing = false;
            syncPadToSlot(padId);
        }};
        canvas.addEventListener('pointerdown', startDraw, {{ passive: false }});
        canvas.addEventListener('pointermove', moveDraw, {{ passive: false }});
        canvas.addEventListener('pointerup', endDraw, {{ passive: false }});
        canvas.addEventListener('pointercancel', endDraw, {{ passive: false }});
        canvas.addEventListener('mousedown', startDraw);
        canvas.addEventListener('mousemove', moveDraw);
        window.addEventListener('mouseup', endDraw);
        canvas.addEventListener('touchstart', startDraw, {{ passive: false }});
        canvas.addEventListener('touchmove', moveDraw, {{ passive: false }});
        canvas.addEventListener('touchend', endDraw, {{ passive: false }});
        canvas.addEventListener('touchcancel', endDraw, {{ passive: false }});
        canvas.addEventListener('pointerdown', function(ev) {{
            try {{ if (canvas.setPointerCapture) canvas.setPointerCapture(ev.pointerId); }} catch (e) {{}}
        }}, {{ passive: false }});
    }}

    function clearLivePad(padId) {{
        const canvas = document.getElementById('pad_' + padId);
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.restore();
        padStoreDel(padStorageKey(padId));
        setPadStatus(padId, 'waiting');
        syncPadToSlot(padId);
    }}

    LIVE_PADS.forEach(wireLivePad);

    function restoreLivePad(padId, b64) {{
        if (!padId || !b64) return;
        const canvas = document.getElementById('pad_' + padId);
        if (!canvas) return;
        const img = new Image();
        img.onload = function() {{
            try {{
                const ctx = canvas.getContext('2d');
                const dpr = Math.max(window.devicePixelRatio || 1, 1);
                ctx.save();
                ctx.setTransform(1, 0, 0, 1, 0, 0);
                ctx.clearRect(0, 0, canvas.width, canvas.height);
                ctx.restore();
                ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
                const w = canvas.width / dpr;
                const h = canvas.height / dpr;
                ctx.drawImage(img, 0, 0, w, h);
                syncPadToSlot(padId);
            }} catch (e) {{}}
        }};
        img.src = 'data:image/png;base64,' + b64;
    }}
    (LIVE_PADS || []).forEach(function(padId) {{
        var b64 = '';
        // الأطراف: فقط sessionStorage المرتبط بالـ nonce الحالي
        if (!isOfficialPad(padId)) {{
            b64 = padStoreGet(padStorageKey(padId));
        }}
        if (!b64 && PRELOADED_SIGS && PRELOADED_SIGS[padId]) b64 = PRELOADED_SIGS[padId];
        if (b64) restoreLivePad(padId, b64);
        else setPadStatus(padId, 'waiting');
    }});

    const IS_IOS = /iPad|iPhone|iPod/.test(navigator.userAgent)
        || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    try {{ window.__khafarIsIOS = IS_IOS; }} catch (eIOS) {{}}

    function getPrintHeightTargets(win) {{
        const w = win || window;
        let ios = false;
        try {{
            ios = !!(w.__khafarIsIOS)
                || /iPad|iPhone|iPod/.test(w.navigator.userAgent)
                || (w.navigator.platform === "MacIntel" && w.navigator.maxTouchPoints > 1);
        }} catch (e) {{
            ios = IS_IOS;
        }}
        // TARGET_H_PX: سقف محتوى الورقة الداخلي (الجدول الخارجي)
        // FRAME: الغلاف الفيزيائي الآمن لـ US Letter / A4
        return {{
            isIOS: ios,
            TARGET_H_PX: ios ? 945 : 1035,
            FRAME_H_PX: ios ? 960 : 1040,
            FRAME_H_MM: ios ? "254mm" : "276mm"
        }};
    }}

    function applyPrintPhysicalSize(rootDoc, forPrint) {{
        const doc = rootDoc || document;
        const win = doc.defaultView || window;
        const t = getPrintHeightTargets(win);
        const frame = doc.getElementById("a4PageFrame") || doc.querySelector(".a4-page-frame");
        const sheet = doc.getElementById("a4Sheet")
            || doc.querySelector(".a4-sheet")
            || doc.querySelector(".a4-paper");
        try {{
            const rootEl = doc.documentElement;
            const bodyEl = doc.body;
            if (t.isIOS) {{
                if (rootEl) rootEl.classList.remove("a4-print-desktop");
                if (bodyEl) bodyEl.classList.remove("a4-print-desktop");
                if (rootEl) rootEl.classList.add("a4-print-ios");
                if (bodyEl) bodyEl.classList.add("a4-print-ios");
            }} else {{
                if (rootEl) rootEl.classList.remove("a4-print-ios");
                if (bodyEl) bodyEl.classList.remove("a4-print-ios");
                if (rootEl) rootEl.classList.add("a4-print-desktop");
                if (bodyEl) bodyEl.classList.add("a4-print-desktop");
            }}
        }} catch (eCls) {{}}
        if (frame) {{
            try {{
                frame.style.setProperty("display", "block", "important");
                frame.style.setProperty("width", "100%", "important");
                frame.style.setProperty("max-width", "100%", "important");
                frame.style.setProperty("min-width", "0", "important");
                if (forPrint || t.isIOS) {{
                    frame.style.setProperty("height", "auto", "important");
                    frame.style.setProperty("max-height", "none", "important");
                    frame.style.setProperty("overflow", "visible", "important");
                    frame.style.setProperty("margin", "0", "important");
                    frame.style.setProperty("padding", "3mm 4mm", "important");
                }} else {{
                    frame.style.setProperty("height", t.FRAME_H_PX + "px", "important");
                    frame.style.setProperty("max-height", t.FRAME_H_PX + "px", "important");
                    frame.style.setProperty("overflow", "hidden", "important");
                    frame.style.setProperty("margin", "0 auto", "important");
                }}
                frame.style.setProperty("min-height", "0", "important");
                frame.style.setProperty("page-break-after", "avoid", "important");
                frame.style.setProperty("page-break-inside", "avoid", "important");
                frame.style.setProperty("box-sizing", "border-box", "important");
            }} catch (eF) {{}}
        }}
        if (sheet) {{
            try {{
                sheet.style.setProperty("display", "block", "important");
                sheet.style.setProperty("width", "100%", "important");
                sheet.style.setProperty("max-width", "100%", "important");
                sheet.style.setProperty("min-width", "0", "important");
                if (forPrint || t.isIOS) {{
                    sheet.style.setProperty("height", "auto", "important");
                    sheet.style.setProperty("max-height", "none", "important");
                    sheet.style.setProperty("overflow", "visible", "important");
                    sheet.style.setProperty("margin", "0", "important");
                }} else {{
                    sheet.style.setProperty("height", t.TARGET_H_PX + "px", "important");
                    sheet.style.setProperty("max-height", t.TARGET_H_PX + "px", "important");
                    sheet.style.setProperty("overflow", "hidden", "important");
                    sheet.style.setProperty("margin-left", "auto", "important");
                    sheet.style.setProperty("margin-right", "auto", "important");
                }}
                sheet.style.setProperty("min-height", "0", "important");
                sheet.style.setProperty("box-sizing", "border-box", "important");
                sheet.style.setProperty("page-break-after", "avoid", "important");
                sheet.style.setProperty("page-break-inside", "avoid", "important");
            }} catch (eS) {{}}
        }}
        return t;
    }}

    function stepDownFitA4(rootDoc) {{
        const doc = rootDoc || document;
        const frame = doc.getElementById("a4PageFrame") || doc.querySelector(".a4-page-frame");
        const sheet = doc.getElementById("a4Sheet")
            || doc.querySelector(".a4-sheet")
            || doc.querySelector(".a4-paper");
        if (!sheet) return 0;
        const t = getPrintHeightTargets(doc.defaultView || window);
        const TARGET_H_PX = t.TARGET_H_PX;

        try {{
            sheet.style.removeProperty("zoom");
            sheet.style.setProperty("transform", "none", "important");
            sheet.style.setProperty("width", "100%", "important");
            sheet.style.setProperty("max-width", "100%", "important");
            sheet.style.setProperty("margin-left", "auto", "important");
            sheet.style.setProperty("margin-right", "auto", "important");
            sheet.style.setProperty("box-sizing", "border-box", "important");
        }} catch (e) {{}}

        // قياس الارتفاع الطبيعي بدون قصّ
        try {{
            sheet.style.setProperty("height", "auto", "important");
            sheet.style.setProperty("min-height", "0", "important");
            sheet.style.setProperty("max-height", "none", "important");
            sheet.style.setProperty("overflow", "visible", "important");
        }} catch (e2) {{}}

        function bumpDown(node, fontDelta, padDelta) {{
            if (!node || !node.style) return;
            try {{
                const cs = (doc.defaultView || window).getComputedStyle(node);
                const fs = parseFloat(cs.fontSize) || 0;
                if (fs > 8.5) {{
                    node.style.setProperty("font-size", Math.max(8.5, fs - fontDelta).toFixed(2) + "px", "important");
                }}
                const pt = parseFloat(cs.paddingTop) || 0;
                const pb = parseFloat(cs.paddingBottom) || 0;
                if (pt > 1 || pb > 1) {{
                    node.style.setProperty("padding-top", Math.max(1, pt - padDelta).toFixed(2) + "px", "important");
                    node.style.setProperty("padding-bottom", Math.max(1, pb - padDelta).toFixed(2) + "px", "important");
                }}
                const mt = parseFloat(cs.marginTop) || 0;
                const mb = parseFloat(cs.marginBottom) || 0;
                if (mt > 1) node.style.setProperty("margin-top", Math.max(0, mt - Math.min(padDelta, 0.6)).toFixed(2) + "px", "important");
                if (mb > 1) node.style.setProperty("margin-bottom", Math.max(0, mb - Math.min(padDelta, 0.6)).toFixed(2) + "px", "important");
                const lh = parseFloat(cs.lineHeight);
                if (!isNaN(lh) && lh > 12) {{
                    node.style.setProperty("line-height", Math.max(11, lh - fontDelta * 0.8).toFixed(2) + "px", "important");
                }}
            }} catch (e4) {{}}
        }}

        function unifyDataTblFonts() {{
            // فرض حجم واحد لكل خلايا الجدول بعد أي تصغير — بلا شذوذ خلية عن جارتها
            try {{
                const cells = sheet.querySelectorAll("table.data-tbl th, table.data-tbl td");
                if (!cells.length) return;
                let fs = parseFloat((doc.defaultView || window).getComputedStyle(cells[0]).fontSize) || 12.5;
                fs = Math.max(11, Math.min(13.5, fs));
                cells.forEach(function(el) {{
                    el.style.setProperty("font-size", fs.toFixed(2) + "px", "important");
                    el.style.setProperty("vertical-align", "middle", "important");
                    el.querySelectorAll("*").forEach(function(ch) {{
                        try {{ ch.style.removeProperty("font-size"); }} catch (eU) {{}}
                    }});
                }});
                const legal = sheet.querySelector(".legal-box");
                if (legal) {{
                    const legalFs = Math.min(fs + 0.25, 13.5);
                    legal.style.setProperty("font-size", legalFs.toFixed(2) + "px", "important");
                    legal.querySelectorAll(".legal-body, .legal-title, .legal-letter-body, div").forEach(function(el) {{
                        el.style.setProperty("font-size", "inherit", "important");
                    }});
                }}
            }} catch (eN) {{}}
        }}

        function shrinkOnce() {{
            const targets = sheet.querySelectorAll(
                ".legal-box, .legal-box .legal-body, .legal-box .legal-title, .legal-box div,"
                + "table.data-tbl th, table.data-tbl td,"
                + "table.sig-tbl th, table.sig-tbl td, .sig-cell, .sig-head, .sig-person, .sig-role,"
                + ".doc-banner, .footer-qr, .footer-qr div, .hdr-right p, .hdr-left p,"
                + ".a4-top-cell, .legal-wrap-cell, .sig-bottom-cell, .attachment-section, .attachment-title"
            );
            targets.forEach(function(el) {{ bumpDown(el, 0.4, 1); }});
            unifyDataTblFonts();
            try {{
                const logos = sheet.querySelectorAll(".hdr-center img, .hdr-logo, img.sig-slot-img");
                logos.forEach(function(img) {{
                    const cs = (doc.defaultView || window).getComputedStyle(img);
                    const h = parseFloat(cs.height) || parseFloat(img.style.maxHeight) || 0;
                    if (h > 28) {{
                        const nh = Math.max(28, h - 2);
                        img.style.setProperty("height", nh + "px", "important");
                        img.style.setProperty("width", nh + "px", "important");
                        img.style.setProperty("max-height", nh + "px", "important");
                        img.style.setProperty("max-width", nh + "px", "important");
                    }}
                }});
            }} catch (e5) {{}}
        }}

        let step = 0;
        void sheet.offsetHeight;
        while ((sheet.scrollHeight > TARGET_H_PX) && step < 10) {{
            shrinkOnce();
            void sheet.offsetHeight;
            step += 1;
        }}
        unifyDataTblFonts();

        // أقفل على السقف الدقيق للجهاز
        applyPrintPhysicalSize(doc, true);
        if (frame) {{
            try {{ frame.style.setProperty("overflow", "hidden", "important"); }} catch (e6) {{}}
        }}
        return step;
    }}

    function expandLegalToFillSpace(rootDoc) {{
        const doc = rootDoc || document;
        const sheet = doc.getElementById("a4Sheet")
            || doc.querySelector(".a4-sheet")
            || doc.querySelector(".a4-paper");
        if (!sheet) return 0;
        const legal = sheet.querySelector(".legal-box");
        if (!legal) return 0;
        const win = doc.defaultView || window;
        const t = getPrintHeightTargets(win);
        const TARGET_H_PX = t.TARGET_H_PX;

        // امسح أي قيود سطرية على حجم الخط / تباعد الأسطر من الصندوق ونصه
        try {{
            [legal].concat(Array.from(legal.querySelectorAll(".legal-title, .legal-body, div"))).forEach(function(el) {{
                try {{
                    el.style.removeProperty("font-size");
                    el.style.removeProperty("line-height");
                    el.style.removeProperty("padding");
                    el.style.removeProperty("margin");
                }} catch (clr) {{}}
            }});
        }} catch (eClr) {{}}

        function blockH(el) {{
            if (!el) return 0;
            try {{
                const cs = win.getComputedStyle(el);
                const mt = parseFloat(cs.marginTop) || 0;
                const mb = parseFloat(cs.marginBottom) || 0;
                return (el.offsetHeight || el.getBoundingClientRect().height || 0) + mt + mb;
            }} catch (e) {{
                return el.offsetHeight || 0;
            }}
        }}

        function measureUsedH() {{
            // مجموع ارتفاعات الكتل الفعلية فقط (بدون الاعتماد على scrollHeight للحاوية الثابتة)
            let sum = 0;
            const topCell = sheet.querySelector(".a4-top-cell");
            if (topCell) {{
                sum += blockH(topCell);
            }} else {{
                sum += blockH(sheet.querySelector(".hdr"));
                sum += blockH(sheet.querySelector(".doc-banner"));
                sum += blockH(sheet.querySelector("table.data-tbl"));
            }}
            sum += blockH(legal);
            sum += blockH(sheet.querySelector(".attachment-section"));
            const sig = sheet.querySelector(".sig-footer") || sheet.querySelector(".sig-bottom-cell");
            sum += blockH(sig);
            return sum;
        }}

        function freeSpace() {{
            return TARGET_H_PX - measureUsedH();
        }}

        function currentLegalMetrics() {{
            const cs = win.getComputedStyle(legal);
            const fs = parseFloat(cs.fontSize) || 12;
            let lhRatio = NaN;
            const lhRaw = cs.lineHeight;
            if (lhRaw && lhRaw !== "normal") {{
                const lhPx = parseFloat(lhRaw);
                if (!isNaN(lhPx) && fs > 0) lhRatio = lhPx / fs;
            }}
            if (isNaN(lhRatio) || lhRatio < 1.05) lhRatio = 1.6;
            return {{
                fs: fs,
                lh: lhRatio,
                pt: parseFloat(cs.paddingTop) || 0,
                pr: parseFloat(cs.paddingRight) || 0,
                pb: parseFloat(cs.paddingBottom) || 0,
                pl: parseFloat(cs.paddingLeft) || 0,
                mt: parseFloat(cs.marginTop) || 0,
                mb: parseFloat(cs.marginBottom) || 0
            }};
        }}

        function applyLegalMetrics(m) {{
            const padY = Math.min(20, Math.max(m.pt, m.pb));
            const padX = Math.min(22, Math.max(m.pr, m.pl));
            const marY = Math.min(14, Math.max(m.mt, m.mb, 0));
            legal.style.setProperty("font-size", m.fs.toFixed(2) + "px", "important");
            legal.style.setProperty("line-height", m.lh.toFixed(3), "important");
            legal.style.setProperty("padding", padY.toFixed(2) + "px " + padX.toFixed(2) + "px", "important");
            legal.style.setProperty("margin", marY.toFixed(2) + "px 0", "important");
            legal.querySelectorAll(".legal-body, .legal-title, .legal-letter-body, div").forEach(function(el) {{
                el.style.setProperty("font-size", m.fs.toFixed(2) + "px", "important");
                if (el.classList && (el.classList.contains("legal-addr") || el.classList.contains("legal-salam"))) {{
                    el.style.setProperty("line-height", "1.35", "important");
                    el.style.setProperty("word-spacing", "normal", "important");
                    if (el.classList.contains("legal-addr")) {{
                        el.style.setProperty("text-align", "center", "important");
                        el.style.setProperty("text-align-last", "center", "important");
                    }} else {{
                        el.style.setProperty("text-align", "right", "important");
                        el.style.setProperty("text-align-last", "right", "important");
                    }}
                    return;
                }}
                el.style.setProperty("line-height", m.lh.toFixed(3), "important");
                if (el.classList && el.classList.contains("legal-letter-body")) {{
                    el.style.setProperty("text-align", "justify", "important");
                    el.style.setProperty("text-align-last", "right", "important");
                    el.style.setProperty("word-spacing", "normal", "important");
                }}
            }});
        }}

        function applyDataTblBump(fs, padY, padX) {{
            sheet.querySelectorAll("table.data-tbl th, table.data-tbl td").forEach(function(el) {{
                el.style.setProperty("font-size", fs.toFixed(2) + "px", "important");
                el.style.setProperty("vertical-align", "middle", "important");
                el.style.setProperty("padding", padY.toFixed(2) + "px " + padX.toFixed(2) + "px", "important");
                el.querySelectorAll("*").forEach(function(ch) {{
                    try {{ ch.style.removeProperty("font-size"); }} catch (eC) {{}}
                }});
            }});
        }}

        function atCap(m, dataFsNow) {{
            // سقف متناسق مع الجدول — ممنوع تضخيم .legal-box بمعزل عن data-tbl
            const fsCap = Math.min(13.5, (dataFsNow || 13) + 0.5);
            return m.fs >= fsCap - 0.01 && m.lh >= 1.85 - 0.01
                && Math.max(m.pt, m.pb) >= 16 - 0.01
                && Math.max(m.pr, m.pl) >= 16 - 0.01
                && Math.max(m.mt, m.mb) >= 10 - 0.01;
        }}

        // تأكد من قفل ارتفاع الورقة ثم قِس الفراغ الحقيقي من مجموع الكتل
        applyPrintPhysicalSize(doc, true);
        void sheet.offsetHeight;
        let free = freeSpace();
        if (free <= 85) return 0;

        let steps = 0;
        let dataFs = 13;
        let dataPadY = 5;
        let dataPadX = 8;
        try {{
            const sample = sheet.querySelector("table.data-tbl td");
            if (sample) {{
                const cs = win.getComputedStyle(sample);
                dataFs = parseFloat(cs.fontSize) || dataFs;
                dataPadY = parseFloat(cs.paddingTop) || dataPadY;
                dataPadX = parseFloat(cs.paddingLeft) || dataPadX;
            }}
        }} catch (e0) {{}}

        while (free > 85 && steps < 28) {{
            const before = currentLegalMetrics();
            const beforeData = {{ fs: dataFs, padY: dataPadY, padX: dataPadX }};
            const fsCap = Math.min(13.5, dataFs + 0.5);
            if (atCap(before, dataFs) && dataFs >= 13.5 - 0.01) break;

            const next = {{
                fs: Math.min(fsCap, before.fs + 0.2),
                lh: Math.min(1.85, before.lh + 0.03),
                pt: Math.min(16, before.pt + 0.5),
                pr: Math.min(16, before.pr + 0.5),
                pb: Math.min(16, before.pb + 0.5),
                pl: Math.min(16, before.pl + 0.5),
                mt: Math.min(10, Math.max(before.mt, 3) + 0.35),
                mb: Math.min(10, Math.max(before.mb, 3) + 0.35)
            }};
            applyLegalMetrics(next);
            // الجدول والإقرار ينموان معاً بنفس الخطوة تقريباً
            dataFs = Math.min(13.5, Math.max(dataFs, next.fs - 0.25));
            dataPadY = Math.min(8, dataPadY + 0.2);
            dataPadX = Math.min(10, dataPadX + 0.2);
            applyDataTblBump(dataFs, dataPadY, dataPadX);
            void sheet.offsetHeight;

            const newFree = freeSpace();
            // توقف قبل التواقيع بهامش أمان 22px، ولا تتجاوز صفحة واحدة
            if (newFree < 22 || measureUsedH() > TARGET_H_PX - 22) {{
                applyLegalMetrics(before);
                applyDataTblBump(beforeData.fs, beforeData.padY, beforeData.padX);
                void sheet.offsetHeight;
                break;
            }}
            free = newFree;
            steps += 1;
            if (atCap(next, dataFs) && dataFs >= 13.5 - 0.01) break;
        }}
        applyPrintPhysicalSize(doc, true);
        return steps;
    }}

    function balanceA4Page(rootDoc) {{
        const doc = rootDoc || document;
        applyPrintPhysicalSize(doc, true);
        const down = stepDownFitA4(doc);
        const up = expandLegalToFillSpace(doc);
        applyPrintPhysicalSize(doc, true);
        return {{ down: down, up: up }};
    }}
    try {{ window.getPrintHeightTargets = getPrintHeightTargets; }} catch (e) {{}}
    try {{ window.applyPrintPhysicalSize = applyPrintPhysicalSize; }} catch (e) {{}}
    try {{ window.stepDownFitA4 = stepDownFitA4; }} catch (e) {{}}
    try {{ window.expandLegalToFillSpace = expandLegalToFillSpace; }} catch (e) {{}}
    try {{ window.balanceA4Page = balanceA4Page; }} catch (e) {{}}
    try {{ window.autoBalanceA4 = balanceA4Page; }} catch (e) {{}}
    try {{ window.fitSinglePageForPrint = balanceA4Page; }} catch (e) {{}}

    function syncIframeHeight() {{
        // ارتفاع إطار Streamlit يُحدَّد من بايثون (height=920) — لا نعيد ضبطه برمجياً
        return;
    }}
    try {{ window.syncIframeHeight = syncIframeHeight; }} catch (eW) {{}}

    function fitA4Preview() {{
        // المعاينة تُدار حصراً عبر khafar_preview_studio — لا flex/center ولا zoom على الإطار
        if (window.matchMedia && window.matchMedia("print").matches) return;
    }}

    function syncAllLivePads() {{
        try {{
            (LIVE_PADS || []).forEach(function(padId) {{ syncPadToSlot(padId); }});
        }} catch (e) {{}}
    }}
    try {{ window.syncAllLivePads = syncAllLivePads; }} catch (e) {{}}

    function prepareA4Print() {{
        syncAllLivePads();
        const viewport = document.getElementById("kh-preview-viewport") || document.getElementById("a4PreviewViewport");
        const frame = document.getElementById("a4PageFrame");
        const paper = document.getElementById("a4Sheet");
        const ios = /iPad|iPhone|iPod/.test(navigator.userAgent)
            || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        if (viewport) {{
            /* ممنوع تعديل viewport.style.height — CSS / Streamlit يحدّدان الارتفاع */
            viewport.style.overflow = "visible";
            viewport.style.zoom = "";
            viewport.style.maxHeight = "none";
            viewport.style.minWidth = "0";
        }}
        try {{
            var sizer = document.getElementById("kh-preview-sizer");
            var wrap = document.getElementById("kh-preview-paper");
            if (sizer) {{ sizer.style.width = "794px"; sizer.style.height = "auto"; sizer.style.overflow = "visible"; }}
            if (wrap) {{ wrap.style.transform = "none"; wrap.style.position = "static"; }}
        }} catch (ePrep) {{}}
        function releasePrintBox(el) {{
            if (!el) return;
            el.style.zoom = "";
            el.style.transform = "none";
            el.style.setProperty("display", "block", "important");
            el.style.setProperty("width", "100%", "important");
            el.style.setProperty("max-width", "100%", "important");
            el.style.setProperty("min-width", "0", "important");
            el.style.setProperty("height", "auto", "important");
            el.style.setProperty("min-height", "0", "important");
            el.style.setProperty("max-height", "none", "important");
            el.style.setProperty("overflow", "visible", "important");
            el.style.setProperty("margin", "0", "important");
            el.style.setProperty("box-sizing", "border-box", "important");
        }}
        releasePrintBox(frame);
        releasePrintBox(paper);
        if (ios) {{
            try {{
                document.body.style.zoom = "1";
                void document.body.offsetHeight;
                var contentH = document.documentElement.scrollHeight || document.body.scrollHeight || 0;
                if (contentH > 900) {{
                    document.body.style.zoom = String(Math.max(0.72, Math.min(1, 900 / contentH)));
                }}
            }} catch (eIos) {{}}
            return;
        }}
        applyPrintPhysicalSize(document, true);
        balanceA4Page(document);
    }}
    try {{ window.prepareA4Print = prepareA4Print; }} catch (e) {{}}

    function restoreA4Preview() {{
        const viewport = document.getElementById("kh-preview-viewport") || document.getElementById("a4PreviewViewport");
        const frame = document.getElementById("a4PageFrame");
        const paper = document.getElementById("a4Sheet");
        if (viewport) {{
            /* ممنوع تعديل viewport.style.height — أعد خصائص التمرير فقط واترك CSS يحدّد الارتفاع */
            viewport.style.overflow = "auto";
            try {{ viewport.style.removeProperty("max-height"); }} catch (eMh) {{}}
        }}
        try {{
            var wrap = document.getElementById("kh-preview-paper");
            if (wrap) {{
                wrap.style.position = "absolute";
                wrap.style.top = "0";
                wrap.style.left = "0";
            }}
        }} catch (eRest) {{}}
        if (frame) {{
            frame.style.zoom = "";
            frame.style.removeProperty("transform");
            frame.style.removeProperty("width");
            frame.style.height = "auto";
            frame.style.minHeight = "0";
            frame.style.maxHeight = "1220px";
            frame.style.overflowX = "hidden";
            frame.style.overflowY = "auto";
            frame.style.margin = "0 auto 12px auto";
        }}
        if (paper) {{
            paper.style.zoom = "";
            paper.style.removeProperty("transform");
            paper.style.removeProperty("width");
            paper.style.height = "auto";
            paper.style.minHeight = "0";
            paper.style.maxHeight = "none";
            paper.style.overflow = "visible";
            paper.style.margin = "0 auto";
            // امسح تصغير step-down من العناصر الداخلية بإعادة تحميل الأنماط عبر إزالة inline typography
            try {{
                paper.querySelectorAll("[style]").forEach(function(el) {{
                    if (!el.classList.contains("hdr-logo") && el.tagName !== "IMG") {{
                        ["font-size","padding-top","padding-bottom","margin-top","margin-bottom","line-height","height","width","max-height","max-width"]
                            .forEach(function(prop) {{
                                try {{
                                    if (el.style.getPropertyPriority(prop) === "important") {{
                                        el.style.removeProperty(prop);
                                    }}
                                }} catch (ie) {{}}
                            }});
                    }}
                }});
            }} catch (e3) {{}}
        }}
        try {{
            var fitBtn = document.querySelector('#zoomBar [data-kh-z="fit"], .kh-studio-bar [data-kh-z="fit"]');
            if (fitBtn) fitBtn.click();
            else fitA4Preview();
        }} catch (eFit) {{}}
        try {{ syncIframeHeight(); }} catch (e4) {{}}
    }}

    function collectPrintStyles() {{
        try {{
            return Array.from(document.querySelectorAll("style"))
                .map(function(node) {{ return node.outerHTML; }})
                .join("\\n");
        }} catch (e) {{
            return "";
        }}
    }}

    function buildCleanPrintHtml(frameHtml) {{
        var styles = collectPrintStyles();
        var topBar = ''
            + '<div class="no-print" style="position:sticky;top:0;z-index:9999;background:#14532d;color:#fff;'
            + 'padding:10px 12px;display:flex;justify-content:space-between;align-items:center;gap:8px;'
            + 'font-family:Cairo,Tahoma,sans-serif;direction:rtl;margin-bottom:10px;">'
            + '<button type="button" onclick="window.print()" style="background:#eab308;color:#000;border:none;'
            + 'padding:8px 14px;border-radius:6px;font-weight:800;font-size:14px;cursor:pointer;">'
            + '🖨️ اضغط للطباعة أو الحفظ PDF عبر مشاركة سفاري (⬆️)</button>'
            + '<button type="button" onclick="window.close()" style="background:#dc2626;color:#fff;border:none;'
            + 'padding:8px 14px;border-radius:6px;font-weight:800;font-size:14px;cursor:pointer;">✕ إغلاق</button>'
            + '</div>';
        var iosSafeCss = {json.dumps(_KHAFAR_IOS_SAFE_PRINT_CSS)};
        var iosAutoFitJs = {json.dumps(_KHAFAR_IOS_AUTOFIT_JS)};
        return '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8">'
            + '<meta name="viewport" content="width=794">'
            + '<meta name="format-detection" content="telephone=no">'
            + '<title>وثيقة رسمية - قسم مرور العارضة</title>'
            + '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800;900&family=Tajawal:wght@700;800;900&display=swap">'
            + styles
            + '<style id="khafar-ios-safe-print">' + iosSafeCss + '</style>'
            + '<style>'
            + '@media screen{{'
            + 'html,body{{margin:0 !important;padding:12px !important;background:#0f172a !important;'
            + 'display:block !important;direction:rtl !important;width:100% !important;height:auto !important;overflow:auto !important;}}'
            + '.no-print{{width:100% !important;max-width:720px !important;box-sizing:border-box !important;margin:0 auto 10px auto !important;}}'
            + '.a4-page-frame{{width:min(100%,794px) !important;max-width:100% !important;height:auto !important;'
            + 'max-height:none !important;min-height:0 !important;margin:0 auto 16px auto !important;'
            + 'display:block !important;overflow:visible !important;'
            + 'box-shadow:0 10px 28px rgba(0,0,0,0.45) !important;}}'
            + '.a4-sheet,.a4-paper{{width:100% !important;height:auto !important;min-height:0 !important;'
            + 'max-height:none !important;margin:0 auto !important;display:block !important;overflow:visible !important;}}'
            + '.report-attachments,.attachments-box,.attachment-grid{{width:100% !important;text-align:center !important;'
            + 'padding:4px 0 !important;page-break-inside:avoid !important;break-inside:avoid !important;display:block !important;}}'
            + '.report-attachments img,.attachments-box img,img.att-img{{display:inline-block !important;vertical-align:middle !important;'
            + 'width:130px !important;height:88px !important;margin:3px !important;object-fit:cover !important;'
            + 'border:1px solid #cbd5e1 !important;border-radius:4px !important;'
            + 'visibility:visible !important;opacity:1 !important;}}'
            + '}}'
            + '@media print{{.no-print{{display:none !important;}}'
            + '.report-attachments,.attachments-box{{width:100% !important;text-align:center !important;padding:4px 0 !important;'
            + 'page-break-inside:avoid !important;break-inside:avoid !important;display:block !important;}}'
            + 'table.sig-tbl,.sig-footer,.footer-qr,.signatures,.attachment-section{{page-break-inside:avoid !important;break-inside:avoid !important;}}'
            + '.report-attachments img,.attachments-box img,img.att-img{{display:inline-block !important;width:39mm !important;height:26mm !important;'
            + 'margin:3px !important;object-fit:cover !important;visibility:visible !important;opacity:1 !important;'
            + 'border:1px solid #cbd5e1 !important;border-radius:4px !important;'
            + '-webkit-print-color-adjust:exact !important;print-color-adjust:exact !important;}}}}'
            + '</style></head><body style="margin:0;padding:12px;background:#0f172a;direction:rtl;width:100%;height:auto;overflow:auto;">'
            + topBar + frameHtml
            + '<' + 'script>' + iosAutoFitJs + '(function(){{'
            + 'window.__khafarPrintWin=true;document.__khafarPrintWin=true;'
            + 'var IS_IOS=khafarDetectIOS();'
            + 'window.__khafarIsIOS=IS_IOS;'
            + 'function waitImagesThen(fn){{khafarWaitImagesThen(fn);}}'
            + 'function getPrintHeightTargets(){{var ios=IS_IOS;return {{isIOS:ios,TARGET_H_PX:ios?945:1035,FRAME_H_PX:ios?960:1040,FRAME_H_MM:ios?"254mm":"276mm"}};}}'
            + 'function applyPrintPhysicalSize(doc){{doc=doc||document;var t=getPrintHeightTargets();'
            + 'try{{var root=doc.documentElement,body=doc.body;'
            + 'if(t.isIOS){{if(root){{root.classList.remove("a4-print-desktop");root.classList.add("a4-print-ios");}}'
            + 'if(body){{body.classList.remove("a4-print-desktop");body.classList.add("a4-print-ios");}}'
            + '}}else{{if(root){{root.classList.remove("a4-print-ios");root.classList.add("a4-print-desktop");}}'
            + 'if(body){{body.classList.remove("a4-print-ios");body.classList.add("a4-print-desktop");}}}}catch(e){{}}'
            + 'var frame=doc.getElementById("a4PageFrame")||doc.querySelector(".a4-page-frame");'
            + 'var sheet=doc.getElementById("a4Sheet")||doc.querySelector(".a4-sheet")||doc.querySelector(".a4-paper");'
            + 'function releaseEl(el){{if(!el)return;try{{el.style.setProperty("display","block","important");'
            + 'el.style.setProperty("width","100%","important");el.style.setProperty("max-width","100%","important");'
            + 'el.style.setProperty("min-width","0","important");el.style.setProperty("height","auto","important");'
            + 'el.style.setProperty("max-height","none","important");el.style.setProperty("min-height","0","important");'
            + 'el.style.setProperty("overflow","visible","important");el.style.setProperty("margin","0","important");'
            + 'el.style.setProperty("box-sizing","border-box","important");'
            + 'el.style.setProperty("page-break-after","avoid","important");el.style.setProperty("page-break-inside","avoid","important");'
            + '}}catch(e2){{}}}}'
            + 'releaseEl(frame);releaseEl(sheet);'
            + 'if(t.isIOS){{try{{khafarIosAutoFitToOnePage();}}catch(eIos){{}}}}'
            + 'return t;}}'
            + 'function stepDownFitA4(rootDoc){{'
            + 'var doc=rootDoc||document;var t=getPrintHeightTargets();var TARGET_H_PX=t.TARGET_H_PX;'
            + 'var frame=doc.getElementById("a4PageFrame")||doc.querySelector(".a4-page-frame");'
            + 'var sheet=doc.getElementById("a4Sheet")||doc.querySelector(".a4-sheet")||doc.querySelector(".a4-paper");'
            + 'if(!sheet)return 0;'
            + 'try{{sheet.style.removeProperty("zoom");sheet.style.setProperty("transform","none","important");'
            + 'sheet.style.setProperty("width","100%","important");sheet.style.setProperty("max-width","100%","important");'
            + 'sheet.style.setProperty("margin-left","auto","important");sheet.style.setProperty("margin-right","auto","important");'
            + 'sheet.style.setProperty("box-sizing","border-box","important");}}catch(e){{}}'
            + 'try{{sheet.style.setProperty("height","auto","important");sheet.style.setProperty("min-height","0","important");'
            + 'sheet.style.setProperty("max-height","none","important");sheet.style.setProperty("overflow","visible","important");}}catch(e2){{}}'
            + 'function bumpDown(node,fontDelta,padDelta){{if(!node||!node.style)return;try{{'
            + 'var cs=(doc.defaultView||window).getComputedStyle(node);var fs=parseFloat(cs.fontSize)||0;'
            + 'if(fs>8.5)node.style.setProperty("font-size",Math.max(8.5,fs-fontDelta).toFixed(2)+"px","important");'
            + 'var pt=parseFloat(cs.paddingTop)||0;var pb=parseFloat(cs.paddingBottom)||0;'
            + 'if(pt>1||pb>1){{node.style.setProperty("padding-top",Math.max(1,pt-padDelta).toFixed(2)+"px","important");'
            + 'node.style.setProperty("padding-bottom",Math.max(1,pb-padDelta).toFixed(2)+"px","important");}}'
            + '}}catch(e4){{}}}}'
            + 'function shrinkOnce(){{'
            + 'var targets=sheet.querySelectorAll(".legal-box,.legal-box .legal-body,.legal-box .legal-title,.legal-box div,'
            + 'table.data-tbl th,table.data-tbl td,table.sig-tbl th,table.sig-tbl td,.sig-cell,.sig-head,.sig-person,.sig-role,'
            + '.doc-banner,.footer-qr,.footer-qr div,.hdr-right p,.hdr-left p,.a4-top-cell,.legal-wrap-cell,.sig-bottom-cell");'
            + 'targets.forEach(function(el){{bumpDown(el,0.4,1);}});'
            + 'try{{var cellsU=sheet.querySelectorAll("table.data-tbl th,table.data-tbl td");'
            + 'if(cellsU.length){{var fsU=parseFloat((doc.defaultView||window).getComputedStyle(cellsU[0]).fontSize)||12.5;'
            + 'fsU=Math.max(11,Math.min(13.5,fsU));cellsU.forEach(function(el){{el.style.setProperty("font-size",fsU.toFixed(2)+"px","important");'
            + 'el.style.setProperty("vertical-align","middle","important");'
            + 'el.querySelectorAll("*").forEach(function(ch){{try{{ch.style.removeProperty("font-size");}}catch(eU){{}}}});}});'
            + 'var legalU=sheet.querySelector(".legal-box");if(legalU){{legalU.style.setProperty("font-size",Math.min(fsU+0.25,13.5).toFixed(2)+"px","important");}}}}'
            + '}}catch(eNorm){{}}'
            + 'try{{sheet.querySelectorAll(".hdr-center img,.hdr-logo,img.sig-slot-img").forEach(function(img){{'
            + 'var cs=(doc.defaultView||window).getComputedStyle(img);var h=parseFloat(cs.height)||0;'
            + 'if(h>28){{var nh=Math.max(28,h-2);img.style.setProperty("height",nh+"px","important");'
            + 'img.style.setProperty("width",nh+"px","important");img.style.setProperty("max-height",nh+"px","important");'
            + 'img.style.setProperty("max-width",nh+"px","important");}}}});}}catch(e5){{}}}}'
            + 'var step=0;void sheet.offsetHeight;'
            + 'while((sheet.scrollHeight>TARGET_H_PX)&&step<10){{shrinkOnce();void sheet.offsetHeight;step+=1;}}'
            + 'applyPrintPhysicalSize(doc);'
            + 'if(frame){{try{{frame.style.setProperty("overflow","hidden","important");}}catch(e6){{}}}}'
            + 'return step;}}'
            + 'function expandLegalToFillSpace(rootDoc){{'
            + 'var doc=rootDoc||document;var t=getPrintHeightTargets();var TARGET_H_PX=t.TARGET_H_PX;'
            + 'var sheet=doc.getElementById("a4Sheet")||doc.querySelector(".a4-sheet")||doc.querySelector(".a4-paper");'
            + 'if(!sheet)return 0;var legal=sheet.querySelector(".legal-box");if(!legal)return 0;'
            + 'var win=doc.defaultView||window;'
            + 'try{{[legal].concat(Array.from(legal.querySelectorAll(".legal-title,.legal-body,div"))).forEach(function(el){{'
            + 'try{{el.style.removeProperty("font-size");el.style.removeProperty("line-height");'
            + 'el.style.removeProperty("padding");el.style.removeProperty("margin");}}catch(clr){{}}}});}}catch(eClr){{}}'
            + 'function blockH(el){{if(!el)return 0;try{{var cs=win.getComputedStyle(el);'
            + 'return (el.offsetHeight||0)+(parseFloat(cs.marginTop)||0)+(parseFloat(cs.marginBottom)||0);}}catch(e){{return el.offsetHeight||0;}}}}'
            + 'function measureUsedH(){{var sum=0;var topCell=sheet.querySelector(".a4-top-cell");'
            + 'if(topCell){{sum+=blockH(topCell);}}else{{sum+=blockH(sheet.querySelector(".hdr"));'
            + 'sum+=blockH(sheet.querySelector(".doc-banner"));sum+=blockH(sheet.querySelector("table.data-tbl"));}}'
            + 'sum+=blockH(legal);sum+=blockH(sheet.querySelector(".attachment-section"));'
            + 'sum+=blockH(sheet.querySelector(".sig-footer")||sheet.querySelector(".sig-bottom-cell"));return sum;}}'
            + 'function freeSpace(){{return TARGET_H_PX-measureUsedH();}}'
            + 'function currentLegalMetrics(){{var cs=win.getComputedStyle(legal);var fs=parseFloat(cs.fontSize)||12;var lhRatio=NaN;'
            + 'var lhRaw=cs.lineHeight;if(lhRaw&&lhRaw!=="normal"){{var lhPx=parseFloat(lhRaw);if(!isNaN(lhPx)&&fs>0)lhRatio=lhPx/fs;}}'
            + 'if(isNaN(lhRatio)||lhRatio<1.05)lhRatio=1.6;return {{fs:fs,lh:lhRatio,pt:parseFloat(cs.paddingTop)||0,'
            + 'pr:parseFloat(cs.paddingRight)||0,pb:parseFloat(cs.paddingBottom)||0,pl:parseFloat(cs.paddingLeft)||0,'
            + 'mt:parseFloat(cs.marginTop)||0,mb:parseFloat(cs.marginBottom)||0}};}}'
            + 'function applyLegalMetrics(m){{var padY=Math.min(16,Math.max(m.pt,m.pb));var padX=Math.min(16,Math.max(m.pr,m.pl));'
            + 'var marY=Math.min(10,Math.max(m.mt,m.mb,0));'
            + 'legal.style.setProperty("font-size",m.fs.toFixed(2)+"px","important");'
            + 'legal.style.setProperty("line-height",m.lh.toFixed(3),"important");'
            + 'legal.style.setProperty("padding",padY.toFixed(2)+"px "+padX.toFixed(2)+"px","important");'
            + 'legal.style.setProperty("margin",marY.toFixed(2)+"px 0","important");'
            + 'legal.querySelectorAll(".legal-body,.legal-title,div").forEach(function(el){{'
            + 'el.style.setProperty("font-size","inherit","important");'
            + 'el.style.setProperty("line-height","inherit","important");}});}}'
            + 'function applyDataTblBump(fs,padY,padX){{sheet.querySelectorAll("table.data-tbl th,table.data-tbl td").forEach(function(el){{'
            + 'el.style.setProperty("font-size",fs.toFixed(2)+"px","important");'
            + 'el.style.setProperty("vertical-align","middle","important");'
            + 'el.style.setProperty("padding",padY.toFixed(2)+"px "+padX.toFixed(2)+"px","important");'
            + 'el.querySelectorAll("*").forEach(function(ch){{try{{ch.style.removeProperty("font-size");}}catch(eC){{}}}});}});}}'
            + 'function atCap(m,dataFsNow){{var fsCap=Math.min(13.5,(dataFsNow||13)+0.5);'
            + 'return m.fs>=fsCap-0.01&&m.lh>=1.84&&Math.max(m.pt,m.pb)>=15.99&&Math.max(m.pr,m.pl)>=15.99&&Math.max(m.mt,m.mb)>=9.99;}}'
            + 'applyPrintPhysicalSize(doc);void sheet.offsetHeight;var free=freeSpace();if(free<=85)return 0;'
            + 'var steps=0;var dataFs=13;var dataPadY=5;var dataPadX=8;'
            + 'try{{var sample=sheet.querySelector("table.data-tbl td");if(sample){{var cs0=win.getComputedStyle(sample);'
            + 'dataFs=parseFloat(cs0.fontSize)||dataFs;dataPadY=parseFloat(cs0.paddingTop)||dataPadY;'
            + 'dataPadX=parseFloat(cs0.paddingLeft)||dataPadX;}}}}catch(e0){{}}'
            + 'while(free>85&&steps<28){{var before=currentLegalMetrics();var beforeData={{fs:dataFs,padY:dataPadY,padX:dataPadX}};'
            + 'var fsCap=Math.min(13.5,dataFs+0.5);if(atCap(before,dataFs)&&dataFs>=13.49)break;'
            + 'var next={{fs:Math.min(fsCap,before.fs+0.2),lh:Math.min(1.85,before.lh+0.03),'
            + 'pt:Math.min(16,before.pt+0.5),pr:Math.min(16,before.pr+0.5),'
            + 'pb:Math.min(16,before.pb+0.5),pl:Math.min(16,before.pl+0.5),'
            + 'mt:Math.min(10,Math.max(before.mt,3)+0.35),mb:Math.min(10,Math.max(before.mb,3)+0.35)}};'
            + 'applyLegalMetrics(next);dataFs=Math.min(13.5,Math.max(dataFs,next.fs-0.25));dataPadY=Math.min(8,dataPadY+0.2);'
            + 'dataPadX=Math.min(10,dataPadX+0.2);applyDataTblBump(dataFs,dataPadY,dataPadX);void sheet.offsetHeight;'
            + 'var newFree=freeSpace();'
            + 'if(newFree<22||measureUsedH()>TARGET_H_PX-22){{applyLegalMetrics(before);'
            + 'applyDataTblBump(beforeData.fs,beforeData.padY,beforeData.padX);void sheet.offsetHeight;break;}}'
            + 'free=newFree;steps+=1;if(atCap(next,dataFs)&&dataFs>=13.49)break;}}'
            + 'applyPrintPhysicalSize(doc);return steps;}}'
            + 'function balanceA4Page(rootDoc){{var doc=rootDoc||document;applyPrintPhysicalSize(doc);'
            + 'if(!IS_IOS){{stepDownFitA4(doc);expandLegalToFillSpace(doc);applyPrintPhysicalSize(doc);}}'
            + 'else{{try{{khafarIosAutoFitToOnePage();}}catch(eI){{}}}}}}'
            + 'window.stepDownFitA4=stepDownFitA4;window.expandLegalToFillSpace=expandLegalToFillSpace;window.balanceA4Page=balanceA4Page;'
            + 'function go(){{waitImagesThen(function(){{try{{balanceA4Page(document);}}catch(e){{}}'
            + 'try{{if(IS_IOS)khafarIosAutoFitToOnePage();}}catch(eIos){{}}'
            + 'try{{window.focus();}}catch(e2){{}}try{{window.print();}}catch(e3){{}}}});}}'
            + 'if(document.fonts&&document.fonts.ready){{document.fonts.ready.then(function(){{setTimeout(go,450);}});}}'
            + 'else{{setTimeout(go,450);}}'
            + 'window.addEventListener("load",function(){{setTimeout(go,700);}});'
            + 'window.addEventListener("beforeprint",function(){{try{{balanceA4Page(document);if(IS_IOS)khafarIosAutoFitToOnePage();}}catch(e){{}}}});'
            + '}}());<' + '/script>'
            + '<' + '/body><' + '/html>';
    }}

    function openOfficialPrintWindow() {{
        // مسار متزامن 100%: مزامنة التواقيع ثم window.open داخل نفس ضغطة المستخدم
        try {{ syncAllLivePads(); }} catch (e) {{}}
        try {{ prepareA4Print(); }} catch (e2) {{}}
        var frame = document.getElementById("a4PageFrame")
            || document.querySelector(".a4-page-frame");
        var sheet = document.getElementById("a4Sheet")
            || document.querySelector(".a4-page")
            || document.querySelector(".a4-paper");
        if (!frame && !sheet) {{
            alert("لم يتم العثور على ورقة A4");
            return;
        }}
        var printWin = window.open("", "_blank");
        function waitDocImagesThen(fn, rootDoc) {{
            var doc = rootDoc || document;
            var imgs = Array.prototype.slice.call(doc.images || []);
            var pending = imgs.length;
            var done = false;
            function finish() {{
                if (done) return;
                done = true;
                try {{ fn(); }} catch (eW) {{}}
            }}
            var timer = setTimeout(finish, 250);
            if (!pending) {{ clearTimeout(timer); setTimeout(finish, 250); return; }}
            imgs.forEach(function(im) {{
                if (im.complete) {{
                    pending -= 1;
                    if (pending <= 0) {{ clearTimeout(timer); setTimeout(finish, 50); }}
                    return;
                }}
                var tick = function() {{
                    pending -= 1;
                    if (pending <= 0) {{ clearTimeout(timer); setTimeout(finish, 50); }}
                }};
                im.addEventListener("load", tick);
                im.addEventListener("error", tick);
            }});
        }}
        if (!printWin || printWin.closed || typeof printWin.closed === "undefined") {{
            var hint = document.getElementById("iosPrintHint");
            if (hint) hint.style.display = "block";
            try {{ prepareA4Print(); }} catch (e3) {{}}
            waitDocImagesThen(function() {{
                try {{
                    if (typeof window.khafarPortalPrint === "function") {{
                        window.khafarPortalPrint();
                        return;
                    }}
                }} catch (e4a) {{}}
                try {{ window.print(); }} catch (e4) {{}}
            }});
            return;
        }}
        var hintHide = document.getElementById("iosPrintHint");
        if (hintHide) hintHide.style.display = "none";
        var cleanHtml = buildCleanPrintHtml((frame || sheet).outerHTML);
        try {{
            printWin.document.open();
            printWin.document.write(cleanHtml);
            printWin.document.close();
        }} catch (e5) {{
            try {{ prepareA4Print(); }} catch (e6a) {{}}
            waitDocImagesThen(function() {{
                try {{
                    if (typeof window.khafarPortalPrint === "function") {{
                        window.khafarPortalPrint();
                        return;
                    }}
                }} catch (e6b) {{}}
                try {{ window.print(); }} catch (e6) {{}}
            }});
        }}
        setTimeout(function() {{ try {{ restoreA4Preview(); }} catch (e7) {{}} }}, 1200);
    }}
    try {{ window.openOfficialPrintWindow = openOfficialPrintWindow; }} catch (e) {{}}

    var printBtn = document.getElementById("printOfficialBtn");
    if (printBtn) {{
        printBtn.addEventListener("click", function(ev) {{
            ev.preventDefault();
            openOfficialPrintWindow();
        }});
    }}

    window.onbeforeprint = prepareA4Print;
    window.addEventListener("beforeprint", prepareA4Print);
    window.addEventListener("afterprint", restoreA4Preview);
    function scheduleA4Fit() {{
        fitA4Preview();
        try {{ syncIframeHeight(); }} catch (eH) {{}}
    }}
    // ضبط ارتفاع إطار المعاينة مرة واحدة عند التحميل فقط — بلا ResizeObserver/setInterval
    function bindSyncIframeHeightOnce() {{
        try {{
            document.addEventListener("DOMContentLoaded", function() {{
                try {{ fitA4Preview(); }} catch (e0) {{}}
                try {{ syncIframeHeight(); }} catch (e1) {{}}
            }});
        }} catch (eDom) {{}}
        window.addEventListener("load", function() {{
            try {{ fitA4Preview(); }} catch (e2) {{}}
            try {{ syncIframeHeight(); }} catch (e3) {{}}
        }});
    }}
    bindSyncIframeHeightOnce();
</script>




<style id="khafar-final-a4-fix">
  .live-sig-dock {{ position: relative !important; z-index: 25 !important; pointer-events: auto !important; }}
  canvas[id^="pad_"], .live-sig-dock canvas {{ touch-action: none !important; -ms-touch-action: none !important; -webkit-user-select: none !important; user-select: none !important; -webkit-touch-callout: none !important; pointer-events: auto !important; cursor: crosshair !important; display: block !important; }}
  .legal-box {{
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    flex: 1 1 auto !important;
    background: #f8fafc !important;
    border: 1.4px solid #cbd5e1 !important;
    border-right: 5px solid #0f3d2e !important;
    border-radius: 6px !important;
    width: 100% !important;
    box-sizing: border-box !important;
  }}
  .legal-box .legal-box-title {{
    font-weight: 800 !important;
    color: #000000 !important;
    text-align: right !important;
    margin-bottom: 6px !important;
  }}
  .legal-box .legal-box-body {{
    direction: rtl !important;
    unicode-bidi: embed !important;
    text-align: right !important;
    text-align-last: right !important;
    color: #000000 !important;
    font-weight: 700 !important;
    overflow-wrap: break-word !important;
    white-space: normal !important;
    word-spacing: normal !important;
  }}
  .legal-box .legal-addr {{
    text-align: center !important;
    text-align-last: center !important;
    line-height: 1.35 !important;
    word-spacing: normal !important;
  }}
  .legal-box .legal-salam {{
    text-align: right !important;
    text-align-last: right !important;
    line-height: 1.35 !important;
    word-spacing: normal !important;
  }}
  .legal-box .legal-letter-body {{
    direction: rtl !important;
    text-align: justify !important;
    text-justify: inter-word !important;
    text-align-last: right !important;
    line-height: 1.75 !important;
    word-spacing: normal !important;
    overflow-wrap: break-word !important;
    white-space: normal !important;
    color: #000000 !important;
    font-weight: 700 !important;
  }}
  img.sig-slot-img {{
    background: #ffffff !important;
    mix-blend-mode: normal !important;
    height: 44px !important;
    max-height: 46px !important;
    width: auto !important;
    max-width: 92% !important;
    object-fit: contain !important;
    margin: 2px auto !important;
  }}
  #khafarIosShareTray {{
    display: none;
    flex-direction: column;
    gap: 8px;
    width: 100%;
    max-width: 760px;
    margin: 8px auto 12px auto;
    padding: 12px 14px;
    background: linear-gradient(135deg, #0d3b2e 0%, #07231b 100%);
    border: 2px solid #d4a853;
    border-radius: 12px;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.35);
    direction: rtl;
    box-sizing: border-box;
    font-family: 'Cairo', Tahoma, sans-serif;
  }}
  #khafarIosShareTray .ios-ready-main-btn {{
    width: 100%;
    background: linear-gradient(135deg, #eab308 0%, #ca8a04 100%);
    color: #0b1512;
    border: none;
    border-radius: 9px;
    padding: 12px 14px;
    font-family: 'Cairo', Tahoma, sans-serif;
    font-size: 14.5px;
    font-weight: 900;
    cursor: pointer;
    text-align: center;
  }}
  #khafarIosShareTray .ios-ready-sub-row {{
    display: flex;
    gap: 8px;
    justify-content: center;
    flex-wrap: wrap;
  }}
  #khafarIosShareTray .ios-ready-sec-btn {{
    flex: 1 1 auto;
    background: rgba(255, 255, 255, 0.12);
    color: #ffffff;
    border: 1px solid rgba(212, 168, 83, 0.55);
    border-radius: 8px;
    padding: 8px 12px;
    font-family: 'Cairo', Tahoma, sans-serif;
    font-size: 12.5px;
    font-weight: 800;
    cursor: pointer;
    text-align: center;
    text-decoration: none;
  }}
  @media screen {{
    #zoomBar, .kh-studio-bar {{
      display: flex !important;
      flex-wrap: nowrap !important;
      justify-content: space-between !important;
      align-items: center !important;
      gap: 6px !important;
      width: 100% !important;
      max-width: 100% !important;
      margin: 0 0 10px 0 !important;
      padding: 0 !important;
      background: transparent !important;
      border: none !important;
      box-shadow: none !important;
      direction: rtl !important;
    }}
    #khafarZoomViewport, #a4PreviewViewport, #kh-preview-viewport, .kh-preview-viewport, .a4-preview-viewport {{
      width: 100% !important;
      direction: ltr !important;
      text-align: center !important;
      overflow: auto !important;
      padding: 12px !important;
      height: 840px !important;
      min-height: 840px !important;
      max-height: none !important;
      box-sizing: border-box !important;
      background: #DDE5DF !important;
      -webkit-overflow-scrolling: touch !important;
      display: block !important;
      justify-content: unset !important;
      align-items: unset !important;
    }}
    @media (max-width: 767px) {{
      #khafarZoomViewport, #a4PreviewViewport, #kh-preview-viewport, .kh-preview-viewport, .a4-preview-viewport {{
        height: 540px !important;
        min-height: 520px !important;
        max-height: none !important;
      }}
    }}
  }}
  @media print {{
    @page {{ size: A4 portrait; margin: 5mm; }}
    html, body {{
      margin: 0 !important;
      padding: 0 !important;
      background: #ffffff !important;
      width: 100% !important;
      height: auto !important;
      min-height: 0 !important;
      overflow: visible !important;
      -webkit-text-size-adjust: 100% !important;
      text-size-adjust: 100% !important;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}
    .no-print, .toolbar, #zoomBar, .zoom-bar, .live-sig-dock, #printOfficialBtn, .print-btn, #khafarIosShareTray {{
      display: none !important;
    }}
    #khafarZoomViewport, #khafarZoomSizer, #khafarZoomCanvas {{
      position: static !important;
      display: block !important;
      width: 100% !important;
      min-width: 0 !important;
      max-width: 100% !important;
      height: auto !important;
      min-height: 0 !important;
      max-height: none !important;
      overflow: visible !important;
      transform: none !important;
      margin: 0 !important;
      padding: 0 !important;
      box-sizing: border-box !important;
    }}
    #a4Sheet, .a4-sheet.a4-paper {{
      display: flex !important;
      flex-direction: column !important;
      justify-content: flex-start !important;
      width: 100% !important;
      min-width: 0 !important;
      max-width: 100% !important;
      height: auto !important;
      min-height: 281mm !important;
      max-height: none !important;
      margin: 0 !important;
      padding: 0 !important;
      box-sizing: border-box !important;
      overflow: visible !important;
      box-shadow: none !important;
      border: 2px solid #065F46 !important;
      outline: 1px solid #A7F3D0 !important;
      outline-offset: -5px !important;
      border-radius: 0 !important;
      background: #ffffff !important;
      page-break-after: avoid !important;
      page-break-inside: avoid !important;
      break-inside: avoid !important;
    }}
    #a4Sheet .a4-row-bot,
    #a4Sheet .sig-footer,
    .a4-sheet.a4-paper .a4-row-bot,
    .a4-sheet.a4-paper .sig-footer {{
      margin-top: auto !important;
      padding-top: 14px !important;
    }}
    #a4Sheet table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td,
    .a4-sheet.a4-paper table.sig-tbl:not(.sig-multi):not(.sig-tbl-tox) td {{
      height: 84px !important;
      min-height: 78px !important;
      max-height: 88px !important;
    }}
    #a4Sheet table.sig-tbl th,
    #a4Sheet .sig-head,
    .a4-sheet.a4-paper table.sig-tbl th,
    .a4-sheet.a4-paper .sig-head {{
      height: auto !important; min-height: 0 !important; max-height: 28px !important;
      padding: 5px 8px !important; line-height: 1.3 !important; background: #EEF3F0 !important;
      font-size: 11.5px !important; font-weight: 800 !important; vertical-align: middle !important;
    }}
    .report-attachments, .attachments-box, .attachment-grid {{
      width: 100% !important; text-align: center !important; padding: 4px 0 !important;
      page-break-inside: avoid !important; break-inside: avoid !important; display: block !important;
    }}
    .report-attachments img, .attachments-box img, img.att-img {{
      display: inline-block !important; width: 39mm !important; height: 26mm !important;
      margin: 3px !important; object-fit: cover !important;
      visibility: visible !important; opacity: 1 !important;
      border: 1px solid #cbd5e1 !important; border-radius: 4px !important;
      -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
    }}
  }}
</style>
<script id="khafar-final-js-fix">
(function() {{
  window.__padInk = window.__padInk || {{}};
  window.__cachedIosPdfAb = null;
  window.__cachedIosPdfName = 'Maroor_AlArdah_Official.pdf';

  function inkDensityPix(r, g, b, a) {{
    return (a / 255.0) * (255 - Math.min(r, g, b));
  }}
  function canvasHasVisibleInk(canvas) {{
    try {{
      if (!canvas || !canvas.width || !canvas.height) return false;
      var ctx = canvas.getContext('2d');
      var data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      for (var i = 0; i < data.length; i += 64) {{
        if (inkDensityPix(data[i], data[i + 1], data[i + 2], data[i + 3]) >= 25) return true;
      }}
    }} catch (e) {{}}
    return false;
  }}

  function findSlotForPad(padId) {{
    if (!padId) return null;
    var exact = document.getElementById('slot_' + padId);
    if (exact) return exact;
    try {{
      exact = document.querySelector('#a4Sheet img#slot_' + padId);
      if (exact) return exact;
    }} catch (e) {{}}
    var aliases = {{
      officer: ['slot_officer', 'slot_khafar_duty_tox'],
      khafar: ['slot_officer', 'slot_khafar_duty_tox'],
      duty: ['slot_duty']
    }};
    var ids = aliases[padId] || [];
    for (var ai = 0; ai < ids.length; ai++) {{
      var el = document.getElementById(ids[ai]);
      if (el) return el;
    }}
    return null;
  }}

  function colorizeDataImgToBlue(imgEl) {{
    try {{
      if (!imgEl || imgEl.tagName !== 'IMG') return;
      var curSrc = (imgEl.getAttribute('src') || '').trim();
      if (!curSrc || curSrc.indexOf('data:image/') !== 0) return;
      if (imgEl.dataset.blueSrc === curSrc) return;

      var paintBlue = function(sourceImg) {{
        try {{
          var w = sourceImg.naturalWidth || sourceImg.width || 320;
          var h = sourceImg.naturalHeight || sourceImg.height || 120;
          if (w < 4 || h < 4) return;
          var cv = document.createElement('canvas');
          cv.width = w;
          cv.height = h;
          var cctx = cv.getContext('2d');
          cctx.clearRect(0, 0, w, h);
          cctx.drawImage(sourceImg, 0, 0, w, h);
          var imData = cctx.getImageData(0, 0, w, h);
          var d = imData.data;
          var solid = 0, sampled = 0, anyInk = false;
          for (var i = 0; i < d.length; i += 4) {{
            sampled += 1;
            var dens = inkDensityPix(d[i], d[i + 1], d[i + 2], d[i + 3]);
            if (dens < 25) {{
              d[i] = 255; d[i + 1] = 255; d[i + 2] = 255; d[i + 3] = 0;
              continue;
            }}
            anyInk = true;
            var oa = Math.min(255, dens * 2.0);
            d[i] = 0; d[i + 1] = 56; d[i + 2] = 168; d[i + 3] = oa;
            if (oa >= 180) solid += 1;
          }}
          if (!anyInk || (sampled > 0 && (solid / sampled) > 0.55)) {{
            imgEl.removeAttribute('src');
            imgEl.style.setProperty('display', 'none', 'important');
            try {{
              Object.keys(sessionStorage || {{}}).forEach(function(k) {{
                if (!k) return;
                if (k.indexOf('khafar_doc_sig') === 0 || k.indexOf('pad_') === 0 || k.indexOf('khafar_duty_sig') === 0 || k.indexOf('khafar_manager_sig') === 0) {{
                  /* لا تمسح كل المفاتيح؛ يُترك المسح لصور الـ slot التالفة فقط */
                }}
              }});
            }} catch (eSs) {{}}
            return;
          }}
          cctx.putImageData(imData, 0, 0);
          var blueUrl = cv.toDataURL('image/png');
          imgEl.dataset.blueSrc = blueUrl;
          imgEl.setAttribute('src', blueUrl);
        }} catch (err) {{}}
      }};

      if (imgEl.complete && imgEl.naturalWidth > 0) paintBlue(imgEl);
      else {{
        var loader = new Image();
        loader.onload = function() {{ paintBlue(loader); }};
        loader.src = curSrc;
      }}
    }} catch (e) {{}}
  }}

  function ensureAllSignaturesBlue(docRoot) {{
    try {{
      var sheet = (docRoot.getElementById ? docRoot.getElementById('a4Sheet') : null)
        || (docRoot.querySelector ? docRoot.querySelector('#a4Sheet') : null);
      if (!sheet) return;
      sheet.querySelectorAll('table.sig-tbl img, img.sig-slot-img, img[id^="slot_"]').forEach(function(im) {{
        colorizeDataImgToBlue(im);
      }});
      sheet.querySelectorAll('table.sig-tbl svg path, table.sig-tbl svg polyline, table.sig-tbl svg line').forEach(function(node) {{
        var st = (node.getAttribute('stroke') || '').toLowerCase();
        if (st && st !== 'none' && st.indexOf('#fff') !== 0) node.setAttribute('stroke', '#0038A8');
        node.style.setProperty('stroke', '#0038A8', 'important');
      }});
    }} catch (e) {{}}
  }}
  window.__khafarEnsureBlueSigs = ensureAllSignaturesBlue;

  window.clearLivePad = function(padId) {{
    window.__cachedIosPdfAb = null;
    var c = document.getElementById('pad_' + padId);
    if (c) {{
      delete c.dataset.hasInk;
      window.__padInk[padId] = false;
      var ctx = c.getContext('2d');
      if (ctx) ctx.clearRect(0, 0, c.width, c.height);
    }}
    var s = findSlotForPad(padId);
    if (s) {{
      s.removeAttribute('src');
      s.style.setProperty('display', 'none', 'important');
    }}
    try {{
      if (typeof padStoreDel === 'function' && typeof padStorageKey === 'function') {{
        padStoreDel(padStorageKey(padId));
      }} else if (typeof padStorageKey === 'function') {{
        sessionStorage.removeItem(padStorageKey(padId));
        localStorage.removeItem(padStorageKey(padId));
      }}
    }} catch (e) {{}}
    try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'waiting'); }} catch (e2) {{}}
  }};

  window.syncPadToSlot = function(padId) {{
    var canvas = document.getElementById('pad_' + padId);
    var slot = findSlotForPad(padId);
    if (!canvas || !slot || !canvas.width || !canvas.height) return;

    var hasInk = (canvas.dataset.hasInk === '1') || !!window.__padInk[padId] || canvasHasVisibleInk(canvas);
    if (!hasInk) {{
      var saved = '';
      try {{
        if (typeof padStoreGet === 'function' && typeof padStorageKey === 'function') {{
          saved = padStoreGet(padStorageKey(padId)) || '';
        }}
      }} catch (e) {{}}
      // لا تستعد تواقيع الأطراف من التخزين القديم؛ الرسمي فقط عبر PRELOADED
      if (!saved || (typeof isOfficialPad === 'function' && !isOfficialPad(padId))) {{
        try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'waiting'); }} catch (eW) {{}}
        return;
      }}
      if (saved.indexOf('data:image') !== 0) saved = 'data:image/png;base64,' + saved;
      slot.setAttribute('src', saved);
      slot.setAttribute('style', 'display:block !important; visibility:visible !important; opacity:1 !important; height:38px !important; max-height:40px !important; width:auto !important; max-width:92% !important; margin:2px auto !important; object-fit:contain !important; background:#ffffff !important; mix-blend-mode:normal !important; border:none !important;');
      colorizeDataImgToBlue(slot);
      try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'saved'); }} catch (eS) {{}}
      return;
    }}

    var srcData = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
    var minX = canvas.width, minY = canvas.height, maxX = -1, maxY = -1;
    for (var yy = 0; yy < canvas.height; yy++) {{
      for (var xx = 0; xx < canvas.width; xx++) {{
        var ii = (yy * canvas.width + xx) * 4;
        if (inkDensityPix(srcData[ii], srcData[ii + 1], srcData[ii + 2], srcData[ii + 3]) < 25) continue;
        if (xx < minX) minX = xx;
        if (yy < minY) minY = yy;
        if (xx > maxX) maxX = xx;
        if (yy > maxY) maxY = yy;
      }}
    }}
    if (maxX < 0) {{
      try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'waiting'); }} catch (eEmpty) {{}}
      return;
    }}
    var padM = 8;
    minX = Math.max(0, minX - padM); minY = Math.max(0, minY - padM);
    maxX = Math.min(canvas.width - 1, maxX + padM); maxY = Math.min(canvas.height - 1, maxY + padM);
    var out = document.createElement('canvas');
    out.width = maxX - minX + 1;
    out.height = maxY - minY + 1;
    var octx = out.getContext('2d');
    octx.clearRect(0, 0, out.width, out.height);
    octx.drawImage(canvas, minX, minY, out.width, out.height, 0, 0, out.width, out.height);
    var od = octx.getImageData(0, 0, out.width, out.height);
    var px = od.data;
    for (var pj = 0; pj < px.length; pj += 4) {{
      var dens = inkDensityPix(px[pj], px[pj + 1], px[pj + 2], px[pj + 3]);
      if (dens < 25) {{
        px[pj] = 255; px[pj + 1] = 255; px[pj + 2] = 255; px[pj + 3] = 0;
      }} else {{
        px[pj] = 0; px[pj + 1] = 56; px[pj + 2] = 168; px[pj + 3] = Math.min(255, dens * 2.0);
      }}
    }}
    octx.putImageData(od, 0, 0);
    var dataUrl = out.toDataURL('image/png');
    slot.setAttribute('src', dataUrl);
    slot.setAttribute('style', 'display:block !important; visibility:visible !important; opacity:1 !important; height:38px !important; max-height:40px !important; width:auto !important; max-width:92% !important; margin:2px auto !important; object-fit:contain !important; background:#ffffff !important; mix-blend-mode:normal !important; border:none !important;');
    colorizeDataImgToBlue(slot);
    try {{
      var b64 = (dataUrl.split(',')[1] || '');
      if (b64 && typeof padStoreSet === 'function' && typeof padStorageKey === 'function') {{
        padStoreSet(padStorageKey(padId), b64);
      }}
    }} catch (e) {{}}
    try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'saved'); }} catch (eS2) {{}}
  }};

  window.syncAllLivePads = function() {{
    var pads = document.querySelectorAll('canvas[id^="pad_"]');
    Array.prototype.forEach.call(pads, function(cv) {{
      var pid = cv.id.slice(4);
      if (pid) window.syncPadToSlot(pid);
    }});
  }};

  function setupSingleTouchPad(origCv, idx) {{
    if (!origCv || origCv.dataset.khTouchBound === '1') return;
    var padId = (origCv.id && origCv.id.indexOf('pad_') === 0) ? origCv.id.slice(4) : (origCv.getAttribute('data-pad') || ('auto_' + idx));
    origCv.id = 'pad_' + padId;

    var snap = null;
    if (origCv.width > 0 && origCv.height > 0 && canvasHasVisibleInk(origCv)) {{
      snap = document.createElement('canvas');
      snap.width = origCv.width;
      snap.height = origCv.height;
      snap.getContext('2d').drawImage(origCv, 0, 0);
    }}

    var cv = origCv.cloneNode(false);
    cv.dataset.khTouchBound = '1';
    cv.style.setProperty('touch-action', 'none', 'important');
    cv.style.setProperty('-ms-touch-action', 'none', 'important');
    cv.style.setProperty('-webkit-user-select', 'none', 'important');
    cv.style.setProperty('user-select', 'none', 'important');
    cv.style.setProperty('-webkit-touch-callout', 'none', 'important');
    cv.style.setProperty('pointer-events', 'auto', 'important');
    cv.style.setProperty('cursor', 'crosshair', 'important');

    if (origCv.parentNode) origCv.parentNode.replaceChild(cv, origCv);

    function ensureBitmapSize() {{
      var rect = cv.getBoundingClientRect();
      if (cv.width < 60 || cv.height < 30) {{
        var dpr = Math.min(window.devicePixelRatio || 1, 2);
        cv.width = Math.max(320, Math.round((rect.width || 320) * dpr));
        cv.height = Math.max(120, Math.round((rect.height || 120) * dpr));
      }}
    }}
    ensureBitmapSize();

    var ctx = cv.getContext('2d');
    if (snap && ctx) {{
      ctx.drawImage(snap, 0, 0, cv.width, cv.height);
      cv.dataset.hasInk = '1';
      window.__padInk[padId] = true;
      setTimeout(function() {{ window.syncPadToSlot(padId); }}, 30);
    }} else {{
      try {{
        var savedB64 = '';
        if (typeof padStoreGet === 'function' && typeof padStorageKey === 'function') {{
          // الأطراف فقط من sessionStorage المرتبط بالـ nonce؛ الرسمي عبر PRELOADED
          if (typeof isOfficialPad !== 'function' || !isOfficialPad(padId)) {{
            savedB64 = padStoreGet(padStorageKey(padId)) || '';
          }}
        }}
        if (!savedB64 && PRELOADED_SIGS && PRELOADED_SIGS[padId]) {{
          savedB64 = PRELOADED_SIGS[padId];
        }}
        if (savedB64) {{
          var img = new Image();
          img.onload = function() {{
            ensureBitmapSize();
            ctx.drawImage(img, 0, 0, cv.width, cv.height);
            cv.dataset.hasInk = '1';
            window.__padInk[padId] = true;
            window.syncPadToSlot(padId);
          }};
          img.src = savedB64.indexOf('data:image') === 0 ? savedB64 : ('data:image/png;base64,' + savedB64);
        }} else {{
          try {{ if (typeof setPadStatus === 'function') setPadStatus(padId, 'waiting'); }} catch (eW2) {{}}
        }}
      }} catch (e) {{}}
    }}

    var isDrawing = false, lastX = 0, lastY = 0, midX = 0, midY = 0, lastTouchTs = 0;

    function getCoords(clientX, clientY) {{
      ensureBitmapSize();
      var r = cv.getBoundingClientRect();
      var rw = r.width || cv.offsetWidth || cv.width || 320;
      var rh = r.height || cv.offsetHeight || cv.height || 120;
      return {{ x: (clientX - r.left) * (cv.width / rw), y: (clientY - r.top) * (cv.height / rh) }};
    }}

    function strokeWidth() {{
      return Math.max(2.6, Math.min(3.0, (cv.width / 340) * 2.7));
    }}

    function beginDraw(pt) {{
      isDrawing = true;
      lastX = pt.x; lastY = pt.y; midX = pt.x; midY = pt.y;
      cv.dataset.hasInk = '1';
      window.__padInk[padId] = true;
      window.__cachedIosPdfAb = null;
      var lw = strokeWidth();
      ctx.fillStyle = '#0038A8';
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, lw * 0.52, 0, Math.PI * 2);
      ctx.fill();
    }}

    function moveDraw(pt) {{
      if (!isDrawing) return;
      var nextMidX = (lastX + pt.x) / 2;
      var nextMidY = (lastY + pt.y) / 2;
      ctx.strokeStyle = '#0038A8';
      ctx.lineWidth = strokeWidth();
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.beginPath();
      ctx.moveTo(midX, midY);
      ctx.quadraticCurveTo(lastX, lastY, nextMidX, nextMidY);
      ctx.stroke();
      lastX = pt.x; lastY = pt.y; midX = nextMidX; midY = nextMidY;
    }}

    function endDraw() {{
      if (!isDrawing) return;
      isDrawing = false;
      window.syncPadToSlot(padId);
    }}

    cv.addEventListener('touchstart', function(ev) {{
      lastTouchTs = Date.now();
      if (ev.cancelable) ev.preventDefault();
      ev.stopPropagation();
      var t = (ev.changedTouches && ev.changedTouches[0]) || (ev.touches && ev.touches[0]);
      if (t) beginDraw(getCoords(t.clientX, t.clientY));
    }}, {{ passive: false }});

    cv.addEventListener('touchmove', function(ev) {{
      lastTouchTs = Date.now();
      if (!isDrawing) return;
      if (ev.cancelable) ev.preventDefault();
      ev.stopPropagation();
      var t = (ev.changedTouches && ev.changedTouches[0]) || (ev.touches && ev.touches[0]);
      if (t) moveDraw(getCoords(t.clientX, t.clientY));
    }}, {{ passive: false }});

    cv.addEventListener('touchend', function(ev) {{
      lastTouchTs = Date.now();
      if (ev.cancelable) ev.preventDefault();
      endDraw();
    }}, {{ passive: false }});

    cv.addEventListener('touchcancel', function() {{
      lastTouchTs = Date.now();
      endDraw();
    }}, {{ passive: false }});

    cv.addEventListener('pointerdown', function(ev) {{
      if (ev.pointerType !== 'pen') return;
      if (ev.cancelable) ev.preventDefault();
      try {{ cv.setPointerCapture(ev.pointerId); }} catch (e) {{}}
      beginDraw(getCoords(ev.clientX, ev.clientY));
    }}, {{ passive: false }});

    cv.addEventListener('pointermove', function(ev) {{
      if (ev.pointerType !== 'pen' || !isDrawing) return;
      if (ev.cancelable) ev.preventDefault();
      moveDraw(getCoords(ev.clientX, ev.clientY));
    }}, {{ passive: false }});

    cv.addEventListener('pointerup', function(ev) {{
      if (ev.pointerType !== 'pen') return;
      endDraw();
    }});

    cv.addEventListener('mousedown', function(ev) {{
      if (Date.now() - lastTouchTs < 650 || ev.button !== 0) return;
      ev.preventDefault();
      beginDraw(getCoords(ev.clientX, ev.clientY));
    }});

    cv.addEventListener('mousemove', function(ev) {{
      if (!isDrawing || Date.now() - lastTouchTs < 650) return;
      ev.preventDefault();
      moveDraw(getCoords(ev.clientX, ev.clientY));
    }});

    window.addEventListener('mouseup', function() {{
      if (Date.now() - lastTouchTs < 650) return;
      endDraw();
    }});

    var card = cv.parentElement;
    while (card && card !== document.body && !card.classList.contains('live-sig-dock') && card.querySelectorAll('canvas').length <= 1) {{
      var btns = card.querySelectorAll('button');
      if (btns.length > 0) {{
        Array.prototype.forEach.call(btns, function(btn) {{
          var bt = (btn.textContent || '') + ' ' + (btn.getAttribute('title') || '');
          if (bt.indexOf('\u0645\u0633\u062d') !== -1 || bt.indexOf('\u0625\u0639\u0627\u062f\u0629') !== -1 || bt.toLowerCase().indexOf('clear') !== -1 || btns.length === 1) {{
            if (btn.dataset.khClearBound !== '1') {{
              var cleanBtn = btn.cloneNode(true);
              cleanBtn.dataset.khClearBound = '1';
              cleanBtn.removeAttribute('onclick');
              cleanBtn.addEventListener('click', function(e) {{
                e.preventDefault();
                e.stopPropagation();
                window.clearLivePad(padId);
              }});
              if (btn.parentNode) btn.parentNode.replaceChild(cleanBtn, btn);
            }}
          }}
        }});
        break;
      }}
      card = card.parentElement;
    }}
  }}

  window.__khafarBindAllTouchPads = function() {{
    var allPads = document.querySelectorAll('canvas[id^="pad_"], .live-sig-dock canvas');
    Array.prototype.forEach.call(allPads, function(c, idx) {{ setupSingleTouchPad(c, idx); }});
  }};

  
  function applyToxicologyDirectorBlock(docRoot) {{
    var sheet = (docRoot.getElementById ? docRoot.getElementById('a4Sheet') : null)
      || (docRoot.querySelector ? docRoot.querySelector('#a4Sheet') : null);
    if (!sheet) return;

    var bannerEl = sheet.querySelector('.doc-banner');
    var bannerTxt = bannerEl ? (bannerEl.textContent || '') : '';
    var sheetTxt = sheet.textContent || '';
    var isTox = (bannerTxt.indexOf('سموم') !== -1)
      || (sheetTxt.indexOf('تحليل سموم') !== -1)
      || (sheetTxt.indexOf('تحليل السموم') !== -1)
      || (sheetTxt.indexOf('مراقبة السموم') !== -1);
    if (!isTox) return;

    // التخطيط من Python: صف علوي (استلام + ضابط) + مستطيل جازان سفلي — لا تُكسَر البنية
    var toxTbl = sheet.querySelector('table.sig-tbl-tox[data-tox-layout="2plus1"], table.sig-tbl[data-tox-layout="2plus1"]');
    if (toxTbl) {{
      sheet.dataset.toxLayoutFixed = '2plus1';
      toxTbl.querySelectorAll('img.sig-slot-img, img#slot_duty, img#slot_officer, img#slot_citizen').forEach(function(img) {{
        var src = (img.getAttribute('src') || '').trim();
        if (!src || src.indexOf('data:') !== 0) return;
        var isDuty = ((img.id || '') === 'slot_duty');
        img.style.setProperty('display', 'block', 'important');
        img.style.setProperty('visibility', 'visible', 'important');
        img.style.setProperty('opacity', '1', 'important');
        img.style.setProperty('height', '44px', 'important');
        img.style.setProperty('max-height', '46px', 'important');
        img.style.setProperty('max-width', isDuty ? '220px' : '88%', 'important');
        img.style.setProperty('margin', '2px auto', 'important');
        img.style.setProperty('object-fit', 'contain', 'important');
        img.style.setProperty('background', '#ffffff', 'important');
        if (isDuty) img.style.setProperty('filter', 'contrast(1.15)', 'important');
      }});
      toxTbl.querySelectorAll('.tox-auth-seal').forEach(function(el) {{
        el.textContent = 'اعتماد إلكتروني — رئيس وحدة الحوادث فهد بن أحمد مجرشي';
      }});
      toxTbl.querySelectorAll('th, .sig-head').forEach(function(el) {{
        var t = (el.textContent || '').trim();
        if (t === 'وحدة الحوادث' || t === 'رئيس وحدة الحوادث' || t === 'مصادقة إدارة مرور منطقة جازان' || t === 'مدير إدارة مرور منطقة جازان') {{
          el.textContent = 'إدارة مرور منطقة جازان';
        }}
        if (t === 'ضابط الخفر' || t === 'ضابط الخفر المناوب' || t === 'مستلم الخفر المناوب') {{
          el.textContent = 'إجراء قسم مرور العارضة / ضابط الخفر';
        }}
      }});
      toxTbl.querySelectorAll('.tox-auth-name, td.tox-auth-row .sig-person').forEach(function(el) {{
        var t = (el.textContent || '').trim();
        if (!t || t.indexOf('فهد') !== -1 || t.indexOf('مجرشي') !== -1 || t.indexOf('آل هادي') !== -1 || t.indexOf('وحدة') !== -1) {{
          el.textContent = 'عقيد / محمد بن عبدالله آل هادي';
        }}
      }});
      if (docRoot === document) {{
        docRoot.querySelectorAll('div, span, label, strong, b').forEach(function(el) {{
          if (el.children.length === 0 && !sheet.contains(el)) {{
            var uiT = el.textContent || '';
            if (uiT.indexOf('مستلم الخفر المناوب') !== -1) {{
              el.textContent = uiT.replace(/مستلم الخفر المناوب/g, 'ضابط الخفر');
            }}
          }}
        }});
      }}
      return;
    }}

    // أرشيف قديم بثلاثة أعمدة: حوّله إلى استلام+ضابط أعلى، وجازان مستطيل سفلي
    if (sheet.dataset.toxLayoutFixed === '2plus1') return;
    var existingTbl = sheet.querySelector('table.sig-tbl');
    if (!existingTbl || !existingTbl.rows || existingTbl.rows.length < 2) return;
    var hRow = existingTbl.rows[0];
    var bRow = existingTbl.rows[1];
    if (!hRow || !bRow || hRow.cells.length < 3 || bRow.cells.length < 3) {{
      sheet.dataset.toxLayoutFixed = '2plus1';
      return;
    }}
    var ownerDoc = sheet.ownerDocument || document;
    var authCell = bRow.cells[2];
    var authClone = authCell.cloneNode(true);
    if (hRow.cells[1]) hRow.cells[1].textContent = 'إجراء قسم مرور العارضة / ضابط الخفر';
    hRow.deleteCell(2);
    bRow.deleteCell(2);
    if (hRow.cells[0]) hRow.cells[0].style.width = '50%';
    if (hRow.cells[1]) hRow.cells[1].style.width = '50%';
    if (bRow.cells[0]) bRow.cells[0].style.width = '50%';
    if (bRow.cells[1]) bRow.cells[1].style.width = '50%';
    var newRow = ownerDoc.createElement('tr');
    var newTd = ownerDoc.createElement('td');
    newTd.className = 'tox-auth-row';
    newTd.colSpan = 2;
    var head = ownerDoc.createElement('div');
    head.className = 'sig-head';
    head.textContent = 'إدارة مرور منطقة جازان';
    var body = ownerDoc.createElement('div');
    body.className = 'tox-auth-body';
    var nm = ownerDoc.createElement('div');
    nm.className = 'sig-person tox-auth-name';
    nm.textContent = 'عقيد / محمد بن عبدالله آل هادي';
    body.appendChild(nm);
    while (authClone.firstChild) body.appendChild(authClone.firstChild);
    var seal = body.querySelector('.tox-auth-seal, .sig-approved-badge');
    if (seal) {{
      seal.className = 'tox-auth-seal';
      seal.textContent = 'اعتماد إلكتروني — رئيس وحدة الحوادث فهد بن أحمد مجرشي';
    }} else {{
      var sealNew = ownerDoc.createElement('div');
      sealNew.className = 'tox-auth-seal';
      sealNew.textContent = 'اعتماد إلكتروني — رئيس وحدة الحوادث فهد بن أحمد مجرشي';
      body.appendChild(sealNew);
    }}
    newTd.appendChild(head);
    newTd.appendChild(body);
    newRow.appendChild(newTd);
    if (bRow.parentNode) bRow.parentNode.insertBefore(newRow, bRow.nextSibling);
    existingTbl.classList.add('sig-tbl-tox');
    existingTbl.setAttribute('data-tox-layout', '2plus1');
    sheet.dataset.toxLayoutFixed = '2plus1';
  }}

  // =========================================================
  // 3) موازنة الخطوط والمسافات وقفل صفحة 1/1 بدون قص سفلي
  // =========================================================
  function balanceSheetElement(sheet, targetH, isPrintMode, isIOSMode, skipCssZoom) {{
    if (!sheet) return;
    /* الشاشة: flex + فراغ قبل التواقيع فقط. الطباعة تبقى block الآمن لـ iOS عبر CSS. */
    if (!isPrintMode) {{
      sheet.style.setProperty('display', 'flex', 'important');
      sheet.style.setProperty('flex-direction', 'column', 'important');
      sheet.style.setProperty('justify-content', 'flex-start', 'important');
      var botRow = sheet.querySelector('.a4-row-bot') || sheet.querySelector('.sig-bottom-cell') || sheet.querySelector('.sig-footer');
      if (botRow) botRow.style.setProperty('margin-top', 'auto', 'important');
      var legalWrap = sheet.querySelector('.legal-wrap-cell') || sheet.querySelector('.legal-box');
      if (legalWrap) legalWrap.style.setProperty('margin-top', '12px', 'important');
    }}
    sheet.style.setProperty('box-sizing', 'border-box', 'important');
    sheet.style.setProperty('zoom', '1', 'important');

    if (isIOSMode && isPrintMode && !skipCssZoom) {{
      sheet.style.setProperty('width', '645px', 'important');
      sheet.style.setProperty('padding', '3mm 4.5mm', 'important');
    }}

    sheet.style.setProperty('height', 'auto', 'important');
    sheet.style.setProperty('min-height', targetH + 'px', 'important');
    sheet.style.setProperty('max-height', 'none', 'important');
    sheet.style.setProperty('overflow', 'visible', 'important');

    var hdr = sheet.querySelector('.hdr');
    var logo = sheet.querySelector('.hdr-logo') || sheet.querySelector('.hdr-center img');
    var hdrCenter = sheet.querySelector('.hdr-center');
    var banner = sheet.querySelector('.doc-banner');
    var dataTbl = sheet.querySelector('table.data-tbl');
    var legal = sheet.querySelector('.legal-box');
    var legalBody = sheet.querySelector('.legal-box-body') || (legal && legal.lastElementChild);
    var legalTitle = sheet.querySelector('.legal-box-title') || (legal && legal.firstElementChild);
    var tblCells = sheet.querySelectorAll('table.data-tbl td');
    var sigHeads = sheet.querySelectorAll('table.sig-tbl th, .sig-head');
    var sigCells = sheet.querySelectorAll('table.sig-tbl td, .sig-cell');
    var sigImgs = sheet.querySelectorAll('img.sig-slot-img');
    var attImgs = sheet.querySelectorAll('.report-attachments img, .attachments-box img, img.att-img');
    var attSec = sheet.querySelector('.attachment-section');
    var footerQr = sheet.querySelector('.footer-qr');

    var rowsCnt = sheet.querySelectorAll('table.data-tbl tr').length;
    var textLen = legalBody ? (legalBody.textContent || '').trim().length : 0;
    var hasAtts = attImgs && attImgs.length > 0;

    if (rowsCnt <= 6 && textLen <= 560 && sigCells.length <= 3) {{
      var baseFs = isIOSMode ? 12.5 : 13;
      tblCells.forEach(function(td) {{
        td.style.setProperty('font-size', baseFs + 'px', 'important');
        td.style.setProperty('padding', isIOSMode ? '6px 8px' : '9px 11px', 'important');
        td.style.setProperty('line-height', isIOSMode ? '1.45' : '1.55', 'important');
        td.style.setProperty('vertical-align', 'middle', 'important');
        td.querySelectorAll('*').forEach(function(ch) {{ try {{ ch.style.removeProperty('font-size'); }} catch (e0) {{}} }});
      }});
      if (legal) {{
        legal.style.setProperty('font-size', baseFs + 'px', 'important');
        legal.style.setProperty('padding', isIOSMode ? '12px 14px' : '14px 16px', 'important');
        legal.style.setProperty('margin', isIOSMode ? '5px 0 8px 0' : '4px 0 10px 0', 'important');
      }}
      if (legalTitle) legalTitle.style.setProperty('font-size', 'inherit', 'important');
      if (legalBody) {{
        legalBody.style.setProperty('font-size', 'inherit', 'important');
        legalBody.style.setProperty('line-height', isIOSMode ? '1.65' : '1.75', 'important');
      }}
      sigHeads.forEach(function(th) {{
        th.style.setProperty('height', 'auto', 'important');
        th.style.setProperty('min-height', '0', 'important');
        th.style.setProperty('max-height', '28px', 'important');
        th.style.setProperty('padding', '5px 8px', 'important');
        th.style.setProperty('line-height', '1.3', 'important');
      }});
      sigCells.forEach(function(td) {{
        var multi = !!(td.closest && (td.closest('table.sig-multi') || td.closest('table.sig-tbl-tox') || td.closest('table.hit-run-sig-tbl')));
        if (multi) {{
          td.style.setProperty('height', 'auto', 'important');
          td.style.setProperty('min-height', '78px', 'important');
        }} else {{
          td.style.setProperty('height', '84px', 'important');
          td.style.setProperty('min-height', '78px', 'important');
          td.style.setProperty('max-height', '88px', 'important');
        }}
        td.style.setProperty('padding', multi ? '4px 6px' : '4px 6px 50px 6px', 'important');
      }});
      sigImgs.forEach(function(im) {{
        im.style.setProperty('height', '44px', 'important');
        im.style.setProperty('max-height', '46px', 'important');
        im.style.setProperty('object-fit', 'contain', 'important');
      }});
    }} else if (rowsCnt <= 8 && textLen <= 750 && sigCells.length <= 4) {{
      var midFs = isIOSMode ? 11.5 : 12.5;
      tblCells.forEach(function(td) {{
        td.style.setProperty('font-size', midFs + 'px', 'important');
        td.style.setProperty('padding', isIOSMode ? '4px 6px' : '5px 8px', 'important');
        td.style.setProperty('vertical-align', 'middle', 'important');
        td.querySelectorAll('*').forEach(function(ch) {{ try {{ ch.style.removeProperty('font-size'); }} catch (e1) {{}} }});
      }});
      if (legal) {{
        legal.style.setProperty('font-size', midFs + 'px', 'important');
        legal.style.setProperty('padding', isIOSMode ? '8px 10px' : '12px 14px', 'important');
      }}
      if (legalTitle) legalTitle.style.setProperty('font-size', 'inherit', 'important');
      if (legalBody) {{
        legalBody.style.setProperty('font-size', 'inherit', 'important');
        legalBody.style.setProperty('line-height', isIOSMode ? '1.6' : '1.7', 'important');
      }}
    }}

    var fs = parseFloat((legal && legal.style.fontSize) || (legalBody && legalBody.style.fontSize) || '12.5') || 12.5;
    var lh = parseFloat((legalBody && legalBody.style.lineHeight) || '1.55') || 1.55;
    var tfs = fs;
    var maxSteps = isIOSMode ? 18 : 14;
    var step = 0;

    while (sheet.scrollHeight > targetH && step < maxSteps) {{
      fs = Math.max(8.8, fs - 0.35);
      lh = Math.max(1.18, lh - 0.05);
      tfs = Math.max(8.8, tfs - 0.25);

      if (hdr) {{
        hdr.style.setProperty('padding', '0 0 3px 0', 'important');
        hdr.style.setProperty('margin-bottom', '4px', 'important');
      }}
      if (logo) {{
        logo.style.setProperty('width', '54px', 'important');
        logo.style.setProperty('height', '54px', 'important');
        logo.style.setProperty('max-width', '54px', 'important');
        logo.style.setProperty('max-height', '54px', 'important');
      }}
      if (hdrCenter) {{
        hdrCenter.style.setProperty('width', '54px', 'important');
        hdrCenter.style.setProperty('height', '54px', 'important');
        hdrCenter.style.setProperty('min-height', '54px', 'important');
      }}
      if (banner) {{
        banner.style.setProperty('padding', '3px 8px', 'important');
        banner.style.setProperty('margin', '0 0 4px 0', 'important');
        banner.style.setProperty('font-size', '12px', 'important');
      }}
      if (dataTbl) dataTbl.style.setProperty('margin-bottom', '4px', 'important');
      if (legal) {{
        legal.style.setProperty('flex', '0 1 auto', 'important');
        legal.style.setProperty('padding', '4px 7px', 'important');
        legal.style.setProperty('margin', '2px 0 4px 0', 'important');
      }}
      /* جدول وإقرار بنفس الحجم — بلا تفاوت بصري */
      tfs = fs;
      if (legal) legal.style.setProperty('font-size', fs + 'px', 'important');
      if (legalTitle) {{
        legalTitle.style.setProperty('font-size', 'inherit', 'important');
        legalTitle.style.setProperty('margin-bottom', '2px', 'important');
      }}
      if (legalBody) {{
        legalBody.style.setProperty('font-size', 'inherit', 'important');
        legalBody.style.setProperty('line-height', String(lh), 'important');
      }}
      tblCells.forEach(function(td) {{
        td.style.setProperty('font-size', tfs + 'px', 'important');
        td.style.setProperty('padding', '2px 4px', 'important');
        td.style.setProperty('line-height', '1.25', 'important');
        td.style.setProperty('vertical-align', 'middle', 'important');
        td.querySelectorAll('*').forEach(function(ch) {{ try {{ ch.style.removeProperty('font-size'); }} catch (e2) {{}} }});
      }});
      if (attSec) {{
        attSec.style.setProperty('margin', '4px 0', 'important');
        attSec.style.setProperty('padding', '4px 6px', 'important');
        attSec.style.setProperty('flex', '0 0 auto', 'important');
      }}
      // لا تُصغَّر صور المرفقات هنا — المقاس الثابت inline-block (130×88 / 39×26mm) من CSS
      sigHeads.forEach(function(th) {{
        th.style.setProperty('height', 'auto', 'important');
        th.style.setProperty('min-height', '0', 'important');
        th.style.setProperty('max-height', '28px', 'important');
        th.style.setProperty('font-size', '11.5px', 'important');
        th.style.setProperty('padding', '5px 8px', 'important');
        th.style.setProperty('line-height', '1.3', 'important');
      }});
      sigCells.forEach(function(td) {{
        var multi = !!(td.closest && (td.closest('table.sig-multi') || td.closest('table.sig-tbl-tox') || td.closest('table.hit-run-sig-tbl')));
        if (multi) {{
          td.style.setProperty('height', 'auto', 'important');
          td.style.setProperty('min-height', '78px', 'important');
        }} else {{
          td.style.setProperty('height', '84px', 'important');
          td.style.setProperty('min-height', '78px', 'important');
          td.style.setProperty('max-height', '88px', 'important');
        }}
        td.style.setProperty('padding', multi ? '4px 6px' : '4px 6px 50px 6px', 'important');
        td.style.setProperty('line-height', '1.3', 'important');
      }});
      sigImgs.forEach(function(im) {{
        im.style.setProperty('height', '44px', 'important');
        im.style.setProperty('max-height', '46px', 'important');
        im.style.setProperty('object-fit', 'contain', 'important');
      }});
      if (footerQr) {{
        footerQr.style.setProperty('margin-top', '3px', 'important');
        footerQr.style.setProperty('padding', '3px 6px', 'important');
      }}
      step++;
    }}

    var naturalH = sheet.scrollHeight;
    if (isIOSMode && isPrintMode && !skipCssZoom) {{
      sheet.style.setProperty('width', '100%', 'important');
    }}

    if (skipCssZoom) {{
      return;
    }}

    if (isPrintMode && naturalH > targetH) {{
      var z = Math.max(0.72, Math.floor((targetH / naturalH) * 1000) / 1000);
      sheet.style.setProperty('min-height', '0', 'important');
      sheet.style.setProperty('zoom', String(z), 'important');
      sheet.style.setProperty('margin', '0 auto', 'important');
    }} else if (isPrintMode) {{
      sheet.style.setProperty('height', targetH + 'px', 'important');
    }}
  }}

  function balanceSheetTypography(docRoot, targetH, isPrintMode, isIOSMode) {{
    ensureAllSignaturesBlue(docRoot);
    applyToxicologyDirectorBlock(docRoot);
    var sheet = (docRoot.getElementById ? docRoot.getElementById('a4Sheet') : null)
      || (docRoot.querySelector ? docRoot.querySelector('#a4Sheet') : null);
    balanceSheetElement(sheet, targetH, isPrintMode, isIOSMode, false);
  }}

  applyToxicologyDirectorBlock(document);
  window.__khafarBindAllTouchPads();
  window.syncAllLivePads();
  if (typeof MutationObserver !== 'undefined') {{
    var _pmo = new MutationObserver(function() {{
      if (document.querySelector('canvas[id^="pad_"]:not([data-kh-touch-bound="1"]), .live-sig-dock canvas:not([data-kh-touch-bound="1"])')) window.__khafarBindAllTouchPads();
    }});
    try {{ _pmo.observe(document.body, {{ childList: true, subtree: true }}); }} catch (e) {{}}
  }}
  balanceSheetTypography(document, 1045, false, false);

  // =========================================================
  // 4) شريط التكبير — يُدار عبر khafar_preview_studio (انظر studio_js أدناه)
  // =========================================================
  (function() {{
    window.__syncKhafarFrameHeight = function() {{
      /* ارتفاع إطار Streamlit ثابت من بايثون (height=920) — لا إعادة ضبط */
      return;
    }};
  }})();

  // =========================================================
  // 5) محرك توليد ومشاركة ملف PDF الحقيقي للآيفون (يعمل في وضع التطبيق المثبت Standalone)
  // =========================================================
  function loadExternalScript(url) {{
    return new Promise(function(resolve) {{
      var s = document.createElement('script');
      s.src = url;
      s.onload = function() {{ resolve(true); }};
      s.onerror = function() {{ resolve(false); }};
      document.head.appendChild(s);
    }});
  }}

  function ensurePdfLibraries() {{
    var tasks = [];
    if (!(window.jspdf && window.jspdf.jsPDF) && !window.jsPDF) {{
      tasks.push(loadExternalScript('https://cdn.jsdelivr.net/npm/jspdf@2.5.1/dist/jspdf.umd.min.js'));
    }}
    if (!(window.modernScreenshot && window.modernScreenshot.domToJpeg) && !window.html2canvas) {{
      tasks.push(loadExternalScript('https://cdn.jsdelivr.net/npm/modern-screenshot@4.6.0/dist/index.js'));
      tasks.push(loadExternalScript('https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js'));
    }}
    return Promise.all(tasks);
  }}

  function getShareCapableWindow() {{
    var wins = [];
    try {{
      if (window.top && window.top.navigator && typeof window.top.navigator.share === 'function') wins.push(window.top);
    }} catch (e) {{}}
    try {{
      if (window.parent && window.parent !== window.top && window.parent.navigator && typeof window.parent.navigator.share === 'function') wins.push(window.parent);
    }} catch (e) {{}}
    if (window.navigator && typeof window.navigator.share === 'function') wins.push(window);

    for (var i = 0; i < wins.length; i++) {{
      var w = wins[i];
      try {{
        var b = new w.Blob(['%PDF-1.4'], {{ type: 'application/pdf' }});
        var f = new w.File([b], 'test.pdf', {{ type: 'application/pdf' }});
        if (!w.navigator.canShare || w.navigator.canShare({{ files: [f] }})) {{
          return w;
        }}
      }} catch (e) {{}}
    }}
    return wins[0] || null;
  }}

  function extractCleanPdfFileName() {{
    var numMatch = (document.getElementById('a4Sheet') ? document.getElementById('a4Sheet').textContent : '').match(/\b(4\\d{{7,11}}|KHF-[A-Z0-9]+|\\d{{6,10}})\b/);
    var suffix = numMatch ? numMatch[1] : String(Date.now()).slice(-6);
    return 'Maroor_AlArdah_' + suffix + '.pdf';
  }}

  function buildOfficialPdfArrayBuffer() {{
    applyToxicologyDirectorBlock(document);
    window.syncAllLivePads();

    return ensurePdfLibraries().then(function() {{
      var origSheet = document.getElementById('a4Sheet');
      var stage = document.createElement('div');
      stage.style.cssText = 'position:fixed;top:0;right:0;width:794px;background:#ffffff;z-index:-9999;opacity:1;pointer-events:none;margin:0;padding:0;direction:rtl;';

      var clone = origSheet.cloneNode(true);
      clone.id = 'a4SheetPdfCapture';
      clone.style.cssText += ';width:794px !important;min-width:794px !important;max-width:794px !important;zoom:1 !important;transform:none !important;margin:0 !important;background:#ffffff !important;direction:rtl !important;font-family:Cairo,-apple-system,Tahoma,Arial,sans-serif !important;';

      origSheet.querySelectorAll('img[id^="slot_"]').forEach(function(liveSlot) {{
        var cSlot = clone.querySelector('#' + liveSlot.id);
        if (liveSlot && cSlot && liveSlot.getAttribute('src')) {{
          cSlot.setAttribute('src', liveSlot.getAttribute('src'));
          cSlot.setAttribute('style', liveSlot.getAttribute('style') || 'display:block !important; max-height:48px !important;');
        }}
      }});

      // حذف أي عنصر صورة فارغ أو مخفي حتى لا يتأخر محرك الرسم في iOS WebKit
      clone.querySelectorAll('img').forEach(function(im) {{
        var s = (im.getAttribute('src') || '').trim();
        var disp = (im.style && im.style.display) || '';
        if (!s || s.length < 12 || disp === 'none') {{
          im.remove();
        }}
      }});

      stage.appendChild(clone);
      document.body.appendChild(stage);
      ensureAllSignaturesBlue(clone);
      balanceSheetElement(clone, 1085, true, false, true);

      return new Promise(function(resolve) {{ setTimeout(resolve, 70); }}).then(function() {{
        var capturePromise;
        if (window.modernScreenshot && window.modernScreenshot.domToJpeg) {{
          capturePromise = window.modernScreenshot.domToJpeg(clone, {{ scale: 0.5, quality: 0.5, backgroundColor: '#ffffff' }})
            .catch(function() {{ return null; }})
            .then(function() {{
              return window.modernScreenshot.domToJpeg(clone, {{ scale: 2.2, quality: 0.92, backgroundColor: '#ffffff' }});
            }});
        }} else {{
          capturePromise = Promise.reject(new Error('modernScreenshot unavailable'));
        }}

        return capturePromise.catch(function() {{
          if (!window.html2canvas) throw new Error('PDF capture library unavailable');
          var lb = clone.querySelector('.legal-box-body');
          if (lb) {{
            lb.style.setProperty('text-align', 'right', 'important');
            lb.style.setProperty('letter-spacing', '0px', 'important');
          }}
          return window.html2canvas(clone, {{
            scale: 2,
            useCORS: true,
            backgroundColor: '#ffffff',
            logging: false
          }}).then(function(cv) {{
            return cv.toDataURL('image/jpeg', 0.92);
          }});
        }}).then(function(imgDataUrl) {{
          var cW = clone.offsetWidth || 794;
          var cH = Math.max(clone.offsetHeight || 0, clone.scrollHeight || 0, 1085);
          stage.remove();

          var JsPdfCtor = (window.jspdf && window.jspdf.jsPDF) || window.jsPDF;
          var pdf = new JsPdfCtor({{ orientation: 'portrait', unit: 'mm', format: 'a4', compress: true }});
          var pageW = 210, pageH = 297, margin = 4.5;
          var maxW = pageW - margin * 2;
          var maxH = pageH - margin * 2;
          var ratio = cW / cH;
          var drawW = maxW;
          var drawH = drawW / ratio;
          if (drawH > maxH) {{
            drawH = maxH;
            drawW = drawH * ratio;
          }}
          var x = (pageW - drawW) / 2;
          var y = margin;
          pdf.addImage(imgDataUrl, 'JPEG', x, y, drawW, drawH, undefined, 'FAST');
          return pdf.output('arraybuffer');
        }}).catch(function(err) {{
          try {{ stage.remove(); }} catch (e) {{}}
          throw err;
        }});
      }});
    }});
  }}

  // استدعاء متزامن فوري (0ms) لقائمة مشاركة الآيفون بدون أي تأخير
  function triggerIosNativeShareSync(ab, fileName) {{
    var shareWin = getShareCapableWindow();
    if (!shareWin) return Promise.reject(new Error('WebShareUnavailable'));
    var blob = new shareWin.Blob([ab], {{ type: 'application/pdf' }});
    var file = new shareWin.File([blob], fileName, {{ type: 'application/pdf', lastModified: Date.now() }});
    return shareWin.navigator.share({{ files: [file] }});
  }}

  // طباعة مباشرة عبر بوابة الصفحة الأب — لا تعتمد على iframe.print في iOS
  function triggerIosTopWindowPrint() {{
    try {{
      applyToxicologyDirectorBlock(document);
      window.syncAllLivePads();
      if (typeof window.khafarPortalPrint === 'function') {{
        window.khafarPortalPrint();
        return;
      }}
      if (typeof window.khafarSyncPrintPortal === 'function') {{
        window.khafarSyncPrintPortal();
        try {{
          var pw = (window.parent && window.parent !== window) ? window.parent : window.top;
          try {{ pw.focus(); }} catch (eF) {{}}
          pw.print();
          return;
        }} catch (eP) {{}}
      }}
    }} catch (e) {{}}
    try {{ window.print(); }} catch (e2) {{}}
  }}

  function showIosShareReadyTray(anchorBtn) {{
    var tray = document.getElementById('khafarIosShareTray');
    if (!tray) {{
      tray = document.createElement('div');
      tray.id = 'khafarIosShareTray';
      tray.className = 'no-print';

      var safariHref = '';
      try {{
        var topUrl = (window.top && window.top.location && window.top.location.href) ? window.top.location.href : window.location.href;
        if (topUrl.indexOf('https://') === 0) {{
          safariHref = 'x-safari-' + topUrl;
        }}
      }} catch (e) {{}}

      tray.innerHTML = ''
        + '<button type="button" class="ios-ready-main-btn" id="khafarIosShareNowBtn"> اضغط هنا لإرسال ومشاركة ملف الـ PDF الجاهز (واتساب / حفظ)</button>'
        + '<div class="ios-ready-sub-row">'
        + '<button type="button" class="ios-ready-sec-btn" id="khafarIosDirectPrintBtn"> طباعة مباشرة (AirPrint)</button>'
        + (safariHref ? '<a class="ios-ready-sec-btn" href="' + safariHref + '" target="_top"> فتح في Safari</a>' : '')
        + '</div>';

      anchorBtn.parentNode.insertBefore(tray, anchorBtn.nextSibling);

      document.getElementById('khafarIosShareNowBtn').addEventListener('click', function(e) {{
        e.preventDefault();
        e.stopPropagation();
        if (!window.__cachedIosPdfAb) return;
        triggerIosNativeShareSync(window.__cachedIosPdfAb, window.__cachedIosPdfName).catch(function(err) {{
          if (err && err.name === 'AbortError') return;
          triggerIosTopWindowPrint();
        }});
      }});

      document.getElementById('khafarIosDirectPrintBtn').addEventListener('click', function(e) {{
        e.preventDefault();
        e.stopPropagation();
        triggerIosTopWindowPrint();
      }});
    }}
    tray.style.display = 'flex';
    if (typeof window.__syncKhafarFrameHeight === 'function') {{
      setTimeout(window.__syncKhafarFrameHeight, 50);
    }}
  }}

  // =========================================================
  // 6) زر الطباعة والمشاركة الرئيسي (الأندرويد والكمبيوتر كما هما والآيفون عبر ملف PDF الحقيقي)
  // =========================================================
  var oldBtn = document.querySelector('#printOfficialBtn') || document.querySelector('.print-btn');
  if (oldBtn) {{
    var newBtn = oldBtn.cloneNode(true);
    oldBtn.parentNode.replaceChild(newBtn, oldBtn);
    var origBtnHtml = newBtn.innerHTML;

    newBtn.addEventListener('click', function(ev) {{
      ev.preventDefault();
      ev.stopPropagation();

      applyToxicologyDirectorBlock(document);
      window.syncAllLivePads();

      var isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

      // على الآيفون (سواء تطبيق مثبت على الشاشة الرئيسية أو متصفح): مشاركة ملف PDF حقيقي بصفحة 1/1
      if (isIOS) {{
        // إذا كان الملف مجهزا مسبقا ولم يتغير التوقيع افتح قائمة مشاركة الآيفون فورا في 0ms!
        if (window.__cachedIosPdfAb) {{
          triggerIosNativeShareSync(window.__cachedIosPdfAb, window.__cachedIosPdfName).catch(function(err) {{
            if (err && err.name === 'AbortError') return;
            showIosShareReadyTray(newBtn);
          }});
          return;
        }}

        newBtn.disabled = true;
        newBtn.innerHTML = ' جاري تجهيز ملف PDF الرسمي (صفحة 1/1)...';

        var pdfName = extractCleanPdfFileName();
        buildOfficialPdfArrayBuffer().then(function(ab) {{
          window.__cachedIosPdfAb = ab;
          window.__cachedIosPdfName = pdfName;
          newBtn.disabled = false;
          newBtn.innerHTML = origBtnHtml;

          // محاولة فتح قائمة مشاركة الآيفون تلقائيا فور الجاهزية
          triggerIosNativeShareSync(ab, pdfName).catch(function(err) {{
            if (err && err.name === 'AbortError') return;
            // في حال انتهت مهلة النقرة في iOS أظهر زر الإرسال الفوري الجاهز أمام الفرد
            showIosShareReadyTray(newBtn);
          }});
        }}).catch(function() {{
          newBtn.disabled = false;
          newBtn.innerHTML = origBtnHtml;
          triggerIosTopWindowPrint();
        }});
        return;
      }}

      // مسار موحّد آمن: بوابة الصفحة الأب أولاً (تمنع PDF فارغ على WebKit)
      try {{
        if (typeof window.khafarPortalPrint === 'function') {{
          window.khafarPortalPrint();
          return;
        }}
      }} catch (ePortal) {{}}

      // احتياط سطح المكتب: إطار طباعة مخفي
      var targetH = 1042;
      var sheetClone = document.getElementById('a4Sheet').cloneNode(true);
      sheetClone.style.zoom = '1';
      sheetClone.style.transform = 'none';
      sheetClone.style.width = '100%';

      document.querySelectorAll('#a4Sheet img[id^="slot_"]').forEach(function(liveSlot) {{
        var cloneSlot = sheetClone.querySelector('#' + liveSlot.id);
        if (liveSlot && cloneSlot && liveSlot.getAttribute('src')) {{
          cloneSlot.setAttribute('src', liveSlot.getAttribute('src'));
          cloneSlot.setAttribute('style', liveSlot.getAttribute('style') || 'display:block !important; max-height:48px !important;');
        }}
      }});

      var stylesHtml = '';
      document.querySelectorAll('style, link[rel="stylesheet"]').forEach(function(node) {{
        stylesHtml += node.outerHTML;
      }});

      var printDocHtml = '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8">'
        + '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        + '<title>وثيقة رسمية - قسم مرور العارضة</title>'
        + stylesHtml
        + '</head><body>'
        + sheetClone.outerHTML
        + '<' + '/body><' + '/html>';

      var ifr = document.getElementById('khafarHiddenPrintFrame');
      if (ifr) ifr.remove();
      ifr = document.createElement('iframe');
      ifr.id = 'khafarHiddenPrintFrame';
      ifr.style.cssText = 'position:fixed;right:0;bottom:0;width:748px;height:1123px;opacity:0;pointer-events:none;border:0;z-index:-9999;';
      document.body.appendChild(ifr);
      var idoc = ifr.contentWindow.document;
      idoc.open();
      idoc.write(printDocHtml);
      idoc.close();
      setTimeout(function() {{
        try {{ balanceSheetTypography(idoc, targetH, true, false); }} catch (e) {{}}
        ifr.contentWindow.focus();
        ifr.contentWindow.print();
      }}, 420);
    }});
  }}
}})();
</script>
{_kps.studio_js(bar_id="zoomBar")}
</body>
</html>
"""
    doc = doc.replace("__SETTLEMENT_ELASTIC_CSS__", settlement_elastic_css or "")
    return doc

# --- BEGIN_KHAFAR_UNIT_SIG_BOOST ---
_KH_UNIT_SIG_PREVIEW_TAG = '<script id="kh-unit-head-sig-v2">(function(){  function khafarSafeScaleUnitSig() {\n    try {\n      function normAr(s) {\n        return String(s || \'\')\n          .replace(/[\\u064B-\\u065F\\u0670\\u0640]/g, \'\')\n          .replace(/\\u0629/g, \'\\u0647\')\n          .replace(/[\\u0622\\u0623\\u0625]/g, \'\\u0627\')\n          .replace(/\\s+/g, \' \')\n          .trim();\n      }\n      var KW_UNIT1 = \'\\u0648\\u062d\\u062f\\u0647 \\u0627\\u0644\\u062d\\u0648\\u0627\\u062f\\u062b\';\n      var KW_UNIT2 = \'\\u0645\\u062f\\u064a\\u0631 \\u0627\\u0644\\u062d\\u0648\\u0627\\u062f\\u062b\';\n      var KW_UNIT3 = \'\\u0631\\u0626\\u064a\\u0633 \\u0648\\u062d\\u062f\\u0647 \\u0627\\u0644\\u062d\\u0648\\u0627\\u062f\\u062b\';\n      var KW_BADGE1 = \'\\u0645\\u0635\\u0627\\u062f\\u0642\';\n      var KW_BADGE2 = \'\\u0645\\u0639\\u062a\\u0645\\u062f\';\n      var KW_DUTY = \'\\u0645\\u0633\\u062a\\u0644\\u0645 \\u0627\\u0644\\u062e\\u0641\\u0631\';\n      var KW_PARTY = \'\\u062a\\u0648\\u0642\\u064a\\u0639 \\u0627\\u0644\\u0637\\u0631\\u0641\';\n      var KW_BAIL = \'\\u062a\\u0648\\u0642\\u064a\\u0639 \\u0627\\u0644\\u0643\\u0641\\u064a\\u0644\';\n      var KW_RECV = \'\\u062a\\u0648\\u0642\\u064a\\u0639 \\u0627\\u0644\\u0645\\u0633\\u062a\\u0644\\u0645\';\n\n      function isTooBroad(el) {\n        if (!el || el === document.body || el === document.documentElement) return true;\n        var id = String(el.id || \'\').toLowerCase();\n        if (id === \'a4sheet\' || id === \'a4pageframe\' || id === \'a4previewviewport\') return true;\n        var t = normAr(el.textContent);\n        if (t.indexOf(KW_DUTY) !== -1 || t.indexOf(KW_PARTY) !== -1 || t.indexOf(KW_BAIL) !== -1 || t.indexOf(KW_RECV) !== -1) {\n          return true;\n        }\n        return false;\n      }\n\n      function findVisibleSig(container) {\n        if (!container || !container.querySelectorAll) return null;\n        var els = container.querySelectorAll(\'svg, img\');\n        for (var i = 0; i < els.length; i++) {\n          var el = els[i];\n          var cs = window.getComputedStyle(el);\n          if (cs.display === \'none\' || cs.visibility === \'hidden\' || parseFloat(cs.opacity) === 0) continue;\n          if (el.tagName.toLowerCase() === \'img\') {\n            var s = String(el.getAttribute(\'src\') || el.src || \'\').trim();\n            if (!s || s === \'None\' || s === \'null\' || s === \'undefined\' || s.length < 24) continue;\n          }\n          var r = el.getBoundingClientRect();\n          if (r.width >= 6 && r.height >= 6) return el;\n        }\n        var bgEls = container.querySelectorAll(\'div, span\');\n        for (var j = 0; j < bgEls.length; j++) {\n          var bel = bgEls[j];\n          var bcs = window.getComputedStyle(bel);\n          if (bcs.backgroundImage && bcs.backgroundImage.indexOf(\'url(\') !== -1) {\n            var br = bel.getBoundingClientRect();\n            if (br.width >= 6 && br.height >= 6) return bel;\n          }\n        }\n        return null;\n      }\n\n      var allNodes = document.querySelectorAll(\'div, span, td, th, strong, b, p\');\n      var boxes = [];\n      for (var i = 0; i < allNodes.length; i++) {\n        var nd = allNodes[i];\n        if (nd.children && nd.children.length > 2) continue;\n        var txt = normAr(nd.textContent);\n        if (!txt || txt.length > 140) continue;\n        if (\n          txt.indexOf(KW_UNIT1) !== -1 ||\n          txt.indexOf(KW_UNIT2) !== -1 ||\n          txt.indexOf(KW_UNIT3) !== -1 ||\n          (txt.indexOf(KW_BADGE1) !== -1 && txt.indexOf(KW_BADGE2) !== -1)\n        ) {\n          var cur = nd.parentElement;\n          while (cur && !isTooBroad(cur)) {\n            if (findVisibleSig(cur)) {\n              if (boxes.indexOf(cur) === -1) boxes.push(cur);\n              break;\n            }\n            cur = cur.parentElement;\n          }\n        }\n      }\n\n      boxes.forEach(function(box) {\n        var sigEl = findVisibleSig(box);\n        if (!sigEl) return;\n\n        if (!sigEl.hasAttribute(\'data-kh-orig-tf\')) {\n          var initTf = window.getComputedStyle(sigEl).transform;\n          sigEl.setAttribute(\'data-kh-orig-tf\', (initTf && initTf !== \'none\') ? initTf : \'\');\n        }\n        var prevScale = parseFloat(sigEl.getAttribute(\'data-kh-scale\') || \'1\') || 1;\n        var sigRect = sigEl.getBoundingClientRect();\n        var boxRect = box.getBoundingClientRect();\n        var baseH = sigRect.height / prevScale;\n        var baseW = sigRect.width / prevScale;\n        if (baseH < 4 || baseW < 4) return;\n\n        // ???? ???? ?????? ???? ??? ????? ??????? ???? ?? ????? ?? ????\n        var topLimitY = boxRect.top + Math.min(44, boxRect.height * 0.30);\n        var textEls = box.querySelectorAll(\'div, span, p, strong, b, td, th\');\n        for (var k = 0; k < textEls.length; k++) {\n          var te = textEls[k];\n          if (te === sigEl || te.contains(sigEl) || sigEl.contains(te)) continue;\n          if (te.children && te.children.length > 2) continue;\n          var tt = normAr(te.textContent);\n          if (!tt) continue;\n          if (tt.indexOf(KW_BADGE1) !== -1 || tt.indexOf(\'\\u0627\\u0644\\u062a\\u0648\\u0642\\u064a\\u0639\') !== -1) continue;\n          var tr = te.getBoundingClientRect();\n          if (tr.height > 4 && tr.bottom <= sigRect.bottom - 6 && tr.bottom > topLimitY) {\n            topLimitY = tr.bottom;\n          }\n        }\n\n        // ?????? ??? ??? ???? ???? (????? ?????? ?????) ????? ?????? ???? ???????\n        var hasSeparateBadge = false;\n        for (var m = 0; m < textEls.length; m++) {\n          var be = textEls[m];\n          if (sigEl.contains(be)) continue;\n          var bt = normAr(be.textContent);\n          if (bt.indexOf(KW_BADGE1) !== -1 || bt.indexOf(KW_BADGE2) !== -1) {\n            hasSeparateBadge = true;\n            break;\n          }\n        }\n\n        var availH = Math.max(baseH * 1.35, sigRect.bottom - (topLimitY + 4));\n        var maxScaleH = availH / baseH;\n        var maxScaleW = (boxRect.width * 0.82) / baseW;\n        var desiredScale = hasSeparateBadge ? 1.85 : 1.55;\n        var finalScale = Math.min(desiredScale, maxScaleH, maxScaleW);\n        if (finalScale < 1.30) finalScale = 1.30;\n\n        var origTf = sigEl.getAttribute(\'data-kh-orig-tf\') || \'\';\n        var composedTf = (origTf ? origTf + \' \' : \'\') + \'scale(\' + finalScale.toFixed(2) + \')\';\n\n        sigEl.setAttribute(\'data-kh-scale\', finalScale.toFixed(2));\n        sigEl.style.setProperty(\'transform-origin\', \'center bottom\', \'important\');\n        sigEl.style.setProperty(\'transform\', composedTf, \'important\');\n\n        var p = sigEl.parentElement;\n        while (p && p !== box) {\n          p.style.setProperty(\'overflow\', \'visible\', \'important\');\n          p = p.parentElement;\n        }\n        box.style.setProperty(\'overflow\', \'visible\', \'important\');\n      });\n    } catch (e) {}\n  }\nfunction _r(){khafarSafeScaleUnitSig();}document.addEventListener(\'DOMContentLoaded\',_r);window.addEventListener(\'load\',_r);setTimeout(_r,180);setTimeout(_r,650);})();</script>'

_KH_MANAGER_SIG_FIT_TAG = """<style id="kh-manager-sig-fit">
#a4Sheet img#slot_duty,
#a4Sheet img#slot_duty.sig-slot-img,
img#slot_duty.sig-slot-img,
#a4Sheet img#slot_officer,
#a4Sheet img#slot_officer.sig-slot-img,
img#slot_officer.sig-slot-img {
  max-width: 145px !important;
  width: auto !important;
  height: 44px !important;
  max-height: 46px !important;
  object-fit: contain !important;
  object-position: center center !important;
  display: block !important;
  margin: 1px auto !important;
  transform: none !important;
}
#a4Sheet img#slot_citizen,
#a4Sheet img#slot_p1,
#a4Sheet img#slot_p2,
#a4Sheet img#slot_p3,
#a4Sheet img#slot_p4,
#a4Sheet img#slot_p5,
#a4Sheet img#slot_guarantor,
#a4Sheet img#slot_bailed,
img#slot_citizen.sig-slot-img,
img#slot_p1.sig-slot-img,
img#slot_p2.sig-slot-img,
img#slot_p3.sig-slot-img,
img#slot_p4.sig-slot-img,
img#slot_p5.sig-slot-img {
  max-width: 92% !important;
  width: auto !important;
  height: 44px !important;
  max-height: 46px !important;
  object-fit: contain !important;
  object-position: center center !important;
  display: block !important;
  margin: 1px auto !important;
}
.a4-tier-dense img#slot_duty,
.a4-dense-print img#slot_duty,
table.sig-tbl-tox img#slot_duty,
.a4-tier-dense img#slot_officer,
.a4-dense-print img#slot_officer,
table.sig-tbl-tox img#slot_officer {
  max-height: 44px !important;
  max-width: 145px !important;
}
.a4-tier-dense img#slot_citizen,
.a4-tier-dense img#slot_p1,
.a4-tier-dense img#slot_p2,
.a4-tier-dense img#slot_p3,
.a4-tier-dense img#slot_p4,
.a4-tier-dense img#slot_p5,
.a4-dense-print img#slot_citizen,
.a4-dense-print img#slot_p1,
.a4-dense-print img#slot_p2,
.a4-dense-print img#slot_p3,
.a4-dense-print img#slot_p4,
.a4-dense-print img#slot_p5 {
  height: 44px !important;
  max-height: 46px !important;
  max-width: 92% !important;
}
#a4Sheet .sig-cell:has(img#slot_duty[src^="data:image"]) .sig-approved-badge,
#a4Sheet td:has(img#slot_duty[src^="data:image"]) .sig-approved-badge {
  display: none !important;
}
@media print {
  #a4Sheet img#slot_duty,
  #a4Sheet img#slot_duty.sig-slot-img,
  #a4Sheet img#slot_officer,
  #a4Sheet img#slot_officer.sig-slot-img {
    max-width: 145px !important;
    max-height: 46px !important;
    height: 44px !important;
    object-fit: contain !important;
    transform: none !important;
  }
  .a4-tier-dense img#slot_duty,
  .a4-dense-print img#slot_duty,
  table.sig-tbl-tox img#slot_duty,
  .a4-tier-dense img#slot_officer,
  .a4-dense-print img#slot_officer,
  table.sig-tbl-tox img#slot_officer {
    max-height: 44px !important;
    max-width: 145px !important;
  }
  #a4Sheet img#slot_citizen,
  #a4Sheet img#slot_p1,
  #a4Sheet img#slot_p2,
  #a4Sheet img#slot_p3,
  #a4Sheet img#slot_p4,
  #a4Sheet img#slot_p5 {
    max-height: 46px !important;
    height: 44px !important;
    max-width: 92% !important;
    object-fit: contain !important;
  }
}
</style>
<script id="kh-manager-sig-fit-js">(function(){
  function fitManagerSig(){
    try {
      var partyImgs = document.querySelectorAll('img#slot_citizen, img#slot_p1, img#slot_p2, img#slot_p3, img#slot_p4, img#slot_p5, img#slot_guarantor, img#slot_bailed');
      partyImgs.forEach(function(pimg){
        var psrc = String(pimg.getAttribute('src') || pimg.src || '');
        if (psrc.indexOf('data:image') !== 0) return;
        pimg.style.setProperty('max-width', '92%', 'important');
        pimg.style.setProperty('max-height', '46px', 'important');
        pimg.style.setProperty('height', '44px', 'important');
        pimg.style.setProperty('object-fit', 'contain', 'important');
        pimg.style.setProperty('margin', '1px auto', 'important');
      });
      var officer = document.querySelector('img#slot_officer');
      if (officer) {
        var osrc = String(officer.getAttribute('src') || officer.src || '');
        if (osrc.indexOf('data:image') === 0) {
          officer.style.setProperty('transform', 'none', 'important');
          officer.style.setProperty('max-width', '145px', 'important');
          officer.style.setProperty('max-height', '46px', 'important');
          officer.style.setProperty('height', '44px', 'important');
          officer.style.setProperty('object-fit', 'contain', 'important');
          officer.style.setProperty('margin', '1px auto', 'important');
        }
      }
      var img = document.querySelector('img#slot_duty');
      if (!img) return;
      var src = String(img.getAttribute('src') || img.src || '');
      if (src.indexOf('data:image') !== 0) return;
      img.style.setProperty('transform', 'none', 'important');
      img.style.setProperty('max-width', '145px', 'important');
      img.style.setProperty('max-height', '46px', 'important');
      img.style.setProperty('height', '44px', 'important');
      img.style.setProperty('object-fit', 'contain', 'important');
      img.style.setProperty('margin-left', 'auto', 'important');
      img.style.setProperty('margin-right', 'auto', 'important');
      var cell = img.closest('td, .sig-cell, .tox-auth-body') || img.parentElement;
      if (!cell) return;
      cell.querySelectorAll('.sig-approved-badge').forEach(function(el){
        el.style.setProperty('display', 'none', 'important');
      });
    } catch (e) {}
  }
  fitManagerSig();
  document.addEventListener('DOMContentLoaded', fitManagerSig);
  window.addEventListener('load', fitManagerSig);
  setTimeout(fitManagerSig, 180);
  setTimeout(fitManagerSig, 700);
})();</script>"""


def _khafar_inject_unit_sig_boost(_html_val):
    if not isinstance(_html_val, str) or not _html_val:
        return _html_val
    import re as _re
    _html_val = _re.sub(r'<script\b[^>]*id=["\x27]kh-unit-head-sig-(?:boost|v2)["\x27][^>]*>[\s\S]*?</script\s*>', '', _html_val, flags=_re.IGNORECASE)
    _html_val = _re.sub(r'<style\b[^>]*id=["\x27]kh-manager-sig-fit["\x27][^>]*>[\s\S]*?</style\s*>', '', _html_val, flags=_re.IGNORECASE)
    _html_val = _re.sub(r'<script\b[^>]*id=["\x27]kh-manager-sig-fit-js["\x27][^>]*>[\s\S]*?</script\s*>', '', _html_val, flags=_re.IGNORECASE)
    _html_val = _re.sub(
        r'<div\b[^>]*class=["\'][^"\']*sig-approved-badge[^"\']*["\'][^>]*>[\s\S]*?</div>',
        '',
        _html_val,
        flags=_re.IGNORECASE,
    )
    _html_val = _re.sub(
        r'<div\b[^>]*>\s*مُصادق ومُعتمد نظاماً\s*</div>',
        '',
        _html_val,
        flags=_re.IGNORECASE,
    )
    if _re.search(r'</body\s*>', _html_val, flags=_re.IGNORECASE):
        return _re.sub(r'</body\s*>', lambda _: _KH_MANAGER_SIG_FIT_TAG + '\n</body>', _html_val, count=1, flags=_re.IGNORECASE)
    return _html_val + _KH_MANAGER_SIG_FIT_TAG
_orig_kh_build_official_a4_html = build_official_a4_html
def build_official_a4_html(*args, **kwargs):
    _ensure_preview_studio()
    return _khafar_inject_unit_sig_boost(_orig_kh_build_official_a4_html(*args, **kwargs))
_orig_kh_embed_signatures_in_html = embed_signatures_in_html
def embed_signatures_in_html(*args, **kwargs):
    return _khafar_inject_unit_sig_boost(_orig_kh_embed_signatures_in_html(*args, **kwargs))
# --- END_KHAFAR_UNIT_SIG_BOOST ---

import khafar_med_age; khafar_med_age.bind_functions(globals())
import khafar_bail; khafar_bail.bind_functions(globals())


# =====================================================================
# 6. إدارة حالة الجلسة والتنقل
# =====================================================================
init_db()
try:
    _boot_cloud_vault()
except Exception:
    _ARCHIVE_LOG.warning("archive boot vault call failed", exc_info=True)
try:
    _run_kh_vault_full_resync_v2()
except Exception:
    _ARCHIVE_LOG.warning("archive boot full resync call failed", exc_info=True)
try:
    if int(count_records_db() or 0) <= 0:
        _empty_restore = khafar_cloud_vault.restore_archive_if_sqlite_empty(str(DB_PATH or ""))
        if isinstance(_empty_restore, dict) and _empty_restore.get("restored"):
            _clear_archive_count_caches(clear_all_data=True)
except Exception:
    _ARCHIVE_LOG.warning("archive empty-sqlite restore failed", exc_info=True)
@st.cache_resource(show_spinner=False)
def _cached_init_takmeel_db() -> bool:
    _load_takmeel_module().init_takmeel_db()
    return True
_device_uid, DEVICE_HASH = ensure_device_identity(allow_new=False)
_cookie_uid_ready = bool(read_device_uid())
_wipe_shift = bool(st.session_state.get("wipe_device_shift"))
_sync_shift_seed = get_device_shift(DEVICE_HASH) if DEVICE_HASH else _blank_shift()
_sync_val = device_sync(
    payload=_device_sync_payload(_device_uid, _sync_shift_seed) if (DEVICE_HASH and not _wipe_shift) else {},
    save_nonce=int(st.session_state.get("_kh_device_sync_nonce") or 0),
    wipe=_wipe_shift,
    key="khafar_device_sync",
    default=None,
)
if not _device_uid:
    if not (isinstance(_sync_val, dict) and _sync_val.get("ready")):
        st.stop()
    _restored_uid = "" if _wipe_shift else _adopt_device_sync_result(_sync_val)
    if _restored_uid:
        _device_uid, DEVICE_HASH = ensure_device_identity(allow_new=False)
        _bump_device_sync_nonce()
        safe_rerun()
    _device_uid, DEVICE_HASH = ensure_device_identity(allow_new=True)
    _bump_device_sync_nonce()
elif isinstance(_sync_val, dict) and _sync_val.get("ready") and not _wipe_shift:
    _sync_uid = str(_sync_val.get("duid") or "").strip()
    if _sync_uid and _UUID4_RE.match(_sync_uid) and _sync_uid != _device_uid and not read_device_uid():
        # الجهاز فتح بلا ?duid= وبلا كوكي — اعتمد المعرّف المحفوظ على الجهاز بدل معرّف معلّق
        _adopt_device_sync_result(_sync_val)
        _device_uid, DEVICE_HASH = ensure_device_identity(allow_new=False)
if DEVICE_HASH and not _wipe_shift and not device_shift_exists(DEVICE_HASH):
    _cookie_shift = shift_from_cookie()
    if _cookie_shift:
        save_device_shift(DEVICE_HASH, _cookie_shift)
    elif isinstance(_sync_val, dict) and _sync_val.get("ready"):
        _adopt_device_sync_result(_sync_val)
consume_live_gps_query(DEVICE_HASH)
try:
    _stats_boot = _load_stats_module()
    _stats_boot.configure(DB_PATH)
    _stats_boot.log_session_visit()
except Exception:
    pass

# ربط نماذج التكميل الأربعة بأرشيف records الموحّد (UPSERT بنفس الرقم المرجعي)
def _takmeel_archive_bridge(rec: dict) -> bool:
    _dh = (
        DEVICE_HASH
        or str(st.session_state.get("device_hash") or "").strip()
        or ensure_device_identity(allow_new=True)[1]
        or "KHAFAR-LOCAL"
    )
    result = save_archive_record_now(rec, _dh)
    return bool(result.get("ok") or result.get("local_ok"))


def _ensure_archive_savers_registered() -> None:
    if st.session_state.get("_kh_archive_savers_ready"):
        return
    _load_takmeel_module().register_archive_saver(_takmeel_archive_bridge)
    _load_sair_module().register_archive_saver(_takmeel_archive_bridge)
    st.session_state["_kh_archive_savers_ready"] = True
if DEVICE_HASH and st.session_state.get("pending_live_gps"):
    update_default_gps(DEVICE_HASH, str(st.session_state.pop("pending_live_gps")))
    st.session_state["gps_live_ok"] = True
shift = get_device_shift(DEVICE_HASH)
_mirror_shift = shift if (DEVICE_HASH and device_shift_exists(DEVICE_HASH) and not _wipe_shift) else None
if _wipe_shift or not st.session_state.get("_kh_device_sig_bootstrapped"):
    if _wipe_shift:
        st.session_state[DUTY_SIG_KEY] = ""
    else:
        _boot_sig = str(shift.get(DUTY_SIG_KEY) or "").strip()
        if _boot_sig and _signature_is_solid_blue_blob(_boot_sig):
            _boot_sig = ""
        st.session_state[DUTY_SIG_KEY] = _boot_sig
    render_device_bootstrap(
        _cookie_uid_ready,
        _mirror_shift,
        _wipe_shift,
        duty_sig_b64=str(st.session_state.get(DUTY_SIG_KEY) or ""),
        preferred_uid=_device_uid,
    )
    st.session_state["_kh_device_sig_bootstrapped"] = True
    if _wipe_shift:
        st.session_state.pop("wipe_device_shift", None)
else:
    shift[DUTY_SIG_KEY] = str(st.session_state.get(DUTY_SIG_KEY) or "")
logo_b64_global = ""
now_ksa = datetime.now(KSA_TZ)

unit_display = format_entity(shift["officer_rank"], shift["officer_name"])
duty_display = format_entity(shift["duty_rank"], shift["duty_name"])
saved_officer_sig = str(st.session_state.get(DUTY_SIG_KEY) or "").strip()

VALID_NAV_TABS = ["النماذج الميدانية", "الأرشيف المحلي", "الإحصائيات", "الإعدادات والبصمة"]
NAV_ALIASES = {
    "مناوبة الخفر": "الإعدادات والبصمة",
    "بصمة الشحن OTG": "الإعدادات والبصمة",
    "📊 الإحصائيات": "الإحصائيات",
}
_DECL_FORM_COUNT = sum(1 for _f in TRAFFIC_FORMS.values() if _f.get("category") == "إقرار")
_DECL_TAB_LABEL = f"✍️ الإقرارات الميدانية ({_DECL_FORM_COUNT})"
_MED_FORM_COUNT = sum(1 for _f in TRAFFIC_FORMS.values() if _f.get("category") == "إحالة طبية")
_MED_TAB_LABEL = f"🚑 الطبية والجنائية ({_MED_FORM_COUNT})"
_TAK_FORM_COUNT = len(_load_takmeel_module().TAKMEEL_FORMS)
_TAK_TAB_LABEL = f"📊 التكميل ({_TAK_FORM_COUNT})"
_MIN_FORM_COUNT = sum(1 for _f in TRAFFIC_FORMS.values() if _f.get("category") == "محضر")
_MIN_TAB_LABEL = f"🚓 المحاضر النظامية ({_MIN_FORM_COUNT})"
CATEGORY_TAB_MAP = {
    _DECL_TAB_LABEL: "إقرار",
    _MIN_TAB_LABEL: "محضر",
    _MED_TAB_LABEL: "إحالة طبية",
    _TAK_TAB_LABEL: "تكميل",
    "🛣️ السير": "السير",
}
CATEGORY_TAB_ALIASES = {
    "✍️ الإقرارات الميدانية (6)": _DECL_TAB_LABEL,
    "✍️ الإقرارات الميدانية (7)": _DECL_TAB_LABEL,
    "✍️ الإقرارات الميدانية (8)": _DECL_TAB_LABEL,
    "🚓 المحاضر النظامية (5)": _MIN_TAB_LABEL,
    "🚑 الطبية والجنائية (3)": _MED_TAB_LABEL,
    "📊 التكميل (4)": _TAK_TAB_LABEL,
    "📊 التكميل (5)": _TAK_TAB_LABEL,
}

if "nav_tab" not in st.session_state:
    st.session_state.nav_tab = "النماذج الميدانية"
# ترحيل التبويبات القديمة إلى الشريط الأفقي المدمج
if st.session_state.nav_tab in NAV_ALIASES:
    st.session_state.nav_tab = NAV_ALIASES[st.session_state.nav_tab]
if st.session_state.nav_tab not in VALID_NAV_TABS:
    st.session_state.nav_tab = "النماذج الميدانية"
# توافق عنوان تبويب الإقرارات بعد زيادة العدد من (6) إلى (7)
if st.session_state.get("forms_category_tab") in CATEGORY_TAB_ALIASES:
    st.session_state.forms_category_tab = CATEGORY_TAB_ALIASES[st.session_state.forms_category_tab]
if st.session_state.get("active_category_tab") in CATEGORY_TAB_ALIASES:
    st.session_state.active_category_tab = CATEGORY_TAB_ALIASES[st.session_state.active_category_tab]
if "opened_form_id" not in st.session_state:
    st.session_state.opened_form_id = None


# === KHAFAR_PHASE1_NAV_RESTORE ===
_ensure_takmeel_forms_registered()
_p1_nav = str(st.session_state.pop('_kh_stash_nav', '') or st.query_params.get('kh_nav') or '').strip()
_p1_cat = str(st.session_state.pop('_kh_stash_cat', '') or st.query_params.get('kh_cat') or '').strip()
_p1_tool = str(st.session_state.pop('_kh_stash_tool', '') or st.query_params.get('kh_tool') or '').strip()
_p1_form = str(st.session_state.pop('_kh_stash_form', '') or st.query_params.get('kh_form') or '').strip()
if not st.session_state.get('_kh_p1_nav_restored') and (_p1_nav or _p1_cat or _p1_tool or _p1_form):
    st.session_state['_kh_p1_nav_restored'] = True
    if _p1_nav and _p1_nav in VALID_NAV_TABS:
        st.session_state.nav_tab = _p1_nav
    if _p1_cat:
        for _c_lbl, _c_val in CATEGORY_TAB_MAP.items():
            if _p1_cat in (_c_lbl, _c_val) or (_p1_cat == 'السير' and _c_val == 'السير'):
                st.session_state.forms_category_tab = _c_lbl
                st.session_state.active_category_tab = _c_lbl
                break
    if _p1_form:
        if _is_sair_form_id(_p1_form):
            st.session_state.nav_tab = "النماذج الميدانية"
            st.session_state.field_forms_gate = "السير"
            st.session_state.opened_form_id = None
            st.session_state["_kh_home_runtime_clean"] = False
        elif _is_takmeel_form_id(_p1_form) or _lookup_traffic_form(_p1_form):
            st.session_state.opened_form_id = _p1_form
            st.session_state.nav_tab = "النماذج الميدانية"
            st.session_state.field_forms_gate = "الحوادث"
            st.session_state["_kh_home_runtime_clean"] = False
    if _p1_tool:
        st.session_state['_sff_active_tool'] = _p1_tool
    for _qk in ('kh_nav', 'kh_cat', 'kh_tool', 'kh_form'):
        st.query_params.pop(_qk, None)
# === END_KHAFAR_PHASE1_NAV_RESTORE ===
_idle_home = (
    str(st.session_state.get("nav_tab") or "النماذج الميدانية") == "النماذج الميدانية"
    and not st.session_state.get("opened_form_id")
    and str(st.session_state.get("field_forms_gate") or "") not in ("الحوادث", "السير")
)
if saved_officer_sig and not _idle_home:
    saved_officer_sig = prepare_declaration_stamp_b64(saved_officer_sig, fingerprint=False) or saved_officer_sig
if not _idle_home:
    logo_b64_global = get_traffic_logo_b64()
# إزالة فلتر «جميع النماذج» القديم إن وُجد في الجلسة
if "catalog_filter" in st.session_state:
    del st.session_state["catalog_filter"]
if "doc_no" not in st.session_state:
    st.session_state.doc_no = f"KH-{now_ksa.strftime('%y%m%d-%H%M%S')}"
if "auto_doc_no" not in st.session_state:
    st.session_state.auto_doc_no = st.session_state.doc_no
if "manual_ref_no" not in st.session_state:
    st.session_state.manual_ref_no = ""
# إن وُجد رقم يدوي محفوظ سابقاً فلا يُستبدل بالتلقائي عند إعادة التشغيل
if str(st.session_state.get("manual_ref_no") or "").strip():
    st.session_state.doc_no = normalize_western_digits(str(st.session_state.manual_ref_no).strip())
if "doc_time" not in st.session_state:
    st.session_state.doc_time = now_ksa.strftime("%Y/%m/%d - %H:%M")
if "citizen_locked" not in st.session_state:
    st.session_state.citizen_locked = False
if "citizen_stamp_b64" not in st.session_state:
    st.session_state.citizen_stamp_b64 = ""
if "citizen_auth_mode" not in st.session_state:
    st.session_state.citizen_auth_mode = ""
if "party_stamps" not in st.session_state:
    st.session_state.party_stamps = {}
if "live_sig_pads" not in st.session_state:
    st.session_state.live_sig_pads = {}
if not str(st.session_state.get("_doc_sig_nonce") or "").strip():
    st.session_state["_doc_sig_nonce"] = uuid.uuid4().hex[:12]
# استهلاك جسر التوقيع الحي مبكراً قبل بناء السجل/أزرار الحفظ والتنزيل
_consume_live_sig_bridge()
if "officer_approved" not in st.session_state:
    st.session_state.officer_approved = False
if "officer_stamp_b64" not in st.session_state:
    st.session_state.officer_stamp_b64 = ""
if "officer_auth_mode" not in st.session_state:
    st.session_state.officer_auth_mode = "توقيع حي على الشاشة بالإصبع (لمستلم الخفر المناوب)"
if "duty_auth_mode" not in st.session_state:
    st.session_state.duty_auth_mode = "ختم المصادقة النظامي لوحدة الحوادث"
if "duty_stamp_b64" not in st.session_state:
    st.session_state.duty_stamp_b64 = ""
if "receiver_name" not in st.session_state:
    st.session_state.receiver_name = ""
if "receiver_role" not in st.session_state:
    st.session_state.receiver_role = RECEIVER_ROLE_OPTIONS[0]
if "officer_full_override" not in st.session_state:
    st.session_state.officer_full_override = ""
if "attachment_b64" not in st.session_state:
    st.session_state.attachment_b64 = ""
if "attachments" not in st.session_state:
    st.session_state.attachments = parse_attachments(st.session_state.attachment_b64)
elif st.session_state.attachment_b64 and not st.session_state.attachments:
    st.session_state.attachments = parse_attachments(st.session_state.attachment_b64)
if "show_attachments_in_print" not in st.session_state:
    st.session_state.show_attachments_in_print = True
if "scanner_model" not in st.session_state:
    st.session_state.scanner_model = khafar_secugen.DEFAULT_SCANNER_MODEL
try:
    khafar_secugen.load_scanner_model(db_connect)
except Exception:
    if not str(st.session_state.get("scanner_model") or "").strip():
        st.session_state.scanner_model = khafar_secugen.DEFAULT_SCANNER_MODEL


def sync_attachments_to_session():
    """مزامنة قائمة المرفقات مع حقل Base64 المحفوظ في الجلسة وقاعدة البيانات."""
    items = st.session_state.get("attachments") or []
    st.session_state.attachments = items
    st.session_state.attachment_b64 = serialize_attachments(items)


def reset_doc_state():
    t_now = datetime.now(KSA_TZ)
    auto_no = f"KH-{t_now.strftime('%y%m%d-%H%M%S')}"
    st.session_state.auto_doc_no = auto_no
    st.session_state.manual_ref_no = ""
    st.session_state.doc_no = auto_no
    st.session_state.doc_time = t_now.strftime("%Y/%m/%d - %H:%M")
    st.session_state.citizen_locked = False
    st.session_state.citizen_stamp_b64 = ""
    st.session_state.citizen_auth_mode = ""
    st.session_state.party_stamps = {}
    st.session_state.live_sig_pads = {}
    st.session_state.officer_approved = False
    st.session_state.officer_stamp_b64 = ""
    st.session_state.officer_auth_mode = "توقيع حي على الشاشة بالإصبع (لمستلم الخفر المناوب)"
    st.session_state.duty_auth_mode = "ختم المصادقة النظامي لوحدة الحوادث"
    st.session_state.duty_stamp_b64 = ""
    st.session_state.receiver_name = ""
    st.session_state.receiver_role = RECEIVER_ROLE_OPTIONS[0]
    st.session_state.officer_full_override = ""
    st.session_state.attachments = []
    st.session_state.attachment_b64 = ""
    st.session_state.show_attachments_in_print = True
    st.session_state.att_upload_nonce = int(st.session_state.get("att_upload_nonce") or 0) + 1
    st.session_state.hit_run_kroky_scene = ""
    st.session_state.hit_run_kroky_png = ""
    st.session_state.hit_run_kroky_ts = ""
    _clear_archive_edit_identity()
    if "live_sig_bridge" in st.session_state:
        st.session_state.live_sig_bridge = ""
    # معرّف جلسة توقيع جديد — يعزل تواقيع المواطنين عن السجل السابق
    rotate_doc_sig_nonce(clear_party_sigs=True)
    # مسح مفاتيح إدخال الرقم المرجعي اليدوي المرتبطة بالنماذج
    for state_key in list(st.session_state.keys()):
        if str(state_key).startswith("manual_ref_inp_"):
            del st.session_state[state_key]


archive_count = count_records_db()

# شعار واجهة الترويسة فقط — مستقل عن logo_b64_global (شعار المرور للتقارير/A4)
ui_header_logo_b64 = get_khafar_app_logo_b64()
if not ui_header_logo_b64 and not logo_b64_global:
    logo_b64_global = get_traffic_logo_b64()
header_logo_widget = (
    f"<div class='logo-frame'><img src='data:image/jpeg;base64,{ui_header_logo_b64}' alt='هوية التطبيق' /></div>"
    if ui_header_logo_b64
    else (
        f"<div class='logo-frame'><img src='data:image/png;base64,{logo_b64_global}' alt='شعار المرور' /></div>"
        if logo_b64_global
        else "<div class='logo-frame' style='font-size:22px;'>🛡️</div>"
    )
)

if _running_inside_android_apk():
    if str(st.session_state.get("scanner_model") or "").strip() != khafar_secugen.SECUGEN_PROTO:
        try:
            khafar_secugen.save_scanner_model(db_connect, khafar_secugen.SECUGEN_PROTO)
        except Exception:
            st.session_state.scanner_model = khafar_secugen.SECUGEN_PROTO
            st.session_state["settings_scanner_model_select"] = khafar_secugen.SECUGEN_PROTO
scanner_short = khafar_secugen.scanner_badge_label()
def form_short_hint(subtitle: str, max_words: int = 3) -> str:
    words = [w for w in (subtitle or "").split() if w]
    return " ".join(words[:max_words]) if words else ""



_DUTY_ROSTER_META_KEY = "duty_quick_roster"
_ARDAH_HQ_GPS = "17.0375, 43.0764"
_INCIDENT_META_KEYS = (
    "incident_no", "incident_date", "incident_time", "incident_loc", "plate_no",
    "otar_no", "otar", "vehicle_desc", "party_phone", "gps",
)


def officer_name_needs_setup(shift_data: dict | None = None) -> bool:
    data = shift_data if isinstance(shift_data, dict) else {}
    name = str(data.get("officer_name") or st.session_state.get("officer_full_override") or "").strip()
    rank = str(data.get("officer_rank") or "").strip()
    if not name:
        return True
    if name in ("غير محدد", "-", "مستلم الخفر المناوب"):
        return True
    if name == rank == "مستلم الخفر المناوب":
        return True
    return False


def capture_last_incident_meta(fid: str, values: dict, form_def: dict | None = None) -> None:
    meta = dict(st.session_state.get("_last_incident_meta") or {})
    src = values if isinstance(values, dict) else {}
    for key in _INCIDENT_META_KEYS:
        val = str(src.get(key) or "").strip()
        if val:
            meta[key] = val
    if form_uses_reference_number(form_def, fid):
        ref = normalize_western_digits(str(st.session_state.get("doc_no") or "").strip())
        if ref:
            meta["incident_no"] = ref
            primary = form_primary_ref_field_key(form_def) if form_def else ""
            if primary:
                meta[primary] = ref
    if meta:
        st.session_state["_last_incident_meta"] = meta


def apply_last_incident_meta(fid: str, form_def: dict | None = None) -> int:
    meta = st.session_state.get("_last_incident_meta") or {}
    if not isinstance(meta, dict) or not meta:
        return 0
    field_keys = {str(f.get("key") or "") for f in ((form_def or {}).get("fields") or [])}
    uses_ref = form_uses_reference_number(form_def, fid)
    applied = 0
    for key, val in meta.items():
        if not val:
            continue
        targets = [key]
        if key == "incident_no" and form_def and uses_ref:
            primary = form_primary_ref_field_key(form_def)
            if primary:
                targets.append(primary)
        for tk in targets:
            if not tk:
                continue
            # لا تُنشئ مفاتيح لحقول محذوفة (مثل incident_no في نماذج بلا رقم مرجعي)
            if tk in field_keys:
                st.session_state[f"inp_{fid}_{tk}"] = val
                applied += 1
            if uses_ref and tk in (
                form_primary_ref_field_key(form_def) if form_def else "",
                "incident_no",
            ):
                st.session_state[f"manual_ref_inp_{fid}"] = normalize_western_digits(str(val))
                st.session_state.manual_ref_no = normalize_western_digits(str(val))
                st.session_state.doc_no = normalize_western_digits(str(val))
    return applied


def _remember_form_category_tab(fid: str) -> None:
    """ثبّت التبويب الفرعي الذي فُتح منه النموذج حتى تعود إليه زر العودة."""
    fid_s = str(fid or "").strip()
    if not fid_s:
        return
    if _is_takmeel_form_id(fid_s):
        st.session_state.forms_category_tab = _TAK_TAB_LABEL
        st.session_state.active_category_tab = _TAK_TAB_LABEL
        return
    form_def = TRAFFIC_FORMS.get(fid_s) or _lookup_traffic_form(fid_s) or {}
    cat = str(form_def.get("category") or "")
    for label, cval in CATEGORY_TAB_MAP.items():
        if cval == cat:
            st.session_state.forms_category_tab = label
            st.session_state.active_category_tab = label
            return


def _return_to_forms_catalog() -> None:
    fid = str(st.session_state.get("opened_form_id") or "")
    _remember_form_category_tab(fid)
    st.session_state.opened_form_id = None
    rotate_doc_sig_nonce(clear_party_sigs=True)
    purge_closed_form_runtime()
    safe_rerun()


def open_form_from_catalog(fid: str):
    already_open = str(st.session_state.get("opened_form_id") or "") == str(fid or "")
    _remember_form_category_tab(fid)
    st.session_state.opened_form_id = fid
    st.session_state["_kh_home_runtime_clean"] = False
    khafar_secugen.clear_capture_errors()
    if not already_open:
        reset_doc_state()
    safe_rerun()


_ARCHIVE_RECALL_SKIP_KEYS = {
    "incident_no",
    "doc_no",
    "auto_doc_no",
    "verify_hash",
    "created_at",
    "manual_ref_no",
    "reference_no",
    "ref_no",
    "archived_html",
    "legal_text",
    "signatures_json",
    "citizen_stamp_b64",
    "officer_stamp_b64",
    "duty_stamp_b64",
    "attachment_b64",
    "show_attachments_in_print",
}


def _resolve_form_id_from_archive_rec(rec: dict) -> str:
    """استخراج form_id من سجل الأرشيف مع دعم العنوان/الكفالة."""
    _ensure_takmeel_forms_registered()
    fid = str((rec or {}).get("form_id") or "").strip()
    if fid and (fid in TRAFFIC_FORMS or _is_takmeel_form_id(fid) or _is_sair_form_id(fid)):
        return fid
    title_blob = " ".join(
        str((rec or {}).get(k) or "")
        for k in ("form_title", "title", "official_title", "form_name")
    )
    if "كفالة" in title_blob and "حادث" in title_blob:
        bail_id = "decl_accident_bail"
        if bail_id in TRAFFIC_FORMS:
            return bail_id
    title_cf = title_blob.casefold()
    for cand_id, fdef in TRAFFIC_FORMS.items():
        for key in ("title", "official_title"):
            t = str(fdef.get(key) or "").strip()
            if t and (t == title_blob or t.casefold() in title_cf or title_cf in t.casefold()):
                return cand_id
    return fid


def _extract_archive_field_map(rec: dict) -> dict:
    """دمج fields / fields_json / payload / data من سجل الأرشيف."""
    restored = restore_archive_table_fields(rec or {}, fetch_media=True)
    out = restored.get("fields") if isinstance(restored.get("fields"), dict) else _record_fields_map(rec)
    if not isinstance(out, dict):
        out = {}
    for alt_key in ("payload", "data"):
        alt = (rec or {}).get(alt_key)
        extra = alt if isinstance(alt, dict) else _parse_fields_blob(alt)
        if isinstance(extra, dict):
            for k, v in extra.items():
                if k not in out or _is_blank_archive_value(out.get(k)):
                    if not _is_blank_archive_value(v) or k not in out:
                        out[k] = v
    return out


def consume_pending_archive_recall() -> None:
    """
    تطبيق استدعاء الأرشيف قبل رسم شريط التنقل والحقول
    لتفادي StreamlitAPIException وللانتقال الفوري إلى شاشة النموذج.
    """
    global logo_b64_global
    if "_pending_archive_recall" not in st.session_state:
        return
    rec = st.session_state.pop("_pending_archive_recall", None)
    if not isinstance(rec, dict):
        return

    _ensure_takmeel_forms_registered()
    fid = _resolve_form_id_from_archive_rec(rec)
    _rec_fid = str(rec.get("form_id") or fid or "")
    _rec_cat = str(rec.get("category") or "")
    if _is_sair_form_id(_rec_fid) or _is_sair_form_id(fid) or _rec_cat == "السير":
        st.session_state.field_forms_gate = "السير"
        st.session_state["_kh_home_runtime_clean"] = False
        _ensure_archive_savers_registered()
        if not logo_b64_global:
            logo_b64_global = get_traffic_logo_b64()
        _load_sair_module().apply_sair_archive_recall(rec)
        _remember_archive_edit_identity(rec)
        return

    if _is_takmeel_form_id(_rec_fid) or _is_takmeel_form_id(fid) or _rec_cat == "تكميل":
        tak_forms = _load_takmeel_module().TAKMEEL_FORMS
        tak_fid = ""
        for _cand in (_rec_fid, str(fid or "").strip()):
            if _cand in tak_forms:
                tak_fid = _cand
                break
        if not tak_fid:
            title_blob = " ".join(
                str((rec or {}).get(k) or "")
                for k in ("form_title", "title", "official_title", "form_name")
            )
            title_cf = title_blob.casefold()
            for cand_id, fdef in tak_forms.items():
                t = str((fdef or {}).get("title") or "").strip()
                if t and (t == title_blob or t.casefold() in title_cf or title_cf in t.casefold()):
                    tak_fid = cand_id
                    break
        if not tak_fid:
            st.session_state["_recall_flash_err"] = True
            st.session_state.nav_tab = "النماذج الميدانية"
            st.session_state.field_forms_gate = "الحوادث"
            return
        st.session_state.nav_tab = "النماذج الميدانية"
        st.session_state.field_forms_gate = "الحوادث"
        st.session_state["forms_quick_search"] = ""
        st.session_state.forms_category_tab = _TAK_TAB_LABEL
        st.session_state.active_category_tab = _TAK_TAB_LABEL
        st.session_state.opened_form_id = tak_fid
        st.session_state["_kh_home_runtime_clean"] = False
        reset_doc_state()
        _remember_archive_edit_identity(rec)
        st.session_state["_recall_flash_ok"] = True
        return

    form_def = _lookup_traffic_form(fid)
    if not fid or not form_def:
        st.session_state["_recall_flash_err"] = True
        st.session_state.nav_tab = "النماذج الميدانية"
        return

    # 1) تبويب النماذج + مسح البحث السريع
    st.session_state.nav_tab = "النماذج الميدانية"
    st.session_state.field_forms_gate = "الحوادث"
    st.session_state["forms_quick_search"] = ""

    # 2) القسم الفرعي المطابق
    cat = str(form_def.get("category") or "")
    for label, cval in CATEGORY_TAB_MAP.items():
        if cval == cat:
            st.session_state.forms_category_tab = label
            st.session_state.active_category_tab = label
            break

    # 3) فتح النموذج + رقم مرجعي جديد + إلغاء القفل
    st.session_state.opened_form_id = fid
    reset_doc_state()

    # 4) نسخ الحقول إلى مفاتيح الإدخال الفعلية
    fields_map = _extract_archive_field_map(rec)
    prefix = f"inp_{fid}_"
    for state_key in list(st.session_state.keys()):
        sk = str(state_key)
        if sk.startswith(prefix) or sk.startswith(f"manual_ref_inp_{fid}"):
            del st.session_state[state_key]

    field_meta = {
        str(fld.get("key") or ""): fld
        for fld in (form_def.get("fields") or [])
        if fld.get("key")
    }

    def _assign_input(field_key: str, value) -> None:
        if value is None:
            return
        if isinstance(value, str) and not value.strip():
            return
        meta = field_meta.get(field_key)
        field_type = str((meta or {}).get("type") or "")
        opts = list((meta or {}).get("options") or [])
        if field_type == "multiselect":
            value = migrate_multiselect_value(value, opts)
            if not value:
                return
        elif field_type == "select":
            if meta and meta.get("require_choice"):
                opts = with_placeholder(opts)
            mapped = migrate_select_value(value, opts) if value not in opts else str(value)
            if opts and mapped not in opts:
                return
            value = mapped or value
        st.session_state[f"{prefix}{field_key}"] = value

    for key, value in fields_map.items():
        k = str(key or "")
        if not k or k.startswith("__"):
            continue
        if k in _ARCHIVE_RECALL_SKIP_KEYS:
            continue
        # دعم مفاتيح العمر الطبية: med_xxx_person_age أو person_age
        field_key = k
        if k.startswith(f"{fid}_") and k[len(fid) + 1 :] in field_meta:
            field_key = k[len(fid) + 1 :]
        _assign_input(field_key, value)
        if field_key != k and k not in _ARCHIVE_RECALL_SKIP_KEYS:
            _assign_input(k, value)

    if fid == "decl_hit_run":
        try:
            _hit_run_mod.restore_kroky_from_fields(st.session_state, fields_map if isinstance(fields_map, dict) else {})
        except Exception:
            _ARCHIVE_LOG.warning("archive recall hit-run kroky restore failed", exc_info=True)

    if fid == "letter_body_release":
        try:
            import khafar_body_release as _kbr
            _kbr.apply_recall_fields(fields_map if isinstance(fields_map, dict) else {})
        except Exception:
            _ARCHIVE_LOG.warning("archive recall body-release fields failed", exc_info=True)
            st.session_state["_kbr_recall"] = fields_map if isinstance(fields_map, dict) else {}

    if fid == "decl_review_visit":
        try:
            import khafar_review_decl as _krd
            _krd.apply_recall_fields("accidents", fields_map if isinstance(fields_map, dict) else {})
        except Exception:
            _ARCHIVE_LOG.warning("archive recall review-visit fields failed", exc_info=True)
            st.session_state["_krd_acc_recall"] = fields_map if isinstance(fields_map, dict) else {}

    if fid == "min_patrol_breakdown":
        try:
            import khafar_patrol_breakdown as _kpb
            _fields_pb = fields_map if isinstance(fields_map, dict) else {}
            _kpb.apply_recall_fields("accidents", _fields_pb)
            try:
                import sair as _sair_pb
                _pref = str(
                    _fields_pb.get("photo_ref")
                    or _fields_pb.get("الرقم المرجعي")
                    or _fields_pb.get("ref_no")
                    or rec.get("doc_no")
                    or ""
                ).strip()
                _sair_pb.restore_field_photos_from_record(
                    _fields_pb, "patrol_breakdown_acc", _pref
                )
            except Exception:
                _ARCHIVE_LOG.warning("archive recall patrol photos restore failed", exc_info=True)
        except Exception:
            _ARCHIVE_LOG.warning("archive recall patrol-breakdown fields failed", exc_info=True)
            st.session_state["_kpb_acc_recall"] = fields_map if isinstance(fields_map, dict) else {}

    # مفاتيح عمر إضافية تستخدمها khafar_med_age
    age_candidates = []
    for ak in (f"{fid}_person_age", "med_person_age", "person_age", "age"):
        if fields_map.get(ak) not in (None, ""):
            age_candidates.append(fields_map.get(ak))
    for fk, fv in fields_map.items():
        fks = str(fk)
        if fks.endswith(("_person_age", "_age")) and fv not in (None, ""):
            age_candidates.append(fv)
    if age_candidates:
        age_val = age_candidates[0]
        for ak in (f"{fid}_person_age", "med_person_age", "person_age", "age"):
            st.session_state[f"{prefix}{ak}"] = age_val

    # مرفقات الوثيقة (إن وُجدت) بدون التواقيع القديمة
    att_raw = rec.get("attachment_b64") or fields_map.get("attachment_b64") or ""
    if att_raw:
        st.session_state.attachment_b64 = att_raw
        st.session_state.attachments = parse_attachments(att_raw)
    if "show_attachments_in_print" in rec:
        st.session_state.show_attachments_in_print = bool(rec.get("show_attachments_in_print"))

    recv_name = str(rec.get("receiver_name") or fields_map.get("receiver_name") or "").strip()
    recv_role = str(rec.get("receiver_role") or fields_map.get("receiver_role") or "").strip()
    if recv_name:
        st.session_state.receiver_name = recv_name
    if recv_role:
        st.session_state.receiver_role = recv_role

    # تأكيد إلغاء القفل ومسح البصمات العالقة
    st.session_state.citizen_locked = False
    st.session_state.citizen_stamp_b64 = ""
    st.session_state.citizen_auth_mode = ""
    st.session_state.party_stamps = {}
    st.session_state.live_sig_pads = {}
    st.session_state.officer_approved = False
    st.session_state.officer_stamp_b64 = ""
    st.session_state.duty_stamp_b64 = ""

    st.session_state["_recall_flash_ok"] = True
    _remember_archive_edit_identity(rec)


def _form_matches_query(form_def: dict, query: str) -> bool:
    q = (query or "").strip().casefold()
    if not q:
        return True
    blob = " ".join(
        str(form_def.get(k) or "")
        for k in ("title", "subtitle", "official_title", "category", "icon")
    ).casefold()
    return all(token in blob for token in q.split())


def render_compact_form_buttons(category: str | None = None, primary: bool = False, search_q: str = ""):
    """شبكة بطاقات من عمودين (عمود واحد على الجوال تلقائياً عبر CSS Streamlit)."""
    keys = [
        k for k, v in TRAFFIC_FORMS.items()
        if (category is None or v.get("category") == category) and _form_matches_query(v, search_q)
    ]
    if not keys:
        st.info("لا توجد نماذج مطابقة لعبارة البحث.")
        return
    st.markdown('<div class="khafar-form-grid">', unsafe_allow_html=True)
    for i in range(0, len(keys), 2):
        cols = st.columns(2)
        for j, col in enumerate(cols):
            if i + j >= len(keys):
                break
            fid = keys[i + j]
            f_item = TRAFFIC_FORMS.get(fid) or {}
            if not f_item:
                continue
            label = f"{f_item['icon']}  {f_item['title']}"
            with col:
                if st.button(
                    label,
                    key=f"open_{fid}",
                    type="primary" if primary else "secondary",
                    use_container_width=True,
                ):
                    open_form_from_catalog(fid)
    st.markdown("</div>", unsafe_allow_html=True)


# استدعاء الأرشيف قبل رسم شريط التنقل/الحقول (يمنع تعديل widgets بعد إنشائها)
consume_pending_archive_recall()

# =====================================================================
# 7. الترويسة المدمجة + شريط الحالة الأفقي
# =====================================================================
gps_now = str(shift["default_gps"])
if st.session_state.get("gps_live_value") and not signed_gps_pair(gps_now):
    gps_now = str(st.session_state.get("gps_live_value"))
gps_is_live = bool(signed_gps_pair(gps_now)) or bool(st.session_state.get("gps_live_ok"))
adopt_gps_bridge_result(gps_bridge(key="khafar_gps_bridge", default=None), DEVICE_HASH)
if st.session_state.get("gps_live_value"):
    gps_now = str(st.session_state.get("gps_live_value"))
gps_is_live = bool(signed_gps_pair(gps_now)) or bool(st.session_state.get("gps_live_ok"))
# جلب تلقائي لمرة واحدة فقط إن لم يُرصد موقع بعد ولم تُقفل المحاولة
gps_need_auto = (not gps_is_live) and (st.session_state.get("auto_gps_done") != True)
if gps_is_live:
    gps_chip_text = f"✅ موقع فعلي معتمد {gps_now}"
elif gps_need_auto:
    gps_chip_text = "⏳ جارٍ رصد الموقع تلقائياً..."
else:
    gps_chip_text = f"GPS {gps_now}"
gps_maps = google_maps_url(gps_now)
gps_maps_html = (
    f"<a class='gps-map-link' href='{html.escape(gps_maps, quote=True)}' target='_blank' rel='noopener noreferrer'>خرائط</a>"
    if gps_maps else ""
)
_gps_need_auto_js = "1" if gps_need_auto else "0"
_gps_has_live_js = "1" if gps_is_live else "0"
st.markdown(
    f'<div class="khafar-top-header"><div class="header-brand-row">'
    f'<div class="header-brand-inline">{header_logo_widget}'
    f'<div class="header-text-stack">'
    f'<div class="official-line-1">المملكة العربية السعودية — وزارة الداخلية</div>'
    f'<div class="official-line-2">الأمن العام • مرور منطقة جازان — قسم مرور العارضة</div>'
    f'<div class="header-ui-title">منظومة ميدان الخفر</div>'
    f'</div></div></div></div>',
    unsafe_allow_html=True,
)
st.html(
    f"""
<div class="compact-status-bar" data-gps-need-auto="{_gps_need_auto_js}" data-gps-has-live="{_gps_has_live_js}">
    <span class="status-chip status-ready"><span class="status-dot" aria-hidden="true"></span> متصل وجاهز</span>
    <span class="status-chip gold">👮 {html.escape(unit_display or "مستلم الخفر المناوب")}</span>
    <span class="status-chip gold">🧬 {html.escape(scanner_short)}</span>
    <span class="status-chip gps" id="khafar-gps-chip">{html.escape(gps_chip_text)}</span>
    {gps_maps_html}
    <button type="button" class="gps-locate-btn" id="khafar-gps-btn" onpointerdown="window.__khManualGps=1" onclick="window.__khManualGps=1">📍 تحديث موقعي</button>
    <span class="status-chip time">{now_ksa.strftime('%Y/%m/%d %H:%M')}</span>
</div>
<script>
(function () {{
  var root = window;
  try {{
    if (window.parent && window.parent.document) root = window.parent;
  }} catch (e) {{}}
  var doc = document;
  try {{
    if (root && root.document) doc = root.document;
  }} catch (e) {{}}
  var NEED_AUTO = "{_gps_need_auto_js}" === "1";
  var HAS_LIVE = "{_gps_has_live_js}" === "1";
  var AUTO_KEY = "khafar_auto_gps_attempted";
  var FAIL_KEY = "khafar_auto_gps_fail_signaled";

  try {{
    if (window.frameElement) window.frameElement.setAttribute("allow", "geolocation *");
  }} catch (eAllow) {{}}
  try {{
    if (window.parent && window.parent.document) {{
      var khFrames = window.parent.document.querySelectorAll("iframe");
      for (var fi = 0; fi < khFrames.length; fi++) {{
        var prevAllow = khFrames[fi].getAttribute("allow") || "";
        if (prevAllow.indexOf("geolocation") === -1) {{
          khFrames[fi].setAttribute("allow", (prevAllow ? prevAllow + "; " : "") + "geolocation *");
        }}
      }}
    }}
  }} catch (eFrames) {{}}

  function geoApi() {{
    try {{
      if (window.parent && window.parent.navigator && window.parent.navigator.geolocation) {{
        return window.parent.navigator.geolocation;
      }}
    }} catch (eParentGeo) {{}}
    try {{
      if (navigator.geolocation) return navigator.geolocation;
    }} catch (eLocalGeo) {{}}
    return null;
  }}
  function geoErrorText(err) {{
    var code = err && err.code;
    if (code === 1) return "📍 إذن الموقع محظور — الصق رابط الخرائط";
    if (code === 2) return "📍 GPS مغلق أو ضعيف — الصق رابط الخرائط";
    if (code === 3) return "📍 انتهت مهلة الموقع — الصق رابط الخرائط";
    return "📍 تعذر الرصد — اسمح بالموقع أو الصق رابط الخرائط";
  }}
  function isIOS() {{
    try {{
      var ua = String((root.navigator && root.navigator.userAgent) || navigator.userAgent || "");
      if (/iPad|iPhone|iPod/i.test(ua)) return true;
      return !!(navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    }} catch (e) {{ return false; }}
  }}
  function setChip(text) {{
    try {{
      var chip = doc.getElementById("khafar-gps-chip") || document.getElementById("khafar-gps-chip");
      if (chip && chip.textContent !== text) chip.textContent = text;
    }} catch (e) {{}}
  }}
  function markAttempted() {{
    try {{ sessionStorage.setItem(AUTO_KEY, "1"); }} catch (e) {{}}
  }}
  function wasAttempted() {{
    try {{ return sessionStorage.getItem(AUTO_KEY) === "1"; }} catch (e) {{ return false; }}
  }}
  function currentDuid() {{
    try {{
      var q = new URL(root.location.href).searchParams.get("duid") || "";
      if (q) return q;
    }} catch (e) {{}}
    try {{
      var ls = root.localStorage && root.localStorage.getItem("khafar_device_uid");
      if (ls) return String(ls);
    }} catch (e2) {{}}
    try {{
      var parts = String((root.document && root.document.cookie) || "").split("; ");
      for (var i = 0; i < parts.length; i++) {{
        var pair = parts[i].split("=");
        if (pair[0] === "khafar_device_uid") return decodeURIComponent(pair.slice(1).join("=") || "");
      }}
    }} catch (e3) {{}}
    return "";
  }}
  function writeGpsCookie(name, value) {{
    var line = name + "=" + encodeURIComponent(String(value || "")) + "; path=/; max-age=31536000; SameSite=Lax";
    try {{ document.cookie = line; }} catch (e) {{}}
    try {{
      if (root && root.document) root.document.cookie = line;
    }} catch (e2) {{}}
  }}
  function applyCoords(lat, lon) {{
    markAttempted();
    var pair = String(lat) + "," + String(lon);
    writeGpsCookie("khafar_live_gps", pair);
    writeGpsCookie("khafar_gps_auto_done", "1");
    try {{ sessionStorage.setItem("khafar_live_gps", pair); }} catch (e) {{}}
    try {{ sessionStorage.removeItem(FAIL_KEY); }} catch (eFail) {{}}
    setChip("✅ موقع فعلي معتمد " + pair);
  }}
  function signalAutoDoneFail() {{
    markAttempted();
    writeGpsCookie("khafar_gps_auto_done", "1");
    try {{ sessionStorage.setItem(FAIL_KEY, "1"); }} catch (e) {{}}
  }}
  function locate(btn, opts) {{
    opts = opts || {{}};
    var isAuto = !!opts.isAuto;
    var fromGesture = !!opts.fromGesture;
    var geo = geoApi();
    var secure = false;
    try {{ secure = !!(root.isSecureContext || window.isSecureContext); }} catch (e) {{ secure = !!window.isSecureContext; }}
    if (!secure) {{
      if (btn && !isAuto) btn.textContent = "يلزم HTTPS أو localhost لرصد الموقع";
      if (isAuto) signalAutoDoneFail();
      return;
    }}
    if (!geo) {{
      if (btn && !isAuto) btn.textContent = "المتصفح لا يدعم تحديد الموقع";
      if (isAuto) signalAutoDoneFail();
      return;
    }}
    if (btn && !isAuto) {{
      btn.disabled = true;
      btn.textContent = "⏳ جارِ رصد الموقع...";
    }}
    if (isAuto) setChip("⏳ جارٍ رصد الموقع تلقائياً...");
    var onOk = function (pos) {{
      var lat = Number(pos.coords.latitude).toFixed(5);
      var lon = Number(pos.coords.longitude).toFixed(5);
      applyCoords(lat, lon);
    }};
    var onFailFinal = function (err) {{
      if (btn && !isAuto) {{
        btn.disabled = false;
        btn.textContent = "📍 تحديث موقعي";
      }}
      if (isAuto) {{
        setChip("GPS بانتظار رصد الموقع");
        signalAutoDoneFail();
        return;
      }}
      if (btn) btn.textContent = geoErrorText(err);
    }};
    var onFailSecond = function (err) {{
      onFailFinal(err);
    }};
    var onFailFirst = function (err) {{
      var code = err && err.code;
      if (code === 2 || code === 3) {{
        if (btn && !isAuto) btn.textContent = "⏳ محاولة ثانية عبر الشبكة...";
        if (isAuto) setChip("⏳ جارٍ رصد الموقع تلقائياً...");
        geo.getCurrentPosition(onOk, onFailSecond, {{
          enableHighAccuracy: false, timeout: 10000, maximumAge: 30000
        }});
        return;
      }}
      onFailFinal(err);
    }};
    try {{
      geo.getCurrentPosition(onOk, onFailFirst, {{
        enableHighAccuracy: true, timeout: 12000, maximumAge: 30000
      }});
    }} catch (eGeoCall) {{
      try {{
        if (navigator.geolocation && geo !== navigator.geolocation) {{
          navigator.geolocation.getCurrentPosition(onOk, onFailFirst, {{
            enableHighAccuracy: true, timeout: 12000, maximumAge: 30000
          }});
          return;
        }}
      }} catch (eGeoFallback) {{}}
      onFailFinal(eGeoCall);
    }}
  }}
  function armFirstGestureOnce() {{}}
  function tryAutoLocate() {{
    if (HAS_LIVE || !NEED_AUTO) return;
    if (wasAttempted()) {{
      setChip("GPS بانتظار رصد الموقع");
      return;
    }}
    var waitMs = 0;
    try {{
      if (sessionStorage.getItem("maydan_splash_done") !== "1") waitMs = 4300;
    }} catch (eWait) {{}}
    if (waitMs > 0) {{
      if (window.__khGpsAutoTimer) return;
      setChip("⏳ جارٍ رصد الموقع تلقائياً...");
      window.__khGpsAutoTimer = setTimeout(function () {{
        window.__khGpsAutoTimer = null;
        if (wasAttempted() || HAS_LIVE) return;
        markAttempted();
        locate(null, {{ isAuto: true }});
      }}, waitMs);
      return;
    }}
    markAttempted();
    locate(null, {{ isAuto: true }});
  }}
  function bind(btn) {{
    if (!btn || btn.dataset.khafarGpsBound === "1") return;
    btn.dataset.khafarGpsBound = "1";
    btn.addEventListener("click", function (ev) {{
      if (ev && ev.preventDefault) ev.preventDefault();
      window.__khManualGps = 1;
      locate(btn, {{ isAuto: false }});
    }});
  }}
  function scan() {{
    bind(doc.getElementById("khafar-gps-btn"));
    try {{ bind(document.getElementById("khafar-gps-btn")); }} catch (e) {{}}
    var savedGps = "";
    try {{ savedGps = sessionStorage.getItem("khafar_live_gps") || ""; }} catch (eSaved) {{}}
    if (savedGps) setChip("✅ موقع فعلي معتمد " + savedGps);
    else if (!HAS_LIVE) {{
      try {{
        if (sessionStorage.getItem(FAIL_KEY) === "1") setChip("GPS بانتظار رصد الموقع");
      }} catch (eFail) {{}}
    }}
  }}
  function gpsChipNode(node) {{
    try {{
      if (!node) return false;
      if (node.id === "khafar-gps-chip") return true;
      if (node.parentNode && node.parentNode.id === "khafar-gps-chip") return true;
      if (node.closest && node.closest("#khafar-gps-chip")) return true;
    }} catch (eChip) {{}}
    return false;
  }}
  function mutationsOnlyFromGpsChip(records) {{
    if (!records || !records.length) return false;
    for (var i = 0; i < records.length; i++) {{
      if (!gpsChipNode(records[i] && records[i].target)) return false;
    }}
    return true;
  }}
  function scheduleScan() {{
    try {{
      if (root.__khafarGpsScanTimer) clearTimeout(root.__khafarGpsScanTimer);
    }} catch (eClear) {{}}
    root.__khafarGpsScanTimer = setTimeout(function () {{
      root.__khafarGpsScanTimer = null;
      scan();
    }}, 300);
  }}
  scan();
  tryAutoLocate();
  if (!root.__khafarGpsObserver) {{
    try {{
      root.__khafarGpsObserver = new MutationObserver(function (records) {{
        if (mutationsOnlyFromGpsChip(records)) return;
        scheduleScan();
      }});
      root.__khafarGpsObserver.observe(doc.documentElement || doc.body, {{ childList: true, subtree: true }});
    }} catch (e) {{}}
  }}
  setTimeout(scan, 300);
  setTimeout(scan, 1200);
}})();
</script>
""",
    unsafe_allow_javascript=True,
)
if st.session_state.pop("gps_toast", None):
    st.toast("تم حفظ موقعك الفعلي في الشريط والتقرير.", icon="📍")
if st.session_state.pop("gps_toast_err", None):
    st.toast("تعذر قراءة إحداثي الموقع.", icon="⚠️")


def _strip_data_url_b64(value: object) -> str:
    text = str(value or "").strip()
    if text.startswith("data:") and "," in text:
        return text.split(",", 1)[1]
    return text


def _offline_record_to_archive(raw: dict) -> dict:
    src = dict(raw or {})
    fields = src.get("fields") if isinstance(src.get("fields"), dict) else {}
    photos = src.get("photos") if isinstance(src.get("photos"), list) else []
    rec = {
        "doc_no": str(src.get("doc_no") or "").strip(),
        "form_id": str(src.get("form_id") or "offline_maydan").strip(),
        "form_title": str(src.get("form_title") or "محضر ميدان جبلي").strip(),
        "category": str(src.get("category") or "محضر").strip(),
        "party_name": str(src.get("party_name") or fields.get("party_name") or fields.get("p1_name") or "غير محدد"),
        "party_id": str(src.get("party_id") or fields.get("party_id") or fields.get("p1_id") or "-"),
        "plate_no": str(src.get("plate_no") or fields.get("plate_no") or "-"),
        "gps_coords": str(src.get("gps_coords") or "بانتظار رصد الموقع"),
        "created_at": str(src.get("created_at") or datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M")),
        "fields": _canonicalize_fields_to_form_keys(
            str(src.get("form_id") or "offline_maydan").strip(),
            dict(fields),
        ),
        "legal_text": str(src.get("legal_text") or ""),
        "citizen_stamp_b64": _strip_data_url_b64(src.get("citizen_stamp_b64")),
        "officer_stamp_b64": _strip_data_url_b64(src.get("officer_stamp_b64")),
        "duty_stamp_b64": _strip_data_url_b64(src.get("duty_stamp_b64")),
        "citizen_auth_mode": str(src.get("citizen_auth_mode") or ""),
        "officer_auth_mode": str(src.get("officer_auth_mode") or ""),
        "duty_auth_mode": str(src.get("duty_auth_mode") or ""),
        "attachment_b64": _strip_data_url_b64(src.get("attachment_b64") or (photos[0] if photos else "")),
        "photos": photos,
        "officer_full": str(src.get("officer_full") or ""),
        "officer_rank": str(src.get("officer_rank") or fields.get("officer_rank") or fields.get("off_rank") or ""),
        "officer_name": str(src.get("officer_name") or fields.get("officer_name") or fields.get("off_name") or ""),
        "duty_full": str(src.get("duty_full") or ""),
        "dept_name": str(src.get("dept_name") or "قسم مرور محافظة العارضة"),
        "verify_hash": str(src.get("verify_hash") or hashlib.sha256(
            f"{src.get('id')}|{src.get('doc_no')}|{src.get('created_at')}".encode("utf-8")
        ).hexdigest()[:16]),
        "archived_html": "",
        "signatures_json": src.get("signatures_json") or "{}",
        "_kh_a4_prebuilt": True,
    }
    rec["fields"]["offline_mountain_id"] = str(src.get("id") or "")
    rec["fields"]["offline_source"] = "mountain_field_mode"
    rec["fields"]["offline_form_id"] = rec["form_id"]
    if photos:
        rec["fields"]["offline_photo_count"] = str(len(photos))
    rec = _bind_offline_officer_identity(rec)
    rec = restore_archive_table_fields(rec, fetch_media=False)
    rec["doc_no"] = _pure_archive_ref(rec.get("doc_no")) or str(rec.get("doc_no") or "")
    try:
        from khafar_offline_archive import prepare_official_offline_record
        logo = ""
        try:
            logo = get_traffic_logo_b64()
        except Exception:
            logo = ""
        rec = prepare_official_offline_record(rec, logo)
    except Exception:
        rec["legal_text"] = ""
        rec["archived_html"] = ""
    return rec


def _find_offline_archive_row(offline_id: str = "", old_doc_no: str = "", new_doc_no: str = "", form_id: str = "") -> int:
    conn = db_connect()
    try:
        if offline_id:
            row = conn.execute(
                "SELECT id FROM records WHERE fields_json LIKE ? ORDER BY id DESC LIMIT 1",
                (f"%{offline_id}%",),
            ).fetchone()
            if row:
                return int(row[0])
        return 0
    except Exception:
        return 0
    finally:
        conn.close()


def _persist_official_offline_record(rec_id: int, rec: dict) -> bool:
    if not rec_id or not isinstance(rec, dict):
        return False
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
    conn = db_connect()
    try:
        conn.execute(
            """
            UPDATE records SET
                doc_no=?, form_id=?, form_title=?, category=?, party_name=?, party_id=?, plate_no=?,
                gps_coords=?, created_at=?, fields_json=?, legal_text=?, citizen_stamp_b64=?,
                citizen_auth_mode=?, officer_stamp_b64=?, attachment_b64=?, officer_full=?,
                duty_full=?, dept_name=?, verify_hash=?, officer_auth_mode=?, duty_auth_mode=?,
                duty_stamp_b64=?, signatures_json=?, archived_html=?
            WHERE id=?
            """,
            (
                rec.get("doc_no") or "",
                rec.get("form_id") or "",
                rec.get("form_title") or "",
                rec.get("category") or "",
                rec.get("party_name") or "",
                rec.get("party_id") or "",
                rec.get("plate_no") or "",
                rec.get("gps_coords") or "",
                rec.get("created_at") or "",
                json.dumps(fields, ensure_ascii=False),
                rec.get("legal_text") or "",
                rec.get("citizen_stamp_b64") or "",
                rec.get("citizen_auth_mode") or "",
                rec.get("officer_stamp_b64") or "",
                rec.get("attachment_b64") or "",
                rec.get("officer_full") or "",
                rec.get("duty_full") or "",
                rec.get("dept_name") or "",
                rec.get("verify_hash") or "",
                rec.get("officer_auth_mode") or "",
                rec.get("duty_auth_mode") or "",
                rec.get("duty_stamp_b64") or "",
                rec.get("signatures_json") or "{}",
                rec.get("archived_html") or "",
                int(rec_id),
            ),
        )
        conn.commit()
    except Exception:
        return False
    finally:
        conn.close()
    cloud = khafar_cloud_vault.push_record_now(
        int(rec_id),
        str(rec.get("doc_no") or ""),
        str(rec.get("created_at") or ""),
    )
    try:
        st.cache_data.clear()
    except Exception:
        pass
    _clear_archive_count_caches(clear_all_data=True)
    _remember_archive_save_result(
        {
            "ok": bool(isinstance(cloud, dict) and cloud.get("ok")),
            "error": "" if (isinstance(cloud, dict) and cloud.get("ok")) else str((cloud or {}).get("error") or "فشل الرفع إلى الخزنة السحابية"),
            "total_count": _archive_total_count_now(),
            "local_ok": True,
            "cloud_ok": bool(isinstance(cloud, dict) and cloud.get("ok")),
            "record_id": int(rec_id or 0),
            "doc_no": str(rec.get("doc_no") or ""),
        }
    )
    return bool(isinstance(cloud, dict) and cloud.get("ok"))


def _upgrade_offline_archive_record(record: dict | None) -> dict | None:
    if not isinstance(record, dict):
        return record
    try:
        from khafar_offline_archive import is_offline_archive_record, prepare_official_offline_record
    except Exception:
        return record
    record = _bind_offline_officer_identity(record)
    if not is_offline_archive_record(record):
        return record
    try:
        logo = get_traffic_logo_b64()
    except Exception:
        logo = ""
    try:
        upgraded = prepare_official_offline_record(record, logo)
    except Exception:
        return record
    rec_id = int(record.get("id") or 0)
    saved_doc_no = str(record.get("doc_no") or "").strip()
    if saved_doc_no:
        upgraded["doc_no"] = saved_doc_no
    if rec_id:
        _persist_official_offline_record(rec_id, upgraded)
        upgraded["id"] = rec_id
        if saved_doc_no:
            upgraded["doc_no"] = saved_doc_no
    return upgraded


def _upgrade_offline_archive_list() -> bool:
    conn = db_connect()
    changed = False
    try:
        rows = conn.execute(
            """
            SELECT id FROM records
            WHERE doc_no LIKE 'KH-OFF%'
               OR fields_json LIKE '%mountain_field_mode%'
               OR legal_text LIKE '%وضع الميدان الجبلي%'
               OR legal_text LIKE '%تُزامن لاحقاً%'
               OR archived_html LIKE '%وضع الميدان الجبلي%'
            ORDER BY id DESC
            """
        ).fetchall()
        ids = [int(r[0]) for r in rows]
    except Exception:
        ids = []
    finally:
        conn.close()
    for rec_id in ids:
        full = get_record_by_id(rec_id)
        if isinstance(full, dict):
            upgraded = _upgrade_offline_archive_record(full)
            if isinstance(upgraded, dict):
                changed = True
    return changed


def _import_pending_offline_records(records: list, device_hash: str) -> list[str]:
    imported: list[str] = []
    for raw in records or []:
        if not isinstance(raw, dict):
            continue
        rec_id = str(raw.get("id") or "").strip()
        rec = _offline_record_to_archive(raw)
        try:
            existing_id = _find_offline_archive_row(
                rec_id,
                str(raw.get("doc_no") or ""),
                str(rec.get("doc_no") or ""),
                str(rec.get("form_id") or ""),
            )
            if existing_id:
                full = get_record_by_id(existing_id) or rec
                upgraded = _upgrade_offline_archive_record({**full, **rec, "id": existing_id})
                if rec_id and upgraded:
                    imported.append(rec_id)
                continue
            _off_save = save_archive_record_now(rec, device_hash)
            if _off_save.get("local_ok") and rec_id:
                imported.append(rec_id)
        except Exception:
            _ARCHIVE_LOG.warning("offline archive import row failed", exc_info=True)
            continue
    return imported


def _ensure_offline_static_page() -> str:
    """انشر واجهة الميدان المحلية لمسار ثابت يفتحه المتصفح العادي."""
    src = Path(__file__).resolve().parent / "android-apk" / "app" / "src" / "main" / "assets" / "offline_maydan.html"
    dst_dir = Path(__file__).resolve().parent / "static"
    dst = dst_dir / "offline_maydan.html"
    try:
        dst_dir.mkdir(parents=True, exist_ok=True)
        if src.is_file() and (
            (not dst.is_file())
            or dst.stat().st_mtime < src.stat().st_mtime
            or dst.stat().st_size != src.stat().st_size
        ):
            dst.write_bytes(src.read_bytes())
    except Exception:
        pass
    return "/app/static/offline_maydan.html"


def render_mountain_offline_sync_bar() -> None:
    """شريط شاشة فقط لفتح وضع عدم توفر الإنترنت داخل التطبيق أو المتصفح العادي."""
    if not _running_inside_android_apk():
        mountain_cols = st.columns([2.2, 1.3])
        with mountain_cols[1]:
            if st.button("📵 وضع عدم توفر إنترنت", key="kh_open_mountain_mode_browser", width="stretch"):
                st.session_state["_kh_open_offline_browser"] = True
        if st.session_state.get("_kh_open_offline_browser"):
            offline_url = _ensure_offline_static_page()
            st.link_button("فتح واجهة الميدان دون إنترنت", offline_url, width="stretch")
            st.caption("تعمل هذه الواجهة في المتصفح العادي وتحفظ المحاضر محلياً إلى حين عودة الاتصال.")
        return
    st.markdown(
        """
<style>
@media screen {
  .khafar-offline-sync-bar {
    direction: rtl; text-align: right; background: #FFFBEB; color: #1E3A5F;
    border: 1.5px solid #C5A059; border-radius: 12px; padding: 10px 12px;
    margin: 8px 0 12px 0; font-weight: 800;
  }
}
</style>
""",
        unsafe_allow_html=True,
    )
    try:
        from khafar_offline_sync import offline_sync
    except Exception:
        return
    mark_ids = list(st.session_state.get("_kh_offline_mark_ids") or [])
    mark_nonce = int(st.session_state.get("_kh_offline_mark_nonce") or 0)
    payload = offline_sync(mark_ids=mark_ids, mark_nonce=mark_nonce, key="khafar_offline_sync_apk")
    if mark_ids and isinstance(payload, dict) and payload.get("marked"):
        st.session_state["_kh_offline_mark_ids"] = []
    records = []
    pending_count = 0
    if isinstance(payload, dict) and payload.get("ready"):
        records = payload.get("records") if isinstance(payload.get("records"), list) else []
        pending_count = int(payload.get("pending_count") or len(records) or 0)
        st.session_state["_kh_offline_pending_cache"] = records
    else:
        records = list(st.session_state.get("_kh_offline_pending_cache") or [])
        pending_count = len(records)
    mountain_cols = st.columns([2.2, 1.3])
    with mountain_cols[1]:
        if st.button("📵 وضع عدم توفر إنترنت", key="kh_open_mountain_mode", width="stretch"):
            st.html(
                """
<script>
(function(){
  function bridge(){
    try { if (window.KhafarAndroid && KhafarAndroid.openMountainFieldMode) return window.KhafarAndroid; } catch(e0) {}
    try { if (window.parent && window.parent.KhafarAndroid) return window.parent.KhafarAndroid; } catch(e1) {}
    try { if (window.top && window.top.KhafarAndroid) return window.top.KhafarAndroid; } catch(e2) {}
    return null;
  }
  var host = bridge();
  if (host && host.openMountainFieldMode) host.openMountainFieldMode();
})();
</script>
""",
                unsafe_allow_javascript=True,
            )
    with mountain_cols[0]:
        if pending_count > 0:
            st.markdown(
                f'<div class="khafar-offline-sync-bar">توجد {pending_count} محاضر ميدانية محفوظة بانتظار المزامنة مع الأرشيف الرسمي.</div>',
                unsafe_allow_html=True,
            )
    if pending_count > 0 and st.button("مزامنة محاضر الميدان الآن", key="kh_sync_offline_records", type="primary", use_container_width=True):
        _, hash_now = ensure_device_identity(allow_new=True)
        imported = _import_pending_offline_records(records, DEVICE_HASH or hash_now or "KHAFAR-LOCAL")
        if imported:
            st.session_state["_kh_offline_mark_ids"] = imported
            st.session_state["_kh_offline_mark_nonce"] = int(st.session_state.get("_kh_offline_mark_nonce") or 0) + 1
            st.success(f"تمت مزامنة {len(imported)} محضراً إلى الأرشيف الرسمي والسحابة.")
            safe_rerun()
        else:
            st.error("تعذرت مزامنة المحاضر المعلّقة. أعد المحاولة بعد اكتمال الاتصال.")


st.markdown('<div class="khafar-nav-capsule khafar-nav-row"></div>', unsafe_allow_html=True)
nav_cols = st.columns(4)
nav_items = [
    ("النماذج الميدانية", "📋 النماذج"),
    ("الأرشيف المحلي", f"📁 الأرشيف ({archive_count})"),
    ("الإحصائيات", "📊 الإحصائيات"),
    ("الإعدادات والبصمة", "⚙️ الإعدادات"),
]
for idx, (tab_key, tab_label) in enumerate(nav_items):
    with nav_cols[idx]:
        is_active = st.session_state.nav_tab == tab_key
        if st.button(
            tab_label,
            key=f"nav_btn_{tab_key}",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state.nav_tab = tab_key
            if tab_key != "النماذج الميدانية":
                st.session_state.opened_form_id = None
                rotate_doc_sig_nonce(clear_party_sigs=True)
                purge_closed_form_runtime()
            safe_rerun()

try:
    _khafar_ensure_fresh_module("khafar_draft_shield")
    import khafar_draft_shield as _khafar_draft_shield_sync
    _shield_nav = str(st.session_state.get("nav_tab") or "")
    _shield_gate = str(st.session_state.get("field_forms_gate") or "")
    _shield_opened = st.session_state.get("opened_form_id")
    _shield_title = ""
    if _shield_opened:
        _shield_fid = _normalize_opened_form_id(_shield_opened)
        _shield_def = _lookup_traffic_form(_shield_fid) or {}
        _shield_title = str(_shield_def.get("title") or _shield_fid)
    _shield_tool = str(st.session_state.get("_sff_active_tool") or "")
    _shield_tool_title = ""
    if _shield_tool:
        try:
            from sair_field_forms import SAIR_TOOLS as _SHIELD_SAIR_TOOLS
            for _tk, _tl in _SHIELD_SAIR_TOOLS:
                if _tk == _shield_tool:
                    _shield_tool_title = str(_tl)
                    break
        except Exception:
            _shield_tool_title = _shield_tool
    _shield_form, _shield_gate_now, _shield_capture = _khafar_draft_shield_sync.resolve_field_gate_context(
        nav_tab=_shield_nav,
        gate=_shield_gate,
        opened_form_id=str(_shield_opened or "") or None,
        form_title=_shield_title,
        sair_tool=_shield_tool,
        sair_tool_title=_shield_tool_title,
    )
    _shield_sync_done = _khafar_draft_shield_sync.sync_draft_shield_context(
        form_name=_shield_form,
        gate=_shield_gate_now,
        capture=_shield_capture,
    )
    del _shield_sync_done
except Exception:
    pass

try:
    render_mountain_offline_sync_bar()
except Exception:
    pass

_kh_mem_ctx = "|".join(
    [
        str(st.session_state.get("nav_tab") or ""),
        str(st.session_state.get("opened_form_id") or ""),
        str(st.session_state.get("field_forms_gate") or ""),
        str(st.session_state.get("_sff_active_tool") or ""),
        str(st.session_state.get("forms_category_tab") or ""),
    ]
)
_kh_mem_prev = st.session_state.get("_kh_mem_ctx")
if _kh_mem_prev is not None and str(_kh_mem_prev) != _kh_mem_ctx:
    purge_closed_form_runtime()
st.session_state["_kh_mem_ctx"] = _kh_mem_ctx

def _plain_html_text(fragment: str) -> str:
    text = re.sub(r"(?is)<script\b[^>]*>.*?</script>", " ", fragment or "")
    text = re.sub(r"(?is)<style\b[^>]*>.*?</style>", " ", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _match_recovered_form(title: str) -> tuple[str, str, str]:
    _ensure_takmeel_forms_registered()
    needle = re.sub(r"\s+", " ", str(title or "")).strip()
    if needle:
        for fid, fdef in TRAFFIC_FORMS.items():
            candidates = (
                str(fdef.get("official_title") or "").strip(),
                str(fdef.get("title") or "").strip(),
            )
            for cand in candidates:
                if cand and (needle == cand or cand in needle or needle in cand):
                    return fid, cand, str(fdef.get("category") or "إقرار")
        if "ساهر" in needle or "رصد آلي" in needle:
            return SAIR_FORM_ID, needle, "السير"
        if needle.startswith("محضر") or "سير" in needle:
            return "sair_recovered", needle, "السير"
    return "recovered_html", needle or "وثيقة مستردة", "إقرار"


def _extract_archived_html_meta(raw_html: str, filename: str = "") -> dict:
    src = raw_html or ""
    plain = _plain_html_text(src)
    doc_no = ""
    matched = re.search(r"الرقم المرجعي\s*[:：]\s*([A-Za-z0-9][A-Za-z0-9._\-]{2,})", plain)
    if not matched:
        matched = re.search(r"رقم الحالة\s*[:：]\s*([0-9A-Za-z\u0660-\u0669][0-9A-Za-z\u0660-\u0669./_\-]{1,})", plain)
    if not matched:
        matched = re.search(r"\b((?:KH|SAIR)-[A-Za-z0-9\-]+)\b", plain)
    if matched:
        doc_no = matched.group(1).strip()
    if not doc_no:
        stem = os.path.splitext(os.path.basename(filename or ""))[0].strip()
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-]{2,}", stem):
            doc_no = stem
    created = ""
    matched = re.search(
        r"التاريخ والوقت\s*[:：]\s*(\d{4}/\d{2}/\d{2}(?:\s*-\s*\d{2}:\d{2}(?::\d{2})?)?)",
        plain,
    )
    if matched:
        created = re.sub(r"\s+", " ", matched.group(1)).strip()
    title = ""
    matched = re.search(r'(?is)class=["\']doc-banner["\'][^>]*>(.*?)</div>', src)
    if not matched:
        matched = re.search(r'(?is)class=["\']report-main-title["\'][^>]*>(.*?)</div>', src)
    if matched:
        title = _plain_html_text(matched.group(1))
    if not title:
        matched = re.search(r"(?is)<title>(.*?)</title>", src)
        if matched:
            title = _plain_html_text(matched.group(1))
            if doc_no and title.startswith(doc_no):
                title = title[len(doc_no):].lstrip(" -–—:")
    party_name = party_id = plate_no = ""
    pairs = re.findall(
        r"(?is)<td[^>]*class=['\"][^'\"]*\blbl\b[^'\"]*['\"][^>]*>(.*?)</td>\s*<td[^>]*class=['\"][^'\"]*\bval\b[^'\"]*['\"][^>]*>(.*?)</td>",
        src,
    )
    for lab, val in pairs:
        lab_t = _plain_html_text(lab)
        val_t = _plain_html_text(val)
        if not val_t or val_t in ("-", "—", "غير محدد"):
            continue
        if not party_name and "اسم" in lab_t and "مناوب" not in lab_t and "مدير" not in lab_t:
            party_name = val_t[:180]
        if not party_id and ("هوية" in lab_t or "إقامة" in lab_t):
            party_id = val_t[:40]
        if not plate_no and "لوحة" in lab_t:
            plate_no = val_t[:40]
    fid, matched_title, cat = _match_recovered_form(title)
    return {
        "doc_no": doc_no,
        "created_at": created,
        "form_title": matched_title or title or "وثيقة مستردة",
        "form_id": fid,
        "category": cat,
        "party_name": party_name,
        "party_id": party_id,
        "plate_no": plate_no,
    }


def _doc_no_exists(doc_no: str) -> bool:
    ref = str(doc_no or "").strip()
    if not ref:
        return False
    init_db()
    conn = db_connect()
    try:
        row = conn.execute("SELECT 1 FROM records WHERE doc_no=? LIMIT 1", (ref,)).fetchone()
        return bool(row)
    finally:
        conn.close()


def _smart_merge_archived_html(meta: dict, html_doc: str, device_hash: str) -> str:
    """أدرج HTML محفوظاً أو أكمل حقلاً فارغاً دون تكرار الرقم المرجعي ودون إعادة بناء A4."""
    doc_no = str(meta.get("doc_no") or "").strip()
    if not doc_no or not str(html_doc or "").strip():
        return "invalid"
    init_db()
    conn = db_connect()
    try:
        row = conn.execute(
            "SELECT id, archived_html FROM records WHERE doc_no=? ORDER BY id DESC LIMIT 1",
            (doc_no,),
        ).fetchone()
        if row:
            html_len = len(str(row[1] or "").strip())
            if html_len <= 80:
                try:
                    khafar_cloud_vault._ensure_archive_media(conn)
                    media_row = conn.execute(
                        "SELECT length(payload) FROM archive_media WHERE record_id=? AND slot='archived_html' LIMIT 1",
                        (int(row[0]),),
                    ).fetchone()
                    html_len = max(html_len, int((media_row[0] if media_row else 0) or 0))
                except Exception:
                    pass
            if html_len > 80:
                return "skipped"
            conn.execute(
                """
                UPDATE records SET
                    archived_html=?,
                    party_name=CASE WHEN TRIM(COALESCE(party_name,'')) IN ('', '-', 'غير محدد') THEN ? ELSE party_name END,
                    party_id=CASE WHEN TRIM(COALESCE(party_id,'')) IN ('', '-') THEN ? ELSE party_id END,
                    plate_no=CASE WHEN TRIM(COALESCE(plate_no,'')) IN ('', '-') THEN ? ELSE plate_no END,
                    form_title=CASE WHEN TRIM(COALESCE(form_title,'')) IN ('', 'وثيقة') THEN ? ELSE form_title END,
                    created_at=CASE WHEN TRIM(COALESCE(created_at,''))='' THEN ? ELSE created_at END,
                    form_id=CASE WHEN TRIM(COALESCE(form_id,'')) IN ('', 'recovered_html') THEN ? ELSE form_id END,
                    category=CASE WHEN TRIM(COALESCE(category,''))='' THEN ? ELSE category END
                WHERE id=?
                """,
                (
                    html_doc,
                    meta.get("party_name") or "",
                    meta.get("party_id") or "",
                    meta.get("plate_no") or "",
                    meta.get("form_title") or "وثيقة مستردة",
                    meta.get("created_at") or "",
                    meta.get("form_id") or "recovered_html",
                    meta.get("category") or "إقرار",
                    row[0],
                ),
            )
            conn.commit()
            try:
                khafar_cloud_vault.spill_record_heavy(conn, int(row[0]))
                conn.commit()
            except Exception:
                pass
            return "updated"
        fields = {
            "party_name": meta.get("party_name") or "",
            "party_id": meta.get("party_id") or "",
            "plate_no": meta.get("plate_no") or "",
            "recovered_from": "html",
        }
        conn.execute(
            """
            INSERT INTO records (
                doc_no, form_id, form_title, category, party_name, party_id, plate_no,
                gps_coords, created_at, fields_json, legal_text, citizen_stamp_b64,
                citizen_auth_mode, officer_stamp_b64, attachment_b64, officer_full,
                duty_full, dept_name, verify_hash, officer_auth_mode, duty_auth_mode,
                duty_stamp_b64, receiver_name, receiver_role, device_hash,
                signatures_json, archived_html
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_no,
                meta.get("form_id") or "recovered_html",
                meta.get("form_title") or "وثيقة مستردة",
                meta.get("category") or "إقرار",
                meta.get("party_name") or "غير محدد",
                meta.get("party_id") or "-",
                meta.get("plate_no") or "-",
                "بانتظار رصد الموقع",
                meta.get("created_at") or "",
                json.dumps(fields, ensure_ascii=False),
                "",
                "",
                "استيراد HTML محفوظ",
                "",
                "",
                "",
                "",
                "قسم مرور العارضة",
                "",
                "",
                "",
                "",
                "",
                "",
                device_hash or "",
                "{}",
                html_doc,
            ),
        )
        conn.commit()
        try:
            new_id = int((conn.execute("SELECT last_insert_rowid()").fetchone() or [0])[0] or 0)
            if new_id:
                khafar_cloud_vault.spill_record_heavy(conn, new_id)
                conn.commit()
        except Exception:
            pass
        return "inserted"
    finally:
        conn.close()


def _settings_recovery_catalog() -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    accidents: list[tuple[str, str, str]] = []
    for fid, fdef in TRAFFIC_FORMS.items():
        title = str(fdef.get("title") or fid).strip()
        cat = str(fdef.get("category") or "إقرار").strip() or "إقرار"
        accidents.append((fid, title, cat))
    sair_items: list[tuple[str, str, str]] = []
    try:
        from sair_field_forms import SAIR_TOOLS
        for key, label in SAIR_TOOLS:
            label = str(label or key).strip()
            form_id = SAIR_FORM_ID if key == "orig_sair" else f"sair_{key}"
            sair_items.append((form_id, label, "السير"))
    except Exception:
        sair_items.append((SAIR_FORM_ID, "محضر إثبات مخالفة رصد آلي متنقل (ساهر)", "السير"))
    return accidents, sair_items


def _compress_retro_paper(uploaded) -> tuple[str, str]:
    """اضغط صورة الأصل الورقي إلى JPEG بأبعاد آمنة للذاكرة."""
    import gc
    processed, err = process_uploaded_attachment_with_status(uploaded, purpose="attachment", existing_count=0)
    if not processed:
        return "", err or "تعذرت قراءة الصورة."
    if str(processed.get("kind") or "") == "pdf":
        return "", "أرفق صورة الورقة الموقعة (وليس PDF)."
    raw = b""
    try:
        raw = base64.b64decode(processed.get("b64") or "")
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        rgb = img.convert("RGB")
        if max(rgb.size) > 1400:
            rgb.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=85, optimize=True)
        out = base64.b64encode(buf.getvalue()).decode("ascii")
        return out, ""
    except Exception:
        return "", "تعذر ضغط صورة الورقة."
    finally:
        raw = b""
        gc.collect()


# =====================================================================
# القسم الأول: النماذج الميدانية (18 نموذجاً)
# =====================================================================
if st.session_state.nav_tab == "النماذج الميدانية":
    _ = _render_archive_save_notice()

    if st.session_state.opened_form_id is None:
        if st.session_state.pop("_unknown_form_redirect", None):
            st.warning("تعذّر فتح النموذج المطلوب، وتمت إعادتك إلى قائمة النماذج.")
        if not st.session_state.get("_kh_home_runtime_clean"):
            purge_closed_form_runtime()
            st.session_state["_kh_home_runtime_clean"] = True
        _gate = str(st.session_state.get("field_forms_gate") or "")
        if _gate not in ("الحوادث", "السير"):
            _cat_now = str(st.session_state.get("forms_category_tab") or "")
            if "السير" in _cat_now or CATEGORY_TAB_MAP.get(_cat_now) == "السير":
                _gate = "السير"
                st.session_state.field_forms_gate = "السير"
        if _gate not in ("الحوادث", "السير"):
            with st.container(key="khafar_field_gates"):
                st.markdown(
                    '<div class="khafar-field-gates-title">اختر الوحدة</div>',
                    unsafe_allow_html=True,
                )
                gate_acc, gate_sair = st.columns(2)
                with gate_acc:
                    if st.button("🚔 وحدة الحوادث", key="field_gate_accidents", type="primary", use_container_width=True):
                        st.session_state.field_forms_gate = "الحوادث"
                        safe_rerun()
                with gate_sair:
                    if st.button("🚦 وحدة السير", key="field_gate_sair", type="primary", use_container_width=True):
                        st.session_state.field_forms_gate = "السير"
                        st.session_state["_sff_active_tool"] = None
                        safe_rerun()
        else:
            back_col, _gate_title_col = st.columns([1.35, 2.65])
            with back_col:
                with st.container(key="khafar_field_gate_back"):
                    if st.button("↩️ رجوع إلى البوابتين", key="field_gate_back", use_container_width=True):
                        st.session_state.field_forms_gate = ""
                        safe_rerun()
            with _gate_title_col:
                _gate_title = "🚔 وحدة الحوادث" if _gate == "الحوادث" else "🚦 وحدة السير"
                st.markdown(
                    f'<div class="khafar-field-gates-title" style="margin-top:10px;">{_gate_title}</div>',
                    unsafe_allow_html=True,
                )
            if _gate == "السير":
                _ensure_archive_savers_registered()
                if not logo_b64_global:
                    logo_b64_global = get_traffic_logo_b64()
                _load_sair_module().render_sair_section(logo_b64_global, shift, DEVICE_HASH)
                _ = _render_archive_save_banner()
            else:
                _ensure_takmeel_forms_registered()
                forms_quick_q = st.text_input(
                    "بحث سريع في النماذج",
                    key="forms_quick_search",
                    placeholder="🔍 بحث سريع في النماذج (مثال: كفالة، حجز، سموم، مصاب)...",
                    label_visibility="collapsed",
                )
                if (forms_quick_q or "").strip():
                    st.caption("نتائج البحث عبر جميع أقسام الحوادث")
                    render_compact_form_buttons(None, primary=False, search_q=forms_quick_q)
                else:
                    _accident_labels = [lbl for lbl, val in CATEGORY_TAB_MAP.items() if val != "السير"]
                    _tab_wanted = str(st.session_state.get("forms_category_tab") or "")
                    if _tab_wanted not in _accident_labels:
                        _tab_wanted = _accident_labels[0]
                    if st.session_state.get("forms_category_tabs") != _tab_wanted:
                        st.session_state.forms_category_tabs = _tab_wanted
                    tab_decl, tab_min, tab_med, tab_tak = st.tabs(
                        _accident_labels,
                        default=_tab_wanted,
                        key="forms_category_tabs",
                        on_change="rerun",
                    )
                    st.session_state.forms_category_tab = str(
                        st.session_state.get("forms_category_tabs") or _tab_wanted
                    )
                    with tab_decl:
                        render_compact_form_buttons("إقرار", primary=False)
                    with tab_min:
                        render_compact_form_buttons("محضر", primary=False)
                    with tab_med:
                        render_compact_form_buttons("إحالة طبية", primary=False)
                    with tab_tak:
                        render_compact_form_buttons("تكميل", primary=False)

    else:
        fid = _normalize_opened_form_id(st.session_state.opened_form_id)
        if st.session_state.get("_sg_error_form_seen") != fid:
            khafar_secugen.clear_capture_errors()
            st.session_state["_sg_error_form_seen"] = fid
        _ensure_takmeel_forms_registered()

        # عزل وحدات السير والتكميل قبل أي فهرسة لقاموس محاضر الحوادث
        if _is_sair_form_id(fid):
            st.session_state.opened_form_id = None
            st.session_state.field_forms_gate = "السير"
            st.session_state["_kh_home_runtime_clean"] = False
            _ensure_archive_savers_registered()
            if not logo_b64_global:
                logo_b64_global = get_traffic_logo_b64()
            _load_sair_module().render_sair_section(logo_b64_global, shift, DEVICE_HASH)
            _ = _render_archive_save_banner()
            st.stop()

        form_def = _lookup_traffic_form(fid)
        if _is_takmeel_form_id(fid):
            if not form_def:
                form_def = (_load_takmeel_module().TAKMEEL_FORMS.get(fid) or {})
            if not form_def:
                _redirect_unknown_form_to_catalog(gate="الحوادث")
            if st.session_state.pop("_recall_flash_ok", None):
                st.success(
                    "✅ تم استدعاء بيانات الوثيقة من الأرشيف — يمكنك الآن تعديل الحقول واعتمادها كسجل جديد"
                )
                components.html(
                    "<script>try{window.parent.scrollTo(0,0);}catch(e){try{window.scrollTo(0,0);}catch(e2){}}</script>",
                    height=0,
                )
            top_bar1, top_bar2 = st.columns([1.2, 2.8])
            with top_bar1:
                if st.button("↩️ العودة للنماذج", use_container_width=True, key="tak_back"):
                    _return_to_forms_catalog()
            with top_bar2:
                st.markdown(
                    f"<div class='badge-tak' style='display:inline-block;margin-top:8px'>"
                    f"📊 التكميل · {html.escape(str(form_def.get('title') or fid))}</div>",
                    unsafe_allow_html=True,
                )
            _cached_init_takmeel_db()
            _ensure_archive_savers_registered()
            if not logo_b64_global:
                logo_b64_global = get_traffic_logo_b64()
            _load_takmeel_module().render_takmeel_form(fid, logo_b64_global, shift)
            _ = _render_archive_save_banner()
        elif not form_def:
            _redirect_unknown_form_to_catalog(gate="الحوادث")
        elif fid == "min_patrol_breakdown":
            if st.session_state.pop("_recall_flash_ok", None):
                st.success(
                    "✅ تم استدعاء بيانات الوثيقة من الأرشيف — يمكنك الآن تعديل الحقول واعتمادها كسجل جديد"
                )
                components.html(
                    "<script>try{window.parent.scrollTo(0,0);}catch(e){try{window.scrollTo(0,0);}catch(e2){}}</script>",
                    height=0,
                )
            top_bar1, top_bar2 = st.columns([1.2, 2.8])
            with top_bar1:
                if st.button("↩️ العودة للنماذج", use_container_width=True, key="pb_acc_back"):
                    _return_to_forms_catalog()
            with top_bar2:
                st.markdown(
                    f"<div class='badge-gold' style='display:inline-block;margin-top:8px'>"
                    f"🚓 محضر · {html.escape(form_def['title'])}</div>",
                    unsafe_allow_html=True,
                )
            import khafar_patrol_breakdown as _kpb
            _def_nm = str(st.session_state.get("officer_full_override") or shift.get("officer_name") or "").strip()
            _def_rk = str(shift.get("officer_rank") or "").strip()
            _kpb.render_patrol_breakdown_ui(
                unit_kind="accidents",
                def_off_name=_def_nm,
                def_off_rank=_def_rk,
                def_off_id="",
                def_hijri="",
            )
            _ = _render_archive_save_banner()
        elif fid == "letter_body_release":
            top_bar1, top_bar2 = st.columns([1.2, 2.8])
            with top_bar1:
                if st.button("↩️ العودة للنماذج", key="body_release_acc_back", width="stretch"):
                    _return_to_forms_catalog()
            with top_bar2:
                st.markdown(
                    f"<div class='badge-gold' style='display:inline-block;margin-top:8px'>"
                    f"📜 خطاب · {html.escape(form_def['title'])}</div>",
                    unsafe_allow_html=True,
                )
            import khafar_body_release as _kbr
            _def_nm = str(st.session_state.get("officer_full_override") or shift.get("officer_name") or "").strip()
            _def_rk = str(shift.get("officer_rank") or "").strip()
            _kbr.render_body_release_ui(
                def_off_name=_def_nm,
                def_off_rank=_def_rk,
                def_hijri="",
            )
            _ = _render_archive_save_banner()
        elif fid == "decl_review_visit":
            top_bar1, top_bar2 = st.columns([1.2, 2.8])
            with top_bar1:
                if st.button("↩️ العودة للنماذج", key="review_decl_acc_back", width="stretch"):
                    _return_to_forms_catalog()
            with top_bar2:
                st.markdown(
                    f"<div class='badge-gold' style='display:inline-block;margin-top:8px'>"
                    f"📝 إقرار · {html.escape(form_def['title'])}</div>",
                    unsafe_allow_html=True,
                )
            import khafar_review_decl as _krd
            _def_nm = str(st.session_state.get("officer_full_override") or shift.get("officer_name") or "").strip()
            _def_rk = str(shift.get("officer_rank") or "").strip()
            _krd.render_review_decl_ui(
                unit_kind="accidents",
                def_off_name=_def_nm,
                def_off_rank=_def_rk,
                def_off_id="",
                def_hijri="",
            )
            _ = _render_archive_save_banner()
        else:
            ensure_doc_sig_nonce()
            inject_party_sig_storage_cleanup()
            st.session_state["_khafar_draft_form"] = str(fid)
            # قيم ابتدائية آمنة قبل أي استخدام (النماذج بلا رقم مرجعي لا تدخل بلوك المزامنة)
            is_med_form = form_def.get("category") == "إحالة طبية"
            is_officer_led = _form_is_officer_led_archive(fid, form_def)
            _typed_ref = ""
            _norm_ref = ""
            med_ref_missing = False
            effective_locked = bool(st.session_state.citizen_locked)
            if st.session_state.pop("_recall_flash_ok", None):
                st.success(
                    "✅ تم استدعاء بيانات الوثيقة من الأرشيف — يمكنك الآن تعديل الحقول واعتمادها كسجل جديد"
                )
                components.html(
                    "<script>try{window.parent.scrollTo(0,0);}catch(e){try{window.scrollTo(0,0);}catch(e2){}}</script>",
                    height=0,
                )
            if st.session_state.pop("_recall_flash_err", None):
                st.warning("تعذّر تحديد نموذج السجل المستدعى من الأرشيف.")
            pending_prefill = st.session_state.pop("pending_form_prefill", None)
            if pending_prefill and pending_prefill.get("form_id") == fid:
                prefix = f"inp_{fid}_"
                for state_key in list(st.session_state.keys()):
                    if str(state_key).startswith(prefix):
                        del st.session_state[state_key]
                for key, value in (pending_prefill.get("values") or {}).items():
                    if value:
                        st.session_state[f"inp_{fid}_{key}"] = value
                pref_ref = normalize_western_digits(
                    str((pending_prefill.get("values") or {}).get("incident_no") or "").strip()
                )
                if pref_ref and form_uses_reference_number(form_def, fid):
                    st.session_state[f"manual_ref_inp_{fid}"] = pref_ref
                    st.session_state.manual_ref_no = pref_ref
                    st.session_state.doc_no = pref_ref
            cat_badge_cls = {"إقرار": "green", "محضر": "gold", "إحالة طبية": "med", "تكميل": "tak"}.get(form_def["category"], "green")

            if officer_name_needs_setup(shift):
                warn_c1, warn_c2 = st.columns([3.2, 1.4])
                with warn_c1:
                    st.markdown(
                        "<div style='background:#FFFBEB;border:1.5px solid #B45309;border-radius:10px;"
                        "padding:10px 12px;color:#1F2937;font-weight:800;margin:4px 0 8px 0;'>"
                        "⚠️ لم يُسجَّل اسم مستلم الخفر المناوب — سجّل الاسم والتوقيع قبل الطباعة لتجنب وثائق ناقصة."
                        "</div>",
                        unsafe_allow_html=True,
                    )
                with warn_c2:
                    if st.button("⚙️ تسجيل اسم وتوقيع المناوب الآن", use_container_width=True, key=f"goto_duty_setup_{fid}"):
                        st.session_state.nav_tab = "الإعدادات والبصمة"
                        st.session_state.settings_main = "sign"
                        st.session_state.opened_form_id = None
                        purge_closed_form_runtime()
                        safe_rerun()

            top_bar1, top_bar2, top_bar3, top_bar4 = st.columns([1.15, 1.25, 1.2, 1.4])
            with top_bar1:
                if st.button("↩️ العودة للنماذج", use_container_width=True):
                    _return_to_forms_catalog()
            with top_bar4:
                if st.button(
                    "📋 تعبئة بيانات آخر حادث بالجلسة",
                    use_container_width=True,
                    disabled=st.session_state.citizen_locked or not st.session_state.get("_last_incident_meta"),
                    key=f"fill_last_incident_{fid}",
                ):
                    n = apply_last_incident_meta(fid, form_def)
                    if n:
                        st.success("تم تعبئة بيانات آخر حادث مشترك في الجلسة.")
                        safe_rerun()
                    else:
                        st.warning("لا توجد بيانات حادث مشتركة محفوظة في هذه الجلسة بعد.")
            with top_bar2:
                if st.button("⚡ تعبئة بيانات تجريبية فورية", type="primary", use_container_width=True, disabled=st.session_state.citizen_locked):
                    rotate_doc_sig_nonce(clear_party_sigs=True)
                    apply_demo_fill_to_open_form(fid, form_def)
                    if form_uses_reference_number(form_def, fid):
                        primary_ref = form_primary_ref_field_key(form_def)
                        sample_ref = str(st.session_state.get(f"inp_{fid}_{primary_ref}") or "")
                        if not sample_ref:
                            for fld in form_def["fields"]:
                                if fld.get("key") == primary_ref:
                                    sample_ref = str(fld.get("sample") or "")
                                    break
                        sample_ref = normalize_western_digits(sample_ref.strip())
                        st.session_state[f"manual_ref_inp_{fid}"] = sample_ref
                        st.session_state.manual_ref_no = sample_ref
                        if sample_ref:
                            st.session_state.doc_no = sample_ref
                    safe_rerun()
            with top_bar3:
                if st.button("🆕 تفريغ وبدء سجل جديد", use_container_width=True):
                    for fld in form_def["fields"]:
                        wkey = f"inp_{fid}_{fld['key']}"
                        if wkey in st.session_state:
                            del st.session_state[wkey]
                    reset_doc_state()
                    safe_rerun()

            # مزامنة الرقم المرجعي اليدوي قبل عرض الترويسة (مستثنى للنماذج السبعة بلا رقم مرجعي)
            if form_uses_reference_number(form_def, fid):
                _ref_widget_key = f"manual_ref_inp_{fid}"
                # تطبيع معلّق من التشغيل السابق (بدون المساس بمفتاح الودجت بعد إنشائه)
                _pending_norm = st.session_state.pop("_pending_manual_ref_norm", None)
                if (
                    isinstance(_pending_norm, dict)
                    and str(_pending_norm.get("fid") or "") == str(fid)
                    and str(_pending_norm.get("ref") or "").strip()
                ):
                    st.session_state[_ref_widget_key] = normalize_western_digits(
                        str(_pending_norm.get("ref") or "").strip()
                    )
                if _ref_widget_key not in st.session_state:
                    st.session_state[_ref_widget_key] = str(st.session_state.get("manual_ref_no") or "")
                _raw_ref = str(st.session_state.get(_ref_widget_key) or "")
                _norm_ref = normalize_western_digits(_raw_ref.strip())
                if _raw_ref.strip() and _raw_ref != _norm_ref:
                    # قبل إنشاء الودجت فقط — آمن في Streamlit
                    st.session_state[_ref_widget_key] = _norm_ref
                _typed_ref = _norm_ref
                sync_doc_no_with_manual_ref(_norm_ref)

            med_ref_missing = bool(is_med_form and not str(_typed_ref or "").strip())
            effective_locked = bool(st.session_state.citizen_locked or med_ref_missing)
            _hero_ref_label = (
                "إلزامي — بانتظار رقم (تنسيق)"
                if med_ref_missing
                else st.session_state.doc_no
            )
            _hero_kicker = html.escape(
                str(form_def.get("official_title") or "").strip()
                or str(form_def.get("subtitle") or "").strip()
            )

            st.markdown(f"""
            <div class="hero-shift-card khafar-form-header-card" style="padding:16px 20px; margin-top:8px;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div>
                        <span class="badge-{cat_badge_cls} khafar-form-header-badge">قسم مرور العارضة</span>
                        <h3 class="hero-title khafar-form-header-title" style="margin:6px 0 2px 0; font-size:20px;">{form_def['icon']} {_form_display_title(form_def, {k: st.session_state.get(f'inp_{fid}_{k}', '') for k in ('cases_mode', 'injured_count', 'deceased_count', 'party_count')}, fid)}</h3>
                        <div class="hero-eyebrow khafar-form-header-sub" style="font-size:13px;">{_hero_kicker}</div>
                    </div>
                    <div class="hero-meta" style="font-size:12.5px;">
                        الرقم المرجعي: {_hero_ref_label}  |  {st.session_state.doc_time}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if form_uses_reference_number(form_def, fid):
                _ref_label = (
                    "الرقم المرجعي — حقل إلزامي (التواصل مع تنسيق) *"
                    if is_med_form
                    else "رقم مرجعي (إدخال يدوي)"
                )
                _ref_placeholder = (
                    "أدخل الرقم المرجعي المستلم من (تنسيق) لفتح خانات النموذج"
                    if is_med_form
                    else "أدخل الرقم المرجعي الخاص بك"
                )
                st.text_input(
                    _ref_label,
                    key=f"manual_ref_inp_{fid}",
                    placeholder=_ref_placeholder,
                    disabled=st.session_state.citizen_locked,
                    help="يُعتمد هذا الرقم في ترويسة الوثيقة والخطاب والمعاينة والطباعة والأرشيف. تُحوَّل الأرقام العربية تلقائياً إلى إنجليزية.",
                )
                _typed_raw = str(st.session_state.get(f"manual_ref_inp_{fid}") or "")
                _typed_ref = normalize_western_digits(_typed_raw.strip())
                # ممنوع تعديل session_state[مفتاح الودجت] بعد الرسم — يسبب StreamlitAPIException
                if _typed_raw.strip() and _typed_raw != _typed_ref:
                    st.session_state["_pending_manual_ref_norm"] = {"fid": fid, "ref": _typed_ref}
                    sync_doc_no_with_manual_ref(_typed_ref)
                    safe_rerun()
                sync_doc_no_with_manual_ref(_typed_ref)
                med_ref_missing = bool(is_med_form and not str(_typed_ref or "").strip())
                effective_locked = bool(st.session_state.citizen_locked or med_ref_missing)
                if is_med_form:
                    if med_ref_missing:
                        st.markdown(
                            """
                            <div dir="rtl" style="background:linear-gradient(135deg,#3a2e14,#2a2410);border:1.5px solid #d4a853;
                            border-radius:10px;padding:12px 14px;margin:6px 0 10px 0;color:#f3cc7a;font-weight:700;line-height:1.7;">
                            ⚠️ حقل إلزامي — التواصل مع (تنسيق): لا يمكن الكتابة في أي خانة أو استكمال النموذج الطبي إلا بعد إدخال الرقم المرجعي المستلم من (تنسيق).
                            (اضغط Enter أو خارج المربع بعد كتابة الرقم لفتح الحقول فوراً)
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    else:
                        st.success("✅ تم اعتماد الرقم المرجعي من (تنسيق) وتفعيل حقول النموذج.")
                else:
                    st.caption("اتركه فارغاً للإبقاء على الرقم التلقائي للجلسة، أو اكتب رقمك ليُعتمد فوراً في الوثيقة.")

            if st.session_state.citizen_locked:
                lk1, lk2 = st.columns([3.8, 1.2])
                with lk1:
                    st.markdown("""
                    <div class="lock-emerald-banner">
                        🔒 تم قفل جميع الحقول النصية نهائياً لمنع أي تعديل لاحق على الوثيقة الرسمية.
                    </div>
                    """, unsafe_allow_html=True)
                with lk2:
                    if st.button("🔓 فك القفل (يمسح البصمة)", use_container_width=True):
                        st.session_state.citizen_locked = False
                        st.session_state.citizen_stamp_b64 = ""
                        st.session_state.party_stamps = {}
                        st.session_state.live_sig_pads = {}
                        st.session_state.officer_approved = False
                        st.session_state.officer_stamp_b64 = ""
                        st.session_state.officer_auth_mode = "توقيع حي على الشاشة بالإصبع (لمستلم الخفر المناوب)"
                        st.session_state.duty_auth_mode = "ختم المصادقة النظامي لوحدة الحوادث"
                        st.session_state.duty_stamp_b64 = ""
                        safe_rerun()

            current_values = {}
            for _seed_fld in form_def.get("fields") or []:
                _seed_key = str(_seed_fld.get("key") or "")
                if not _seed_key:
                    continue
                _seed_w = f"inp_{fid}_{_seed_key}"
                if _seed_w in st.session_state:
                    current_values[_seed_key] = st.session_state[_seed_w]

            def _label_values_snapshot() -> dict:
                snap = dict(current_values)
                for peek_key in (
                    "cases_mode", "injured_count", "deceased_count", "party_count",
                    "waiver_status", "legal_mode", "other_injured", "other_deceased",
                ):
                    wpeek = f"inp_{fid}_{peek_key}"
                    if peek_key not in snap and wpeek in st.session_state:
                        snap[peek_key] = st.session_state[wpeek]
                return snap

            def render_field(fld):
                wkey = f"inp_{fid}_{fld['key']}"
                locked = effective_locked
                if fld.get("prefill_sample") and wkey not in st.session_state:
                    st.session_state[wkey] = fld.get("sample", "")
                if fld.get("prefill_now") and wkey not in st.session_state:
                    st.session_state[wkey] = now_ksa.strftime("%Y/%m/%d - %H:%M")
                if fld.get("prefill_shift_gps") and wkey not in st.session_state:
                    gps_seed = str((shift or {}).get("default_gps") or "").strip()
                    waiting = gps_seed in ("", "بانتظار رصد الموقع") or "بانتظار" in gps_seed
                    if gps_seed and not waiting and signed_gps_pair(gps_seed):
                        st.session_state[wkey] = gps_seed
                label_now = _field_display_label(fid, fld, _label_values_snapshot())
                if fld["type"] == "multiselect":
                    opts = list(fld.get("options") or [])
                    cur_multi = st.session_state.get(wkey)
                    migrated = migrate_multiselect_value(cur_multi, opts)
                    if wkey not in st.session_state or not isinstance(cur_multi, list) or migrated != list(cur_multi or []):
                        st.session_state[wkey] = migrated
                    return st.multiselect(
                        label_now,
                        options=opts,
                        key=wkey,
                        disabled=locked,
                        placeholder=MULTISELECT_PLACEHOLDER,
                    )
                if fld["type"] == "select":
                    opts = list(fld.get("options") or [])
                    if fld.get("require_choice"):
                        opts = with_placeholder(opts)
                    cur_sel = st.session_state.get(wkey)
                    if isinstance(cur_sel, list):
                        cur_sel = cur_sel[0] if cur_sel else ""
                    mapped_sel = migrate_select_value(cur_sel, opts) if cur_sel not in opts else str(cur_sel)
                    if (wkey not in st.session_state) or (opts and mapped_sel not in opts):
                        if opts:
                            st.session_state[wkey] = mapped_sel if mapped_sel in opts else opts[0]
                    elif mapped_sel and mapped_sel != cur_sel:
                        st.session_state[wkey] = mapped_sel
                    return st.selectbox(label_now, options=opts, key=wkey, disabled=locked)
                if fld["type"] == "textarea":
                    val_ta = st.text_area(label_now, key=wkey, height=88, disabled=locked)
                    st.caption("💡 في الجوال: اضغط خارج مربع الإفادة بعد الكتابة لاعتماد النص في المعاينة")
                    return val_ta
                ph = fld.get("placeholder") or ""
                if fld.get("prefill_shift_gps") and not ph:
                    ph = "اكتب اسم الطريق وموقع الحادث"
                plate_keys = {"plate_no", "vehicle_plate_type"}
                plate_status_now = (
                    current_values.get("vehicle_plate_status")
                    or current_values.get("bail_plate_status")
                    or st.session_state.get(f"inp_{fid}_vehicle_plate_status")
                    or st.session_state.get(f"inp_{fid}_bail_plate_status")
                    or ""
                )
                no_plates_now = fld["key"] in plate_keys and plates_are_absent(plate_status_now)
                if no_plates_now and not locked:
                    from khafar_choice_rules import plate_text_when_absent
                    combined_plate = "مركبة" in str(fld.get("label") or "") or "بيانات" in str(fld.get("label") or "")
                    st.session_state[wkey] = plate_text_when_absent(
                        st.session_state.get(wkey),
                        combined=combined_plate,
                    )
                elif (
                    fld["key"] in plate_keys
                    and (not plates_are_absent(plate_status_now))
                    and str(st.session_state.get(wkey) or "").strip() == NO_PLATE_VALUE
                    and not locked
                ):
                    st.session_state[wkey] = ""
                return st.text_input(
                    label_now,
                    key=wkey,
                    disabled=locked or no_plates_now,
                    placeholder=ph,
                )

            _primary_ref_key = form_primary_ref_field_key(form_def) if form_uses_reference_number(form_def, fid) else ""

            def _is_unified_ref_field(fld: dict) -> bool:
                """تخطّي حقل الرقم المرجعي القديم لصالح مربع الإدخال اليدوي الموحّد."""
                if not _primary_ref_key:
                    return False
                return str(fld.get("key") or "") == _primary_ref_key

            def render_field_grid(fields):
                visible_fields = [fld for fld in (fields or []) if not _is_unified_ref_field(fld)]
                if not visible_fields:
                    return
                columns = st.columns(2)
                for idx, fld in enumerate(visible_fields):
                    target = st.container() if fld["type"] in {"textarea", "multiselect"} else columns[idx % 2]
                    with target:
                        current_values[fld["key"]] = render_field(fld)
            if fid == "decl_handover":
                by_key = {fld["key"]: fld for fld in form_def["fields"]}
                current_values["receiver_role"] = render_field(by_key["receiver_role"])
                role_now = str(current_values.get("receiver_role") or "")
                if _is_agent_role(role_now):
                    for pair in (
                        ("agent_name", "agent_id"),
                        ("principal_name", "principal_id"),
                        ("wakala_no", "wakala_date"),
                    ):
                        pair_cols = st.columns(2)
                        for col, key in zip(pair_cols, pair):
                            with col:
                                current_values[key] = render_field(by_key[key])
                else:
                    render_field_grid([by_key["party_name"], by_key["party_id"]])
                    if _is_kin_receiver_role(role_now):
                        kin_cols = st.columns(2)
                        with kin_cols[0]:
                            current_values["kin_relation"] = render_field(by_key["kin_relation"])
                        with kin_cols[1]:
                            current_values["handover_reason"] = render_field(by_key["handover_reason"])
                        if "أخرى" in str(current_values.get("kin_relation") or ""):
                            kin_extra = st.columns(2)
                            with kin_extra[0]:
                                current_values["kin_relation_other"] = render_field(by_key["kin_relation_other"])
                            with kin_extra[1]:
                                current_values["owner_absent_name"] = render_field(by_key["owner_absent_name"])
                        else:
                            owner_cols = st.columns(2)
                            with owner_cols[0]:
                                current_values["owner_absent_name"] = render_field(by_key["owner_absent_name"])
                    elif OTHER_OPTION in role_now or "أخرى" in role_now:
                        role_cols = st.columns(2)
                        with role_cols[0]:
                            current_values["receiver_role_other"] = render_field(by_key["receiver_role_other"])
                render_field_grid([by_key[key] for key in ("party_phone", "vehicle_desc", "vehicle_plate_status", "plate_no", "vehicle_state")])
                if "أخرى" in str(current_values.get("vehicle_state") or ""):
                    current_values["vehicle_state_other"] = render_field(by_key["vehicle_state_other"])
            elif fid == "med_injury":
                by_key = {fld["key"]: fld for fld in form_def["fields"]}
                # رأس الخطاب: المستشفى ثم عدد المصابين
                for top_key in ("hospital_name", "injured_count"):
                    if top_key in by_key and not _is_unified_ref_field(by_key[top_key]):
                        current_values[top_key] = render_field(by_key[top_key])
                injured_n = _injured_count(current_values)
                for idx_inj in range(1, injured_n + 1):
                    st.markdown(f"**المصاب رقم {idx_inj}**")
                    row1 = st.columns(2)
                    with row1[0]:
                        current_values[f"inj{idx_inj}_name"] = render_field(by_key[f"inj{idx_inj}_name"])
                    with row1[1]:
                        current_values[f"inj{idx_inj}_nationality"] = render_field(by_key[f"inj{idx_inj}_nationality"])
                    row2 = st.columns(2)
                    with row2[0]:
                        current_values[f"inj{idx_inj}_age"] = render_field(by_key[f"inj{idx_inj}_age"])
                    with row2[1]:
                        current_values[f"inj{idx_inj}_id"] = render_field(by_key[f"inj{idx_inj}_id"])
                    row3 = st.columns(2)
                    with row3[0]:
                        current_values[f"inj{idx_inj}_health"] = render_field(by_key[f"inj{idx_inj}_health"])
                    with row3[1]:
                        current_values[f"inj{idx_inj}_role"] = render_field(by_key[f"inj{idx_inj}_role"])
                # وسيلة الوصول والتوجيه الأمني (+ حقول أخرى إن وُجدت)
                for fld in form_def["fields"]:
                    k = str(fld.get("key") or "")
                    if not k or _is_unified_ref_field(fld):
                        continue
                    if k.startswith("inj"):
                        continue
                    if k in {"hospital_name", "injured_count"}:
                        continue
                    if not _field_is_visible(fld, current_values):
                        continue
                    current_values[k] = render_field(fld)
                current_values = _sync_med_injury_aliases(current_values)
                st.caption("بيانات كل مصاب منظمة في صف مستقل، وتظهر مجمّعة في جدول رسمي داخل ورقة A4 عند الطباعة.")
            elif fid == "decl_settlement":
                def _render_settlement_pair_fields(fields_list: list) -> None:
                    pair_slot = 0
                    pair_cols = None
                    for fld in fields_list:
                        if _is_unified_ref_field(fld):
                            continue
                        if not _field_is_visible(fld, current_values):
                            continue
                        if fld["type"] in {"textarea", "multiselect"} or fld.get("stack_under"):
                            current_values[fld["key"]] = render_field(fld)
                            pair_slot = 0
                            continue
                        if pair_slot % 2 == 0:
                            pair_cols = st.columns(2)
                        with pair_cols[pair_slot % 2]:
                            current_values[fld["key"]] = render_field(fld)
                        pair_slot += 1

                header_fields = []
                party_fields_map = {1: [], 2: [], 3: [], 4: [], 5: []}
                trailer_fields = []
                for fld in form_def["fields"]:
                    key_now = str(fld.get("key") or "")
                    party_m = re.match(r"^p([1-5])_", key_now)
                    if party_m:
                        party_fields_map[int(party_m.group(1))].append(fld)
                    elif key_now in ("settlement_basis", "compensation", "accident_result", "hospital_name", "medical_report", "injury_detail", "injury_statement"):
                        trailer_fields.append(fld)
                    else:
                        header_fields.append(fld)

                _render_settlement_pair_fields(header_fields)

                for party_idx in range(1, 6):
                    block_fields = party_fields_map[party_idx]
                    if not any(_field_is_visible(fld, current_values) for fld in block_fields):
                        continue
                    ordinal = _PARTY_ORDINALS[party_idx]
                    role_now = str(
                        st.session_state.get(f"inp_{fid}_p{party_idx}_role")
                        or current_values.get(f"p{party_idx}_role")
                        or ""
                    ).strip()
                    role_html = (
                        f'<span class="party-role">الصفة: {html.escape(role_now)}</span>'
                        if role_now
                        else ""
                    )
                    with st.container(border=True):
                        st.markdown(
                            (
                                f'<div class="settlement-party-banner">'
                                f'<span>👤 بيانات الطرف {html.escape(ordinal)} '
                                f'<span class="party-num">{party_idx}</span></span>'
                                f"{role_html}"
                                f"</div>"
                            ),
                            unsafe_allow_html=True,
                        )
                        _render_settlement_pair_fields(block_fields)

                _render_settlement_pair_fields(trailer_fields)
                st.caption("بعد اعتماد الوثيقة تظهر لوحة توقيع حي مستقلة لكل طرف مشمول، مع مستلم الخفر المناوب ووحدة الحوادث، داخل صفحة A4 واحدة.")
            elif fid == "decl_hit_run":
                pending_narrative = st.session_state.pop("_hit_run_apply_narrative", None)
                if pending_narrative:
                    st.session_state[f"inp_{fid}_incident_narrative"] = pending_narrative
                pair_slot = 0
                pair_cols = None
                for fld in form_def["fields"]:
                    if _is_unified_ref_field(fld):
                        continue
                    if not _field_is_visible(fld, current_values):
                        continue
                    if fld["key"] == "incident_narrative":
                        if st.button("توليد صياغة عربية رسمية مقترحة للشرح", use_container_width=True, disabled=effective_locked):
                            draft_vals = dict(current_values)
                            for _fk in form_def["fields"]:
                                _k = str(_fk.get("key") or "")
                                if _k and _k not in draft_vals:
                                    draft_vals[_k] = st.session_state.get(f"inp_{fid}_{_k}", "")
                            st.session_state["_hit_run_apply_narrative"] = _hit_run_mod.build_hit_run_narrative(draft_vals)
                            safe_rerun()
                    if fld["type"] in {"textarea", "multiselect"} or fld.get("stack_under"):
                        current_values[fld["key"]] = render_field(fld)
                        pair_slot = 0
                        continue
                    if pair_slot % 2 == 0:
                        pair_cols = st.columns(2)
                    with pair_cols[pair_slot % 2]:
                        current_values[fld["key"]] = render_field(fld)
                    pair_slot += 1
                kroky_method_now = str(
                    current_values.get("kroky_method")
                    or st.session_state.get(f"inp_{fid}_kroky_method")
                    or ""
                )
                if kroky_method_now == HIT_RUN_KROKY_INTERACTIVE:
                    kroky_payload = _hit_run_mod.kroky_component_payload(current_values, st.session_state)
                    kroky_payload["locked"] = bool(effective_locked)
                    kroky_result = hit_run_kroky(
                        scene_json=kroky_payload.get("scene_json") or "",
                        png=kroky_payload.get("png") or "",
                        reporter_label=kroky_payload.get("reporter_label") or "مركبة المبلّغ",
                        flee_label=kroky_payload.get("flee_label") or "المركبة الهاربة",
                        reporter_kind=kroky_payload.get("reporter_kind") or "",
                        flee_kind=kroky_payload.get("flee_kind") or "",
                        accident_kind=kroky_payload.get("accident_kind") or "",
                        flee_dir=kroky_payload.get("flee_dir") or "",
                        road_name=kroky_payload.get("road_name") or "",
                        locked=bool(effective_locked),
                        key=f"hit_run_kroky_{st.session_state.get('doc_no') or 'doc'}",
                    )
                    _hit_run_mod.consume_kroky_result(kroky_result, st.session_state)
                    saved_png = str(st.session_state.get("hit_run_kroky_png") or "")
                    if saved_png:
                        st.caption("الكروكي محفوظ في الجلسة بعد الاعتماد أو بعد توقف الرسم، ولن يختفي عند تحديث أي حقل.")
                    else:
                        st.caption("ارسم الكروكي ثم اضغط زر اعتماد الكروكي في الإقرار أسفل الاستوديو لحفظه في الورقة.")
                elif kroky_method_now == HIT_RUN_KROKY_ATTACH:
                    kroky_upload = khafar_file_uploader(
                        "إرفاق صورة كروكي جاهزة",
                        key=f"hit_run_kroky_up_{st.session_state.get('doc_no') or 'doc'}",
                        accept_multiple_files=False,
                        allow_pdf=False,
                        preserve_alpha=False,
                        disabled=effective_locked,
                    )
                    if kroky_upload and not effective_locked:
                        raw_bytes = b""
                        try:
                            raw_bytes = kroky_upload.getvalue() if hasattr(kroky_upload, "getvalue") else kroky_upload.read()
                        except Exception:
                            raw_bytes = b""
                        if raw_bytes:
                            try:
                                from khafar_images import compress_signature_bytes
                                png_bytes = compress_signature_bytes(raw_bytes, max_px=1100)
                            except Exception:
                                png_bytes = raw_bytes
                            if png_bytes:
                                b64_png = base64.b64encode(png_bytes).decode("ascii")
                                st.session_state.hit_run_kroky_png = "data:image/png;base64," + b64_png
                                st.caption("تم حفظ صورة الكروكي المرفقة في الجلسة.")
                    saved_png = str(st.session_state.get("hit_run_kroky_png") or "")
                    if saved_png:
                        st.image(saved_png, caption="معاينة صورة الكروكي المرفقة", width="stretch")
                elif kroky_method_now == HIT_RUN_KROKY_BLANK:
                    st.info("سيظهر في ورقة A4 مربع فارغ مخصص للرسم اليدوي بعد الطباعة.")
                current_values = _hit_run_mod.inject_kroky_into_fields(current_values, st.session_state)
            elif fid in {"decl_flee_waiver", "decl_animal_hit"}:
                pair_slot = 0
                pair_cols = None
                for fld in form_def["fields"]:
                    if _is_unified_ref_field(fld):
                        continue
                    if not _field_is_visible(fld, current_values):
                        continue
                    if fid == "decl_animal_hit" and fld["key"] == "owner_name":
                        st.markdown("**بيانات مالك الحيوان والتسوية**")
                        pair_slot = 0
                    if fld["type"] in {"textarea", "multiselect"} or fld.get("stack_under"):
                        current_values[fld["key"]] = render_field(fld)
                        pair_slot = 0
                        continue
                    if pair_slot % 2 == 0:
                        pair_cols = st.columns(2)
                    with pair_cols[pair_slot % 2]:
                        current_values[fld["key"]] = render_field(fld)
                    pair_slot += 1
                if fid == "decl_animal_hit":
                    st.caption("مجهول المالك: 3 خانات توقيع (السائق + مستلم الخفر المناوب + وحدة الحوادث). حضور المالك: 4 خانات بإضافة مالك الحيوان ولوحة توقيع حي.")
                else:
                    st.caption("بعد الاعتماد تُفتح لوحة توقيع المُبلّغ المتنازل، ولوحة الطرف المتسبب عند حضوره، بجانب مستلم الخفر المناوب ووحدة الحوادث.")
            else:
                pair_slot = 0
                pair_cols = None
                for fld in form_def["fields"]:
                    if _is_unified_ref_field(fld):
                        continue
                    if not _field_is_visible(fld, current_values):
                        continue
                    if fld["type"] in {"textarea", "multiselect"} or fld.get("stack_under"):
                        current_values[fld["key"]] = render_field(fld)
                        pair_slot = 0
                        continue
                    if pair_slot % 2 == 0:
                        pair_cols = st.columns(2)
                    with pair_cols[pair_slot % 2]:
                        current_values[fld["key"]] = render_field(fld)
                    pair_slot += 1

            for fld in form_def["fields"]:
                key = fld.get("key")
                if key and key in current_values and _should_normalize_digits(fld):
                    _raw_norm = current_values.get(key)
                    if not isinstance(_raw_norm, (list, tuple, set)):
                        current_values[key] = normalize_western_digits(_raw_norm or "")

            # تأمين: إن ضاعت قيمة الحقل من واجهة الودجت فاسترجعها من session_state (خصوصاً textarea)
            for fld in form_def.get("fields") or []:
                _fk = str(fld.get("key") or "")
                if not _fk:
                    continue
                _cur = current_values.get(_fk)
                if _cur is not None and str(_cur).strip():
                    continue
                _sess = st.session_state.get(f"inp_{fid}_{_fk}")
                if _sess is not None and str(_sess).strip():
                    current_values[_fk] = _sess

            # اعتماد الرقم المرجعي اليدوي في قيم النموذج والخطاب والترويسة
            _manual_now = normalize_western_digits(str(st.session_state.get("manual_ref_no") or "").strip())
            if not _manual_now:
                _manual_now = normalize_western_digits(
                    str(st.session_state.get(f"manual_ref_inp_{fid}") or "").strip()
                )
            if form_uses_reference_number(form_def, fid):
                sync_doc_no_with_manual_ref(_manual_now)
                current_values = apply_manual_reference(current_values, _manual_now, form_def)
                # إن وُجدت قيمة قديمة في session لحقل incident_no بدون إدخال يدوي، أبقِها كافتراضي
                # (مستثنى للطبي عند غياب رقم تنسيق — لا نمرّر قيماً وهمية)
                if not _manual_now and _primary_ref_key and not med_ref_missing:
                    legacy = st.session_state.get(f"inp_{fid}_{_primary_ref_key}")
                    if legacy and not current_values.get(_primary_ref_key):
                        current_values[_primary_ref_key] = normalize_western_digits(str(legacy).strip())
                        if _primary_ref_key != "incident_no":
                            current_values["incident_no"] = current_values[_primary_ref_key]
                # ترحيل doc_no المعتمد إن بقي حقل المرجع فارغاً (تفادي .............. في الورقة)
                if _primary_ref_key and not str(current_values.get(_primary_ref_key) or "").strip():
                    _ref_fill_cands0 = [
                        st.session_state.get(f"manual_ref_inp_{fid}"),
                        st.session_state.get("manual_ref_no"),
                    ]
                    if not med_ref_missing:
                        _ref_fill_cands0.append(st.session_state.get("doc_no"))
                    for _cand in _ref_fill_cands0:
                        _cand_n = normalize_western_digits(str(_cand or "").strip())
                        if _cand_n:
                            current_values[_primary_ref_key] = _cand_n
                            if _primary_ref_key != "incident_no":
                                current_values["incident_no"] = _cand_n
                            break

            if fid == "med_injury":
                current_values = _sync_med_injury_aliases(current_values)

            current_values = apply_conditional_form_values(fid, current_values, form_def)

            # مستمع خفيف لمرة واحدة: blur لحقول النص على الجوال قبل التوقيع/المعاينة (بدون حلقات)
            components.html(
                """
<script>
(function(){
  var doc = null;
  try { doc = (window.parent && window.parent.document) ? window.parent.document : document; }
  catch (e0) { doc = document; }
  if (!doc || doc.documentElement.getAttribute('data-khafar-ta-blur') === '1') return;
  try { doc.documentElement.setAttribute('data-khafar-ta-blur', '1'); } catch (e1) {}
  function khafarIsSelectDropdownHit(el){
    try {
      if (!el || !el.closest) return false;
      return !!(
        el.closest('[data-baseweb="layer"]') ||
        el.closest('[data-baseweb="popover"]') ||
        el.closest('[data-baseweb="menu"]') ||
        el.closest('ul[role="listbox"]') ||
        el.closest('li[role="option"]') ||
        el.closest('[role="combobox"]') ||
        el.closest('[data-testid="stSelectbox"]') ||
        el.closest('[data-testid="stMultiSelect"]')
      );
    } catch (eHit) { return false; }
  }
  function khafarBlurActive(ev){
    try {
      var ae = doc.activeElement;
      if (!ae) return;
      var tag = String(ae.tagName || '').toLowerCase();
      if (tag !== 'textarea' && tag !== 'input') return;
      var t = ev && ev.target ? ev.target : null;
      if (!t) return;
      if (t === ae) return;
      /* لا تُفقد تركيز combobox أثناء فتح القائمة — وإلا تُغلق وتهبط اللمسة على الحقل خلفها */
      if (khafarIsSelectDropdownHit(t)) return;
      try {
        if (ae.getAttribute && ae.getAttribute('role') === 'combobox') return;
        if (ae.closest && (ae.closest('[data-testid="stSelectbox"]') || ae.closest('[data-baseweb="select"]'))) return;
      } catch (eSel) {}
      try { if (ae.contains && ae.contains(t)) return; } catch (e2) {}
      var nearFrame = false;
      try {
        nearFrame = !!(t.closest && (t.closest('iframe') || t.closest('[data-testid="stCustomComponentVst"]')));
      } catch (e3) { nearFrame = (String(t.tagName || '').toLowerCase() === 'iframe'); }
      if (nearFrame || !(ae.contains && ae.contains(t))) {
        try { ae.blur(); } catch (e4) {}
      }
    } catch (e5) {}
  }
  function khafarSilenceSelectKeyboard(){
    try {
      var nodes = doc.querySelectorAll('[data-testid="stSelectbox"] input, [data-baseweb="select"] input[role="combobox"], input[role="combobox"]');
      for (var i = 0; i < nodes.length; i++) {
        nodes[i].setAttribute('inputmode', 'none');
        nodes[i].setAttribute('autocomplete', 'off');
      }
    } catch (eKb) {}
  }
  try {
    doc.addEventListener('touchstart', khafarBlurActive, {capture:true, passive:true});
    doc.addEventListener('mousedown', khafarBlurActive, {capture:true});
    khafarSilenceSelectKeyboard();
    if (!doc.documentElement.getAttribute('data-khafar-sel-kb')) {
      doc.documentElement.setAttribute('data-khafar-sel-kb', '1');
      doc.addEventListener('focusin', function(){ khafarSilenceSelectKeyboard(); }, {capture:true, passive:true});
    }
  } catch (e6) {}
})();
</script>
                """,
                height=0,
            )

            capture_last_incident_meta(fid, current_values, form_def)

            if fid == "decl_hit_run":
                if st.button("🔄 الانتقال لإقرار تنازل عن بلاغ صدم وهروب", use_container_width=True):
                    st.session_state.pending_form_prefill = {
                        "form_id": "decl_flee_waiver",
                        "values": {
                            key: current_values.get(key) or ""
                            for key in ("incident_no", "party_name", "party_id", "party_phone", "plate_no")
                        },
                    }
                    open_form_from_catalog("decl_flee_waiver")

            att_label = (
                "📸 إرفاق صورة إشعار المخالفة (مطلوب لحوكمة الإلغاء بالهيئة المرورية)"
                if form_def["require_image"]
                else "📎 إرفاق صورة الهوية / التقرير الأولي أو مرفق داعم (اختياري)"
            )
            _att_mu_key = f"att_mu_{st.session_state.doc_no}"
            uploaded_files = khafar_file_uploader(
                att_label,
                key=_att_mu_key,
                accept_multiple_files=True,
                allow_pdf=True,
                preserve_alpha=False,
                disabled=effective_locked,
                help=UPLOAD_HELP_CAPTION,
            )
            # ادمج المرفقات مرة واحدة فقط لكل بصمة مكوّن — يمنع إعادة الضغط وثقل الصفحة في كل rerun
            _mu_token = str(st.session_state.get(f"_khafar_mu_token_{_att_mu_key}") or "")
            _merged_key = f"_khafar_att_merged_token_{st.session_state.doc_no}"
            if (
                uploaded_files
                and not effective_locked
                and _mu_token
                and st.session_state.get(_merged_key) != _mu_token
            ):
                existing = list(st.session_state.get("attachments") or [])
                if not existing and st.session_state.get("attachment_b64"):
                    existing = parse_attachments(st.session_state.attachment_b64)
                known = {attachment_fingerprint(a) for a in existing}
                added = 0
                for uf in uploaded_files:
                    item, err = process_uploaded_attachment_with_status(
                        uf,
                        purpose="attachment",
                        existing_count=len(existing),
                    )
                    if not item:
                        st.warning(err or "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF.")
                        continue
                    fp = attachment_fingerprint(item)
                    if fp in known:
                        continue
                    existing.append(item)
                    known.add(fp)
                    added += 1
                st.session_state[_merged_key] = _mu_token
                if added:
                    st.session_state.attachments = existing
                    sync_attachments_to_session()
                    st.success("✅ تم إرفاق المرفق بنجاح وجاهز للظهور في التقرير المطبوع")
                    st.toast(f"تم حفظ {added} مرفق في الجلسة", icon="📎")

            st.checkbox(
                "إظهار المرفق المصور في التقرير المطبوع",
                key="show_attachments_in_print",
                disabled=effective_locked,
                help="عند التفعيل تُدرج الصور المرفوعة داخل ورقة A4 ونسخة الطباعة/PDF.",
            )

            persisted_atts = list(st.session_state.get("attachments") or [])
            if not persisted_atts and st.session_state.get("attachment_b64"):
                persisted_atts = parse_attachments(st.session_state.attachment_b64)
                st.session_state.attachments = persisted_atts

            if persisted_atts:
                st.markdown("##### 🖼️ معاينة المرفقات المحفوظة في الجلسة")
                for idx, att in enumerate(persisted_atts):
                    kind = (att.get("kind") or "image").lower()
                    mime = att.get("mime") or ("application/pdf" if kind == "pdf" else "image/png")
                    try:
                        raw_bytes = base64.b64decode(att.get("b64") or "")
                    except Exception:
                        raw_bytes = b""
                    if kind == "pdf":
                        st.info(f"📄 مستند PDF: **{att.get('name', 'مرفق.pdf')}**")
                    elif raw_bytes:
                        st.image(
                            raw_bytes,
                            caption=att.get("name") or f"مرفق {idx + 1}",
                            width="stretch",
                            alt=att.get("name") or f"مرفق مصور {idx + 1}",
                        )
                    else:
                        st.warning(f"تعذّر عرض المرفق: {att.get('name') or idx + 1}")
                    c_dl, c_rot, c_del = st.columns(3)
                    with c_dl:
                        st.download_button(
                            "⬇️ تحميل المرفق",
                            data=raw_bytes,
                            file_name=att.get("name") or f"attachment_{idx + 1}",
                            mime=mime,
                            key=f"dl_att_{st.session_state.doc_no}_{idx}_{attachment_fingerprint(att)[:8]}",
                            width="stretch",
                        )
                    with c_rot:
                        if kind != "pdf" and st.button(
                            "🔄 تدوير الصورة 90°",
                            key=f"rot_att_{st.session_state.doc_no}_{idx}_{attachment_fingerprint(att)[:8]}",
                            disabled=effective_locked or not raw_bytes,
                            width="stretch",
                        ):
                            rotated = rotate_attachment_image_90(att)
                            if rotated is None:
                                st.error("تعذّر تدوير الصورة.")
                            else:
                                items_now = list(st.session_state.get("attachments") or [])
                                if 0 <= idx < len(items_now):
                                    items_now[idx] = rotated
                                    st.session_state.attachments = items_now
                                    sync_attachments_to_session()
                                    st.rerun()
                    with c_del:
                        if st.button(
                            "🗑️ حذف المرفق",
                            key=f"del_att_{st.session_state.doc_no}_{idx}_{attachment_fingerprint(att)[:8]}",
                            disabled=effective_locked,
                            width="stretch",
                        ):
                            new_list = [a for i, a in enumerate(st.session_state.attachments) if i != idx]
                            st.session_state.attachments = new_list
                            sync_attachments_to_session()
                            st.rerun()
            elif form_def["require_image"]:
                st.caption("⚠️ هذا النموذج يتطلب إرفاق صورة قبل اعتماد الوثيقة.")

            # إعادة تأمين textarea من الجلسة مباشرة قبل بناء النص القانوني والمعاينة
            for fld in form_def.get("fields") or []:
                _fk = str(fld.get("key") or "")
                if not _fk:
                    continue
                if current_values.get(_fk) is not None and str(current_values.get(_fk) or "").strip():
                    continue
                _sess = st.session_state.get(f"inp_{fid}_{_fk}")
                if _sess is not None and str(_sess).strip():
                    current_values[_fk] = _sess
            if _primary_ref_key and not str(current_values.get(_primary_ref_key) or "").strip():
                _ref_fill_cands = [
                    st.session_state.get(f"manual_ref_inp_{fid}"),
                    st.session_state.get("manual_ref_no"),
                ]
                # النماذج الطبية: لا تعتمد الرقم التلقائي KH- كبديل عن رقم (تنسيق)
                if not med_ref_missing:
                    _ref_fill_cands.append(st.session_state.get("doc_no"))
                for _cand in _ref_fill_cands:
                    _cand_n = normalize_western_digits(str(_cand or "").strip())
                    if _cand_n:
                        current_values[_primary_ref_key] = _cand_n
                        if _primary_ref_key != "incident_no":
                            current_values["incident_no"] = _cand_n
                        break

            if fid == "decl_hit_run":
                current_values = _hit_run_mod.inject_kroky_into_fields(current_values, st.session_state)
            live_legal_text = normalize_official_legal_text(form_def["legal_fn"](current_values))
            st.markdown(
                (
                    '<div class="legal-dark-box" dir="rtl" style="direction:rtl !important;text-align:right !important;'
                    "text-align-last:right !important;line-height:1.75 !important;word-spacing:normal !important;"
                    'width:100% !important;max-width:100% !important;box-sizing:border-box !important;'
                    'padding:14px 16px !important;overflow-wrap:break-word !important;word-break:normal !important;'
                    'white-space:normal !important;">'
                    '<div class="legal-title" dir="rtl">⚖️ معاينة النص الرسمي المعتمد في الوثيقة:</div>'
                    '<div class="legal-body" dir="rtl" style="direction:rtl !important;unicode-bidi:embed !important;'
                    "text-align:right !important;text-align-last:right !important;line-height:1.75 !important;"
                    'word-spacing:normal !important;overflow-wrap:break-word !important;white-space:normal !important;">'
                    f"\u200f{live_legal_text}</div></div>"
                ),
                unsafe_allow_html=True,
            )

            is_letter_form = bool(form_def.get("is_official_letter"))
            s1_col, s2_col = st.columns(2)
            with s1_col:
                st.markdown("<div class='auth-panel'>", unsafe_allow_html=True)
                if is_letter_form:
                    recipient_title = form_def.get("recipient_role_title") or "المختص المستلم بحجز مرور أبو عريش"
                    role_options = [recipient_title]
                    st.markdown("#### أولاً: توقيع حي بالإصبع — المختص المستلم بحجز مرور أبو عريش")
                    st.caption("خانة التوقيع الحي مخصصة للمختص المستلم في حجز مرور محافظة أبو عريش.")
                    recv_name_key, recv_role_key = _receiver_widget_keys(fid)
                    if recv_name_key not in st.session_state:
                        legacy = st.session_state.get(f"receiver_name_{st.session_state.doc_no}")
                        st.session_state[recv_name_key] = legacy or st.session_state.receiver_name
                    if recv_role_key not in st.session_state or st.session_state[recv_role_key] not in role_options:
                        st.session_state[recv_role_key] = recipient_title
                    st.text_input(
                        "اسم المختص المستلم بحجز مرور أبو عريش",
                        key=recv_name_key,
                        disabled=effective_locked,
                        placeholder="اسم المستلم في ساحة الحجز — أو يُترك فارغاً عند الحاجة",
                    )
                    st.selectbox(
                        "الصفة / جهة الاستلام",
                        options=role_options,
                        key=recv_role_key,
                        disabled=effective_locked,
                    )
                    auth_opts = [
                        "توقيع حي على الشاشة بالإصبع (للمختص المستلم بحجز مرور أبو عريش)",
                        "بصمة منفذ الشحن (USB Type-C) للمختص المستلم",
                    ]
                elif is_med_form:
                    st.markdown("#### أولاً: توثيق خانة الاستلام (المستشفى / الثلاجة / المختبر)")
                    st.caption("افصل بيانات المناوب المستلم عن اسم المصاب/الحالة الظاهر في حقول النموذج أعلاه.")
                    recv_name_key, recv_role_key = _receiver_widget_keys(fid)
                    # ترحيل القيم من المفاتيح القديمة المرتبطة بـ doc_no المتغيّر
                    for legacy_key in (
                        f"receiver_name_{st.session_state.doc_no}",
                        f"receiver_name_{st.session_state.get('auto_doc_no')}",
                    ):
                        if recv_name_key not in st.session_state and legacy_key in st.session_state:
                            st.session_state[recv_name_key] = st.session_state.get(legacy_key) or ""
                    if recv_name_key not in st.session_state:
                        st.session_state[recv_name_key] = st.session_state.receiver_name
                    if recv_role_key not in st.session_state:
                        role_default = st.session_state.receiver_role if st.session_state.receiver_role in RECEIVER_ROLE_OPTIONS else RECEIVER_ROLE_OPTIONS[0]
                        st.session_state[recv_role_key] = role_default
                    st.text_input(
                        "اسم المناوب المستلم",
                        key=recv_name_key,
                        disabled=effective_locked,
                        placeholder="مثال: فهد بن علي الحكمي — أو يُترك فارغاً عند الحاجة",
                    )
                    st.selectbox(
                        "الصفة / القسم",
                        options=RECEIVER_ROLE_OPTIONS,
                        key=recv_role_key,
                        disabled=effective_locked,
                    )
                    auth_opts = [
                        "توقيع حي على الشاشة بالإصبع (للمختص المناوب المستلم)",
                        "تخصيص خانة ختم وتوقيع رسمي لجهة الاستلام بالورقة",
                        "بصمة منفذ الشحن (USB Type-C) للمرافق / المستلم",
                    ]
                else:
                    st.markdown("#### أولاً: بصمة / توقيع الطرف المعني (يقفل التعديل)")
                    auth_opts = [
                        "توقيع حي بالإصبع على الشاشة",
                        "بصمة منفذ الشحن (USB Type-C)",
                    ]
                    if form_def["allow_absence"]:
                        if driver_is_absent(current_values):
                            auth_opts = ["غياب الطرف / امتناع مثبت بالمحضر"] + auth_opts
                            st.caption(ABSENT_DRIVER_SIGNATURE)
                        else:
                            auth_opts.append("غياب الطرف / امتناع مثبت بالمحضر")

                auth_radio_key = f"citizen_auth_radio_{fid}"
                if auth_radio_key in st.session_state and st.session_state.get(auth_radio_key) not in auth_opts:
                    st.session_state.pop(auth_radio_key, None)
                _manual_live_key = f"_khafar_auth_manual_live_{fid}"
                chosen_auth = st.radio(
                    "وسيلة التوثيق المعتمدة:",
                    auth_opts,
                    key=auth_radio_key,
                    disabled=effective_locked,
                )
                if "توقيع حي" in str(chosen_auth or ""):
                    st.session_state[_manual_live_key] = True
                elif "بصمة منفذ الشحن" in str(chosen_auth or ""):
                    st.session_state.pop(_manual_live_key, None)

                _fingerprint_auth_selected = "بصمة منفذ الشحن" in str(chosen_auth or "")
                _absence_auth_selected = "غياب الطرف" in str(chosen_auth or "")
                _paper_auth_selected = "ختم وتوقيع" in str(chosen_auth or "")
                _use_secugen_citizen = (not effective_locked) and (not _absence_auth_selected) and (not _paper_auth_selected)
                if _use_secugen_citizen:
                    if _fingerprint_auth_selected:
                        st.markdown(
                            '<div style="background:#F1F5F9;border:1px solid #CBD5E1;border-radius:10px;'
                            'padding:10px 14px;color:#334155;font-size:13.5px;text-align:right;">'
                            "اختيار القارئ الفعلي SecuGen عبر OTG — الالتقاط عند الطلب فقط بدون سحب بطارية."
                            "</div>",
                            unsafe_allow_html=True,
                        )
                    inject_party_sig_storage_cleanup()
                    _party_nonce = ensure_doc_sig_nonce()
                    _party_signers_live = _waiver_signers(fid, current_values)
                    if not _party_signers_live:
                        _party_signers_live = [{
                            "pad": "party_1",
                            "pad_title": "توثيق الطرف المعني",
                            "label": "الطرف المعني",
                            "sub": str(current_values.get("party_name") or current_values.get("p1_name") or ""),
                        }]
                    _render_live_party_signature_pads(
                        fid,
                        _party_signers_live,
                        _fingerprint_auth_selected,
                        _party_nonce,
                    )

                if med_ref_missing:
                    st.warning("⚠️ أدخل الرقم المرجعي من (تنسيق) أولاً قبل اعتماد التوثيق أو قفل الحقول.")
                elif not st.session_state.citizen_locked:
                    if is_letter_form:
                        btn_lbl = "✅ اعتماد الخطاب وقفل الحقول النصية"
                    elif is_med_form:
                        btn_lbl = "✅ اعتماد صيغة الإحالة وقفل الحقول النصية"
                    elif is_officer_led:
                        btn_lbl = "✅ قفل الحقول تمهيداً لاعتماد المحضر"
                    else:
                        btn_lbl = "🧬 اعتماد التوثيق وقفل الحقول النصية"
                    approve_clicked = st.button(btn_lbl, type="primary", use_container_width=True)
                    batch_approve_triggered = consume_batch_approve(
                        "اعتماد التوثيق",
                        "اعتماد الخطاب",
                        "اعتماد صيغة",
                    )
                    _pending_approve_key = f"_kh_pending_citizen_approve_{fid}"
                    _pending_approve = bool(st.session_state.pop(_pending_approve_key, False))
                    if approve_clicked or batch_approve_triggered or _pending_approve:
                        sync_attachments_to_session()
                        _sync_party_marks_from_pads(fid, current_values)
                        _choice_gaps = required_choice_errors(form_def.get("fields") or [], current_values, fid)
                        if fid == "decl_settlement":
                            _choice_gaps = list(_choice_gaps) + wall_waiver_missing_fields(current_values)
                        if _choice_gaps:
                            st.error("حدد الخيار بدقة قبل الاعتماد والطباعة: " + "، ".join(_choice_gaps))
                        elif (
                            form_def.get("require_image")
                            and not (st.session_state.get("attachments") or [])
                        ):
                            st.error("هذا النموذج يتطلب إرفاق صورة قبل اعتماد التوثيق.")
                        elif (
                            _use_secugen_citizen
                            and not is_officer_led
                            and not _party_auth_marks_ready(fid, current_values)
                        ):
                            _missing_parties = _party_auth_missing_labels(fid, current_values)
                            if _missing_parties:
                                st.error("بانتظار استكمال توقيع أو بصمة: " + "، ".join(_missing_parties))
                            else:
                                st.error("بانتظار استكمال توقيع أو بصمة الأطراف قبل الاعتماد.")
                        else:
                            if is_med_form or is_letter_form:
                                rk_name, rk_role = _receiver_widget_keys(fid)
                                st.session_state.receiver_name = (
                                    st.session_state.get(rk_name)
                                    or st.session_state.get(f"receiver_name_{st.session_state.doc_no}")
                                    or ""
                                ).strip()
                                fallback_role = form_def.get("recipient_role_title") if is_letter_form else RECEIVER_ROLE_OPTIONS[0]
                                st.session_state.receiver_role = (
                                    st.session_state.get(rk_role)
                                    or st.session_state.get(f"receiver_role_{st.session_state.doc_no}")
                                    or fallback_role
                                )
                            else:
                                st.session_state.receiver_name = ""
                                st.session_state.receiver_role = ""
                            _pad_auth_kind = str(st.session_state.get(f"_khafar_form_auth_kind_{fid}") or "")
                            _chosen_auth_now = str(chosen_auth or "")
                            if "توقيع حي" in _chosen_auth_now:
                                _live_party = dict(st.session_state.get("party_stamps") or {})
                                _live_pads = dict(st.session_state.get("live_sig_pads") or {})
                                if not _live_party and _live_pads:
                                    st.session_state.party_stamps = {
                                        k: v for k, v in _live_pads.items() if k not in ("officer", "duty", "manager")
                                    }
                                if not str(st.session_state.get("citizen_stamp_b64") or "").strip():
                                    _party_saved = dict(st.session_state.get("party_stamps") or {})
                                    st.session_state.citizen_stamp_b64 = (
                                        _party_saved.get("p1")
                                        or _party_saved.get("citizen")
                                        or _party_saved.get("party_1")
                                        or _party_saved.get("guarantor")
                                        or _party_saved.get("bailed")
                                        or ""
                                    )
                                st.session_state.citizen_auth_mode = "توقيع حي على الشاشة"
                            elif _pad_auth_kind == "fingerprint" or "بصمة منفذ الشحن" in _chosen_auth_now:
                                party_signers = _waiver_signers(fid, current_values)
                                party_stamps = dict(st.session_state.get("party_stamps") or {})
                                if party_signers:
                                    for signer in party_signers:
                                        pad = signer["pad"]
                                        party_stamps[pad] = _session_party_mark(fid, pad)
                                    st.session_state.party_stamps = party_stamps
                                    primary_pad = next(
                                        (str(s.get("pad") or "") for s in party_signers if _is_primary_party_pad(str(s.get("pad") or ""))),
                                        "",
                                    )
                                    if primary_pad:
                                        st.session_state.citizen_stamp_b64 = party_stamps.get(primary_pad, "")
                                    elif party_signers[0]["pad"] in ("guarantor", "bailed"):
                                        st.session_state.citizen_stamp_b64 = party_stamps.get(party_signers[0]["pad"], "")
                                else:
                                    st.session_state.citizen_stamp_b64 = _session_party_mark(fid, "party_1")
                                    st.session_state.party_stamps = dict(st.session_state.get("party_stamps") or {})
                                st.session_state.citizen_auth_mode = "بصمة منفذ الشحن (Type-C)"
                            elif "ختم وتوقيع" in chosen_auth:
                                st.session_state.citizen_stamp_b64 = ""
                                st.session_state.party_stamps = {}
                                st.session_state.citizen_auth_mode = "ختم وتوقيع جهة الاستلام الرسمية"
                            else:
                                st.session_state.citizen_stamp_b64 = ""
                                st.session_state.party_stamps = {}
                                st.session_state.citizen_auth_mode = "غياب الطرف / امتناع مثبت بالمحضر"
                            st.session_state.citizen_locked = True
                            _save_archive_after_lock(fid, form_def, current_values, shift)
                            safe_rerun()
                else:
                    st.success(f"تم القفل والتوثيق: {st.session_state.citizen_auth_mode}")
                    if is_med_form or is_letter_form:
                        shown_recv = st.session_state.receiver_name or "—"
                        recv_caption = "المختص المستلم بحجز أبو عريش" if is_letter_form else "المناوب المستلم"
                        st.caption(f"{recv_caption}: {shown_recv} | {st.session_state.receiver_role or '—'}")
                    _locked_party = dict(st.session_state.get("party_stamps") or {})
                    _locked_live = dict(st.session_state.get("live_sig_pads") or {})
                    _locked_signers = _waiver_signers(fid, current_values) or []
                    if not _locked_signers:
                        _locked_signers = [{"pad": "party_1", "label": "الطرف الأول"}]
                    _stamp_cols = st.columns(min(5, max(1, len(_locked_signers))))
                    for _si, _sg in enumerate(_locked_signers):
                        _pad = str(_sg.get("pad") or f"party_{_si + 1}")
                        _ord = _si + 1
                        _label = str(_sg.get("label") or "").strip() or (
                            f"الطرف {_PARTY_ORDINALS[_ord] if _ord < len(_PARTY_ORDINALS) else _ord}"
                            if str(_sg.get("pad") or "").startswith("p")
                            else str(_sg.get("name") or f"الطرف {_ord}")
                        )
                        _stamp = (
                            str(_locked_live.get(_pad) or "").strip()
                            or str(_locked_party.get(_pad) or "").strip()
                            or (
                                str(st.session_state.get("citizen_stamp_b64") or "").strip()
                                if _pad in ("party_1", "p1", "citizen")
                                else ""
                            )
                        )
                        with _stamp_cols[_si % len(_stamp_cols)]:
                            if _stamp:
                                try:
                                    st.image(
                                        base64.b64decode(strip_signature_data_url(_stamp)),
                                        caption=f"✓ {_label}",
                                        width=168,
                                        alt=f"بصمة {_label}",
                                    )
                                except Exception:
                                    st.caption(f"✓ {_label}")
                            else:
                                st.caption(f"✓ {_label}")
                st.markdown("</div>", unsafe_allow_html=True)

            with s2_col:
                st.markdown("<div class='auth-panel'>", unsafe_allow_html=True)
                is_toxicology_form = fid == "med_toxicology" or "تحليل سموم" in str(form_def.get("title") or "")
                import khafar_med_age; khafar_med_age.register_catalog(locals(), globals())
                if is_toxicology_form:
                    st.markdown(f"#### ✍️ ثانياً: مصادقة {TOX_AUTH_ENTITY} وتوثيق ضابط الخفر")
                    st.caption(f"جهة الاعتماد في الوثيقة: {TOX_AUTH_ENTITY} — {TOX_AUTH_NAME}")
                    st.caption(f"ضابط الخفر المناوب: {unit_display}")
                else:
                    st.markdown("#### ✍️ ثانياً: توثيق مستلم الخفر المناوب ومصادقة وحدة الحوادث")
                    st.caption(f"الإعدادات الافتراضية: {unit_display}  •  {duty_display}")

                _auth_sk = _stable_form_session_key()
                officer_name_key = f"officer_full_input_{_auth_sk}"
                if officer_name_key not in st.session_state:
                    _officer_seed = str(
                        st.session_state.officer_full_override
                        or (shift or {}).get("officer_name")
                        or ""
                    ).strip()
                    if _officer_seed in {"مستلم الخفر المناوب", str(unit_display or "").strip()}:
                        _officer_seed = str((shift or {}).get("officer_name") or "").strip()
                    st.session_state[officer_name_key] = _officer_seed

                st.text_input(
                    "رتبة واسم ضابط الخفر" if is_toxicology_form else "رتبة واسم مستلم الخفر المناوب",
                    key=officer_name_key,
                    disabled=st.session_state.officer_approved or med_ref_missing,
                    placeholder="مثال: الملازم فهد بن ...",
                )

                _officer_live_default = (
                    "توقيع حي على الشاشة بالإصبع (لضابط الخفر)"
                    if is_toxicology_form
                    else "توقيع حي على الشاشة بالإصبع (لمستلم الخفر المناوب)"
                )
                chosen_officer_auth = st.session_state.officer_auth_mode or _officer_live_default
                use_saved_officer_sig = False
                manual_sig_key = f"manual_officer_sig_{_auth_sk}"
                if saved_officer_sig:
                    st.success("✅ تم إدراج توقيعك الشخصي المحفوظ على هذا الجهاز تلقائياً")
                    st.checkbox(
                        "✏️ التوقيع يدوياً لهذا النموذج فقط",
                        key=manual_sig_key,
                        help="فعّل هذا الخيار لرسم/بصمة مؤقتة دون المساس بالتوقيع المحفوظ في الإعدادات.",
                        disabled=st.session_state.officer_approved or med_ref_missing,
                    )
                    use_saved_officer_sig = not bool(st.session_state.get(manual_sig_key))
                    if use_saved_officer_sig and not st.session_state.officer_approved:
                        st.session_state.officer_stamp_b64 = saved_officer_sig
                        st.session_state.officer_auth_mode = "توقيع محفوظ من الإعدادات (تلقائي)"
                        chosen_officer_auth = st.session_state.officer_auth_mode
                    elif st.session_state.get(manual_sig_key) and st.session_state.officer_auth_mode == "توقيع محفوظ من الإعدادات (تلقائي)":
                        st.session_state.officer_stamp_b64 = ""
                        st.session_state.officer_auth_mode = _officer_live_default
                if not use_saved_officer_sig:
                    if is_toxicology_form:
                        officer_auth_opts = [
                            "توقيع حي على الشاشة بالإصبع (لضابط الخفر)",
                            "بصمة رقمية (منفذ الشحن Type-C) لضابط الخفر",
                        ]
                    else:
                        officer_auth_opts = [
                            "توقيع حي على الشاشة بالإصبع (لمستلم الخفر المناوب)",
                            "بصمة رقمية (منفذ الشحن Type-C) لمستلم الخفر المناوب",
                        ]
                    officer_default_idx = 0
                    if "بصمة" in (st.session_state.officer_auth_mode or ""):
                        officer_default_idx = 1
                    chosen_officer_auth = st.radio(
                        "وسيلة توثيق ضابط الخفر:" if is_toxicology_form else "وسيلة توثيق مستلم الخفر المناوب:",
                        officer_auth_opts,
                        index=officer_default_idx,
                        key=f"officer_auth_radio_{_auth_sk}",
                        disabled=st.session_state.officer_approved or (not st.session_state.citizen_locked and not is_officer_led) or med_ref_missing,
                    )
                    if "بصمة" in str(chosen_officer_auth or ""):
                        st.info("التقط بصمة المناوب عبر SecuGen OTG قبل اعتماد الوثيقة.")
                        _officer_fp_key = f"_sg_officer_fp_{_auth_sk}"
                        _officer_fp_saved = str(
                            st.session_state.get(_officer_fp_key)
                            or st.session_state.get("officer_stamp_b64")
                            or ""
                        ).strip()
                        _officer_fp_url = _sig_pad_image_arg(_officer_fp_saved)
                        _officer_fp_val = sig_pad(
                            key=f"officer_fp_pad_{fid}_{_auth_sk}",
                            title="بصمة مستلم الخفر المناوب (SecuGen OTG)",
                            subtitle="",
                            saved=_officer_fp_url,
                            initial_image=_officer_fp_url,
                            ls_key=f"khafar_doc_sig::{ensure_doc_sig_nonce()}::{fid}::officer_fp",
                            pad_id="officer",
                            form_id=fid,
                            accent="#0038A8",
                            allow_fingerprint=True,
                            show_fingerprint=True,
                            state_key=_officer_fp_key,
                            auth_kind="fingerprint",
                        )
                        _officer_fp_ev = consume_sig_pad_result(
                            _officer_fp_val,
                            kind=f"officer_fp_{fid}_{_auth_sk}",
                        )
                        if _officer_fp_ev:
                            if str(_officer_fp_ev.get("action") or "") == "clear":
                                st.session_state[_officer_fp_key] = ""
                                st.session_state.officer_stamp_b64 = ""
                            else:
                                _fp_payload = strip_signature_data_url(_officer_fp_ev.get("data_url") or "")
                                if _fp_payload:
                                    st.session_state[_officer_fp_key] = _fp_payload
                                    st.session_state.officer_stamp_b64 = _fp_payload

                _form_sk = _stable_form_session_key()
                manager_auto_now, manager_cfg_now = manager_auto_signature_active()
                if manager_auto_now:
                    chosen_duty_auth = MANAGER_AUTH_MODE
                    st.session_state.duty_auth_mode = MANAGER_AUTH_MODE
                    st.session_state.duty_stamp_b64 = str(manager_cfg_now.get("manager_sig_b64") or "")
                    if is_toxicology_form:
                        st.success(
                            f"✅ التوقيع الإلكتروني يُدرج في خانة الاعتماد: "
                            f"{TOX_AUTH_ENTITY} — {TOX_AUTH_NAME}"
                        )
                        st.caption("خانة وحدة الحوادث غير مستخدمة في خطاب تحليل السموم.")
                    else:
                        st.success(
                            f"✅ توقيع مدير وحدة الحوادث يُدرج تلقائياً في خانة الاعتماد: "
                            f"{manager_cfg_now.get('display_name') or DEFAULT_MANAGER_TITLE}"
                        )
                        st.caption("التعديل أو المسح متاح فقط لحامل الرمز السري من تبويب الإعدادات.")
                elif is_toxicology_form:
                    duty_auth_opts = [
                        "ختم المصادقة النظامي لإدارة مرور منطقة جازان",
                        "توقيع حي على الشاشة لمصادقة إدارة مرور منطقة جازان",
                    ]
                    if "توقيع حي" in (st.session_state.duty_auth_mode or "") and "جازان" in (st.session_state.duty_auth_mode or ""):
                        duty_default_idx = 1
                    elif "توقيع حي" in (st.session_state.duty_auth_mode or "") and "وحدة الحوادث" in (st.session_state.duty_auth_mode or ""):
                        # ترحيل خيار قديم محفوظ في الجلسة إلى الخيار المكافئ الجديد
                        duty_default_idx = 1
                    else:
                        duty_default_idx = 0
                    chosen_duty_auth = st.radio(
                        "وسيلة مصادقة إدارة مرور منطقة جازان:",
                        duty_auth_opts,
                        index=duty_default_idx,
                        key=f"duty_auth_radio_tox_{_form_sk}",
                        disabled=st.session_state.officer_approved or (not st.session_state.citizen_locked and not is_officer_led) or med_ref_missing,
                    )
                else:
                    duty_auth_opts = [
                        "ختم المصادقة النظامي لوحدة الحوادث",
                        "توقيع حي على الشاشة لمصادقة وحدة الحوادث",
                    ]
                    if is_letter_form or "توقيع حي" in (st.session_state.duty_auth_mode or ""):
                        duty_default_idx = 1
                    else:
                        duty_default_idx = 0
                    chosen_duty_auth = st.radio(
                        "وسيلة مصادقة وحدة الحوادث:",
                        duty_auth_opts,
                        index=duty_default_idx,
                        key=f"duty_auth_radio_{_form_sk}",
                        disabled=st.session_state.officer_approved or (not st.session_state.citizen_locked and not is_officer_led) or med_ref_missing,
                    )

                if (
                    (st.session_state.citizen_locked or is_officer_led)
                    and not st.session_state.officer_approved
                    and not med_ref_missing
                    and not use_saved_officer_sig
                    and "توقيع حي" in str(chosen_officer_auth or "")
                ):
                    pin_key = f"pin_officer_shift_{_auth_sk}"
                    if pin_key not in st.session_state:
                        st.session_state[pin_key] = True
                    st.checkbox(
                        "تثبيت توقيع مستلم الخفر طوال المناوبة الحالية",
                        key=pin_key,
                    )
                    st.session_state["_khafar_pin_officer_shift"] = bool(st.session_state.get(pin_key, True))
                    shift_sig = str(st.session_state.get("_khafar_shift_officer_sig") or "").strip()
                    if st.session_state["_khafar_pin_officer_shift"] and shift_sig and not str(st.session_state.get("officer_stamp_b64") or "").strip():
                        st.session_state.officer_stamp_b64 = shift_sig
                        live_now = dict(st.session_state.get("live_sig_pads") or {})
                        live_now["officer"] = shift_sig
                        st.session_state.live_sig_pads = live_now
                    officer_saved = str(
                        st.session_state.get("officer_stamp_b64")
                        or (st.session_state.get("live_sig_pads") or {}).get("officer")
                        or ""
                    ).strip()
                    officer_url = _sig_pad_image_arg(officer_saved)
                    officer_nonce = ensure_doc_sig_nonce()
                    officer_val = sig_pad(
                        key=f"officer_preapprove_pad_{fid}_{_auth_sk}",
                        title="لوحة توقيع: مستلم الخفر المناوب",
                        subtitle=str(st.session_state.get(officer_name_key) or unit_display),
                        saved=officer_url,
                        initial_image=officer_url,
                        ls_key=f"khafar_doc_sig::{officer_nonce}::{fid}::officer",
                        pad_id="officer",
                        form_id=fid,
                        accent="#0038A8",
                        allow_fingerprint=False,
                        show_fingerprint=False,
                    )
                    officer_ev = consume_sig_pad_result(officer_val, kind=f"officer_pre_{fid}_{officer_nonce}")
                    if officer_ev:
                        officer_ev = dict(officer_ev)
                        officer_ev["pad_id"] = "officer"
                        officer_ev["form_id"] = fid
                        _apply_sig_pad_event_to_session("officer", officer_ev)

                if (
                    (st.session_state.citizen_locked or is_officer_led)
                    and not st.session_state.officer_approved
                    and not med_ref_missing
                    and (not manager_auto_now)
                    and "توقيع حي" in str(chosen_duty_auth or st.session_state.duty_auth_mode or "")
                ):
                    duty_saved = str(
                        st.session_state.get("duty_stamp_b64")
                        or (st.session_state.get("live_sig_pads") or {}).get("duty")
                        or ""
                    ).strip()
                    duty_url = _sig_pad_image_arg(duty_saved)
                    duty_nonce = ensure_doc_sig_nonce()
                    duty_val = sig_pad(
                        key=f"duty_preapprove_pad_{fid}_{_auth_sk}",
                        title="لوحة توقيع: وحدة الحوادث / المصادقة",
                        saved=duty_url,
                        initial_image=duty_url,
                        ls_key=f"khafar_doc_sig::{duty_nonce}::{fid}::duty",
                        pad_id="duty",
                        form_id=fid,
                        accent="#0038A8",
                        allow_fingerprint=False,
                        show_fingerprint=False,
                    )
                    duty_ev = consume_sig_pad_result(duty_val, kind=f"duty_pre_{fid}_{duty_nonce}")
                    if duty_ev:
                        duty_ev = dict(duty_ev)
                        duty_ev["pad_id"] = "duty"
                        duty_ev["form_id"] = fid
                        _apply_sig_pad_event_to_session("duty", duty_ev)
                        if str(duty_ev.get("action") or "") != "clear":
                            st.session_state["_manager_sig_draft"] = strip_signature_data_url(duty_ev.get("data_url") or "")
                    if st.button(
                        "💾 حفظ وتثبيت توقيع رئيس وحدة الحوادث",
                        type="primary",
                        use_container_width=True,
                        key=f"duty_sig_pin_btn_{fid}",
                    ):
                        draft_sig = str(
                            st.session_state.get("_manager_sig_draft")
                            or st.session_state.get("duty_stamp_b64")
                            or ""
                        ).strip()
                        if not draft_sig:
                            st.warning("ارسم توقيع رئيس وحدة الحوادث ثم ارفع الإصبع، ثم اضغط حفظ.")
                        else:
                            _mgr_saved = get_manager_signature_settings()
                            save_manager_signature_settings(
                                str(_mgr_saved.get("manager_name") or ""),
                                str(_mgr_saved.get("manager_title") or DEFAULT_MANAGER_TITLE),
                                draft_sig,
                                auto_insert=True,
                            )
                            st.session_state.duty_stamp_b64 = draft_sig
                            st.success("✅ توقيع رئيس وحدة الحوادث محفوظ ومعتمد للطباعة")
                            safe_rerun()

                if med_ref_missing:
                    st.warning("⚠️ لا يمكن اعتماد الوثيقة الطبية أو إصدار معاينة A4 قبل إدخال الرقم المرجعي من (تنسيق).")
                elif not st.session_state.officer_approved:
                    officer_approve_clicked = st.button(
                        "🛡️ اعتماد الوثيقة وإصدار رمز التحقق QR",
                        type="primary",
                        use_container_width=True,
                        disabled=not (st.session_state.citizen_locked or is_officer_led),
                    )
                    if officer_approve_clicked or consume_batch_approve("اعتماد الوثيقة"):
                        officer_label = (st.session_state.get(officer_name_key) or "").strip() or unit_display
                        st.session_state.officer_full_override = officer_label
                        st.session_state.duty_auth_mode = chosen_duty_auth
                        _drawn_manager = str(
                            st.session_state.get("_manager_sig_draft")
                            or st.session_state.get("duty_stamp_b64")
                            or (st.session_state.get("live_sig_pads") or {}).get("duty")
                            or ""
                        ).strip()
                        if _drawn_manager and not str(manager_cfg_now.get("manager_sig_b64") or "").strip():
                            save_manager_signature_settings(
                                str(manager_cfg_now.get("manager_name") or ""),
                                str(manager_cfg_now.get("manager_title") or DEFAULT_MANAGER_TITLE),
                                _drawn_manager,
                                auto_insert=True,
                            )
                            manager_auto_now, manager_cfg_now = manager_auto_signature_active()
                        elif _drawn_manager and bool(st.session_state.get("_manager_sig_editing")):
                            save_manager_signature_settings(
                                str(manager_cfg_now.get("manager_name") or ""),
                                str(manager_cfg_now.get("manager_title") or DEFAULT_MANAGER_TITLE),
                                _drawn_manager,
                                auto_insert=True,
                            )
                            manager_auto_now, manager_cfg_now = manager_auto_signature_active()
                        if manager_auto_now:
                            st.session_state.duty_stamp_b64 = str(manager_cfg_now.get("manager_sig_b64") or "")
                        else:
                            st.session_state.duty_stamp_b64 = ""
                        _officer_ok = True
                        if use_saved_officer_sig and saved_officer_sig:
                            st.session_state.officer_auth_mode = "توقيع محفوظ من الإعدادات (تلقائي)"
                            st.session_state.officer_stamp_b64 = saved_officer_sig
                        else:
                            st.session_state.officer_auth_mode = chosen_officer_auth
                            if "بصمة" in chosen_officer_auth:
                                _sg_off = str(st.session_state.get(f"_sg_officer_fp_{_auth_sk}") or "").strip()
                                if not _sg_off:
                                    st.error("التقط بصمة SecuGen للمناوب قبل اعتماد الوثيقة.")
                                    _officer_ok = False
                                else:
                                    st.session_state.officer_stamp_b64 = _sg_off
                            else:
                                shift_sig = str(st.session_state.get("_khafar_shift_officer_sig") or "").strip()
                                live_off = str((st.session_state.get("live_sig_pads") or {}).get("officer") or "").strip()
                                kept_off = str(st.session_state.get("officer_stamp_b64") or "").strip() or live_off
                                if (not kept_off) and bool(st.session_state.get("_khafar_pin_officer_shift", True)) and shift_sig:
                                    kept_off = shift_sig
                                if not kept_off:
                                    st.error("وقّع مستلم الخفر المناوب قبل اعتماد الوثيقة.")
                                    _officer_ok = False
                                else:
                                    st.session_state.officer_stamp_b64 = kept_off
                                    if bool(st.session_state.get("_khafar_pin_officer_shift", True)):
                                        st.session_state["_khafar_shift_officer_sig"] = kept_off
                        _choice_gaps_final = required_choice_errors(form_def.get("fields") or [], current_values, fid)
                        if _choice_gaps_final:
                            st.error("حدد الخيار بدقة قبل الاعتماد والطباعة: " + "، ".join(_choice_gaps_final))
                            _officer_ok = False
                        if _officer_ok:
                            if is_officer_led:
                                st.session_state.citizen_locked = True
                                if not str(st.session_state.get("citizen_auth_mode") or "").strip():
                                    st.session_state.citizen_auth_mode = "توثيق رجل المرور / المناوب"
                            st.session_state.officer_approved = True
                            st.session_state["_kh_qr_ready"] = True
                            _save_archive_after_lock(fid, form_def, current_values, shift)
                            st.success("تم اعتماد الوثيقة. معاينة A4 ورمز التحقق يظهران في هذه الدورة.")
                else:
                    if is_toxicology_form:
                        st.success(
                            f"تم الاعتماد: {TOX_AUTH_ENTITY} — {TOX_AUTH_NAME} ({st.session_state.duty_auth_mode}) • "
                            f"{TOX_OFFICER_SECTION} ({st.session_state.officer_auth_mode})"
                        )
                    else:
                        st.success(
                            f"تم التوثيق: مستلم الخفر المناوب ({st.session_state.officer_auth_mode}) • "
                            f"وحدة الحوادث ({st.session_state.duty_auth_mode})"
                        )
                    if st.session_state.officer_stamp_b64:
                        st.image(base64.b64decode(st.session_state.officer_stamp_b64), caption="ختم التوثيق المعتمد", width=105)
                st.markdown("</div>", unsafe_allow_html=True)

            if st.session_state.officer_approved and not med_ref_missing:
                _ = _render_archive_save_banner()
                if fid == "decl_handover" and _is_agent_role(current_values.get("receiver_role")):
                    party_name_final = current_values.get("agent_name") or "غير محدد"
                    party_id_final = current_values.get("agent_id") or "-"
                    plate_final = current_values.get("plate_no") or "-"
                elif fid == "decl_settlement":
                    party_name_final = current_values.get("p1_name") or "غير محدد"
                    party_id_final = current_values.get("p1_id") or "-"
                    plate_final = current_values.get("p1_vehicle") or "-"
                elif fid == "med_injury":
                    current_values = _sync_med_injury_aliases(current_values)
                    party_name_final = current_values.get("inj1_name") or current_values.get("party_name") or "غير محدد"
                    party_id_final = current_values.get("inj1_id") or current_values.get("party_id") or "-"
                    plate_final = current_values.get("inj1_role") or current_values.get("plate_no") or "-"
                elif fid in ("decl_accident_bail", "decl_bail") or "كفالة" in str(form_def.get("title") or ""):
                    party_name_final = (
                        current_values.get("guarantor_name")
                        or current_values.get("bailed_name")
                        or current_values.get("party_name")
                        or "غير محدد"
                    )
                    party_id_final = (
                        current_values.get("guarantor_id")
                        or current_values.get("bailed_id_nat")
                        or current_values.get("party_id")
                        or "-"
                    )
                    plate_final = (
                        current_values.get("bailed_vehicle")
                        or current_values.get("plate_no")
                        or "-"
                    )
                else:
                    party_name_final = current_values.get("party_name") or current_values.get("driver_name") or "غير محدد"
                    party_id_final = current_values.get("party_id") or current_values.get("driver_id_nat") or "-"
                    plate_final = current_values.get("plate_no") or current_values.get("vehicle_plate_type") or "-"
                party_name_final = _archive_safe_text(party_name_final, "غير محدد")
                party_id_final = _archive_safe_text(party_id_final)
                plate_final = _archive_safe_text(plate_final)
                raw_seal = f"{st.session_state.doc_no}|{fid}|{party_id_final}|{st.session_state.doc_time}"
                verify_hash = "KHF-" + hashlib.sha256(raw_seal.encode("utf-8")).hexdigest()[:16].upper()
                officer_full_final = (st.session_state.officer_full_override or "").strip() or unit_display

                sync_attachments_to_session()
                _atts_now = list(st.session_state.get("attachments") or [])
                if not _atts_now and st.session_state.get("attachment_b64"):
                    _atts_now = parse_attachments(st.session_state.attachment_b64)
                    st.session_state.attachments = _atts_now
                    sync_attachments_to_session()
                _consume_live_sig_bridge()

                # التقاط التواقيع عبر sig_pad ثنائي الاتجاه قبل بناء A4 والحفظ
                collected_sigs = collect_signatures_map()
                live_pads = dict(st.session_state.get("live_sig_pads") or {})
                party_stamps = dict(st.session_state.get("party_stamps") or {})
                for pad_key, pad_b64 in (collected_sigs or {}).items():
                    if not pad_b64:
                        continue
                    live_pads[pad_key] = pad_b64
                    if pad_key not in ("officer", "duty"):
                        party_stamps[pad_key] = pad_b64
                st.session_state.live_sig_pads = live_pads
                st.session_state.party_stamps = party_stamps
                receiver_live = _first_visible_stamp_b64(
                    live_pads.get("citizen"),
                    live_pads.get("p1"),
                    live_pads.get("party_1"),
                    party_stamps.get("party_1"),
                    party_stamps.get("p1"),
                    party_stamps.get("citizen"),
                    st.session_state.get("citizen_stamp_b64"),
                )
                if receiver_live:
                    st.session_state.citizen_stamp_b64 = receiver_live
                    live_pads["citizen"] = receiver_live
                    party_stamps.setdefault("party_1", receiver_live)
                    st.session_state.live_sig_pads = live_pads
                    st.session_state.party_stamps = party_stamps
                if live_pads.get("officer"):
                    st.session_state.officer_stamp_b64 = live_pads["officer"]
                if live_pads.get("duty"):
                    st.session_state.duty_stamp_b64 = live_pads["duty"]

                # تأمين أخير قبل الحفظ/A4: لا تُفقد إفادة textarea أو الرقم المرجعي
                for fld in form_def.get("fields") or []:
                    _fk = str(fld.get("key") or "")
                    if not _fk:
                        continue
                    if current_values.get(_fk) is not None and str(current_values.get(_fk) or "").strip():
                        continue
                    _sess = st.session_state.get(f"inp_{fid}_{_fk}")
                    if _sess is not None and str(_sess).strip():
                        current_values[_fk] = _sess
                if _primary_ref_key and not str(current_values.get(_primary_ref_key) or "").strip():
                    _ref_fill_cands2 = [
                        st.session_state.get(f"manual_ref_inp_{fid}"),
                        st.session_state.get("manual_ref_no"),
                    ]
                    if not med_ref_missing:
                        _ref_fill_cands2.append(st.session_state.get("doc_no"))
                    for _cand in _ref_fill_cands2:
                        _cand_n = normalize_western_digits(str(_cand or "").strip())
                        if _cand_n:
                            current_values[_primary_ref_key] = _cand_n
                            if _primary_ref_key != "incident_no":
                                current_values["incident_no"] = _cand_n
                            break
                current_values = apply_conditional_form_values(fid, current_values, form_def)
                if fid == "decl_hit_run":
                    current_values = _hit_run_mod.inject_kroky_into_fields(current_values, st.session_state)
                live_legal_text = normalize_official_legal_text(form_def["legal_fn"](current_values))

                fields_for_save = stringify_fields_map(current_values)
                if fid == "decl_hit_run":
                    fields_for_save = _hit_run_mod.inject_kroky_into_fields(fields_for_save, st.session_state)
                if party_stamps:
                    fields_for_save["__party_stamps"] = party_stamps
                if live_pads:
                    fields_for_save["__live_sig_pads"] = live_pads
                    for pad_key, pad_b64 in live_pads.items():
                        if pad_b64:
                            fields_for_save[f"__sig_{pad_key}"] = pad_b64
                citizen_b64 = _first_visible_stamp_b64(
                    st.session_state.citizen_stamp_b64,
                    live_pads.get("citizen"),
                    live_pads.get("p1"),
                    live_pads.get("party_1"),
                    party_stamps.get("party_1"),
                    party_stamps.get("p1"),
                    party_stamps.get("citizen"),
                    party_stamps.get("guarantor"),
                    party_stamps.get("bailed"),
                )
                if citizen_b64:
                    live_pads["citizen"] = citizen_b64
                    fields_for_save["__sig_citizen"] = citizen_b64
                    st.session_state.live_sig_pads = live_pads
                officer_b64 = _resolve_stamp_b64(
                    st.session_state.officer_stamp_b64,
                    live_pads.get("officer"),
                    saved_officer_sig,
                )
                duty_b64 = _resolve_stamp_b64(st.session_state.duty_stamp_b64, live_pads.get("duty"))
                mgr_active, mgr_cfg = manager_auto_signature_active()
                if not duty_b64:
                    duty_b64 = str((mgr_cfg or {}).get("manager_sig_b64") or st.session_state.get("manager_sig_b64") or "")
                if mgr_active:
                    duty_b64 = str(mgr_cfg.get("manager_sig_b64") or duty_b64)
                    st.session_state.duty_stamp_b64 = duty_b64
                    st.session_state.duty_auth_mode = MANAGER_AUTH_MODE
                if citizen_b64:
                    st.session_state.citizen_stamp_b64 = citizen_b64
                ready_record = {
                    "doc_no": st.session_state.doc_no,
                    "auto_doc_no": st.session_state.get("auto_doc_no") or st.session_state.doc_no,
                    "form_id": fid,
                    "form_title": form_def.get("official_title") or _form_display_title(form_def, current_values, fid),
                    "category": form_def["category"],
                    "party_name": party_name_final,
                    "party_id": party_id_final,
                    "plate_no": plate_final,
                    "gps_coords": shift["default_gps"],
                    "created_at": st.session_state.doc_time,
                    "fields": fields_for_save,
                    "legal_text": live_legal_text,
                    "citizen_stamp_b64": citizen_b64,
                    "citizen_auth_mode": st.session_state.citizen_auth_mode,
                    "officer_stamp_b64": officer_b64,
                    "saved_officer_sig_b64": saved_officer_sig,
                    "attachment_b64": st.session_state.attachment_b64 or serialize_attachments(_atts_now),
                    "attachments": list(_atts_now),
                    "show_attachments_in_print": bool(st.session_state.get("show_attachments_in_print", True)),
                    "officer_full": officer_full_final,
                    "duty_full": (mgr_cfg.get("display_name") if mgr_active else duty_display),
                    "dept_name": shift["dept_name"],
                    "verify_hash": verify_hash,
                    "officer_auth_mode": st.session_state.officer_auth_mode,
                    "duty_auth_mode": MANAGER_AUTH_MODE if mgr_active else st.session_state.duty_auth_mode,
                    "duty_stamp_b64": duty_b64,
                    "receiver_name": st.session_state.receiver_name if (is_med_form or is_letter_form) else "",
                    "receiver_role": st.session_state.receiver_role if (is_med_form or is_letter_form) else "",
                    "party_stamps": party_stamps,
                    "live_sig_pads": live_pads,
                    "signatures_json": json.dumps(collect_signatures_map({
                        "party_stamps": party_stamps,
                        "live_sig_pads": live_pads,
                        "citizen_stamp_b64": citizen_b64,
                        "officer_stamp_b64": officer_b64,
                        "duty_stamp_b64": duty_b64,
                        "fields": fields_for_save,
                    }), ensure_ascii=False),
                }

                # معاينة بلا لوحات canvas فارغة — التواقيع من sig_pad تظهر كـ <img> فقط
                _sigs_for_html = collect_signatures_map(ready_record)
                ready_record = _refresh_settlement_legal_text(ready_record)
                ready_record["signatures_json"] = json.dumps(_sigs_for_html, ensure_ascii=False)
                _doc_cache_key = _approved_document_cache_key(ready_record)
                a4_html = _cached_active_doc_html(_doc_cache_key)
                if not a4_html:
                    try:
                        a4_html = build_official_a4_html(
                            ready_record, form_def, logo_b64_global, interactive_sig=False
                        )
                        a4_html = embed_signatures_in_html(a4_html, _sigs_for_html)
                        _store_active_doc_html(_doc_cache_key, a4_html, str(ready_record.get("doc_no") or ""))
                    except Exception as _a4_exc:
                        a4_html = str(ready_record.get("archived_html") or "").strip()
                        if not a4_html:
                            a4_html = (
                                '<div dir="rtl" style="text-align:right;font-family:Tahoma,Arial,sans-serif">'
                                + html.escape(str(live_legal_text or ready_record.get("legal_text") or ""))
                                + "</div>"
                            )
                        st.warning(f"تعذر تجهيز معاينة A4، وسيُحفظ النص الرسمي في الأرشيف: {_a4_exc}")
                ready_record["archived_html"] = a4_html
                ready_record["_kh_a4_prebuilt"] = True
                st.write("")

                _, _ens_hash = ensure_device_identity(allow_new=True)
                hash_now = DEVICE_HASH or _ens_hash or "KHAFAR-LOCAL"
                ref_number = str(ready_record.get("doc_no") or "").strip()
                st.session_state["_khafar_pending_archive_rec"] = ready_record

                # حفظ وتحديث مضمون فور اعتماد الوثيقة وإصدار QR (بما فيها المحاضر والإحالات بلا توقيع مرسوم)
                _sig_dirty = bool(st.session_state.pop("_khafar_sig_dirty", False))
                _manual_req = bool(st.session_state.pop("_khafar_save_requested", False))
                _rec_fp_payload = json.dumps(
                    [
                        ref_number,
                        fid,
                        ready_record.get("legal_text") or "",
                        ready_record.get("signatures_json") or "",
                        ready_record.get("attachment_b64") or "",
                        ready_record.get("officer_full") or "",
                        ready_record.get("duty_full") or "",
                        ready_record.get("receiver_name") or "",
                        ready_record.get("receiver_role") or "",
                        ready_record.get("citizen_auth_mode") or "",
                        ready_record.get("officer_auth_mode") or "",
                        ready_record.get("duty_auth_mode") or "",
                    ],
                    ensure_ascii=False,
                )
                _approved_fp = hashlib.sha256(_rec_fp_payload.encode("utf-8")).hexdigest()[:24]
                _fp_sess_key = f"_kh_approved_saved_fp_{fid}_{ref_number}"
                _needs_db_save = bool(
                    ref_number
                    and (
                        _sig_dirty
                        or _manual_req
                        or st.session_state.get(_fp_sess_key) != _approved_fp
                        or not doc_exists_in_archive(ref_number, hash_now, fid)
                    )
                )
                _just_saved_ok = False
                _save_failed = False
                _save_result = None
                if _needs_db_save:
                    try:
                        _save_result = save_archive_record_now(ready_record, hash_now)
                        _just_saved_ok = bool(_save_result.get("local_ok") or _save_result.get("ok"))
                        if _save_result.get("local_ok"):
                            st.session_state[_fp_sess_key] = _approved_fp
                            st.session_state["_khafar_pending_archive_rec"] = ready_record
                        if not _just_saved_ok:
                            _save_failed = True
                            st.error(str(_save_result.get("error") or "تعذّر حفظ الوثيقة في الأرشيف."))
                    except Exception as _sig_save_exc:
                        _save_failed = True
                        _just_saved_ok = False
                        st.error(f"تعذّر حفظ الوثيقة في الأرشيف: {_sig_save_exc}")

                if (not _save_failed) and _just_saved_ok:
                    st.success(
                        f"تم الحفظ السحابي بنجاح للوثيقة ({ref_number}). عدد سجلات الأرشيف الآن: {int((_save_result or {}).get('total_count') or 0)}"
                    )
                elif (not _save_failed) and (
                    ref_number and doc_exists_in_archive(ref_number, hash_now, fid)
                ) and not _needs_db_save:
                    st.success(f"✅ الوثيقة معتمدة ومحفوظة في الأرشيف ({ref_number}).")
                if _just_saved_ok:
                    purge_closed_form_runtime(clear_form_media=False, clear_pdf_keys=False)
                from khafar_pdf_slot import consume_pdf_prepare_save, render_queued_pdf
                if consume_pdf_prepare_save("acc_live") and ref_number and not _save_failed:
                    try:
                        _pdf_save = save_archive_record_now(ready_record, hash_now)
                        if _pdf_save.get("ok"):
                            st.session_state[_fp_sess_key] = _approved_fp
                            st.success(
                                f"تم الحفظ السحابي بنجاح. عدد سجلات الأرشيف الآن: {int(_pdf_save.get('total_count') or 0)}"
                            )
                        else:
                            st.error(str(_pdf_save.get("error") or "تعذّر حفظ الوثيقة عند تجهيز PDF."))
                    except Exception as _pdf_save_exc:
                        st.error(f"تعذّر حفظ الوثيقة عند تجهيز PDF: {_pdf_save_exc}")
                render_queued_pdf(
                    a4_html,
                    file_name=f"{ref_number or 'محضر_رسمي'}.pdf",
                    key_prefix="acc_live",
                    prepare_now=True,
                )

    _ = _render_archive_save_notice()


# =====================================================================
# القسم الثاني: الأرشيف المحلي
# =====================================================================
elif st.session_state.nav_tab == "الأرشيف المحلي":
    _takmeel_reg_done = _ensure_takmeel_forms_registered()
    del _takmeel_reg_done
    try:
        if not st.session_state.get("_kh_archive_fields_healed_once"):
            _heal_local_archive_fields_once()
            st.session_state["_kh_archive_fields_healed_once"] = True
    except Exception:
        pass
    st.markdown("""
    <div class="sec-heading-green">
        <span style="font-size:20px; font-weight:800; color:#064E3B;">🗂️ الأرشيف المحلي للوثائق الميدانية المقفلة</span>
    </div>
    """, unsafe_allow_html=True)

    if st.button("فحص اتصال الخزنة السحابية", key="kh_vault_write_probe", width="content"):
        with st.spinner("جاري اختبار الكتابة الفعلية في مستودع الخزنة..."):
            st.session_state["_kh_vault_write_probe"] = khafar_cloud_vault.probe_vault_write_access()
    _probe = st.session_state.get("_kh_vault_write_probe")
    if isinstance(_probe, dict) and _probe:
        _probe_code = int(_probe.get("http_code") or 0)
        if _probe.get("ok"):
            st.success(
                f"اتصال الخزنة ناجح. المستودع: {_probe.get('repo') or '—'} — HTTP {_probe_code or 200}."
            )
        else:
            _probe_err = str(_probe.get("error") or "رُفض اختبار الكتابة دون رسالة.")
            st.error(f"رُفض اتصال الخزنة (HTTP {_probe_code or '؟'}): {_probe_err}")

    _arch_section_counts = count_archive_sections_db()
    _arch_filter_items = (
        (_kh_arch_sec.ARCH_SECTION_ALL, "📂 الكل"),
        (_kh_arch_sec.ARCH_SECTION_DECL, "✍️ إقرارات الحوادث"),
        (_kh_arch_sec.ARCH_SECTION_MIN, "🚓 محاضر نظامية"),
        (_kh_arch_sec.ARCH_SECTION_MED, "🚑 طبية وجنائية"),
        (_kh_arch_sec.ARCH_SECTION_SAIR, "🚦 وحدة السير"),
    )
    if st.session_state.get("arch_section_filter") not in {
        _kh_arch_sec.ARCH_SECTION_ALL,
        *_kh_arch_sec.ARCH_SECTION_KEYS,
    }:
        st.session_state.arch_section_filter = _kh_arch_sec.ARCH_SECTION_ALL
    st.markdown('<div class="kh-arch-filter-mark"></div>', unsafe_allow_html=True)
    _arch_filter_cols = st.columns(5, gap="small", wrap=True)
    for _idx, (_sec_key, _sec_short) in enumerate(_arch_filter_items):
        _sec_n = int(_arch_section_counts.get(_sec_key) or 0)
        _sec_full = _kh_arch_sec.ARCH_SECTION_LABELS.get(_sec_key) or _sec_short
        _sec_hint = _kh_arch_sec.ARCH_SECTION_HINTS.get(_sec_key) or _sec_full
        with _arch_filter_cols[_idx]:
            if st.button(
                f"{_sec_short}\n({_sec_n})",
                key=f"arch_sec_btn_{_sec_key}",
                type="primary" if st.session_state.arch_section_filter == _sec_key else "secondary",
                use_container_width=True,
                help=f"{_sec_full} — {_sec_hint}",
            ):
                st.session_state.arch_section_filter = _sec_key
                st.session_state["_arch_page"] = 1
                safe_rerun()
    st.caption(
        f"{_kh_arch_sec.ARCH_SECTION_LABELS.get(st.session_state.arch_section_filter)} "
        f"({int(_arch_section_counts.get(st.session_state.arch_section_filter) or 0)})"
        " — الأعداد من كامل الأرشيف وتطابق زر الأرشيف في الشريط العلوي."
    )

    if st.button(
        "مزامنة شاملة الآن",
        type="primary",
        width="stretch",
        key="kh_full_resync_now",
        help="يسحب كل ملفات الشهور من الخزنة السحابية، يدمجها، ثم يمسح كاش العدّاد والقائمة ويعيد رسم الصفحة.",
    ):
        try:
            st.session_state.pop("_kh_vault_full_resync_v2", None)
            st.session_state.pop("_kh_vault_pull_once", None)
        except Exception:
            pass
        try:
            khafar_cloud_vault.invalidate_remote_shard_caches()
        except Exception:
            pass
        with st.spinner("جاري سحب ودمج سجلات الخزنة السحابية..."):
            _run_kh_vault_full_resync_v2(force=True)
        _clear_archive_count_caches(clear_all_data=True)
        safe_rerun()
    _resync_diag = st.session_state.get("_kh_vault_resync_diag")
    if isinstance(_resync_diag, dict) and _resync_diag:
        _render_vault_resync_diag(_resync_diag)

    st.checkbox(
        "أؤكد تصفير قاعدة الأرشيف المحلية بعد أخذ نسخة احتياطية سحابية كاملة",
        key="kh_rebuild_archive_confirm",
    )
    if st.button(
        "إعادة بناء الأرشيف من الصفر واستعادة المحفوظ سحابياً",
        type="primary",
        width="stretch",
        key="kh_rebuild_archive_from_cloud",
        disabled=not bool(st.session_state.get("kh_rebuild_archive_confirm")),
        help="يتحقق من اتصال الخزنة، يحفظ نسخة احتياطية سحابية، يعيد بناء الفهرس، ثم يستعيد كل المحاضر في قاعدة جديدة.",
    ):
        with st.spinner("جاري حماية الخزنة وإعادة بناء الأرشيف من الصفر..."):
            _rebuild_report = khafar_cloud_vault.reset_and_rebuild_archive_from_cloud(str(DB_PATH or ""))
        st.session_state["_kh_rebuild_archive_report"] = _rebuild_report if isinstance(_rebuild_report, dict) else {
            "ok": False,
            "error": "نتيجة إعادة البناء غير صالحة.",
        }
        _clear_archive_count_caches(clear_all_data=True)
        safe_rerun()
    _rebuild_report = st.session_state.get("_kh_rebuild_archive_report")
    if isinstance(_rebuild_report, dict) and _rebuild_report:
        if _rebuild_report.get("ok"):
            _sec = _rebuild_report.get("section_counts") if isinstance(_rebuild_report.get("section_counts"), dict) else {}
            st.success(
                "اكتملت إعادة بناء الأرشيف. "
                f"النسخة الاحتياطية: {_rebuild_report.get('backup_path') or '—'} — "
                f"المستعاد: {int(_rebuild_report.get('restored_count') or 0)} — "
                f"تطابق الفهرس: {'نعم' if _rebuild_report.get('index_matches_months') else 'لا'}."
            )
            st.caption(
                "توزيع الأقسام: "
                f"إقرارات الحوادث {int(_sec.get(_kh_arch_sec.ARCH_SECTION_DECL) or 0)}، "
                f"المحاضر النظامية {int(_sec.get(_kh_arch_sec.ARCH_SECTION_MIN) or 0)}، "
                f"الطبية والجنائية {int(_sec.get(_kh_arch_sec.ARCH_SECTION_MED) or 0)}، "
                f"وحدة السير {int(_sec.get(_kh_arch_sec.ARCH_SECTION_SAIR) or 0)}."
            )
        else:
            st.error(str(_rebuild_report.get("error") or "تعذرت إعادة بناء الأرشيف."))

    search_q = st.text_input(
        "بحث في الأرشيف",
        placeholder="الرقم المرجعي، رقم الهوية، رقم اللوحة، اسم الطرف",
        key="arch_search_q",
    )
    st.session_state.setdefault("arch_show_all_dept_records", True)
    show_all_dept = bool(
        st.toggle(
            "عرض جميع سجلات القسم المحفوظة على السيرفر",
            key="arch_show_all_dept_records",
            help="مفيد على الآيفون عند اختفاء كوكي الجهاز: يعرض كل وثائق القسم دون الاعتماد على device_hash فقط.",
        )
    )
    records = []
    try:
        records = search_records_db(search_q, DEVICE_HASH, all_devices=show_all_dept)
        if search_q and not records:
            pool = search_records_db("", DEVICE_HASH, all_devices=show_all_dept)
            needle = re.sub(r"\D+", "", str(search_q or ""))
            if needle:
                records = [
                    item
                    for item in (pool or [])
                    if needle in re.sub(r"\D+", "", str((item or {}).get("doc_no") or ""))
                ]
        records = [_normalize_archive_list_record(item) for item in (records or [])]
    except Exception:
        try:
            records = [_normalize_archive_list_record(item) for item in _fallback_local_archive_list()]
        except Exception:
            records = _fallback_local_archive_list()
    _arch_section_now = str(st.session_state.get("arch_section_filter") or _kh_arch_sec.ARCH_SECTION_ALL)
    if _arch_section_now != _kh_arch_sec.ARCH_SECTION_ALL:
        records = [
            item
            for item in (records or [])
            if _kh_arch_sec.record_matches_archive_section(item, _arch_section_now)
        ]
    _date_from = str(st.session_state.get("arch_date_from") or st.session_state.get("arch_filter_date_from") or "").strip()
    _date_to = str(st.session_state.get("arch_date_to") or st.session_state.get("arch_filter_date_to") or "").strip()
    if _date_from or _date_to:
        def _arch_created_key(item: dict) -> str:
            return str((item or {}).get("created_at") or "")

        if _date_from:
            records = [item for item in (records or []) if _arch_created_key(item) >= _date_from]
        if _date_to:
            records = [item for item in (records or []) if _arch_created_key(item) <= _date_to + "\uffff"]
    _page_size = 20
    _page_sig = f"{search_q}|{int(bool(show_all_dept))}|{_arch_section_now}|{_date_from}|{_date_to}"
    if st.session_state.get("_arch_page_sig") != _page_sig:
        st.session_state["_arch_page_sig"] = _page_sig
        st.session_state["_arch_page"] = 1
    _total_records = len(records)
    _page_count = max(1, (_total_records + _page_size - 1) // _page_size)
    _page_now = int(st.session_state.get("_arch_page") or 1)
    if _page_now < 1:
        _page_now = 1
    if _page_now > _page_count:
        _page_now = _page_count
    st.session_state["_arch_page"] = _page_now
    _page_start = (_page_now - 1) * _page_size
    page_records = records[_page_start:_page_start + _page_size]

    def _prepare_archive_a4(rec_light: dict) -> tuple[dict, str]:
        """حمّل السجل الكامل وابنِ HTML فقط عند الطلب (معاينة/تنزيل/تعديل)."""
        rec_id = int(rec_light.get("id") or 0)
        try:
            khafar_cloud_vault.fetch_record_media_if_missing(
                rec_id,
                str(rec_light.get("doc_no_raw") or rec_light.get("doc_no") or ""),
                DB_PATH,
            )
        except Exception:
            pass
        full = get_record_by_id(rec_id) or dict(rec_light)
        raw_doc_no = str(full.get("doc_no") or rec_light.get("doc_no_raw") or rec_light.get("doc_no") or "")
        try:
            full = _heal_record_fields_in_memory(full)
        except Exception:
            pass
        full = _bind_offline_officer_identity(full)
        if raw_doc_no:
            full["doc_no"] = raw_doc_no
        f_def = TRAFFIC_FORMS.get(full.get("form_id") or "")
        arch_fields = _record_fields_map(full)
        if not _public_fields_have_data(arch_fields):
            try:
                restored_full = _heal_record_fields_in_memory(full)
                arch_fields = restored_full.get("fields") if isinstance(restored_full.get("fields"), dict) else arch_fields
                full = {**full, **{k: restored_full.get(k) for k in ("party_name", "party_id", "plate_no", "fields", "fields_json") if k in restored_full}}
            except Exception:
                pass
        if not isinstance(arch_fields, dict):
            arch_fields = {}
        arch_sigs = {}
        raw_sigs = full.get("signatures_json")
        if isinstance(raw_sigs, str) and raw_sigs.strip():
            try:
                parsed_sigs = json.loads(raw_sigs)
                if isinstance(parsed_sigs, dict):
                    arch_sigs = parsed_sigs
            except Exception:
                arch_sigs = {}
        elif isinstance(raw_sigs, dict):
            arch_sigs = raw_sigs
        if isinstance(arch_fields, dict):
            party_from_fields = arch_fields.get("__party_stamps") or {}
            live_from_fields = arch_fields.get("__live_sig_pads") or {}
            if not isinstance(party_from_fields, dict):
                party_from_fields = {}
            if not isinstance(live_from_fields, dict):
                live_from_fields = {}
            merged_party = {**party_from_fields, **{k: v for k, v in arch_sigs.items() if k not in ("officer", "duty")}}
            merged_live = {**live_from_fields, **arch_sigs}
            full = {
                **full,
                "fields": arch_fields,
                "party_stamps": merged_party,
                "live_sig_pads": merged_live,
                "citizen_stamp_b64": _first_visible_stamp_b64(
                    full.get("citizen_stamp_b64"),
                    arch_sigs.get("citizen"),
                    arch_sigs.get("p1"),
                    arch_sigs.get("party_1"),
                    arch_sigs.get("guarantor"),
                    merged_party.get("party_1"),
                    merged_live.get("party_1"),
                ),
                "officer_stamp_b64": full.get("officer_stamp_b64") or arch_sigs.get("officer") or "",
                "duty_stamp_b64": full.get("duty_stamp_b64") or arch_sigs.get("duty") or "",
                "signatures_json": raw_sigs if isinstance(raw_sigs, str) else json.dumps(arch_sigs, ensure_ascii=False),
                "_archive_view": True,
            }
        arch_sigs_only = collect_signatures_map(full, include_session=False)
        saved_html = str(full.get("archived_html") or "").strip()
        _arch_fid = str(full.get("form_id") or "")
        _arch_cat = str(full.get("category") or "")
        _is_takmeel_arch = _arch_cat == "تكميل" or _arch_fid.startswith("tak_")
        _is_sair_arch = (
            _arch_cat == "السير"
            or _arch_fid.startswith("sair_")
            or _arch_fid == SAIR_FORM_ID
        )
        _is_custom_a4_arch = _arch_fid in {
            "letter_body_release",
            "decl_review_visit",
            "min_patrol_breakdown",
            "invest_s1j1",
            "min_scene_inspect",
            "sair_review_decl",
        }
        _offline_official_arch = False
        try:
            _offline_official_arch = str((arch_fields or {}).get("offline_official_upgraded") or "") == "1"
        except Exception:
            _offline_official_arch = False
        if (_is_takmeel_arch or _is_sair_arch or _is_custom_a4_arch or _offline_official_arch) and saved_html:
            arch_html = embed_signatures_in_html(saved_html, arch_sigs_only) if 'slot_' in saved_html else saved_html
            if _is_sair_arch and '<table class="hdr-tbl">' in arch_html and "kh-legacy-hdr-patch" not in arch_html:
                _sair_hdr_patch = (
                    '<style id="kh-legacy-hdr-patch">'
                    '.a4-outer-sheet .hdr-tbl,.hdr-tbl{width:100%!important;max-width:100%!important;table-layout:fixed!important;border-collapse:collapse!important}'
                    '.a4-outer-sheet .hdr-tbl td.hdr-right,.hdr-right{width:31%!important;text-align:center!important;font-size:12.8px!important;line-height:1.5!important;white-space:nowrap!important;overflow:hidden!important}'
                    '.a4-outer-sheet .hdr-tbl td.hdr-right div,.hdr-right div{text-align:center!important;white-space:nowrap!important;word-break:keep-all!important;overflow-wrap:normal!important}'
                    '.a4-outer-sheet .hdr-tbl td.hdr-center,.hdr-center{width:40%!important;text-align:center!important;padding:2px 6px!important}'
                    '.a4-outer-sheet .hdr-tbl td.hdr-left,.hdr-left{width:29%!important;text-align:right!important;font-size:12.2px!important;padding:2px 10px 2px 4px!important;overflow:hidden!important}'
                    '.a4-outer-sheet .hdr-tbl td.hdr-left div{white-space:nowrap!important;word-break:keep-all!important}'
                    '.a4-outer-sheet .doc-badge,.doc-badge{font-size:13.2px!important;padding:4px 11px!important;max-width:100%!important;white-space:normal!important;line-height:1.35!important}'
                    '</style>'
                )
                arch_html = arch_html.replace("</head>", _sair_hdr_patch + "</head>", 1) if "</head>" in arch_html else (_sair_hdr_patch + arch_html)
        else:
            rebuilt_html = ""
            if not saved_html:
                rebuilt_html = _rebuild_missing_archive_html(full, arch_fields if isinstance(arch_fields, dict) else {}, logo_b64_global)
            if rebuilt_html:
                arch_html = rebuilt_html
            else:
                full = _refresh_settlement_legal_text(full)
                arch_html = build_official_a4_html(full, f_def, logo_b64_global, interactive_sig=False)
            arch_html = embed_signatures_in_html(arch_html, arch_sigs_only)
        officer_full_now = str(full.get("officer_full") or "").strip()
        officer_rank_now = str(full.get("officer_rank") or "").strip()
        if officer_full_now and officer_rank_now and officer_rank_now not in str(arch_html or ""):
            officer_name_now = str(full.get("officer_name") or "").strip()
            if officer_name_now and officer_name_now in str(arch_html or ""):
                arch_html = str(arch_html or "").replace(officer_name_now, officer_full_now, 1)
        return full, arch_html

    if not records:
        st.info("لا توجد سجلات محفوظة" + (" على السيرفر." if show_all_dept else " على هذا الجهاز."))
    else:
        _shown_from = _page_start + 1
        _shown_to = min(_page_start + len(page_records), _total_records)
        st.caption(
            f"الصفحة {_page_now} من {_page_count} — عرض {_shown_from}–{_shown_to} من {_total_records}"
        )
        _nav_prev, _nav_next = st.columns(2)
        with _nav_prev:
            if st.button("السابق", key="arch_page_prev", disabled=_page_now <= 1, width="stretch"):
                st.session_state["_arch_page"] = _page_now - 1
                safe_rerun()
        with _nav_next:
            if st.button("التالي", key="arch_page_next", disabled=_page_now >= _page_count, width="stretch"):
                st.session_state["_arch_page"] = _page_now + 1
                safe_rerun()
        _archive_preview_guard = _enforce_single_archive_a4_preview()
        del _archive_preview_guard
        for r in page_records:
            rec_raw = r.get("id")
            rec_key = str(rec_raw if rec_raw is not None else r.get("doc_no") or "").strip()
            confirm_key = f"confirm_del_{rec_key}"
            pending_delete = bool(st.session_state.get(confirm_key))
            with st.expander(
                f"📌 {_archive_safe_text(r.get('form_title'), r.get('form_id') or 'وثيقة')}  —  "
                f"{_archive_safe_text(r.get('party_name'), 'غير محدد')}  |  "
                f"اللوحة: {_archive_safe_text(r.get('plate_no'))}  |  "
                f"({_archive_safe_text(r.get('doc_no'), '-')})",
                expanded=pending_delete,
            ):
                c_info, c_edit, c_dl, c_del = st.columns([2.4, 1.2, 1, 1])
                with c_info:
                    st.write(
                        f"**رقم الهوية:** `{_archive_safe_text(r.get('party_id'))}`  |  "
                        f"**الوقت:** `{_archive_safe_text(r.get('created_at'))}`  |  "
                        f"**التوثيق:** {_archive_safe_text(r.get('citizen_auth_mode'), '-')}"
                    )
                    st.write(f"**ختم التحقق الرقمي:** `{_archive_safe_text(r.get('verify_hash'), '-')}`")
                    st.caption(f"التصنيف: {_archive_safe_text(r.get('category'), '-')}")
                with c_edit:
                    if st.button("✏️ استدعاء وتعديل كسجل جديد", key=f"edit_{r['id']}", use_container_width=True):
                        full_rec, _ = _prepare_archive_a4(r)
                        st.session_state["_pending_archive_recall"] = dict(full_rec)
                        safe_rerun()
                with c_dl:
                    prep_key = f"prep_dl_{r['id']}"
                    if st.button("⬇️ تجهيز نسخة للتنزيل", key=prep_key, use_container_width=True):
                        _full_dl, _html_dl = _prepare_archive_a4(r)
                        st.session_state[f"_arch_dl_html_{r['id']}"] = _html_dl
                        st.session_state[f"_arch_dl_name_{r['id']}"] = f"{_full_dl.get('doc_no') or r.get('doc_no') or 'doc'}.html"
                    ready_html = st.session_state.get(f"_arch_dl_html_{r['id']}")
                    if ready_html:
                        st.download_button(
                            "⬇️ تنزيل A4",
                            data=str(ready_html).encode("utf-8"),
                            file_name=str(st.session_state.get(f"_arch_dl_name_{r['id']}") or f"{r.get('doc_no')}.html"),
                            mime="text/html",
                            key=f"dl_{r['id']}",
                            use_container_width=True,
                        )
                with c_del:
                    if pending_delete:
                        yes_del = st.button(
                            "نعم، احذف نهائياً",
                            key=f"confirm_del_yes_{rec_key}",
                            use_container_width=True,
                        )
                        no_del = st.button(
                            "إلغاء",
                            key=f"confirm_del_no_{rec_key}",
                            use_container_width=True,
                        )
                        if yes_del:
                            removed = delete_record_db(rec_raw if rec_raw is not None else rec_key, DEVICE_HASH, force=True)
                            st.session_state.pop(confirm_key, None)
                            if removed:
                                _forget_archive_session(rec_key, str(r.get("doc_no") or ""))
                                st.toast("✅ تم حذف السجل نهائياً")
                                safe_rerun()
                            else:
                                st.error("تعذر حذف السجل من قاعدة البيانات.")
                        elif no_del:
                            st.session_state[confirm_key] = False
                            safe_rerun()
                    elif st.button("🗑️ حذف السجل", key=f"del_{rec_key}", use_container_width=True):
                        st.session_state[confirm_key] = True
                        safe_rerun()

                if st.toggle(
                    "👁️ عرض معاينة الوثيقة (A4)",
                    key=f"chk_prev_{r['id']}",
                    persist_state="session",
                ):
                    st.session_state["_arch_active_prev"] = f"chk_prev_{r['id']}"
                    _full_prev, arch_html = _prepare_archive_a4(r)
                    from khafar_pdf_slot import render_queued_pdf
                    render_queued_pdf(
                        arch_html,
                        file_name=f"{_full_prev.get('doc_no') or r.get('doc_no') or 'محضر'}.pdf",
                        key_prefix=f"arch_{r['id']}",
                        show_preview=True,
                        prepare_now=True,
                    )


# =====================================================================
# القسم الثالث: الإحصائيات ومؤشرات الأداء الميداني
# =====================================================================
elif st.session_state.nav_tab == "الإحصائيات":
    all_archived = search_records_db("", DEVICE_HASH, all_devices=True)
    try:
        _stats_view = _load_stats_module()
        _stats_view.configure(DB_PATH)
        _stats_rendered = _stats_view.render_stats_dashboard(
            archive_records=all_archived,
            current_officer_name=unit_display,
        )
        del _stats_rendered
    except Exception as _stats_exc:
        st.error(f"تعذّر فتح لوحة الإحصائيات: {_stats_exc}")

# =====================================================================

# =====================================================================
# القسم الرابع: الإعدادات والبصمة (مناوبة الخفر + OTG مدمجان)
# =====================================================================
elif st.session_state.nav_tab == "الإعدادات والبصمة":
    st.markdown(
        """
<div style="border:1px solid #C5A059;border-radius:16px;padding:14px 16px;margin:8px 0 12px;background:linear-gradient(135deg,#064E3B 0%,#0A211A 100%);">
  <div style="color:#C5A059;font-size:12px;font-weight:700;letter-spacing:.04em;">قسم مرور العارضة</div>
  <div style="color:#ffffff;font-size:18px;font-weight:800;margin-top:2px;">الإعدادات</div>
</div>
        """,
        unsafe_allow_html=True,
    )
    try:
        if _khafar_ram_guard is None:
            import khafar_ram_guard as _khafar_ram_guard_settings
        else:
            _khafar_ram_guard_settings = _khafar_ram_guard
        _khafar_ram_guard_settings.render_ram_guard_card()
    except Exception:
        st.caption("تعذر قراءة حالة ذاكرة السيرفر في هذه اللحظة.")
    if st.session_state.get("settings_main") not in ("sign", "program"):
        st.session_state.settings_main = "sign"
    if st.session_state.get("settings_prog") not in ("cloud", "gps", "import", "admin"):
        st.session_state.settings_prog = "cloud"
    _main_labels = [
        ("sign", "✍️ إعداد التوقيع"),
        ("program", "⚙️ إعدادات البرنامج"),
    ]
    _main_cols = st.columns(2)
    for _i, (_mk, _ml) in enumerate(_main_labels):
        with _main_cols[_i]:
            if st.button(
                _ml,
                key=f"settings_main_btn_{_mk}",
                type="primary" if st.session_state.settings_main == _mk else "secondary",
                use_container_width=True,
            ):
                st.session_state.settings_main = _mk
                safe_rerun()
    _show_sign = st.session_state.settings_main == "sign"
    _show_prog = st.session_state.settings_main == "program"
    _prog = st.session_state.settings_prog
    _settings_show_admin = _show_prog and _prog == "admin"
    _settings_show_import = _show_prog and _prog == "import"

    if _show_sign:
        st.markdown(
            """
<div style="background:#FFFFFF;border:1px solid #C5A059;border-radius:16px;padding:16px 16px 14px;margin:12px 0;">
  <div style="color:#064E3B;font-size:17px;font-weight:800;">بطاقة الهوية الميدانية والتوقيع الشخصي</div>
  <div style="margin-top:8px;background:#F7F6F2;border:1px solid #C5A059;border-radius:10px;padding:8px 10px;color:#064E3B;font-weight:700;">🔒 بياناتك وتوقيعك محفوظة على جهازك الشخصي فقط ولا تظهر لأي مستخدم آخر</div>
</div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("##### بيانات المناوب المستلم")
        if "settings_officer_name" not in st.session_state:
            st.session_state["settings_officer_name"] = shift.get("officer_name") or ""
        if "settings_duty_name" not in st.session_state:
            st.session_state["settings_duty_name"] = shift.get("duty_name") or ""
        if "settings_officer_rank" not in st.session_state:
            st.session_state["settings_officer_rank"] = shift.get("officer_rank") or "مستلم الخفر المناوب"
        if "settings_duty_rank" not in st.session_state:
            st.session_state["settings_duty_rank"] = shift.get("duty_rank") or "وحدة الحوادث"
        s_oname = st.text_input("اسم ورتبة مستلم الخفر المناوب", key="settings_officer_name")
        s_dname = st.text_input("اسم المناوب المرافق (اختياري)", key="settings_duty_name")
        with st.expander("تخصيص مسميات خانات التوثيق (اختياري)", expanded=False):
            st.text_input("القسم", value=shift["dept_name"] or "قسم مرور العارضة", disabled=True)
            s_orank = st.text_input("خانة التوثيق الأولى", key="settings_officer_rank")
            s_drank = st.text_input("خانة المصادقة الثانية", key="settings_duty_rank")
        save_col, clear_col = st.columns(2)
        with save_col:
            save_shift = st.button("💾 حفظ البيانات", type="primary", use_container_width=True, key="shift_save_btn")
        with clear_col:
            clear_shift = st.button("🗑️ مسح", use_container_width=True, key="shift_clear_btn")
        if clear_shift:
            clear_device_shift(DEVICE_HASH)
            st.session_state[DUTY_SIG_KEY] = ""
            st.session_state["wipe_device_shift"] = True
            _bump_device_sync_nonce()
            st.success("تم مسح اسم المناوبة وبيانات هذا الجهاز (بما فيها توقيع مستلم الخفر المناوب) من المتصفح.")
            safe_rerun()
        if save_shift:
            if not _cookie_uid_ready:
                st.caption("⏳ تتم مزامنة تعريف الجهاز مع المتصفح — الحفظ بالمعرّف الاحتياطي متاح الآن.")
            _persist_officer_device_profile(
                officer_name=s_oname,
                duty_name=s_dname,
                officer_rank=s_orank or "مستلم الخفر المناوب",
                duty_rank=s_drank or "وحدة الحوادث",
                signature_b64=str(st.session_state.get(DUTY_SIG_KEY) or shift.get(DUTY_SIG_KEY) or ""),
                gps=shift.get("default_gps") or "",
            )
            st.success("تم حفظ البيانات على هذا الجهاز فقط.")
            safe_rerun()

        st.markdown("##### التوقيع الإلكتروني المعتمد")
        personal_sig = str(st.session_state.get(DUTY_SIG_KEY) or shift.get(DUTY_SIG_KEY) or "").strip()
        editing_sig = bool(st.session_state.get("_duty_sig_editing"))
        if personal_sig and not editing_sig:
            st.markdown(
                "<div style='background:#FFFFFF;border:1px solid #C5A059;border-radius:16px;"
                "padding:16px;text-align:center;margin:8px 0;'>"
                "<div style='display:inline-block;background:#064E3B;color:#FFFFFF;font-weight:800;"
                "border-radius:999px;padding:6px 12px;margin-bottom:12px;'>"
                "✅ التوقيع معتمد وجاهز للإدراج التلقائي في المحاضر</div><br/>"
                f"<img alt='توقيعي' src='data:image/png;base64,{personal_sig}' "
                "style='background:#FFFFFF;max-width:260px;height:auto;border:1px solid #E7E2D6;border-radius:8px;padding:8px;'/>"
                "</div>",
                unsafe_allow_html=True,
            )
            if st.button("🔄 تحديث / إعادة رسم التوقيع", use_container_width=True, key="duty_sig_change_btn"):
                st.session_state["_duty_sig_draft"] = ""
                st.session_state["_duty_sig_editing"] = True
                st.session_state.pop("_sigpad_ts_officer_personal", None)
                safe_rerun()
        else:
            officer_pad_val = sig_pad(
                key="officer_settings_sig_pad",
                title="ارسم توقيعك هنا",
                subtitle="",
                saved=_sig_pad_image_arg(str(st.session_state.get("_duty_sig_draft") or "")),
                initial_image=_sig_pad_image_arg(str(st.session_state.get("_duty_sig_draft") or "")),
                ls_key=DUTY_SIG_LS_KEY,
                pad_id="officer_personal",
                form_id="settings",
                accent="#0038A8",
                show_fingerprint=False,
            )
            officer_pad_event = consume_sig_pad_result(officer_pad_val, kind="officer_personal")
            if officer_pad_event:
                action = str(officer_pad_event.get("action") or "")
                data_url_raw = str(officer_pad_event.get("data_url") or "").strip()
                if action == "clear" or data_url_raw == "__CLEARED__":
                    st.session_state["_duty_sig_draft"] = ""
                else:
                    raw_b64 = strip_signature_data_url(data_url_raw)
                    payload = compress_signature_b64(raw_b64) if raw_b64 else ""
                    if not payload and raw_b64 and len(raw_b64) > 40:
                        payload = raw_b64[:250000]
                    if payload:
                        st.session_state["_duty_sig_draft"] = payload
            duty_save_clicked = st.button("💾 اعتماد وحفظ التوقيع في جهازي", type="primary", use_container_width=True, key="duty_sig_save_btn")
            if duty_save_clicked or consume_batch_approve("اعتماد وحفظ التوقيع"):
                payload = str(st.session_state.get("_duty_sig_draft") or "").strip()
                if not payload:
                    st.warning("ارسم التوقيع على اللوحة أولاً ثم ارفع إصبعك، ثم اضغط حفظ.")
                else:
                    _persist_officer_device_profile(
                        officer_name=str(st.session_state.get("settings_officer_name") or shift.get("officer_name") or ""),
                        duty_name=str(st.session_state.get("settings_duty_name") or shift.get("duty_name") or ""),
                        officer_rank=str(st.session_state.get("settings_officer_rank") or shift.get("officer_rank") or "مستلم الخفر المناوب"),
                        duty_rank=str(st.session_state.get("settings_duty_rank") or shift.get("duty_rank") or "وحدة الحوادث"),
                        signature_b64=payload,
                        gps=shift.get("default_gps") or "",
                    )
                    st.success("حُفظ الاسم والتوقيع على هذا الجهاز فقط.")
                    safe_rerun()

    if _show_prog:
        _prog_labels = [
            ("cloud", "☁️ السحابة والنسخ الاحتياطي"),
            ("gps", "📍 الموقع الجغرافي (GPS)"),
            ("import", "📂 قيد واستيراد سابق"),
            ("admin", "🔐 الإدارة والبصمة"),
        ]
        _prow1 = st.columns(2)
        _prow2 = st.columns(2)
        for _pi, (_pk, _pl) in enumerate(_prog_labels):
            _pcol = _prow1[_pi] if _pi < 2 else _prow2[_pi - 2]
            with _pcol:
                if st.button(
                    _pl,
                    key=f"settings_prog_btn_{_pk}",
                    type="primary" if _prog == _pk else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.settings_prog = _pk
                    safe_rerun()

        try:
            import khafar_apk_download as _khafar_apk_download
            _khafar_apk_download.render_apk_download_card(key_prefix="settings_apk")
        except Exception:
            st.caption("تعذر عرض بطاقة تحميل تطبيق الأندرويد.")

        if _prog == "cloud":
            try:
                khafar_cloud_vault.render_vault_status_badge(key_prefix="settings_vault")
            except Exception as _cloud_exc:
                st.error(f"تعذر عرض حالة السحابة: {_cloud_exc}")
            try:
                _cloud_status = khafar_cloud_vault.get_last_backup_status()
                if _cloud_status.get("ok") is False:
                    st.error(
                        "فشل الدفع السحابي: "
                        + str(_cloud_status.get("msg") or "سبب غير محدد")
                    )
            except Exception as _cloud_status_exc:
                st.error(f"تعذر قراءة حالة الدفع السحابي: {_cloud_status_exc}")
            try:
                khafar_cloud_vault.render_local_db_download(key_prefix="settings_local_db")
            except Exception:
                st.caption("تعذر تجهيز النسخة المحلية لقاعدة البيانات.")
        elif _prog == "gps":
            st.markdown("##### إحداثيات الموقع")
            st.caption(f"الموقع المعتمد حالياً: {shift.get('default_gps') or '—'}")
            _maps_now = google_maps_url(shift.get("default_gps") or "")
            if _maps_now:
                st.markdown(f"[🗺️ فتح الإحداثي في خرائط Google]({_maps_now})")
            gps_typed = st.text_input(
                "إحداثيات الموقع (GPS)",
                value=shift.get("default_gps") or "",
                key="settings_gps_field",
            )
            if st.button("💾 اعتماد الإحداثيات المكتوبة", type="primary", use_container_width=True, key="settings_gps_save"):
                _, hash_now = ensure_device_identity()
                update_default_gps(hash_now, str(gps_typed or "").strip())
                st.success("تم اعتماد الإحداثيات على هذا الجهاز.")
                safe_rerun()
            st.caption("الصق رابط خرائط Google من واتساب أو إحداثيات مثل 17.0375, 43.0764 لاعتمادها فوراً.")
            if st.button("📍 اعتماد إحداثيات مقر قسم مرور العارضة افتراضياً", use_container_width=True, key="gps_hq_default"):
                _, hash_now = ensure_device_identity()
                pair = signed_gps_pair(_ARDAH_HQ_GPS)
                formatted = format_live_gps(*pair) if pair else _ARDAH_HQ_GPS
                update_default_gps(hash_now, formatted)
                st.session_state["gps_live_ok"] = True
                st.session_state["gps_live_value"] = formatted
                st.session_state["gps_toast"] = formatted
                st.success(f"تم اعتماد إحداثيات المقر: {formatted}")
                safe_rerun()
            paste_gps = st.text_input(
                "رابط الخرائط أو الإحداثيات",
                value="",
                key="gps_paste_input",
                placeholder="https://maps.google.com/?q=17.0375,43.0764",
            )
            if st.button("✅ اعتماد الموقع من الرابط/الإحداثيات", type="primary", use_container_width=True, key="gps_paste_apply"):
                pasted = parse_gps_paste(paste_gps)
                if not pasted:
                    st.error("تعذر استخراج الإحداثيات من النص الملصوق.")
                else:
                    _, hash_now = ensure_device_identity()
                    if not _cookie_uid_ready:
                        st.caption("⏳ تتم مزامنة تعريف الجهاز مع المتصفح — اعتمدنا المعرّف الاحتياطي فوراً.")
                    formatted = format_live_gps(*pasted)
                    update_default_gps(hash_now, formatted)
                    st.session_state["gps_live_ok"] = True
                    st.session_state["gps_live_value"] = formatted
                    st.session_state["gps_toast"] = formatted
                    st.success(f"تم اعتماد الموقع الفعلي: {formatted}")
                    safe_rerun()

    if _settings_show_admin:
        with st.expander("🔐 إعداد إداري: توقيع مدير الحوادث", expanded=False):
            st.caption("هذا القسم للمدير فقط. لا تُعرض صورة التوقيع ولا أدواته قبل إدخال الرمز.")
            st.markdown("### ✍️ اعتماد التوقيع الحي لمدير وحدة الحوادث")
            st.caption(
                "بعد إدخال الرمز: ارسم التوقيع أو ارفع صورته. يُدرج في خانة اعتماد قوالب A4 كما هو، "
                "ولا يظهر للأفراد من هذه الشاشة."
            )
            if "manager_pin_ok" not in st.session_state:
                st.session_state.manager_pin_ok = False
            if not st.session_state.manager_pin_ok:
                pin_in = st.text_input(
                    "الرمز السري لمدير وحدة الحوادث",
                    type="password",
                    key="manager_pin_input",
                    placeholder="أدخل الرمز السري",
                )
                if st.button("🔓 دخول قسم المدير", type="primary", use_container_width=True, key="manager_pin_unlock"):
                    if str(pin_in or "").strip() == _manager_pin():
                        st.session_state.manager_pin_ok = True
                        st.success("تم فتح قسم اعتماد توقيع المدير.")
                        safe_rerun()
                    else:
                        st.error("الرمز السري غير صحيح.")
            else:
                mgr_now = get_manager_signature_settings()
                lock_c, _ = st.columns([1, 2])
                with lock_c:
                    if st.button("🔒 إغلاق قسم المدير", use_container_width=True, key="manager_pin_lock"):
                        st.session_state.manager_pin_ok = False
                        safe_rerun()

                mgr_name = st.text_input(
                    "الاسم والرتبة",
                    value=str(mgr_now.get("manager_name") or ""),
                    key="manager_name_input",
                    placeholder="مثال: الرائد / ...",
                )
                mgr_title = st.text_input(
                    "المسمى الوظيفي",
                    value=str(mgr_now.get("manager_title") or DEFAULT_MANAGER_TITLE),
                    key="manager_title_input",
                )
                mgr_auto = st.toggle(
                    "تفعيل ظهور التوقيع التلقائي على الخطابات الرسمية",
                    value=bool(mgr_now.get("auto_insert", True)),
                    key="manager_auto_insert_toggle",
                    help="أوقف هذا الخيار مؤقتاً أثناء الإجازات أو عند الحاجة لإخفاء التوقيع المركزي.",
                )

                if st.button(
                    "💾 حفظ الاسم/المسمى وخيار الظهور",
                    use_container_width=True,
                    key="manager_meta_save_only",
                ):
                    save_manager_signature_settings(
                        mgr_name,
                        mgr_title or DEFAULT_MANAGER_TITLE,
                        str(mgr_now.get("manager_sig_b64") or ""),
                        auto_insert=bool(mgr_auto),
                    )
                    st.success("تم تحديث بيانات المدير وخيار الظهور التلقائي.")
                    safe_rerun()

                st.markdown("##### أولاً: ارسم التوقيع — يُرسل فور رفع الإصبع")
                mgr_saved_now = str(mgr_now.get("manager_sig_b64") or "").strip()
                mgr_editing = bool(st.session_state.get("_manager_sig_editing"))
                if mgr_saved_now and not mgr_editing:
                    st.markdown(
                        "<div style='background:#064E3B;color:#FFFFFF;border-radius:12px;padding:12px 14px;"
                        "font-weight:800;margin:8px 0;'>✅ توقيع رئيس وحدة الحوادث محفوظ ومعتمد للطباعة</div>",
                        unsafe_allow_html=True,
                    )
                    try:
                        st.image(base64.b64decode(mgr_saved_now), width=220, caption="معاينة توقيع رئيس وحدة الحوادث")
                    except Exception:
                        st.caption("تعذّر عرض معاينة التوقيع المحفوظ.")
                    if st.button("🔄 تغيير / إعادة رسم التوقيع", use_container_width=True, key="manager_sig_redraw_btn"):
                        st.session_state["_manager_sig_editing"] = True
                        st.session_state.pop("_sigpad_ts_manager", None)
                        safe_rerun()
                    mgr_pad_val = None
                else:
                    mgr_pad_val = sig_pad(
                        key="manager_settings_sig_pad",
                        title="توقيع رئيس وحدة الحوادث (إصبع أو قلم — حبر أزرق رسمي #0E3A8A)",
                        subtitle="ارسم ثم ارفع الإصبع — يُثبَّت التوقيع بزر الحفظ أسفل اللوحة.",
                        saved=_sig_pad_image_arg(mgr_saved_now),
                        initial_image=_sig_pad_image_arg(mgr_saved_now),
                        ls_key="khafar_manager_sig",
                        pad_id="manager",
                        form_id="settings",
                        accent="#c9a227",
                        allow_fingerprint=False,
                        show_fingerprint=False,
                    )
                mgr_pad_event = consume_sig_pad_result(mgr_pad_val, kind="manager")
                if mgr_pad_event:
                    action = str(mgr_pad_event.get("action") or "")
                    data_url_raw = str(mgr_pad_event.get("data_url") or "").strip()
                    if action == "clear" or data_url_raw == "__CLEARED__":
                        st.session_state["_manager_sig_draft"] = ""
                    else:
                        raw_b64 = strip_signature_data_url(mgr_pad_event.get("data_url") or "")
                        if raw_b64:
                            st.session_state["_manager_sig_draft"] = raw_b64
                        else:
                            st.warning("تعذّر قراءة التوقيع المرسوم — أعد الرسم على اللوحة.")
                if (not mgr_saved_now) or mgr_editing:
                    if st.button(
                        "💾 حفظ وتثبيت توقيع رئيس وحدة الحوادث",
                        type="primary",
                        use_container_width=True,
                        key="manager_sig_pin_btn",
                    ):
                        draft_sig = str(st.session_state.get("_manager_sig_draft") or "").strip()
                        if not draft_sig:
                            st.warning("ارسم توقيع رئيس وحدة الحوادث ثم ارفع الإصبع، ثم اضغط حفظ.")
                        else:
                            mgr_now = save_manager_signature_settings(
                                mgr_name,
                                mgr_title or DEFAULT_MANAGER_TITLE,
                                draft_sig,
                                auto_insert=True,
                            )
                            st.session_state["_manager_sig_editing"] = False
                            st.session_state.manager_sig_b64 = str(mgr_now.get("manager_sig_b64") or "")
                            st.success("✅ توقيع رئيس وحدة الحوادث محفوظ ومعتمد للطباعة")
                            safe_rerun()
                _mgr_batch = str(st.session_state.pop("_khafar_manager_sig_batch", "") or "").strip()
                if st.session_state.pop("_khafar_manager_sig_batch_clear", False):
                    mgr_now = save_manager_signature_settings(
                        mgr_name,
                        mgr_title or DEFAULT_MANAGER_TITLE,
                        "",
                        auto_insert=bool(mgr_auto),
                    )
                elif _mgr_batch:
                    try:
                        saved = ingest_manager_signature_bytes(
                            base64.b64decode(_mgr_batch),
                            mgr_name,
                            mgr_title or DEFAULT_MANAGER_TITLE,
                            auto_insert=bool(mgr_auto),
                        )
                        mgr_now = saved
                    except Exception as exc:
                        st.error(f"تعذّر اعتماد توقيع اللوحة: {exc}")

                st.markdown("##### ثانياً: أو ارفع ملفاً لاعتماده فوراً لجميع الأفراد")
                mgr_upload = khafar_file_uploader(
                    "📤 أو ارفع/ثبّت صورة التوقيع المحفوظة هنا لاعتمادها فوراً لجميع الأفراد",
                    key="manager_sig_direct_upload_mu",
                    accept_multiple_files=False,
                    allow_pdf=False,
                    preserve_alpha=True,
                    help=UPLOAD_HELP_CAPTION + " يُفضّل صورة توقيع واضحة من المعرض أو الكاميرا.",
                )
                if mgr_upload is not None:
                    try:
                        normalized, norm_err = normalize_mobile_upload(mgr_upload, purpose="signature")
                        if not normalized:
                            st.warning(norm_err or "⚠️ نوع الملف غير مدعوم، يرجى إرفاق صورة أو ملف PDF.")
                        else:
                            raw = normalized.getvalue()
                            upload_token = hashlib.sha256(
                                f"{normalized.name}|{len(raw)}|".encode("utf-8") + raw[:2048]
                            ).hexdigest()
                            if st.session_state.get("_mgr_upload_token") != upload_token:
                                saved = ingest_manager_signature_bytes(
                                    raw,
                                    mgr_name,
                                    mgr_title or DEFAULT_MANAGER_TITLE,
                                    auto_insert=bool(mgr_auto),
                                )
                                st.session_state["_mgr_upload_token"] = upload_token
                                st.success("✅ تم إرفاق المرفق بنجاح وجاهز للظهور في التقرير المطبوع")
                                st.success(
                                    f"✅ تم اعتماد توقيع المدير على السيرفر: {saved.get('display_name') or DEFAULT_MANAGER_TITLE}"
                                )
                                safe_rerun()
                    except Exception as exc:
                        st.error(f"تعذّر اعتماد ملف التوقيع: {exc}")

                saved_sig = str(mgr_now.get("manager_sig_b64") or "").strip()
                if saved_sig:
                    st.markdown(
                        "<div style='background:#0f3d2e;border:1px solid #34d399;border-radius:10px;"
                        "padding:12px 14px;color:#ecfdf5;font-weight:800;margin:10px 0;line-height:1.55;'>"
                        "✅ التوقيع الحي محفوظ على السيرفر ويظهر الآن تلقائياً لجميع أفراد الخفر في الخطابات الجديدة"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    try:
                        st.image(
                            base64.b64decode(saved_sig),
                            caption=f"معاينة التوقيع المعتمد — {mgr_now.get('display_name') or DEFAULT_MANAGER_TITLE}",
                            width=360,
                        )
                    except Exception:
                        st.caption("تعذّر عرض معاينة التوقيع المحفوظ.")
                    if mgr_now.get("updated_at"):
                        st.caption(f"آخر تحديث: {mgr_now.get('updated_at')}")
                else:
                    st.warning("لا يوجد توقيع مدير معتمد حالياً — ارسم على اللوحة أو ارفع صورة ليُعتمد تلقائياً.")

                if not bool(mgr_now.get("auto_insert", True)) and saved_sig:
                    st.warning("التوقيع محفوظ لكن الظهور التلقائي متوقف مؤقتاً.")

                if st.button(
                    "🗑️ مسح/تغيير التوقيع المعتمد",
                    use_container_width=True,
                    key="manager_sig_clear_all",
                ):
                    save_manager_signature_settings(
                        mgr_name,
                        mgr_title or DEFAULT_MANAGER_TITLE,
                        "",
                        auto_insert=bool(mgr_auto),
                    )
                    st.success("تم مسح التوقيع المعتمد. يمكن إعادة الرسم والرفع الآن.")
                    safe_rerun()

                with st.expander("🔐 نص جاهز للصقه في Streamlit Secrets (نسخة دائمة للأبد)", expanded=False):
                    if saved_sig:
                        st.code(manager_secrets_snippet(mgr_now), language="toml")
                        st.caption(
                            "الصق المحتوى في Secrets على Streamlit Cloud مرة واحدة؛ "
                            "سيُستخدم كاحتياط دائم عبر MANAGER_SIGNATURE_B64 حتى بعد إعادة التشغيل."
                        )
                    else:
                        st.info("اعتمد توقيعاً أولاً لعرض نص الـ Secrets.")

                st.markdown("#### 📥 تنزيل / 📤 استعادة النسخة الاحتياطية JSON")
                dl_c, up_c = st.columns(2)
                with dl_c:
                    st.download_button(
                        "📥 تنزيل نسخة احتياطية JSON",
                        data=export_manager_signature_backup_bytes(),
                        file_name="manager_sig_backup.json",
                        mime="application/json",
                        use_container_width=True,
                        key="manager_sig_backup_dl",
                    )
                with up_c:
                    backup_file = st.file_uploader(
                        "📤 استعادة من JSON",
                        type=["json"],
                        key="manager_sig_backup_upload",
                    )
                    if backup_file is not None and st.button(
                        "📤 استعادة التوقيع من JSON",
                        use_container_width=True,
                        key="manager_sig_backup_restore",
                    ):
                        try:
                            import_manager_signature_backup(backup_file.getvalue())
                            st.success("تمت استعادة توقيع المدير من النسخة الاحتياطية.")
                            safe_rerun()
                        except Exception as exc:
                            st.error(f"تعذّرت الاستعادة: {exc}")

    if _settings_show_admin:
        st.caption("وضع المحاكاة الصوري معزول حتى توصيل القارئ الفعلي عبر Type-C.")
        _scanner_opts = list(khafar_secugen.SCANNER_OPTIONS)
        _cur_scanner = str(st.session_state.get("scanner_model") or khafar_secugen.DEFAULT_SCANNER_MODEL)
        selected_hw = st.selectbox(
            "بروتوكول القارئ المعتمد:",
            _scanner_opts,
            index=(_scanner_opts.index(_cur_scanner) if _cur_scanner in _scanner_opts else 0),
            key="settings_scanner_model_select",
        )
        c_usb1, c_usb2 = st.columns(2)
        with c_usb1:
            if st.button("🔄 تحديث ربط منفذ الشحن", type="primary", use_container_width=True):
                khafar_secugen.save_scanner_model(db_connect, selected_hw)
                st.html(
                    """
<script>
(function () {
  function bridge() {
    try { if (window.KhafarAndroid && window.KhafarAndroid.resetUsbPort) return window.KhafarAndroid; } catch (e0) {}
    try { if (window.parent && window.parent.KhafarAndroid && window.parent.KhafarAndroid.resetUsbPort) return window.parent.KhafarAndroid; } catch (e1) {}
    try { if (window.top && window.top.KhafarAndroid && window.top.KhafarAndroid.resetUsbPort) return window.top.KhafarAndroid; } catch (e2) {}
    return null;
  }
  var host = bridge();
  if (!host) return;
  try { host.resetUsbPort(); } catch (eReset) {}
})();
</script>
""",
                    unsafe_allow_javascript=True,
                )
                st.success(f"تم ضبط البروتوكول النشط على: {selected_hw}")
                safe_rerun()
        with c_usb2:
            if st.button("🧬 اختبار بصمة تجريبية", use_container_width=True, key="settings_fp_test_btn"):
                st.session_state["_settings_fp_test_open"] = True
        if st.session_state.get("_settings_fp_test_open"):
            st.info("اختبار القارئ الفعلي SecuGen عبر OTG — الالتقاط عند الطلب فقط بدون سحب بطارية.")
            _test_saved = str(st.session_state.get("_settings_secugen_test_fp") or "").strip()
            _test_url = _sig_pad_image_arg(_test_saved)
            _test_val = sig_pad(
                key="settings_fp_test_pad",
                title="اختبار بصمة SecuGen Hamster Pro 20",
                subtitle="",
                saved=_test_url,
                initial_image=_test_url,
                ls_key="khafar_settings_fp_test",
                pad_id="settings_fp_test",
                form_id="settings",
                accent="#0038A8",
                allow_fingerprint=True,
                show_fingerprint=True,
                state_key="_settings_secugen_test_fp",
                auth_kind="fingerprint",
            )
            _test_ev = consume_sig_pad_result(_test_val, kind="settings_fp_test")
            if _test_ev:
                if str(_test_ev.get("action") or "") == "clear":
                    st.session_state["_settings_secugen_test_fp"] = ""
                else:
                    _test_payload = strip_signature_data_url(_test_ev.get("data_url") or "")
                    if _test_payload:
                        st.session_state["_settings_secugen_test_fp"] = _test_payload

    if _settings_show_import:
        st.markdown("### 🗂️ استرداد وإعادة قيد معاملة رسمية سابقة")
        st.caption("المسار الأول يستعيد ملفات HTML المحفوظة كما هي. المسار الثاني يقيد أصلاً ورقياً برقمه وتاريخه الأصليين.")

        st.markdown("#### 1) استيراد ملفات .html محفوظة")
        html_uploads = st.file_uploader(
            "ارفع ملفاً أو عدة ملفات HTML الناتجة سابقاً من التطبيق",
            type=["html"],
            accept_multiple_files=True,
            key="settings_html_recover_up",
        )
        if st.button("📥 دمج الملفات في الأرشيف", type="primary", use_container_width=True, key="settings_html_recover_go"):
            import gc
            files = list(html_uploads or [])
            if not files:
                st.warning("اختر ملف HTML واحداً على الأقل.")
            else:
                inserted = updated = skipped = invalid = 0
                notes: list[str] = []
                for uploaded in files:
                    name = str(getattr(uploaded, "name", "") or "ملف.html")
                    raw = b""
                    try:
                        raw = uploaded.getvalue() or b""
                        text = raw.decode("utf-8", errors="replace")
                        meta = _extract_archived_html_meta(text, name)
                        status = _smart_merge_archived_html(meta, text, DEVICE_HASH)
                        if status == "inserted":
                            inserted += 1
                            notes.append(f"أُضيف {meta.get('doc_no')} من {name}")
                        elif status == "updated":
                            updated += 1
                            notes.append(f"أُكمل الأرشيف الفارغ لـ {meta.get('doc_no')}")
                        elif status == "skipped":
                            skipped += 1
                            notes.append(f"موجود مسبقاً دون تكرار: {meta.get('doc_no')}")
                        else:
                            invalid += 1
                            notes.append(f"تعذر استخراج الرقم المرجعي من {name}")
                    except Exception as exc:
                        invalid += 1
                        notes.append(f"{name}: {exc}")
                    finally:
                        raw = b""
                try:
                    _clear_archive_count_caches()
                except Exception:
                    pass
                gc.collect()
                if inserted or updated:
                    try:
                        khafar_cloud_vault.trigger_vault_backup(immediate=True)
                    except Exception:
                        pass
                    st.success(f"تم الاسترداد: {inserted} جديد، {updated} مكتمل، {skipped} مكرر، {invalid} متعذر.")
                elif skipped and not invalid:
                    st.info(f"كل الملفات موجودة مسبقاً ({skipped}) ولم يُنشأ تكرار.")
                else:
                    st.error("لم يُحفظ أي ملف. تأكد أن الملف صادر من التطبيق ويحوي الرقم المرجعي.")
                for line in notes[:12]:
                    st.caption(line)

        st.markdown("#### 2) قيد رسمي بأثر رجعي من نسخة ورقية أو PDF")
        accidents, sair_items = _settings_recovery_catalog()
        unit_pick = st.selectbox("الوحدة", ["وحدة الحوادث", "وحدة السير"], key="retro_unit")
        catalog = accidents if unit_pick == "وحدة الحوادث" else sair_items
        labels = [title for _fid, title, _cat in catalog] or ["—"]
        form_pick = st.selectbox("نوع المحضر / الإقرار", labels, key="retro_form")
        chosen = next((item for item in catalog if item[1] == form_pick), None)
        retro_ref = st.text_input(
            "الرقم المرجعي الأصلي المطبوع",
            key="retro_doc_no",
            placeholder="KH-251213-143000",
        )
        retro_when = st.text_input(
            "التاريخ والوقت الفعلي الأصلي للمعاملة",
            key="retro_created_at",
            placeholder="2026/12/13 - 14:30",
        )
        p1, p2, p3 = st.columns(3)
        with p1:
            retro_name = st.text_input("اسم الطرف", key="retro_party_name")
        with p2:
            retro_id = st.text_input("رقم الهوية / الإقامة", key="retro_party_id")
        with p3:
            retro_plate = st.text_input("رقم اللوحة", key="retro_plate")
        retro_photo = st.file_uploader(
            "صورة الورقة الرسمية الموقعة (اختياري)",
            type=["png", "jpg", "jpeg", "webp"],
            key="retro_paper_photo",
        )
        if st.button("💾 حفظ القيد برقمه وتاريخه الأصلي", type="primary", use_container_width=True, key="retro_save"):
            import gc
            ref = str(retro_ref or "").strip()
            matched_when = re.fullmatch(
                r"(\d{4}/\d{2}/\d{2})\s*-\s*(\d{2}:\d{2}(?::\d{2})?)",
                str(retro_when or "").strip(),
            )
            when = f"{matched_when.group(1)} - {matched_when.group(2)}" if matched_when else ""
            if not ref:
                st.error("أدخل الرقم المرجعي الأصلي المطبوع.")
            elif not when:
                st.error("صيغة التاريخ: 2026/12/13 - 14:30")
            elif chosen is None:
                st.error("اختر نوع المحضر أو الإقرار.")
            elif _doc_no_exists(ref):
                st.warning(f"الرقم {ref} موجود في الأرشيف. لم يُنشأ تكرار.")
            else:
                photo_b64 = ""
                photo_err = ""
                if retro_photo is not None:
                    photo_b64, photo_err = _compress_retro_paper(retro_photo)
                    if photo_err:
                        st.error(photo_err)
                        photo_b64 = ""
                if retro_photo is not None and not photo_b64:
                    pass
                else:
                    fid, title, cat = chosen
                    attachments = []
                    if photo_b64:
                        attachments = [{
                            "name": "ورقة-رسمية.jpg",
                            "mime": "image/jpeg",
                            "b64": photo_b64,
                            "kind": "image",
                        }]
                    rec = {
                        "doc_no": ref,
                        "form_id": fid,
                        "form_title": title,
                        "category": cat,
                        "party_name": str(retro_name or "").strip(),
                        "party_id": str(retro_id or "").strip(),
                        "plate_no": str(retro_plate or "").strip(),
                        "created_at": when,
                        "fields": {
                            "party_name": str(retro_name or "").strip(),
                            "party_id": str(retro_id or "").strip(),
                            "plate_no": str(retro_plate or "").strip(),
                            "recovered_from": "paper",
                        },
                        "legal_text": "قيد إداري بأثر رجعي من الأصل الورقي / PDF بموجب الرقم المرجعي والتاريخ الأصليين.",
                        "attachment_b64": serialize_attachments(attachments) if attachments else "",
                        "attachments": attachments,
                        "show_attachments_in_print": bool(attachments),
                        "citizen_auth_mode": "قيد بأثر رجعي — أصل ورقي",
                        "dept_name": "قسم مرور العارضة",
                        "gps_coords": "بانتظار رصد الموقع",
                    }
                    keep_ready_html = (
                        cat in ("تكميل", "السير")
                        or str(fid).startswith(("tak_", "sair_"))
                        or fid == SAIR_FORM_ID
                    )
                    if keep_ready_html:
                        try:
                            form_def = TRAFFIC_FORMS.get(fid)
                            rec["archived_html"] = build_official_a4_html(
                                rec, form_def, get_traffic_logo_b64(), interactive_sig=False
                            )
                        except Exception:
                            rec["archived_html"] = ""
                    saved = save_archive_record_now(rec, DEVICE_HASH)
                    photo_b64 = ""
                    gc.collect()
                    if saved.get("ok"):
                        st.success(
                            f"تم قيد {ref} بتاريخه الأصلي {when} ورفعه إلى الخزنة. عدد سجلات الأرشيف الآن: {int(saved.get('total_count') or 0)}"
                        )
                    else:
                        st.error(str(saved.get("error") or "تعذر حفظ القيد على هذا الجهاز."))
_khafar_flush_fallback_save()
