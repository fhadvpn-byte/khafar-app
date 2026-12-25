# -*- coding: utf-8 -*-
"""مكوّن Streamlit ثنائي الاتجاه للوحة التوقيع الحي — بدون مكتبات خارجية."""
from pathlib import Path

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_sig_pad = components.declare_component("khafar_sig_pad_v55", path=str(_COMPONENT_DIR))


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
    **_ignored_kwargs,
):
    """لوحة توقيع: البصمة تُرسل فور اكتمالها، والتوقيع بعد هدوء 600ms عبر قيمة المكوّن.

    ``key`` يُقبل موضعياً أولاً أو باسم ``key=``. المعاملات الجديدة لزرّي البصمة
    مقبولة صراحة، و``**_ignored_kwargs`` يبقى في النهاية حتى لا يسقط أي استدعاء قديم.
    """
    # لا تُسقط اللوحة إذا وصل مفتاح قديم مكرر داخل المعاملات المتجاهلة.
    if (key is None or str(key).strip() == "") and _ignored_kwargs.get("key") not in (None, ""):
        key = _ignored_kwargs.get("key")
    _ignored_kwargs.pop("key", None)
    if "show_fingerprint" in _ignored_kwargs:
        show_fingerprint = _ignored_kwargs.pop("show_fingerprint")
    if "allow_fingerprint" in _ignored_kwargs:
        allow_fingerprint = _ignored_kwargs.pop("allow_fingerprint")
    # وضع التوقيع الحي يخفي أزرار القارئ حتى لو بقي أحد العلمين قديماً.
    fingerprint_visible = bool(allow_fingerprint) and (show_fingerprint is not False)
    frame_height = 470 if fingerprint_visible else 360

    component_key = str(key or "").strip() or None
    state_key_value = "" if state_key is None else str(state_key)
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
        "state_key": state_key_value,
        "auth_kind": "" if auth_kind is None else str(auth_kind),
        "mode": "fingerprint" if fingerprint_visible else "signature",
        "default": default,
    }
    if zoom is not None:
        try:
            payload["zoom"] = float(zoom)
        except (TypeError, ValueError):
            payload["zoom"] = 1.15
    # key معامل خاص في Streamlit، ويُمرَّر مرة واحدة فقط حتى لا يحدث multiple values.
    try:
        return _sig_pad(key=component_key, height=frame_height, **payload)
    except TypeError:
        # أعد المحاولة بالمعاملات التي كانت اللوحة تقبلها قبل وضع زرّي البصمة.
        legacy = {
            "title": payload["title"],
            "subtitle": payload["subtitle"],
            "saved": payload["saved"],
            "initial_image": payload["initial_image"],
            "ls_key": payload["ls_key"],
            "pad_id": payload["pad_id"],
            "form_id": payload["form_id"],
            "accent": payload["accent"],
            "default": payload["default"],
        }
        return _sig_pad(key=component_key, height=frame_height, **legacy)
