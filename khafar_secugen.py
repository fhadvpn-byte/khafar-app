# -*- coding: utf-8 -*-
"""مكوّن التقاط بصمة SecuGen HU20 عبر USB OTG — التقاط مباشر عبر WebAPI المحلي."""

from __future__ import annotations

import base64
import os
from typing import Callable, Optional

import streamlit as st
import streamlit.components.v1 as components

_SECUGEN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secugen_fp_pad")
_fp_pad = components.declare_component("secugen_fp_pad", path=_SECUGEN_DIR)

SECUGEN_PROTO = "SecuGen Hamster Pro 20 (Type-C OTG)"
SECUGEN_BADGE = "SecuGen Hamster Pro 20"
SIM_PROTO = "وضع المحاكاة متصل (معزول العتاد)"
USB_WATCH_KEY = "khafar_secugen_usb_watch"
HW_USB_CONNECTED_KEY = "_hw_usb_connected"
_USB_STATE_GUARD = "_kh_usb_secugen_connected"
SCANNER_META_KEY = "scanner_model"
DEFAULT_SCANNER_MODEL = SIM_PROTO
SCANNER_OPTIONS = (
    SIM_PROTO,
    SECUGEN_PROTO,
    "Mantra MFS110 (RD Local Service 11100)",
    "ZKTeco Live20R (USB Host)",
)

# خدمة SecuGen WebAPI المحلية: localhost حصراً لمطابقة شهادة SSL.
SECUGEN_SGIFP_PRIMARY = "https://localhost:8443/SGIFPCapture"
SECUGEN_SGIFP_FALLBACK = "https://localhost:8000/SGIFPCapture"
SECUGEN_CAPTURE_BODY = "Timeout=10000&Quality=50&templateFormat=ISO"
SECUGEN_BROWSER_TIMEOUT_MS = 15000
SECUGEN_WAIT_STATUS = "أضاءت العدسة — اطلب من المواطن وضع إصبعه بثبات الآن..."
# قيم عرض الختم مقفلة مع ثوابت secugen_fp_pad/index.html. يُمنع تعديل 100% / 115% / 130% أو قص الحواف.
SECUGEN_STAMP_W = 360
SECUGEN_STAMP_H = 460
SECUGEN_CROP_PAD = 5
SECUGEN_DEFAULT_ZOOM = 1.15
SECUGEN_PAD_HEIGHT = 440


def is_secugen_protocol(model: Optional[str] = None) -> bool:
    val = (model if model is not None else st.session_state.get("scanner_model", DEFAULT_SCANNER_MODEL))
    return str(val or "").strip() == SECUGEN_PROTO


def scanner_badge_label(model: Optional[str] = None) -> str:
    """نص شارة القارئ في الترويسة دون تغيير شكل الشارة."""
    val = str(
        model if model is not None else st.session_state.get("scanner_model", DEFAULT_SCANNER_MODEL) or ""
    ).strip()
    if val == SECUGEN_PROTO:
        return SECUGEN_BADGE
    short = (val or "محاكاة").replace(SIM_PROTO, "محاكاة")
    if len(short) > 28:
        short = short[:26] + "…"
    return short


def _normalize_usb_payload(raw) -> Optional[dict]:
    if raw is None:
        return None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            import json

            raw = json.loads(text)
        except Exception:
            return None
    if not isinstance(raw, dict) or "connected" not in raw:
        return None
    connected = bool(raw.get("connected"))
    return {
        "connected": connected,
        "name": SECUGEN_PROTO if connected else "",
    }


def apply_usb_scanner_protocol(db_connect: Callable, usb_payload) -> bool:
    """حوّل بروتوكول القارئ عند تغيّر حالة USB فقط، دون مسح حقول النماذج."""
    payload = _normalize_usb_payload(usb_payload)
    if payload is None:
        return False
    connected = bool(payload["connected"])
    prev = st.session_state.get(_USB_STATE_GUARD, None)
    current = str(st.session_state.get("scanner_model") or "").strip() or DEFAULT_SCANNER_MODEL
    if current not in SCANNER_OPTIONS:
        current = DEFAULT_SCANNER_MODEL
    if connected:
        target = SECUGEN_PROTO
    elif current == SECUGEN_PROTO:
        target = SIM_PROTO
    else:
        target = current
    if prev is connected and current == target:
        return False
    st.session_state[_USB_STATE_GUARD] = connected
    if current == target:
        return False
    save_scanner_model(db_connect, target)
    st.session_state["settings_scanner_model_select"] = target
    return True


_USB_BRIDGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khafar_usb_bridge")
_usb_bridge = components.declare_component("khafar_usb_bridge", path=_USB_BRIDGE_DIR)
_SIG_BATCH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khafar_sig_batch")
_sig_batch = components.declare_component("khafar_sig_batch_v2", path=_SIG_BATCH_DIR)


def _store_hw_usb_connected(connected: bool) -> None:
    st.session_state[HW_USB_CONNECTED_KEY] = bool(connected)
    st.session_state[_USB_STATE_GUARD] = bool(connected)


def sync_usb_scanner_protocol(db_connect: Callable) -> None:
    """ارصد قارئ SecuGen من جذر التطبيق عبر جسر النسخة المثبتة، قبل الشارة والإعدادات."""
    known_connected = bool(st.session_state.get(HW_USB_CONNECTED_KEY, False))
    cached = st.session_state.get(USB_WATCH_KEY)
    if isinstance(cached, dict):
        apply_usb_scanner_protocol(db_connect, cached)
    elif isinstance(cached, bool):
        apply_usb_scanner_protocol(db_connect, {"connected": cached})
    elif known_connected:
        apply_usb_scanner_protocol(db_connect, {"connected": True})
    result = _usb_bridge(
        known_connected=known_connected,
        key=USB_WATCH_KEY,
        default=None,
        height=0,
    )
    # القيمة الابتدائية None عند التنقل أو الرسم لا تُحوَّل إلى فصل القارئ.
    if result is None:
        if HW_USB_CONNECTED_KEY not in st.session_state:
            st.session_state[HW_USB_CONNECTED_KEY] = known_connected
        return
    if isinstance(result, dict):
        st.session_state[USB_WATCH_KEY] = result
        if "connected" in result:
            _store_hw_usb_connected(bool(result.get("connected")))
        apply_usb_scanner_protocol(db_connect, result)
    elif isinstance(result, bool):
        payload = {"connected": result}
        st.session_state[USB_WATCH_KEY] = payload
        _store_hw_usb_connected(result)
        apply_usb_scanner_protocol(db_connect, payload)


def consume_batch_approve(*needles: str) -> bool:
    """اعتبر زر الاعتماد مضغوطاً إذا وصلت دفعة بنفس معرّف الزر في هذه الدورة."""
    action = str(st.session_state.get("_khafar_batch_approve_action") or "")
    nonce = str(st.session_state.get("_khafar_batch_approve_nonce") or "")
    if not action or not nonce:
        return False
    if st.session_state.get("_khafar_batch_approve_consumed") == nonce:
        return False
    if not any(needle and needle in action for needle in needles):
        return False
    st.session_state["_khafar_batch_approve_consumed"] = nonce
    return True


def load_scanner_model(db_connect: Callable):
    """حمّل اختيار بروتوكول القارئ من khafar_stats_meta إلى session_state."""
    if st.session_state.get("_scanner_model_loaded"):
        current = str(st.session_state.get("scanner_model") or "").strip()
        return current if current in SCANNER_OPTIONS else DEFAULT_SCANNER_MODEL
    try:
        conn = db_connect()
        try:
            row = conn.execute(
                "SELECT value FROM khafar_stats_meta WHERE key=? LIMIT 1",
                (SCANNER_META_KEY,),
            ).fetchone()
        finally:
            conn.close()
        if row:
            val = str((row["value"] if hasattr(row, "keys") else row[0]) or "").strip()
            if val in SCANNER_OPTIONS:
                st.session_state.scanner_model = val
                st.session_state["_scanner_model_loaded"] = True
                return val
    except Exception:
        pass
    if str(st.session_state.get("scanner_model") or "").strip() not in SCANNER_OPTIONS:
        st.session_state.scanner_model = DEFAULT_SCANNER_MODEL
    st.session_state["_scanner_model_loaded"] = True
    return str(st.session_state.scanner_model)


def save_scanner_model(db_connect: Callable, model: str) -> str:
    """احفظ اختيار بروتوكول القارئ في session + khafar_stats_meta."""
    val = str(model or "").strip()
    if val not in SCANNER_OPTIONS:
        val = DEFAULT_SCANNER_MODEL
    st.session_state.scanner_model = val
    st.session_state["_scanner_model_loaded"] = True
    try:
        conn = db_connect()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS khafar_stats_meta ("
                "key TEXT PRIMARY KEY, value TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            conn.execute(
                "INSERT INTO khafar_stats_meta(key, value, updated_at) VALUES(?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP",
                (SCANNER_META_KEY, val),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass
    return val


def party_capture_slot(pad: str) -> str:
    """مفتاح مستقل لكل طرف حتى لا تنتقل رسالة أو نتيجة التقاط بين الخانات."""
    key = str(pad or "").strip().lower()
    if key in ("p1", "citizen", "party_1", "1"):
        return "party_1"
    if key in ("p2", "party_2", "2"):
        return "party_2"
    return f"party_{key or 'unknown'}"


def party_capture_state_key(form_id: str, pad: str) -> str:
    return f"_sg_party_fp_{form_id}_{party_capture_slot(pad)}"


def party_capture_error_key(form_id: str, pad: str) -> str:
    return f"secugen_fp_error_{form_id}_{party_capture_slot(pad)}"


def clear_capture_errors() -> None:
    for key in list(st.session_state.keys()):
        if str(key).startswith("secugen_fp_error_"):
            del st.session_state[key]


def _strip_data_url(value) -> str:
    raw = str(value or "").strip()
    if not raw or raw in ("__CLEARED__", "None", "null"):
        return ""
    if raw.startswith("data:image/") and "," in raw:
        return raw.split(",", 1)[1].strip()
    # قد يصل Base64 خام
    if raw.startswith("iVBOR") or raw.startswith("Qk"):
        return raw
    return ""


def render_secugen_capture(
    *,
    key: str,
    label: str = "بصمة SecuGen OTG",
    height: int = SECUGEN_PAD_HEIGHT,
    disabled: bool = False,
    initial_b64: str = "",
) -> str:
    """
    اعرض مكوّن الالتقاط الحقيقي.
    يُرجع Base64 خام (بدون data: prefix) عند نجاح الالتقاط، أو "" عند المسح/الانتظار.
    يحدّث أيضاً st.session_state[key] بالقيمة الخام.
    """
    state_key = str(key or "secugen_fp")
    prev = str(st.session_state.get(state_key) or initial_b64 or "").strip()
    initial_fp = ""
    if prev:
        if prev.startswith("data:image/"):
            initial_fp = prev
        else:
            initial_fp = f"data:image/png;base64,{prev}"

    error_slot = str(st.session_state.get("_sg_active_error_slot") or state_key)
    result = _fp_pad(
        label=label,
        disabled=bool(disabled),
        initial_fp=initial_fp,
        error_slot=error_slot,
        sgifp_primary=SECUGEN_SGIFP_PRIMARY,
        sgifp_fallback=SECUGEN_SGIFP_FALLBACK,
        capture_body=SECUGEN_CAPTURE_BODY,
        browser_timeout_ms=SECUGEN_BROWSER_TIMEOUT_MS,
        wait_status=SECUGEN_WAIT_STATUS,
        stamp_w=SECUGEN_STAMP_W,
        stamp_h=SECUGEN_STAMP_H,
        crop_pad=SECUGEN_CROP_PAD,
        default_zoom=SECUGEN_DEFAULT_ZOOM,
        draft_form=str(st.session_state.get("_khafar_draft_form") or "doc"),
        draft_party=state_key,
        state_key=state_key,
        key=f"_sgpad_{state_key}",
        default=None,
        height=height,
    )

    if result is None:
        return _strip_data_url(prev)

    if isinstance(result, str) and result.startswith("__FP_ERROR__:"):
        parts = result.split(":", 2)
        message = parts[2] if len(parts) > 2 else "تعذر التقاط البصمة."
        st.session_state[f"secugen_fp_error_{error_slot}"] = message
        return _strip_data_url(prev)

    if result == "__CLEARED__":
        st.session_state[state_key] = ""
        st.session_state.pop(f"secugen_fp_error_{error_slot}", None)
        return ""

    b64 = _strip_data_url(result)
    if b64:
        st.session_state[state_key] = b64
        st.session_state.pop(f"secugen_fp_error_{error_slot}", None)
        # معاينة سريعة خفيفة
        try:
            st.image(base64.b64decode(b64), caption=label, width=170)
        except Exception:
            pass
        return b64
    return _strip_data_url(prev)
