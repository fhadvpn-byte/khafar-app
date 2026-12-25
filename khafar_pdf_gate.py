# -*- coding: utf-8 -*-
"""توليد PDF ومعاينته عند الطلب فقط، مع كاش قصير لبايتات الملف."""
from __future__ import annotations

import hashlib

import streamlit as st
import streamlit.components.v1 as components


def _html_fingerprint(html_content: str) -> str:
    return hashlib.sha256(str(html_content or "").encode("utf-8")).hexdigest()[:24]


@st.cache_data(max_entries=4, ttl=90, show_spinner=False)
def _cached_pdf_bytes(html_digest: str, html_content: str) -> bytes:
    """يبني PDF مرة واحدة لكل بصمة خلال 90 ثانية، ولا يُستدعى أثناء تعبئة الحقول."""
    if not str(html_content or "").strip() or not html_digest:
        return b""
    try:
        from khafar_pdf import find_pdf_browser, get_or_build_pdf

        if find_pdf_browser() is None:
            return b""
        return bytes(get_or_build_pdf(html_content) or b"")
    except Exception:
        return b""


def render_deferred_pdf_and_preview(
    html_content: str,
    *,
    file_name: str,
    key_prefix: str,
    preview_height: int = 920,
    preview_html: str | None = None,
    show_preview: bool | None = None,
) -> None:
    """لا يولّد PDF ولا يعرض معاينته إلا بعد زر تنزيل/طباعة أو معاينة صريحة."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(html_content or "")
    digest = _html_fingerprint(html)
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"

    dl_key = f"_kh_pdf_dl_{prefix}"
    print_key = f"_kh_pdf_print_{prefix}"
    fp_key = f"_kh_pdf_bar_fp_{prefix}"
    if str(st.session_state.get(fp_key) or "") not in ("", digest):
        st.session_state.pop(dl_key, None)
        st.session_state.pop(print_key, None)
        st.session_state.pop(fp_key, None)

    if html.strip():
        c1, c2 = st.columns(2)
        with c1:
            if st.button("📥 تنزيل ملف PDF", key=f"_kh_pdf_prep_btn_{prefix}_dl", width="stretch"):
                st.session_state[dl_key] = True
                st.session_state[fp_key] = digest
        with c2:
            if st.button("🖨️ طباعة / مشاركة PDF رسمي", key=f"_kh_pdf_prep_btn_{prefix}_print", width="stretch"):
                st.session_state[print_key] = True
                st.session_state[fp_key] = digest

        want_dl = bool(st.session_state.get(dl_key)) and str(st.session_state.get(fp_key) or "") == digest
        want_print = bool(st.session_state.get(print_key)) and str(st.session_state.get(fp_key) or "") == digest
        if want_dl or want_print:
            pdf_bytes = _cached_pdf_bytes(digest, html)
            if not pdf_bytes:
                st.session_state.pop(dl_key, None)
                st.session_state.pop(print_key, None)
                st.warning("تعذر تجهيز ملف PDF الآن. اضغط الزر مرة أخرى للمحاولة.")
            else:
                if want_print:
                    from khafar_pdf import _share_component

                    _share_component(pdf_bytes, name)
                if want_dl:
                    st.download_button(
                        "📥 تنزيل ملف PDF (A4)",
                        data=pdf_bytes,
                        file_name=name,
                        mime="application/pdf",
                        width="stretch",
                        key=f"{prefix}_pdf_dl",
                    )

    preview_flag = f"_kh_show_a4_prev_{prefix}"
    if show_preview is None:
        toggled = st.toggle(
            "عرض معاينة PDF",
            value=False,
            key=preview_flag,
        )
        if st.button("👁️ معاينة الوثيقة (A4)", key=f"_kh_show_a4_btn_{prefix}", width="stretch"):
            st.session_state[f"_kh_show_a4_once_{prefix}"] = True
        show_preview = bool(toggled or st.session_state.get(f"_kh_show_a4_once_{prefix}"))
    if show_preview and html.strip():
        components.html(preview_html if preview_html is not None else html, height=int(preview_height), scrolling=True)
