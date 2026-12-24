# -*- coding: utf-8 -*-
"""مكوّن Streamlit ثنائي الاتجاه للوحة التوقيع الحي — بدون مكتبات خارجية."""
from pathlib import Path

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_sig_pad = components.declare_component("khafar_sig_pad", path=str(_COMPONENT_DIR))


def sig_pad(
    key="",
    title="",
    subtitle="",
    saved="",
    ls_key="khafar_duty_sig",
    pad_id="officer",
    form_id="doc",
    accent="#0044cc",
    default=None,
    allow_fingerprint=False,
    state_key=None,
    auth_kind=None,
    zoom=None,
    **_ignored_kwargs,
):
    """لوحة توقيع محلية: الرسم يُحفظ في المتصفح، والإرسال لبايثون يتم عند زر الاعتماد فقط.

    ``key`` يُقبل موضعياً أولاً أو باسم ``key=``. المعاملات الجديدة لزرّي البصمة
    مقبولة صراحة، و``**_ignored_kwargs`` يبقى في النهاية حتى لا يسقط أي استدعاء قديم.
    """
    # لا تُسقط اللوحة إذا وصل مفتاح قديم مكرر داخل المعاملات المتجاهلة.
    if (key is None or str(key).strip() == "") and _ignored_kwargs.get("key") not in (None, ""):
        key = _ignored_kwargs.get("key")
    _ignored_kwargs.pop("key", None)

    component_key = str(key or "").strip() or None
    state_key_value = "" if state_key is None else str(state_key)
    payload = {
        "title": str(title or ""),
        "subtitle": str(subtitle or ""),
        "saved": str(saved or ""),
        "ls_key": str(ls_key or "khafar_duty_sig"),
        "pad_id": str(pad_id or "officer"),
        "form_id": str(form_id or "doc"),
        "accent": str(accent or "#0044cc"),
        "allow_fingerprint": bool(allow_fingerprint),
        "state_key": state_key_value,
        "auth_kind": "" if auth_kind is None else str(auth_kind),
        "default": default,
    }
    if zoom is not None:
        try:
            payload["zoom"] = float(zoom)
        except (TypeError, ValueError):
            payload["zoom"] = 1.15
    # key معامل خاص في Streamlit، ويُمرَّر مرة واحدة فقط حتى لا يحدث multiple values.
    try:
        return _sig_pad(key=component_key, **payload)
    except Exception as exc:
        # أظهر سبب الانهيار الفعلي بدل رسالة Streamlit المحجوبة، ثم أعد المحاولة بالمعاملات الأساسية.
        try:
            import streamlit as st
            st.error(f"sig_pad {type(exc).__name__}: {exc}")
        except Exception:
            pass
        legacy = {
            "title": payload["title"],
            "subtitle": payload["subtitle"],
            "saved": payload["saved"],
            "ls_key": payload["ls_key"],
            "pad_id": payload["pad_id"],
            "form_id": payload["form_id"],
            "accent": payload["accent"],
            "default": payload["default"],
        }
        try:
            return _sig_pad(key=component_key, **legacy)
        except Exception as legacy_exc:
            try:
                import streamlit as st
                st.error(f"sig_pad retry {type(legacy_exc).__name__}: {legacy_exc}")
            except Exception:
                pass
            return None
