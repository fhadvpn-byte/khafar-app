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
        try:
            import importlib
            import os
            import sys

            mod = sys.modules.get("khafar_pdf")
            mfile = getattr(mod, "__file__", None) if mod is not None else None
            if mod is not None and mfile and os.path.isfile(mfile):
                cur_mt = os.path.getmtime(mfile)
                if getattr(mod, "_KHAFAR_HOT_MTIME", None) != cur_mt:
                    setattr(mod, "_KHAFAR_HOT_MTIME", cur_mt)
                    mod = importlib.reload(mod)
                    setattr(mod, "_KHAFAR_HOT_MTIME", cur_mt)
        except Exception:
            pass
        from khafar_pdf import find_pdf_browser, get_or_build_pdf

        if find_pdf_browser() is None:
            return b""
        return bytes(get_or_build_pdf(html_content) or b"")
    except Exception:
        return b""


def _session_pdf_bytes(prefix: str, digest: str) -> bytes:
    fp_key = f"_kh_pdf_bytes_fp_{prefix}"
    raw_key = f"_kh_pdf_bytes_{prefix}"
    if str(st.session_state.get(fp_key) or "") != digest:
        return b""
    raw = st.session_state.get(raw_key)
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) and raw else b""


def _store_session_pdf_bytes(prefix: str, digest: str, pdf_bytes: bytes) -> None:
    st.session_state[f"_kh_pdf_bytes_fp_{prefix}"] = digest
    st.session_state[f"_kh_pdf_bytes_{prefix}"] = bytes(pdf_bytes or b"")


def _clear_session_pdf_bytes(prefix: str) -> None:
    st.session_state.pop(f"_kh_pdf_bytes_fp_{prefix}", None)
    st.session_state.pop(f"_kh_pdf_bytes_{prefix}", None)


def _document_data_locked(prefix: str) -> bool:
    """الوثيقة مقفلة بعد الاعتماد، والبيانات ثابتة وجاهزة لزر طباعة محلي."""
    key = str(prefix or "").strip()
    ss = st.session_state
    if key == "acc_live":
        return bool(ss.get("officer_approved"))
    if key.startswith("arch_"):
        return True
    if key.startswith("sff_"):
        return bool(ss.get(f"_sff_locked_{key[4:]}"))
    if key.startswith("krd_"):
        return bool(ss.get(f"_sff_locked_rd_{key[4:]}"))
    if key.startswith("kpb_"):
        return bool(ss.get(f"_sff_locked_pb_{key[4:]}"))
    if key == "kbr_acc":
        return bool(ss.get("_sff_locked_br_acc"))
    if key == "sair_orig":
        return bool(ss.get("_sair_print_saved_fp"))
    return False


def _ready_pdf_bytes(prefix: str, digest: str, html: str, *, build: bool) -> bytes:
    cached = _session_pdf_bytes(prefix, digest)
    if cached:
        return cached
    if not build:
        return b""
    pdf_bytes = _cached_pdf_bytes(digest, html)
    if pdf_bytes:
        _store_session_pdf_bytes(prefix, digest, pdf_bytes)
    return pdf_bytes


def _render_ready_pdf_share_button(pdf_bytes: bytes, file_name: str) -> None:
    """زر HTML واحد يفتح نافذة الطباعة/المشاركة محلياً دون rerun."""
    b64 = base64.b64encode(pdf_bytes).decode("ascii")
    safe_name = json.dumps(
        (str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"),
        ensure_ascii=False,
    )
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
  html, body {{
    margin: 0; padding: 0; background: transparent; height: 46px; overflow: hidden;
    font-family: Tajawal, Cairo, Arial, sans-serif;
  }}
  button {{
    display: block; width: 100%; height: 46px; margin: 0; padding: 0 12px;
    box-sizing: border-box; border-radius: 12px; border: 2px solid #FACC15;
    cursor: pointer; font-family: inherit; font-size: 14px; font-weight: 900;
    line-height: 1.2; color: #fff;
    background: linear-gradient(135deg, #059669 0%, #0E7A5B 100%);
    touch-action: manipulation; white-space: nowrap; overflow: hidden;
  }}
</style></head><body>
<button type="button" id="khPdfReady">🖨️ طباعة / مشاركة PDF رسمي</button>
<script>
var B64 = {json.dumps(b64)};
var NAME = {safe_name};
function khHostAndroid() {{
  try {{ if (window.top && window.top.KhafarAndroid) return window.top.KhafarAndroid; }} catch (e0) {{}}
  try {{ if (window.parent && window.parent.KhafarAndroid) return window.parent.KhafarAndroid; }} catch (e1) {{}}
  try {{ if (window.KhafarAndroid) return window.KhafarAndroid; }} catch (e2) {{}}
  return null;
}}
function khPdfBlob() {{
  var bin = atob(B64);
  var bytes = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], {{ type: "application/pdf" }});
}}
function khOpenLocalChooser() {{
  var blob = khPdfBlob();
  var url = URL.createObjectURL(blob);
  var file = new File([blob], NAME, {{ type: "application/pdf" }});
  var overlay = document.createElement("div");
  overlay.setAttribute("dir", "rtl");
  overlay.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,.72);z-index:2147483647;display:flex;align-items:center;justify-content:center;padding:16px;";
  overlay.innerHTML = '<div style="background:#111827;color:#fff;border-radius:14px;min-width:240px;max-width:92vw;padding:14px 12px 10px;font-family:Tahoma,Arial,sans-serif;">'
    + '<div style="font-weight:800;font-size:15px;margin:0 4px 10px;">ملف PDF جاهز (طباعة فورية / مشاركة / فتح)</div>'
    + '<button type="button" data-act="print" style="display:block;width:100%;margin:0 0 8px;padding:10px;border:0;border-radius:10px;background:#065F46;color:#fff;font-weight:800;">🖨️ طباعة فورية (A4)</button>'
    + '<button type="button" data-act="share" style="display:block;width:100%;margin:0 0 8px;padding:10px;border:0;border-radius:10px;background:#1D4ED8;color:#fff;font-weight:800;">📤 مشاركة عبر واتساب</button>'
    + '<button type="button" data-act="open" style="display:block;width:100%;margin:0 0 8px;padding:10px;border:0;border-radius:10px;background:#374151;color:#fff;font-weight:800;">📄 فتح وعرض الملف</button>'
    + '<button type="button" data-act="close" style="display:block;width:100%;margin:0;padding:10px;border:0;border-radius:10px;background:#4B5563;color:#fff;font-weight:800;">إغلاق</button>'
    + '</div>';
  function close() {{ try {{ overlay.remove(); }} catch (eClose) {{}} }}
  overlay.addEventListener("click", function (ev) {{
    var act = ev.target && ev.target.getAttribute ? ev.target.getAttribute("data-act") : "";
    if (!act) {{ if (ev.target === overlay) close(); return; }}
    if (act === "close") {{ close(); return; }}
    if (act === "open") {{ window.open(url, "_blank"); close(); return; }}
    if (act === "print") {{
      var w = window.open(url, "_blank");
      if (w) {{ try {{ w.addEventListener("load", function () {{ w.print(); }}); }} catch (ePrint) {{}} }}
      close();
      return;
    }}
    if (act === "share") {{
      if (navigator.share && navigator.canShare && navigator.canShare({{ files: [file] }})) {{
        navigator.share({{ files: [file], title: NAME }}).catch(function () {{}});
      }} else {{
        window.open(url, "_blank");
      }}
      close();
    }}
  }});
  (document.body || document.documentElement).appendChild(overlay);
}}
function khDeliverPdf() {{
  var bridge = khHostAndroid();
  if (bridge && typeof bridge.onPdfBase64 === "function") {{
    bridge.onPdfBase64(String(B64), String(NAME), "chooser");
    return;
  }}
  khOpenLocalChooser();
}}
document.getElementById("khPdfReady").addEventListener("click", function (ev) {{
  if (ev && ev.preventDefault) ev.preventDefault();
  khDeliverPdf();
}});
</script></body></html>"""
    st.iframe(doc, height=46, alt="طباعة ومشاركة ملف PDF الرسمي")


def render_deferred_pdf_and_preview(
    html_content: str,
    *,
    file_name: str,
    key_prefix: str,
    preview_height: int = 920,
    preview_html: str | None = None,
    show_preview: bool | None = None,
    prepare_now: bool = False,
) -> None:
    """بعد الاعتماد أو وجود PDF في الكاش: زر طباعة محلي واحد بلا rerun."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(html_content or "")
    digest = _html_fingerprint(html)
    name = str(file_name or "محضر_رسمي.pdf").strip() or "محضر_رسمي.pdf"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"

    dl_key = f"_kh_pdf_dl_{prefix}"
    print_key = f"_kh_pdf_print_{prefix}"
    fp_key = f"_kh_pdf_bar_fp_{prefix}"
    prev_fp = str(st.session_state.get(fp_key) or "")
    if prev_fp and prev_fp != digest:
        st.session_state.pop(dl_key, None)
        st.session_state.pop(print_key, None)
        st.session_state.pop(fp_key, None)
        _clear_session_pdf_bytes(prefix)

    cached_pdf = _session_pdf_bytes(prefix, digest)
    locked = bool(prepare_now) or _document_data_locked(prefix)
    pdf_bytes = cached_pdf
    if html.strip() and locked and not pdf_bytes:
        with st.spinner("جارٍ تجهيز ملف PDF..."):
            pdf_bytes = _ready_pdf_bytes(prefix, digest, html, build=True)
        if pdf_bytes:
            st.session_state[fp_key] = digest
        else:
            st.warning("تعذر تجهيز ملف PDF الآن. أعد فتح الوثيقة للمحاولة.")

    if html.strip():
        c1, c2 = st.columns(2)
        with c1:
            if pdf_bytes:
                _render_ready_pdf_share_button(pdf_bytes, name)
            elif st.button("🖨️ طباعة / مشاركة PDF رسمي", key=f"_kh_pdf_prep_btn_{prefix}_print", width="stretch"):
                st.session_state[print_key] = True
                st.session_state[fp_key] = digest
                with st.spinner("جارٍ تجهيز ملف PDF..."):
                    pdf_bytes = _ready_pdf_bytes(prefix, digest, html, build=True)
                if pdf_bytes:
                    st.rerun()
                else:
                    st.session_state.pop(print_key, None)
                    st.warning("تعذر تجهيز ملف PDF الآن. اضغط الزر مرة أخرى للمحاولة.")
        with c2:
            if pdf_bytes:
                st.download_button(
                    "📥 تنزيل ملف PDF",
                    data=pdf_bytes,
                    file_name=name,
                    mime="application/pdf",
                    width="stretch",
                    key=f"{prefix}_pdf_dl",
                )
            elif st.button("📥 تنزيل ملف PDF", key=f"_kh_pdf_prep_btn_{prefix}_dl", width="stretch"):
                st.session_state[dl_key] = True
                st.session_state[fp_key] = digest
                with st.spinner("جارٍ تجهيز ملف PDF..."):
                    pdf_bytes = _ready_pdf_bytes(prefix, digest, html, build=True)
                if pdf_bytes:
                    st.rerun()
                else:
                    st.session_state.pop(dl_key, None)
                    st.warning("تعذر تجهيز ملف PDF الآن. اضغط الزر مرة أخرى للمحاولة.")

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
