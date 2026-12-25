# -*- coding: utf-8 -*-
"""مكوّن Streamlit ثنائي الاتجاه للوحة التوقيع الحي والبصمة بزر واحد."""
from pathlib import Path

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_sig_pad = components.declare_component("khafar_sig_pad_v58", path=str(_COMPONENT_DIR))


def sig_pad(
    key="",
    title="",
    subtitle="",
    saved="",
    initial_image="",
    ls_key="khafar_duty_sig",
    pad_id="officer",
    form_id="doc",
    accent="#0044cc",
    default=None,
    allow_fingerprint=True,
    show_fingerprint=True,
    state_key=None,
    auth_kind=None,
    zoom=None,
):
    """لوحة توقيع وبصمة: القيمة تُرسل مباشرة إلى Streamlit بعد الالتقاط أو الرسم."""
    fingerprint_visible = bool(allow_fingerprint) and (show_fingerprint is not False)
    frame_height = 470 if fingerprint_visible else 360
    component_key = str(key or "").strip() or None
    saved_image = str(initial_image or saved or "")
    payload = {
        "title": str(title or ""),
        "subtitle": str(subtitle or ""),
        "saved": saved_image,
        "initial_image": saved_image,
        "ls_key": str(ls_key or "khafar_duty_sig"),
        "pad_id": str(pad_id or "officer"),
        "form_id": str(form_id or "doc"),
        "accent": str(accent or "#0044cc"),
        "allow_fingerprint": bool(fingerprint_visible),
        "show_fingerprint": bool(fingerprint_visible),
        "state_key": "" if state_key is None else str(state_key),
        "auth_kind": "" if auth_kind is None else str(auth_kind),
        "mode": "fingerprint" if fingerprint_visible else "signature",
        "default": default,
    }
    if zoom is not None:
        try:
            payload["zoom"] = float(zoom)
        except (TypeError, ValueError):
            payload["zoom"] = 1.15
    return _sig_pad(key=component_key, height=frame_height, **payload)
