from __future__ import annotations



import base64
import datetime
import hashlib
import html
import inspect
import io
import json
import re
import sqlite3
import sys
import urllib.parse
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
import khafar_preview_studio as _kps
import importlib
import khafar_secugen
khafar_secugen = importlib.reload(khafar_secugen)
from khafar_choice_rules import (
    MULTISELECT_PLACEHOLDER,
    NO_PLATE_VALUE,
    SELECT_PLACEHOLDER,
    SAIR_DRIVER_STATUS,
    SAIR_SEIZURE_REASONS,
    TRAFFIC_LICENSE_STATUS,
    TRAFFIC_PLATE_STATUS,
    absent_driver_fill,
    build_sair_legal_basis,
    build_sair_seizure_narrative,
    choice_is_unset,
    driver_is_absent,
    format_official_choices,
    migrate_multiselect_value,
    migrate_select_value,
    plates_are_absent,
    stringify_fields_map,
)

_APP_DIR = Path(__file__).resolve().parent
_SHEET_CLASSES = "page a4-page print-page doc-page sheet a4-sheet"


def _sair_device_hash() -> str:
    try:
        sess_hash = str(st.session_state.get("device_hash") or "").strip()
    except Exception:
        sess_hash = ""
    return (
        sess_hash
        or str(getattr(sys.modules.get("__main__"), "DEVICE_HASH", "") or "").strip()
        or str(getattr(sys.modules.get("app"), "DEVICE_HASH", "") or "").strip()
        or "SAIR-UNIT"
    )


def clear_unified_archive_count_caches() -> None:
    """امسح كاش عدّاد الأرشيف وقائمة البحث بعد أي حفظ موحّد."""
    for mod_name in ("__main__", "app"):
        mod = sys.modules.get(mod_name)
        if mod is None:
            continue
        clearer = getattr(mod, "_clear_archive_count_caches", None)
        if callable(clearer):
            try:
                clearer()
                return
            except Exception:
                pass
        for fn_name in ("search_records_db", "count_records_db"):
            fn = getattr(mod, fn_name, None)
            flush = getattr(fn, "clear", None) if fn is not None else None
            if callable(flush):
                try:
                    flush()
                except Exception:
                    pass
    try:
        st.cache_data.clear()
    except Exception:
        pass


def save_unified_archive_record(rec: dict) -> bool:
    """احفظ السجل عبر مسار app.save_record_to_db الموحّد إن كان التطبيق محمّلاً."""
    payload = dict(rec or {})
    doc_no = str(payload.get("doc_no") or "").strip()
    if not doc_no:
        try:
            st.session_state["_archive_save_banner"] = {
                "ok": False,
                "local_ok": False,
                "cloud_ok": False,
                "error": "تعذر الحفظ: الرقم المرجعي غير موجود في سجل الإقفال.",
                "total_count": 0,
            }
        except Exception:
            pass
        return False
    fields = payload.get("fields")
    if not isinstance(fields, dict):
        raw = payload.get("fields_json")
        try:
            fields = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
        except Exception:
            fields = {}
    if not isinstance(fields, dict):
        fields = {}
    payload["fields"] = stringify_fields_map(fields)
    payload["fields_json"] = json.dumps(payload["fields"], ensure_ascii=False)
    payload["archived_html"] = str(payload.get("archived_html") or "")
    if (
        not payload["fields"]
        and not payload["archived_html"].strip()
        and not str(payload.get("legal_text") or "").strip()
    ):
        try:
            st.session_state["_archive_save_banner"] = {
                "ok": False,
                "local_ok": False,
                "cloud_ok": False,
                "error": "تعذر الحفظ: السجل بلا حقول وبلا نص وبلا معاينة.",
                "total_count": 0,
            }
        except Exception:
            pass
        return False
    last_err = None
    for mod_name in ("__main__", "app"):
        mod = sys.modules.get(mod_name)
        saver = getattr(mod, "save_record_to_db", None) if mod is not None else None
        if not callable(saver):
            continue
        try:
            sess_hash = str(st.session_state.get("device_hash") or "").strip()
        except Exception:
            sess_hash = ""
        device_hash = (
            sess_hash
            or str(getattr(mod, "DEVICE_HASH", "") or "").strip()
            or str(payload.get("device_hash") or "").strip()
            or "KHAFAR-LOCAL"
        )
        try:
            ok = bool(saver(payload, device_hash))
        except Exception as exc:
            last_err = exc
            continue
        if ok:
            clear_unified_archive_count_caches()
            return True
    if last_err is not None:
        try:
            st.session_state["_khafar_unified_archive_err"] = str(last_err)
        except Exception:
            pass
    return False


def find_archive_record_id_for_update(con, *, form_id: str, fields: dict | None = None, verify_hash: str = "") -> int:
    """أعد معرّف السجل الجاري تعديله فقط. لا تطابق سجلاً آخر لمجرد اشتراك الرقم المرجعي."""
    fid = str(form_id or "").strip()
    payload = fields if isinstance(fields, dict) else {}
    uid = str(payload.get("__record_uid") or payload.get("record_uid") or "").strip()
    edit_id = 0
    try:
        edit_id = int(st.session_state.get("_kh_archive_edit_id") or 0)
    except Exception:
        edit_id = 0
    if edit_id <= 0:
        try:
            edit_id = int(st.session_state.get("_kh_close_record_id") or 0)
        except Exception:
            edit_id = 0
    if edit_id > 0:
        row = con.execute(
            "SELECT id, form_id, fields_json FROM records WHERE id=? LIMIT 1",
            (edit_id,),
        ).fetchone()
        if row and (not fid or str(row[1] or "").strip() == fid):
            return int(row[0] or 0)
    if uid:
        for rid, stored_fid, fields_json in con.execute(
            "SELECT id, form_id, fields_json FROM records WHERE COALESCE(form_id,'')=?",
            (fid,),
        ):
            try:
                parsed = json.loads(fields_json) if isinstance(fields_json, str) and fields_json.strip() else {}
            except Exception:
                parsed = {}
            stored_uid = ""
            if isinstance(parsed, dict):
                stored_uid = str(parsed.get("__record_uid") or parsed.get("record_uid") or "").strip()
            if stored_uid and stored_uid == uid:
                return int(rid or 0)
    vh = str(verify_hash or "").strip()
    if vh and vh not in {"-", "None", "none"}:
        row = con.execute(
            "SELECT id FROM records WHERE verify_hash=? AND COALESCE(form_id,'')=? LIMIT 1",
            (vh, fid),
        ).fetchone()
        if row:
            return int(row[0] or 0)
    return 0


_OFFICER_NAME_KEYS = ['sair_officer_name', 'duty_officer_name', 'officer_name']
_OFFICER_RANK_KEYS = ['sair_officer_rank', 'duty_officer_rank', 'officer_rank']

try:
    import sig_pad_component as _sig_pad_module
    _sair_sig_pad = _sig_pad_module.sig_pad
except Exception:
    _sair_sig_pad = None

_ARABIC_INDIC = ("٠", "١", "٢", "٣", "٤", "٥", "٦", "٧", "٨", "٩")

VIOLATION_TAKMEEL_ITEMS: list[tuple[str, str]] = [
    ("", "مخالفة عدم وجود رخصة قيادة"),
    ("", "مخالفة قيادة مركبة برخصة لا تتناسب مع نوع المركبة"),
    ("", "مخالفة عدم تقديم المركبة للفحص الدوري"),
    ("", "مخالفة عدم وجود إنارة جانبية للشاحنات والمقطورات"),
    ("", "مخالفة عدم وجود عواكس للشاحنات والمقطورات"),
    ("", "مخالفة عدم وجود سواتر للشاحنات والمقطورات"),
    ("", "مخالفة تغطية الحمولة وتثبيتها"),
    ("", "تجهيزات"),
    ("", "مخالفة عدم التزام الشاحنات بالمسار الأيمن"),
    ("", "تنظيمات السير"),
    ("", "استخدام الجوال"),
    ("", "عدم إعطاء الأفضلية لمن داخل الدوار"),
    ("", "ذروة"),
    ("", "مخالفة قيادة مركبة بدون لوحات"),
    ("", "عدم ترك مسافة كافية"),
]

CAMPAIGN_PRESETS: dict[str, str] = {
    "مخالفات الشاحنات (الصيغة المعتمدة)": "أفيد سعادتكم بأن دورياتنا بالميدان ضبطت مخالفات الشاحنات",
    "المخالفات المرورية الميدانية": "أفيد سعادتكم بأن دورياتنا بالميدان ضبطت المخالفات المرورية الميدانية",
    "مخالفات الدراجات الآلية": "أفيد سعادتكم بأن دورياتنا بالميدان ضبطت مخالفات الدراجات الآلية",
    "حملة الضبط المروري الشاملة": "أفيد سعادتكم بأن دورياتنا بالميدان نفذت حملة الضبط المروري وضبطت المخالفات الآتية",
    "صياغة مخصصة...": "",
}

SAIR_TOOLS: list[tuple[str, str]] = [
    ("daily52", "🚦 التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً (PDF + واتساب)"),
    ("takmeel_v", "📝 تكميل المخالفات (واتساب + طباعة)"),
    ("orig_sair", "📸 محضر الرصد الآلي المتنقل (ساهر)"),
    ("wrong_v", "📋 محضر مخالفة بالخطأ"),
    ("seizure", "🚓 محضر قبض مركبة ودراجة آلية"),
    ("checkpoint", "🛂 تقرير نقطة تفتيش وحملة ضبط مروري"),
    ("fleeing", "🚨 محضر هروب مركبة وعدم الانصياع"),
    ("refusal", "⛔ محضر امتناع سائق وعرقلة الضبط"),
    ("hazard", "⚠️ محضر عائق وخطر على الطريق"),
    ("patrol_breakdown", "🚓 محضر تعطل دورية رسمية"),
    ("review_decl", "📝 إقرار وتعهد مراجعة قسم مرور محافظة العارضة"),
]

# حد الصور المشترك لمحاضر السير الميدانية، ومنها محضر قبض وحجز المركبة والدراجة الآلية.
SFF_FIELD_PHOTO_MAX = 6
SFF_FIELD_PHOTO_CAPTION = "اختياري — حتى 6 صور. تُصحَّح إمالة كاميرا الجوال وتُضغط قبل الحفظ."
SFF_FIELD_PHOTO_CAP_MSG = "الحد الأقصى ست صور لهذا المحضر."
SFF_FIELD_PHOTO_FULL_MSG = "تم بلوغ الحد الأقصى (6 صور) لهذا المحضر."

_AUTH_LIVE = " توقيع حي بالإصبع على الشاشة"
_AUTH_FP = " بصمة منفذ الشحن (USB Type-C)"
_AUTH_UPLOAD = " صورة توقيع محفوظة / مرفقة"
_AUTH_PAPER = " توقيع ورقي بالقلم بعد الطباعة"


def _to_arabic_indic(num: int) -> str:
    return "".join(_ARABIC_INDIC[int(ch)] if ch.isdigit() else ch for ch in str(num))


def _norm_digits(val: str) -> str:
    out = []
    for ch in str(val or ""):
        o = ord(ch)
        if 0x0660 <= o <= 0x0669:
            out.append(chr(48 + (o - 0x0660)))
        elif 0x06F0 <= o <= 0x06F9:
            out.append(chr(48 + (o - 0x06F0)))
        else:
            out.append(ch)
    return "".join(out)


def _ksa_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))


_UMM_AL_QURA_MONTH_STARTS: list[tuple[datetime.date, int, int]] = [
    # 1448 AH (Official Umm al-Qura Calendar)
    (datetime.date(2026, 6, 16), 1448, 1),
    (datetime.date(2026, 7, 15), 1448, 2),
    (datetime.date(2026, 8, 14), 1448, 3),
    (datetime.date(2026, 9, 12), 1448, 4),
    (datetime.date(2026, 10, 12), 1448, 5),
    (datetime.date(2026, 11, 11), 1448, 6),
    (datetime.date(2026, 12, 10), 1448, 7),
    (datetime.date(2027, 1, 9), 1448, 8),
    (datetime.date(2027, 2, 8), 1448, 9),
    (datetime.date(2027, 3, 9), 1448, 10),
    (datetime.date(2027, 4, 8), 1448, 11),
    (datetime.date(2027, 5, 7), 1448, 12),
    # 1449 AH
    (datetime.date(2027, 6, 6), 1449, 1),
    (datetime.date(2027, 7, 5), 1449, 2),
    (datetime.date(2027, 8, 3), 1449, 3),
    (datetime.date(2027, 9, 2), 1449, 4),
    (datetime.date(2027, 10, 1), 1449, 5),
    (datetime.date(2027, 10, 31), 1449, 6),
    (datetime.date(2027, 11, 29), 1449, 7),
    (datetime.date(2027, 12, 29), 1449, 8),
    (datetime.date(2028, 1, 28), 1449, 9),
    (datetime.date(2028, 2, 26), 1449, 10),
    (datetime.date(2028, 3, 27), 1449, 11),
    (datetime.date(2028, 4, 26), 1449, 12),
    # 1450 AH
    (datetime.date(2028, 5, 25), 1450, 1),
    (datetime.date(2028, 6, 24), 1450, 2),
    (datetime.date(2028, 7, 23), 1450, 3),
    (datetime.date(2028, 8, 22), 1450, 4),
    (datetime.date(2028, 9, 20), 1450, 5),
    (datetime.date(2028, 10, 19), 1450, 6),
    (datetime.date(2028, 11, 18), 1450, 7),
    (datetime.date(2028, 12, 17), 1450, 8),
    (datetime.date(2029, 1, 16), 1450, 9),
    (datetime.date(2029, 2, 14), 1450, 10),
    (datetime.date(2029, 3, 16), 1450, 11),
    (datetime.date(2029, 4, 15), 1450, 12),
    (datetime.date(2029, 5, 14), 1451, 1),
]


def _clean_hijri_str(val: str) -> str:
    s = _norm_digits(str(val or "").strip())
    return s.replace("هـ", "").strip()


def _umm_al_qura_from_date(gdate: datetime.date) -> str:
    for idx in range(len(_UMM_AL_QURA_MONTH_STARTS) - 1):
        start_d, hy, hm = _UMM_AL_QURA_MONTH_STARTS[idx]
        next_d, _, _ = _UMM_AL_QURA_MONTH_STARTS[idx + 1]
        if start_d <= gdate < next_d:
            hd = (gdate - start_d).days + 1
            return f"{hy}/{hm}/{hd}"

    try:
        from hijri_converter import Gregorian
        h = Gregorian(gdate.year, gdate.month, gdate.day).to_hijri()
        return f"{h.year}/{h.month}/{h.day}"
    except Exception:
        pass

    # Calibrated astronomical fallback outside table range
    jdn = gdate.toordinal() + 1721425
    l = jdn - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    hm = (24 * l) // 709
    hd = l - (709 * hm) // 24
    hy = 30 * n + j - 30
    return f"{hy}/{hm}/{hd}"


def _today_hijri_str() -> str:
    return _umm_al_qura_from_date(_ksa_now().date())




def _read_officer_from_local_shift_db() -> tuple[str, str]:
    for db_name in ("khafar_unified.db", "khafar_system.db"):
        dbp = _APP_DIR / db_name
        if not dbp.exists():
            continue
        con = None
        try:
            con = sqlite3.connect(f"file:{dbp.as_posix()}?mode=ro", uri=True, timeout=1.0)
            for tbl in ("shift_settings", "device_shifts"):
                has_t = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)).fetchone()
                if not has_t:
                    continue
                cols = [r[1] for r in con.execute(f'PRAGMA table_info("{tbl}")').fetchall()]
                name_col = next((c for c in cols if "name" in c.lower() or "officer" in c.lower()), "")
                rank_col = next((c for c in cols if "rank" in c.lower()), "")
                if name_col:
                    sel = f'"{name_col}"' + (f', "{rank_col}"' if rank_col else "")
                    row = con.execute(f'SELECT {sel} FROM "{tbl}" ORDER BY rowid DESC LIMIT 1').fetchone()
                    if row and str(row[0] or "").strip():
                        nm = str(row[0]).strip()
                        rk = str(row[1]).strip() if (rank_col and len(row) > 1 and row[1]) else ""
                        return nm, rk
        except Exception:
            pass
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
    return "", ""


_INVALID_NAME_PLACEHOLDERS = (
    "مستلم الخفر المناوب",
    "مستلم الخفر",
    "المناوب",
    "غير محدد",
    "قسم مرور العارضة",
    "مرور العارضة",
    "-",
    "",
)

_ENLISTED_RANKS = [
    "جندي",
    "جندي أول",
    "عريف",
    "وكيل رقيب",
    "رقيب",
    "رقيب أول",
    "رئيس رقباء",
]


def _is_real_person_name(val: str) -> bool:
    s = str(val or "").strip()
    if len(s) < 3:
        return False
    for bad in _INVALID_NAME_PLACEHOLDERS:
        if s == bad or bad in s:
            return False
    return True


def _default_officer_info(bound_kwargs: dict | None = None) -> tuple[str, str, str]:
    bk = bound_kwargs or {}
    name = ""
    for k in ("_sff_remembered_off_name", "officer_name", "duty_officer", *_OFFICER_NAME_KEYS):
        v = bk.get(k) if k in bk else st.session_state.get(k)
        if isinstance(v, str) and _is_real_person_name(v):
            name = v.strip()
            break

    rank = ""
    for k in ("_sff_remembered_off_rank", "officer_rank", *_OFFICER_RANK_KEYS):
        v = bk.get(k) if k in bk else st.session_state.get(k)
        if isinstance(v, str) and v.strip() in _ENLISTED_RANKS:
            rank = v.strip()
            break

    if not name:
        db_nm, db_rk = _read_officer_from_local_shift_db()
        if _is_real_person_name(db_nm):
            name = db_nm.strip()
        if db_rk in _ENLISTED_RANKS and not rank:
            rank = db_rk

    mil_id = str(
        bk.get("officer_id")
        or st.session_state.get("sair_officer_id")
        or st.session_state.get("duty_officer_id")
        or st.session_state.get("officer_id")
        or ""
    ).strip()
    if mil_id in ("-", ""):
        mil_id = ""
    return name, (rank or "رقيب"), _norm_digits(mil_id)


def _rank_selectbox(col, label: str, default_rank: str, key: str, disabled: bool = False) -> str:
    idx = _ENLISTED_RANKS.index(default_rank) if default_rank in _ENLISTED_RANKS else 4
    return col.selectbox(label, _ENLISTED_RANKS, index=idx, key=key, disabled=disabled)


def _exclusive_options(options: list[str]) -> list[str]:
    cleaned = [str(item) for item in options if str(item) != SELECT_PLACEHOLDER]
    return [SELECT_PLACEHOLDER] + cleaned


def _exclusive_select(host, label: str, options: list[str], key: str, disabled: bool = False) -> str:
    opts = _exclusive_options(options)
    current = st.session_state.get(key)
    if key not in st.session_state:
        st.session_state[key] = SELECT_PLACEHOLDER
    elif current not in opts:
        mapped = migrate_select_value(current, opts)
        st.session_state[key] = mapped if mapped in opts else SELECT_PLACEHOLDER
    return host.selectbox(label, opts, key=key, disabled=disabled)


_SAIR_REQUIRED_CHOICES = {
    "wrong_v": (("_sff_wv_tool", "أداة الرصد"), ("_sff_wv_etype", "سبب وتصنيف الخطأ"), ("_sff_wv_act", "الإجراء النظامي المطلوب")),
    "seizure": (("_sff_sz_cat", "تصنيف المضبوط"), ("_sff_sz_pst", "حالة اللوحة"), ("_sff_sz_dst", "حالة القائد"), ("_sff_sz_lic", "حالة رخصة القيادة"), ("_sff_sz_rsn", "أسباب القبض"), ("_sff_sz_yard", "جهة الإيداع")),
    "checkpoint": (("_sff_cp_t", "نوع المهمة"),),
    "refusal": (("_sff_rf_case", "نوع الامتناع"), ("_sff_rf_act", "الإجراء المتخذ")),
    "hazard": (("_sff_hz_tp", "نوع الخطر"), ("_sff_hz_imp", "التأثير على حركة السير"), ("_sff_hz_ent", "الجهة المختصة")),
}


def _sair_choice_gaps(form_id: str) -> list[str]:
    gaps = []
    driver_absent = form_id == "seizure" and driver_is_absent(st.session_state.get("_sff_sz_dst"))
    for key, label in _SAIR_REQUIRED_CHOICES.get(form_id, ()):
        if driver_absent and key == "_sff_sz_lic":
            continue
        if choice_is_unset(st.session_state.get(key)):
            gaps.append(label)
    return gaps




def _compress_logo_bytes_to_data_uri(raw_bytes: bytes, fallback_mime: str = "image/png") -> str:
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
        im.thumbnail((116, 116))
        out = io.BytesIO()
        im.save(out, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")
    except Exception:
        return f"data:{fallback_mime};base64," + base64.b64encode(raw_bytes).decode("ascii")


def _shrink_existing_data_uri(uri: str) -> str:
    try:
        if "," in uri and uri.startswith("data:image/"):
            _hdr, b64 = uri.split(",", 1)
            return _compress_logo_bytes_to_data_uri(base64.b64decode(b64))
    except Exception:
        pass
    return uri


@st.cache_resource(show_spinner=False)
def _discover_logo_data_uri() -> str:
    for mod_name in ("sair", "__main__"):
        mod = sys.modules.get(mod_name)
        if mod is None:
            continue
        for attr, val in list(vars(mod).items()):
            if isinstance(val, str):
                s = val.strip()
                if s.startswith("data:image/") and len(s) > 400:
                    return _shrink_existing_data_uri(s)
                if (s.startswith("iVBORw0KGgo") or s.startswith("/9j/")) and len(s) > 400 and " " not in s[:100]:
                    mime = "image/png" if s.startswith("iVBOR") else "image/jpeg"
                    return _shrink_existing_data_uri(f"data:{mime};base64,{s}")
            elif callable(val) and any(k in attr.lower() for k in ("logo", "emblem", "shiar")):
                try:
                    sig = inspect.signature(val)
                    if all(p.default is not inspect.Parameter.empty for p in sig.parameters.values()):
                        res = str(val() or "").strip()
                        if res.startswith("data:image/"):
                            return _shrink_existing_data_uri(res)
                        if res.startswith("iVBORw0KGgo"):
                            return _shrink_existing_data_uri(f"data:image/png;base64,{res}")
                except Exception:
                    pass

    for pat in ("*traffic*logo*", "*logo*", "*shiar*", "*emblem*", "*.png", "*.webp"):
        for p in sorted(_APP_DIR.glob(pat)):
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and 500 < p.stat().st_size < 900_000:
                if pat in ("*.png", "*.webp") and not any(w in p.stem.lower() for w in ("logo", "traffic", "moi", "amn", "emblem", "shiar", "meroor", "moroor")):
                    continue
                ext = p.suffix.lower().lstrip(".")
                mime = "image/jpeg" if ext == "jpg" else f"image/{ext}"
                return _compress_logo_bytes_to_data_uri(p.read_bytes(), mime)
    return ""




# ==============================================================================
# LOCAL SAIR DB: LOGS + SAVED REUSABLE SIGNATURES
# ==============================================================================
def _local_log_db_path() -> Path:
    return Path.home() / ".khafar_sair_field_logs.db"


def _init_sair_local_db(con: sqlite3.Connection) -> None:
    con.execute(
        "CREATE TABLE IF NOT EXISTS sair_logs ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "created_at TEXT, form_type TEXT, title TEXT, ref_no TEXT, "
        "hijri_date TEXT, wa_text TEXT, payload_json TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS saved_signatures ("
        "slot_role TEXT PRIMARY KEY, "
        "person_name TEXT, data_uri TEXT, updated_at TEXT)"
    )


def _save_sair_log(form_type: str, title: str, ref_no: str, hijri_date: str, wa_text: str, payload: dict) -> None:
    con = None
    try:
        con = sqlite3.connect(str(_local_log_db_path()))
        _init_sair_local_db(con)
        con.execute(
            "INSERT INTO sair_logs (created_at, form_type, title, ref_no, hijri_date, wa_text, payload_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (_ksa_now().strftime("%Y-%m-%d %H:%M"), form_type, title, ref_no, hijri_date, wa_text, json.dumps(payload, ensure_ascii=False)),
        )
        con.commit()
    except Exception:
        pass
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


def _load_recent_sair_logs(limit: int = 20) -> list[dict]:
    try:
        dbp = _local_log_db_path()
        if not dbp.exists():
            return []
        con = sqlite3.connect(str(dbp))
        try:
            _init_sair_local_db(con)
            rows = con.execute(
                "SELECT id, created_at, form_type, title, ref_no, hijri_date, wa_text, payload_json "
                "FROM sair_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        finally:
            con.close()
        return [
            {"id": r[0], "created_at": r[1], "form_type": r[2], "title": r[3], "ref_no": r[4], "hijri_date": r[5], "wa_text": r[6], "payload_json": r[7]}
            for r in rows
        ]
    except Exception:
        return []


def _save_reusable_signature(role_key: str, person_name: str, data_uri: str) -> None:
    try:
        con = sqlite3.connect(str(_local_log_db_path()))
        try:
            _init_sair_local_db(con)
            con.execute(
                "INSERT OR REPLACE INTO saved_signatures (slot_role, person_name, data_uri, updated_at) VALUES (?, ?, ?, ?)",
                (role_key, person_name, data_uri, _ksa_now().strftime("%Y-%m-%d %H:%M")),
            )
            con.commit()
        finally:
            con.close()
    except Exception:
        pass


def _load_reusable_signature(role_key: str) -> str:
    try:
        dbp = _local_log_db_path()
        if not dbp.exists():
            return ""
        con = sqlite3.connect(str(dbp))
        try:
            _init_sair_local_db(con)
            row = con.execute("SELECT data_uri FROM saved_signatures WHERE slot_role=?", (role_key,)).fetchone()
        finally:
            con.close()
        return str(row[0] or "") if row else ""
    except Exception:
        return ""


# ==============================================================================
# SIGNATURE IMAGE TRANSPARENCY & FINGERPRINT SVG GENERATOR (ACCIDENTS STYLE)
# ==============================================================================
def _clean_uploaded_signature_bytes(raw_bytes: bytes) -> str:
    try:
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(raw_bytes))
        im = ImageOps.exif_transpose(im).convert("RGBA")
        im.thumbnail((700, 320))
        px = im.getdata()
        cleaned = []
        for r, g, b, a in px:
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if a < 20 or lum > 218:
                cleaned.append((255, 255, 255, 0))
            elif lum > 175:
                fade_a = int((218 - lum) / 43.0 * a)
                cleaned.append((max(0, r - 35), max(0, g - 35), max(0, b - 20), fade_a))
            else:
                cleaned.append((max(0, int(r * 0.75)), max(0, int(g * 0.75)), min(255, int(b * 0.9)), a))
        im.putdata(cleaned)
        bbox = im.getbbox()
        if bbox:
            pad = 8
            im = im.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(im.width, bbox[2] + pad), min(im.height, bbox[3] + pad)))
        out = io.BytesIO()
        im.save(out, format="PNG")
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")
    except Exception:
        return "data:image/png;base64," + base64.b64encode(raw_bytes).decode("ascii")




def _sff_clean_photo_list(raw) -> list[dict]:
    """يقبل حتى 6 صور لمحاضر القبض والحجز وبقية محاضر السير الميدانية."""
    if not isinstance(raw, list):
        return []
    clean: list[dict] = []
    seen: set[str] = set()
    for item in raw[:SFF_FIELD_PHOTO_MAX]:
        if not isinstance(item, dict):
            continue
        b64 = str(item.get("b64") or "").strip()
        if b64.startswith("data:") and "," in b64:
            b64 = b64.split(",", 1)[-1].strip()
        sha = str(item.get("sha1") or "").strip()
        if len(b64) < 32:
            continue
        if sha and sha in seen:
            continue
        if sha:
            seen.add(sha)
        clean.append({"sha1": sha, "b64": b64})
        if len(clean) >= SFF_FIELD_PHOTO_MAX:
            break
    return clean[:SFF_FIELD_PHOTO_MAX]


def build_sair_field_photos_section_html(photos, *, show: bool = True) -> str:
    """يبني قسم المرفقات المصورة حتى 6 صور. من 5 إلى 6 صور تُعرض شبكة 3×2."""
    if not show:
        return ""
    cleaned = _sff_clean_photo_list(photos)[:SFF_FIELD_PHOTO_MAX]
    if not cleaned:
        return ""
    grid = len(cleaned) >= 5
    imgs: list[str] = []
    for item in cleaned[:SFF_FIELD_PHOTO_MAX]:
        b64 = item["b64"]
        if grid:
            imgs.append(
                '<img class="kh-fp-img kh-fp-sz-cell" alt="مرفق" '
                'style="display:block;width:100%;height:62px;max-height:62px;object-fit:contain;'
                'background:#F8FAFC;margin:0;padding:1px;border:1px solid #9CA3AF;box-sizing:border-box;" '
                f'src="data:image/jpeg;base64,{b64}">'
            )
        else:
            imgs.append(
                '<img class="kh-fp-img" alt="مرفق" '
                'style="display:inline-block;width:125px;height:84px;object-fit:cover;'
                'vertical-align:top;margin:3px;border:1px solid #9CA3AF;" '
                f'src="data:image/jpeg;base64,{b64}">'
            )
    if grid:
        style = (
            "<style id=\"kh-fp-six-grid\">"
            ".kh-fp-sz-32{page-break-inside:avoid!important;break-inside:avoid!important;}"
            ".kh-fp-sz-grid{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr))!important;"
            "gap:3px 5px!important;width:100%!important;box-sizing:border-box!important;}"
            ".kh-fp-sz-32 .kh-fp-img{display:block!important;width:100%!important;height:16.5mm!important;"
            "max-height:16.5mm!important;object-fit:contain!important;margin:0!important;padding:1px!important;"
            "background:#F8FAFC!important;border:1px solid #9CA3AF!important;box-sizing:border-box!important;}"
            "@media print{.kh-fp-sz-32 .kh-fp-img{width:100%!important;height:14.2mm!important;"
            "max-height:14.2mm!important;object-fit:contain!important;margin:0!important;}}"
            "</style>"
        )
        return (
            style
            + '<div class="kh-fp-box kh-fp-sz-32" style="page-break-inside:avoid;break-inside:avoid;'
            'margin:4px 0 2px 0;text-align:right;">'
            '<div class="kh-fp-title" style="font-weight:800;font-size:12px;color:#064E3B;margin:0 0 3px 0;">'
            "📎 المرفقات المصورة المعتمدة في المحضر</div>"
            '<div class="kh-fp-sz-grid" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));'
            'gap:4px 6px;width:100%;box-sizing:border-box;">'
            + "".join(imgs)
            + "</div></div>"
        )
    return (
        '<div class="kh-fp-box" style="page-break-inside:avoid;break-inside:avoid;margin:6px 0 4px 0;text-align:right;">'
        '<div class="kh-fp-title" style="font-weight:800;font-size:13px;color:#064E3B;margin:0 0 4px 0;">'
        "📎 المرفقات المصورة المعتمدة في المحضر</div>"
        + "".join(imgs)
        + "</div>"
    )


def render_sff_field_photos(form_id: str, ref_no: str, *, locked: bool = False) -> None:
    """رفع وعرض صور محاضر السير الميدانية بحد أقصى 6 صور."""
    import sair as _sair_photos

    form_id = str(form_id or "").strip()
    if form_id not in getattr(_sair_photos, "SAIR_PHOTO_TOOLS", ()):
        return
    ref = str(ref_no or "").strip() or "draft"
    st.session_state["_sair_fp_ctx"] = {"tool": form_id, "ref": ref}
    list_key = _sair_photos._fp_list_key(form_id, ref)
    show_key = _sair_photos._fp_show_key(form_id, ref)
    merge_key = _sair_photos._fp_merge_key(form_id, ref)
    dismiss_key = _sair_photos._fp_dismiss_key(form_id, ref)
    photos = _sff_clean_photo_list(st.session_state.get(list_key))[:SFF_FIELD_PHOTO_MAX]
    st.session_state[list_key] = photos
    if show_key not in st.session_state:
        st.session_state[show_key] = True

    title = _sair_photos.SAIR_PHOTO_TITLES.get(form_id, _sair_photos.SAIR_PHOTO_DEFAULT_TITLE)
    st.markdown(f"##### {title}")
    st.caption(SFF_FIELD_PHOTO_CAPTION)

    mu_key = f"sair_fp_mu_{_sair_photos._fp_token(form_id)}_{_sair_photos._fp_token(ref)}"
    uploaded = None
    if locked:
        st.caption("التوثيق معتمد. الرفع والحذف موقوفان.")
    elif len(photos) >= SFF_FIELD_PHOTO_MAX:
        st.caption(SFF_FIELD_PHOTO_FULL_MSG)
    elif _sair_photos.khafar_file_uploader is not None:
        uploaded = _sair_photos.khafar_file_uploader(
            "📷 تصوير أو اختيار صور",
            key=mu_key,
            accept_multiple_files=True,
            allow_pdf=False,
            preserve_alpha=False,
            disabled=False,
            help="كاميرا أو معرض على أندرويد وآيفون، أو ملفات على الكمبيوتر.",
        )
    else:
        uploaded = st.file_uploader(
            "📷 تصوير أو اختيار صور",
            type=["jpg", "jpeg", "png", "webp"],
            key=mu_key,
            accept_multiple_files=True,
            disabled=False,
        )

    files = []
    if uploaded is not None:
        files = uploaded if isinstance(uploaded, list) else [uploaded]
    token = _sair_photos._upload_batch_token(files)
    if token and token != st.session_state.get(merge_key) and not locked:
        dismissed = {str(item) for item in (st.session_state.get(dismiss_key) or []) if item}
        photos, dismissed = _sair_photos._ingest_field_photo_files(
            list(photos), files, dismissed, max_count=SFF_FIELD_PHOTO_MAX
        )
        photos = _sff_clean_photo_list(photos)[:SFF_FIELD_PHOTO_MAX]
        if len(photos) >= SFF_FIELD_PHOTO_MAX and len(files) > SFF_FIELD_PHOTO_MAX:
            st.warning(SFF_FIELD_PHOTO_CAP_MSG)
        st.session_state[list_key] = photos
        st.session_state[dismiss_key] = list(dismissed)
        st.session_state[merge_key] = token

    for idx, item in enumerate(list(photos)[:SFF_FIELD_PHOTO_MAX]):
        try:
            c_img, c_rot, c_del = st.columns([4, 1.3, 1.1])
            with c_img:
                st.image(f"data:image/jpeg;base64,{item['b64']}", width=160)
            src_fp = str(item.get("sha1") or "")[:8]
            with c_rot:
                if not locked and st.button(
                    "🔄 تدوير 90°",
                    key=f"sair_fp_rot_{_sair_photos._fp_token(form_id)}_{_sair_photos._fp_token(ref)}_{idx}_{src_fp}",
                ):
                    rotated_b64 = _sair_photos.rotate_photo_b64_clockwise(str(item.get("b64") or ""))
                    if not rotated_b64:
                        st.warning("تعذر تدوير الصورة.")
                    else:
                        updated = [dict(p) for p in photos][:SFF_FIELD_PHOTO_MAX]
                        # بصمة الرفع الأصلية تبقى كما هي حتى لا يعيد الرافع النسخة غير المدوّرة.
                        updated[idx] = {
                            "sha1": str(item.get("sha1") or ""),
                            "b64": rotated_b64,
                        }
                        st.session_state[list_key] = updated
                        st.rerun()
            with c_del:
                if not locked and st.button(
                    "🗑️ حذف",
                    key=f"sair_fp_del_{_sair_photos._fp_token(form_id)}_{_sair_photos._fp_token(ref)}_{idx}_{src_fp}",
                ):
                    remain = [p for n, p in enumerate(photos) if n != idx][:SFF_FIELD_PHOTO_MAX]
                    st.session_state[list_key] = remain
                    gone = str(item.get("sha1") or "").strip()
                    if gone:
                        dismissed_now = {str(x) for x in (st.session_state.get(dismiss_key) or []) if x}
                        dismissed_now.add(gone)
                        st.session_state[dismiss_key] = list(dismissed_now)
                    st.rerun()
        except Exception:
            st.caption("تعذر عرض معاينة إحدى الصور.")

    st.checkbox(
        "إظهار الصور المرفقة في المطبوع الرسمي (A4)",
        key=show_key,
        disabled=bool(locked),
    )


def _form_ready_to_collapse_officer_sig(form_id: str) -> bool:
    fid = str(form_id or "").strip()
    if not fid:
        return False
    if st.session_state.get(f"_sff_locked_{fid}") or st.session_state.get(f"_sff_saved_fp_{fid}"):
        return True
    if fid.startswith("rd_"):
        unit = fid[3:]
        if st.session_state.get(f"_sff_saved_fp_review_decl_{unit}"):
            return True
    if fid.startswith("pb_"):
        unit = fid[3:]
        if st.session_state.get(f"_sff_saved_fp_patrol_breakdown_{unit}"):
            return True
    if fid == "br_acc" and st.session_state.get("_kbr_saved_fp"):
        return True
    return False


def render_accidents_style_signatures_section(
    form_id: str,
    ref_no: str,
    signatories: list[dict],
) -> tuple[list[tuple[str, str, str, dict]], dict]:
    # Renders Accidents-style verification, live touch signature pad, fingerprint & digital seal
    lock_key = f"_sff_locked_{form_id}"
    seal_key = f"_sff_seal_{form_id}"
    is_locked = bool(st.session_state.get(lock_key, False))
    st.session_state["_khafar_draft_form"] = str(form_id)
    if form_id in ("wrong_v", "hazard", "seizure", "fleeing", "refusal"):
        try:
            render_sff_field_photos(form_id, ref_no, locked=is_locked)
        except Exception:
            st.warning("تعذر عرض قسم الصور. يمكنك متابعة المحضر بدون مرفقات.")

    st.markdown(
        """
        <style>
        @media only screen and (max-width: 820px) {
          .stApp [class*="st-key-_sff_pad_"],
          .stApp [class*="st-key-_sff_pad_"] [data-testid="stCustomComponentV1"],
          .stApp [class*="st-key-_sff_pad_"] iframe {
            width: 100% !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
            margin-left: 0 !important;
            margin-right: 0 !important;
            display: block !important;
          }
        }
        @media only screen and (max-width: 640px) {
          .stApp [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
          }
          .stApp [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
          .stApp [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            min-width: 100% !important;
            width: 100% !important;
            flex: 1 1 100% !important;
          }
          .stApp [data-testid="stRadio"],
          .stApp [data-testid="stRadio"] label,
          .stApp [class*="st-key-_sff_pad_"],
          .stApp [class*="st-key-_sff_pad_"] [data-testid="stCustomComponentV1"],
          .stApp [class*="st-key-_sff_pad_"] iframe {
            width: 100% !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="background:#0B5D3B;border:2px solid #C5A059;'
        'border-radius:14px;padding:10px 16px;margin:14px 0 10px 0;color:#FFFFFF;">'
        '<div style="font-size:16px;font-weight:800;color:#FFFFFF;">التوثيق والتوقيعات المعتمدة (تظهر مباشرة في المطبوع الرسمي A4 مثل الحوادث)</div>'
        '<div style="font-size:12.5px;color:#FFFFFF;margin-top:2px;">يمكنك التوقيع الحي بالإصبع أو الماوس، أو البصمة الرقمية، أو ترك أي خانة بدون توقيع إلكتروني لتوقيعها بالقلم بعد الطباعة.</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    ordinals = ("أولاً", "ثانياً", "ثالثاً", "رابعاً")
    resolved_blocks: list[tuple[str, str, str, dict]] = []
    any_signed = False

    for idx, sg in enumerate(signatories):
        slot_id = f"{form_id}_s{idx}"
        role_title = str(sg.get("role_title") or "").strip()
        person_line = str(sg.get("person_line") or "").strip()
        extra_line = str(sg.get("extra_line") or "").strip()
        role_save_tag = str(sg.get("save_tag") or f"role_{idx}")

        hdr_prefix = f"{ordinals[idx]}: " if len(signatories) > 1 and idx < len(ordinals) else " "
        _clean_p = person_line if (_is_real_person_name(person_line) and "/" in person_line and len(person_line.split("/",1)[1].strip()) > 1) else (person_line if _is_real_person_name(person_line) else "")
        _p_suffix = f" ({_clean_p})" if _clean_p else ""
        _sig_heading = role_title if str(role_title).startswith("توقيع") else f"توقيع  {role_title}"
        _is_officer_slot = "officer" in str(role_save_tag)
        _hdr_label = f"{_sig_heading}{_p_suffix}" if _is_officer_slot else f"بصمة / {_sig_heading}{_p_suffix}"
        st.markdown(f"#### {hdr_prefix}{_hdr_label}")

        col_opt, col_pad = st.columns([1.05, 1.75])
        with col_opt:
            _mode_key = f"_sff_mode_{slot_id}"
            if _is_officer_slot and st.session_state.get(_mode_key) == _AUTH_FP:
                st.session_state[_mode_key] = _AUTH_LIVE
            _auth_opts = [_AUTH_LIVE, _AUTH_UPLOAD, _AUTH_PAPER] if _is_officer_slot else [_AUTH_LIVE, _AUTH_FP, _AUTH_UPLOAD, _AUTH_PAPER]
            mode = st.radio(
                "وسيلة التوثيق المعتمدة:",
                _auth_opts,
                index=0,
                key=f"_sff_mode_{slot_id}",
                disabled=is_locked,
            )

        sig_uri_key = f"_sff_uri_{slot_id}"
        fp_meta_key = f"_sff_fpmeta_{slot_id}"
        clr_tok_key = f"_sff_clrtok_{slot_id}"
        current_uri = str(st.session_state.get(sig_uri_key) or "")
        if (
            not current_uri
            and "officer" in role_save_tag
            and not st.session_state.get(f"_sff_skip_device_{slot_id}")
        ):
            _device_raw = str(st.session_state.get("duty_sig_b64") or "").strip()
            if _device_raw:
                current_uri = _device_raw if _device_raw.startswith("data:") else "data:image/png;base64," + _device_raw
                st.session_state[sig_uri_key] = current_uri
        sig_meta: dict = {"mode": "paper", "data_uri": "", "badge": ""}

        with col_pad:
            officer_role = "officer" in str(role_save_tag)
            officer_edit_key = f"_sff_edit_officer_sig_{slot_id}"
            officer_collapsed = bool(
                officer_role
                and current_uri.startswith("data:image/")
                and _form_ready_to_collapse_officer_sig(form_id)
                and not st.session_state.get(officer_edit_key)
            )
            if officer_collapsed:
                st.caption("توقيع مستلم الخفر محفوظ ومعتمد.")
                st.markdown(
                    f'<div style="background:#FFFFFF;border:1.5px solid #0E7A5B;border-radius:10px;padding:6px;text-align:center;">'
                    f'<img src="{current_uri}" alt="توقيع مستلم الخفر المعتمد" style="max-height:58px;max-width:200px;object-fit:contain;" /></div>',
                    unsafe_allow_html=True,
                )
                if st.button("✏️ تعديل توقيع مستلم الخفر", key=f"_sff_edit_officer_btn_{slot_id}"):
                    st.session_state[officer_edit_key] = True
                    st.rerun()
                sig_meta = {"mode": "sig", "data_uri": current_uri, "badge": "توقيع إلكتروني معتمد"}
                any_signed = True
            elif mode in (_AUTH_LIVE, _AUTH_FP):
                saved_for_role = _load_reusable_signature(role_save_tag)
                if callable(_sair_sig_pad):
                    _saved_sair_uri = current_uri if current_uri.startswith("data:image/") else ""
                    _officer_slot = "officer" in str(role_save_tag)
                    _fp_mode = (mode == _AUTH_FP) and (not _officer_slot)
                    pad_val = _sair_sig_pad(
                        key=f"_sff_pad_{slot_id}",
                        title=f"{role_title}  وقّع هنا بالإصبع أو الماوس",
                        subtitle="",
                        saved=_saved_sair_uri,
                        initial_image=_saved_sair_uri,
                        ls_key=f"khafar_doc_sig::sff::{form_id}::{sig_uri_key}",
                        pad_id="sair_officer" if _officer_slot else str(sig_uri_key),
                        form_id=str(form_id),
                        accent="#0038A8",
                        allow_fingerprint=_fp_mode,
                        show_fingerprint=_fp_mode,
                        state_key=str(sig_uri_key),
                        auth_kind="fingerprint" if _fp_mode else "signature",
                    )
                    pad_mode = ""
                    pad_image = ""
                    if isinstance(pad_val, dict):
                        pad_mode = str(pad_val.get("mode") or pad_val.get("authKind") or pad_val.get("auth_kind") or "").strip().lower()
                        pad_image = str(
                            pad_val.get("image")
                            or pad_val.get("data_url")
                            or pad_val.get("dataUrl")
                            or pad_val.get("b64")
                            or ""
                        ).strip()
                        if pad_mode == "cleared" or pad_image == "__CLEARED__" or str(pad_val.get("action") or "") == "clear" or bool(pad_val.get("cleared")):
                            pad_val = "__CLEARED__"
                        elif pad_image.startswith("data:image/"):
                            pad_val = pad_image
                        elif len(pad_image) > 32:
                            pad_val = "data:image/png;base64," + pad_image
                        else:
                            pad_val = None
                    if pad_val == "__CLEARED__":
                        if current_uri:
                            st.session_state[sig_uri_key] = ""
                            current_uri = ""
                        st.session_state.pop(fp_meta_key, None)
                        if "officer" in role_save_tag:
                            st.session_state[f"_sff_skip_device_{slot_id}"] = True
                    elif isinstance(pad_val, str) and pad_val.startswith("data:image/"):
                        if pad_val != current_uri:
                            st.session_state[sig_uri_key] = pad_val
                            current_uri = pad_val
                        if pad_mode == "fingerprint" or (
                            mode == _AUTH_FP and isinstance(st.session_state.get(fp_meta_key), dict)
                        ):
                            st.session_state[fp_meta_key] = {
                                "uri": pad_val,
                                "code": hashlib.sha1(pad_val[:48].encode("utf-8")).hexdigest()[:8].upper(),
                                "ts": _ksa_now().strftime("%H:%M:%S"),
                            }
                        elif pad_mode == "signature":
                            st.session_state.pop(fp_meta_key, None)

                sb1, sb2 = st.columns(2)
                if current_uri.startswith("data:image/png") and not is_locked:
                    if sb1.button(" حفظ التوقيع للاستخدام السريع", use_container_width=True, key=f"_sff_svbtn_{slot_id}"):
                        _save_reusable_signature(role_save_tag, person_line, current_uri)
                        st.toast(" تم حفظ التوقيع لإدراجه بضغطة واحدة مستقبلاً.")
                if saved_for_role and not is_locked:
                    if sb2.button(" إدراج التوقيع المحفوظ", use_container_width=True, key=f"_sff_ldbtn_{slot_id}"):
                        st.session_state[sig_uri_key] = saved_for_role
                        st.session_state[clr_tok_key] = f"ld_{_ksa_now().strftime('%H%M%S%f')}"
                        st.rerun()

                if current_uri.startswith("data:image/"):
                    _is_fp_mark = bool((mode == _AUTH_FP) and (not officer_role))
                    _fp_info = st.session_state.get(fp_meta_key) if _is_fp_mark else None
                    _fp_code = str((_fp_info or {}).get("code") or "") if isinstance(_fp_info, dict) else ""
                    _fp_badge = (f"بصمة رقمية ({_fp_code})" if _fp_code else "بصمة رقمية معتمدة") if _is_fp_mark else "توقيع إلكتروني معتمد"
                    sig_meta = {"mode": "fp" if _is_fp_mark else "sig", "data_uri": current_uri, "badge": _fp_badge}
                    any_signed = True

            elif mode == _AUTH_UPLOAD:
                saved_for_role = _load_reusable_signature(role_save_tag)
                up_f = st.file_uploader(
                    "ارفع صورة التوقيع (يتم تفريغ الخلفية البيضاء تلقائياً لتظهر كحبر شفاف)",
                    type=["png", "jpg", "jpeg", "webp"],
                    key=f"_sff_up_{slot_id}",
                    disabled=is_locked,
                )
                if up_f is not None:
                    raw_b = up_f.getvalue()
                    if raw_b:
                        uh = hashlib.md5(raw_b).hexdigest()[:12]
                        if st.session_state.get(f"_sff_uph_{slot_id}") != uh:
                            cleaned_uri = _clean_uploaded_signature_bytes(raw_b)
                            st.session_state[sig_uri_key] = cleaned_uri
                            st.session_state[f"_sff_uph_{slot_id}"] = uh
                            current_uri = cleaned_uri
                u1, u2 = st.columns(2)
                if current_uri.startswith("data:image/") and not is_locked:
                    if u1.button(" حفظ كتوقيع افتراضي", use_container_width=True, key=f"_sff_upsv_{slot_id}"):
                        _save_reusable_signature(role_save_tag, person_line, current_uri)
                        st.toast(" تم حفظ صورة التوقيع.")
                if saved_for_role and not is_locked:
                    if u2.button(" استخدام التوقيع المحفوظ", use_container_width=True, key=f"_sff_upld_{slot_id}"):
                        st.session_state[sig_uri_key] = saved_for_role
                        current_uri = saved_for_role
                        st.rerun()
                if current_uri.startswith("data:image/"):
                    st.markdown(
                        f'<div style="background:#FFFFFF;border:1.5px solid #0E7A5B;border-radius:10px;padding:6px;text-align:center;">'
                        f'<img src="{current_uri}" style="max-height:58px;max-width:200px;object-fit:contain;" /></div>',
                        unsafe_allow_html=True,
                    )
                    sig_meta = {"mode": "sig", "data_uri": current_uri, "badge": "توقيع معتمد"}
                    any_signed = True
            else:
                st.caption(" ستُترك خانة التوقيع في المطبوع خطاً منقطاً للتوقيع الحي بالقلم بعد الطباعة.")

        resolved_blocks.append((role_title, person_line, extra_line, sig_meta))

    lc1, lc2 = st.columns([2.2, 1.0])
    show_seal = lc2.checkbox(" إظهار ختم التحقق الرقمي في المطبوع", value=True, key=f"_sff_showseal_{form_id}")

    with lc1:
        if not is_locked:
            sair_lock_clicked = st.button(" اعتماد التوثيق وقفل الحقول والتواقيع", type="primary", use_container_width=True, key=f"_sff_lockbtn_{form_id}")
            sair_batch_approve = bool(
                khafar_secugen.consume_batch_approve("اعتماد التوثيق وقفل الحقول والتواقيع")
            )
            if sair_lock_clicked or sair_batch_approve:
                _gaps = _sair_choice_gaps(form_id)
                _missing_marks = []
                for _idx, _sg in enumerate(signatories):
                    _slot = f"{form_id}_s{_idx}"
                    _mode_now = str(st.session_state.get(f"_sff_mode_{_slot}") or "")
                    if _mode_now == _AUTH_PAPER:
                        continue
                    _uri_now = str(st.session_state.get(f"_sff_uri_{_slot}") or "")
                    if not _uri_now.startswith("data:image/"):
                        _role = str(_sg.get("role_title") or _slot)
                        if _mode_now == _AUTH_FP:
                            _missing_marks.append(_role if _role.startswith("بصمة") else f"بصمة {_role}")
                        else:
                            _missing_marks.append(_role if _role.startswith("توقيع") else f"توقيع {_role}")
                if _gaps:
                    st.error("حدد الخيار بدقة قبل الاعتماد والطباعة: " + "، ".join(_gaps))
                elif _missing_marks:
                    st.error("أكمل التوثيق قبل القفل: " + "، ".join(_missing_marks))
                else:
                    raw_hash = hashlib.sha256(f"{form_id}|{ref_no}|{_ksa_now().isoformat()}".encode("utf-8")).hexdigest().upper()[:10]
                    st.session_state[lock_key] = True
                    st.session_state[seal_key] = {
                        "code": f"KH-SAIR-{raw_hash}",
                        "ts": _ksa_now().strftime("%Y/%m/%d - %H:%M"),
                    }
                    st.session_state[f"_sff_pending_autosave_{form_id}"] = True
                    st.rerun()
        else:
            if st.button(" فك القفل لتعديل البيانات أو التوقيع", use_container_width=True, key=f"_sff_unlockbtn_{form_id}"):
                st.session_state[lock_key] = False
                st.session_state.pop(f"_sff_saved_fp_{form_id}", None)
                st.session_state.pop(f"_sff_pending_autosave_{form_id}", None)
                st.rerun()

    seal_obj = st.session_state.get(seal_key)
    if not isinstance(seal_obj, dict) and any_signed:
        auto_h = hashlib.sha256(f"{form_id}|{ref_no}|{_today_hijri_str()}".encode("utf-8")).hexdigest().upper()[:8]
        seal_obj = {"code": f"KH-SAIR-{auto_h}", "ts": _ksa_now().strftime("%Y/%m/%d - %H:%M")}

    if is_locked and isinstance(seal_obj, dict):
        st.success(f" تم اعتماد التوثيق وقفل التواقيع  ختم التحقق الرقمي: ({seal_obj['code']}) | وقت الاعتماد: {seal_obj['ts']}")

    seal_for_print = seal_obj if (show_seal and isinstance(seal_obj, dict) and (any_signed or is_locked)) else {}
    return resolved_blocks, seal_for_print


# ==============================================================================
# WHATSAPP BAR & A4 PRINT SHELL WITH EMBEDDED SIGNATURES
# ==============================================================================
def build_violations_whatsapp_text(
    unit_header: str,
    recipient: str,
    intro_line: str,
    location: str,
    hijri_date: str,
    items_with_counts: list[tuple[str, str, int]],
    closing_line: str = "آمل العلم و الإحاطة ولسعادتكم تحياتي وتقديري",
) -> tuple[str, int]:
    u_hdr = unit_header.strip().strip("").strip("\ufe0f").strip()
    total = sum(max(0, int(c)) for _n, _lbl, c in items_with_counts)
    lines = [
        f"{u_hdr} ",
        "",
        recipient.strip(),
        "السلام عليكم ورحمة الله و بركاته",
        intro_line.strip(),
        f"الموقع : {location.strip()}",
        f"التاريخ : {_clean_hijri_str(hijri_date)}",
        "نوع المخالفات :- ",
    ]
    for ar_num, lbl, cnt in items_with_counts:
        lines.append(f"{ar_num}- {lbl.strip()} ({max(0, int(cnt))})")
    lines.append(f"*مجموع المخالفات({total})مخالفة*")
    if closing_line.strip():
        lines.append(closing_line.strip())
    return "\n".join(lines), total


def _render_whatsapp_bar(wa_text: str, key_tag: str) -> None:
    js_txt = json.dumps(wa_text, ensure_ascii=False)
    wa_url = "https://wa.me/?text=" + urllib.parse.quote(wa_text)
    bar_html = (
        '<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="utf-8">'
        "<style>"
        "body{margin:0;padding:2px;font-family:'Tajawal','Cairo',Arial,sans-serif;background:transparent;direction:rtl;}"
        ".row{display:flex;gap:10px;width:100%;box-sizing:border-box;}"
        ".btn{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:8px;"
        "height:46px;border-radius:12px;border:2px solid #EAB308;cursor:pointer;font-size:15px;"
        "font-weight:800;color:#FFFFFF;text-decoration:none;box-sizing:border-box;"
        "background:linear-gradient(135deg,#0B5D46 0%,#0E7A5B 100%);"
        "box-shadow:0 3px 10px rgba(6,78,59,0.18);transition:all 0.15s ease;}"
        ".btn:hover{background:linear-gradient(135deg,#059669 0%,#10B981 100%);border-color:#FACC15;}"
        ".btn-wa{background:linear-gradient(135deg,#065F46 0%,#15803D 100%);}"
        "</style></head><body>"
        '<div class="row">'
        '<button type="button" id="cpBtn" class="btn" onclick="copyWA()"> نسخ النص للواتساب بضغطة واحدة</button>'
        f'<a class="btn btn-wa" href="{html.escape(wa_url)}" target="_blank" rel="noopener"> فتح وإرسال في واتساب</a>'
        "</div>"
        "<script>"
        f"var WA_TEXT = {js_txt};"
        "function fallbackCopy(t){"
        "  var ta=document.createElement('textarea');ta.value=t;"
        "  ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);"
        "  ta.focus();ta.select();"
        "  try{document.execCommand('copy');}catch(e){}"
        "  document.body.removeChild(ta);"
        "}"
        "function copyWA(){"
        "  var b=document.getElementById('cpBtn');"
        "  if(navigator.clipboard && navigator.clipboard.writeText){"
        "    navigator.clipboard.writeText(WA_TEXT).then(function(){ok(b);}).catch(function(){fallbackCopy(WA_TEXT);ok(b);});"
        "  }else{fallbackCopy(WA_TEXT);ok(b);}"
        "}"
        "function ok(b){"
        "  b.innerHTML=' تم النسخ  الصق الآن في مجموعة الواتساب';"
        "  b.style.background='linear-gradient(135deg,#059669 0%,#10B981 100%)';"
        "  setTimeout(function(){b.innerHTML=' نسخ النص للواتساب بضغطة واحدة';b.style.background='';},3200);"
        "}"
        "</script></body></html>"
    )
    components.html(bar_html, height=56, scrolling=False)


def _render_sig_cell_inner_html(sig_meta: dict | None) -> str:
    if not isinstance(sig_meta, dict):
        return '<div class="sig-line-txt" style="margin-top:16px;font-size:12px;color:#374151;">التوقيع: .................................</div>'

    mode = sig_meta.get("mode", "paper")
    uri = str(sig_meta.get("data_uri") or "")
    badge = str(sig_meta.get("badge") or "")

    if mode == "sig" and uri.startswith("data:image/"):
        return (
            '<div class="sig-img-wrap" style="margin-top:4px;min-height:54px;display:flex;flex-direction:column;align-items:center;justify-content:center;">'
            f'<img class="sig-img" src="{uri}" alt="التوقيع" style="max-height:54px;max-width:190px;object-fit:contain;display:block;" />'
            '<div style="width:150px;border-bottom:1px dotted #9CA3AF;margin-top:2px;"></div>'
            + (f'<div class="sig-badge-txt" style="font-size:10px;color:#065F46;font-weight:800;margin-top:2px;"> {html.escape(badge)}</div>' if badge else "")
            + "</div>"
        )
    if mode == "fp" and uri.startswith("data:image/"):
        return (
            '<div class="fp-img-wrap" style="margin-top:4px;display:inline-flex;align-items:center;gap:7px;border:1px solid #A7F3D0;'
            'background:#F0FDF4;border-radius:7px;padding:4px 10px;">'
            f'<img class="fp-img" src="{uri}" alt="البصمة" style="width:38px;height:45px;object-fit:contain;display:block;" />'
            f'<div class="sig-badge-txt" style="text-align:right;font-size:10px;line-height:1.35;color:#064E3B;font-weight:800;"> {html.escape(badge)}<br/>موثق حيوياً</div>'
            "</div>"
        )
    return '<div class="sig-line-txt" style="margin-top:16px;font-size:12px;color:#374151;">التوقيع: .................................</div>'






def _build_a4_shell(
    doc_title: str,
    doc_subtitle: str,
    hijri_date: str,
    ref_no: str,
    unit_name: str,
    meta_line: str,
    body_html: str,
    sig_blocks: list,
    seal_info: dict | None = None,
    *,
    adaptive_layout: bool = False,
) -> str:
    logo_uri = _discover_logo_data_uri()
    if logo_uri:
        logo_html = f'<img class="a4-logo-img" src="{logo_uri}" alt="شعار المرور" style="width:62px;height:62px;object-fit:contain;display:block;margin:0 auto 4px auto;" />'
    else:
        logo_html = (
            '<div class="a4-logo-fallback" style="width:56px;height:56px;margin:0 auto 4px auto;border-radius:50%;'
            'border:2.5px solid #064E3B;background:#ECFDF5;display:flex;align-items:center;'
            'justify-content:center;font-weight:900;font-size:13px;color:#064E3B;">المرور</div>'
        )

    sig_cols_html = ""
    if adaptive_layout and len(sig_blocks) == 1:
        blk = sig_blocks[0]
        role_lbl, person_line = blk[0], blk[1]
        extra_line = blk[2] if len(blk) > 2 else ""
        s_meta = blk[3] if len(blk) > 3 else None
        sig_cols_html = (
            '<td class="kh-approval-cell" colspan="2">'
            '<div class="kh-approval-head">رجل المرور محرر المحضر / راصد الحالة</div>'
            f'<div class="sig-role-txt">{html.escape(role_lbl)}</div>'
            f'<div class="sig-person-txt">{html.escape(person_line)}</div>'
            + (f'<div class="sig-extra-txt">{html.escape(extra_line)}</div>' if extra_line else "")
            + _render_sig_cell_inner_html(s_meta)
            + "</td>"
        )
    elif len(sig_blocks) == 1:
        blk = sig_blocks[0]
        role_lbl, person_line = blk[0], blk[1]
        extra_line = blk[2] if len(blk) > 2 else ""
        s_meta = blk[3] if len(blk) > 3 else None
        sig_cols_html = (
            '<td style="width:56%;border:none;"></td>'
            '<td style="width:44%;text-align:center;vertical-align:top;padding:6px 8px;border:none;">'
            f'<div class="sig-role-txt" style="font-weight:800;color:#064E3B;font-size:13.2px;margin-bottom:3px;">{html.escape(role_lbl)}</div>'
            f'<div class="sig-person-txt" style="font-weight:700;color:#111827;font-size:12.8px;margin-bottom:3px;">{html.escape(person_line)}</div>'
            + (f'<div class="sig-extra-txt" style="font-size:11.2px;color:#374151;margin-bottom:3px;">{html.escape(extra_line)}</div>' if extra_line else "")
            + _render_sig_cell_inner_html(s_meta)
            + "</td>"
        )
    else:
        col_w = f"{100 // max(1, len(sig_blocks))}%"
        for blk in sig_blocks:
            role_lbl, person_line = blk[0], blk[1]
            extra_line = blk[2] if len(blk) > 2 else ""
            s_meta = blk[3] if len(blk) > 3 else None
            cell_cls = ' class="kh-approval-cell"' if adaptive_layout else ""
            sig_cols_html += (
                f'<td{cell_cls} style="width:{col_w};text-align:center;vertical-align:top;padding:6px 8px;border:none;">'
                f'<div class="sig-role-txt" style="font-weight:800;color:#064E3B;font-size:13px;margin-bottom:3px;">{html.escape(role_lbl)}</div>'
                f'<div class="sig-person-txt" style="font-weight:700;color:#111827;font-size:12.5px;margin-bottom:3px;">{html.escape(person_line)}</div>'
                + (f'<div class="sig-extra-txt" style="font-size:11px;color:#374151;margin-bottom:3px;">{html.escape(extra_line)}</div>' if extra_line else "")
                + _render_sig_cell_inner_html(s_meta)
                + "</td>"
            )

    seal_html = ""
    if isinstance(seal_info, dict) and seal_info.get("code"):
        seal_html = (
            '<div class="seal-bar" style="margin-top:8px;padding:5px 12px;background:#F0FDF4;border:1px solid #064E3B;'
            'border-right:4px solid #D4AF37;border-radius:5px;display:flex;justify-content:space-between;'
            'align-items:center;gap:8px;flex-wrap:wrap;font-size:10.8px;font-weight:800;color:#064E3B;">'
            f'<span> ختم التحقق والتوثيق الرقمي المعتمد  منظومة ميدان الخفر ({html.escape(unit_name)})</span>'
            f'<span>رمز التحقق: {html.escape(seal_info["code"])} &nbsp;|&nbsp; الاعتماد: {html.escape(seal_info.get("ts", ""))}</span>'
            "</div>"
        )

    template = '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__DOC_TITLE__</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@500;700;800;900&display=swap');
  @page {
    size: A4 portrait;
    margin: 7mm !important;
  }
  * {
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
    -webkit-text-size-adjust: 100% !important;
    text-size-adjust: 100% !important;
  }
  html, body {
    margin: 0 !important;
    padding: 0 !important;
    background: #FFFFFF !important;
    font-family: 'Tajawal', 'Cairo', 'Arial', sans-serif;
    color: #111827;
    direction: rtl;
  }
  table td, table th, .a4-outer-sheet td, .a4-outer-sheet th {
    white-space: normal !important;
    word-break: normal !important;
    overflow-wrap: break-word !important;
    overflow: visible !important;
  }
  #print-area.a4-outer-sheet table.hdr-tbl,
  .a4-outer-sheet table.hdr-tbl {
    width: 100% !important;
    max-width: 100% !important;
    table-layout: fixed !important;
    border-collapse: collapse !important;
    border-bottom: 2.5px solid #064E3B;
    margin-bottom: 10px;
    padding-bottom: 6px;
  }
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-right,
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-right div {
    width: auto !important;
    text-align: center !important;
    font-size: 12.4px !important;
    line-height: 1.48 !important;
    font-weight: 800 !important;
    color: #064E3B !important;
    white-space: nowrap !important;
    word-break: keep-all !important;
    overflow-wrap: normal !important;
    overflow: visible !important;
  }
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-center .doc-badge {
    font-size: 12.8px !important;
    padding: 4px 10px !important;
    max-width: 100% !important;
    white-space: normal !important;
    line-height: 1.35 !important;
  }
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-left,
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-left div,
  #print-area.a4-outer-sheet table.hdr-tbl td.hdr-left span {
    text-align: right !important;
    font-size: 11.8px !important;
    line-height: 1.55 !important;
    white-space: nowrap !important;
    word-break: keep-all !important;
    overflow-wrap: normal !important;
    padding-right: 4px !important;
  }
  .a4-outer-sheet {
    width: 794px;
    min-height: 1088px;
    margin: 0 auto;
    background: #FFFFFF !important;
    color: #111827 !important;
    padding: 24px 30px;
    border: 2.5px solid #064E3B;
    outline: 1.2px solid #D4AF37;
    outline-offset: -6px;
    position: relative;
    box-shadow: 0 10px 30px rgba(6, 78, 59, 0.12);
    transform-origin: top right;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .a4-outer-sheet.kh-photos-fit {
    padding: 12px 22px;
    min-height: 1000px;
  }
  .kh-fp-box { margin: 6px 0 2px 0; text-align: right; }
  .kh-fp-title { font-weight: 800; font-size: 13px; color: #064E3B; margin-bottom: 4px; }
  .kh-fp-img {
    display: inline-block;
    width: 125px;
    height: 84px;
    object-fit: cover;
    vertical-align: top;
    margin: 3px;
    border: 1px solid #9CA3AF;
  }
  @media print {
    html, body {
      margin: 0 !important;
      padding: 0 !important;
      width: 100% !important;
      background: #FFFFFF !important;
    }
    .a4-outer-sheet, .a4-sheet {
      box-sizing: border-box !important;
      width: 100% !important;
      max-width: 100% !important;
      min-width: 0 !important;
      margin: 0 auto !important;
      min-height: 274mm !important;
      max-height: 279mm !important;
      height: auto !important;
      overflow: hidden !important;
      page-break-inside: avoid !important;
      break-inside: avoid !important;
      page-break-after: avoid !important;
      transform: none !important;
      zoom: 1 !important;
    }
    .a4-outer-sheet table, .a4-sheet table {
      width: 100% !important;
      max-width: 100% !important;
      box-sizing: border-box !important;
    }
    .kh-fp-box { page-break-inside: avoid !important; break-inside: avoid !important; }
    .kh-fp-img {
      display: inline-block !important;
      width: 36mm !important;
      height: 24mm !important;
      object-fit: cover !important;
    }
    .a4-outer-sheet.kh-photos-fit { padding: 8px 16px !important; }
  }
  .a4-top-zone {
    width: 100%;
  }
  .a4-body-zone {
    width: 100%;
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    padding: 4px 0;
  }
  .a4-footer-zone {
    width: 100%;
    margin-top: auto;
    page-break-inside: avoid !important;
    break-inside: avoid !important;
  }
  .hdr-tbl td {
    vertical-align: middle;
    padding: 2px 4px;
    border: none;
    background: transparent !important;
  }
  .doc-badge {
    display: inline-block;
    max-width: 100%;
    background: #064E3B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 1.5px solid #D4AF37;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 13.4px;
    line-height: 1.35;
    font-weight: 800;
    margin-top: 2px;
    white-space: normal !important;
  }
  .doc-sub {
    font-size: 11.8px;
    color: #065F46 !important;
    font-weight: 700;
    margin-top: 3px;
  }
  .intro-block {
    margin: 4px 0 10px 0;
    font-size: 13.5px;
    line-height: 1.68;
    font-weight: 700;
    color: #111827 !important;
  }
  .intro-rec {
    font-size: 14.5px;
    font-weight: 900;
    color: #064E3B !important;
  }
  .closing-line {
    margin-top: 10px;
    font-size: 13.5px;
    font-weight: 800;
    text-align: center;
    color: #064E3B !important;
  }
  .sec-title {
    background: #ECFDF5 !important;
    color: #064E3B !important;
    border-right: 4.5px solid #064E3B;
    border-top: 1px solid #A7F3D0;
    border-bottom: 1px solid #A7F3D0;
    border-left: 1px solid #A7F3D0;
    padding: 5.5px 11px;
    font-size: 13.5px;
    font-weight: 800;
    margin: 10px 0 6px 0;
    border-radius: 5px;
  }
  .grid-tbl {
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 8px;
    font-size: 13px;
  }
  .grid-tbl th {
    background: #064E3B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 1px solid #064E3B;
    padding: 6px 10px;
    font-weight: 800;
    text-align: right;
    line-height: 1.35;
    white-space: nowrap;
  }
  .grid-tbl td {
    border: 1px solid #9CA3AF;
    padding: 5.5px 10px;
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
    background: #FFFFFF;
    font-weight: 700;
    vertical-align: middle;
    line-height: 1.4;
  }
  .grid-tbl tr:nth-child(even) td {
    background: #F9FAFB;
  }
  .lbl-cell {
    background: #F0FDF4 !important;
    color: #064E3B !important;
    -webkit-text-fill-color: #064E3B !important;
    font-weight: 800 !important;
    width: 21%;
    white-space: nowrap;
  }
  .note-box {
    border: 1px solid #9CA3AF;
    border-radius: 6px;
    padding: 10px 13px;
    font-size: 13.5px;
    line-height: 1.82;
    background: #FFFFFF !important;
    color: #111827 !important;
    font-weight: 600;
    margin-bottom: 8px;
    white-space: pre-wrap;
  }
  .sig-tbl {
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
    border-top: 2px solid #064E3B;
    padding-top: 6px;
    page-break-inside: avoid !important;
    break-inside: avoid !important;
  }
  .sig-tbl td {
    background: transparent !important;
  }
  .hdr-ref-line {
    white-space: nowrap !important;
    overflow: visible !important;
    word-break: keep-all !important;
  }
  .hdr-ref-line span {
    white-space: nowrap !important;
    display: inline !important;
  }
  /* ===== تمدد ذكي تكيّفي — للنماذج الميدانية الخمسة فقط ===== */
  .a4-outer-sheet.kh-adaptive-field {
    min-height: 280mm !important;
    height: auto !important;
    max-height: 280mm !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    box-sizing: border-box !important;
    padding: 10mm 11mm !important;
    transform-origin: top center !important;
  }
  .a4-outer-sheet.kh-adaptive-field .hdr-left {
    white-space: normal !important;
  }
  .a4-outer-sheet.kh-adaptive-field .hdr-ref-line,
  .a4-outer-sheet.kh-adaptive-field .hdr-ref-line * {
    white-space: nowrap !important;
    word-break: keep-all !important;
    overflow-wrap: normal !important;
  }
  .a4-outer-sheet.kh-adaptive-field .a4-body-zone {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    gap: 14px !important;
    padding: 2px 0 0 0 !important;
    min-height: 0 !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sec-title {
    font-size: 14px !important;
    padding: 7px 12px !important;
    border-right: 4px solid #065F46 !important;
    background: #F0FDF4 !important;
    margin: 0 0 8px 0 !important;
    border-radius: 5px !important;
    flex: 0 0 auto !important;
  }
  .a4-outer-sheet.kh-adaptive-field .grid-tbl {
    margin-bottom: 0 !important;
    flex: 0 0 auto !important;
    height: auto !important;
  }
  .a4-outer-sheet.kh-adaptive-field .grid-tbl td {
    padding: 12px 14px !important;
    font-size: 13.5px !important;
    line-height: 1.55 !important;
  }
  .a4-outer-sheet.kh-adaptive-field .grid-tbl th {
    padding: 10px 12px !important;
    font-size: 13px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .lbl-cell {
    background: #F4F9F6 !important;
  }
  .a4-outer-sheet.kh-adaptive-field.no-photos .note-box {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    padding: 16px 20px !important;
    font-size: 14px !important;
    line-height: 2.05 !important;
    border: 1px solid #CBD5E1 !important;
    border-right: 4px solid #065F46 !important;
    border-radius: 6px !important;
    background: #FCFDFC !important;
    margin-bottom: 0 !important;
    min-height: 72px !important;
  }
  .a4-outer-sheet.kh-adaptive-field.has-photos .note-box,
  .a4-outer-sheet.kh-adaptive-field.kh-photos-fit .note-box {
    flex: 0 0 auto !important;
    padding: 10px 14px !important;
    font-size: 13px !important;
    line-height: 1.7 !important;
    margin-bottom: 0 !important;
  }
  .a4-outer-sheet.kh-adaptive-field.has-photos,
  .a4-outer-sheet.kh-adaptive-field.kh-photos-fit {
    padding: 8mm 9mm !important;
    max-height: 280mm !important;
  }
  .a4-outer-sheet.kh-adaptive-field.has-photos .a4-body-zone,
  .a4-outer-sheet.kh-adaptive-field.kh-photos-fit .a4-body-zone {
    gap: 8px !important;
  }
  .a4-outer-sheet.kh-adaptive-field.has-photos .grid-tbl td,
  .a4-outer-sheet.kh-adaptive-field.kh-photos-fit .grid-tbl td {
    padding: 7px 10px !important;
    font-size: 12.8px !important;
    line-height: 1.4 !important;
  }
  .a4-outer-sheet.kh-adaptive-field .a4-footer-zone {
    margin-top: 16px !important;
    padding-top: 12px !important;
    border-top: 1.5px solid #065F46 !important;
    flex: 0 0 auto !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-tbl {
    margin-top: 0 !important;
    border-top: none !important;
    padding-top: 0 !important;
  }
  .a4-outer-sheet.kh-adaptive-field .kh-approval-cell {
    width: 100% !important;
    text-align: center !important;
    vertical-align: middle !important;
    padding: 14px 16px !important;
    border: 1.2px solid #065F46 !important;
    border-radius: 8px !important;
    background: #F0FDF4 !important;
    min-height: 95px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .kh-approval-head {
    font-size: 12.5px !important;
    font-weight: 800 !important;
    color: #065F46 !important;
    margin-bottom: 6px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-role-txt {
    font-size: 14px !important;
    font-weight: 800 !important;
    color: #064E3B !important;
    margin-bottom: 4px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-person-txt {
    font-size: 13.5px !important;
    font-weight: 700 !important;
    color: #111827 !important;
    margin-bottom: 4px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-extra-txt {
    font-size: 12px !important;
    color: #374151 !important;
    margin-bottom: 6px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-img-wrap {
    min-height: 70px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-img {
    max-height: 70px !important;
    max-width: 220px !important;
  }
  .a4-outer-sheet.kh-adaptive-field .sig-line-txt {
    margin-top: 22px !important;
    font-size: 13px !important;
    font-weight: 700 !important;
  }
  @media print {
    .a4-outer-sheet.kh-adaptive-field {
      min-height: 277mm !important;
      max-height: 280mm !important;
      padding: 8mm 9mm !important;
      justify-content: flex-start !important;
    }
    .a4-outer-sheet.kh-adaptive-field.no-photos .note-box {
      flex: 1 1 auto !important;
    }
  }
  @media screen {
    .note-box,
    .a4-outer-sheet .note-box,
    .a4-outer-sheet.kh-adaptive-field .note-box,
    .a4-outer-sheet.kh-adaptive-field.no-photos .note-box,
    #print-area .note-box {
      height: auto !important;
      max-height: none !important;
      overflow: visible !important;
      flex: 0 0 auto !important;
      flex-shrink: 0 !important;
      position: relative !important;
      z-index: 1 !important;
    }
    .a4-outer-sheet.kh-adaptive-field .sec-title,
    .a4-outer-sheet .sec-title {
      position: relative !important;
      z-index: 2 !important;
      flex-shrink: 0 !important;
    }
    .a4-outer-sheet.kh-adaptive-field {
      max-height: none !important;
      height: auto !important;
    }
  }
</style>
</head>
<body>
  <div id="print-area" class="a4-outer-sheet kh-sair-a4-sheet __PHOTO_FIT_CLASS__">
    <div class="a4-top-zone">
      <table class="hdr-tbl" style="width:100%!important;max-width:100%!important;table-layout:fixed!important;border-collapse:collapse!important;">
        <colgroup>
          <col style="width:32%!important;" />
          <col style="width:40%!important;" />
          <col style="width:28%!important;" />
        </colgroup>
        <tr>
          <td class="hdr-right" style="width:32%!important;text-align:center!important;vertical-align:middle!important;white-space:nowrap!important;padding:2px 2px!important;">
            <div style="white-space:nowrap!important;text-align:center!important;">المملكة العربية السعودية</div>
            <div style="white-space:nowrap!important;text-align:center!important;">وزارة الداخلية - الأمن العام</div>
            <div style="white-space:nowrap!important;text-align:center!important;">إدارة مرور منطقة جازان</div>
            <div style="white-space:nowrap!important;text-align:center!important;">__UNIT_NAME__</div>
            <div style="white-space:nowrap!important;text-align:center!important;">وحدة السير</div>
          </td>
          <td class="hdr-center" style="width:40%!important;text-align:center!important;vertical-align:middle!important;padding:2px 4px!important;">
            __LOGO_HTML__
            <div class="doc-badge">__DOC_TITLE__</div>
            <div class="doc-sub">__DOC_SUBTITLE__</div>
          </td>
          <td class="hdr-left" style="width:28%!important;text-align:right!important;vertical-align:middle!important;padding:2px 6px 2px 2px!important;white-space:nowrap!important;">
            <div class="hdr-ref-line" style="white-space:nowrap!important;">الرقم المرجعي: <span>__REF_NO__</span></div>
            <div style="white-space:nowrap!important;">التاريخ: <span>__HIJRI_DATE__ هـ</span></div>
            <div style="white-space:nowrap!important;">__META_LINE__</div>
          </td>
        </tr>
      </table>
    </div>

    <div class="a4-body-zone">
      __BODY_HTML__
    </div>

    __FIELD_PHOTOS_HTML__
    <div class="a4-footer-zone">
      <table class="sig-tbl">
        <tr>__SIG_COLS_HTML__</tr>
      </table>
      __SEAL_HTML__
    </div>
  </div>
</body>
</html>'''

    photo_html = ""
    photo_cls_parts: list[str] = []
    try:
        import sair as _sair_photos
        photo_html = _sair_photos.field_photos_print_html() or ""
    except Exception:
        photo_html = ""
    if adaptive_layout:
        photo_cls_parts.append("kh-adaptive-field")
        if photo_html:
            photo_cls_parts.extend(["has-photos", "kh-photos-fit"])
        else:
            photo_cls_parts.append("no-photos")
    elif photo_html:
        photo_cls_parts.append("kh-photos-fit")
    photo_cls = " ".join(photo_cls_parts)

    return (
        template
        .replace("__SHEET_CLASSES__", html.escape(_SHEET_CLASSES))
        .replace("__DOC_TITLE__", html.escape(doc_title))
        .replace("__DOC_SUBTITLE__", html.escape(doc_subtitle))
        .replace("__UNIT_NAME__", html.escape(unit_name))
        .replace("__LOGO_HTML__", logo_html)
        .replace("__REF_NO__", html.escape(ref_no))
        .replace("__HIJRI_DATE__", html.escape(_clean_hijri_str(hijri_date)))
        .replace("__META_LINE__", html.escape(meta_line))
        .replace("__BODY_HTML__", body_html)
        .replace("__FIELD_PHOTOS_HTML__", photo_html)
        .replace("__PHOTO_FIT_CLASS__", photo_cls)
        .replace("__SIG_COLS_HTML__", sig_cols_html)
        .replace("__SEAL_HTML__", seal_html)
    )








_STAMP_USES_DATA_URI = False
_SIGS_JSON_DEFAULT = '{}'
_CREATED_AT_FMT = '%Y/%m/%d %H:%M'


def _get_stable_ref_no(form_id: str, prefix: str) -> str:
    rk = f"_sff_stable_ref_{form_id}"
    if not st.session_state.get(rk):
        st.session_state[rk] = f"{prefix}-{_ksa_now().strftime('%m%d-%H%M%S')}"
    return str(st.session_state[rk])


def _reset_sair_draft(form_id: str, prefix: str) -> None:
    st.session_state[f"_sff_stable_ref_{form_id}"] = f"{prefix}-{_ksa_now().strftime('%m%d-%H%M%S')}"
    st.session_state[f"_sff_locked_{form_id}"] = False
    st.session_state.pop(f"_sff_seal_{form_id}", None)
    st.session_state.pop(f"_sff_saved_fp_{form_id}", None)
    st.session_state.pop(f"_sff_pending_autosave_{form_id}", None)
    st.session_state.pop(f"_sff_deftm_{form_id[:2]}", None)
    _clear_gated_pdf_bar_state(f"sff_{form_id}")
    try:
        import sair as _sair_photos
        _sair_photos.clear_tool_field_photos(form_id)
    except Exception:
        pass


def _format_stamp_for_records(data_uri: str, sample_uses_uri: bool) -> str:
    s = str(data_uri or "").strip()
    if not s:
        return ""
    if sample_uses_uri:
        return s if s.startswith("data:") else f"data:image/png;base64,{s}"
    if "," in s and s.startswith("data:"):
        return s.split(",", 1)[1]
    return s


def _archive_sair_to_official_vault(doc_pack: dict, a4_html: str, sig_blocks: list, seal_info: dict | None) -> tuple[bool, str, str]:
    doc_no = str(doc_pack.get("ref_no") or f"SAIR-{_ksa_now().strftime('%m%d-%H%M%S')}").strip()
    form_type = str(doc_pack.get("form_type") or "sair_report").strip()
    form_title = str(doc_pack.get("title") or "محضر قسم السير").strip()
    hijri_dt = str(doc_pack.get("hijri_date") or _today_hijri_str()).strip()
    location = str(doc_pack.get("location") or "محافظة العارضة").strip()
    off_name = str(doc_pack.get("officer_name") or "").strip()
    off_rank = str(doc_pack.get("officer_rank") or "رقيب").strip()
    officer_full = f"{off_rank} / {off_name}".strip(" /") or "راصد الحالة  قسم السير"
    party_name = str(doc_pack.get("party_name") or location).strip()
    party_id = str(doc_pack.get("party_id") or "").strip()
    plate_no = str(doc_pack.get("plate_no") or "").strip()
    wa_text = str(doc_pack.get("wa_text") or "").strip()

    sig_uri = ""
    auth_mode = "توقيع ورقي"
    if sig_blocks and len(sig_blocks[0]) > 3 and isinstance(sig_blocks[0][3], dict):
        s_meta = sig_blocks[0][3]
        raw_u = str(s_meta.get("data_uri") or "")
        if raw_u.startswith("data:image/"):
            sig_uri = raw_u
            auth_mode = "بصمة رقمية" if s_meta.get("mode") == "fp" else "توقيع حي"

    verify_hash = ""
    if isinstance(seal_info, dict) and seal_info.get("code"):
        verify_hash = str(seal_info["code"])
    else:
        verify_hash = "KH-SAIR-" + hashlib.sha256(f"{doc_no}|{form_title}|{_ksa_now().isoformat()}".encode("utf-8")).hexdigest().upper()[:8]

    gps_coords = ""
    try:
        for gk in ("sair_coords", "gps_coords", "current_gps", "officer_coords"):
            gv = str(st.session_state.get(gk) or "").strip()
            if gv:
                gps_coords = gv
                break
    except Exception:
        gps_coords = ""

    fields_payload = {
        "القسم": "قسم مرور محافظة العارضة  وحدة السير",
        "نوع الوثيقة": form_title,
        "الرقم المرجعي": doc_no,
        "التاريخ الهجري": f"{hijri_dt} هـ",
        "الموقع / الطريق": location,
        "راصد الحالة": officer_full,
    }
    extra_vals = doc_pack.get("values")
    if isinstance(extra_vals, dict):
        extra_vals = stringify_fields_map(extra_vals)
        for ek, ev in extra_vals.items():
            if ek and ev is not None and ek not in fields_payload:
                fields_payload[ek] = ev
            elif ek and ev is not None and ek in (
                "patrol_no", "veh_model", "plate_no", "odometer", "hijri_dt", "tm",
                "location", "fault_type", "fault_other", "veh_status", "alt_status",
                "off_rank", "off_name", "off_contact", "supply_name", "narrative",
            ):
                fields_payload[ek] = ev
    if party_name and party_name != location:
        fields_payload["الطرف / السائق"] = party_name
    if party_id:
        fields_payload["رقم الهوية / المرجع"] = party_id
    if plate_no:
        fields_payload["رقم اللوحة"] = plate_no
    try:
        import sair as _sair_photos
        snap = _sair_photos.field_photos_archive_snapshot()
        if isinstance(snap, dict) and snap.get("photos"):
            fields_payload["field_photos"] = list(snap["photos"])[:SFF_FIELD_PHOTO_MAX]
            fields_payload["show_field_photos"] = bool(snap.get("show", True))
            fields_payload["photo_tool"] = snap.get("tool") or form_type
            fields_payload["photo_ref"] = snap.get("ref") or doc_no
    except Exception:
        pass

    import khafar_cloud_vault as kcv
    unified_rec = {
        "doc_no": doc_no,
        "form_id": f"sair_{form_type}",
        "form_title": form_title,
        "category": "السير",
        "party_name": party_name,
        "party_id": party_id,
        "plate_no": plate_no,
        "gps_coords": gps_coords,
        "created_at": _ksa_now().strftime(_CREATED_AT_FMT),
        "fields": fields_payload,
        "fields_json": json.dumps(fields_payload, ensure_ascii=False),
        "legal_text": wa_text,
        "officer_full": officer_full,
        "duty_full": officer_full,
        "dept_name": "قسم مرور محافظة العارضة  قسم السير",
        "verify_hash": verify_hash,
        "officer_stamp_b64": sig_uri,
        "archived_html": a4_html,
        "signatures_json": json.dumps({"officer": sig_uri} if sig_uri else {}, ensure_ascii=False),
    }
    try:
        if save_unified_archive_record(unified_rec):
            _save_sair_log(form_type, form_title, doc_no, hijri_dt, wa_text, fields_payload)
            return True, doc_no, "حفظ في الأرشيف الرسمي عبر المسار الموحّد"
    except Exception:
        pass
    con = kcv.db_connect() if hasattr(kcv, "db_connect") else sqlite3.connect(str(kcv.get_unified_db_path()))
    action_kind = "حفظ"
    saved_id = 0
    now_str = _ksa_now().strftime(_CREATED_AT_FMT)
    try:
        cols_meta = con.execute("PRAGMA table_info(records)").fetchall()
        table_cols = [r[1] for r in cols_meta]
        if not table_cols:
            raise RuntimeError("جدول الأرشيف records غير موجود في قاعدة البيانات الموحدة")

        uses_uri = _STAMP_USES_DATA_URI
        try:
            probe = con.execute(
                "SELECT citizen_stamp_b64, officer_stamp_b64 FROM records "
                "WHERE (citizen_stamp_b64 IS NOT NULL AND citizen_stamp_b64 != '') "
                "OR (officer_stamp_b64 IS NOT NULL AND officer_stamp_b64 != '') ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if probe:
                p_str = str(probe[0] or probe[1] or "").strip()
                uses_uri = p_str.startswith("data:")
        except Exception:
            pass

        formatted_stamp = _format_stamp_for_records(sig_uri, uses_uri)
        now_str = _ksa_now().strftime(_CREATED_AT_FMT)

        sigs_obj = (
            [{"role": "راصد الحالة", "name": officer_full, "mode": auth_mode, "stamp": formatted_stamp}]
            if _SIGS_JSON_DEFAULT == "[]"
            else {"officer": {"name": officer_full, "mode": auth_mode, "stamp": formatted_stamp}}
        )

        row_values = {
            "doc_no": doc_no,
            "form_id": f"sair_{form_type}",
            "form_title": form_title,
            "category": "السير",
            "party_name": party_name,
            "party_id": party_id,
            "plate_no": plate_no,
            "gps_coords": gps_coords,
            "created_at": now_str,
            "fields_json": json.dumps(fields_payload, ensure_ascii=False),
            "legal_text": wa_text,
            "citizen_stamp_b64": "",
            "citizen_auth_mode": "",
            "officer_stamp_b64": formatted_stamp,
            "attachment_b64": "",
            "officer_full": officer_full,
            "duty_full": officer_full,
            "dept_name": "قسم مرور محافظة العارضة  قسم السير",
            "verify_hash": verify_hash,
            "officer_auth_mode": auth_mode,
            "duty_auth_mode": auth_mode,
            "duty_stamp_b64": formatted_stamp,
            "receiver_name": officer_full,
            "receiver_role": "رجل المرور راصد الحالة",
            "device_hash": _sair_device_hash(),
            "signatures_json": json.dumps(sigs_obj, ensure_ascii=False),
            "archived_html": a4_html,
        }

        if hasattr(kcv, "revive_deleted_record"):
            try:
                kcv.revive_deleted_record(con, doc_no=doc_no, verify_hash=verify_hash)
            except Exception:
                pass

        write_cols = [c for c in table_cols if c != "id" and c in row_values]
        form_id_key = str(row_values.get("form_id") or "").strip()
        existing = None
        if form_id_key:
            existing = con.execute(
                "SELECT id, created_at FROM records WHERE doc_no = ? AND COALESCE(form_id,'') = ? LIMIT 1",
                (doc_no, form_id_key),
            ).fetchone()
        if existing is None:
            existing = con.execute(
                "SELECT id, created_at FROM records WHERE doc_no = ? AND COALESCE(form_id,'') = '' LIMIT 1",
                (doc_no,),
            ).fetchone()
        if existing:
            upd_cols = [c for c in write_cols if c != "doc_no"]
            set_clause = ", ".join(f'"{c}" = ?' for c in upd_cols)
            con.execute(
                f'UPDATE records SET {set_clause} WHERE id = ?',
                [row_values[c] for c in upd_cols] + [existing[0]],
            )
            action_kind = "تحديث"
        else:
            col_csv = ", ".join(f'"{c}"' for c in write_cols)
            ph_csv = ", ".join("?" for _ in write_cols)
            con.execute(
                f'INSERT INTO records ({col_csv}) VALUES ({ph_csv})',
                [row_values[c] for c in write_cols],
            )
            action_kind = "إدراج"
        con.commit()
        try:
            saved_id = existing[0] if existing else con.execute("SELECT last_insert_rowid()").fetchone()[0]
            if saved_id:
                kcv.spill_record_heavy(con, int(saved_id))
                con.commit()
        except Exception:
            pass
    finally:
        try:
            con.close()
        except Exception:
            pass

    _save_sair_log(form_type, form_title, doc_no, hijri_dt, wa_text, fields_payload)

    try:
        clear_unified_archive_count_caches()
    except Exception:
        pass
    try:
        import khafar_stats as _ks
        _ks.log_document_certified({
            "doc_no": doc_no,
            "form_id": f"sair_{form_type}",
            "form_title": form_title,
            "category": "السير",
            "officer_full": officer_full,
            "dept_name": "قسم مرور محافظة العارضة — وحدة السير",
            "verify_hash": verify_hash,
        })
    except Exception:
        pass

    cloud_note = "محفوظ في قاعدة الأرشيف الموحدة"
    push_fn = getattr(kcv, "schedule_record_cloud_push", None)
    if callable(push_fn):
        try:
            push_fn(int(saved_id or 0), doc_no, now_str)
            cloud_note = "حُفظ محلياً، ومزامنة هذا المحضر تعمل في الخلفية"
        except Exception:
            pass

    return True, doc_no, f"{action_kind} في الأرشيف الرسمي  {cloud_note}"


def build_sair_print_component_html(a4_html: str) -> str:
    """مكوّن طباعة داخل components.html. ورقة A4 تُمرَّر Base64 فقط."""
    b64_a4 = base64.b64encode(str(a4_html or "").encode("utf-8")).decode("ascii")
    btn_doc = r"""<!DOCTYPE html>
<html dir="rtl" lang="ar"><head><meta charset="utf-8">
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 4px; background: transparent; overflow: hidden;
    direction: rtl; font-family: 'Tajawal', 'Cairo', Arial, sans-serif;
  }
  .bar { display: flex; flex-direction: column; gap: 8px; width: 100%; }
  .p-btn, .a-btn {
    min-height: 52px; border-radius: 12px; cursor: pointer; font-family: inherit;
    font-weight: 900; color: #FFFFFF; text-decoration: none;
    display: flex; align-items: center; justify-content: center; text-align: center;
    line-height: 1.25; padding: 8px 10px;
    touch-action: manipulation; -webkit-tap-highlight-color: transparent;
  }
  .p-btn {
    border: 2.5px solid #FACC15; font-size: 15px;
    background: linear-gradient(135deg, #059669 0%, #0E7A5B 100%);
  }
  .a-btn {
    border: 2px solid #EAB308; font-size: 14px;
    background: linear-gradient(135deg, #064E3B 0%, #0B5D46 100%);
  }
  @media (min-width: 760px) {
    .bar { flex-direction: row; }
    .p-btn { flex: 1.2; }
    .a-btn { flex: 1.15; }
  }
</style></head><body>
<div class="bar">
  <button type="button" id="khA4PrintBtn" class="p-btn">🖨️ طباعة فورية (A4) / حفظ PDF</button>
  <a id="khA4StandaloneLink" class="a-btn" target="_blank" rel="noopener" href="#">📄 فتح ورقة الطباعة المستقلة (للآيفون والجوال)</a>
</div>
<script>
var B64_A4_DOC = "__B64_A4__";

(function () {
  try {
    var frame = window.frameElement;
    if (frame) {
      var sb = String(frame.getAttribute("sandbox") || "");
      var changed = false;
      if (sb.indexOf("allow-modals") === -1) { sb += " allow-modals"; changed = true; }
      if (sb.indexOf("allow-popups-to-escape-sandbox") === -1) { sb += " allow-popups-to-escape-sandbox"; changed = true; }
      if (sb.indexOf("allow-popups") === -1) { sb += " allow-popups"; changed = true; }
      if (changed) {
        var onceKey = "kh_a4_sandbox_reload_once";
        var store = null;
        try { store = window.sessionStorage; } catch (eStore) { store = null; }
        if (!store) { try { store = window.parent.sessionStorage; } catch (eStore2) { store = null; } }
        if (!store || store.getItem(onceKey) !== "1") {
          try { if (store) store.setItem(onceKey, "1"); } catch (eSet) {}
          frame.setAttribute("sandbox", sb.replace(/^\s+/, ""));
          window.location.reload();
          return;
        }
      }
    }
  } catch (eSandbox) {}

  function khDecodeUtf8B64(b64) {
    var bin = atob(b64);
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder("utf-8").decode(bytes);
  }

  function khScopeCss(css, scope) {
    var brace = String.fromCharCode(123);
    var pattern = new RegExp("([^" + brace + "}]+)\\" + brace, "g");
    return String(css || "").replace(pattern, function (full, sel) {
      var head = String(sel || "");
      var trimmed = head.trim();
      if (!trimmed || trimmed.charAt(0) === "@") return full;
      var parts = trimmed.split(",");
      var scoped = parts.map(function (one) {
        one = one.trim();
        if (!one || one.indexOf(scope) === 0) return one;
        if (one === "*") return scope + " *";
        if (one === "html" || one === "body" || one === "html, body") return scope;
        return scope + " " + one;
      }).join(", ");
      return head.replace(trimmed, scoped) + "{";
    });
  }

  function khPrintGeometryCss(scope) {
    var p = scope ? (scope + " ") : "";
    return [
      "@page { size: A4 portrait; margin: 7mm !important; }",
      "html, body { margin: 0 !important; padding: 0 !important; width: 100% !important; background: #FFFFFF !important; height: auto !important; }",
      (scope ? (scope + " { display: block !important; visibility: visible !important; box-sizing: border-box !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; margin: 0 auto !important; padding: 0 !important; background: #FFFFFF !important; direction: rtl !important; }") : ""),
      p + ".a4-sheet, " + p + ".a4-outer-sheet {",
      "  box-sizing: border-box !important;",
      "  width: 100% !important;",
      "  max-width: 100% !important;",
      "  min-width: 0 !important;",
      "  margin: 0 auto !important;",
      "  min-height: 274mm !important;",
      "  max-height: 279mm !important;",
      "  height: auto !important;",
      "  overflow: hidden !important;",
      "  page-break-inside: avoid !important;",
      "  break-inside: avoid !important;",
      "  page-break-after: avoid !important;",
      "  break-after: avoid !important;",
      "  background: #FFFFFF !important;",
      "  transform: none !important;",
      "  zoom: 1 !important;",
      "}",
      p + ".a4-sheet table, " + p + ".a4-outer-sheet table {",
      "  width: 100% !important;",
      "  max-width: 100% !important;",
      "  box-sizing: border-box !important;",
      "}",
      p + ".no-print, " + p + ".toolbar { display: none !important; }"
    ].join("\n");
  }

  function khIsolationCss() {
    return [
      "@media screen { #kh-a4-print-root { display: none !important; } }",
      "@media print {",
      "  .stApp { display: none !important; visibility: hidden !important; height: 0 !important; overflow: hidden !important; }",
      "  body > *:not(#kh-a4-print-root) { display: none !important; height: 0 !important; max-height: 0 !important; overflow: hidden !important; }",
      khPrintGeometryCss("#kh-a4-print-root"),
      "}"
    ].join("\n");
  }

  function khParseA4(fullHtml) {
    var parsed = new DOMParser().parseFromString(String(fullHtml || ""), "text/html");
    var scripts = parsed.querySelectorAll("script");
    for (var i = 0; i < scripts.length; i++) scripts[i].remove();
    var css = "";
    var styles = parsed.querySelectorAll("style");
    for (var s = 0; s < styles.length; s++) css += (styles[s].textContent || "") + "\n";
    var area = parsed.getElementById("print-area") || parsed.querySelector(".a4-sheet") || parsed.body;
    var sheet = area ? area.outerHTML : "";
    return { css: css, sheet: sheet, title: parsed.title || "ورقة طباعة رسمية" };
  }

  function khStandaloneHtml(fullHtml) {
    var pack = khParseA4(fullHtml);
    var sc = "<" + "/script>";
    var bar = '<div class="no-print" style="max-width:794px;margin:10px auto;padding:10px;text-align:center;">'
      + '<button type="button" onclick="window.focus();window.print();" style="height:48px;padding:0 16px;border-radius:10px;border:2px solid #FACC15;background:#059669;color:#fff;font-weight:900;font-size:16px;cursor:pointer;">'
      + "🖨️ اضغط هنا للطباعة أو حفظ/مشاركة PDF</button></div>";
    var boot = "<script>window.addEventListener('load',function(){setTimeout(function(){try{window.focus();window.print();}catch(e){}},250);});" + sc;
    var pageCss = pack.css + "\n@media print {\n" + khPrintGeometryCss("") + "\n.no-print { display: none !important; }\n}";
    return "<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
      + "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
      + "<title>" + String(pack.title || "ورقة طباعة رسمية").replace(/</g, "") + "</title>"
      + "<style>" + pageCss + "</style></head><body style=\"margin:0;background:#FFFFFF;color:#111;\">"
      + bar + pack.sheet + boot + "</body></html>";
  }

  var FULL_HTML = "";
  try { FULL_HTML = khDecodeUtf8B64(B64_A4_DOC); } catch (eDec) { FULL_HTML = ""; }

  function khEnsureBlob() {
    var link = document.getElementById("khA4StandaloneLink");
    if (!link || !FULL_HTML) return "";
    try {
      if (link.getAttribute("data-blob")) URL.revokeObjectURL(link.getAttribute("data-blob"));
    } catch (eRev) {}
    var blob = new Blob([khStandaloneHtml(FULL_HTML)], { type: "text/html;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    link.href = url;
    link.setAttribute("data-blob", url);
    return url;
  }

  function khPingArchive() {
    try {
      var doc = window.parent && window.parent.document;
      if (!doc) return;
      var btn = doc.querySelector('[class*="st-key-_sff_print_save_"] button');
      if (btn) btn.click();
    } catch (ePing) {}
  }

  function khMountAndPrint() {
    var parentWin = window.parent;
    var parentDoc = parentWin && parentWin.document;
    if (!parentDoc || !parentDoc.body || !FULL_HTML) throw new Error("no-parent");
    var pack = khParseA4(FULL_HTML);
    var styleEl = parentDoc.getElementById("kh-a4-print-style");
    if (!styleEl) {
      styleEl = parentDoc.createElement("style");
      styleEl.id = "kh-a4-print-style";
      (parentDoc.head || parentDoc.documentElement).appendChild(styleEl);
    }
    styleEl.textContent = khScopeCss(pack.css, "#kh-a4-print-root") + "\n" + khIsolationCss();
    var root = parentDoc.getElementById("kh-a4-print-root");
    if (!root) {
      root = parentDoc.createElement("div");
      root.id = "kh-a4-print-root";
      root.setAttribute("dir", "rtl");
      parentDoc.body.appendChild(root);
    }
    root.innerHTML = pack.sheet;
    try { window.parent.focus(); } catch (eFocus) {}
    window.parent.print();
    try { window.parent.addEventListener("afterprint", khPingArchive, { once: true }); } catch (eAfter) {}
  }

  function khOpenBlobFallback() {
    var url = khEnsureBlob();
    var opened = null;
    try { opened = window.open(url, "_blank"); } catch (eOpen) { opened = null; }
    if (!opened) {
      var link = document.getElementById("khA4StandaloneLink");
      if (link) link.click();
    }
    setTimeout(khPingArchive, 700);
  }

  khEnsureBlob();

  var printBtn = document.getElementById("khA4PrintBtn");
  if (printBtn) {
    printBtn.addEventListener("click", function (ev) {
      if (ev && ev.preventDefault) ev.preventDefault();
      try {
        khMountAndPrint();
      } catch (ePrint) {
        khOpenBlobFallback();
      }
    });
  }
  var link = document.getElementById("khA4StandaloneLink");
  if (link) {
    link.addEventListener("click", function () {
      setTimeout(khPingArchive, 700);
    });
  }
})();
</script></body></html>"""
    return btn_doc.replace("__B64_A4__", b64_a4)


def _extract_print_area_html(html_doc: str) -> str:
    """يستخرج كتلة #print-area كاملة مع احترام التداخل."""
    raw = str(html_doc or "")
    m = re.search(r'<div\b[^>]*\bid=["\']print-area["\'][^>]*>', raw, flags=re.I)
    if not m:
        body = re.search(r"<body\b[^>]*>(.*?)</body\s*>", raw, flags=re.I | re.S)
        return (body.group(1) if body else raw).strip()
    start = m.start()
    i = m.end()
    depth = 1
    while i < len(raw) and depth > 0:
        nxt_open = re.search(r"<div\b", raw[i:], flags=re.I)
        nxt_close = re.search(r"</div\s*>", raw[i:], flags=re.I)
        if not nxt_close:
            break
        open_at = nxt_open.start() if nxt_open else None
        close_at = nxt_close.start()
        if open_at is not None and open_at < close_at:
            depth += 1
            i += open_at + len(nxt_open.group(0))
        else:
            depth -= 1
            i += close_at + len(nxt_close.group(0))
            if depth == 0:
                return raw[start:i]
    return raw[start:]


def _wrap_sair_preview_shell(html_doc: str) -> str:
    """يلفّ ورقة A4 النظيفة بصندوق المعاينة الأخضر للشاشة فقط — لا يدخل PDF/الأرشيف."""
    raw = str(html_doc or "")
    if not raw.strip():
        return raw
    sheet_html = _extract_print_area_html(raw)
    preview_body = (
        '<div class="kh-studio" style="background:#DDE5DF;border:1px solid #C5D1C8;'
        'border-radius:14px;padding:18px;box-sizing:border-box;">'
        + _kps.studio_bar_html()
        + _kps.wrap_preview_html(sheet_html, include_bar=False)
        + "</div>"
        + _kps.studio_js()
    )
    if re.search(r"<body\b", raw, flags=re.I):
        out = re.sub(
            r"(<body\b[^>]*>)(.*?)(</body\s*>)",
            lambda m: m.group(1) + preview_body + m.group(3),
            raw,
            count=1,
            flags=re.I | re.S,
        )
        if "</head>" in out.lower():
            out = re.sub(
                r"</head\s*>",
                "<style id=\"kh-sair-preview-studio\">" + _kps.studio_css() + "</style></head>",
                out,
                count=1,
                flags=re.I,
            )
        return out
    return (
        "<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\" />"
        f"<style id=\"kh-sair-preview-studio\">{_kps.studio_css()}</style></head>"
        f"<body>{preview_body}</body></html>"
    )


def _sair_doc_has_real_data(doc_pack: dict, a4_html: str = "") -> bool:
    """يمنع حفظ المسودات الفارغة قبل إدخال بيانات الحالة."""
    pack = doc_pack if isinstance(doc_pack, dict) else {}
    if str(a4_html or "").strip() and ("kh-fp-img" in a4_html or "field_photos" in a4_html):
        return True
    empty_places = ("محافظة العارضة", "العارضة", "طريق العارضة العام")
    keys = (
        "location",
        "party_name",
        "party_id",
        "plate_no",
        "wa_text",
        "notes",
        "details",
        "desc",
        "description",
        "vehicle_desc",
        "speed",
        "owner_name",
    )
    for key in keys:
        val = str(pack.get(key) or "").strip()
        if not val:
            continue
        if key in ("location",) and val in empty_places:
            continue
        return True
    extra = pack.get("values")
    if isinstance(extra, dict):
        for val in extra.values():
            text = str(val or "").strip()
            if text and text not in empty_places:
                return True
    wa = str(pack.get("wa_text") or "").strip()
    if len(wa) >= 12:
        return True
    return False


def _maybe_autosave_sair_doc(
    doc_pack: dict,
    a4_html: str,
    sig_blocks: list,
    seal_info: dict | None,
    form_id: str,
) -> None:
    ref_no = str(doc_pack.get("ref_no") or "").strip()
    if not ref_no or ref_no == "SAIR" or not str(a4_html or "").strip():
        st.session_state["_archive_save_banner"] = {
            "ok": False,
            "local_ok": False,
            "cloud_ok": False,
            "error": "تعذر الحفظ التلقائي: الرقم المرجعي أو معاينة A4 غير مكتملين.",
            "total_count": 0,
        }
        return
    if not _sair_doc_has_real_data(doc_pack, a4_html):
        st.session_state["_archive_save_banner"] = {
            "ok": False,
            "local_ok": False,
            "cloud_ok": False,
            "error": "تعذر الحفظ التلقائي: المحضر لا يحتوي بيانات كافية للأرشفة.",
            "total_count": 0,
        }
        return
    fp = hashlib.sha256(a4_html.encode("utf-8")).hexdigest()[:24]
    fp_key = f"_sff_saved_fp_{form_id}"
    if st.session_state.get(fp_key) == fp:
        return
    try:
        ok, _saved_no, _note = _archive_sair_to_official_vault(doc_pack, a4_html, sig_blocks, seal_info)
        if ok:
            st.session_state[fp_key] = fp
    except Exception as exc:
        st.error(f" تعذر الحفظ التلقائي في الأرشيف: {exc}")


def _pdf_html_fingerprint(a4_html: str) -> str:
    return hashlib.sha256(str(a4_html or "").encode("utf-8")).hexdigest()[:24]


def _clear_gated_pdf_bar_state(key_prefix: str) -> None:
    prefix = str(key_prefix or "").strip()
    if not prefix:
        return
    st.session_state.pop(f"_kh_pdf_bar_ready_{prefix}", None)
    st.session_state.pop(f"_kh_pdf_bar_fp_{prefix}", None)
    st.session_state.pop(f"_kh_pdf_bar_lock_fp_{prefix}", None)


def render_gated_pdf_action_bar(
    a4_html: str,
    *,
    file_name: str,
    key_prefix: str,
    locked: bool = False,
) -> None:
    """لا يُشغَّل Chromium إلا بعد زر تجهيز PDF أو اعتماد/قفل المحضر."""
    prefix = str(key_prefix or "pdf").strip() or "pdf"
    html = str(a4_html or "")
    fp = _pdf_html_fingerprint(html)
    ready_key = f"_kh_pdf_bar_ready_{prefix}"
    fp_key = f"_kh_pdf_bar_fp_{prefix}"
    lock_fp_key = f"_kh_pdf_bar_lock_fp_{prefix}"
    prev_fp = str(st.session_state.get(fp_key) or "")
    if prev_fp and prev_fp != fp:
        st.session_state[ready_key] = False
        st.session_state.pop(fp_key, None)
        st.session_state.pop(lock_fp_key, None)

    # التوليد والمعاينة يتمان فقط بعد زر صريح، حتى لا يُبنى PDF أثناء تعبئة الحقول.
    from khafar_pdf_slot import render_queued_pdf

    render_queued_pdf(
        html,
        file_name=file_name,
        key_prefix=prefix,
        prepare_now=bool(locked),
    )
    return


def _render_archive_and_print_tail(a4_html: str, sig_blocks: list, seal_info: dict | None) -> None:
    doc_pack = dict(st.session_state.get("_sff_last_ready_doc") or {})
    form_id = str(doc_pack.get("form_type") or "sair")
    _gaps = _sair_choice_gaps(form_id)
    if _gaps:
        st.warning("الطباعة والاعتماد يتوقفان حتى تحديد الخيار بدقة: " + "، ".join(_gaps))
        return
    ref_no = str(doc_pack.get("ref_no") or "SAIR")
    prefix = ref_no.split("-")[0] if "-" in ref_no else "SAIR"
    pending_key = f"_sff_pending_autosave_{form_id}"
    pending_save = bool(st.session_state.get(pending_key, False))
    is_locked = bool(st.session_state.get(f"_sff_locked_{form_id}", False))
    try:
        from khafar_pdf_slot import consume_pdf_prepare_save
        if consume_pdf_prepare_save(f"sff_{form_id}"):
            pending_save = True
    except Exception:
        pass

    render_gated_pdf_action_bar(
        a4_html,
        file_name=f"{ref_no}.pdf",
        key_prefix=f"sff_{form_id}",
        locked=is_locked,
    )
    st.markdown(
        '<div style="color:#065F46;font-size:14.5px;font-weight:700;margin:8px 2px 10px 2px;">'
        "✅ يُحفظ في الأرشيف الرسمي عند الضغط على زر الحفظ أو الاعتماد"
        "</div>",
        unsafe_allow_html=True,
    )
    if pending_save and str(a4_html or "").strip():
        try:
            _maybe_autosave_sair_doc(doc_pack, a4_html, sig_blocks, seal_info, form_id)
        except Exception as save_exc:
            try:
                st.session_state["_archive_save_banner"] = {
                    "ok": False,
                    "local_ok": False,
                    "cloud_ok": False,
                    "error": str(save_exc),
                    "total_count": 0,
                }
            except Exception:
                pass
        st.session_state.pop(pending_key, None)

    _act_c1, _act_c2 = st.columns(2)
    with _act_c1:
        if st.button("💾 حفظ / تحديث في الأرشيف الرسمي", use_container_width=True, type="primary", key=f"_sff_forcesave_{form_id}"):
            st.session_state.pop(f"_sff_saved_fp_{form_id}", None)
            try:
                _ok_s, _saved_no, _note = _archive_sair_to_official_vault(doc_pack, a4_html, sig_blocks, seal_info)
                if _ok_s:
                    st.session_state[f"_sff_saved_fp_{form_id}"] = hashlib.sha256(a4_html.encode("utf-8")).hexdigest()[:24]
                    st.success(f"✅ تم الحفظ في الأرشيف الرسمي برقم ({_saved_no}).")
            except Exception as _exc_s:
                st.error(f"تعذر الحفظ في الأرشيف: {_exc_s}")
    with _act_c2:
        if st.button("🆕 بدء محضر / رقم جديد", use_container_width=True, key=f"_sff_newdoc_{form_id}"):
            _reset_sair_draft(form_id, prefix)
            st.rerun()















# ==============================================================================
# HTML BUILDERS FOR ALL 7 SAIR REPORTS (WITH SIGNATURES & DIGITAL SEAL)
# ==============================================================================
def build_takmeel_a4_html(
    unit_name: str,
    recipient: str,
    intro_line: str,
    location: str,
    hijri_date: str,
    shift_lbl: str,
    ref_no: str,
    items_with_counts: list[tuple[str, str, int]],
    officer_name: str,
    officer_rank: str,
    director_name: str,
    director_rank: str,
    sig_blocks: list | None = None,
    seal_info: dict | None = None,
) -> str:
    total = sum(max(0, int(c)) for _n, _l, c in items_with_counts)
    n_items = len(items_with_counts)
    if n_items <= 13:
        td_py, td_fs, intro_lh, intro_m, close_m, box_mt, box_py = (
            "9.0px", "13.6px", "1.80", "8px 0 13px 0", "15px 0 11px 0", "9px", "10.5px"
        )
    elif n_items == 14:
        td_py, td_fs, intro_lh, intro_m, close_m, box_mt, box_py = (
            "8.0px", "13.4px", "1.74", "6px 0 11px 0", "12px 0 9px 0", "8px", "9.5px"
        )
    elif n_items == 15:
        td_py, td_fs, intro_lh, intro_m, close_m, box_mt, box_py = (
            "7.0px", "13.2px", "1.68", "5px 0 9px 0", "10px 0 8px 0", "6px", "8.5px"
        )
    else:
        td_py, td_fs, intro_lh, intro_m, close_m, box_mt, box_py = (
            "5.8px", "13.0px", "1.64", "4px 0 8px 0", "8px 0 6px 0", "5px", "7.5px"
        )

    rows_html = ""
    for idx_r, (ar_num, lbl, cnt) in enumerate(items_with_counts, start=1):
        c_int = max(0, int(cnt))
        disp_num = str(ar_num).strip() or str(idx_r)
        cnt_style = "font-weight:900;color:#064E3B!important;background:#ECFDF5!important;" if c_int > 0 else "color:#374151;"
        cell_pad = f"padding:{td_py} 8px;font-size:{td_fs};line-height:1.35;"
        rows_html += (
            "<tr>"
            f'<td style="width:7%;text-align:center;font-weight:800;{cell_pad}">{html.escape(disp_num)}</td>'
            f'<td style="width:76%;{cell_pad}">{html.escape(lbl)}</td>'
            f'<td style="width:17%;text-align:center;{cell_pad}{cnt_style}">{c_int}</td>'
            "</tr>"
        )
    rows_html += (
        '<tr class="total-row">'
        f'<td colspan="2" style="background:#064E3B!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;'
        f'font-weight:900;text-align:center;padding:{td_py} 8px;font-size:{td_fs};">'
        "مجموع المخالفات المضبوطة"
        "</td>"
        f'<td style="background:#FEF9C3!important;color:#064E3B!important;-webkit-text-fill-color:#064E3B!important;'
        f'font-weight:900;text-align:center;border:1.5px solid #064E3B;white-space:nowrap;padding:{td_py} 8px;font-size:{td_fs};">'
        f"{total} مخالفة</td>"
        "</tr>"
    )

    body = (
        f'<div class="intro-block" style="margin:{intro_m};line-height:{intro_lh};">'
        f'<div class="intro-rec">{html.escape(recipient)} &nbsp;&nbsp; حفظه الله</div>'
        "<div>السلام عليكم ورحمة الله وبركاته،،،</div>"
        f"<div>{html.escape(intro_line)}، بالموقع: (<b>{html.escape(location)}</b>) بتاريخ (<b>{html.escape(_clean_hijri_str(hijri_date))} هـ</b>)، وفق البيان الآتي:</div>"
        "</div>"
        '<table class="grid-tbl tkv-fill-tbl">'
        f'<thead><tr>'
        f'<th style="width:7%;text-align:center;padding:{td_py} 8px;font-size:{td_fs};">م</th>'
        f'<th style="padding:{td_py} 8px;font-size:{td_fs};">نوع المخالفة المرورية</th>'
        f'<th style="width:17%;text-align:center;padding:{td_py} 8px;font-size:{td_fs};">العدد المضبوط</th>'
        f"</tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
        f'<div class="closing-line" style="margin:{close_m};">'
        "آمل العلم والإحاطة، ولسعادتكم تحياتي وتقديري،،،"
        "</div>"
    )
    out_html = _build_a4_shell(
        doc_title="تكميل ضبط المخالفات الميداني",
        doc_subtitle=f"الفترة: {shift_lbl}",
        hijri_date=hijri_date,
        ref_no=ref_no,
        unit_name=unit_name,
        meta_line=f"الموقع: {location}",
        body_html=body,
        sig_blocks=[],
        seal_info=None,
    )
    # ضبط بصري خاص بالتكميل فقط دون تعديل _build_a4_shell.
    tkv_tune_css = (
        '<style id="tkv-full-a4-tune">'
        '#print-area .a4-top-zone{margin-bottom:6px!important;}'
        f'#print-area .intro-block{{margin:{intro_m}!important;line-height:{intro_lh}!important;font-size:14px!important;}}'
        f'#print-area .grid-tbl{{margin-bottom:8px!important;font-size:{td_fs}!important;}}'
        f'#print-area .grid-tbl th{{padding:{td_py} 10px!important;font-size:{td_fs}!important;line-height:19px!important;}}'
        f'#print-area .grid-tbl td{{padding:{td_py} 10px!important;font-size:{td_fs}!important;line-height:19px!important;}}'
        f'#print-area .closing-line{{margin:{close_m}!important;font-size:14px!important;}}'
        '</style>'
    )
    if "</head>" in out_html:
        out_html = out_html.replace("</head>", tkv_tune_css + "</head>", 1)
    else:
        out_html = tkv_tune_css + out_html

    clean_hj = html.escape(_clean_hijri_str(hijri_date))
    esc_unit = html.escape(unit_name.strip() or "قسم مرور محافظة العارضة")
    esc_ref = html.escape(ref_no.strip())
    cert_footer_html = (
        f'<div class="tkv-cert-box" style="border:1.6px solid #065F46;background:#F0FDF4;border-radius:7px;'
        f'padding:{box_py} 12px;margin-top:{box_mt};-webkit-print-color-adjust:exact;print-color-adjust:exact;">'
        '<table style="width:100%!important;border-collapse:collapse!important;table-layout:fixed!important;margin:0!important;">'
        '<colgroup><col style="width:74%"><col style="width:26%"></colgroup>'
        '<tr>'
        '<td style="border:none!important;padding:0 0 0 10px!important;vertical-align:middle!important;text-align:right!important;background:transparent!important;">'
        f'<div style="font-size:12.6px;font-weight:900;color:#064E3B!important;line-height:1.45;">تم فحص وتدقيق هذا التكميل إلكترونياً وهو موثق ومعتمد رسمياً من {esc_unit} — وحدة السير</div>'
        f'<div style="font-size:10.8px;font-weight:700;color:#374151!important;margin-top:3px;line-height:1.35;">وثيقة ميدانية رسمية مفحوصة ومعتمدة من إدارة مرور منطقة جازان ({esc_unit}) • الرقم المرجعي: <span dir="ltr" style="unicode-bidi:isolate;">{esc_ref}</span> • التاريخ: {clean_hj} هـ</div>'
        '</td>'
        '<td style="border:none!important;padding:0!important;vertical-align:middle!important;text-align:left!important;background:transparent!important;">'
        '<div style="display:inline-block;background:#064E3B!important;color:#FACC15!important;-webkit-text-fill-color:#FACC15!important;'
        'border:1.5px solid #D4AF37!important;border-radius:8px;padding:6px 12px;text-align:center;font-size:12px;font-weight:900;'
        'line-height:1.35;-webkit-print-color-adjust:exact;print-color-adjust:exact;">'
        'موثق ومعتمد رسمياً'
        f'<span style="display:block;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;font-size:10.2px;font-weight:800;margin-top:2px;">{esc_unit}</span>'
        '</div>'
        '</td>'
        '</tr>'
        '</table>'
        '</div>'
    )
    out_html = re.sub(
        r'<table class="sig-tbl">\s*<tr>\s*</tr>\s*</table>',
        lambda _: cert_footer_html,
        out_html,
        count=1,
    )
    return out_html






_SAIR_FORBIDDEN_SIG_MARKERS = (
    "توقيع القائد",
    "توقيع المخالف",
    "توقيع الطرف",
    "توقيع السائق",
    "توقيع الحائز",
    "القائد / الحائز",
)


def _sair_officer_only_sig_blocks(sig_blocks: list | None, fallback: tuple) -> list:
    """محاضر وحدة السير: توقيع رجل المرور فقط، بلا خانة للقائد أو المخالف أو الطرف."""
    cleaned: list = []
    for blk in list(sig_blocks or []):
        role = str(blk[0] if blk else "")
        if any(marker in role for marker in _SAIR_FORBIDDEN_SIG_MARKERS):
            continue
        cleaned.append(blk)
    if not cleaned:
        cleaned = [fallback]
    return cleaned


def _finalize_sair_a4_html(doc_html: str, *, fit_one_page: bool = False) -> str:
    """يضبط مطبوع السير بعد القالب المقفول: عنوان توقيع واحد، واحتواء صفحة A4."""
    doc_html = re.sub(
        r'(<div class="kh-approval-head">رجل المرور محرر المحضر / راصد الحالة</div>)\s*'
        r'<div class="sig-role-txt">.*?</div>',
        r"\1",
        doc_html,
        count=1,
        flags=re.S,
    )
    if not fit_one_page:
        return doc_html
    tune = (
        '<style id="kh-sz-a4-fit">'
        "#print-area.kh-sz-a4-fit{max-height:none!important;height:auto!important;min-height:0!important;"
        "padding:6mm 8mm!important;}"
        "#print-area.kh-sz-a4-fit .a4-body-zone{gap:5px!important;}"
        "#print-area.kh-sz-a4-fit .sec-title{font-size:12px!important;padding:3px 8px!important;margin:0 0 3px 0!important;}"
        "#print-area.kh-sz-a4-fit .grid-tbl td{padding:3px 6px!important;font-size:11.3px!important;line-height:1.28!important;}"
        "#print-area.kh-sz-a4-fit .note-box{flex:0 0 auto!important;padding:5px 8px!important;font-size:11px!important;"
        "line-height:1.38!important;margin-bottom:3px!important;}"
        "#print-area.kh-sz-a4-fit .kh-nat-phone{white-space:normal!important;overflow-wrap:anywhere!important;}"
        "#print-area.kh-sz-a4-fit .a4-footer-zone{margin-top:5px!important;padding-top:5px!important;}"
        "#print-area.kh-sz-a4-fit .kh-approval-cell{min-height:68px!important;padding:6px 10px!important;}"
        "#print-area.kh-sz-a4-fit .sig-person-txt{font-size:12.2px!important;}"
        "#print-area.kh-sz-a4-fit .seal-bar{margin-top:4px!important;padding:3px 8px!important;font-size:10px!important;}"
        "#print-area.kh-sz-a4-fit .kh-fp-sz-32{margin:3px 0 2px 0!important;page-break-inside:avoid!important;break-inside:avoid!important;}"
        "#print-area.kh-sz-a4-fit .kh-fp-sz-32 .kh-fp-title{font-size:11.5px!important;margin:0 0 2px 0!important;}"
        "#print-area.kh-sz-a4-fit .kh-fp-sz-grid{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr))!important;"
        "gap:3px 5px!important;width:100%!important;box-sizing:border-box!important;}"
        "#print-area.kh-sz-a4-fit .kh-fp-sz-32 .kh-fp-img{display:block!important;width:100%!important;height:16.5mm!important;"
        "max-height:16.5mm!important;object-fit:contain!important;margin:0!important;padding:1px!important;"
        "background:#F8FAFC!important;border:1px solid #9CA3AF!important;box-sizing:border-box!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .note-box{padding:3px 6px!important;font-size:10px!important;"
        "line-height:1.24!important;margin-bottom:2px!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .sec-title{margin:0 0 2px 0!important;font-size:11.2px!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .grid-tbl td{padding:2px 4px!important;font-size:10.7px!important;line-height:1.22!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .a4-body-zone{gap:3px!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .a4-footer-zone{margin-top:2px!important;padding-top:2px!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32) .kh-approval-cell{min-height:52px!important;padding:3px 8px!important;}"
        "#print-area.kh-sz-a4-fit:has(.kh-fp-sz-32){padding:5mm 7mm!important;}"
        "@media print{#print-area.kh-sz-a4-fit{page-break-after:avoid!important;break-after:avoid!important;}"
        "#print-area.kh-sz-a4-fit .kh-fp-sz-32 .kh-fp-img{width:100%!important;height:14.2mm!important;"
        "max-height:14.2mm!important;object-fit:contain!important;margin:0!important;}}"
        "</style>"
    )
    if "</head>" in doc_html:
        doc_html = doc_html.replace("</head>", tune + "</head>", 1)
    doc_html = doc_html.replace(
        'class="a4-outer-sheet kh-sair-a4-sheet',
        'class="a4-outer-sheet kh-sair-a4-sheet kh-sz-a4-fit',
        1,
    )
    return doc_html


def _seizure_nat_phone_text(d: dict) -> str:
    status = str(d.get("driver_status") or "")
    nat = str(d.get("nationality") or "").strip()
    phone = str(d.get("phone") or "").strip()
    if driver_is_absent(status):
        if any(tok in status for tok in ("هروب", "هارب", "مجهول")):
            return "غير معروف - هروب من الموقع"
        return "غير متوفر - ضبط المركبة دون قائد"
    if nat and phone and nat == phone:
        return nat
    if nat and phone:
        return f"{nat} / {phone}"
    return nat or phone or ""


def _seizure_details_text(d: dict) -> str:
    auto = build_sair_seizure_narrative(
        location=str(d.get("location") or ""),
        cat=str(d.get("cat") or ""),
        veh_desc=str(d.get("veh_desc") or ""),
        plate_status=str(d.get("plate_status") or ""),
        plate_no=str(d.get("plate_no") or ""),
        license_status=str(d.get("license_status") or ""),
        driver_status=str(d.get("driver_status") or ""),
        driver_name=str(d.get("driver_name") or ""),
        reasons=d.get("reasons"),
        tow_info=str(d.get("tow_info") or "سطحة الحجز المعتمدة"),
        yard=str(d.get("yard") or ""),
    )
    manual = str(d.get("details") or "").strip()
    if not manual or manual == auto:
        return auto
    if auto in manual:
        return manual
    return f"{auto} {manual}"


def build_wrong_violation_a4_html(d: dict, sig_blocks: list | None = None, seal_info: dict | None = None) -> str:
    body = (
        '<div class="sec-title">أولاً: بيانات المخالفة المرصودة وتصنيف الخطأ</div>'
        '<table class="grid-tbl">'
        "<tr>"
        f'<td class="lbl-cell">رقم المخالفة</td><td>{html.escape(d["v_no"] or "")}</td>'
        f'<td class="lbl-cell">تاريخ ووقت الرصد</td><td>{html.escape(d["v_date"])}  {html.escape(d["v_time"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">موقع الرصد</td><td>{html.escape(d["location"] or "")}</td>'
        f'<td class="lbl-cell">وسيلة الرصد</td><td>{html.escape(d["tool"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">نوع الخطأ</td><td>{html.escape(d["err_type"])}</td>'
        f'<td class="lbl-cell">الإجراء المطلوب</td><td><b>{html.escape(d["req_action"])}</b></td>'
        "</tr></table>"
        '<div class="sec-title">ثانياً: جدول مطابقة البيانات (المسجل بالخطأ مقابل الصحيح الفعلي)</div>'
        '<table class="grid-tbl">'
        "<thead><tr>"
        '<th style="width:24%;">البيان</th>'
        '<th style="width:38%;background:#991B1B;">البيان المسجل بالخطأ</th>'
        '<th style="width:38%;background:#065F46;">البيان الصحيح الفعلي</th>'
        "</tr></thead><tbody>"
        f'<tr><td class="lbl-cell">رقم وفئة اللوحة</td><td>{html.escape(d["w_plate"] or "")}</td><td><b>{html.escape(d["c_plate"] or "")}</b></td></tr>'
        f'<tr><td class="lbl-cell">نوع المركبة ولونها</td><td>{html.escape(d["w_veh"] or "")}</td><td><b>{html.escape(d["c_veh"] or "")}</b></td></tr>'
        f'<tr><td class="lbl-cell">اسم المخالف / الهوية</td><td>{html.escape(d["w_person"] or "")}</td><td><b>{html.escape(d["c_person"] or "")}</b></td></tr>'
        f'<tr><td class="lbl-cell">وصف / رمز المخالفة</td><td>{html.escape(d["w_desc"] or "")}</td><td><b>{html.escape(d["c_desc"] or "")}</b></td></tr>'
        "</tbody></table>"
        '<div class="sec-title">ثالثاً: إفادة وإقرار رجل المرور راصد المخالفة</div>'
        f'<div class="note-box">{html.escape(d["statement"])}</div>'
    )
    officer_fallback = (
        "رجل المرور راصد المخالفة",
        f'{d["off_rank"]} / {d["off_name"]}'.strip(" /"),
        f'الرقم العسكري: {d["off_id"]}' if d["off_id"] else "",
    )
    if sig_blocks is None:
        sig_blocks = [officer_fallback]
    sig_blocks = _sair_officer_only_sig_blocks(sig_blocks, officer_fallback)

    return _finalize_sair_a4_html(
        _build_a4_shell(
            doc_title="محضر مخالفة مرورية مسجلة بالخطأ",
            doc_subtitle="طلب معالجة / إلغاء مخالفة ميدانية",
            hijri_date=d["hijri_date"],
            ref_no=d["ref_no"],
            unit_name=d["unit_name"],
            meta_line=f'رقم المخالفة: {d["v_no"] or ""}',
            body_html=body,
            sig_blocks=sig_blocks,
            seal_info=seal_info,
            adaptive_layout=True,
        )
    )


def build_seizure_a4_html(d: dict, sig_blocks: list | None = None, seal_info: dict | None = None) -> str:
    reasons_txt = format_official_choices(d.get("reasons")) or "مخالفة أنظمة وتعليمات المرور الموجبة للحجز"
    details_txt = _seizure_details_text(d)
    legal_txt = build_sair_legal_basis(d.get("reasons"))
    legal_html = (
        f'<div class="note-box">{html.escape(legal_txt)}</div>'
        if legal_txt
        else ""
    )
    body = (
        '<div class="sec-title">أولاً: بيانات واقعة القبض والمركبة / الدراجة المضبوطة</div>'
        '<table class="grid-tbl">'
        "<tr>"
        f'<td class="lbl-cell">تصنيف المضبوط</td><td><b>{html.escape(d["cat"])}</b></td>'
        f'<td class="lbl-cell">وقت وموقع الضبط</td><td>{html.escape(d["time"])}  {html.escape(d["location"] or "")}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">النوع والطراز واللون</td><td>{html.escape(d["veh_desc"] or "")}</td>'
        f'<td class="lbl-cell">حالة اللوحة</td><td>{html.escape(d["plate_status"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">رقم اللوحة</td><td>{html.escape(d["plate_no"] or ("بدون لوحات" if plates_are_absent(d.get("plate_status")) else "غير مدخل"))}</td>'
        f'<td class="lbl-cell">رقم الهيكل (الشاصي)</td><td style="font-family:monospace;font-size:12.5px;font-weight:800;">{html.escape(d["chassis"] or "غير مدخل")}</td>'
        "</tr></table>"
        '<div class="sec-title">ثانياً: بيانات القائد / الحائز وقت القبض</div>'
        '<table class="grid-tbl">'
        "<tr>"
        f'<td class="lbl-cell">حالة القائد</td><td><b>{html.escape(d["driver_status"])}</b></td>'
        f'<td class="lbl-cell">الاسم الرباعي</td><td>{html.escape(d["driver_name"] or "")}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">رقم الهوية / الإقامة</td><td>{html.escape(d["driver_id"] or "")}</td>'
        f'<td class="lbl-cell">الجنسية ورقم الجوال</td><td class="kh-nat-phone">{html.escape(_seizure_nat_phone_text(d))}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">حالة رخصة القيادة</td><td colspan="3"><b>{html.escape(d.get("license_status") or "")}</b></td>'
        "</tr></table>"
        '<div class="sec-title">ثالثاً: أسباب القبض والحجز النظامي</div>'
        f'<div class="note-box">المخالفات المرصودة: {html.escape(reasons_txt)}\nتفاصيل المحضر: {html.escape(details_txt)}</div>'
        f"{legal_html}"
        '<div class="sec-title">رابعاً: الحالة الظاهرية وإجراءات السحب والإيداع</div>'
        '<table class="grid-tbl">'
        "<tr>"
        f'<td class="lbl-cell">الحالة الظاهرية والمقتنيات</td><td colspan="3">{html.escape(d["condition"] or "بحالتها الراهنة وقت الضبط ولا توجد مقتنيات ثمينة")}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">واسطة السحب (السطحة)</td><td>{html.escape(d["tow_info"] or "سطحة الحجز المعتمدة")}</td>'
        f'<td class="lbl-cell">جهة الإيداع والتسليم</td><td><b>{html.escape(d["yard"])}</b></td>'
        "</tr></table>"
    )
    officer_fallback = (
        "رجل المرور القابض / المحرر",
        f'{d["off_rank"]} / {d["off_name"]}'.strip(" /"),
        f'الرقم العسكري: {d["off_id"]}' if d["off_id"] else "",
    )
    if sig_blocks is None:
        sig_blocks = [officer_fallback]
    sig_blocks = _sair_officer_only_sig_blocks(sig_blocks, officer_fallback)

    return _finalize_sair_a4_html(
        _build_a4_shell(
            doc_title=f'محضر قبض وحجز ({d["cat"]})',
            doc_subtitle="ضبط ميداني  وحدة السير",
            hijri_date=d["hijri_date"],
            ref_no=d["ref_no"],
            unit_name=d["unit_name"],
            meta_line=f'وقت الضبط: {d["time"]}',
            body_html=body,
            sig_blocks=sig_blocks,
            seal_info=seal_info,
            adaptive_layout=True,
        ),
        fit_one_page=True,
    )


def build_generic_sair_report_a4_html(
    doc_title: str,
    doc_subtitle: str,
    unit_name: str,
    hijri_date: str,
    ref_no: str,
    meta_line: str,
    info_rows: list[tuple[str, str, str, str]],
    narrative_title: str,
    narrative_body: str,
    action_title: str,
    action_body: str,
    sigs: list,
    seal_info: dict | None = None,
) -> str:
    officer_fallback = ("رجل المرور محرر المحضر / راصد الحالة", "", "")
    sigs = _sair_officer_only_sig_blocks(sigs, officer_fallback)
    tbl_rows = ""
    for l1, v1, l2, v2 in info_rows:
        tbl_rows += (
            "<tr>"
            f'<td class="lbl-cell">{html.escape(l1)}</td><td>{html.escape(v1 or "")}</td>'
            f'<td class="lbl-cell">{html.escape(l2)}</td><td>{html.escape(v2 or "")}</td>'
            "</tr>"
        )
    body = (
        '<div class="sec-title">أولاً: البيانات الأساسية للواقعة / المهمة الميدانية</div>'
        f'<table class="grid-tbl">{tbl_rows}</table>'
        f'<div class="sec-title">ثانياً: {html.escape(narrative_title)}</div>'
        f'<div class="note-box">{html.escape(narrative_body)}</div>'
        f'<div class="sec-title">ثالثاً: {html.escape(action_title)}</div>'
        f'<div class="note-box">{html.escape(action_body)}</div>'
    )
    return _finalize_sair_a4_html(
        _build_a4_shell(
            doc_title=doc_title,
            doc_subtitle=doc_subtitle,
            hijri_date=hijri_date,
            ref_no=ref_no,
            unit_name=unit_name,
            meta_line=meta_line,
            body_html=body,
            sig_blocks=sigs,
            seal_info=seal_info,
            adaptive_layout=True,
        )
    )


# ==============================================================================
# STREAMLIT UI RENDERERS FOR ALL SAIR FORMS + SIGNATURES
# ==============================================================================
def _hijri_date_input(col, label: str, def_hijri: str, key: str, disabled: bool = False) -> str:
    if key not in st.session_state:
        st.session_state[key] = def_hijri
    return col.text_input(label, key=key, disabled=disabled)


def _remember_officer(name: str, rank: str) -> None:
    if name.strip():
        st.session_state["_sff_remembered_off_name"] = name.strip()
    if rank.strip():
        st.session_state["_sff_remembered_off_rank"] = rank.strip()


def _stable_time_default(key_tag: str) -> str:
    tk = f"_sff_deftm_{key_tag}"
    if tk not in st.session_state:
        st.session_state[tk] = _ksa_now().strftime("%H:%M")
    return str(st.session_state[tk])


def _auto_sync_textarea(label: str, auto_text: str, key: str, height: int = 80, disabled: bool = False) -> str:
    prev_k = f"{key}__auto_prev"
    if key not in st.session_state or st.session_state.get(prev_k) != auto_text:
        st.session_state[key] = auto_text
        st.session_state[prev_k] = auto_text
    return st.text_area(label, height=height, key=key, disabled=disabled)




def _render_violations_takmeel_ui(def_off_name: str, def_off_rank: str, def_hijri: str) -> None:
    is_locked = bool(st.session_state.get("_sff_locked_takmeel_v", False))
    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;">تكميل ضبط المخالفات الميداني (نسخ واتساب + توثيق وطباعة رسمية A4)</div>'
        '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">أدخل أعداد المخالفات المضبوطة ليصدر التكميل مفحوصاً وموثقاً رسمياً من قسم مرور محافظة العارضة — وحدة السير.</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    unit_hdr = c1.text_input("الجهة في ترويسة التكميل", value="قسم مرور محافظة العارضة", key="_sff_vt_unit", disabled=is_locked)
    location = c2.text_input("الموقع", value="محافظة العارضة", key="_sff_vt_loc", disabled=is_locked)
    hijri_dt = _hijri_date_input(c3, "التاريخ الهجري", def_hijri, "_sff_vt_date", disabled=is_locked)

    c4, c5, c6 = st.columns([1.3, 1.4, 0.8])
    recipient = c4.text_input("الموجّه إليه", value="سعادة مدير إدارة مرور منطقة جازان", key="_sff_vt_rec", disabled=is_locked)
    preset_k = c5.selectbox("نوع الضبط / الحملة", list(CAMPAIGN_PRESETS.keys()), index=0, key="_sff_vt_preset", disabled=is_locked)
    shift_lbl = c6.selectbox("الفترة (للطباعة)", ["اليوم الكامل", "الفترة الصباحية", "الفترة المسائية", "الفترة الليلية"], key="_sff_vt_shift", disabled=is_locked)

    intro_line = CAMPAIGN_PRESETS[preset_k] or st.text_input(
        "نص سطر الإفادة",
        value="أفيد سعادتكم بأن دورياتنا بالميدان ضبطت مخالفات الشاحنات",
        key="_sff_vt_custom_intro",
        disabled=is_locked,
    )

    _, top_b2 = st.columns([3, 1])
    with top_b2:
        if not is_locked and st.button(" تصفير الأعداد", use_container_width=True, key="_sff_vt_reset"):
            for idx in range(len(VIOLATION_TAKMEEL_ITEMS)):
                st.session_state[f"_sff_vt_n_{idx}"] = 0
            for ex_i in range(3):
                st.session_state[f"_sff_vt_excnt_{ex_i}"] = 0
            st.rerun()

    cols = st.columns(2)
    collected: list[tuple[str, str, int]] = []
    for idx, (ar_num, v_label) in enumerate(VIOLATION_TAKMEEL_ITEMS):
        with cols[idx % 2]:
            cnt_val = st.number_input(
                f"{ar_num}- {v_label}",
                min_value=0, max_value=9999,
                value=int(st.session_state.get(f"_sff_vt_n_{idx}", 0)),
                step=1, key=f"_sff_vt_n_{idx}", disabled=is_locked,
            )
            collected.append((ar_num, v_label, int(cnt_val)))

    with st.expander(" إضافة بند مخالفة إضافي للتكميل (اختياري  للبند  وما بعده)", expanded=False):
        for ex_i in range(3):
            ec1, ec2 = st.columns([3, 1])
            ex_num = _to_arabic_indic(14 + ex_i)
            ex_lbl = ec1.text_input(f"مسمى البند الإضافي ({ex_num})", value="", key=f"_sff_vt_exlbl_{ex_i}", disabled=is_locked)
            ex_cnt = ec2.number_input(f"العدد ({ex_num})", min_value=0, max_value=9999, value=0, step=1, key=f"_sff_vt_excnt_{ex_i}", disabled=is_locked)
            if ex_lbl.strip():
                collected.append((ex_num, ex_lbl.strip(), int(ex_cnt)))

    off_rank = ""
    off_name = ""

    wa_text, total_v = build_violations_whatsapp_text(
        unit_header=unit_hdr, recipient=recipient, intro_line=intro_line,
        location=location, hijri_date=hijri_dt, items_with_counts=collected,
    )

    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:10px 16px;margin:10px 0;display:flex;justify-content:space-between;align-items:center;color:#334155;">'
        '<span style="font-size:15px;font-weight:800;color:#064E3B;"> إجمالي المخالفات المضبوطة في التكميل:</span>'
        f'<span style="font-size:20px;font-weight:900;color:#064E3B;">({total_v}) مخالفة</span>'
        "</div>",
        unsafe_allow_html=True,
    )

    _render_whatsapp_bar(wa_text, "takmeel_v")
    st.code(wa_text, language=None)

    ref_no = _get_stable_ref_no("takmeel_v", "TK-S")
    sig_blocks = []
    seal_info = None

    st.session_state["_sff_last_ready_doc"] = {
        "form_type": "takmeel_v", "title": f"تكميل مخالفات السير ({total_v})",
        "ref_no": ref_no, "hijri_date": hijri_dt, "location": location,
        "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa_text,
    }

    a4_html = build_takmeel_a4_html(
        unit_name=unit_hdr, recipient=recipient, intro_line=intro_line,
        location=location, hijri_date=hijri_dt, shift_lbl=shift_lbl, ref_no=ref_no,
        items_with_counts=collected, officer_name=off_name, officer_rank=off_rank,
        director_name="", director_rank="", sig_blocks=sig_blocks, seal_info=seal_info,
    )
    _render_archive_and_print_tail(a4_html, sig_blocks, seal_info)




def _render_wrong_violation_ui(def_off_name: str, def_off_rank: str, def_off_id: str, def_hijri: str) -> None:
    is_locked = bool(st.session_state.get("_sff_locked_wrong_v", False))
    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> محضر مخالفة مرورية مسجلة بالخطأ</div>'
        '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث نص الإفادة تلقائياً فور اختيار نوع الخطأ أو الإجراء المطلوب.</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    v_no = _norm_digits(c1.text_input("رقم المخالفة", value="", placeholder="مثال: 1002938475", key="_sff_wv_no", disabled=is_locked))
    v_date = _hijri_date_input(c2, "تاريخ الرصد (هجري)", def_hijri, "_sff_wv_dt", disabled=is_locked)
    v_time = c3.text_input("وقت الرصد", value=_stable_time_default("wv"), key="_sff_wv_tm", disabled=is_locked)
    location = c4.text_input("موقع الرصد", value="محافظة العارضة", key="_sff_wv_loc", disabled=is_locked)

    c5, c6, c7 = st.columns(3)
    tool = _exclusive_select(c5, "أداة الرصد", ["تطبيق باشر الميداني", "سجل المخالفات الورقي", "رصد ميداني مباشر"], "_sff_wv_tool", disabled=is_locked)
    err_type = _exclusive_select(
        c6,
        "سبب وتصنيف الخطأ",
        [
            "خطأ في رقم اللوحة",
            "خطأ في أحرف اللوحة",
            "خطأ في اختيار فئة اللوحة",
            "خطأ في اختيار مسمى المخالفة",
            "خطأ في اختيار رمز المخالفة",
            "خطأ في رقم الهوية",
            "خطأ في رقم السجل المدني",
            "تكرار رصد نفس المخالفة بالخطأ",
            "أخرى",
        ],
        "_sff_wv_etype",
        disabled=is_locked,
    )
    req_action = _exclusive_select(
        c7,
        "الإجراء النظامي المطلوب",
        [
            "إلغاء المخالفة المسجلة بالخطأ",
            "إلغاء المخالفة الخاطئة بعد قيدها على اللوحة الصحيحة",
            "تعديل بيانات المخالفة في النظام",
        ],
        "_sff_wv_act",
        disabled=is_locked,
    )

    col_w, col_c = st.columns(2)
    with col_w:
        st.markdown("** البيانات المسجلة بالخطأ في النظام**")
        w_plate = st.text_input("رقم وفئة اللوحة (المسجل بالخطأ)", key="_sff_wv_wp", disabled=is_locked)
        w_veh = st.text_input("نوع المركبة ولونها (المسجل بالخطأ)", key="_sff_wv_wv", disabled=is_locked)
        w_person = st.text_input("اسم المخالف / رقم الهوية (المسجل بالخطأ)", key="_sff_wv_wper", disabled=is_locked)
        w_desc = st.text_input("مسمى المخالفة (المسجل بالخطأ)", key="_sff_wv_wd", disabled=is_locked)
    with col_c:
        st.markdown("** البيانات الصحيحة الفعلية**")
        c_plate = st.text_input("رقم وفئة اللوحة (الصحيح)", key="_sff_wv_cp", disabled=is_locked)
        c_veh = st.text_input("نوع المركبة ولونها (الصحيح)", key="_sff_wv_cv", disabled=is_locked)
        c_person = st.text_input("اسم المخالف / رقم الهوية (الصحيح)", key="_sff_wv_cper", disabled=is_locked)
        c_desc = st.text_input("مسمى المخالفة (الصحيح)", key="_sff_wv_cd", disabled=is_locked)

    auto_stmt = (
        f"أفيدكم بأنه أثناء عملي الميداني في ({location}) بتاريخ ({v_date} هـ) الساعة ({v_time})، "
        f"وعند رصد مخالفة عبر ({tool})، وقع خطأ مادي غير مقصود تمثل في ({err_type}) "
        f"للمخالفة رقم ({v_no or '........'})؛ وعليه جرى تحرير هذا المحضر لإثبات الحالة والرفع بطلب ({req_action}) وفق الأنظمة والتعليمات."
    )
    statement = _auto_sync_textarea("إفادة وإقرار رجل المرور راصد المخالفة", auto_stmt, "_sff_wv_stmt", height=90, disabled=is_locked)

    o1, o2, o3 = st.columns(3)
    off_rank = _rank_selectbox(o1, "رتبة راصد الحالة / المخالفة", def_off_rank, "_sff_wv_or", disabled=is_locked)
    off_name = o2.text_input("اسم راصد الحالة / المخالفة", value=def_off_name, key="_sff_wv_on", disabled=is_locked)
    off_id = o3.text_input("الرقم العسكري", value=def_off_id, key="_sff_wv_oid", disabled=is_locked)
    _remember_officer(off_name, off_rank)

    ref_no = _get_stable_ref_no("wrong_v", "ERR")
    wa_summary = (
        "قسم مرور محافظة العارضة  وحدة السير\n"
        "*(محضر مخالفة مرورية مسجلة بالخطأ)*\n"
        f" رقم المخالفة: {v_no or ''}\n"
        f" التاريخ والوقت: {v_date} هـ ({v_time})\n"
        f" نوع الخطأ: {err_type}\n"
        f" المسجل بالخطأ: {w_plate or w_desc or ''}\n"
        f" الصحيح الفعلي: {c_plate or c_desc or ''}\n"
        f" الإجراء المطلوب: {req_action}\n"
        f" راصد الحالة: {off_rank} / {off_name}"
    )
    _render_whatsapp_bar(wa_summary, "wrong_v")

    sig_blocks, seal_info = render_accidents_style_signatures_section(
        "wrong_v",
        ref_no,
        [{
            "role_title": "رجل المرور راصد الحالة",
            "person_line": f"{off_rank} / {off_name}".strip(" /"),
            "extra_line": f"الرقم العسكري: {off_id}" if off_id else "",
            "save_tag": "sair_officer",
        }],
    )

    payload = {
        "unit_name": "قسم مرور محافظة العارضة",
        "hijri_date": v_date, "ref_no": ref_no,
        "v_no": v_no, "v_date": v_date, "v_time": v_time, "location": location,
        "tool": tool, "err_type": err_type, "req_action": req_action,
        "w_plate": w_plate, "c_plate": c_plate, "w_veh": w_veh, "c_veh": c_veh,
        "w_person": w_person, "c_person": c_person, "w_desc": w_desc, "c_desc": c_desc,
        "statement": statement, "off_rank": off_rank, "off_name": off_name, "off_id": off_id,
        "dir_rank": "", "dir_name": "",
    }
    a4_html = build_wrong_violation_a4_html(payload, sig_blocks=sig_blocks, seal_info=seal_info)
    st.session_state["_sff_last_ready_doc"] = {
        "form_type": "wrong_v", "title": f"محضر مخالفة بالخطأ ({v_no or 'بدون رقم'})",
        "ref_no": ref_no, "hijri_date": v_date, "location": location,
        "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa_summary,
    }
    _render_archive_and_print_tail(a4_html, sig_blocks, seal_info)




def _render_seizure_ui(def_off_name: str, def_off_rank: str, def_off_id: str, def_hijri: str) -> None:
    is_locked = bool(st.session_state.get("_sff_locked_seizure", False))
    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> محضر قبض وحجز مركبة ودراجة آلية مخالفة</div>'
        '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث نص المحضر تلقائياً عند تغيير تصنيف المضبوط أو أسباب القبض أو جهة الإيداع.</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    cat = _exclusive_select(c1, "تصنيف المضبوط", ["دراجة آلية", "مركبة خصوصي", "مركبة نقل خاص", "شاحنة", "مركبة أجرة", "معدة ثقيلة"], "_sff_sz_cat", disabled=is_locked)
    hijri_dt = _hijri_date_input(c2, "التاريخ الهجري", def_hijri, "_sff_sz_dt", disabled=is_locked)
    c3, c4 = st.columns(2)
    tm = c3.text_input("وقت القبض", value=_stable_time_default("sz"), key="_sff_sz_tm", disabled=is_locked)
    location = c4.text_input("موقع الضبط / الطريق", value="طريق العارضة العام", key="_sff_sz_loc", disabled=is_locked)

    v1, v2 = st.columns(2)
    veh_desc = v1.text_input("النوع والطراز واللون", placeholder="مثال: دراجة سوزوكي أسود / كامري أبيض", key="_sff_sz_vdesc", disabled=is_locked)
    if "_sff_sz_pst" in st.session_state:
        _mapped_plate = migrate_select_value(st.session_state.get("_sff_sz_pst"), TRAFFIC_PLATE_STATUS)
        _plate_now = _mapped_plate if _mapped_plate in TRAFFIC_PLATE_STATUS else (
            st.session_state.get("_sff_sz_pst") if st.session_state.get("_sff_sz_pst") in TRAFFIC_PLATE_STATUS else SELECT_PLACEHOLDER
        )
        if st.session_state.get("_sff_sz_pst") != _plate_now:
            st.session_state["_sff_sz_pst"] = _plate_now
    elif "_sff_sz_pst" not in st.session_state:
        st.session_state["_sff_sz_pst"] = SELECT_PLACEHOLDER
    plate_status = v2.selectbox("حالة اللوحة", TRAFFIC_PLATE_STATUS, key="_sff_sz_pst", disabled=is_locked)
    no_plates = plates_are_absent(plate_status)
    if no_plates and not is_locked:
        st.session_state["_sff_sz_plt"] = NO_PLATE_VALUE
    elif (not no_plates) and str(st.session_state.get("_sff_sz_plt") or "").strip() == NO_PLATE_VALUE and not is_locked:
        st.session_state["_sff_sz_plt"] = ""
    v3, v4 = st.columns(2)
    plate_no = v3.text_input(
        "رقم وفئة اللوحة (إن وجدت)",
        placeholder="أ ب ج 1234 - خصوصي",
        key="_sff_sz_plt",
        disabled=is_locked or no_plates,
    )
    chassis = _norm_digits(v4.text_input("رقم الهيكل (الشاصي VIN)", placeholder="مهم للدراجات والمركبات بدون لوحة", key="_sff_sz_vin", disabled=is_locked)).upper()
    if no_plates:
        st.caption("لا يُلزم رقم اللوحة عند اختيار بدون لوحات، ويُعتمد رقم الهيكل أو أوصاف المركبة.")
        plate_no = NO_PLATE_VALUE

    d1, d2 = st.columns(2)
    _driver_opts = [item for item in SAIR_DRIVER_STATUS if item != SELECT_PLACEHOLDER]
    _driver_legacy = {
        "هروب القائد وضبط المركبة/الدراجة": "هروب القائد من موقع الضبط",
        "وقوف مخالف بدون قائد": "ضبط المركبة دون قائد",
        "هروب القائد قبل الضبط": "هروب القائد قبل الضبط",
    }
    if st.session_state.get("_sff_sz_dst") in _driver_legacy:
        st.session_state["_sff_sz_dst"] = _driver_legacy[st.session_state.get("_sff_sz_dst")]
    driver_status = _exclusive_select(d1, "حالة القائد وقت الضبط", _driver_opts, "_sff_sz_dst", disabled=is_locked)
    driver_absent = driver_is_absent(driver_status)
    absent_fill = absent_driver_fill(driver_status) if driver_absent else ""
    if driver_absent:
        d2.info(f"حقول القائد غير منطبقة: {absent_fill}")
        driver_name = absent_fill
        driver_id = absent_fill
        nat_phone = absent_fill
        license_status = absent_fill
        st.caption("أُعفيت بيانات القائد ورخصة القيادة من الإلزام لأن القائد غير متواجد وقت الضبط.")
    else:
        driver_name = d2.text_input("اسم القائد / الحائز", key="_sff_sz_dname", disabled=is_locked)
        d3, d4 = st.columns(2)
        driver_id = _norm_digits(d3.text_input("رقم الهوية / الإقامة", key="_sff_sz_did", disabled=is_locked))
        nat_phone = d4.text_input("الجنسية / الجوال", placeholder="سعودي - 05xxxxxxxx", key="_sff_sz_dnp", disabled=is_locked)
        if "_sff_sz_lic" in st.session_state:
            _mapped_lic = migrate_select_value(st.session_state.get("_sff_sz_lic"), TRAFFIC_LICENSE_STATUS)
            _lic_now = _mapped_lic if _mapped_lic in TRAFFIC_LICENSE_STATUS else (
                st.session_state.get("_sff_sz_lic") if st.session_state.get("_sff_sz_lic") in TRAFFIC_LICENSE_STATUS else SELECT_PLACEHOLDER
            )
            if st.session_state.get("_sff_sz_lic") != _lic_now:
                st.session_state["_sff_sz_lic"] = _lic_now
        else:
            st.session_state["_sff_sz_lic"] = SELECT_PLACEHOLDER
        license_status = st.selectbox("حالة رخصة قيادة القائد", TRAFFIC_LICENSE_STATUS, key="_sff_sz_lic", disabled=is_locked)

    if "_sff_sz_rsn" in st.session_state:
        _migrated_rsn = migrate_multiselect_value(st.session_state.get("_sff_sz_rsn"), SAIR_SEIZURE_REASONS)
        if list(st.session_state.get("_sff_sz_rsn") or []) != _migrated_rsn:
            st.session_state["_sff_sz_rsn"] = _migrated_rsn
    reasons = st.multiselect(
        "أسباب القبض والحجز النظامي",
        SAIR_SEIZURE_REASONS,
        key="_sff_sz_rsn",
        disabled=is_locked,
        placeholder=MULTISELECT_PLACEHOLDER,
    )

    t1, t2, t3 = st.columns(3)
    condition = t1.text_input("الحالة الظاهرية والمقتنيات", value="بحالتها الراهنة ولا توجد مقتنيات ثمينة بداخلها", key="_sff_sz_cond", disabled=is_locked)
    tow_info = t2.text_input("واسطة السحب (السطحة / السائق)", value="سطحة الحجز المعتمدة", key="_sff_sz_tow", disabled=is_locked)
    yard = _exclusive_select(t3, "جهة الإيداع والتسليم", ["حجز مرور محافظة العارضة", "شرطة محافظة العارضة", "حجز بلدية محافظة العارضة", "جهة الاختصاص"], "_sff_sz_yard", disabled=is_locked)

    rsn_joined = format_official_choices(reasons) or "لم يُحدد سبب قبض نظامي بعد"
    plate_shown = plate_status if plate_status != SELECT_PLACEHOLDER else "غير محددة"
    license_shown = license_status if (driver_absent or license_status != SELECT_PLACEHOLDER) else "غير محددة"
    auto_det = build_sair_seizure_narrative(
        location=location,
        cat=cat,
        veh_desc=veh_desc,
        plate_status=plate_shown,
        plate_no=plate_no,
        license_status=license_shown,
        driver_status=driver_status,
        driver_name=driver_name,
        reasons=reasons,
        tow_info=tow_info,
        yard=yard,
    )
    details = _auto_sync_textarea("تفاصيل واقعة القبض والملاحظات الميدانية", auto_det, "_sff_sz_det", height=80, disabled=is_locked)

    o1, o2, o3 = st.columns(3)
    off_rank = _rank_selectbox(o1, "رتبة راصد الحالة / القابض", def_off_rank, "_sff_sz_or", disabled=is_locked)
    off_name = o2.text_input("اسم راصد الحالة / القابض", value=def_off_name, key="_sff_sz_on", disabled=is_locked)
    off_id = o3.text_input("الرقم العسكري", value=def_off_id, key="_sff_sz_oid", disabled=is_locked)
    _remember_officer(off_name, off_rank)

    nat_part, ph_part = (nat_phone.split("-", 1) + [""])[:2] if "-" in nat_phone else (nat_phone, "")
    ref_no = _get_stable_ref_no("seizure", "SZ")

    wa_summary = (
        "قسم مرور محافظة العارضة  وحدة السير\n"
        f"*(محضر قبض وحجز {cat})*\n"
        f" التاريخ والوقت: {hijri_dt} هـ ({tm})\n"
        f" الموقع: {location}\n"
        f" المضبوط: {veh_desc or cat} | اللوحة: {plate_no or plate_status}\n"
        f" رقم الشاصي: {chassis or 'غير مدخل'}\n"
        f" القائد: {driver_status if driver_absent else (driver_name or driver_status)} ({'' if driver_absent else (driver_id or '')})\n"
        f" سبب القبض: {rsn_joined}\n"
        f" جهة الإيداع: {yard}\n"
        f" راصد الحالة: {off_rank} / {off_name}"
    )
    _render_whatsapp_bar(wa_summary, "seizure")

    sig_blocks, seal_info = render_accidents_style_signatures_section(
        "seizure",
        ref_no,
        [{
            "role_title": "رجل المرور راصد الحالة / القابض",
            "person_line": f"{off_rank} / {off_name}".strip(" /"),
            "extra_line": f"الرقم العسكري: {off_id}" if off_id else "",
            "save_tag": "sair_officer",
        }],
    )

    payload = {
        "unit_name": "قسم مرور محافظة العارضة", "hijri_date": hijri_dt, "ref_no": ref_no,
        "cat": cat, "time": tm, "location": location,
        "veh_desc": veh_desc, "plate_status": plate_status, "plate_no": plate_no, "chassis": chassis,
        "driver_status": driver_status, "driver_name": driver_name, "driver_id": driver_id,
        "license_status": license_shown,
        "nationality": (absent_fill if driver_absent else nat_part.strip()),
        "phone": (absent_fill if driver_absent else _norm_digits(ph_part.strip())),
        "reasons": format_official_choices(reasons), "details": details, "condition": condition,
        "tow_info": tow_info, "yard": yard,
        "off_rank": off_rank, "off_name": off_name, "off_id": off_id, "partner_name": "",
    }
    a4_html = build_seizure_a4_html(payload, sig_blocks=sig_blocks, seal_info=seal_info)
    st.session_state["_sff_last_ready_doc"] = {
        "form_type": "seizure", "title": f"محضر قبض {cat} ({plate_no or 'بدون لوحة'})",
        "ref_no": ref_no, "hijri_date": hijri_dt, "location": location,
        "officer_name": off_name, "officer_rank": off_rank, "party_name": driver_name,
        "party_id": driver_id, "plate_no": plate_no, "wa_text": wa_summary,
        "values": stringify_fields_map(payload),
    }
    license_missing = (not driver_absent) and choice_is_unset(license_status)
    identity_missing = no_plates and not str(chassis or "").strip() and not str(veh_desc or "").strip()
    if choice_is_unset(reasons) or choice_is_unset(plate_status) or license_missing:
        st.warning("الطباعة والاعتماد يتوقفان حتى تحديد حالة اللوحة وسبب قبض نظامي واحد على الأقل، وحالة رخصة القيادة عند وجود قائد.")
        return
    if identity_missing:
        st.warning("عند عدم وجود لوحات يلزم إدخال رقم الهيكل أو أوصاف المركبة قبل الاعتماد والطباعة.")
        return
    _render_archive_and_print_tail(a4_html, sig_blocks, seal_info)




def _render_extra_field_report_ui(mode: str, def_off_name: str, def_off_rank: str, def_off_id: str, def_hijri: str) -> None:
    is_locked = bool(st.session_state.get(f"_sff_locked_{mode}", False))

    if mode == "checkpoint":
        st.markdown(
            '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
            'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
            '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> تقرير ومحضر نقطة تفتيش وحملة ضبط مروري</div>'
            '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث ملخص المهمة تلقائياً عند تغيير نوع المهمة أو الموقع أو الأعداد.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        camp_title = _exclusive_select(c1, "نوع المهمة", ["نقطة تفتيش وضبط مروري", "حملة ضبط الشاحنات", "حملة ضبط الدراجات الآلية", "تغطية ذروة وتنظيم سير"], "_sff_cp_t", disabled=is_locked)
        loc = c2.text_input("الموقع / الطريق", value="مدخل محافظة العارضة", key="_sff_cp_loc", disabled=is_locked)
        h_dt = _hijri_date_input(c3, "التاريخ الهجري", def_hijri, "_sff_cp_dt", disabled=is_locked)
        period = c4.text_input("وقت البداية والنهاية", value="16:00 إلى 19:00", key="_sff_cp_per", disabled=is_locked)

        n1, n2, n3, n4, n5 = st.columns(5)
        patrols = n1.number_input("عدد الدوريات", 0, 50, 0, key="_sff_cp_p", disabled=is_locked)
        checked = n2.number_input("مركبات تم فحصها", 0, 5000, 0, key="_sff_cp_chk", disabled=is_locked)
        viols = n3.number_input("مخالفات مضبوطة", 0, 5000, 0, key="_sff_cp_v", disabled=is_locked)
        imp_cars = n4.number_input("مركبات محجوزة", 0, 500, 0, key="_sff_cp_ic", disabled=is_locked)
        imp_bikes = n5.number_input("دراجات مقبوضة", 0, 500, 0, key="_sff_cp_ib", disabled=is_locked)

        o1, o2, o3 = st.columns(3)
        referrals = o1.text_input("حالات محالة لجهات أخرى", value="لا يوجد", key="_sff_cp_ref", disabled=is_locked)
        off_rank = _rank_selectbox(o2, "رتبة راصد الحالة / مسؤول النقطة", def_off_rank, "_sff_cp_or", disabled=is_locked)
        off_name = o3.text_input("اسم راصد الحالة / مسؤول النقطة", value=def_off_name, key="_sff_cp_on", disabled=is_locked)
        _remember_officer(off_name, off_rank)

        auto_notes = (
            f"تم إقامة ({camp_title}) في ({loc}) خلال الفترة ({period}) بمشاركة ({patrols}) دوريات، "
            f"حيث جرى فحص ({checked}) مركبة وضبط ({viols}) مخالفة مرورية، وحجز ({imp_cars}) مركبات و({imp_bikes}) دراجات آلية."
        )
        notes = _auto_sync_textarea("تفاصيل ونتائج الحملة / الملاحظات الميدانية", auto_notes, "_sff_cp_nt", height=75, disabled=is_locked)

        ref_no = _get_stable_ref_no("checkpoint", "CP")
        wa = (
            "قسم مرور محافظة العارضة  وحدة السير\n"
            f"*({camp_title})*\n"
            f" الموقع: {loc}\n"
            f" التاريخ والوقت: {h_dt} هـ ({period})\n"
            f" الدوريات المشاركة: ({patrols}) | المركبات المفحوصة: ({checked})\n"
            f" المخالفات المضبوطة: ({viols}) مخالفة\n"
            f" المحجوزات: مركبات ({imp_cars}) | دراجات آلية ({imp_bikes})\n"
            f" الإحالات الأمنية: {referrals}\n"
            f" راصد الحالة: {off_rank} / {off_name}"
        )
        _render_whatsapp_bar(wa, "cp")

        sig_blocks, seal_info = render_accidents_style_signatures_section(
            "checkpoint", ref_no,
            [{"role_title": "رجل المرور راصد الحالة / مسؤول النقطة", "person_line": f"{off_rank} / {off_name}".strip(" /"), "extra_line": "", "save_tag": "sair_officer"}],
        )
        a4 = build_generic_sair_report_a4_html(
            doc_title="تقرير نقطة تفتيش وحملة ضبط مروري", doc_subtitle=camp_title,
            unit_name="قسم مرور محافظة العارضة", hijri_date=h_dt, ref_no=ref_no, meta_line=f"الفترة: {period}",
            info_rows=[
                ("نوع المهمة", camp_title, "الموقع / الطريق", loc),
                ("عدد الدوريات المشاركة", str(patrols), "عدد المركبات المفحوصة", str(checked)),
                ("إجمالي المخالفات المضبوطة", f"{viols} مخالفة", "المركبات / الدراجات المحجوزة", f"مركبات ({imp_cars})  دراجات ({imp_bikes})"),
                ("الحالات المحالة", referrals, "راصد الحالة الميداني", f"{off_rank} / {off_name}"),
            ],
            narrative_title="وقائع وملخص المهمة الميدانية", narrative_body=notes,
            action_title="النتيجة والإجراء المتخذ",
            action_body="تم إنهاء المهمة في وقتها المحدد بعد استكمال قيد المخالفات وإيداع المضبوطات حسب الاختصاص.",
            sigs=sig_blocks, seal_info=seal_info,
        )
        st.session_state["_sff_last_ready_doc"] = {
            "form_type": "checkpoint", "title": f"{camp_title} ({loc})",
            "ref_no": ref_no, "hijri_date": h_dt, "location": loc,
            "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa,
        }
        _render_archive_and_print_tail(a4, sig_blocks, seal_info)

    elif mode == "fleeing":
        st.markdown(
            '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
            'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
            '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> محضر هروب مركبة وعدم الانصياع لأمر الوقوف</div>'
            '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث نص الواقعة تلقائياً فور إدخال الموقع وأوصاف المركبة واتجاه الهروب.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        h_dt = _hijri_date_input(c1, "التاريخ الهجري", def_hijri, "_sff_fl_dt", disabled=is_locked)
        tm = c2.text_input("وقت الواقعة", value=_stable_time_default("fl"), key="_sff_fl_tm", disabled=is_locked)
        loc = c3.text_input("موقع النقطة / الدورية", value="طريق العارضة العام", key="_sff_fl_loc", disabled=is_locked)
        escape_dir = c4.text_input("اتجاه الهروب", placeholder="باتجاه أبو عريش / وسط المحافظة", key="_sff_fl_dir", disabled=is_locked)

        v1, v2, v3 = st.columns(3)
        veh_info = v1.text_input("نوع المركبة / الدراجة ولونها", placeholder="مثال: هايلوكس غمارتين أبيض", key="_sff_fl_veh", disabled=is_locked)
        flee_plate_status = _exclusive_select(
            v2,
            "حالة اللوحة المرصودة",
            ["لوحة كاملة مرصودة", "لوحة جزئية مرصودة", "بدون لوحات", "اللوحة غير واضحة"],
            "_sff_fl_pst",
            disabled=is_locked,
        )
        no_flee_plate = plates_are_absent(flee_plate_status) or flee_plate_status == "اللوحة غير واضحة"
        if no_flee_plate and not is_locked:
            st.session_state["_sff_fl_plt"] = NO_PLATE_VALUE if plates_are_absent(flee_plate_status) else "اللوحة غير واضحة"
        plate_seen = v3.text_input(
            "رقم اللوحة المرصود (كامل أو جزئي)",
            placeholder="أ ب ج 1234 أو بدون لوحة",
            key="_sff_fl_plt",
            disabled=is_locked or no_flee_plate,
        )
        ops_note = st.text_input("وقت إبلاغ العمليات / رقم البلاغ", value=f"تم إبلاغ العمليات الساعة {_stable_time_default('fl')}", key="_sff_fl_ops", disabled=is_locked)
        st.caption("قائد المركبة الهاربة غير معروف (هروب من الموقع)، ولا تُطلب هويته أو رخصته.")

        auto_nar = (
            f"أثناء تمركز دورية السير في ({loc}) تم توجيه أمر الوقوف النظامي للمركبة ({veh_info or 'الموضحة أعلاه'}). "
            f"حالة اللوحة ({flee_plate_status or 'غير محددة'}) ورقم اللوحة ({plate_seen or 'غير واضحة'}). "
            f"قائد المركبة غير معروف (هروب من الموقع)، وقد تعمّد عدم الانصياع ولاذ بالفرار بسرعة عالية "
            f"({escape_dir or 'من الموقع'}) معرضاً السلامة المرورية للخطر."
        )
        narrative = _auto_sync_textarea("تفاصيل واقعة عدم الانصياع والهروب", auto_nar, "_sff_fl_nar", height=80, disabled=is_locked)

        auto_act = (
            f"التزاماً بالتعليمات المنظمة بعدم المطاردة الخطرة حفاظاً على الأرواح والممتلكات، جرى تدوين أوصاف المركبة "
            f"وتمرير البلاغ فوراً لغرفة العمليات ({ops_note}) للتعميم والرصد واستكمال الإجراءات النظامية."
        )
        action_txt = _auto_sync_textarea("الإجراء الميداني المتخذ", auto_act, "_sff_fl_act", height=70, disabled=is_locked)

        o1, o2 = st.columns(2)
        off_rank = _rank_selectbox(o1, "رتبة راصد الحالة / المحرر", def_off_rank, "_sff_fl_or", disabled=is_locked)
        off_name = o2.text_input("اسم راصد الحالة / المحرر", value=def_off_name, key="_sff_fl_on", disabled=is_locked)
        _remember_officer(off_name, off_rank)

        ref_no = _get_stable_ref_no("fleeing", "FL")
        wa = (
            " *بلاغ هروب وعدم انصياع لدورية السير  مرور العارضة* \n"
            f" الوقت والموقع: {tm}  {loc}\n"
            f" المركبة وأوصافها: {veh_info or ''}\n"
            f" اللوحة المرصودة: {plate_seen or 'بدون / غير واضحة'}\n"
            f" اتجاه الهروب: {escape_dir or ''}\n"
            f" الإجراء: {ops_note}\n"
            f" راصد الحالة: {off_rank} / {off_name}"
        )
        _render_whatsapp_bar(wa, "fl")

        sig_blocks, seal_info = render_accidents_style_signatures_section(
            "fleeing", ref_no,
            [{"role_title": "رجل المرور راصد الحالة", "person_line": f"{off_rank} / {off_name}".strip(" /"), "extra_line": f"الرقم العسكري: {def_off_id}" if def_off_id else "", "save_tag": "sair_officer"}],
        )
        a4 = build_generic_sair_report_a4_html(
            doc_title="محضر هروب مركبة وعدم الانصياع لأمر الدورية", doc_subtitle="إثبات واقعة ميدانية وتعميم",
            unit_name="قسم مرور محافظة العارضة", hijri_date=h_dt, ref_no=ref_no, meta_line=f"وقت الواقعة: {tm}",
            info_rows=[
                ("موقع الدورية / النقطة", loc, "اتجاه الهروب", escape_dir),
                ("أوصاف المركبة / الدراجة", veh_info, "رقم اللوحة المرصود", plate_seen),
                ("بلاغ غرفة العمليات", ops_note, "راصد الحالة", f"{off_rank} / {off_name}"),
            ],
            narrative_title="تفاصيل واقعة عدم الانصياع والهروب", narrative_body=narrative,
            action_title="الإجراءات النظامية المتخذة", action_body=action_txt,
            sigs=sig_blocks, seal_info=seal_info,
        )
        st.session_state["_sff_last_ready_doc"] = {
            "form_type": "fleeing", "title": f"محضر هروب مركبة ({plate_seen or veh_info or loc})",
            "ref_no": ref_no, "hijri_date": h_dt, "location": loc, "plate_no": plate_seen,
            "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa,
        }
        _render_archive_and_print_tail(a4, sig_blocks, seal_info)

    elif mode == "refusal":
        st.markdown(
            '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
            'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
            '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> محضر امتناع سائق وعرقلة إجراء ضبط مروري</div>'
            '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث نص المحضر تلقائياً فور اختيار نوع الامتناع أو الإجراء المتخذ.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        h_dt = _hijri_date_input(c1, "التاريخ الهجري", def_hijri, "_sff_rf_dt", disabled=is_locked)
        tm = c2.text_input("الوقت", value=_stable_time_default("rf"), key="_sff_rf_tm", disabled=is_locked)
        loc = c3.text_input("الموقع", value="محافظة العارضة", key="_sff_rf_loc", disabled=is_locked)
        ref_case = _exclusive_select(
            c4,
            "نوع الامتناع",
            [
                "الامتناع عن إبراز الهوية",
                "الامتناع عن إبراز رخصة القيادة",
                "الامتناع عن إبراز رخصة السير",
                "الامتناع عن تسليم المركبة للسطحة لتنفيذ الحجز",
                "عرقلة رجل المرور أثناء أداء مهامه",
            ],
            "_sff_rf_case",
            disabled=is_locked,
        )
        id1, id2 = st.columns(2)
        driver_known = _exclusive_select(
            id1,
            "حالة إثبات هوية السائق",
            ["السائق حاضر وأبرز هويته", "امتنع ولم تُعرف هويته"],
            "_sff_rf_idst",
            disabled=is_locked,
        )
        identity_unknown = "لم تُعرف" in str(driver_known or "")
        if identity_unknown and not is_locked:
            st.session_state["_sff_rf_drv"] = "غير معروف (هروب من الموقع)"
        p1, p2, p3 = st.columns(3)
        drv_info = p1.text_input(
            "اسم السائق ورقم الهوية (إن عُرف)",
            key="_sff_rf_drv",
            disabled=is_locked or identity_unknown,
        )
        veh_plt = p2.text_input("نوع المركبة ورقم اللوحة", key="_sff_rf_vp", disabled=is_locked)
        action_taken = _exclusive_select(p3, "الإجراء المتخذ", ["إحالة لشرطة محافظة العارضة بمحضر رسمي", "طلب مساندة دورية أمنية واستكمال الحجز", "ضبط الحالة وإحالتها لجهة الاختصاص"], "_sff_rf_act", disabled=is_locked)
        if identity_unknown:
            st.caption("أُعفيت هوية السائق من الإلزام لتعذر معرفتها، ويُمرَّر للمحضر: غير معروف (هروب من الموقع).")
            drv_info = "غير معروف (هروب من الموقع)"

        auto_nar = (
            f"أثناء استيقاف المركبة ({veh_plt or 'الموضحة أعلاه'}) في ({loc}) لوجود مخالفة مرورية، "
            f"طُلب من قائدها ({drv_info or 'المذكور'}) التجاوب النظامي إلا أنه قام بـ({ref_case}) رغم إفهامه بالأنظمة، "
            f"وعليه جرى ({action_taken})."
        )
        narrative = _auto_sync_textarea("تفاصيل الواقعة", auto_nar, "_sff_rf_nar", height=80, disabled=is_locked)

        o1, o2 = st.columns(2)
        off_rank = _rank_selectbox(o1, "رتبة راصد الحالة / المحرر", def_off_rank, "_sff_rf_or", disabled=is_locked)
        off_name = o2.text_input("اسم راصد الحالة / المحرر", value=def_off_name, key="_sff_rf_on", disabled=is_locked)
        _remember_officer(off_name, off_rank)

        ref_no = _get_stable_ref_no("refusal", "RF")
        wa = (
            "قسم مرور محافظة العارضة  وحدة السير\n"
            f"*(محضر إثبات حالة: {ref_case})*\n"
            f" الوقت والموقع: {tm}  {loc}\n"
            f" المركبة واللوحة: {veh_plt or ''}\n"
            f" السائق: {drv_info or 'امتنع عن الإبراز'}\n"
            f" الإجراء المتخذ: {action_taken}\n"
            f" راصد الحالة: {off_rank} / {off_name}"
        )
        _render_whatsapp_bar(wa, "rf")

        sig_blocks, seal_info = render_accidents_style_signatures_section(
            "refusal", ref_no,
            [{"role_title": "رجل المرور راصد الحالة", "person_line": f"{off_rank} / {off_name}".strip(" /"), "extra_line": "", "save_tag": "sair_officer"}],
        )
        a4 = build_generic_sair_report_a4_html(
            doc_title="محضر إثبات حالة امتناع سائق أثناء الضبط", doc_subtitle=ref_case,
            unit_name="قسم مرور محافظة العارضة", hijri_date=h_dt, ref_no=ref_no, meta_line=f"الوقت: {tm}",
            info_rows=[
                ("الموقع", loc, "نوع الواقعة", ref_case),
                ("المركبة ورقم اللوحة", veh_plt, "بيانات السائق", drv_info or "امتنع عن إبراز الإثبات"),
            ],
            narrative_title="وقائع المحضر بالتفصيل", narrative_body=narrative,
            action_title="الإجراء النظامي المتخذ في الموقع", action_body=action_taken,
            sigs=sig_blocks, seal_info=seal_info,
        )
        st.session_state["_sff_last_ready_doc"] = {
            "form_type": "refusal", "title": f"محضر امتناع سائق ({veh_plt or loc})",
            "ref_no": ref_no, "hijri_date": h_dt, "location": loc, "party_name": drv_info,
            "plate_no": veh_plt, "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa,
        }
        _render_archive_and_print_tail(a4, sig_blocks, seal_info)

    else:
        st.markdown(
            '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
            'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
            '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;"> محضر رصد عائق وخطر على سلامة الطريق</div>'
            '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">يتحدث وصف الحالة تلقائياً وفورياً بمجرد اختيار نوع الخطر المرصود أو الطريق أو الجهة المبلّغة.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        h_dt = _hijri_date_input(c1, "التاريخ الهجري", def_hijri, "_sff_hz_dt", disabled=is_locked)
        tm = c2.text_input("وقت الرصد", value=_stable_time_default("hz"), key="_sff_hz_tm", disabled=is_locked)
        road = c3.text_input("الطريق / الموقع الدقيق", value="طريق العارضة العام", key="_sff_hz_rd", disabled=is_locked)
        hz_type = _exclusive_select(
            c4,
            "نوع الخطر المرصود",
            [
                "تساقط صخور على الطريق",
                "تساقط أتربة على الطريق",
                "حفريات وأعمال طريق بدون وسائل سلامة تحذيرية",
                "شاحنة متعطلة في مسار خطر",
                "مركبة متعطلة في مسار خطر",
                "تلف سياج حماية على الطريق",
                "تلف لوحة إرشادية على الطريق",
                "هبوط أسفلت في الطريق",
                "تجمع مياه أمطار يؤثر على السير",
                "جريان وادٍ يؤثر على السير",
            ],
            "_sff_hz_tp",
            disabled=is_locked,
        )
        e1, e2, e3, e4 = st.columns(4)
        impact = _exclusive_select(e1, "التأثير على حركة السير", ["إعاقة جزئية مع استمرار الحركة بحذر", "إغلاق مسار واحد", "إغلاق كلي للطريق"], "_sff_hz_imp", disabled=is_locked)
        entity = _exclusive_select(e2, "الجهة المختصة المبلّغة", ["بلدية محافظة العارضة", "فرع وزارة النقل والخدمات اللوجستية", "الدفاع المدني", "غرفة العمليات", "المقاول المنفذ للمشروع"], "_sff_hz_ent", disabled=is_locked)
        off_rank = _rank_selectbox(e3, "رتبة راصد الحالة", def_off_rank, "_sff_hz_or", disabled=is_locked)
        off_name = e4.text_input("اسم راصد الحالة", value=def_off_name, key="_sff_hz_on", disabled=is_locked)
        _remember_officer(off_name, off_rank)

        auto_hz = (
            f"أثناء الجولة الميدانية لدورية السير على ({road}) تم رصد ({hz_type}) "
            f"مما يشكّل خطراً على سالكي الطريق ({impact})، وجرى فوراً تمركز الدورية وتأمين الموقع "
            f"وتنبيه السائقين وإبلاغ ({entity}) لمباشرة الإزالة والمعالجة العاجلة."
        )
        details = _auto_sync_textarea("وصف العائق والإجراء التأميني المتخذ في الميدان", auto_hz, "_sff_hz_det", height=85, disabled=is_locked)

        ref_no = _get_stable_ref_no("hazard", "HZ")
        wa = (
            " *بلاغ سلامة طرق  قسم مرور محافظة العارضة* \n"
            f" الوقت: {tm} ({h_dt} هـ)\n"
            f" الطريق / الموقع: {road}\n"
            f" نوع العائق: {hz_type}\n"
            f" حالة الحركة: {impact}\n"
            f" الجهة المبلّغة: {entity}\n"
            f" راصد الحالة: {off_rank} / {off_name}"
        )
        _render_whatsapp_bar(wa, "hz")

        sig_blocks, seal_info = render_accidents_style_signatures_section(
            "hazard", ref_no,
            [{"role_title": "رجل المرور راصد الحالة", "person_line": f"{off_rank} / {off_name}".strip(" /"), "extra_line": "", "save_tag": "sair_officer"}],
        )
        a4 = build_generic_sair_report_a4_html(
            doc_title="محضر رصد عائق وخطر على سلامة الطريق", doc_subtitle="سلامة مرورية ميدانية",
            unit_name="قسم مرور محافظة العارضة", hijri_date=h_dt, ref_no=ref_no, meta_line=f"وقت الرصد: {tm}",
            info_rows=[
                ("الطريق / الموقع", road, "نوع العائق / الخطر", hz_type),
                ("تأثيره على حركة السير", impact, "الجهة المختصة المبلّغة", entity),
            ],
            narrative_title="وصف الحالة المرصودة والإجراء التأميني في الموقع", narrative_body=details,
            action_title="التوصية والمتابعة",
            action_body=f"إشعار ({entity}) بصفة عاجلة لإزالة الخطر وتأمين وسائل السلامة المرورية اللازمة حفاظاً على الأرواح والممتلكات.",
            sigs=sig_blocks, seal_info=seal_info,
        )
        st.session_state["_sff_last_ready_doc"] = {
            "form_type": "hazard", "title": f"محضر خطر طريق ({str(hz_type or '')[:24]})",
            "ref_no": ref_no, "hijri_date": h_dt, "location": road,
            "officer_name": off_name, "officer_rank": off_rank, "wa_text": wa,
        }
        _render_archive_and_print_tail(a4, sig_blocks, seal_info)




# ==============================================================================
# MAIN SAIR SUITE HUB & SAFE ENTRY WRAPPER
# ==============================================================================
def render_sair_suite(orig_fn, *args, **kwargs):
    bound_kw = {}
    try:
        sig = inspect.signature(orig_fn)
        ba = sig.bind_partial(*args, **kwargs)
        bound_kw = dict(ba.arguments)
    except Exception:
        pass

    runtime_sair_keys: dict[str, object] = {}
    for _sk, _sv in list(st.session_state.items()):
        if _sk.startswith(("_sff_", "_kh_")):
            continue
        if isinstance(_sv, str) and len(_sv) < 45 and ("السير" in _sv or _sv.strip().lower() == "sair"):
            runtime_sair_keys[_sk] = _sv
    if runtime_sair_keys:
        try:
            import khafar_theme as _kt
            if hasattr(_kt, "register_sair_runtime_state"):
                _kt.register_sair_runtime_state(runtime_sair_keys)
        except Exception:
            pass

    def_name, def_rank, def_id = _default_officer_info(bound_kw)
    def_hijri = _today_hijri_str()
    _day_sync = f"ummalqura_v2_{_ksa_now().strftime('%Y-%m-%d')}"
    if st.session_state.get("_sff_date_sync_stamp") != _day_sync:
        for _dk in ("_sff_vt_date", "_sff_wv_dt", "_sff_sz_dt", "_sff_cp_dt", "_sff_fl_dt", "_sff_rf_dt", "_sff_hz_dt"):
            st.session_state[_dk] = def_hijri
        st.session_state["_sff_date_sync_stamp"] = _day_sync

    _valid_tools = {k for k, _lbl in SAIR_TOOLS}
    cur_tool = str(st.session_state.get("_sff_active_tool") or "").strip()
    if cur_tool not in _valid_tools:
        cur_tool = ""
        st.session_state["_sff_active_tool"] = None
    if cur_tool:
        try:
            import sair as _sair_photos
            _sair_photos.prepare_photo_tool(cur_tool)
        except Exception:
            pass

    # Client-side persistence sync (zero Streamlit query_params server rerun!)

    if not cur_tool:
        st.markdown(
            '<div id="kh-sair-suite-active-marker" class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
            'border-radius:14px;padding:10px 14px;margin-bottom:10px;color:#334155;">'
            '<div class="khafar-form-header-title" style="font-size:16px;font-weight:800;color:#064E3B;"> منظومة أعمال ومحاضر قسم السير الميدانية  مرور محافظة العارضة</div>'
            '<div class="khafar-form-header-sub" style="font-size:12.5px;color:#334155;font-weight:600;">اختر التكميل أو المحضر المطلوب لتجهيز رسالة الواتساب والتوقيع الإلكتروني والطباعة الرسمية:</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        for row_start in range(0, len(SAIR_TOOLS), 4):
            chunk = SAIR_TOOLS[row_start:row_start + 4]
            r_cols = st.columns(4)
            for offset, (t_key, t_lbl) in enumerate(chunk):
                with r_cols[offset]:
                    if st.button(
                        t_lbl,
                        key=f"_sff_nav_{t_key}",
                        type="secondary",
                        use_container_width=True,
                    ):
                        st.session_state["_sff_active_tool"] = t_key
                        st.rerun()
        saved_logs = _load_recent_sair_logs(15)
        if saved_logs:
            with st.expander(f" سجل محفوظات السير السريع ({len(saved_logs)})  لنسخ تكميل أو محضر سابق", expanded=False):
                for row in saved_logs[:8]:
                    st.markdown(f"**{row['title']}**  `{row['hijri_date']} هـ` ({row['created_at']})")
                    st.code(row["wa_text"], language=None)
        return None

    if st.button("↩️ العودة لنماذج قسم السير", key="_sff_back_to_tools", use_container_width=True):
        st.session_state["_sff_active_tool"] = None
        st.rerun()

    if cur_tool == "orig_sair":
        st.session_state["_sair_suite_in_orig"] = True
        try:
            return orig_fn(*args, **kwargs)
        finally:
            st.session_state["_sair_suite_in_orig"] = False
    elif cur_tool == "daily52":
        from sair_daily52 import render_daily52_ui
        render_daily52_ui(def_off_name=def_name, def_hijri=def_hijri)
    elif cur_tool == "takmeel_v":
        _render_violations_takmeel_ui(def_name, def_rank, def_hijri)
    elif cur_tool == "wrong_v":
        _render_wrong_violation_ui(def_name, def_rank, def_id, def_hijri)
    elif cur_tool == "seizure":
        _render_seizure_ui(def_name, def_rank, def_id, def_hijri)
    elif cur_tool == "patrol_breakdown":
        import khafar_patrol_breakdown as _kpb
        _kpb.render_patrol_breakdown_ui(
            unit_kind="sair",
            def_off_name=def_name,
            def_off_rank=def_rank,
            def_off_id=def_id,
            def_hijri=def_hijri,
        )
    elif cur_tool == "review_decl":
        import khafar_review_decl as _krd
        _krd.render_review_decl_ui(
            unit_kind="sair",
            def_off_name=def_name,
            def_off_rank=def_rank,
            def_off_id=def_id,
            def_hijri=def_hijri,
        )
    else:
        _render_extra_field_report_ui(cur_tool, def_name, def_rank, def_id, def_hijri)
    return None






def wrap_sair_entry(orig_fn):
    if getattr(orig_fn, "_sair_suite_wrapped", False):
        return orig_fn

    def _wrapped(*args, **kwargs):
        if st.session_state.get("_sair_suite_in_orig"):
            return orig_fn(*args, **kwargs)
        st.markdown(
            "<style>"
            "[data-baseweb='popover'], [data-baseweb='menu'], ul[role='listbox'], [role='listbox'], div:has(> [role='listbox']){background:#FFFFFF!important;background-color:#FFFFFF!important;opacity:1!important;border:2px solid #064E3B!important;border-radius:10px!important;box-shadow:0 10px 25px rgba(0,0,0,0.14)!important;direction:rtl!important;text-align:right!important;max-height:320px!important;height:auto!important;overflow-y:auto!important;z-index:99999!important;}"
            "[role='listbox']{max-height:320px!important;height:auto!important;overflow-x:hidden!important;overflow-y:auto!important;}"
            "div:has(> [role='listbox']){max-height:320px!important;height:auto!important;overflow-y:auto!important;overflow-x:hidden!important;}"
            "[role='listbox'] [role='presentation']{max-height:none!important;contain:none!important;overflow:visible!important;}"
            "li[role='option'], div[role='option'], li[role='option'] div, li[role='option'] span, div[role='option'] div, div[role='option'] span{position:static!important;top:auto!important;left:auto!important;transform:none!important;height:auto!important;max-height:none!important;white-space:normal!important;word-wrap:break-word!important;overflow:visible!important;text-overflow:unset!important;line-height:1.75!important;direction:rtl!important;text-align:right!important;color:#111827!important;-webkit-text-fill-color:#111827!important;background-color:#FFFFFF!important;font-weight:700!important;opacity:1!important;}"
            "li[role='option'], div[role='option']{min-height:46px!important;padding:10px 14px!important;border-bottom:1px solid #EEF2F6!important;box-sizing:border-box!important;}"
            "[role='listbox'] [role='presentation'] [role='option'],[role='listbox'] [role='presentation'] [role='option'] div,[role='listbox'] [role='presentation'] [role='option'] span{min-height:0!important;height:auto!important;max-height:none!important;line-height:1.65!important;overflow:visible!important;}"
            "[role='listbox'] [role='presentation'] [role='option']{min-height:40px!important;height:40px!important;max-height:40px!important;padding:4px 12px!important;box-sizing:border-box!important;}"
            "li[role='option']:hover, div[role='option']:hover, li[role='option'][aria-selected='true'], div[role='option'][aria-selected='true'], li[role='option'][data-focused='true'], div[role='option'][data-focused='true']{background-color:#ECFDF5!important;}"
            "[data-testid='stSelectbox'] [data-baseweb='select'] span,[data-testid='stSelectbox'] [data-baseweb='select'] > div,[data-testid='stSelectbox'] [role='group'],[data-testid='stMultiSelect'] [role='group']{white-space:normal!important;overflow:visible!important;text-overflow:unset!important;height:auto!important;min-height:46px!important;padding-top:6px!important;padding-bottom:6px!important;line-height:1.65!important;}"
            "</style>",
            unsafe_allow_html=True,
        )
        try:
            return render_sair_suite(orig_fn, *args, **kwargs)
        except Exception as exc:
            st.error(f" تنبيه في عرض نموذج السير: {exc}")
            return None

    _wrapped._sair_suite_wrapped = True
    return _wrapped
