# -*- coding: utf-8 -*-
"""توليد PDF ومعاينته عند الطلب فقط، مع كاش قصير لبايتات الملف."""
from __future__ import annotations

import base64
import hashlib
import json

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


def _auto_open_pdf_share(pdf_bytes: bytes, file_name: str) -> None:
    """يفتح قائمة الطباعة/المشاركة فوراً دون زر ثانٍ ظاهر."""
    b64 = base64.b64encode(pdf_bytes).decode("ascii")
    safe_name = json.dumps(
        (str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"),
        ensure_ascii=False,
    )
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:transparent;height:1px;overflow:hidden;">
<button type="button" id="khPdfShare" style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none;"></button>
<script>
var B64 = {json.dumps(b64)};
var NAME = {safe_name};
function khDeliverPdf() {{
  try {{
    var topw = window.top || window;
    if (topw.KhafarAndroid && topw.KhafarAndroid.onPdfBase64) {{
      topw.KhafarAndroid.onPdfBase64(String(B64), String(NAME), "chooser");
      return true;
    }}
  }} catch (eTop) {{}}
  try {{
    if (window.parent && window.parent.KhafarAndroid && window.parent.KhafarAndroid.onPdfBase64) {{
      window.parent.KhafarAndroid.onPdfBase64(String(B64), String(NAME), "chooser");
      return true;
    }}
  }} catch (eParent) {{}}
  try {{
    if (window.KhafarAndroid && window.KhafarAndroid.onPdfBase64) {{
      window.KhafarAndroid.onPdfBase64(String(B64), String(NAME), "chooser");
      return true;
    }}
  }} catch (eSelf) {{}}
  try {{
    var btn = document.getElementById("khPdfShare");
    if (btn) btn.click();
  }} catch (eBtn) {{}}
  try {{
    var bin = atob(B64);
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    var blob = new Blob([bytes], {{ type: "application/pdf" }});
    var file = new File([blob], NAME, {{ type: "application/pdf" }});
    if (navigator.share && navigator.canShare && navigator.canShare({{ files: [file] }})) {{
      navigator.share({{ files: [file], title: NAME }}).catch(function () {{}});
      return true;
    }}
  }} catch (eShare) {{}}
  return false;
}}
if (!khDeliverPdf()) {{
  setTimeout(khDeliverPdf, 280);
}}
</script></body></html>"""
    st.iframe(doc, height=1, alt="فتح قائمة طباعة ومشاركة ملف PDF")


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
    share_once_key = f"_kh_pdf_share_once_{prefix}"
    if str(st.session_state.get(fp_key) or "") not in ("", digest):
        st.session_state.pop(dl_key, None)
        st.session_state.pop(print_key, None)
        st.session_state.pop(fp_key, None)
        st.session_state.pop(share_once_key, None)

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
                st.session_state[share_once_key] = digest

        want_dl = bool(st.session_state.get(dl_key)) and str(st.session_state.get(fp_key) or "") == digest
        want_print = bool(st.session_state.get(print_key)) and str(st.session_state.get(fp_key) or "") == digest
        if want_dl or want_print:
            pdf_bytes = _cached_pdf_bytes(digest, html)
            if not pdf_bytes:
                st.session_state.pop(dl_key, None)
                st.session_state.pop(print_key, None)
                st.session_state.pop(share_once_key, None)
                st.warning("تعذر تجهيز ملف PDF الآن. اضغط الزر مرة أخرى للمحاولة.")
            else:
                if want_print and str(st.session_state.get(share_once_key) or "") == digest:
                    st.session_state.pop(share_once_key, None)
                    _auto_open_pdf_share(pdf_bytes, name)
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
    preview_keep = f"_kh_show_a4_keep_{prefix}"
    if show_preview is None:
        if preview_flag not in st.session_state:
            st.session_state[preview_flag] = bool(st.session_state.get(preview_keep, False))
        show_preview = st.toggle(
            "👁️ عرض معاينة الوثيقة (A4)",
            key=preview_flag,
            persist_state="session",
        )
        st.session_state[preview_keep] = bool(show_preview)
        st.session_state.pop(f"_kh_show_a4_once_{prefix}", None)
    if show_preview and html.strip():
        components.html(preview_html if preview_html is not None else html, height=int(preview_height), scrolling=True)
