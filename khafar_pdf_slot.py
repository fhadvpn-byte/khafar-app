# -*- coding: utf-8 -*-
"""طابور توليد PDF: عملية Chromium واحدة فقط، ولا يبدأ التوليد أثناء الكتابة."""
from __future__ import annotations

import gc
import hashlib
import threading

import streamlit as st


@st.cache_resource
def pdf_build_slot() -> threading.Semaphore:
    """قفل عالمي يمنع تشغيل عمليتي Chromium في الذاكرة في الوقت نفسه."""
    return threading.Semaphore(1)


def consume_pdf_prepare_save(prefix: str) -> bool:
    """هل طُلب تجهيز PDF لهذا المفتاح في هذه الجولة؟ يُستهلك مرة واحدة."""
    wanted = str(st.session_state.get("_khafar_pdf_prepare_save") or "")
    if wanted and wanted == str(prefix or ""):
        st.session_state.pop("_khafar_pdf_prepare_save", None)
        return True
    return False


def render_queued_pdf(
    html_content: str,
    *,
    file_name: str,
    key_prefix: str,
    preview_height: int = 920,
    preview_html: str | None = None,
    show_preview: bool | None = None,
    prepare_now: bool = False,
) -> None:
    """اعرض زر التجهيز أثناء التعبئة، ثم ولّد PDF داخل القفل عند الاعتماد أو طلب الطباعة."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(html_content or "")
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()[:24]
    arm_key = f"_kh_pdf_arm_{prefix}"
    fp_key = f"_kh_pdf_arm_fp_{prefix}"
    prev_fp = str(st.session_state.get(fp_key) or "")
    if prev_fp and prev_fp != digest:
        if not prepare_now:
            st.session_state[arm_key] = False
        st.session_state.pop(fp_key, None)
        st.session_state.pop(f"_kh_pdf_bytes_{prefix}", None)
        st.session_state.pop(f"_kh_pdf_bytes_fp_{prefix}", None)

    if prepare_now:
        st.session_state[arm_key] = True

    if not bool(st.session_state.get(arm_key)):
        if st.button(
            "🖨️ تجهيز الطباعة وملف PDF",
            key=f"_kh_pdf_arm_btn_{prefix}",
            type="primary",
            width="stretch",
        ):
            st.session_state[arm_key] = True
            st.session_state[fp_key] = digest
            st.session_state["_khafar_pdf_prepare_save"] = prefix
            st.session_state["_khafar_save_requested"] = True
            st.rerun()
        st.caption("لن يُولَّد ملف PDF أثناء الكتابة. يُجهَّز عند الاعتماد أو عند طلب الطباعة.")
        return

    st.session_state[fp_key] = digest
    slot = pdf_build_slot()
    with slot:
        try:
            from khafar_pdf_gate import render_deferred_pdf_and_preview

            render_deferred_pdf_and_preview(
                html,
                file_name=file_name,
                key_prefix=prefix,
                preview_height=preview_height,
                preview_html=preview_html,
                show_preview=show_preview,
                prepare_now=bool(prepare_now),
            )
        finally:
            gc.collect()
