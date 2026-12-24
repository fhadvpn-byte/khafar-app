# -*- coding: utf-8 -*-
"""تأجيل توليد PDF ومعاينة A4 حتى يطلبهما المستخدم صراحة."""
from __future__ import annotations

import hashlib

import streamlit as st
import streamlit.components.v1 as components


def _html_fingerprint(html_content: str) -> str:
    return hashlib.sha256(str(html_content or "").encode("utf-8")).hexdigest()[:24]


@st.cache_data(max_entries=8, ttl=120, show_spinner=False)
def _cached_pdf_ready(html_digest: str, html_content: str) -> bool:
    """يبني PDF مرة واحدة لكل بصمة خلال دقيقتين، ولا يُستدعى أثناء تعبئة الحقول."""
    if not str(html_content or "").strip() or not html_digest:
        return False
    try:
        from khafar_pdf import find_pdf_browser, get_or_build_pdf

        if find_pdf_browser() is None:
            return False
        return bool(get_or_build_pdf(html_content))
    except Exception:
        return False


def render_deferred_pdf_and_preview(
    html_content: str,
    *,
    file_name: str,
    key_prefix: str,
    preview_height: int = 920,
    preview_html: str | None = None,
    show_preview: bool | None = None,
) -> None:
    """لا يولّد PDF ولا يحقن إطار المعاينة إلا بعد زر التجهيز أو خيار عرض المعاينة."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(html_content or "")
    digest = _html_fingerprint(html)
    ready_key = f"_kh_pdf_bar_ready_{prefix}"
    fp_key = f"_kh_pdf_bar_fp_{prefix}"
    if str(st.session_state.get(fp_key) or "") not in ("", digest):
        st.session_state[ready_key] = False
        st.session_state.pop(fp_key, None)

    ready = bool(st.session_state.get(ready_key)) and str(st.session_state.get(fp_key) or "") == digest
    if ready and html.strip():
        if _cached_pdf_ready(digest, html):
            from khafar_pdf import render_pdf_action_bar

            render_pdf_action_bar(html, file_name=file_name, key_prefix=prefix)
        else:
            st.session_state[ready_key] = False
            st.session_state.pop(fp_key, None)
            st.warning("تعذر تجهيز ملف PDF الآن. اضغط الزر مرة أخرى للمحاولة.")
    elif html.strip():
        if st.button(
            "تجهيز ملف الطباعة والتنزيل PDF (A4)",
            key=f"_kh_pdf_prep_btn_{prefix}",
            width="stretch",
        ):
            st.session_state[ready_key] = True
            st.session_state[fp_key] = digest
            st.rerun()

    if show_preview is None:
        show_preview = st.toggle(
            "عرض معاينة الوثيقة",
            value=False,
            key=f"_kh_show_a4_prev_{prefix}",
        )
    if show_preview and html.strip():
        components.html(preview_html if preview_html is not None else html, height=int(preview_height), scrolling=True)
