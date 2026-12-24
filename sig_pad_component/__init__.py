# -*- coding: utf-8 -*-
"""مكوّن Streamlit ثنائي الاتجاه للوحة التوقيع الحي — بدون مكتبات خارجية."""
from pathlib import Path
import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_sig_pad = components.declare_component("khafar_sig_pad", path=str(_COMPONENT_DIR))


def sig_pad(
    key: str = "",
    title: str = "",
    subtitle: str = "",
    saved: str = "",
    ls_key: str = "khafar_duty_sig",
    pad_id: str = "officer",
    form_id: str = "doc",
    accent: str = "#0044cc",
    default=None,
    allow_fingerprint: bool = False,
    state_key: str = "",
    **_ignored_kwargs,
):
    """لوحة توقيع محلية: الرسم يُحفظ في المتصفح، والإرسال لبايثون يتم عند زر الاعتماد فقط."""
    # المعاملات القديمة أو غير المعروفة تُتجاهل حتى لا يسقط النموذج بـ TypeError.
    _ = _ignored_kwargs
    return _sig_pad(
        title=title or "",
        subtitle=subtitle or "",
        saved=saved or "",
        ls_key=ls_key,
        pad_id=pad_id,
        form_id=form_id or "doc",
        accent=accent,
        allow_fingerprint=bool(allow_fingerprint),
        state_key=state_key or "",
        key=key,
        default=default,
    )
