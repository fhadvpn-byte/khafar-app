# -*- coding: utf-8 -*-
"""مكوّن التقاط بصمة SecuGen HU20 عبر USB OTG — التقاط مباشر عبر WebAPI المحلي."""

from __future__ import annotations

from typing import Callable, Optional

import streamlit as st

_KHAFAR_SECUGEN_VER = "v59-aliases"

SECUGEN_PROTO = "SecuGen Hamster Pro 20 (Type-C OTG)"
SECUGEN_BADGE = "SecuGen Hamster Pro 20"
SIM_PROTO = "وضع المحاكاة متصل (معزول العتاد)"
SCANNER_META_KEY = "scanner_model"
DEFAULT_SCANNER_MODEL = SIM_PROTO
SCANNER_OPTIONS = (
    SIM_PROTO,
    SECUGEN_PROTO,
)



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
    if key.startswith("party_") and key[6:].isdigit():
        return f"party_{int(key[6:])}"
    if key.startswith("p") and key[1:].isdigit():
        return f"party_{int(key[1:])}"
    if key.isdigit():
        return f"party_{int(key)}"
    return f"party_{key or 'unknown'}"


def party_stamp_aliases(pad: str) -> tuple[str, ...]:
    """مرادفات ختم طرف واحد فقط، دون إدخال ختم طرف آخر."""
    key = str(pad or "").strip()
    if not key:
        return ()
    aliases: list[str] = [key]
    slot = party_capture_slot(key)
    if slot and slot not in aliases:
        aliases.append(slot)
    lowered = key.lower()
    if lowered in ("p1", "citizen", "party_1", "1"):
        for item in ("p1", "party_1", "citizen"):
            if item not in aliases:
                aliases.append(item)
        return tuple(aliases)
    number = 0
    if slot.startswith("party_") and slot[6:].isdigit():
        number = int(slot[6:])
    elif lowered.startswith("p") and lowered[1:].isdigit():
        number = int(lowered[1:])
    if number >= 2:
        for item in (f"p{number}", f"party_{number}", f"party_p{number}"):
            if item not in aliases:
                aliases.append(item)
    return tuple(aliases)


def party_capture_state_key(form_id: str, pad: str) -> str:
    return f"_sg_party_fp_{form_id}_{party_capture_slot(pad)}"


def party_capture_legacy_state_key(form_id: str, pad: str) -> str:
    """مفتاح الجلسة القديم للأطراف 3 فما فوق قبل توحيد party_N."""
    key = str(pad or "").strip().lower()
    if key.startswith("p") and key[1:].isdigit() and int(key[1:]) >= 3:
        return f"_sg_party_fp_{form_id}_party_{key}"
    slot = party_capture_slot(pad)
    if slot.startswith("party_") and slot[6:].isdigit() and int(slot[6:]) >= 3:
        return f"_sg_party_fp_{form_id}_party_p{int(slot[6:])}"
    return ""


def clear_capture_errors() -> None:
    for key in list(st.session_state.keys()):
        if str(key).startswith("secugen_fp_error_"):
            del st.session_state[key]


