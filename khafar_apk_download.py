# -*- coding: utf-8 -*-
"""جلب أحدث حزمة أندرويد من GitHub Releases ثم Actions، مع رابط تحميل ظاهر دائماً."""
from __future__ import annotations

import html
import io
import json
import re
import struct
import time
from pathlib import Path
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote, urljoin

try:
    import streamlit as st
except Exception:
    st = None  # type: ignore

GITHUB_OWNER = "fhadvpn-byte"
GITHUB_REPO = "khafar-app"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}"
RELEASES_PAGE = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
LATEST_RELEASE_PAGE = f"{RELEASES_PAGE}/latest"
ACTIONS_PAGE = (
    f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/actions/workflows/build-android-apk.yml"
)
WORKFLOW_FILE = "build-android-apk.yml"
KSA_TZ = timezone(timedelta(hours=3))
_HTTP_TIMEOUT = 18.0
_APK_MAX_BYTES = 40 * 1024 * 1024
_USER_AGENT = "khafar-app-apk-download"


def cache_bust_token() -> str:
    return str(int(time.time()))


def with_cache_bust(url: str, token: str | None = None) -> str:
    raw = str(url or "").strip()
    if not raw:
        return raw
    bust = str(token or cache_bust_token())
    sep = "&" if "?" in raw else "?"
    return f"{raw}{sep}_={quote(bust, safe='')}"


def _headers(*, accept: str) -> dict[str, str]:
    return {
        "User-Agent": _USER_AGENT,
        "Accept": accept,
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
    }


def _http_get(url: str, *, accept: str, timeout: float = _HTTP_TIMEOUT) -> bytes:
    req = urllib.request.Request(with_cache_bust(url), headers=_headers(accept=accept))
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_json(url: str) -> Any:
    raw = _http_get(url, accept="application/vnd.github+json")
    return json.loads(raw.decode("utf-8"))


def _http_text(url: str) -> str:
    raw = _http_get(url, accept="text/html,application/xhtml+xml")
    return raw.decode("utf-8", "replace")


def _parse_github_time(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except Exception:
        return None


def format_build_time(value: str) -> str:
    dt = _parse_github_time(value)
    if dt is None:
        return "غير متوفر"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(KSA_TZ)
    return local.strftime("%Y-%m-%d %H:%M") + " بتوقيت الرياض"


def _u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _read_utf16_len(buf: bytes, off: int) -> tuple[int, int]:
    n = _u16(buf, off)
    off += 2
    if n & 0x8000:
        n = ((n & 0x7FFF) << 16) | _u16(buf, off)
        off += 2
    return n, off


def _read_utf8_len(buf: bytes, off: int) -> tuple[int, int]:
    n = buf[off]
    off += 1
    if n & 0x80:
        n = ((n & 0x7F) << 8) | buf[off]
        off += 1
    return n, off


def _parse_string_pool(buf: bytes, off: int) -> tuple[list[str], int]:
    if off + 28 > len(buf) or _u16(buf, off) != 0x0001:
        raise ValueError("string pool missing")
    header_size = _u16(buf, off + 2)
    chunk_size = _u32(buf, off + 4)
    string_count = _u32(buf, off + 8)
    flags = _u32(buf, off + 16)
    strings_start = _u32(buf, off + 20)
    utf8 = bool(flags & (1 << 8))
    offsets_off = off + header_size
    strings: list[str] = []
    base = off + strings_start
    for i in range(string_count):
        so = _u32(buf, offsets_off + i * 4)
        p = base + so
        if utf8:
            _, p = _read_utf8_len(buf, p)
            n, p = _read_utf8_len(buf, p)
            strings.append(buf[p : p + n].decode("utf-8", "replace"))
        else:
            n, p = _read_utf16_len(buf, p)
            strings.append(buf[p : p + n * 2].decode("utf-16le", "replace"))
    return strings, off + chunk_size


def parse_apk_version(apk_bytes: bytes) -> dict[str, str]:
    """يستخرج versionName و versionCode من AndroidManifest.xml داخل ملف APK."""
    out = {"version_name": "", "version_code": ""}
    if not apk_bytes:
        return out
    with zipfile.ZipFile(io.BytesIO(apk_bytes)) as zf:
        manifest = zf.read("AndroidManifest.xml")
    if len(manifest) < 8 or _u16(manifest, 0) != 0x0003:
        return out
    pos = _u16(manifest, 2)
    strings, pos = _parse_string_pool(manifest, pos)
    while pos + 8 <= len(manifest):
        ctype = _u16(manifest, pos)
        chunk_size = _u32(manifest, pos + 4)
        if chunk_size < 8:
            break
        if ctype == 0x0102 and pos + 36 <= len(manifest):
            name_idx = _u32(manifest, pos + 20)
            attr_size = _u16(manifest, pos + 26) or 20
            attr_count = _u16(manifest, pos + 28)
            tag = strings[name_idx] if 0 <= name_idx < len(strings) else ""
            if tag == "manifest":
                attr_start = pos + 16 + (_u16(manifest, pos + 24) or 20)
                for i in range(attr_count):
                    aoff = attr_start + i * attr_size
                    if aoff + 20 > len(manifest):
                        break
                    aname = _u32(manifest, aoff + 4)
                    raw = _u32(manifest, aoff + 8)
                    vtype = manifest[aoff + 15]
                    vdata = _u32(manifest, aoff + 16)
                    label = strings[aname] if 0 <= aname < len(strings) else ""
                    raw_s = strings[raw] if raw != 0xFFFFFFFF and 0 <= raw < len(strings) else ""
                    if label == "versionName":
                        if raw_s:
                            out["version_name"] = raw_s
                        elif vtype == 3 and 0 <= vdata < len(strings):
                            out["version_name"] = strings[vdata]
                    elif label == "versionCode":
                        if raw_s:
                            out["version_code"] = raw_s
                        elif vtype in (16, 17):
                            out["version_code"] = str(vdata)
        pos += chunk_size
    return out


def _download_apk_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        with_cache_bust(url),
        headers=_headers(accept="application/vnd.android.package-archive,application/octet-stream,*/*"),
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read(_APK_MAX_BYTES + 1)
    if len(data) > _APK_MAX_BYTES:
        raise ValueError("apk too large")
    return data


def _apk_assets_from_release(release: dict[str, Any]) -> list[dict[str, Any]]:
    assets = []
    for asset in release.get("assets") or []:
        name = str(asset.get("name") or "")
        if name.lower().endswith(".apk") and asset.get("browser_download_url"):
            assets.append(asset)
    assets.sort(key=lambda a: str(a.get("updated_at") or a.get("created_at") or ""), reverse=True)
    return assets


def _pick_release_apk() -> dict[str, Any] | None:
    releases: list[dict[str, Any]] = []
    try:
        latest = _http_json(f"{GITHUB_API}/releases/latest")
        if isinstance(latest, dict) and not latest.get("draft"):
            releases.append(latest)
    except Exception:
        pass
    try:
        listed = _http_json(f"{GITHUB_API}/releases?per_page=20")
        if isinstance(listed, list):
            releases.extend([r for r in listed if isinstance(r, dict) and not r.get("draft")])
    except Exception:
        pass

    best: dict[str, Any] | None = None
    best_key = ""
    seen: set[int] = set()
    for release in releases:
        rid = int(release.get("id") or 0)
        if rid and rid in seen:
            continue
        if rid:
            seen.add(rid)
        for asset in _apk_assets_from_release(release):
            key = str(asset.get("updated_at") or release.get("published_at") or "")
            if best is None or key > best_key:
                best = {
                    "source": "release",
                    "direct": True,
                    "filename": str(asset.get("name") or "app.apk"),
                    "download_url": str(asset.get("browser_download_url") or ""),
                    "page_url": str(release.get("html_url") or RELEASES_PAGE),
                    "built_at": str(asset.get("updated_at") or release.get("published_at") or ""),
                    "size": int(asset.get("size") or 0),
                    "tag": str(release.get("tag_name") or ""),
                    "asset_id": int(asset.get("id") or 0),
                }
                best_key = key
    if best:
        return best
    return _pick_release_apk_from_html()


def _pick_release_apk_from_html() -> dict[str, Any] | None:
    try:
        page = _http_text(LATEST_RELEASE_PAGE)
    except Exception:
        try:
            page = _http_text(RELEASES_PAGE)
        except Exception:
            return None
    pattern = re.compile(
        rf'href="(/{re.escape(GITHUB_OWNER)}/{re.escape(GITHUB_REPO)}/releases/download/[^"]+\.apk)"',
        re.IGNORECASE,
    )
    match = pattern.search(page)
    if not match:
        return None
    path = html.unescape(match.group(1))
    filename = path.rsplit("/", 1)[-1]
    return {
        "source": "release",
        "direct": True,
        "filename": filename,
        "download_url": urljoin("https://github.com", path),
        "page_url": LATEST_RELEASE_PAGE,
        "built_at": "",
        "size": 0,
        "tag": "",
        "asset_id": 0,
    }


def _pick_actions_artifact() -> dict[str, Any] | None:
    try:
        runs = _http_json(
            f"{GITHUB_API}/actions/workflows/{WORKFLOW_FILE}/runs?status=success&per_page=5"
        )
    except Exception:
        return None
    workflow_runs = runs.get("workflow_runs") if isinstance(runs, dict) else None
    if not workflow_runs:
        return None
    for run in workflow_runs:
        run_id = run.get("id")
        if not run_id:
            continue
        try:
            arts = _http_json(f"{GITHUB_API}/actions/runs/{run_id}/artifacts?per_page=20")
        except Exception:
            continue
        artifacts = arts.get("artifacts") if isinstance(arts, dict) else None
        if not artifacts:
            continue
        chosen = None
        for art in artifacts:
            if art.get("expired"):
                continue
            name = str(art.get("name") or "")
            if chosen is None:
                chosen = art
            if name.lower().endswith(".apk") or "apk" in name.lower():
                chosen = art
                break
        if not chosen:
            continue
        run_page = str(run.get("html_url") or ACTIONS_PAGE)
        artifact_page = f"{run_page}/artifacts/{chosen.get('id')}"
        return {
            "source": "actions",
            "direct": False,
            "filename": str(chosen.get("name") or "Maydan-Khafar-AlAridah-apk"),
            "download_url": artifact_page,
            "page_url": run_page,
            "built_at": str(chosen.get("updated_at") or run.get("updated_at") or ""),
            "size": int(chosen.get("size_in_bytes") or 0),
            "tag": f"run-{run.get('run_number') or run_id}",
            "asset_id": int(chosen.get("id") or 0),
            "run_number": run.get("run_number"),
        }
    return None


def _enrich_version(info: dict[str, Any]) -> dict[str, Any]:
    info = dict(info)
    info.setdefault("version_name", "")
    info.setdefault("version_code", "")
    url = str(info.get("download_url") or "")
    clean_url = url.split("?")[0]
    if info.get("direct") and clean_url.lower().endswith(".apk"):
        try:
            parsed = parse_apk_version(_download_apk_bytes(clean_url))
            info["version_name"] = parsed.get("version_name") or ""
            info["version_code"] = parsed.get("version_code") or ""
        except Exception:
            pass
    return info


def resolve_latest_apk() -> dict[str, Any]:
    """يعيد بيانات أحدث APK مع رابط ظاهر حتى عند تعذّر الجلب المباشر."""
    info = _pick_release_apk()
    if info is None:
        info = _pick_actions_artifact()
    if info is None:
        info = {
            "source": "fallback",
            "direct": False,
            "filename": "",
            "download_url": RELEASES_PAGE,
            "page_url": RELEASES_PAGE,
            "built_at": "",
            "size": 0,
            "tag": "",
            "asset_id": 0,
            "version_name": "",
            "version_code": "",
        }
    else:
        info = _enrich_version(info)
    info["releases_page"] = RELEASES_PAGE
    info["actions_page"] = ACTIONS_PAGE
    info["resolved_at"] = cache_bust_token()
    return info


def _cached_resolve(bucket: int) -> dict[str, Any]:
    return resolve_latest_apk()


if st is not None:
    _cached_resolve = st.cache_data(ttl=300, show_spinner=False, max_entries=8)(_cached_resolve)


def _format_size(num: int) -> str:
    size = int(num or 0)
    if size <= 0:
        return ""
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} م.ب"
    return f"{size / 1024:.0f} ك.ب"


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
