# -*- coding: utf-8 -*-
"""مراقبة ذاكرة سيرفر Streamlit وصمام أمان تلقائي قبل بلوغ حد 1GB."""
from __future__ import annotations

import gc
import os
from typing import Any

SERVER_RAM_LIMIT_MB = 1024
RAM_GUARD_THRESHOLD_MB = 680

_PREVIEW_KEY_PREFIXES = (
    "_arch_dl_html_",
    "_arch_dl_name_",
    "_kh_pdf_bar_",
    "_kh_pdf_prep_btn_",
    "_kh_show_a4_prev_",
    "_kh_pdf_arm_",
    "_kh_pdf_arm_fp_",
    "_kh_pdf_bytes_",
    "_kh_pdf_fp_",
)
_PREVIEW_KEY_EXACT = {
    "_a4_preview_html",
    "_last_pdf_bytes",
    "_kh_vault_shard_index",
}


def _read_int_file(path: str) -> int | None:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = handle.read().strip()
        if not raw or raw == "max":
            return None
        return int(raw)
    except Exception:
        return None


def _bytes_to_mb(value: int | None) -> int:
    if not value or value < 0:
        return 0
    return int(round(value / (1024 * 1024)))


def _read_vmrss_mb() -> int:
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return int(round(int(parts[1]) / 1024))
    except Exception:
        return 0
    return 0


def _read_windows_rss_mb() -> int:
    if os.name != "nt":
        return 0
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        handle = kernel32.GetCurrentProcess()
        getter = getattr(ctypes.windll.psapi, "GetProcessMemoryInfo", None) or getattr(
            kernel32, "K32GetProcessMemoryInfo", None
        )
        if getter is None:
            return 0
        getter.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
        getter.restype = wintypes.BOOL
        ok = getter(handle, ctypes.byref(counters), counters.cb)
        if not ok:
            return 0
        return _bytes_to_mb(int(counters.WorkingSetSize))
    except Exception:
        return 0


def read_server_ram_mb() -> dict[str, Any]:
    """اقرأ استهلاك الحاوية بالميجابايت من cgroup ثم من VmRSS عند التعذر."""
    source = "unavailable"
    used_mb = 0
    cgroup_v2 = _read_int_file("/sys/fs/cgroup/memory.current")
    if cgroup_v2 is not None:
        used_mb = _bytes_to_mb(cgroup_v2)
        source = "cgroup.memory.current"
    else:
        cgroup_v1 = _read_int_file("/sys/fs/cgroup/memory/memory.usage_in_bytes")
        if cgroup_v1 is None:
            cgroup_v1 = _read_int_file("/sys/fs/cgroup/memory.usage_in_bytes")
        if cgroup_v1 is not None:
            used_mb = _bytes_to_mb(cgroup_v1)
            source = "cgroup.memory.usage_in_bytes"
        else:
            vmrss = _read_vmrss_mb()
            if vmrss > 0:
                used_mb = vmrss
                source = "proc.vmrss"
            else:
                win_rss = _read_windows_rss_mb()
                if win_rss > 0:
                    used_mb = win_rss
                    source = "windows.working_set"
    limit_mb = SERVER_RAM_LIMIT_MB
    percent = round((used_mb / limit_mb) * 100, 1) if limit_mb else 0.0
    return {
        "used_mb": used_mb,
        "limit_mb": limit_mb,
        "percent": percent,
        "source": source,
        "over_threshold": used_mb >= RAM_GUARD_THRESHOLD_MB,
    }


def _malloc_trim() -> bool:
    if os.name != "posix":
        return False
    try:
        import ctypes

        libc = ctypes.CDLL("libc.so.6")
        trim = getattr(libc, "malloc_trim", None)
        if trim is None:
            return False
        trim.argtypes = [ctypes.c_size_t]
        trim.restype = ctypes.c_int
        return bool(trim(0))
    except Exception:
        return False


def _clear_preview_session_keys(session_state: Any) -> int:
    removed = 0
    try:
        keys = list(session_state.keys())
    except Exception:
        return 0
    for key in keys:
        name = str(key)
        if name in _PREVIEW_KEY_EXACT or name.startswith(_PREVIEW_KEY_PREFIXES):
            try:
                session_state.pop(key, None)
                removed += 1
            except Exception:
                continue
    return removed


def release_server_ram(*, clear_cache: bool = True) -> dict[str, Any]:
    """فرّغ الكاش والمعاينات المؤقتة ثم أعد الذاكرة المحررة للنظام إن أمكن."""
    cleared_keys = 0
    cache_cleared = False
    try:
        import streamlit as st

        cleared_keys = _clear_preview_session_keys(st.session_state)
        if clear_cache:
            st.cache_data.clear()
            cache_cleared = True
    except Exception:
        cache_cleared = False
    gc.collect()
    trimmed = _malloc_trim()
    snapshot = read_server_ram_mb()
    snapshot.update(
        {
            "cleared_keys": cleared_keys,
            "cache_cleared": cache_cleared,
            "malloc_trim": trimmed,
        }
    )
    return snapshot


def enforce_ram_guard() -> dict[str, Any]:
    """إذا تجاوزت الحاوية 680MB فنظّف بهدوء قبل الاقتراب من حد 1GB."""
    snapshot = read_server_ram_mb()
    snapshot["guard_ran"] = False
    if int(snapshot.get("used_mb") or 0) < RAM_GUARD_THRESHOLD_MB:
        return snapshot
    cleaned = release_server_ram(clear_cache=True)
    cleaned["guard_ran"] = True
    cleaned["before_mb"] = snapshot.get("used_mb")
    return cleaned


def render_ram_guard_card() -> None:
    """بطاقة إعدادات لعرض حالة ذاكرة السيرفر وزر التفريغ اليدوي."""
    import streamlit as st

    snapshot = read_server_ram_mb()
    used_mb = int(snapshot.get("used_mb") or 0)
    limit_mb = int(snapshot.get("limit_mb") or SERVER_RAM_LIMIT_MB)
    percent = snapshot.get("percent") or 0
    tone = "#065F46" if used_mb < RAM_GUARD_THRESHOLD_MB else "#9A3412"
    st.markdown(
        (
            "<div style='border:1.5px solid #C5A059;border-radius:16px;padding:14px 16px;"
            "margin:8px 0 14px;background:#FFFFFF;'>"
            f"<div style='color:{tone};font-size:16px;font-weight:800;line-height:1.7;'>"
            f"🟢 حالة ذاكرة السيرفر الحالية: {used_mb} من {limit_mb} ميجا — نسبة الاستخدام {percent}%"
            "</div></div>"
        ),
        unsafe_allow_html=True,
    )
    if st.button("🧹 تفريغ وتنظيف الذاكرة المؤقتة الآن", key="kh_ram_guard_flush_now", width="stretch"):
        cleaned = release_server_ram(clear_cache=True)
        st.success(
            "تم تفريغ الكاش والمعاينات المؤقتة. "
            f"الاستهلاك الحالي: {int(cleaned.get('used_mb') or 0)} من {limit_mb} ميجا."
        )
        st.rerun()
