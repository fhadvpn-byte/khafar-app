# -*- coding: utf-8 -*-
"""بطاقة تحميل تطبيق الأندرويد من رابط الإصدار الثابت، مع قراءة الإصدار من build.gradle."""
from __future__ import annotations

import html
import re
from pathlib import Path

try:
    import streamlit as st
except Exception:
    st = None  # type: ignore


def read_gradle_apk_version() -> dict[str, str]:
    """يقرأ versionName و versionCode نصياً من build.gradle دون فتح ملف APK."""
    out = {"version_name": "", "version_code": ""}
    gradle = Path(__file__).resolve().parent / "android-apk" / "app" / "build.gradle"
    try:
        text = gradle.read_text(encoding="utf-8")
    except Exception:
        return out
    name = re.search(r'versionName\s+"([^"]+)"', text)
    code = re.search(r"versionCode\s+(\d+)", text)
    if name:
        out["version_name"] = name.group(1).strip()
    if code:
        out["version_code"] = code.group(1).strip()
    return out


_DIRECT_APK_URL = (
    "https://github.com/fhadvpn-byte/khafar-app/releases/download/"
    "android-apk-latest/Maydan-Khafar-AlAridah.apk"
)


def render_apk_download_card(*, key_prefix: str = "settings_apk") -> None:
    if st is None:
        return
    del key_prefix
    version = read_gradle_apk_version()
    version_name = str(version.get("version_name") or "").strip() or "—"
    version_code = str(version.get("version_code") or "").strip() or "—"
    safe_name = html.escape(version_name)
    safe_code = html.escape(version_code)
    href = html.escape(_DIRECT_APK_URL, quote=True)
    st.markdown("#### 📲 تطبيق الأندرويد الرسمي (APK)")
    st.markdown(
        (
            '<div style="direction:rtl;text-align:right;background:#ECFDF5;border:1.5px solid #0B5D3B;'
            'border-radius:12px;padding:12px 14px;margin:8px 0 12px;color:#064E3B;'
            '-webkit-text-fill-color:#064E3B;font-weight:800;line-height:1.7;">'
            f"📦 الإصدار المتاح حالياً: v{safe_name} — رقم البناء {safe_code}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        (
            '<p style="margin:8px 0 4px;direction:rtl;text-align:right;">'
            f'<a class="khafar-apk-direct-link" href="{href}" rel="noopener noreferrer" target="_blank" '
            'style="display:inline-block;padding:12px 16px;border-radius:12px;border:2px solid #C5A059;'
            'background:#0B5D3B;color:#FFFFFF;-webkit-text-fill-color:#FFFFFF;font-weight:800;'
            'text-decoration:none;">'
            f"⬇️ تحميل تطبيق ميدان الخفر للأندرويد — الإصدار v{safe_name}</a></p>"
        ),
        unsafe_allow_html=True,
    )
    st.caption("التحميل يتم من المتصفح مباشرة دون قراءة ملف APK داخل ذاكرة المنظومة.")
