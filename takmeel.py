"""قسم التكميل الإحصائي — قاعدة تراكمية + 4 نماذج رسمية لقسم مرور العارضة."""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import logging
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
import khafar_box_fix
import khafar_preview_studio as _kps
from khafar_choice_rules import apply_takmeel_accident_row, stringify_fields_map, takmeel_driver_absent

_ARCHIVE_LOG = logging.getLogger("khafar.archive")
TAKMEEL_DB = Path(__file__).resolve().parent / "takmeel_records.db"
# يُحقن من app.py لربط لقطات التكميل بأرشيف records الموحّد
_ARCHIVE_SAVER = None  # callable(rec: dict) -> bool
BACKUP_DIR = Path(__file__).resolve().parent
KSA_TZ = timezone(timedelta(hours=3))

AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
AR_MONTHS = [
    "", "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]
AGE_BUCKETS = [
    "أقل من 18 سنة",
    "من 18 إلى 30 سنة",
    "من 31 إلى 40 سنة",
    "من 41 إلى 50 سنة",
    "من 51 سنة وأكثر",
    "غير معروف",
]
AGE_KEYS = ["u18", "a19_30", "a31_40", "a41_50", "a51"]
AGE_LABELS = {
    "u18": "أقل من 18 سنة",
    "a19_30": "من 18 إلى 30 سنة",
    "a31_40": "من 31 إلى 40 سنة",
    "a41_50": "من 41 إلى 50 سنة",
    "a51": "من 51 سنة وأكثر",
}
AGE_BUCKET_ALIASES = {
    "أقل من 18": "أقل من 18 سنة",
    "18- أقل من 18": "أقل من 18 سنة",
    "من 19 إلى 30": "من 18 إلى 30 سنة",
    "18+ من 19-30": "من 18 إلى 30 سنة",
    "من 31 إلى 40": "من 31 إلى 40 سنة",
    "30+ من 31-40": "من 31 إلى 40 سنة",
    "من 41 إلى 50": "من 41 إلى 50 سنة",
    "40+ من 41-50": "من 41 إلى 50 سنة",
    "من 51 وأكثر": "من 51 سنة وأكثر",
    "50+ من 51 فأكثر": "من 51 سنة وأكثر",
}


def _normalize_age_bucket(value) -> str:
    text = str(value or "").strip()
    mapped = AGE_BUCKET_ALIASES.get(text, text)
    return mapped if mapped in AGE_BUCKETS else AGE_BUCKETS[1]
CAUSE_KEYS = [
    ("sudden_swerve", "انحراف مفاجئ"),
    ("illegal_turn", "دوران غير نظامي"),
    ("illegal_overtake", "تجاوز غير نظامي"),
    ("signal", "عدم التقيد بالإشارة"),
    ("speed", "السرعة الزائدة"),
    ("drugs", "السائق تحت تأثير المخدر"),
    ("other", "أخرى"),
]
CAUSE_LABELS = [label for _key, label in CAUSE_KEYS]
SEVERITY_OPTIONS = ["تلفيات", "إصابات", "وفيات", "وفيات وإصابات"]
GENDER_DRIVER_OPTIONS = [
    "ذكر", "أنثى", "ذكر وأنثى", "مجهول", "هروب", "بدون سائق (مركبة واقفة)", "ذكر ومجهول", "أنثى ومجهول",
]
NATIONALITY_DRIVER_OPTIONS = [
    "سعودي", "غير سعودي", "سعودي وغير سعودي", "مجهول", "هروب", "بدون سائق (مركبة واقفة)",
    "سعودي ومجهول", "غير سعودي ومجهول",
]
VIOLATION_ACCIDENT_TYPES = [
    "تلفيات", "إصابات", "وفيات", "وفيات وإصابات", "تصادم", "دهس", "انقلاب",
    "صدم جسم ثابت", "صدم حيوان", "أخرى (كتابة يدوية)",
]
ACCIDENT_STATS_TYPES = [
    "تصادم",
    "دهس",
    "انقلاب",
    "صدم جسم ثابت",
    "صدم حيوان",
    "تلفيات",
    "إصابات",
    "وفيات",
    "وفيات وإصابات",
    "أخرى (كتابة يدوية)",
]
HOSPITAL_STATUS = [
    "تحت المتابعة أقل من 24 ساعة",
    "مضى على تنويمه أكثر من 24 ساعة",
    "خرج قبل 24 ساعة",
    "خرج بعد تجاوز 24 ساعة (يُحتسب بالبيان الشهري)",
    "حُوّل لمستشفى آخر بعد تجاوز 24 ساعة (يُحتسب)",
    "توفي بالمستشفى لاحقاً",
]
DAY_META_KEYS = (
    "acc_prepared_by", "acc_phone", "viol_prepared_by", "viol_phone",
    "hijri_inc", "hijri_acc", "hijri_viol",
)

TAKMEEL_FORMS = {
    "tak_daily_incidents": {
        "title": "تكميل الوقوعات اليومية",
        "icon": "📋",
        "subtitle": "وقوعات اليوم مع المصابين والمتوفين والربط الشهري",
        "category": "تكميل",
        "allow_absence": False,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
    },
    "tak_accidents_daily": {
        "title": "إحصاء الحوادث المرورية (يومي)",
        "icon": "🚗",
        "subtitle": "سجل صفوف الحوادث اليومية الرسمية",
        "category": "تكميل",
        "allow_absence": False,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
    },
    "tak_violations_daily": {
        "title": "إحصاء المخالفات المقترنة بالحوادث (يومي)",
        "icon": "📑",
        "subtitle": "المخالفات المرتبطة بأرقام الحوادث",
        "category": "تكميل",
        "allow_absence": False,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
    },
    "tak_injured_monthly": {
        "title": "تكميل المصابين المنومين (+24 ساعة) — شهري تراكمي",
        "icon": "🏥",
        "subtitle": "متابعة مصابي الشهر المرحّلين من الوقوعات اليومية",
        "category": "تكميل",
        "allow_absence": False,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
    },
    "tak_positive_tox_monthly": {
        "title": "بيان الحالات الإيجابية للمخدرات والمسكرات (شهري)",
        "icon": "🧪",
        "subtitle": "البيان التفصيلي والإجمالي الشهري للحالات الإيجابية",
        "category": "تكميل",
        "allow_absence": False,
        "require_image": False,
        "fields": [],
        "legal_fn": lambda m: "",
    },
}


def register_archive_saver(fn) -> None:
    """تسجيل دالة الحفظ في أرشيف app.py الموحّد (بدون استيراد دائري)."""
    global _ARCHIVE_SAVER
    _ARCHIVE_SAVER = fn


def _tak_dash(value, fallback: str = "-") -> str:
    text = str(value if value is not None else "").strip()
    if not text or text.lower() == "none":
        return fallback
    return text


def push_takmeel_to_main_archive(
    *,
    form_id: str,
    html_doc: str,
    period_key: str,
    prepared_by: str = "",
    phone: str = "",
    fields: dict | None = None,
    shift: dict | None = None,
) -> bool:
    """
    حفظ/تحديث لقطة A4 لنموذج تكميل في أرشيف records الموحّد.
    يمنع التكرار عبر UPSERT على نفس doc_no (TAK-form-period).
    """
    if not callable(_ARCHIVE_SAVER):
        return False
    meta = TAKMEEL_FORMS.get(form_id) or {}
    shift = shift or {}
    period = _tak_dash(period_key, datetime.now(KSA_TZ).strftime("%Y%m%d"))
    period_slug = re.sub(r"[^0-9A-Za-z\-]", "", period.replace("/", "-"))[:32] or "period"
    doc_no = f"TAK-{form_id}-{period_slug}"
    raw_seal = f"{doc_no}|{form_id}|{period_slug}"
    verify_hash = "KHF-" + hashlib.sha256(raw_seal.encode("utf-8")).hexdigest()[:16].upper()
    payload_fields = stringify_fields_map(dict(fields or {}))
    payload_fields["prepared_by"] = _tak_dash(prepared_by, "")
    payload_fields["phone"] = _tak_dash(phone, "")
    payload_fields["period_key"] = period
    rec = {
        "doc_no": doc_no,
        "auto_doc_no": doc_no,
        "form_id": form_id,
        "form_title": meta.get("title") or form_id,
        "category": "تكميل",
        "party_name": _tak_dash(prepared_by, "تكميل إحصائي"),
        "party_id": _tak_dash(phone),
        "plate_no": "-",
        "gps_coords": _tak_dash((shift or {}).get("default_gps"), "بانتظار رصد الموقع"),
        "created_at": datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M"),
        "fields": payload_fields,
        "legal_text": "",
        "citizen_stamp_b64": "",
        "citizen_auth_mode": "تكميل إحصائي",
        "officer_stamp_b64": str(st.session_state.get("duty_sig_b64") or ""),
        "attachment_b64": "",
        "attachments": [],
        "show_attachments_in_print": False,
        "officer_full": _tak_dash((shift or {}).get("officer_name"), ""),
        "duty_full": _tak_dash((shift or {}).get("duty_name"), ""),
        "dept_name": _tak_dash((shift or {}).get("dept_name"), "قسم مرور العارضة"),
        "verify_hash": verify_hash,
        "officer_auth_mode": "",
        "duty_auth_mode": "",
        "duty_stamp_b64": "",
        "receiver_name": "",
        "receiver_role": "",
        "party_stamps": {},
        "live_sig_pads": {},
        "signatures_json": "{}",
        "archived_html": str(html_doc or ""),
    }
    try:
        ok = bool(_ARCHIVE_SAVER(rec))
        if ok and doc_no.startswith("TAK-"):
            _c = None
            try:
                import khafar_cloud_vault as _kv
                _c = _kv.db_connect()
                _kv._ensure_archive_media(_c)
                _c.execute(
                    "DELETE FROM archive_media WHERE record_id IN ("
                    "SELECT id FROM records WHERE doc_no = ? AND id < (SELECT MAX(id) FROM records WHERE doc_no = ?))",
                    (doc_no, doc_no),
                )
                _c.execute("DELETE FROM records WHERE doc_no = ? AND id < (SELECT MAX(id) FROM records WHERE doc_no = ?)", (doc_no, doc_no))
                _c.commit()
            except Exception:
                _ARCHIVE_LOG.warning("takmeel archive duplicate cleanup failed", exc_info=True)
            finally:
                if _c is not None:
                    try:
                        _c.close()
                    except Exception:
                        pass
        return ok
    except Exception:
        _ARCHIVE_LOG.exception("takmeel archive save failed")
        return False



def render_archive_to_main_button(
    *,
    form_id: str,
    html_doc: str,
    period_key: str,
    prepared_by: str = "",
    phone: str = "",
    fields: dict | None = None,
    shift: dict | None = None,
    button_key: str = "",
) -> None:
    """زر يدوي لحفظ لقطة الطباعة في أرشيف التطبيق الرسمي."""
    if not callable(_ARCHIVE_SAVER):
        return
    key = button_key or f"tak_arch_{form_id}_{period_key}"
    if st.button("📁 حفظ نسخة A4 في الأرشيف الرسمي", key=key, use_container_width=True):
        ok = push_takmeel_to_main_archive(
            form_id=form_id,
            html_doc=html_doc,
            period_key=period_key,
            prepared_by=prepared_by,
            phone=phone,
            fields=fields,
            shift=shift,
        )
        if ok:
            st.success("تم حفظ/تحديث لقطة التكميل في الأرشيف الرسمي (بدون تكرار لنفس الفترة).")
        else:
            st.warning("تعذّر الحفظ في الأرشيف الرسمي — تأكد من تسجيل الجهاز ثم أعد المحاولة.")


# ---------- تواريخ ----------
def _today_ksa() -> date:
    return datetime.now(KSA_TZ).date()


def _now_ksa() -> datetime:
    return datetime.now(KSA_TZ)


def _kuwaiti_hijri(g: date) -> tuple[int, int, int]:
    """تحويل تقريبي إلى هجري (خوارزمية كويتية شائعة) — احتياطي عند غياب hijridate."""
    jd = (
        int((1461 * (g.year + 4800 + (g.month - 14) // 12)) / 4)
        + int((367 * (g.month - 2 - 12 * ((g.month - 14) // 12))) / 12)
        - int((3 * ((g.year + 4900 + (g.month - 14) // 12) // 100)) / 4)
        + g.day
        - 32075
    )
    l = jd - 1948440 + 10632
    n = int((l - 1) / 10631)
    l = l - 10631 * n + 354
    j = int((10985 - l) / 5316) * int((50 * l) / 17719) + int(l / 5670) * int((43 * l) / 15238)
    l = l - int((30 - j) / 15) * int((17719 * j) / 50) - int(j / 16) * int((15238 * j) / 43) + 29
    m = int((24 * l) / 709)
    d = l - int((709 * m) / 24)
    y = 30 * n + j - 30
    return y, m, d


def _umm_al_qura_hijri(g: date) -> tuple[int, int, int]:
    """تقويم أم القرى الرسمي عبر hijridate إن توفرت، وإلا البديل الكويتي."""
    try:
        from hijridate import Gregorian

        h = Gregorian(g.year, g.month, g.day).to_hijri()
        return int(h.year), int(h.month), int(h.day)
    except Exception:
        return _kuwaiti_hijri(g)


def date_bundle(d: date | None = None, hijri_override: str | None = None) -> dict:
    d = d or _today_ksa()
    hy, hm, hd = _umm_al_qura_hijri(d)
    auto_h = f"{hy}/{hm:02d}/{hd:02d}"
    override = str(hijri_override or "").strip()
    return {
        "g_iso": d.isoformat(),
        "g_display": d.strftime("%Y/%m/%d"),
        "h_display": override or auto_h,
        "h_auto": auto_h,
        "weekday_ar": AR_DAYS[d.weekday()],
        "month_ar": AR_MONTHS[d.month],
        "year": d.year,
        "month": d.month,
        "month_key": f"{d.year}-{d.month:02d}",
    }


def _counts_monthly_status(status: str) -> bool:
    s = str(status or "")
    if not s or "قبل 24" in s or s == HOSPITAL_STATUS[0]:
        return False
    return (
        "أكثر من 24" in s
        or "تجاوز 24" in s
        or "توفي بالمستشفى" in s
        or s == HOSPITAL_STATUS[1]
    )


def _is_excluded_driver_party(val: str) -> bool:
    v = str(val or "").strip()
    if not v:
        return False
    if "بدون سائق" in v:
        return True
    if v in ("مجهول", "هروب", "مجهول / هروب"):
        return True
    if "مجهول" in v and "ذكر" not in v and "أنثى" not in v and "انثى" not in v:
        if "سعودي" not in v.replace("غير سعودي", ""):
            return True
    return False


def _split_count(total: int, slots: list[str]) -> dict[str, int]:
    if total <= 0 or not slots:
        return {}
    if len(slots) == 1:
        return {slots[0]: total}
    a = total // 2
    b = total - a
    return {slots[0]: a, slots[1]: b}


def _driver_counts_from_accident(row: dict) -> tuple[int, int, int, int]:
    """يرجع (ذكور، إناث، سعودي، غير سعودي) مع استبعاد المجهول وبدون سائق."""
    g_val = str(row.get("gender") or "")
    n_val = str(row.get("nationality") or "")
    if _is_excluded_driver_party(g_val) or _is_excluded_driver_party(n_val):
        return 0, 0, 0, 0
    has_m = "ذكر" in g_val
    has_f = ("أنثى" in g_val) or ("انثى" in g_val)
    has_ns = "غير سعودي" in n_val
    has_sa = "سعودي" in n_val.replace("غير سعودي", "")
    g_slots = (["m"] if has_m else []) + (["f"] if has_f else [])
    n_slots = (["sa"] if has_sa else []) + (["ns"] if has_ns else [])
    if not g_slots and not n_slots:
        return 0, 0, 0, 0
    n = _i(row.get("drivers_count"), 0)
    if n <= 0:
        n = max(len(g_slots) or 0, len(n_slots) or 0, 1)
    g_total = n
    n_total = n
    if ("مجهول" in g_val or "هروب" in g_val) and g_slots:
        g_total = max(len(g_slots), n - 1)
    if ("مجهول" in n_val or "هروب" in n_val) and n_slots:
        n_total = max(len(n_slots), n - 1)
    if "مجهول" not in g_val and "هروب" not in g_val and "مجهول" not in n_val and "هروب" not in n_val:
        g_total = n_total = n
    g_map = _split_count(g_total, g_slots)
    n_map = _split_count(n_total, n_slots)
    return g_map.get("m", 0), g_map.get("f", 0), n_map.get("sa", 0), n_map.get("ns", 0)


def _preserve_day_meta(g_date: str, payload: dict) -> dict:
    existing = load_daily_summary(g_date)
    out = dict(payload)
    for key in DAY_META_KEYS:
        if key not in out and key in existing:
            out[key] = existing.get(key)
    return out


def _save_day_meta_fields(g_date: str, **fields) -> None:
    data = load_daily_summary(g_date)
    changed = False
    for key, value in fields.items():
        if data.get(key) != value:
            data[key] = value
            changed = True
    if changed:
        save_daily_summary(g_date, data)


def _i(v, default=0) -> int:
    if v is None or v == "":
        raw = default
    else:
        raw = v
    try:
        text = str(raw).strip()
        if text in ("", "None"):
            return int(default)
        return int(text)
    except Exception:
        return default


# ---------- قاعدة البيانات ----------
def init_takmeel_db() -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS daily_summary (
                g_date TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS accidents_daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                g_date TEXT NOT NULL,
                row_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS violations_daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                g_date TEXT NOT NULL,
                row_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS injured_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month_key TEXT NOT NULL,
                incident_no TEXT,
                name TEXT,
                accident_date TEXT,
                place TEXT,
                place_type TEXT,
                registry_no TEXT,
                gender TEXT,
                nationality TEXT,
                age_group TEXT,
                coverage TEXT,
                hospital_status TEXT,
                source_day TEXT,
                active INTEGER DEFAULT 1,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS monthly_meta (
                month_key TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS positive_tox_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month_key TEXT NOT NULL,
                incident_no TEXT,
                case_date TEXT,
                result_status TEXT DEFAULT 'إيجابية',
                cases_count INTEGER DEFAULT 1,
                drugs_detail TEXT DEFAULT '0',
                alcohol_detail TEXT DEFAULT '0',
                combined_class TEXT DEFAULT '0',
                analysis_code TEXT,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS positive_tox_summary (
                month_key TEXT PRIMARY KEY,
                drugs_neg INTEGER DEFAULT 0,
                drugs_pos INTEGER DEFAULT 0,
                drugs_total INTEGER DEFAULT 0,
                alcohol_neg INTEGER DEFAULT 0,
                alcohol_pos INTEGER DEFAULT 0,
                alcohol_total INTEGER DEFAULT 0,
                prepared_by TEXT,
                phone TEXT,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _now() -> str:
    return _now_ksa().strftime("%Y-%m-%d %H:%M:%S")


def save_daily_summary(g_date: str, payload: dict) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "INSERT INTO daily_summary(g_date, payload_json, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(g_date) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
            (g_date, json.dumps(payload, ensure_ascii=False), _now()),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def load_daily_summary(g_date: str) -> dict:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        row = conn.execute("SELECT payload_json FROM daily_summary WHERE g_date=?", (g_date,)).fetchone()
        return json.loads(row[0]) if row else {}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


_TAK_DIGIT_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_tak_number(value) -> str:
    """حوّل الأرقام العربية والهندية إلى إنجليزية ثم أزل الفراغات."""
    return str(value or "").strip().translate(_TAK_DIGIT_MAP)


def _clean_daily_row(row: dict | None) -> dict:
    out = dict(row or {})
    out.pop("_id", None)
    out.pop("id", None)
    for key in ("incident_no", "road_no", "violation_no"):
        if key in out:
            out[key] = normalize_tak_number(out.get(key))
    return out


def _accident_dedupe_key(row: dict) -> str:
    incident_no = normalize_tak_number((row or {}).get("incident_no"))
    if incident_no:
        return "inc:" + incident_no
    payload = _clean_daily_row(row)
    return "row:" + json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _violation_dedupe_keys(row: dict) -> tuple[str, str]:
    violation_no = normalize_tak_number((row or {}).get("violation_no"))
    triple = "|".join(
        (
            normalize_tak_number((row or {}).get("incident_no")),
            violation_no,
            str((row or {}).get("violation_type") or "").strip(),
        )
    )
    return (("vno:" + violation_no) if violation_no else ""), ("triple:" + triple)


def deduplicate_rows(rows: list[dict] | None, *, kind: str) -> list[dict]:
    """أبقِ أول ظهور لكل سجل، واحذف النسخ المكررة مع الحفاظ على ترتيبها الأصلي."""
    kept: list[dict] = []
    seen: set[str] = set()
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if kind == "violation":
            keys = [key for key in _violation_dedupe_keys(row) if key and not key.endswith(":")]
            if any(key in seen for key in keys):
                continue
            seen.update(keys)
        else:
            key = _accident_dedupe_key(row)
            if key in seen:
                continue
            seen.add(key)
        kept.append(row)
    return kept


def _load_daily_rows(table: str, g_date: str) -> list[dict]:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        rows = conn.execute(
            f"SELECT id, row_json FROM {table} WHERE g_date=? ORDER BY id",
            (g_date,),
        ).fetchall()
        out = []
        for rid, payload in rows:
            try:
                item = json.loads(payload)
            except Exception:
                continue
            if not isinstance(item, dict):
                continue
            item["_id"] = rid
            out.append(item)
        return out
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _purge_duplicate_daily_rows(table: str, g_date: str, kind: str) -> list[dict]:
    """احذف النسخ المكررة من قاعدة اليوم وأبقِ السجل الأصلي صاحب أصغر معرّف."""
    rows = _load_daily_rows(table, g_date)
    kept = deduplicate_rows(rows, kind=kind)
    keep_ids = {int(row["_id"]) for row in kept if row.get("_id") is not None}
    drop_ids = [int(row["_id"]) for row in rows if row.get("_id") is not None and int(row["_id"]) not in keep_ids]
    if drop_ids:
        conn = None
        try:
            conn = sqlite3.connect(TAKMEEL_DB)
            conn.executemany(f"DELETE FROM {table} WHERE id=?", [(rid,) for rid in drop_ids])
            conn.commit()
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return kept


def _accident_number_taken(g_date: str, incident_no: str, *, exclude_id: int | None = None) -> bool:
    needle = normalize_tak_number(incident_no)
    if not needle:
        return False
    for row in _load_daily_rows("accidents_daily", g_date):
        if exclude_id is not None and int(row.get("_id") or 0) == int(exclude_id):
            continue
        if normalize_tak_number(row.get("incident_no")) == needle:
            return True
    return False


def _violation_conflict(g_date: str, row: dict, *, exclude_id: int | None = None) -> str:
    violation_no = normalize_tak_number(row.get("violation_no"))
    triple = _violation_dedupe_keys(row)[1]
    for existing in _load_daily_rows("violations_daily", g_date):
        if exclude_id is not None and int(existing.get("_id") or 0) == int(exclude_id):
            continue
        existing_no = normalize_tak_number(existing.get("violation_no"))
        if violation_no and existing_no == violation_no:
            return f"رقم المخالفة {violation_no} مسجّل مسبقاً، ولم يُضف سطر مكرر."
        if _violation_dedupe_keys(existing)[1] == triple:
            return "هذا السطر مطابق لمخالفة محفوظة مسبقاً، ولم يُضف سطر مكرر."
    return ""


def list_accidents(g_date: str) -> list[dict]:
    return _purge_duplicate_daily_rows("accidents_daily", g_date, "accident")


def add_accident(g_date: str, row: dict) -> tuple[bool, str]:
    clean = _clean_daily_row(row)
    incident_no = normalize_tak_number(clean.get("incident_no"))
    clean["incident_no"] = incident_no
    if not incident_no:
        return False, "أدخل رقم الحادث قبل الحفظ."
    if _accident_number_taken(g_date, incident_no):
        return False, f"رقم الحادث {incident_no} مسجّل مسبقاً في هذا البيان، ولم يُضف سطر مكرر."
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "INSERT INTO accidents_daily(g_date, row_json, created_at) VALUES(?,?,?)",
            (g_date, json.dumps(clean, ensure_ascii=False), _now()),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def delete_accident(row_id: int) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute("DELETE FROM accidents_daily WHERE id=?", (row_id,))
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def update_accident(row_id: int, row: dict) -> tuple[bool, str]:
    clean = _clean_daily_row(row)
    incident_no = normalize_tak_number(clean.get("incident_no"))
    clean["incident_no"] = incident_no
    if not incident_no:
        return False, "أدخل رقم الحادث قبل حفظ التعديل."
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        found = conn.execute("SELECT g_date FROM accidents_daily WHERE id=?", (row_id,)).fetchone()
        if not found:
            return False, "تعذر العثور على سجل الحادث الأصلي."
        if _accident_number_taken(str(found[0]), incident_no, exclude_id=int(row_id)):
            return False, f"رقم الحادث {incident_no} مستخدم في سطر آخر من هذا البيان."
        conn.execute(
            "UPDATE accidents_daily SET row_json=? WHERE id=?",
            (json.dumps(clean, ensure_ascii=False), row_id),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def list_violations(g_date: str) -> list[dict]:
    return _purge_duplicate_daily_rows("violations_daily", g_date, "violation")


def add_violation(g_date: str, row: dict) -> tuple[bool, str]:
    clean = _clean_daily_row(row)
    violation_no = normalize_tak_number(clean.get("violation_no"))
    clean["violation_no"] = violation_no
    clean["incident_no"] = normalize_tak_number(clean.get("incident_no"))
    if not violation_no:
        return False, "أدخل رقم المخالفة قبل الحفظ."
    conflict = _violation_conflict(g_date, clean)
    if conflict:
        return False, conflict
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "INSERT INTO violations_daily(g_date, row_json, created_at) VALUES(?,?,?)",
            (g_date, json.dumps(clean, ensure_ascii=False), _now()),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def delete_violation(row_id: int) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute("DELETE FROM violations_daily WHERE id=?", (row_id,))
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def update_violation(row_id: int, row: dict) -> tuple[bool, str]:
    clean = _clean_daily_row(row)
    violation_no = normalize_tak_number(clean.get("violation_no"))
    clean["violation_no"] = violation_no
    clean["incident_no"] = normalize_tak_number(clean.get("incident_no"))
    if not violation_no:
        return False, "أدخل رقم المخالفة قبل حفظ التعديل."
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        found = conn.execute("SELECT g_date FROM violations_daily WHERE id=?", (row_id,)).fetchone()
        if not found:
            return False, "تعذر العثور على سجل المخالفة الأصلي."
        conflict = _violation_conflict(str(found[0]), clean, exclude_id=int(row_id))
        if conflict:
            return False, conflict
        conn.execute(
            "UPDATE violations_daily SET row_json=? WHERE id=?",
            (json.dumps(clean, ensure_ascii=False), row_id),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def upsert_injured_from_daily(month_key: str, source_day: str, injured_list: list[dict]) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        keep_keys: set[tuple[str, str]] = set()
        for item in injured_list:
            if not item.get("name"):
                continue
            status = item.get("hospital_status") or HOSPITAL_STATUS[0]
            if item.get("hospitalize_24"):
                status = HOSPITAL_STATUS[1]
            inc_no = str(item.get("incident_no", "") or "")
            name = str(item.get("name", "") or "")
            keep_keys.add((inc_no, name))
            existing = conn.execute(
                "SELECT id FROM injured_cases WHERE month_key=? AND incident_no=? AND name=? AND source_day=?",
                (month_key, inc_no, name, source_day),
            ).fetchone()
            payload = (
                month_key,
                inc_no,
                name,
                item.get("accident_date", source_day),
                item.get("place", ""),
                item.get("place_type", "داخل المدينة"),
                item.get("registry_no", ""),
                item.get("gender", "ذكر"),
                item.get("nationality", "سعودي"),
                item.get("age_group", AGE_BUCKETS[1]),
                item.get("coverage", ""),
                status,
                source_day,
                1,
                _now(),
            )
            if existing:
                conn.execute(
                    """UPDATE injured_cases SET incident_no=?, name=?, accident_date=?, place=?, place_type=?,
                    registry_no=?, gender=?, nationality=?, age_group=?, coverage=?, hospital_status=?,
                    source_day=?, active=1, updated_at=? WHERE id=?""",
                    (
                        payload[1], payload[2], payload[3], payload[4], payload[5], payload[6],
                        payload[7], payload[8], payload[9], payload[10], payload[11], payload[12],
                        payload[14], existing[0],
                    ),
                )
            else:
                conn.execute(
                    """INSERT INTO injured_cases(
                        month_key, incident_no, name, accident_date, place, place_type, registry_no,
                        gender, nationality, age_group, coverage, hospital_status, source_day, active, updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    payload,
                )
        stale = conn.execute(
            "SELECT id, incident_no, name FROM injured_cases WHERE month_key=? AND source_day=? AND active=1",
            (month_key, source_day),
        ).fetchall()
        for row_id, inc_no, name in stale:
            if (str(inc_no or ""), str(name or "")) not in keep_keys:
                conn.execute(
                    "UPDATE injured_cases SET active=0, updated_at=? WHERE id=?",
                    (_now(), row_id),
                )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def list_injured(month_key: str, only_active: bool = True) -> list[dict]:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.row_factory = sqlite3.Row
        q = "SELECT * FROM injured_cases WHERE month_key=?"
        args: list = [month_key]
        if only_active:
            q += " AND active=1"
        q += " ORDER BY id"
        out = [dict(r) for r in conn.execute(q, args).fetchall()]
        return out
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def update_injured_status(case_id: int, status: str) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "UPDATE injured_cases SET hospital_status=?, updated_at=? WHERE id=?",
            (status, _now(), case_id),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def update_injured_case(case_id: int, item: dict) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            """UPDATE injured_cases SET incident_no=?, name=?, accident_date=?, place=?, place_type=?,
            registry_no=?, gender=?, nationality=?, age_group=?, coverage=?, hospital_status=?,
            updated_at=? WHERE id=?""",
            (
                item.get("incident_no", ""),
                item.get("name", ""),
                item.get("accident_date", ""),
                item.get("place", ""),
                item.get("place_type", "داخل المدينة"),
                item.get("registry_no", ""),
                item.get("gender", "ذكر"),
                item.get("nationality", "سعودي"),
                item.get("age_group", AGE_BUCKETS[1]),
                item.get("coverage", ""),
                item.get("hospital_status", HOSPITAL_STATUS[1]),
                _now(),
                case_id,
            ),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def delete_injured(case_id: int) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "UPDATE injured_cases SET active=0, updated_at=? WHERE id=?",
            (_now(), case_id),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def add_injured_manual(month_key: str, item: dict) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        inc_no = str(item.get("incident_no", "") or "")
        name = str(item.get("name", "") or "")
        source_day = str(item.get("source_day", "") or "manual")
        existing = conn.execute(
            "SELECT id FROM injured_cases WHERE month_key=? AND incident_no=? AND name=? AND source_day=? AND active=1",
            (month_key, inc_no, name, source_day),
        ).fetchone()
        payload = (
            month_key,
            inc_no,
            name,
            item.get("accident_date", ""),
            item.get("place", ""),
            item.get("place_type", "داخل المدينة"),
            item.get("registry_no", ""),
            item.get("gender", "ذكر"),
            item.get("nationality", "سعودي"),
            item.get("age_group", AGE_BUCKETS[1]),
            item.get("coverage", ""),
            item.get("hospital_status", HOSPITAL_STATUS[1]),
            source_day,
            1,
            _now(),
        )
        if existing:
            conn.execute(
                """UPDATE injured_cases SET accident_date=?, place=?, place_type=?, registry_no=?,
                gender=?, nationality=?, age_group=?, coverage=?, hospital_status=?, active=1, updated_at=?
                WHERE id=?""",
                (
                    payload[3], payload[4], payload[5], payload[6], payload[7], payload[8],
                    payload[9], payload[10], payload[11], payload[14], existing[0],
                ),
            )
        else:
            conn.execute(
                """INSERT INTO injured_cases(
                    month_key, incident_no, name, accident_date, place, place_type, registry_no,
                    gender, nationality, age_group, coverage, hospital_status, source_day, active, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                payload,
            )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def save_monthly_meta(month_key: str, payload: dict) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            "INSERT INTO monthly_meta(month_key, payload_json, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(month_key) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
            (month_key, json.dumps(payload, ensure_ascii=False), _now()),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def load_monthly_meta(month_key: str) -> dict:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        row = conn.execute("SELECT payload_json FROM monthly_meta WHERE month_key=?", (month_key,)).fetchone()
        return json.loads(row[0]) if row else {}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


TOX_COMBINED_OPTIONS = ["مخدر", "مسكر", "مخدر ومسكر", "0"]
TOX_CHOICE_PLACEHOLDER = "-- حدد الخيار بدقة --"
_TO_EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _tox_zero(value) -> bool:
    text = str(value if value is not None else "").strip()
    return (not text) or text in {"0", "٠", "-", "لا يوجد", "لا يوجد / 0", "لا يوجد / ٠"}


def _clean_positive_tox_row(row: dict | None) -> dict:
    src = dict(row or {})
    combined = str(src.get("combined_class") or "").strip()
    if combined not in TOX_COMBINED_OPTIONS:
        combined = "0"
    count = _i(src.get("cases_count"), 0)
    if count < 0:
        count = 0
    drugs_raw = src.get("drugs_detail")
    drugs = str(drugs_raw).strip() if drugs_raw not in (None, "") else "0"
    alcohol_raw = src.get("alcohol_detail")
    alcohol = str(alcohol_raw).strip() if alcohol_raw not in (None, "") else "0"
    return {
        "incident_no": normalize_tak_number(src.get("incident_no")),
        "case_date": str(src.get("case_date") or "").strip(),
        "result_status": str(src.get("result_status") or "").strip() or "إيجابية",
        "cases_count": count,
        "drugs_detail": drugs,
        "alcohol_detail": alcohol,
        "combined_class": combined,
        "analysis_code": str(src.get("analysis_code") or "").strip(),
    }


def list_positive_tox_cases(month_key: str) -> list[dict]:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        rows = conn.execute(
            """
            SELECT id, incident_no, case_date, result_status, cases_count,
                   drugs_detail, alcohol_detail, combined_class, analysis_code
            FROM positive_tox_cases
            WHERE month_key=?
            ORDER BY id
            """,
            (str(month_key or ""),),
        ).fetchall()
        out = []
        for rid, incident_no, case_date, result_status, cases_count, drugs_detail, alcohol_detail, combined_class, analysis_code in rows:
            item = _clean_positive_tox_row({
                "incident_no": incident_no,
                "case_date": case_date,
                "result_status": result_status,
                "cases_count": cases_count,
                "drugs_detail": drugs_detail,
                "alcohol_detail": alcohol_detail,
                "combined_class": combined_class,
                "analysis_code": analysis_code,
            })
            item["id"] = int(rid)
            out.append(item)
        return out
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def add_positive_tox_case(month_key: str, row: dict) -> tuple[bool, str]:
    clean = _clean_positive_tox_row(row)
    if not clean["incident_no"]:
        return False, "أدخل رقم الحادث قبل الحفظ."
    if clean["combined_class"] not in TOX_COMBINED_OPTIONS:
        return False, "حدد تصنيف مخدرات + مسكرات بدقة قبل الحفظ."
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            """
            INSERT INTO positive_tox_cases(
                month_key, incident_no, case_date, result_status, cases_count,
                drugs_detail, alcohol_detail, combined_class, analysis_code, updated_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(month_key or ""),
                clean["incident_no"],
                clean["case_date"],
                clean["result_status"],
                clean["cases_count"],
                clean["drugs_detail"],
                clean["alcohol_detail"],
                clean["combined_class"],
                clean["analysis_code"],
                _now(),
            ),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def update_positive_tox_case(row_id: int, row: dict) -> tuple[bool, str]:
    clean = _clean_positive_tox_row(row)
    if not clean["incident_no"]:
        return False, "أدخل رقم الحادث قبل حفظ التعديل."
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        found = conn.execute("SELECT id FROM positive_tox_cases WHERE id=?", (int(row_id),)).fetchone()
        if not found:
            return False, "تعذر العثور على الحالة الأصلية."
        conn.execute(
            """
            UPDATE positive_tox_cases
            SET incident_no=?, case_date=?, result_status=?, cases_count=?,
                drugs_detail=?, alcohol_detail=?, combined_class=?, analysis_code=?, updated_at=?
            WHERE id=?
            """,
            (
                clean["incident_no"],
                clean["case_date"],
                clean["result_status"],
                clean["cases_count"],
                clean["drugs_detail"],
                clean["alcohol_detail"],
                clean["combined_class"],
                clean["analysis_code"],
                _now(),
                int(row_id),
            ),
        )
        conn.commit()
        return True, ""
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def delete_positive_tox_case(row_id: int) -> None:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute("DELETE FROM positive_tox_cases WHERE id=?", (int(row_id),))
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _tox_case_is_drug(row: dict) -> bool:
    cls = str((row or {}).get("combined_class") or "")
    return cls in {"مخدر", "مخدر ومسكر"} or not _tox_zero((row or {}).get("drugs_detail"))


def _tox_case_is_alcohol(row: dict) -> bool:
    cls = str((row or {}).get("combined_class") or "")
    return cls in {"مسكر", "مخدر ومسكر"} or not _tox_zero((row or {}).get("alcohol_detail"))


def compute_positive_tox_auto(cases: list[dict] | None) -> dict:
    drugs_pos = 0
    alcohol_pos = 0
    for row in cases or []:
        count = _i((row or {}).get("cases_count"), 0)
        if count < 0:
            count = 0
        if _tox_case_is_drug(row):
            drugs_pos += count
        if _tox_case_is_alcohol(row):
            alcohol_pos += count
    return {"drugs_pos": drugs_pos, "alcohol_pos": alcohol_pos}


def load_positive_tox_summary(month_key: str) -> dict:
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        row = conn.execute(
            """
            SELECT drugs_neg, drugs_pos, drugs_total, alcohol_neg, alcohol_pos, alcohol_total,
                   prepared_by, phone
            FROM positive_tox_summary WHERE month_key=?
            """,
            (str(month_key or ""),),
        ).fetchone()
        if not row:
            return {}
        return {
            "drugs_neg": _i(row[0]),
            "drugs_pos": _i(row[1]),
            "drugs_total": _i(row[2]),
            "alcohol_neg": _i(row[3]),
            "alcohol_pos": _i(row[4]),
            "alcohol_total": _i(row[5]),
            "prepared_by": str(row[6] or ""),
            "phone": str(row[7] or ""),
        }
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def save_positive_tox_summary(month_key: str, payload: dict) -> None:
    data = dict(payload or {})
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute(
            """
            INSERT INTO positive_tox_summary(
                month_key, drugs_neg, drugs_pos, drugs_total,
                alcohol_neg, alcohol_pos, alcohol_total, prepared_by, phone, updated_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(month_key) DO UPDATE SET
                drugs_neg=excluded.drugs_neg,
                drugs_pos=excluded.drugs_pos,
                drugs_total=excluded.drugs_total,
                alcohol_neg=excluded.alcohol_neg,
                alcohol_pos=excluded.alcohol_pos,
                alcohol_total=excluded.alcohol_total,
                prepared_by=excluded.prepared_by,
                phone=excluded.phone,
                updated_at=excluded.updated_at
            """,
            (
                str(month_key or ""),
                _i(data.get("drugs_neg")),
                _i(data.get("drugs_pos")),
                _i(data.get("drugs_total")),
                _i(data.get("alcohol_neg")),
                _i(data.get("alcohol_pos")),
                _i(data.get("alcohol_total")),
                str(data.get("prepared_by") or ""),
                str(data.get("phone") or ""),
                _now(),
            ),
        )
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def resolve_positive_tox_summary(month_key: str, cases: list[dict] | None = None) -> dict:
    saved = load_positive_tox_summary(month_key)
    auto = compute_positive_tox_auto(cases if cases is not None else list_positive_tox_cases(month_key))
    drugs_neg = _i(saved.get("drugs_neg"))
    alcohol_neg = _i(saved.get("alcohol_neg"))
    drugs_pos = _i(saved.get("drugs_pos"), auto["drugs_pos"]) if saved else auto["drugs_pos"]
    alcohol_pos = _i(saved.get("alcohol_pos"), auto["alcohol_pos"]) if saved else auto["alcohol_pos"]
    drugs_total = _i(saved.get("drugs_total"), drugs_neg + drugs_pos) if saved else (drugs_neg + drugs_pos)
    alcohol_total = _i(saved.get("alcohol_total"), alcohol_neg + alcohol_pos) if saved else (alcohol_neg + alcohol_pos)
    return {
        "drugs_neg": drugs_neg,
        "drugs_pos": drugs_pos,
        "drugs_total": drugs_total,
        "alcohol_neg": alcohol_neg,
        "alcohol_pos": alcohol_pos,
        "alcohol_total": alcohol_total,
        "prepared_by": str(saved.get("prepared_by") or ""),
        "phone": str(saved.get("phone") or ""),
        "auto_drugs_pos": auto["drugs_pos"],
        "auto_alcohol_pos": auto["alcohol_pos"],
    }


def clear_month_data(month_key: str) -> None:
    prefix = f"{month_key}%"
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute("UPDATE injured_cases SET active=0, updated_at=? WHERE month_key=?", (_now(), month_key))
        conn.execute("DELETE FROM monthly_meta WHERE month_key=?", (month_key,))
        conn.execute("DELETE FROM daily_summary WHERE g_date LIKE ?", (prefix,))
        conn.execute("DELETE FROM accidents_daily WHERE g_date LIKE ?", (prefix,))
        conn.execute("DELETE FROM violations_daily WHERE g_date LIKE ?", (prefix,))
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def export_month_backup(month_key: str) -> dict:
    year, month = month_key.split("-")
    prefix = f"{year}-{month}"
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        days = conn.execute(
            "SELECT g_date, payload_json FROM daily_summary WHERE g_date LIKE ?", (f"{prefix}%",)
        ).fetchall()
        accidents = conn.execute(
            "SELECT g_date, row_json FROM accidents_daily WHERE g_date LIKE ?", (f"{prefix}%",)
        ).fetchall()
        viols = conn.execute(
            "SELECT g_date, row_json FROM violations_daily WHERE g_date LIKE ?", (f"{prefix}%",)
        ).fetchall()
        return {
            "month_key": month_key,
            "exported_at": _now(),
            "daily_summary": {d: json.loads(p) for d, p in days},
            "accidents": [{"g_date": d, **json.loads(p)} for d, p in accidents],
            "violations": [{"g_date": d, **json.loads(p)} for d, p in viols],
            "injured_cases": list_injured(month_key, only_active=False),
            "monthly_meta": load_monthly_meta(month_key),
        }
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def import_month_backup(data: dict) -> None:
    month_key = data.get("month_key") or ""
    if not month_key:
        raise ValueError("النسخة الاحتياطية بلا مفتاح شهر")
    prefix = f"{month_key}%"
    conn = None
    try:
        conn = sqlite3.connect(TAKMEEL_DB)
        conn.execute("DELETE FROM accidents_daily WHERE g_date LIKE ?", (prefix,))
        conn.execute("DELETE FROM violations_daily WHERE g_date LIKE ?", (prefix,))
        conn.execute("DELETE FROM injured_cases WHERE month_key=?", (month_key,))
        conn.execute("DELETE FROM daily_summary WHERE g_date LIKE ?", (prefix,))
        conn.execute("DELETE FROM monthly_meta WHERE month_key=?", (month_key,))
        conn.commit()
        for g_date, payload in (data.get("daily_summary") or {}).items():
            save_daily_summary(g_date, payload)
        for row in data.get("accidents") or []:
            row = dict(row)
            g_date = row.pop("g_date", None)
            row.pop("_id", None)
            row.pop("id", None)
            if g_date:
                add_accident(g_date, row)
        for row in data.get("violations") or []:
            row = dict(row)
            g_date = row.pop("g_date", None)
            row.pop("_id", None)
            row.pop("id", None)
            if g_date:
                add_violation(g_date, row)
        for item in data.get("injured_cases") or []:
            item = dict(item)
            item.pop("id", None)
            add_injured_manual(month_key, item)
        if data.get("monthly_meta"):
            save_monthly_meta(month_key, data["monthly_meta"])
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def compute_monthly_stats(cases: list[dict]) -> dict:
    approved = [c for c in cases if _counts_monthly_status(str(c.get("hospital_status") or ""))]
    incidents = set()
    place_inc = {"داخل المدينة": set(), "خارج المدينة": set()}
    place_p = {"داخل المدينة": 0, "خارج المدينة": 0}
    gender = {"ذكر": 0, "أنثى": 0}
    nation = {"سعودي": 0, "غير سعودي": 0, "مجهول": 0}
    ages = {k: 0 for k in AGE_BUCKETS}
    for c in approved:
        inc = str(c.get("incident_no") or "").strip() or f"id-{c.get('id')}"
        pt = c.get("place_type") or "داخل المدينة"
        if pt not in place_inc:
            pt = "داخل المدينة"
        place_inc[pt].add(inc)
        incidents.add(inc)
        place_p[pt] = place_p.get(pt, 0) + 1
        g = c.get("gender") or "ذكر"
        if g in gender:
            gender[g] += 1
        n = str(c.get("nationality") or "سعودي").strip()
        if n in ("غير معروف", "مجهول / هروب", "هروب"):
            n = "مجهول"
        if n in nation:
            nation[n] += 1
        elif n:
            nation["مجهول"] += 1
        ag = _normalize_age_bucket(c.get("age_group") or AGE_BUCKETS[1])
        if ag in ages:
            ages[ag] += 1
    return {
        "accidents_in": len(place_inc["داخل المدينة"]),
        "accidents_out": len(place_inc["خارج المدينة"]),
        "accidents_total": len(incidents),
        "injured_in": place_p["داخل المدينة"],
        "injured_out": place_p["خارج المدينة"],
        "injured_total": len(approved),
        "male": gender.get("ذكر", 0),
        "female": gender.get("أنثى", 0),
        "saudi": nation.get("سعودي", 0),
        "nonsaudi": nation.get("غير سعودي", 0),
        "unknown": nation.get("مجهول", 0),
        "ages": ages,
        "approved_count": len(approved),
    }


# ---------- طباعة A4 ----------
_FONT_STACK = '"Cairo","Tajawal","Segoe UI",Tahoma,Arial,sans-serif'
_FONT_IMPORT = "@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700;800;900&family=Tajawal:wght@500;600;700;800;900&display=swap');"


def _zoom_script() -> str:
    return _kps.studio_js()


def _logo_img(logo_b64: str, h: int = 48) -> str:
    if logo_b64:
        return (
            f"<img class='logo-img' src='data:image/png;base64,{logo_b64}' "
            f"alt='شعار المرور' style='height:{h}px;width:auto;max-width:100%;"
            f"object-fit:contain;-webkit-print-color-adjust:exact;print-color-adjust:exact;' />"
        )
    return "<div style='font-size:12px;font-weight:800;color:#000000;'>الإدارة العامة للمرور</div>"


def _force_open_empty_cells(html_str: str, box_h: int = 21) -> str:
    box = (
        f'<div style="display:block!important;height:{box_h}px!important;'
        f'min-height:{box_h}px!important;line-height:{box_h}px!important;">&nbsp;</div>'
    )
    return re.sub(
        r'(<td(?![^>]*colspan\s*=\s*["\']?10)[^>]*>)\s*(?:&nbsp;|\u00a0)?\s*(</td>)',
        rf"\1{box}\2",
        html_str,
        flags=re.IGNORECASE,
    )


def _print_shell(title: str, body: str, logo_b64: str) -> str:
    body = _force_open_empty_cells(body, box_h=34)
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=794">
<meta name="format-detection" content="telephone=no">
<title>{html.escape(title)}</title>
<style>
{_FONT_IMPORT}
*,*::before,*::after{{box-sizing:border-box;font-family:{_FONT_STACK}!important}}
html,body{{direction:rtl;margin:0;padding:10px;background:#DDE5DF;color:#e2e8f0}}
.kh-studio{{background:#DDE5DF;border:1px solid #C5D1C8;border-radius:14px;padding:18px;box-sizing:border-box}}
{_kps.studio_css()}
.zoom-bar{{display:none}}
table td,table th,.a4 td,.a4 th{{white-space:normal!important;word-break:normal!important;overflow-wrap:break-word!important;overflow:visible!important}}
/* ورقة التكميل (حوادث/مخالفات/شهري): ترتيب من الأعلى دون فجوة تحت الترويسة */
.a4,.a4.takmeel-sheet,#a4Sheet.takmeel-sheet{{
  width:100%!important;max-width:794px;margin:0 auto;background:#FFFFFF!important;color:#000000!important;
  display:flex!important;flex-direction:column!important;justify-content:flex-start!important;
  min-height:277mm!important;height:auto!important;max-height:278mm!important;overflow:visible!important;
  padding:7px 9px 9px 9px!important;direction:rtl;box-sizing:border-box!important;
  border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
  border-radius:0!important;box-shadow:0 10px 30px rgba(6,78,59,0.12);
}}
.a4,.a4 *{{color:#000000!important;opacity:1!important}}
.a4 .txt-red,.a4 .note-red{{color:#c00000!important}}
table{{width:100%;max-width:100%;border-collapse:collapse;margin:0;table-layout:fixed;box-sizing:border-box;height:auto!important;flex:0 0 auto!important}}
th,td{{border:1.4px solid #000000!important;text-align:center;vertical-align:middle!important;font-size:13px!important;line-height:1.3!important;font-weight:600!important;overflow:visible!important}}
thead tr,th{{height:36px!important;max-height:38px!important;min-height:36px!important;padding:6px 5px!important;vertical-align:middle!important;background:#d9ead3;font-size:12.5px!important;font-weight:800!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
tbody td,td{{height:34px!important;max-height:34px!important;min-height:34px!important;padding:4px 5px!important;vertical-align:middle!important;font-size:13px!important;font-weight:600!important}}
.lbl{{background:#f4f7f6;font-size:12.5px!important;font-weight:700!important;text-align:right;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.hdr{{display:grid;grid-template-columns:1fr 2.2fr 1fr;align-items:center;gap:6px;margin:0 0 10px 0!important;border-bottom:2px solid #065F46;padding-bottom:4px;width:100%;max-width:100%;box-sizing:border-box;flex:0 0 auto!important}}
.hdr-title{{text-align:center;font-size:16px;font-weight:700!important;line-height:1.4}}
.logo-img{{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
.note-red{{color:#c00000!important;font-size:12.5px;font-weight:700;margin-top:6px}}
.takmeel-fill-tbl,#a4Sheet.takmeel-sheet table,.a4.takmeel-sheet table,#a4Sheet.takmeel-sheet .takmeel-fill-tbl,.a4.takmeel-sheet .takmeel-fill-tbl{{flex:0 0 auto!important;margin:0!important;margin-top:0!important;width:100%!important;height:auto!important;max-height:none!important}}
.takmeel-fill-tbl thead tr,.takmeel-fill-tbl th,#a4Sheet.takmeel-sheet thead tr,#a4Sheet.takmeel-sheet th,.a4.takmeel-sheet thead tr,.a4.takmeel-sheet th{{height:36px!important;max-height:38px!important;min-height:36px!important;padding:6px 5px!important;font-weight:800!important;vertical-align:middle!important}}
.takmeel-fill-tbl tbody td,.takmeel-fill-tbl td,#a4Sheet.takmeel-sheet tbody td,#a4Sheet.takmeel-sheet td,.a4.takmeel-sheet tbody td,.a4.takmeel-sheet td{{height:34px!important;max-height:34px!important;min-height:34px!important;padding:4px 5px!important;vertical-align:middle!important}}
.takmeel-main,#a4Sheet.takmeel-sheet .takmeel-main{{flex:0 0 auto!important;display:block!important;height:auto!important;margin:0!important}}
.foot{{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:auto!important;flex:0 0 auto!important;padding:6px 12px;font-size:13.5px;font-weight:600;width:100%;max-width:100%;box-sizing:border-box;border:1.2px solid #065F46;background:#F0FDF4;direction:rtl}}
.footer-meta{{margin-top:auto!important;flex:0 0 auto!important;width:100%;height:auto!important}}
/* متن رسمي متوازن إن وُجد في لقطات/معاينة التكميل — بلا تمدد لأسطر المخاطبة القصيرة */
.legal-addr{{direction:rtl;text-align:center!important;text-align-last:center!important;line-height:1.35;word-spacing:normal;font-size:13.5px;font-weight:500}}
.legal-salam{{direction:rtl;text-align:right!important;text-align-last:right!important;line-height:1.35;word-spacing:normal;font-size:13.5px;font-weight:500}}
.legal-letter-body,.legal-prose{{direction:rtl;text-align:justify!important;text-justify:inter-word;text-align-last:right!important;line-height:1.75;word-spacing:normal;overflow-wrap:break-word;white-space:normal;font-size:13.5px!important;font-weight:500!important}}
.a4-monthly{{display:flex!important;flex-direction:column!important;flex:1 1 auto!important;min-height:0;width:100%;box-sizing:border-box}}
.a4-monthly .hdr-title{{font-size:15px}}
.a4-monthly table{{height:auto!important;flex:0 0 auto!important}}
.a4-monthly thead tr,.a4-monthly th{{height:36px!important;max-height:38px!important;padding:6px 5px!important;font-size:12.5px!important;font-weight:800!important;vertical-align:middle!important}}
.a4-monthly tbody td,.a4-monthly td{{height:34px!important;max-height:34px!important;padding:4px 5px!important;font-size:13px!important;font-weight:600!important;vertical-align:middle!important}}
.a4-monthly table td.kh-nowrap,.a4-monthly table th.kh-nowrap{{white-space:nowrap!important;overflow-wrap:normal!important;word-break:keep-all!important}}
@media print{{
  @page{{size:A4 portrait;margin:5mm}}
  html,body{{margin:0!important;padding:0!important;width:100%!important;height:auto!important;min-height:0!important;background:#fff!important;overflow:visible!important;-webkit-text-size-adjust:100%!important;text-size-adjust:100%!important;-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
  .no-print,.zoom-bar,.kh-studio-bar,#kh-preview-viewport,.kh-preview-viewport{{display:none!important}}
  #kh-preview-sizer,#kh-preview-paper{{display:block!important;position:static!important;transform:none!important;width:100%!important;height:auto!important;overflow:visible!important;box-shadow:none!important}}
  .a4,.a4.takmeel-sheet,#a4Sheet.takmeel-sheet{{
    display:flex!important;flex-direction:column!important;justify-content:flex-start!important;
    width:100%!important;max-width:100%!important;min-width:0!important;
    height:auto!important;min-height:277mm!important;max-height:278mm!important;overflow:visible!important;
    margin:0!important;padding:7px 9px 9px 9px!important;box-shadow:none!important;transform:none!important;
    box-sizing:border-box!important;page-break-inside:avoid!important;page-break-after:avoid!important;break-inside:avoid!important;
    border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
    background:#FFFFFF!important;-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important;
  }}
  .hdr{{margin:0 0 10px 0!important;flex:0 0 auto!important}}
  table,.takmeel-fill-tbl,.takmeel-main{{flex:0 0 auto!important;height:auto!important;margin:0!important}}
  .foot,.footer-meta{{margin-top:auto!important;flex:0 0 auto!important}}
  .a4-monthly{{display:flex!important;flex-direction:column!important;flex:1 1 auto!important;padding:0!important}}
  table,.foot,.footer-meta{{page-break-inside:avoid!important;break-inside:avoid!important;width:100%!important;max-width:100%!important}}
  thead tr,th{{height:36px!important;max-height:38px!important;min-height:36px!important;font-size:12.5px!important;font-weight:800!important;background:#d9ead3!important;padding:6px 5px!important;vertical-align:middle!important;border:1.4px solid #000000!important}}
  tbody td,td{{height:34px!important;max-height:34px!important;min-height:34px!important;font-size:13px!important;font-weight:600!important;padding:4px 5px!important;line-height:1.3!important;vertical-align:middle!important;border:1.4px solid #000000!important}}
  .lbl{{background:#f4f7f6!important;font-size:12.5px!important;font-weight:700!important}}
  .bg-green{{background:#d9ead3!important}}
  .bg-blue{{background:#dce6f1!important}}
  .bg-peach{{background:#fbe4d5!important}}
  .txt-red,.note-red{{color:#c00000!important}}
  .hdr-title{{font-size:13px!important}}
  .logo-img{{display:inline-block!important;visibility:visible!important}}
  .legal-addr{{text-align:center!important;text-align-last:center!important;word-spacing:normal!important;font-size:13.5px!important;font-weight:500!important}}
  .legal-salam{{text-align:right!important;text-align-last:right!important;word-spacing:normal!important;font-size:13.5px!important;font-weight:500!important}}
  .legal-letter-body,.legal-prose{{text-align:justify!important;text-align-last:right!important;line-height:1.75!important;word-spacing:normal!important;overflow-wrap:break-word!important;font-size:13.5px!important;font-weight:500!important}}
}}
</style></head><body>
<div class="kh-studio">
{_kps.wrap_preview_html(f'<div class="a4 takmeel-sheet has-photos" id="a4Sheet">{body}</div>', include_bar=True)}
</div>
{_zoom_script()}
</body></html>"""
    return doc


def _waqoat_cell(v) -> str:
    return html.escape(str(v if v is not None and str(v) != "" else "0"))


def _cell_text(v) -> str:
    """محتوى خلية؛ القيم الفارغة تُترك لـ _force_open_empty_cells لحقن صندوق الارتفاع."""
    if v is None:
        return ""
    s = str(v).strip() if isinstance(v, str) else str(v)
    if s == "":
        return ""
    return html.escape(s)


def _person_row_blank(item: dict | None) -> bool:
    item = item or {}
    return not any(
        str(item.get(k) or "").strip()
        for k in ("name", "incident_no", "registry_no", "place")
    )


def _waqoat_person_rows(items: list[dict], min_rows: int = 5) -> str:
    rows = []
    count = max(min_rows, len(items or []))
    for index in range(count):
        item = (items or [])[index] if index < len(items or []) else {}
        blank = _person_row_blank(item)
        male_txt = "" if blank else _cell_text(item.get("male") if item.get("male") not in (None, "") else "")
        female_txt = "" if blank else _cell_text(item.get("female") if item.get("female") not in (None, "") else "")
        rows.append(
            '<tr class="person-row">'
            f"<td colspan='2'>{_cell_text(item.get('name'))}</td>"
            f"<td colspan='2'>{_cell_text(item.get('incident_no'))}</td>"
            f"<td colspan='2'>{_cell_text(item.get('place'))}</td>"
            f"<td>{_cell_text(item.get('registry_no'))}</td>"
            f"<td>{_cell_text(item.get('coverage'))}</td>"
            f"<td>{male_txt}</td>"
            f"<td>{female_txt}</td>"
            "</tr>"
        )
    return "".join(rows)


def _waqoat_age_vals(ages: dict) -> tuple[list[int], int]:
    vals = [_i((ages or {}).get(k)) for k in AGE_KEYS]
    return vals, sum(vals)


def build_daily_incidents_a4(payload: dict, logo_b64: str) -> str:
    d = payload.get("dates") or date_bundle()
    day_name = d.get("weekday_ar") or "...."
    g_date = d.get("g_display") or "YYYY/MM/DD"
    h_date = d.get("h_display") or "YYYY/MM/DD"
    title_main = "الوقوعات اليومية لقسم مرور محافظة العارضة"
    title_sub = f"ليوم ({day_name}) الموافق {g_date} م — {h_date} هـ"
    title = f"{title_main} {title_sub}"
    p = payload
    c = p.get("causes") or {}
    age_drv, age_drv_sum = _waqoat_age_vals(p.get("age_drv") or {})
    age_inj, age_inj_sum = _waqoat_age_vals(p.get("age_inj") or {})
    age_dead, age_dead_sum = _waqoat_age_vals(p.get("age_dead") or {})

    acc_in, acc_out = _i(p.get("acc_in")), _i(p.get("acc_out"))
    inj_in, inj_out = _i(p.get("inj_in")), _i(p.get("inj_out"))
    dead_in, dead_out = _i(p.get("dead_in")), _i(p.get("dead_out"))
    viol_m, viol_f = _i(p.get("viol_m")), _i(p.get("viol_f"))
    detain_sa, detain_ns = _i(p.get("detain_sa")), _i(p.get("detain_ns"))

    sev_dmg_in, sev_dmg_out = _i(p.get("sev_dmg_in")), _i(p.get("sev_dmg_out"))
    sev_inj_in, sev_inj_out = _i(p.get("sev_inj_in")), _i(p.get("sev_inj_out"))
    sev_dead_in, sev_dead_out = _i(p.get("sev_dead_in")), _i(p.get("sev_dead_out"))

    drv_m, drv_f = _i(p.get("drv_m")), _i(p.get("drv_f"))
    p_inj_m, p_inj_f = _i(p.get("p_inj_m")), _i(p.get("p_inj_f"))
    p_dead_m, p_dead_f = _i(p.get("p_dead_m")), _i(p.get("p_dead_f"))
    drv_sa, drv_ns = _i(p.get("drv_sa")), _i(p.get("drv_ns"))
    p_inj_sa, p_inj_ns = _i(p.get("p_inj_sa")), _i(p.get("p_inj_ns"))
    p_dead_sa, p_dead_ns = _i(p.get("p_dead_sa")), _i(p.get("p_dead_ns"))

    cause_cells = "".join(
        f"<td>{_waqoat_cell(c.get(key, 0))}</td>" for key, _label in CAUSE_KEYS
    )
    prepared = html.escape(str(p.get("prepared_by") or ".........."))
    phone = html.escape(str(p.get("phone") or "................."))
    logo_r = _logo_img(logo_b64, 36)
    logo_l = _logo_img(logo_b64, 36)

    body = f"""
<table class="waqoat-grid">
  <colgroup>
    <col style="width:11.5%">
    <col style="width:11.5%">
    <col style="width:8.5%">
    <col style="width:8.5%">
    <col style="width:8.5%">
    <col style="width:8.5%">
    <col style="width:15.0%">
    <col style="width:9.0%">
    <col style="width:9.5%">
    <col style="width:9.5%">
  </colgroup>
  <tr class="waqoat-hdr-row">
    <td colspan="10" class="waqoat-hdr-cell">
      <div class="waqoat-hdr">
        <div class="waqoat-hdr-logo">{logo_r}</div>
        <div class="waqoat-hdr-text">
          <div class="waqoat-hdr-main">{html.escape(title_main)}</div>
          <div class="waqoat-hdr-sub">{html.escape(title_sub)}</div>
        </div>
        <div class="waqoat-hdr-logo">{logo_l}</div>
      </div>
    </td>
  </tr>
  <tr class="bg-green">
    <th colspan="2">عدد الحوادث المرورية</th>
    <th colspan="2">عدد الأشخاص المصابين</th>
    <th colspan="2">عدد الأشخاص المتوفين</th>
    <th colspan="2">عدد المخالفات</th>
    <th colspan="2">عدد المواقيف</th>
  </tr>
  <tr class="bg-blue">
    <th>داخل المدينه</th><th>خارج المدينه</th>
    <th>داخل المدينه</th><th>خارج المدينه</th>
    <th>داخل المدينه</th><th>خارج المدينه</th>
    <th>ذكور</th><th>اناث</th>
    <th>سعودي</th><th>غير سعودي</th>
  </tr>
  <tr>
    <td>{_waqoat_cell(acc_in)}</td><td>{_waqoat_cell(acc_out)}</td>
    <td>{_waqoat_cell(inj_in)}</td><td>{_waqoat_cell(inj_out)}</td>
    <td>{_waqoat_cell(dead_in)}</td><td>{_waqoat_cell(dead_out)}</td>
    <td>{_waqoat_cell(viol_m)}</td><td>{_waqoat_cell(viol_f)}</td>
    <td>{_waqoat_cell(detain_sa)}</td><td>{_waqoat_cell(detain_ns)}</td>
  </tr>
  <tr>
    <td colspan="2">{_waqoat_cell(acc_in + acc_out)}</td>
    <td colspan="2">{_waqoat_cell(inj_in + inj_out)}</td>
    <td colspan="2">{_waqoat_cell(dead_in + dead_out)}</td>
    <td colspan="2">{_waqoat_cell(viol_m + viol_f)}</td>
    <td colspan="2">{_waqoat_cell(detain_sa + detain_ns)}</td>
  </tr>
  <tr class="bg-green"><th colspan="10">اجمالي الحوادث حسب الجسامه</th></tr>
  <tr class="bg-green">
    <th colspan="3">عدد حوادث التلفيات</th>
    <th colspan="3">عدد حوادث الإصابات</th>
    <th colspan="4">عدد حوادث الوفيات</th>
  </tr>
  <tr class="bg-blue">
    <th>داخل المدينة</th><th>خارج المدينه</th><th>المجموع</th>
    <th>داخل المدينة</th><th>خارج المدينه</th><th>المجموع</th>
    <th>داخل المدينة</th><th>خارج المدينه</th><th colspan="2">المجموع</th>
  </tr>
  <tr>
    <td>{_waqoat_cell(sev_dmg_in)}</td><td>{_waqoat_cell(sev_dmg_out)}</td><td>{_waqoat_cell(sev_dmg_in + sev_dmg_out)}</td>
    <td>{_waqoat_cell(sev_inj_in)}</td><td>{_waqoat_cell(sev_inj_out)}</td><td>{_waqoat_cell(sev_inj_in + sev_inj_out)}</td>
    <td>{_waqoat_cell(sev_dead_in)}</td><td>{_waqoat_cell(sev_dead_out)}</td><td colspan="2">{_waqoat_cell(sev_dead_in + sev_dead_out)}</td>
  </tr>
  <tr><td colspan="10" class="sep-row"></td></tr>
  <tr class="bg-green"><th colspan="10">اجمالي عدد السائقين المشتركين في الحوادث المرورية والاشخاص المصابين والمتوفين ( حسب الجسامه)</th></tr>
  <tr class="bg-green">
    <th colspan="3">عدد السائقين المشتركين في الحوادث</th>
    <th colspan="3">عدد الأشخاص المصابين</th>
    <th colspan="4">عدد الأشخاص المتوفين</th>
  </tr>
  <tr class="bg-blue">
    <th>ذكور</th><th>اناث</th><th>المجموع</th>
    <th>ذكور</th><th>اناث</th><th>المجموع</th>
    <th>ذكور</th><th>اناث</th><th colspan="2">المجموع</th>
  </tr>
  <tr>
    <td>{_waqoat_cell(drv_m)}</td><td>{_waqoat_cell(drv_f)}</td><td>{_waqoat_cell(drv_m + drv_f)}</td>
    <td>{_waqoat_cell(p_inj_m)}</td><td>{_waqoat_cell(p_inj_f)}</td><td>{_waqoat_cell(p_inj_m + p_inj_f)}</td>
    <td>{_waqoat_cell(p_dead_m)}</td><td>{_waqoat_cell(p_dead_f)}</td><td colspan="2">{_waqoat_cell(p_dead_m + p_dead_f)}</td>
  </tr>
  <tr><td colspan="10" class="sep-row"></td></tr>
  <tr class="bg-green"><th colspan="10">اجمالي عدد السائقين المشتركين في الحوادث المرورية والاشخاص المصابين والمتوفين ( حسب الجنسية)</th></tr>
  <tr class="bg-green">
    <th colspan="3">عدد السائقين المشتركين في الحوادث</th>
    <th colspan="3">عدد الأشخاص المصابين</th>
    <th colspan="4">عدد الأشخاص المتوفين</th>
  </tr>
  <tr class="bg-blue">
    <th>سعودي</th><th>غير سعودي</th><th>المجموع</th>
    <th>سعودي</th><th>غير سعودي</th><th>المجموع</th>
    <th>سعودي</th><th>غير سعودي</th><th colspan="2">المجموع</th>
  </tr>
  <tr>
    <td>{_waqoat_cell(drv_sa)}</td><td>{_waqoat_cell(drv_ns)}</td><td>{_waqoat_cell(drv_sa + drv_ns)}</td>
    <td>{_waqoat_cell(p_inj_sa)}</td><td>{_waqoat_cell(p_inj_ns)}</td><td>{_waqoat_cell(p_inj_sa + p_inj_ns)}</td>
    <td>{_waqoat_cell(p_dead_sa)}</td><td>{_waqoat_cell(p_dead_ns)}</td><td colspan="2">{_waqoat_cell(p_dead_sa + p_dead_ns)}</td>
  </tr>
  <tr><td colspan="10" class="sep-row"></td></tr>
  <tr class="bg-green"><th colspan="10">الفئة العمرية للسائقين ( تلفيات - اصابات - وفيات )</th></tr>
  <tr class="bg-green">
    <th colspan="3">الفئة العمرية</th>
    <th>18-</th><th>18+</th><th>30+</th><th>40+</th><th>50+</th><th colspan="2">المجموع</th>
  </tr>
  <tr>
    <td colspan="3" style="font-weight:700;">عدد السائقين المشتركين في الحوادث</td>
    <td>{_waqoat_cell(age_drv[0])}</td><td>{_waqoat_cell(age_drv[1])}</td><td>{_waqoat_cell(age_drv[2])}</td>
    <td>{_waqoat_cell(age_drv[3])}</td><td>{_waqoat_cell(age_drv[4])}</td><td colspan="2">{_waqoat_cell(age_drv_sum)}</td>
  </tr>
  <tr>
    <td colspan="3" style="font-weight:700;">عدد الاشخاص المصابين</td>
    <td>{_waqoat_cell(age_inj[0])}</td><td>{_waqoat_cell(age_inj[1])}</td><td>{_waqoat_cell(age_inj[2])}</td>
    <td>{_waqoat_cell(age_inj[3])}</td><td>{_waqoat_cell(age_inj[4])}</td><td colspan="2">{_waqoat_cell(age_inj_sum)}</td>
  </tr>
  <tr>
    <td colspan="3" style="font-weight:700;">عدد الأشخاص المتوفين</td>
    <td>{_waqoat_cell(age_dead[0])}</td><td>{_waqoat_cell(age_dead[1])}</td><td>{_waqoat_cell(age_dead[2])}</td>
    <td>{_waqoat_cell(age_dead[3])}</td><td>{_waqoat_cell(age_dead[4])}</td><td colspan="2">{_waqoat_cell(age_dead_sum)}</td>
  </tr>
  <tr>
    <th colspan="3" class="bg-white">أسباب الحوادث المرورية</th>
    <th class="bg-peach">انحراف مفاجىء</th>
    <th class="bg-peach">دوران غير نظامي</th>
    <th class="bg-peach">تجاوز غير نظامي</th>
    <th class="bg-peach">عدم التقيد بالإشارة</th>
    <th class="bg-peach">السرعة الزائدة</th>
    <th class="bg-peach">السائق تحت تاثير المخدر</th>
    <th class="bg-peach">أخرى</th>
  </tr>
  <tr>
    <td colspan="3"></td>
    {cause_cells}
  </tr>
  <tr class="bg-blue"><th colspan="10">أسماء الأشخاص المصابين</th></tr>
  <tr>
    <th colspan="2" rowspan="2" class="bg-blue">الاسم</th>
    <th colspan="2" rowspan="2" class="bg-blue">رقم الحادث</th>
    <th colspan="2" rowspan="2" class="bg-blue">مكان الحادث</th>
    <th rowspan="2" class="bg-blue">رقم السجل</th>
    <th rowspan="2" class="bg-blue txt-red">جهة التغطية</th>
    <th colspan="2" class="bg-blue">عدد المصابين</th>
  </tr>
  <tr>
    <th class="bg-white">ذكور</th><th class="bg-white">اناث</th>
  </tr>
  {_waqoat_person_rows(p.get("injured") or [], 5)}
  <tr class="bg-blue"><th colspan="10">أسماء الأشخاص المتوفين</th></tr>
  <tr>
    <th colspan="2" rowspan="2" class="bg-blue">الاسم</th>
    <th colspan="2" rowspan="2" class="bg-blue">رقم الحادث</th>
    <th colspan="2" rowspan="2" class="bg-blue">مكان الحادث</th>
    <th rowspan="2" class="bg-blue">رقم السجل</th>
    <th rowspan="2" class="bg-blue txt-red">جهة التغطية</th>
    <th colspan="2" class="bg-blue">عدد المتوفين</th>
  </tr>
  <tr>
    <th class="bg-white">ذكور</th><th class="bg-white">اناث</th>
  </tr>
  {_waqoat_person_rows(p.get("dead") or [], 5)}
</table>
<div class="waqoat-note txt-red">ملاحظة / جهة التغطية ( المرور - أمن الطرق - الشرطة - الدوريات أو جهات أخرى )</div>
<div class="waqoat-foot">
  <span class="waqoat-foot-right">معد البيان / {prepared}</span>
  <span class="waqoat-foot-left">رقم الجوال ( {phone} )</span>
</div>
"""
    html_doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=794">
<meta name="format-detection" content="telephone=no">
<title>{html.escape(title)}</title>
<style>
{_FONT_IMPORT}
*,*::before,*::after{{box-sizing:border-box;font-family:{_FONT_STACK}!important}}
html,body{{direction:rtl;margin:0;padding:10px;background:#DDE5DF;color:#e2e8f0}}
.kh-studio{{background:#DDE5DF;border:1px solid #C5D1C8;border-radius:14px;padding:18px;box-sizing:border-box}}
{_kps.studio_css()}
.zoom-bar{{display:none}}
table td,table th,.a4 td,.a4 th{{white-space:normal!important;word-break:normal!important;overflow-wrap:break-word!important;overflow:visible!important}}
/* إطار الوقوعات: يتمدد مع المحتوى ولا يُغلق في منتصف الجداول */
.a4,.a4.takmeel-waqoat,#a4Sheet.takmeel-waqoat{{
  width:100%!important;max-width:794px;margin:0 auto;background:#FFFFFF!important;color:#000000!important;
  height:auto!important;min-height:277mm!important;max-height:none!important;overflow:visible!important;
  padding:7px 9px 9px 9px!important;direction:rtl;box-sizing:border-box!important;
  border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
  border-radius:0!important;box-shadow:0 10px 30px rgba(6,78,59,0.12);display:block!important;
}}
.a4,.a4 *{{color:#000000!important;opacity:1!important}}
.a4 .txt-red{{color:#c00000!important}}
.waqoat-hdr-cell{{height:auto!important;min-height:0!important;padding:3px 8px!important;background:#fff!important;border:1.2px solid #065F46!important}}
.waqoat-hdr{{display:flex;align-items:center;justify-content:space-between;gap:8px;direction:rtl;width:100%}}
.waqoat-hdr-logo{{flex:0 0 auto}}
.waqoat-hdr-text{{flex:1 1 auto;text-align:center;color:#000!important}}
.waqoat-hdr-main{{font-weight:900;font-size:14.5px;line-height:1.25;white-space:nowrap}}
.waqoat-hdr-sub{{font-weight:700;font-size:12.5px;line-height:1.3;margin-top:2px;white-space:nowrap}}
table.waqoat-grid{{
  width:100%!important;max-width:100%!important;border-collapse:collapse;table-layout:fixed;direction:rtl;
  border:1.2px solid #065F46!important;font-family:{_FONT_STACK}!important;box-sizing:border-box;
  margin:0 0 3px 0!important;
}}
table.waqoat-grid th,table.waqoat-grid td{{
  border:1.2px solid #065F46!important;padding:2.5px 4px!important;text-align:center!important;vertical-align:middle!important;
  font-size:12.5px!important;line-height:1.28!important;color:#000000!important;font-weight:600!important;
  overflow:visible!important;font-family:inherit!important;height:auto!important;
}}
table.waqoat-grid th,.waqoat-grid .bg-green,.waqoat-grid .bg-blue,.waqoat-grid .bg-peach{{font-weight:800!important;font-size:12px!important}}
table.waqoat-grid tr.person-row td{{
  padding:2.5px 4px!important;line-height:1.25!important;font-size:12.5px!important;font-weight:600!important;
  height:18px!important;min-height:18px!important;vertical-align:middle!important;text-align:center!important;
}}
.bg-green{{background-color:#d9ead3!important;font-weight:800!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.bg-blue{{background-color:#dce6f1!important;font-weight:800!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.bg-peach{{background-color:#fbe4d5!important;font-weight:800!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.bg-white{{background-color:#ffffff!important;font-weight:700!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.txt-red{{color:#c00000!important;font-weight:700}}
td.sep-row,.sep-row{{
  height:4px!important;min-height:4px!important;max-height:4px!important;
  line-height:4px!important;padding:0!important;font-size:0!important;
  background:#ffffff!important;border-left:1.2px solid #065F46;border-right:1.2px solid #065F46;
  overflow:hidden!important;
}}
.logo-img{{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
.waqoat-note{{
  text-align:center;margin:4px 0 3px 0;font-size:12.5px;font-weight:700;line-height:1.35;
  padding:3px 6px;box-sizing:border-box;
}}
.waqoat-foot{{
  display:flex;justify-content:space-between;align-items:center;gap:10px;direction:rtl;
  margin:0;font-size:13px;font-weight:700;width:100%;max-width:100%;box-sizing:border-box;
  padding:6px 12px;border:1.2px solid #065F46;border-radius:4px;background:#F0FDF4;
}}
.waqoat-foot-right,.waqoat-foot-left{{white-space:nowrap}}
.legal-addr{{direction:rtl;text-align:center!important;text-align-last:center!important;line-height:1.35;word-spacing:normal;font-size:13.5px;font-weight:500}}
.legal-salam{{direction:rtl;text-align:right!important;text-align-last:right!important;line-height:1.35;word-spacing:normal;font-size:13.5px;font-weight:500}}
.legal-letter-body,.legal-prose{{direction:rtl;text-align:justify!important;text-justify:inter-word;text-align-last:right!important;line-height:1.75;word-spacing:normal;overflow-wrap:break-word;white-space:normal;font-size:13.5px!important;font-weight:500!important}}
@media print{{
  @page{{size:A4 portrait;margin:5mm}}
  html,body{{margin:0!important;padding:0!important;width:100%!important;height:auto!important;min-height:0!important;background:#fff!important;overflow:visible!important;-webkit-text-size-adjust:100%!important;text-size-adjust:100%!important;-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
  .no-print,.zoom-bar,.kh-studio-bar,#kh-preview-viewport,.kh-preview-viewport{{display:none!important}}
  .kh-studio{{background:#fff!important;border:none!important;padding:0!important;border-radius:0!important}}
  #kh-preview-sizer,#kh-preview-paper{{display:block!important;position:static!important;transform:none!important;width:100%!important;height:auto!important;overflow:visible!important;box-shadow:none!important}}
  .a4,.a4.takmeel-waqoat,#a4Sheet.takmeel-waqoat{{
    display:block!important;width:100%!important;max-width:100%!important;min-width:0!important;
    height:auto!important;min-height:277mm!important;max-height:none!important;overflow:visible!important;
    margin:0!important;padding:7px 9px 9px 9px!important;box-shadow:none!important;transform:none!important;
    box-sizing:border-box!important;page-break-inside:avoid!important;page-break-after:avoid!important;break-inside:avoid!important;
    border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
    background:#FFFFFF!important;-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important;
  }}
  table.waqoat-grid,.waqoat-foot{{page-break-inside:avoid!important;break-inside:avoid!important;width:100%!important;max-width:100%!important}}
  table.waqoat-grid{{border:1.2px solid #065F46!important;margin:0 0 3px 0!important}}
  table.waqoat-grid th,table.waqoat-grid td{{
    font-size:12.5px!important;font-weight:600!important;padding:2.5px 4px!important;line-height:1.28!important;
    border:1.2px solid #065F46!important;overflow:visible!important;text-align:center!important;vertical-align:middle!important;
  }}
  table.waqoat-grid th{{font-size:12px!important;font-weight:800!important;background:#d9ead3!important}}
  table.waqoat-grid tr.bg-blue th,table.waqoat-grid th.bg-blue{{background:#dce6f1!important}}
  table.waqoat-grid tr.bg-peach th,table.waqoat-grid th.bg-peach{{background:#fbe4d5!important}}
  table.waqoat-grid tr.bg-white th,table.waqoat-grid th.bg-white{{background:#ffffff!important}}
  table.waqoat-grid th.txt-red{{color:#c00000!important}}
  table.waqoat-grid tr.person-row td{{
    padding:2.5px 4px!important;line-height:1.25!important;font-size:12.5px!important;font-weight:600!important;
    height:18px!important;min-height:18px!important;
  }}
  td.sep-row,.sep-row{{
    height:4px!important;min-height:4px!important;max-height:4px!important;
    line-height:4px!important;padding:0!important;font-size:0!important;
  }}
  .bg-green{{background:#d9ead3!important}}
  .bg-blue{{background:#dce6f1!important}}
  .bg-peach{{background:#fbe4d5!important}}
  .txt-red,.waqoat-note{{color:#c00000!important}}
  .waqoat-note{{font-size:12.5px!important;font-weight:700!important}}
  .waqoat-foot{{padding:6px 12px!important;border:1.2px solid #065F46!important;background:#F0FDF4!important}}
  .waqoat-hdr-main{{white-space:nowrap!important}}
  .waqoat-hdr-sub{{white-space:nowrap!important}}
  .logo-img{{display:inline-block!important;visibility:visible!important}}
}}
</style></head><body>
<div class="kh-studio">
{_kps.wrap_preview_html(f'<div class="a4 takmeel-waqoat has-photos" id="a4Sheet">{body}</div>', include_bar=True)}
</div>
{_zoom_script()}
</body></html>"""
    return _force_open_empty_cells(html_doc, box_h=18)


def build_accidents_a4(rows: list[dict], dates: dict, prepared_by: str, phone: str, logo_b64: str) -> str:
    title = (
        f"إحصاء الحوادث المرورية لقسم مرور محافظة العارضة ليوم {dates.get('weekday_ar')} "
        f"الموافق {dates.get('g_display')} م - {dates.get('h_display')} هـ"
    )
    lines = []
    wrap_keys = {"gender", "nationality", "cause", "coverage"}
    for i in range(max(22, len(rows or []))):
        r = rows[i] if i < len(rows or []) else {}
        cells = []
        for k in (
            "incident_no", "road_name", "road_no", "severity", "accident_type",
            "cause", "gender", "nationality", "coverage",
        ):
            if k in wrap_keys:
                cells.append(
                    "<td style='white-space:normal;word-break:break-word;line-height:1.25;"
                    f"vertical-align:middle;'>{_cell_text(r.get(k))}</td>"
                )
            else:
                cells.append(f"<td>{_cell_text(r.get(k))}</td>")
        lines.append("<tr>" + "".join(cells) + "</tr>")
    body = f"""
    <div class="hdr">
      <div style="text-align:center">{_logo_img(logo_b64)}</div>
      <div class="hdr-title">{html.escape(title)}</div>
      <div style="text-align:center">{_logo_img(logo_b64)}</div>
    </div>
    <table class="takmeel-fill-tbl">
      <thead><tr><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">رقم</span> <span style="white-space:nowrap!important;">الحادث</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">اسم</span> <span style="white-space:nowrap!important;">الطريق</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">رقم</span> <span style="white-space:nowrap!important;">الطريق</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">جسامة</span> <span style="white-space:nowrap!important;">الحادث</span></th>
          <th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">نوع</span> <span style="white-space:nowrap!important;">الحادث</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">سبب</span> <span style="white-space:nowrap!important;">الحادث</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">جنس</span> <span style="white-space:nowrap!important;">السائق</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">جنسية</span> <span style="white-space:nowrap!important;">السائق</span></th><th style="word-break:normal!important;overflow-wrap:normal!important;word-wrap:normal!important;"><span style="white-space:nowrap!important;">جهة</span> <span style="white-space:nowrap!important;">التغطية</span></th></tr></thead>
      <tbody>{''.join(lines)}</tbody>
    </table>
    <div class="foot"><span>معد البيان / {html.escape(prepared_by or '..........')}</span>
    <span>رقم الجوال ({html.escape(phone or '..........')})</span></div>
    """
    return _print_shell(title, body, logo_b64)


def build_violations_a4(rows: list[dict], dates: dict, prepared_by: str, phone: str, logo_b64: str) -> str:
    title = (
        f"المخالفات المرورية المقترنة بالحوادث لقسم مرور العارضة / ليوم {dates.get('weekday_ar')} "
        f"الموافق {dates.get('g_display')} م - {dates.get('h_display')} هـ"
    )
    lines = []
    for i in range(max(22, len(rows or []))):
        r = rows[i] if i < len(rows or []) else {}
        lines.append(
            "<tr>"
            f"<td>{_cell_text(i + 1 if r else '')}</td>"
            f"<td>{_cell_text(r.get('incident_no'))}</td>"
            f"<td>{_cell_text(r.get('violation_no'))}</td>"
            f"<td>{_cell_text(r.get('violation_type'))}</td>"
            f"<td>{_cell_text(r.get('accident_type'))}</td>"
            "</tr>"
        )
    body = f"""
    <div class="hdr">
      <div style="text-align:center">{_logo_img(logo_b64)}</div>
      <div class="hdr-title">{html.escape(title)}</div>
      <div style="text-align:center">{_logo_img(logo_b64)}</div>
    </div>
    <table class="takmeel-fill-tbl">
      <thead><tr><th>عدد</th><th>رقم الحادث</th><th>رقم المخالفة</th><th>نوع المخالفة</th><th>نوع الحادث</th></tr></thead>
      <tbody>{''.join(lines)}</tbody>
    </table>
    <div class="foot"><span>معد البيان / {html.escape(prepared_by or '..........')}</span>
    <span>رقم الجوال ({html.escape(phone or '..........')})</span></div>
    """
    return _print_shell(title, body, logo_b64)


def build_monthly_injured_a4(stats: dict, month_ar: str, year: int, prepared_by: str, phone: str, logo_b64: str) -> str:
    title = (
        f"إجمالي عدد الحوادث الإصابات والأشخاص المصابين الذين مضى على تنويمهم في المستشفى أكثر من (24) ساعة "
        f"بسبب الحادث خلال شهر {month_ar} عام {year} م (حسب المكان والجنس والجنسية والعمر) قسم مرور العارضة"
    )
    ages = stats.get("ages") or {}
    saudi_n = _i(stats.get("saudi"))
    nonsaudi_n = _i(stats.get("nonsaudi"))
    unknown_n = _i(stats.get("unknown"))
    nat_total = saudi_n + nonsaudi_n + unknown_n
    unknown_cells = ""
    injured_total_span = 1
    injured_head_span = 6
    if unknown_n:
        unknown_cells = (
            f'<td class="lbl">مجهول</td><td>{unknown_n}</td>'
        )
        injured_total_span = 3
        injured_head_span = 8
    injured_total_attr = f' colspan="{injured_total_span}"' if injured_total_span > 1 else ""
    body = f"""
    <div class="a4-monthly">
    <div class="hdr">
      <div style="text-align:center">{_logo_img(logo_b64, 42)}</div>
      <div class="hdr-title">{html.escape(title)}</div>
      <div style="text-align:center">{_logo_img(logo_b64, 42)}</div>
    </div>
    <div class="takmeel-main">
    <table class="takmeel-fill-tbl">
      <thead>
      <tr>
        <th colspan="7">عدد الحوادث الإصابات (حسب المكان)</th>
        <th colspan="{injured_head_span}">عدد الأشخاص المصابين</th>
      </tr>
      </thead>
      <tbody>
      <tr>
        <td class="lbl" colspan="2">داخل المدينة</td><td>{stats.get('accidents_in',0)}</td>
        <td class="lbl">خارج المدينة</td><td>{stats.get('accidents_out',0)}</td>
        <td class="lbl kh-nowrap">المجموع</td><td>{stats.get('accidents_total',0)}</td>
        <td class="lbl">حسب المكان داخل</td><td>{stats.get('injured_in',0)}</td>
        <td class="lbl kh-nowrap">خارج</td><td>{stats.get('injured_out',0)}</td>
        <td class="lbl kh-nowrap">المجموع</td><td{injured_total_attr}>{stats.get('injured_total',0)}</td>
      </tr>
      <tr>
        <td class="lbl">حسب الجنس</td>
        <td class="lbl kh-nowrap">ذكر</td><td>{stats.get('male',0)}</td>
        <td class="lbl kh-nowrap">أنثى</td><td>{stats.get('female',0)}</td>
        <td class="lbl kh-nowrap">المجموع</td><td>{_i(stats.get('male'))+_i(stats.get('female'))}</td>
        <td class="lbl kh-nowrap">سعودي</td><td>{saudi_n}</td>
        <td class="lbl">غير سعودي</td><td>{nonsaudi_n}</td>
        {unknown_cells}
        <td class="lbl kh-nowrap">المجموع</td><td>{nat_total}</td>
      </tr>
      </tbody>
    </table>
    <table class="takmeel-fill-tbl">
      <thead>
      <tr><th colspan="6">عدد الأشخاص المصابين حسب العمر التي مضى عليهم أكثر من (24) ساعة منومين بسبب الإصابة</th></tr>
      <tr><th class="kh-nowrap">أقل من 18</th><th>من 19 إلى 30</th><th>من 31 إلى 40</th><th>من 41 إلى 50</th><th>من 51 وأكثر</th><th class="kh-nowrap">المجموع</th></tr>
      </thead>
      <tbody>
      <tr>
        <td>{ages.get(AGE_BUCKETS[0],0)}</td><td>{ages.get(AGE_BUCKETS[1],0)}</td>
        <td>{ages.get(AGE_BUCKETS[2],0)}</td><td>{ages.get(AGE_BUCKETS[3],0)}</td>
        <td>{ages.get(AGE_BUCKETS[4],0)}</td>
        <td>{sum(_i(ages.get(k)) for k in AGE_BUCKETS[:5])}</td>
      </tr>
      {''.join('<tr>' + ''.join('<td></td>' for _ in range(6)) + '</tr>' for _ in range(10))}
      </tbody>
    </table>
    </div>
    <table class="footer-meta">
      <tr><td class="lbl">اسم معد البيان</td><td>{_cell_text(prepared_by)}</td>
          <td class="lbl">رقم الجوال</td><td>{_cell_text(phone)}</td></tr>
    </table>
    </div>
    """
    return _print_shell(title, body, logo_b64)


def _tox_eastern(value) -> str:
    return str(value if value is not None else "").translate(_TO_EASTERN_DIGITS)


def _tox_print_zero() -> str:
    return "٠"


def _tox_html_mixed(value, *, latin_only: bool = False) -> str:
    raw = str(value if value is not None else "").strip()
    if _tox_zero(raw):
        return _tox_print_zero()
    if latin_only:
        return f'<span class="tox-ltr" dir="ltr">{html.escape(raw)}</span>'
    converted = _tox_eastern(raw)
    parts = re.split(r"(ng/ml|[A-Za-z][A-Za-z0-9./_-]*)", converted, flags=re.IGNORECASE)
    chunks = []
    for part in parts:
        if not part:
            continue
        if re.fullmatch(r"ng/ml|[A-Za-z][A-Za-z0-9./_-]*", part, flags=re.IGNORECASE):
            chunks.append(f'<span class="tox-ltr" dir="ltr">{html.escape(part)}</span>')
        else:
            chunks.append(html.escape(part))
    return "".join(chunks) or _tox_print_zero()


def build_positive_tox_a4(
    cases: list[dict],
    summary: dict,
    month_ar: str,
    year: int,
    logo_b64: str,
) -> str:
    """بيان شهري رسمي للحالات الإيجابية في صفحة A4 واحدة (1/1)."""
    year_e = _tox_eastern(int(year))
    month_txt = html.escape(str(month_ar or ""))
    title = f"البيان التفصيلي للحالات الإيجابية شهر ({month_ar}) {year}م"
    detail_rows = []
    if cases:
        for row in cases:
            detail_rows.append(
                "<tr>"
                f"<td>{_tox_html_mixed(row.get('incident_no'))}</td>"
                f"<td>{_tox_html_mixed(row.get('case_date'))}</td>"
                f"<td>{html.escape(str(row.get('result_status') or 'إيجابية'))}</td>"
                f"<td>{_tox_eastern(max(0, _i(row.get('cases_count'), 1)))}</td>"
                f"<td>{_tox_html_mixed(row.get('drugs_detail'))}</td>"
                f"<td>{_tox_html_mixed(row.get('alcohol_detail'))}</td>"
                f"<td>{html.escape(str(row.get('combined_class') or '0'))}</td>"
                f"<td>{_tox_html_mixed(row.get('analysis_code'), latin_only=True)}</td>"
                "</tr>"
            )
    else:
        detail_rows.append('<tr><td colspan="8">لا يوجد / ٠</td></tr>')
    s = summary or {}
    body = f"""
    <div class="tox-head">
      <div>{_logo_img(logo_b64, 40)}</div>
      <div class="tox-head-title">قسم مرور محافظة العارضة</div>
      <div>{_logo_img(logo_b64, 40)}</div>
    </div>
    <table class="tox-tbl tox-detail">
      <tr><th colspan="8">البيان التفصيلي للحالات الإيجابية شهر ({month_txt}) {year_e}م</th></tr>
      <tr><th colspan="8">قسم مرور محافظة العارضة</th></tr>
      <tr>
        <th>رقم الحادث</th>
        <th>التاريخ</th>
        <th>النتيجة</th>
        <th>العدد</th>
        <th>مخدرات</th>
        <th>مسكرات</th>
        <th>مخدرات + مسكرات</th>
        <th>نوع التحليل</th>
      </tr>
      {''.join(detail_rows)}
    </table>
    <table class="tox-tbl tox-sum">
      <tr><th colspan="4">البيان الإجمالي لعدد الحالات {year_e}م</th></tr>
      <tr><th colspan="4">قسم مرور محافظة العارضة</th></tr>
      <tr>
        <th colspan="2">عدد الحالات (المخدرات)</th>
        <th colspan="2">عدد الحالات (مسكرات)</th>
      </tr>
      <tr>
        <td class="tox-lbl">سلبي</td><td>{_tox_eastern(_i(s.get('drugs_neg')))}</td>
        <td class="tox-lbl">سلبي</td><td>{_tox_eastern(_i(s.get('alcohol_neg')))}</td>
      </tr>
      <tr>
        <td class="tox-lbl">إيجابي</td><td>{_tox_eastern(_i(s.get('drugs_pos')))}</td>
        <td class="tox-lbl">إيجابي</td><td>{_tox_eastern(_i(s.get('alcohol_pos')))}</td>
      </tr>
      <tr>
        <td class="tox-lbl">الإجمالي</td><td>{_tox_eastern(_i(s.get('drugs_total')))}</td>
        <td class="tox-lbl">الإجمالي</td><td>{_tox_eastern(_i(s.get('alcohol_total')))}</td>
      </tr>
    </table>
    <div class="tox-page">١ / ١</div>
    """
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=794">
<meta name="format-detection" content="telephone=no">
<title>{html.escape(title)}</title>
<style>
{_FONT_IMPORT}
*,*::before,*::after{{box-sizing:border-box;font-family:{_FONT_STACK}!important}}
html,body{{direction:rtl;margin:0;padding:10px;background:#DDE5DF;color:#111827}}
.kh-studio{{background:#DDE5DF;border:1px solid #C5D1C8;border-radius:14px;padding:18px;box-sizing:border-box}}
{_kps.studio_css()}
.zoom-bar{{display:none}}
.a4,.a4.takmeel-tox,#a4Sheet.takmeel-tox{{
  width:100%!important;max-width:794px;margin:0 auto;background:#FFFFFF!important;color:#000000!important;
  min-height:277mm!important;height:auto!important;max-height:278mm!important;overflow:hidden!important;
  padding:8px 10px 10px 10px!important;direction:rtl;box-sizing:border-box!important;
  border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
  display:flex!important;flex-direction:column!important;
}}
.a4,.a4 *{{color:#000000!important;opacity:1!important}}
.tox-head{{display:grid;grid-template-columns:1fr 2.2fr 1fr;align-items:center;gap:6px;margin:0 0 8px 0;border-bottom:2px solid #065F46;padding-bottom:4px}}
.tox-head-title{{text-align:center;font-size:16px;font-weight:800;line-height:1.35}}
.tox-tbl{{width:100%;border-collapse:collapse;table-layout:fixed;margin:0 0 10px 0;direction:rtl}}
.tox-tbl th,.tox-tbl td{{border:1.3px solid #000000!important;text-align:center;vertical-align:middle;padding:4px 3px;font-size:12px;font-weight:700;line-height:1.3}}
.tox-tbl th{{background:#d9ead3;font-weight:800;font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.tox-detail th,.tox-detail td{{font-size:11.5px}}
.tox-lbl{{background:#f4f7f6;font-weight:800}}
.tox-ltr{{direction:ltr;unicode-bidi:isolate;display:inline-block;font-family:Tahoma,Arial,sans-serif!important}}
.tox-page{{margin-top:auto;text-align:center;font-size:12px;font-weight:800;padding-top:6px}}
.logo-img{{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
@media print{{
  @page{{size:A4 portrait;margin:5mm}}
  html,body{{margin:0!important;padding:0!important;background:#fff!important}}
  .no-print,.zoom-bar,.kh-studio-bar,#kh-preview-viewport,.kh-preview-viewport{{display:none!important}}
  .kh-studio{{background:#fff!important;border:none!important;padding:0!important}}
  .a4,.a4.takmeel-tox,#a4Sheet.takmeel-tox{{
    width:100%!important;max-width:100%!important;min-height:277mm!important;max-height:278mm!important;
    margin:0!important;box-shadow:none!important;page-break-inside:avoid!important;page-break-after:avoid!important;
  }}
}}
</style></head><body>
<div class="kh-studio">
{_kps.wrap_preview_html(f'<div class="a4 takmeel-tox has-photos" id="a4Sheet">{body}</div>', include_bar=True)}
</div>
{_zoom_script()}
</body></html>"""


# ---------- واجهة Streamlit ----------
def _num(label: str, key: str, default: int = 0) -> int:
    return int(st.number_input(label, min_value=0, step=1, value=int(default), key=key))


def _inject_local_backup_js(month_key: str, payload: dict) -> None:
    raw = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    st.html(
        f"""
<script>
(function(){{
  try {{
    var key = "takmeel_backup_{html.escape(month_key)}";
    localStorage.setItem(key, {json.dumps(raw)});
  }} catch (e) {{}}
}})();
</script>
""",
        unsafe_allow_javascript=True,
    )


def render_backup_controls(month_key: str) -> None:
    st.markdown("#### 💾 النسخ الاحتياطي والتصفير")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("📥 تصدير نسخة JSON للشهر", use_container_width=True, key=f"exp_json_{month_key}"):
            data = export_month_backup(month_key)
            _inject_local_backup_js(month_key, data)
            st.download_button(
                "⬇️ تنزيل JSON",
                data=json.dumps(data, ensure_ascii=False, indent=2),
                file_name=f"takmeel_backup_{month_key}.json",
                mime="application/json",
                use_container_width=True,
                key=f"dl_json_{month_key}",
            )
            # CSV مبسّط للمصابين
            buf = io.StringIO()
            writer = csv.DictWriter(
                buf,
                fieldnames=[
                    "name", "incident_no", "accident_date", "place", "place_type",
                    "registry_no", "gender", "nationality", "age_group", "coverage", "hospital_status",
                ],
                extrasaction="ignore",
            )
            writer.writeheader()
            for row in data.get("injured_cases") or []:
                writer.writerow(row)
            st.download_button(
                "⬇️ تنزيل Excel/CSV للمصابين",
                data=buf.getvalue().encode("utf-8-sig"),
                file_name=f"takmeel_injured_{month_key}.csv",
                mime="text/csv",
                use_container_width=True,
                key=f"dl_csv_{month_key}",
            )
    with c2:
        up = st.file_uploader("📤 استعادة نسخة احتياطية JSON", type=["json"], key=f"up_{month_key}")
        if up and st.button("تطبيق الاستعادة", use_container_width=True, key=f"apply_up_{month_key}"):
            try:
                import_month_backup(json.loads(up.getvalue().decode("utf-8")))
                st.success("تمت استعادة النسخة الاحتياطية.")
                st.rerun()
            except Exception as exc:
                st.error(f"تعذرت الاستعادة: {exc}")
    with c3:
        st.caption("تصفير بيانات الشهر محمي بتأكيد مزدوج ورمز رئيس وحدة الحوادث.")
        code = st.text_input("رمز رئيس وحدة الحوادث", type="password", key=f"clr_code_{month_key}")
        conf1 = st.checkbox("أؤكد أن الإرسال الشهري تم", key=f"clr_c1_{month_key}")
        conf2 = st.checkbox("أؤكد حذف بيانات هذا الشهر نهائياً", key=f"clr_c2_{month_key}")
        if st.button("🗑️ تصفير بيانات الشهر بعد الإرسال", type="secondary", use_container_width=True, key=f"clr_btn_{month_key}"):
            if code.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")) != "1404" or not conf1 or not conf2:
                st.error("رمز غير صحيح أو التأكيد غير مكتمل.")
            else:
                clear_month_data(month_key)
                st.success("تم تصفير بيانات الشهر.")
                st.rerun()


def _auto_fill_from_day(g_date: str, payload: dict) -> dict:
    accidents = list_accidents(g_date)
    viols = list_violations(g_date)
    out = dict(payload)
    out["drv_m"] = 0
    out["drv_f"] = 0
    out["drv_sa"] = 0
    out["drv_ns"] = 0
    out["sev_dmg_in"] = 0
    out["sev_dmg_out"] = 0
    out["sev_inj_in"] = 0
    out["sev_inj_out"] = 0
    out["sev_dead_in"] = 0
    out["sev_dead_out"] = 0
    out["viol_m"] = 0
    out["viol_f"] = 0
    causes = {key: 0 for key, _label in CAUSE_KEYS}
    out["acc_in"] = sum(1 for r in accidents if r.get("place_type") != "خارج المدينة")
    out["acc_out"] = sum(1 for r in accidents if r.get("place_type") == "خارج المدينة")
    if not out["acc_in"] and not out["acc_out"] and accidents:
        out["acc_in"] = len(accidents)
    for r in accidents:
        is_out = str(r.get("place_type") or "") == "خارج المدينة"
        sev = str(r.get("severity") or r.get("accident_type") or "")
        if "وفاة" in sev or "وفيات" in sev:
            if is_out:
                out["sev_dead_out"] += 1
            else:
                out["sev_dead_in"] += 1
        elif "إصاب" in sev:
            if is_out:
                out["sev_inj_out"] += 1
            else:
                out["sev_inj_in"] += 1
        elif "تلفيات" in sev or "تلف" in sev:
            if is_out:
                out["sev_dmg_out"] += 1
            else:
                out["sev_dmg_in"] += 1
        dm, df, dsa, dns = _driver_counts_from_accident(r)
        out["drv_m"] += dm
        out["drv_f"] += df
        out["drv_sa"] += dsa
        out["drv_ns"] += dns
        cause_key = str(r.get("cause_key") or "").strip()
        cause = str(r.get("cause") or "").strip()
        matched = False
        if cause_key:
            for key, _label in CAUSE_KEYS:
                if cause_key == key:
                    causes[key] += 1
                    matched = True
                    break
        if not matched:
            for key, label in CAUSE_KEYS:
                if cause == label or key in cause:
                    causes[key] += 1
                    matched = True
                    break
        if not matched and (cause or cause_key):
            causes["other"] += 1
        elif not matched and str(r.get("cause_category") or "") == "أخرى":
            causes["other"] += 1
    out["causes"] = causes
    for v in viols:
        g = str(v.get("gender") or "ذكر")
        if g == "أنثى" or g == "انثى":
            out["viol_f"] += 1
        else:
            out["viol_m"] += 1
    return out


def _mismatch_alerts(payload: dict) -> list[str]:
    alerts = []
    acc_total = _i(payload.get("acc_in")) + _i(payload.get("acc_out"))
    sev_total = (
        _i(payload.get("sev_dmg_in")) + _i(payload.get("sev_dmg_out"))
        + _i(payload.get("sev_inj_in")) + _i(payload.get("sev_inj_out"))
        + _i(payload.get("sev_dead_in")) + _i(payload.get("sev_dead_out"))
    )
    if acc_total and sev_total and acc_total != sev_total:
        alerts.append(f"إجمالي الحوادث ({acc_total}) ≠ مجموع الجسامة ({sev_total}).")
    causes = payload.get("causes") or {}
    cause_sum = sum(_i(causes.get(k)) for k, _ in CAUSE_KEYS)
    if acc_total and cause_sum and acc_total != cause_sum:
        alerts.append(f"إجمالي الحوادث ({acc_total}) ≠ مجموع الأسباب ({cause_sum}).")
    drv_g = _i(payload.get("drv_m")) + _i(payload.get("drv_f"))
    drv_n = _i(payload.get("drv_sa")) + _i(payload.get("drv_ns"))
    if drv_g and drv_n and drv_g != drv_n:
        alerts.append(f"مجموع السائقين حسب الجنس ({drv_g}) ≠ حسب الجنسية ({drv_n}).")
    age_drv_sum = sum(_i((payload.get("age_drv") or {}).get(k)) for k in AGE_KEYS)
    if drv_g and age_drv_sum and drv_g != age_drv_sum:
        alerts.append(f"مجموع السائقين ({drv_g}) ≠ الفئات العمرية ({age_drv_sum}).")
    inj_place = _i(payload.get("inj_in")) + _i(payload.get("inj_out"))
    inj_g = _i(payload.get("p_inj_m")) + _i(payload.get("p_inj_f"))
    inj_n = _i(payload.get("p_inj_sa")) + _i(payload.get("p_inj_ns"))
    age_inj_sum = sum(_i((payload.get("age_inj") or {}).get(k)) for k in AGE_KEYS)
    if inj_place and inj_g and inj_place != inj_g:
        alerts.append(f"المصابون حسب المكان ({inj_place}) ≠ حسب الجنس ({inj_g}).")
    if inj_g and inj_n and inj_g != inj_n:
        alerts.append(f"المصابون حسب الجنس ({inj_g}) ≠ حسب الجنسية ({inj_n}).")
    if inj_g and age_inj_sum and inj_g != age_inj_sum:
        alerts.append(f"المصابون ({inj_g}) ≠ الفئات العمرية ({age_inj_sum}).")
    dead_place = _i(payload.get("dead_in")) + _i(payload.get("dead_out"))
    dead_g = _i(payload.get("p_dead_m")) + _i(payload.get("p_dead_f"))
    dead_n = _i(payload.get("p_dead_sa")) + _i(payload.get("p_dead_ns"))
    age_dead_sum = sum(_i((payload.get("age_dead") or {}).get(k)) for k in AGE_KEYS)
    if dead_place and dead_g and dead_place != dead_g:
        alerts.append(f"المتوفون حسب المكان ({dead_place}) ≠ حسب الجنس ({dead_g}).")
    if dead_g and dead_n and dead_g != dead_n:
        alerts.append(f"المتوفون حسب الجنس ({dead_g}) ≠ حسب الجنسية ({dead_n}).")
    if dead_g and age_dead_sum and dead_g != age_dead_sum:
        alerts.append(f"المتوفون ({dead_g}) ≠ الفئات العمرية ({age_dead_sum}).")
    return alerts


def render_daily_incidents(logo_b64: str, shift: dict) -> None:
    st.subheader("📋 تكميل الوقوعات اليومية")
    day = st.date_input("تاريخ البيان", value=_today_ksa(), key="tak_day_inc")
    g_iso_preview = day.isoformat()
    saved_preview = load_daily_summary(g_iso_preview)
    hijri_manual = st.text_input(
        "تعديل التاريخ الهجري يدوياً (اختياري)",
        value=str(saved_preview.get("hijri_inc") or ""),
        key=f"hijri_inc_{g_iso_preview}",
        help="يُستخدم فوراً في ترويسة الطباعة عند اختلاف الهلال",
    )
    dates = date_bundle(day, hijri_override=hijri_manual)
    g_date = dates["g_iso"]
    saved = load_daily_summary(g_date)
    if hijri_manual != str(saved.get("hijri_inc") or ""):
        _save_day_meta_fields(g_date, hijri_inc=hijri_manual)
    flash = st.session_state.pop("_tak_daily_seed", None)
    if isinstance(flash, dict):
        saved = {**saved, **flash}
        for key, value in flash.items():
            if isinstance(value, (int, float)):
                st.session_state[f"{key}_{g_date}"] = int(value)
            elif isinstance(value, dict):
                for sub_key, sub_val in value.items():
                    if not isinstance(sub_val, (int, float)):
                        continue
                    if key.startswith("age_"):
                        st.session_state[f"{key}_{sub_key}_{g_date}"] = int(sub_val)
                    elif key == "causes":
                        st.session_state[f"cause_{sub_key}_{g_date}"] = int(sub_val)
    if st.session_state.pop("_tak_daily_fill_ok", False):
        st.success("✅ تم سحب وتعبئة إحصائية اليوم تلقائياً (بإمكانك مراجعة الخانات أو تعديل أي رقم قبل الحفظ).")
    if st.button(
        "📥 تعبئة الخانات تلقائياً من الحوادث والمخالفات المسجلة اليوم",
        use_container_width=True,
        help="يسحب الحوادث والمخالفات التي سجلتها اليوم في الكشفين الآخرين ويعبئ الأرقام بالأسفل تلقائياً توفيراً للوقت.",
    ):
        if len(list_accidents(g_date)) == 0 and len(list_violations(g_date)) == 0:
            st.warning(
                "⚠️ لا توجد حوادث أو مخالفات مسجلة لهذا اليوم بعد في كشفي (إحصاء الحوادث) و(إحصاء المخالفات) — "
                "سجّلها هناك أولاً لسحبها تلقائياً، أو عبّئ الخانات بالأسفل يدوياً."
            )
        else:
            st.session_state["_tak_daily_seed"] = _auto_fill_from_day(g_date, saved)
            st.session_state["_tak_daily_fill_ok"] = True
            st.rerun()

    st.caption(f"{dates['weekday_ar']} | {dates['g_display']} م | {dates['h_display']} هـ")

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        acc_in = _num("حوادث داخل", f"acc_in_{g_date}", saved.get("acc_in", 0))
        acc_out = _num("حوادث خارج", f"acc_out_{g_date}", saved.get("acc_out", 0))
    with c2:
        inj_in = _num("مصابون داخل", f"inj_in_{g_date}", saved.get("inj_in", 0))
        inj_out = _num("مصابون خارج", f"inj_out_{g_date}", saved.get("inj_out", 0))
    with c3:
        dead_in = _num("متوفون داخل", f"dead_in_{g_date}", saved.get("dead_in", 0))
        dead_out = _num("متوفون خارج", f"dead_out_{g_date}", saved.get("dead_out", 0))
    with c4:
        viol_m = _num("مخالفات ذكور", f"viol_m_{g_date}", saved.get("viol_m", 0))
        viol_f = _num("مخالفات إناث", f"viol_f_{g_date}", saved.get("viol_f", 0))
    with c5:
        detain_sa = _num("مواقيف سعودي", f"detain_sa_{g_date}", saved.get("detain_sa", 0))
        detain_ns = _num("مواقيف غير سعودي", f"detain_ns_{g_date}", saved.get("detain_ns", 0))

    st.markdown("**إجمالي الحوادث حسب الجسامة**")
    g1, g2, g3 = st.columns(3)
    with g1:
        sev_dmg_in = _num("تلفيات داخل", f"sev_dmg_in_{g_date}", saved.get("sev_dmg_in", 0))
        sev_dmg_out = _num("تلفيات خارج", f"sev_dmg_out_{g_date}", saved.get("sev_dmg_out", 0))
        st.info(f"مجموع التلفيات: {sev_dmg_in + sev_dmg_out}")
    with g2:
        sev_inj_in = _num("إصابات داخل", f"sev_inj_in_{g_date}", saved.get("sev_inj_in", 0))
        sev_inj_out = _num("إصابات خارج", f"sev_inj_out_{g_date}", saved.get("sev_inj_out", 0))
        st.info(f"مجموع الإصابات: {sev_inj_in + sev_inj_out}")
    with g3:
        sev_dead_in = _num("وفيات داخل", f"sev_dead_in_{g_date}", saved.get("sev_dead_in", 0))
        sev_dead_out = _num("وفيات خارج", f"sev_dead_out_{g_date}", saved.get("sev_dead_out", 0))
        st.info(f"مجموع الوفيات: {sev_dead_in + sev_dead_out}")

    st.markdown("**السائقون / المصابون / المتوفون (جنس وجنسية)**")
    s1, s2, s3 = st.columns(3)
    with s1:
        drv_m = _num("سائقون ذكور", f"drv_m_{g_date}", saved.get("drv_m", 0))
        drv_f = _num("سائقون إناث", f"drv_f_{g_date}", saved.get("drv_f", 0))
        drv_sa = _num("سائقون سعودي", f"drv_sa_{g_date}", saved.get("drv_sa", 0))
        drv_ns = _num("سائقون غير سعودي", f"drv_ns_{g_date}", saved.get("drv_ns", 0))
    with s2:
        p_inj_m = _num("مصابون ذكور", f"p_inj_m_{g_date}", saved.get("p_inj_m", 0))
        p_inj_f = _num("مصابون إناث", f"p_inj_f_{g_date}", saved.get("p_inj_f", 0))
        p_inj_sa = _num("مصابون سعودي", f"p_inj_sa_{g_date}", saved.get("p_inj_sa", 0))
        p_inj_ns = _num("مصابون غير سعودي", f"p_inj_ns_{g_date}", saved.get("p_inj_ns", 0))
    with s3:
        p_dead_m = _num("متوفون ذكور", f"p_dead_m_{g_date}", saved.get("p_dead_m", 0))
        p_dead_f = _num("متوفون إناث", f"p_dead_f_{g_date}", saved.get("p_dead_f", 0))
        p_dead_sa = _num("متوفون سعودي", f"p_dead_sa_{g_date}", saved.get("p_dead_sa", 0))
        p_dead_ns = _num("متوفون غير سعودي", f"p_dead_ns_{g_date}", saved.get("p_dead_ns", 0))

    def age_block(prefix: str, label: str, seed: dict) -> dict:
        st.markdown(f"**الفئة العمرية — {label}**")
        cols = st.columns(5)
        out = {}
        for i, key in enumerate(AGE_KEYS):
            with cols[i]:
                out[key] = _num(AGE_LABELS.get(key, key), f"{prefix}_{key}_{g_date}", seed.get(key, 0))
        st.caption(f"المجموع: {sum(out.values())}")
        return out

    age_drv = age_block("age_drv", "السائقون", saved.get("age_drv") or {})
    age_inj = age_block("age_inj", "المصابون", saved.get("age_inj") or {})
    age_dead = age_block("age_dead", "المتوفون", saved.get("age_dead") or {})

    st.markdown("**أسباب الحوادث**")
    cause_cols = st.columns(4)
    causes = {}
    seed_c = saved.get("causes") or {}
    for idx, (key, label) in enumerate(CAUSE_KEYS):
        with cause_cols[idx % 4]:
            causes[key] = _num(label, f"cause_{key}_{g_date}", seed_c.get(key, 0))

    _injury_total = int(sev_inj_in) + int(sev_inj_out) + int(sev_dead_in) + int(sev_dead_out)
    if _injury_total <= 0:
        st.caption("تلفيات مادية فقط: لا تُطلب أسماء المصابين أو المتوفين ولا بيانات المستشفى.")
        injured = []
        dead = []
    else:
        st.markdown("**أسماء المصابين**")
        inj_count = st.number_input(
            "عدد صفوف المصابين",
            min_value=0,
            max_value=20,
            value=len(saved.get("injured") or []),
            key=f"inj_rows_n_{g_date}",
        )
        injured = []
        seed_inj = saved.get("injured") or []
        for i in range(int(inj_count)):
            seed = seed_inj[i] if i < len(seed_inj) else {}
            blank_seed = _person_row_blank(seed)
            with st.expander(f"مصاب #{i+1}", expanded=i == 0):
                a, b = st.columns(2)
                with a:
                    name = st.text_input("الاسم", value=seed.get("name", ""), key=f"inj_name_{g_date}_{i}")
                    incident_no = st.text_input("رقم الحادث", value=seed.get("incident_no", ""), key=f"inj_inc_{g_date}_{i}")
                    place = st.text_input("مكان الحادث", value=seed.get("place", ""), key=f"inj_place_{g_date}_{i}")
                    registry_no = st.text_input("رقم السجل", value=seed.get("registry_no", ""), key=f"inj_reg_{g_date}_{i}")
                    coverage = st.text_input("جهة التغطية", value=seed.get("coverage", ""), key=f"inj_cov_{g_date}_{i}")
                with b:
                    place_type = st.selectbox("المكان", ["داخل المدينة", "خارج المدينة"], index=0 if seed.get("place_type", "داخل المدينة") != "خارج المدينة" else 1, key=f"inj_pt_{g_date}_{i}")
                    gender = st.selectbox("الجنس", ["ذكر", "أنثى"], index=0 if seed.get("gender", "ذكر") != "أنثى" else 1, key=f"inj_g_{g_date}_{i}")
                    nat_opts = ["سعودي", "غير سعودي", "مجهول"]
                    nat_default = seed.get("nationality", "سعودي")
                    nationality = st.selectbox(
                        "الجنسية",
                        nat_opts,
                        index=nat_opts.index(nat_default) if nat_default in nat_opts else 0,
                        key=f"inj_n_{g_date}_{i}",
                    )
                    age_group = st.selectbox(
                        "الفئة العمرية",
                        AGE_BUCKETS,
                        index=AGE_BUCKETS.index(_normalize_age_bucket(seed.get("age_group"))),
                        key=f"inj_age_{g_date}_{i}",
                    )
                    gender_key = f"inj_g_{g_date}_{i}"
                    prev_gender_key = f"_prev_{gender_key}"
                    prev_g = st.session_state.get(prev_gender_key)
                    if prev_g is not None and prev_g != gender and not blank_seed:
                        st.session_state[f"inj_male_{g_date}_{i}"] = 1 if gender == "ذكر" else 0
                        st.session_state[f"inj_female_{g_date}_{i}"] = 1 if gender == "أنثى" else 0
                    st.session_state[prev_gender_key] = gender
                    male_default = 0 if blank_seed else seed.get("male", 1 if gender == "ذكر" else 0)
                    female_default = 0 if blank_seed else seed.get("female", 1 if gender == "أنثى" else 0)
                    male = _num("عدد ذكور", f"inj_male_{g_date}_{i}", male_default)
                    female = _num("عدد إناث", f"inj_female_{g_date}_{i}", female_default)
                    hospitalize_24 = st.checkbox("✅ منوّم بالمستشفى لأكثر من 24 ساعة — يُدرج في التكميل الشهري", value=bool(seed.get("hospitalize_24")), key=f"inj_h24_{g_date}_{i}")
                injured.append({
                    "name": name, "incident_no": incident_no, "place": place, "registry_no": registry_no,
                    "coverage": coverage, "place_type": place_type, "gender": gender, "nationality": nationality,
                    "age_group": age_group, "male": male, "female": female, "hospitalize_24": hospitalize_24,
                    "accident_date": g_date,
                    "hospital_status": HOSPITAL_STATUS[1] if hospitalize_24 else HOSPITAL_STATUS[0],
                })
        injured = [row for row in injured if not _person_row_blank(row)]

        st.markdown("**أسماء المتوفين**")
        dead_count = st.number_input(
            "عدد صفوف المتوفين",
            min_value=0,
            max_value=15,
            value=len(saved.get("dead") or []),
            key=f"dead_rows_n_{g_date}",
        )
        dead = []
        seed_dead = saved.get("dead") or []
        for i in range(int(dead_count)):
            seed = seed_dead[i] if i < len(seed_dead) else {}
            blank_seed = _person_row_blank(seed)
            a, b, c = st.columns(3)
            with a:
                name = st.text_input("الاسم", value=seed.get("name", ""), key=f"dead_name_{g_date}_{i}")
                incident_no = st.text_input("رقم الحادث", value=seed.get("incident_no", ""), key=f"dead_inc_{g_date}_{i}")
            with b:
                place = st.text_input("مكان الحادث", value=seed.get("place", ""), key=f"dead_place_{g_date}_{i}")
                registry_no = st.text_input("رقم السجل", value=seed.get("registry_no", ""), key=f"dead_reg_{g_date}_{i}")
            with c:
                coverage = st.text_input("جهة التغطية", value=seed.get("coverage", ""), key=f"dead_cov_{g_date}_{i}")
                male = _num("ذكور", f"dead_m_{g_date}_{i}", 0 if blank_seed else seed.get("male", 0))
                female = _num("إناث", f"dead_f_{g_date}_{i}", 0 if blank_seed else seed.get("female", 0))
            dead.append({
                "name": name, "incident_no": incident_no, "place": place, "registry_no": registry_no,
                "coverage": coverage, "male": male, "female": female,
            })
        dead = [row for row in dead if not _person_row_blank(row)]

    prepared_by = st.text_input(
        "معد البيان",
        value=saved.get("prepared_by") or shift.get("officer_name") or "",
        key=f"prep_daily_{g_date}",
    )
    phone = st.text_input("رقم الجوال", value=saved.get("phone") or "", key=f"phone_daily_{g_date}")

    payload = {
        "dates": dates,
        "acc_in": acc_in, "acc_out": acc_out, "inj_in": inj_in, "inj_out": inj_out,
        "dead_in": dead_in, "dead_out": dead_out, "viol_m": viol_m, "viol_f": viol_f,
        "detain_sa": detain_sa, "detain_ns": detain_ns,
        "sev_dmg_in": sev_dmg_in, "sev_dmg_out": sev_dmg_out,
        "sev_inj_in": sev_inj_in, "sev_inj_out": sev_inj_out,
        "sev_dead_in": sev_dead_in, "sev_dead_out": sev_dead_out,
        "drv_m": drv_m, "drv_f": drv_f, "drv_sa": drv_sa, "drv_ns": drv_ns,
        "p_inj_m": p_inj_m, "p_inj_f": p_inj_f, "p_inj_sa": p_inj_sa, "p_inj_ns": p_inj_ns,
        "p_dead_m": p_dead_m, "p_dead_f": p_dead_f, "p_dead_sa": p_dead_sa, "p_dead_ns": p_dead_ns,
        "age_drv": age_drv, "age_inj": age_inj, "age_dead": age_dead, "causes": causes,
        "injured": injured, "dead": dead, "prepared_by": prepared_by, "phone": phone,
    }

    for alert in _mismatch_alerts(payload):
        st.warning(alert)

    a4_daily = build_daily_incidents_a4(payload, logo_b64)
    if st.button("💾 حفظ الوقوعات اليومية وترحيل المصابين للشهر", type="primary", use_container_width=True):
        save_daily_summary(g_date, _preserve_day_meta(g_date, {**payload, "hijri_inc": hijri_manual}))
        upsert_injured_from_daily(dates["month_key"], g_date, injured)
        _inject_local_backup_js(dates["month_key"], export_month_backup(dates["month_key"]))
        archived = push_takmeel_to_main_archive(
            form_id="tak_daily_incidents",
            html_doc=a4_daily,
            period_key=g_date,
            prepared_by=prepared_by,
            phone=phone,
            fields=payload,
            shift=shift,
        )
        if archived:
            st.success("تم الحفظ التراكمي وترحيل المصابين، وحُفظت لقطة A4 في الأرشيف الرسمي.")
        else:
            st.success("تم الحفظ التراكمي وترحيل المصابين إلى التكميل الشهري.")

    st.markdown("#### معاينة وطباعة A4")
    from khafar_pdf_slot import render_queued_pdf
    render_queued_pdf(a4_daily, file_name=f"وقوعات_{g_date}.pdf", key_prefix="tak_daily")
    render_archive_to_main_button(
        form_id="tak_daily_incidents",
        html_doc=a4_daily,
        period_key=g_date,
        prepared_by=prepared_by,
        phone=phone,
        fields=payload,
        shift=shift,
        button_key=f"tak_arch_daily_{g_date}",
    )
    render_backup_controls(dates["month_key"])


def _clear_widget_prefix(prefix: str) -> None:
    for key in list(st.session_state.keys()):
        if str(key).startswith(prefix):
            st.session_state.pop(key, None)


def _accident_form_fields(prefix: str, seed: dict | None = None) -> dict:
    seed = seed or {}
    a, b, c = st.columns(3)
    with a:
        incident_no = st.text_input("رقم الحادث", value=seed.get("incident_no", ""), key=f"{prefix}_inc")
        road_name = st.text_input("اسم الطريق", value=seed.get("road_name", ""), key=f"{prefix}_road")
        road_no = st.text_input("رقم الطريق", value=seed.get("road_no", ""), key=f"{prefix}_roadno")
        _gender_peek = st.session_state.get(f"{prefix}_gender") or seed.get("gender") or ""
        _nat_peek = st.session_state.get(f"{prefix}_nat") or seed.get("nationality") or ""
        _no_driver = "بدون سائق" in f"{_gender_peek} {_nat_peek}"
        if _no_driver and not st.session_state.get(f"{prefix}_drv_locked"):
            st.session_state[f"{prefix}_drv_n"] = 0
        drivers_count = st.number_input(
            "عدد السائقين المشتركين بالحادث",
            min_value=0,
            max_value=10,
            value=0 if _no_driver else _i(seed.get("drivers_count"), 2),
            key=f"{prefix}_drv_n",
            disabled=_no_driver,
        )
        if takmeel_driver_absent({"gender": _gender_peek, "nationality": _nat_peek}):
            st.caption(
                "لا ينطبق عدد السائقين الحاضرين عند الهروب أو المركبة المتوقفة دون سائق، ويُعتمد البيان الإحصائي دون إلزام بهوية قائد."
            )
    with b:
        sev_idx = SEVERITY_OPTIONS.index(seed["severity"]) if seed.get("severity") in SEVERITY_OPTIONS else 0
        severity = st.selectbox("جسامة الحادث", SEVERITY_OPTIONS, index=sev_idx, key=f"{prefix}_sev")
        _atype_seed = str(seed.get("accident_type") or "").strip()
        _atype_other_seed = str(seed.get("accident_type_other") or "").strip()
        if _atype_seed and _atype_seed not in ACCIDENT_STATS_TYPES:
            _atype_other_seed = _atype_other_seed or _atype_seed
            _atype_seed = "أخرى (كتابة يدوية)"
        _atype_idx = ACCIDENT_STATS_TYPES.index(_atype_seed) if _atype_seed in ACCIDENT_STATS_TYPES else 0
        accident_type = st.selectbox("نوع الحادث", ACCIDENT_STATS_TYPES, index=_atype_idx, key=f"{prefix}_atype")
        accident_type_other = ""
        if "أخرى" in str(accident_type):
            accident_type_other = st.text_input(
                "تفصيل نوع الحادث",
                value=_atype_other_seed,
                key=f"{prefix}_atype_other",
            )
        if "أخرى" in str(accident_type) and str(accident_type_other).strip():
            accident_type = str(accident_type_other).strip()
        _legacy_causes = {
            "الإرهاق أو النعاس": "الإرهاق أثناء القيادة",
            "التفحيط أو القيادة بتهور": "ممارسة التفحيط",
            "انفجار أو تلف الإطار": "انفجار الإطار",
            "خلل فني بالمكابح أو المقود": "خلل فني بالمكابح",
            "وجود حفريات أو عوائق": "وجود حفريات في الطريق",
            "قيادة غير مؤهل للقيادة": "قيادة شخص غير مؤهل للقيادة",
        }
        _cause_key = f"{prefix}_cause"
        _cause_now = st.session_state.get(_cause_key)
        _cause_fallback = next((lab for lab in CAUSE_LABELS if lab != "أخرى"), CAUSE_LABELS[0])
        if _cause_now and _cause_now not in CAUSE_LABELS:
            st.session_state[_cause_key] = _legacy_causes.get(_cause_now, _cause_fallback)
        _cause_seed = seed.get("cause_category") or seed.get("cause") or ""
        if _cause_seed not in CAUSE_LABELS:
            _cause_seed = _legacy_causes.get(_cause_seed, _cause_fallback)
        if not _cause_seed or _cause_seed == "أخرى" and not (seed.get("cause_category") == "أخرى" or seed.get("cause") == "أخرى"):
            _cause_seed = _cause_fallback
        cause_idx = CAUSE_LABELS.index(_cause_seed) if _cause_seed in CAUSE_LABELS else 0
        if CAUSE_LABELS[cause_idx] == "أخرى" and not seed.get("cause_category") and not seed.get("cause"):
            cause_idx = 0
        cause_category = st.selectbox("سبب الحادث", CAUSE_LABELS, index=cause_idx, key=_cause_key)
        cause_detail = ""
        if cause_category == "أخرى":
            cause_detail = st.text_input(
                "تفصيل السبب",
                value=seed.get("cause_detail", ""),
                key=f"{prefix}_cause_detail",
            )
    with c:
        if st.session_state.get(f"{prefix}_gender") == "مجهول / هروب":
            st.session_state[f"{prefix}_gender"] = "مجهول"
        if st.session_state.get(f"{prefix}_nat") == "مجهول / هروب":
            st.session_state[f"{prefix}_nat"] = "مجهول"
        _gender_seed = "مجهول" if seed.get("gender") == "مجهول / هروب" else seed.get("gender")
        g_idx = GENDER_DRIVER_OPTIONS.index(_gender_seed) if _gender_seed in GENDER_DRIVER_OPTIONS else 0
        gender = st.selectbox("جنس السائق", GENDER_DRIVER_OPTIONS, index=g_idx, key=f"{prefix}_gender")
        _nat_seed = "مجهول" if seed.get("nationality") == "مجهول / هروب" else seed.get("nationality")
        n_idx = NATIONALITY_DRIVER_OPTIONS.index(_nat_seed) if _nat_seed in NATIONALITY_DRIVER_OPTIONS else 0
        nationality = st.selectbox("جنسية السائق", NATIONALITY_DRIVER_OPTIONS, index=n_idx, key=f"{prefix}_nat")
        coverage = st.text_input("جهة التغطية", value=seed.get("coverage", ""), key=f"{prefix}_cov")
        place_type = st.selectbox(
            "المكان",
            ["داخل المدينة", "خارج المدينة"],
            index=0 if seed.get("place_type", "داخل المدينة") != "خارج المدينة" else 1,
            key=f"{prefix}_place",
        )
    cause_key = next((k for k, lab in CAUSE_KEYS if lab == cause_category), "other")
    print_cause = cause_detail.strip() if cause_category == "أخرى" and str(cause_detail).strip() else cause_category
    return apply_takmeel_accident_row({
        "incident_no": incident_no,
        "road_name": road_name,
        "road_no": road_no,
        "severity": severity,
        "accident_type": accident_type,
        "cause": print_cause,
        "cause_category": cause_category,
        "cause_key": cause_key,
        "cause_detail": cause_detail,
        "gender": gender,
        "nationality": nationality,
        "coverage": coverage,
        "place_type": place_type,
        "drivers_count": int(drivers_count),
    })


def render_accidents_daily(logo_b64: str, shift: dict) -> None:
    st.subheader("🚗 إحصاء الحوادث المرورية (يومي)")
    day = st.date_input("تاريخ الإحصاء", value=_today_ksa(), key="tak_day_acc")
    g_iso_preview = day.isoformat()
    saved_meta = load_daily_summary(g_iso_preview)
    hijri_manual = st.text_input(
        "تعديل التاريخ الهجري يدوياً (اختياري)",
        value=str(saved_meta.get("hijri_acc") or ""),
        key=f"hijri_acc_{g_iso_preview}",
    )
    dates = date_bundle(day, hijri_override=hijri_manual)
    g_date = dates["g_iso"]
    if hijri_manual != str(saved_meta.get("hijri_acc") or ""):
        _save_day_meta_fields(g_date, hijri_acc=hijri_manual)
    rows = deduplicate_rows(list_accidents(g_date), kind="accident")
    st.caption(f"{dates['weekday_ar']} | {dates['g_display']} م | {dates['h_display']} هـ — المحفوظ: {len(rows)}")
    flash = st.session_state.pop("_tak_acc_flash", None)
    if flash:
        st.warning(str(flash))

    edit_id = st.session_state.get(f"edit_acc_{g_date}")
    edit_row = next((r for r in rows if r.get("_id") == edit_id), None) if edit_id else None

    if edit_row:
        st.info(f"✏️ تعديل الحادث رقم السجل #{edit_id}")
        data = _accident_form_fields(f"acc_edit_{edit_id}", edit_row)
        c1, c2 = st.columns(2)
        with c1:
            if st.button("💾 حفظ التعديل", use_container_width=True, key=f"acc_edit_save_{edit_id}"):
                ok, msg = update_accident(edit_id, data)
                if not ok:
                    st.session_state["_tak_acc_flash"] = msg
                    st.rerun()
                st.session_state.pop(f"edit_acc_{g_date}", None)
                _clear_widget_prefix(f"acc_edit_{edit_id}")
                st.rerun()
        with c2:
            if st.button("إلغاء التعديل", use_container_width=True, key=f"acc_edit_cancel_{edit_id}"):
                st.session_state.pop(f"edit_acc_{g_date}", None)
                st.rerun()
    else:
        add_nonce = int(st.session_state.get(f"acc_add_nonce_{g_date}") or 0)
        data = _accident_form_fields(f"acc_add_{g_date}_{add_nonce}")
        if st.button("➕ إضافة وحفظ فوري", use_container_width=True, key=f"acc_add_save_{g_date}_{add_nonce}"):
            ok, msg = add_accident(g_date, data)
            if not ok:
                st.session_state["_tak_acc_flash"] = msg
                st.rerun()
            _clear_widget_prefix(f"acc_add_{g_date}_{add_nonce}")
            st.session_state[f"acc_add_nonce_{g_date}"] = add_nonce + 1
            st.rerun()

    for r in rows:
        cols = st.columns([7, 1, 1])
        with cols[0]:
            st.write(
                f"{_tak_dash(r.get('incident_no'))} | {_tak_dash(r.get('road_name'))} | {_tak_dash(r.get('severity'))} | {_tak_dash(r.get('cause'))} | "
                f"{_tak_dash(r.get('gender'))} | {_tak_dash(r.get('nationality'))} | سائقون:{_tak_dash(r.get('drivers_count'), '0')} | {_tak_dash(r.get('coverage'))}"
            )
        with cols[1]:
            if st.button("✏️", key=f"edit_acc_btn_{r['_id']}"):
                st.session_state[f"edit_acc_{g_date}"] = r["_id"]
                st.rerun()
        with cols[2]:
            if st.button("🗑️", key=f"del_acc_{r['_id']}"):
                delete_accident(r["_id"])
                st.rerun()

    prepared_by = st.text_input(
        "معد البيان",
        value=saved_meta.get("acc_prepared_by") or shift.get("officer_name") or "",
        key=f"prep_acc_{g_date}",
    )
    phone = st.text_input(
        "رقم الجوال",
        value=saved_meta.get("acc_phone") or "",
        key=f"phone_acc_{g_date}",
    )
    _save_day_meta_fields(
        g_date,
        acc_prepared_by=prepared_by,
        acc_phone=phone,
        hijri_acc=hijri_manual,
    )
    rows = deduplicate_rows(rows, kind="accident")
    a4_acc = build_accidents_a4(rows, dates, prepared_by, phone, logo_b64)
    from khafar_pdf_slot import render_queued_pdf
    render_queued_pdf(a4_acc, file_name=f"حوادث_{g_date}.pdf", key_prefix="tak_acc")
    render_archive_to_main_button(
        form_id="tak_accidents_daily",
        html_doc=a4_acc,
        period_key=g_date,
        prepared_by=prepared_by,
        phone=phone,
        fields={"rows": rows, "dates": dates},
        shift=shift,
        button_key=f"tak_arch_acc_{g_date}",
    )
    render_backup_controls(dates["month_key"])


def _violation_form_fields(prefix: str, seed: dict | None = None) -> dict:
    seed = seed or {}
    a, b = st.columns(2)
    with a:
        incident_no = st.text_input("رقم الحادث", value=seed.get("incident_no", ""), key=f"{prefix}_inc")
        violation_no = st.text_input("رقم المخالفة", value=seed.get("violation_no", ""), key=f"{prefix}_vno")
        gender = st.selectbox(
            "جنس المخالف",
            ["ذكر", "أنثى"],
            index=0 if seed.get("gender", "ذكر") != "أنثى" else 1,
            key=f"{prefix}_gender",
        )
    with b:
        violation_type = st.text_input("نوع المخالفة", value=seed.get("violation_type", ""), key=f"{prefix}_vtype")
        at_seed = seed.get("accident_type", "تلفيات")
        at_idx = VIOLATION_ACCIDENT_TYPES.index(at_seed) if at_seed in VIOLATION_ACCIDENT_TYPES else 0
        if at_seed and at_seed not in VIOLATION_ACCIDENT_TYPES and seed.get("accident_type_other"):
            at_idx = VIOLATION_ACCIDENT_TYPES.index("أخرى (كتابة يدوية)")
        accident_type = st.selectbox("نوع الحادث", VIOLATION_ACCIDENT_TYPES, index=at_idx, key=f"{prefix}_atype")
        accident_type_other = ""
        if "أخرى" in str(accident_type):
            accident_type_other = st.text_input(
                "تفصيل نوع الحادث",
                value=seed.get("accident_type_other", "") if "أخرى" in str(at_seed) or seed.get("accident_type_other") else seed.get("accident_type_other", ""),
                key=f"{prefix}_atype_other",
            )
    final_type = accident_type_other.strip() if "أخرى" in accident_type and str(accident_type_other).strip() else accident_type
    return {
        "incident_no": incident_no,
        "violation_no": violation_no,
        "violation_type": violation_type,
        "accident_type": final_type,
        "accident_type_choice": accident_type,
        "accident_type_other": accident_type_other,
        "gender": gender,
    }


def render_violations_daily(logo_b64: str, shift: dict) -> None:
    st.subheader("📑 إحصاء المخالفات المقترنة بالحوادث (يومي)")
    day = st.date_input("تاريخ المخالفات", value=_today_ksa(), key="tak_day_viol")
    g_iso_preview = day.isoformat()
    saved_meta = load_daily_summary(g_iso_preview)
    hijri_manual = st.text_input(
        "تعديل التاريخ الهجري يدوياً (اختياري)",
        value=str(saved_meta.get("hijri_viol") or ""),
        key=f"hijri_viol_{g_iso_preview}",
    )
    dates = date_bundle(day, hijri_override=hijri_manual)
    g_date = dates["g_iso"]
    if hijri_manual != str(saved_meta.get("hijri_viol") or ""):
        _save_day_meta_fields(g_date, hijri_viol=hijri_manual)
    rows = deduplicate_rows(list_violations(g_date), kind="violation")
    st.caption(f"{dates['weekday_ar']} | {dates['g_display']} م | {dates['h_display']} هـ — المحفوظ: {len(rows)}")
    flash = st.session_state.pop("_tak_viol_flash", None)
    if flash:
        st.warning(str(flash))

    edit_id = st.session_state.get(f"edit_viol_{g_date}")
    edit_row = next((r for r in rows if r.get("_id") == edit_id), None) if edit_id else None
    if edit_row:
        st.info(f"✏️ تعديل المخالفة #{edit_id}")
        with st.form(f"viol_edit_form_{edit_id}"):
            data = _violation_form_fields(f"viol_edit_{edit_id}", edit_row)
            c1, c2 = st.columns(2)
            with c1:
                if st.form_submit_button("💾 حفظ التعديل", use_container_width=True):
                    ok, msg = update_violation(edit_id, data)
                    if not ok:
                        st.session_state["_tak_viol_flash"] = msg
                        st.rerun()
                    st.session_state.pop(f"edit_viol_{g_date}", None)
                    _clear_widget_prefix(f"viol_edit_{edit_id}")
                    st.rerun()
            with c2:
                if st.form_submit_button("إلغاء التعديل", use_container_width=True):
                    st.session_state.pop(f"edit_viol_{g_date}", None)
                    st.rerun()
    else:
        add_nonce = int(st.session_state.get(f"viol_add_nonce_{g_date}") or 0)
        with st.form(f"viol_add_form_{g_date}_{add_nonce}", clear_on_submit=True):
            data = _violation_form_fields(f"viol_add_{g_date}_{add_nonce}")
            if st.form_submit_button("➕ إضافة وحفظ فوري", use_container_width=True):
                ok, msg = add_violation(g_date, data)
                if not ok:
                    st.session_state["_tak_viol_flash"] = msg
                    st.rerun()
                _clear_widget_prefix(f"viol_add_{g_date}_{add_nonce}")
                st.session_state[f"viol_add_nonce_{g_date}"] = add_nonce + 1
                st.rerun()

    for r in rows:
        cols = st.columns([7, 1, 1])
        with cols[0]:
            st.write(
                f"{_tak_dash(r.get('incident_no'))} | {_tak_dash(r.get('violation_no'))} | {_tak_dash(r.get('violation_type'))} | "
                f"{_tak_dash(r.get('accident_type'))} | {_tak_dash(r.get('gender'), 'ذكر')}"
            )
        with cols[1]:
            if st.button("✏️", key=f"edit_viol_btn_{r['_id']}"):
                st.session_state[f"edit_viol_{g_date}"] = r["_id"]
                st.rerun()
        with cols[2]:
            if st.button("🗑️", key=f"del_viol_{r['_id']}"):
                delete_violation(r["_id"])
                st.rerun()

    prepared_by = st.text_input(
        "معد البيان",
        value=saved_meta.get("viol_prepared_by") or shift.get("officer_name") or "",
        key=f"prep_viol_{g_date}",
    )
    phone = st.text_input(
        "رقم الجوال",
        value=saved_meta.get("viol_phone") or "",
        key=f"phone_viol_{g_date}",
    )
    _save_day_meta_fields(
        g_date,
        viol_prepared_by=prepared_by,
        viol_phone=phone,
        hijri_viol=hijri_manual,
    )
    rows = deduplicate_rows(rows, kind="violation")
    a4_viol = build_violations_a4(rows, dates, prepared_by, phone, logo_b64)
    from khafar_pdf_slot import render_queued_pdf
    render_queued_pdf(a4_viol, file_name=f"مخالفات_{g_date}.pdf", key_prefix="tak_viol")
    render_archive_to_main_button(
        form_id="tak_violations_daily",
        html_doc=a4_viol,
        period_key=g_date,
        prepared_by=prepared_by,
        phone=phone,
        fields={"rows": rows, "dates": dates},
        shift=shift,
        button_key=f"tak_arch_viol_{g_date}",
    )
    render_backup_controls(dates["month_key"])


def render_injured_monthly(logo_b64: str, shift: dict) -> None:
    st.subheader("🏥 تكميل المصابين المنومين (+24 ساعة) — شهري تراكمي")
    today = _today_ksa()
    year = st.number_input("السنة", min_value=2020, max_value=2100, value=today.year, key="tak_year")
    month = st.selectbox(
        "الشهر",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: AR_MONTHS[m],
        key="tak_month",
    )
    month_key = f"{int(year)}-{int(month):02d}"
    cases = list_injured(month_key)
    st.markdown("#### سجل متابعة مصابي الشهر المرحّلين من الوقوعات اليومية")
    if not cases:
        st.info("لا توجد حالات مرحّلة لهذا الشهر بعد.")
    edit_inj_id = st.session_state.get(f"edit_inj_{month_key}")
    for c in cases:
        with st.expander(f"{c.get('name')} — حادث {c.get('incident_no')} — {c.get('hospital_status')}", expanded=c.get("id") == edit_inj_id):
            if edit_inj_id == c.get("id"):
                a, b = st.columns(2)
                with a:
                    name = st.text_input("الاسم", value=c.get("name") or "", key=f"e_name_{c['id']}")
                    incident_no = st.text_input("رقم الحادث", value=c.get("incident_no") or "", key=f"e_inc_{c['id']}")
                    place = st.text_input("مكان الحادث", value=c.get("place") or "", key=f"e_place_{c['id']}")
                    registry_no = st.text_input("رقم السجل", value=c.get("registry_no") or "", key=f"e_reg_{c['id']}")
                    coverage = st.text_input("جهة التغطية", value=c.get("coverage") or "", key=f"e_cov_{c['id']}")
                with b:
                    place_type = st.selectbox(
                        "تصنيف المكان",
                        ["داخل المدينة", "خارج المدينة"],
                        index=0 if c.get("place_type") != "خارج المدينة" else 1,
                        key=f"e_pt_{c['id']}",
                    )
                    gender = st.selectbox(
                        "الجنس",
                        ["ذكر", "أنثى"],
                        index=0 if c.get("gender") != "أنثى" else 1,
                        key=f"e_g_{c['id']}",
                    )
                    nationality = st.selectbox(
                        "الجنسية",
                        ["سعودي", "غير سعودي", "مجهول"],
                        index=["سعودي", "غير سعودي", "مجهول"].index(c["nationality"]) if c.get("nationality") in ["سعودي", "غير سعودي", "مجهول"] else 0,
                        key=f"e_n_{c['id']}",
                    )
                    age_group = st.selectbox(
                        "الفئة العمرية",
                        AGE_BUCKETS,
                        index=AGE_BUCKETS.index(_normalize_age_bucket(c.get("age_group"))),
                        key=f"e_age_{c['id']}",
                    )
                    hospital_status = st.selectbox(
                        "حالة التنويم",
                        HOSPITAL_STATUS,
                        index=HOSPITAL_STATUS.index(c["hospital_status"]) if c.get("hospital_status") in HOSPITAL_STATUS else 0,
                        key=f"e_hs_{c['id']}",
                    )
                bc1, bc2, bc3 = st.columns(3)
                with bc1:
                    if st.button("💾 حفظ التعديل", key=f"save_edit_inj_{c['id']}"):
                        update_injured_case(c["id"], {
                            "name": name, "incident_no": incident_no, "place": place,
                            "registry_no": registry_no, "coverage": coverage, "place_type": place_type,
                            "gender": gender, "nationality": nationality, "age_group": age_group,
                            "hospital_status": hospital_status, "accident_date": c.get("accident_date") or "",
                        })
                        st.session_state.pop(f"edit_inj_{month_key}", None)
                        st.rerun()
                with bc2:
                    if st.button("إلغاء", key=f"cancel_edit_inj_{c['id']}"):
                        st.session_state.pop(f"edit_inj_{month_key}", None)
                        st.rerun()
                with bc3:
                    if st.button("🗑️ حذف", key=f"del_inj_edit_{c['id']}"):
                        delete_injured(c["id"])
                        st.session_state.pop(f"edit_inj_{month_key}", None)
                        st.rerun()
            else:
                st.write(
                    f"المكان: {_tak_dash(c.get('place'))} ({_tak_dash(c.get('place_type'))}) | {_tak_dash(c.get('gender'))} | {_tak_dash(c.get('nationality'))} | {_tak_dash(c.get('age_group'))}"
                )
                new_status = st.selectbox(
                    "تحديث الحالة",
                    HOSPITAL_STATUS,
                    index=HOSPITAL_STATUS.index(c.get("hospital_status")) if c.get("hospital_status") in HOSPITAL_STATUS else 0,
                    key=f"st_{c['id']}",
                )
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("💾 حفظ الحالة", key=f"save_st_{c['id']}"):
                        update_injured_status(c["id"], new_status)
                        st.rerun()
                with b2:
                    if st.button("✏️ تعديل", key=f"edit_inj_btn_{c['id']}"):
                        st.session_state[f"edit_inj_{month_key}"] = c["id"]
                        st.rerun()
                with b3:
                    if st.button("🗑️", key=f"del_inj_{c['id']}"):
                        delete_injured(c["id"])
                        st.rerun()

    with st.expander("➕ إضافة حالة يدوية"):
        a, b = st.columns(2)
        with a:
            name = st.text_input("اسم المصاب", key=f"man_name_{month_key}")
            incident_no = st.text_input("رقم الحادث", key=f"man_inc_{month_key}")
            place = st.text_input("مكان الحادث التفصيلي", key=f"man_place_{month_key}")
            registry_no = st.text_input("رقم السجل", key=f"man_reg_{month_key}")
        with b:
            place_type = st.selectbox("تصنيف المكان", ["داخل المدينة", "خارج المدينة"], key=f"man_pt_{month_key}")
            gender = st.selectbox("الجنس", ["ذكر", "أنثى"], key=f"man_g_{month_key}")
            nationality = st.selectbox("الجنسية", ["سعودي", "غير سعودي", "مجهول"], key=f"man_n_{month_key}")
            age_group = st.selectbox("الفئة العمرية", AGE_BUCKETS, key=f"man_age_{month_key}")
            coverage = st.text_input("جهة التغطية", key=f"man_cov_{month_key}")
            hospital_status = st.selectbox("حالة التنويم", HOSPITAL_STATUS, index=1, key=f"man_hs_{month_key}")
        if st.button("حفظ الحالة اليدوية", type="primary"):
            add_injured_manual(month_key, {
                "name": name, "incident_no": incident_no, "place": place, "registry_no": registry_no,
                "place_type": place_type, "gender": gender, "nationality": nationality,
                "age_group": age_group, "coverage": coverage, "hospital_status": hospital_status,
                "accident_date": _today_ksa().isoformat(), "source_day": "manual",
            })
            st.rerun()

    stats = compute_monthly_stats(list_injured(month_key))
    meta = load_monthly_meta(month_key)
    mk = f"{month_key}_{stats.get('approved_count', 0)}"
    st.markdown("#### الإجماليات المحسوبة (+24 ساعة) — قابلة للتعديل")
    e1, e2, e3 = st.columns(3)
    with e1:
        stats["accidents_in"] = _num("حوادث داخل", f"m_acc_in_{mk}", meta.get("accidents_in", stats["accidents_in"]))
        stats["accidents_out"] = _num("حوادث خارج", f"m_acc_out_{mk}", meta.get("accidents_out", stats["accidents_out"]))
        stats["accidents_total"] = stats["accidents_in"] + stats["accidents_out"]
        st.info(f"مجموع الحوادث: {stats['accidents_total']}")
    with e2:
        stats["injured_in"] = _num("مصابون داخل", f"m_inj_in_{mk}", meta.get("injured_in", stats["injured_in"]))
        stats["injured_out"] = _num("مصابون خارج", f"m_inj_out_{mk}", meta.get("injured_out", stats["injured_out"]))
        stats["injured_total"] = stats["injured_in"] + stats["injured_out"]
        stats["male"] = _num("ذكور", f"m_male_{mk}", meta.get("male", stats["male"]))
        stats["female"] = _num("إناث", f"m_female_{mk}", meta.get("female", stats["female"]))
    with e3:
        stats["saudi"] = _num("سعودي", f"m_sa_{mk}", meta.get("saudi", stats["saudi"]))
        stats["nonsaudi"] = _num("غير سعودي", f"m_ns_{mk}", meta.get("nonsaudi", stats["nonsaudi"]))
        stats["unknown"] = _num("مجهول", f"m_unk_{mk}", meta.get("unknown", stats.get("unknown", 0)))
        ages = dict(stats.get("ages") or {})
        for bucket in AGE_BUCKETS:
            _meta_ages = meta.get("ages") or {}
        _seed_age = _meta_ages.get(bucket, ages.get(bucket, 0))
        if not _seed_age:
            for _old_age, _new_age in AGE_BUCKET_ALIASES.items():
                if _new_age == bucket and _meta_ages.get(_old_age):
                    _seed_age = _meta_ages.get(_old_age)
                    break
        ages[bucket] = _num(bucket, f"m_age_{bucket}_{mk}", _seed_age)
        stats["ages"] = ages

    prepared_by = st.text_input(
        "معد البيان",
        value=meta.get("prepared_by") or shift.get("officer_name") or "",
        key=f"prep_mon_{mk}",
    )
    phone = st.text_input("رقم الجوال", value=meta.get("phone") or "", key=f"phone_mon_{mk}")
    a4_mon = build_monthly_injured_a4(stats, AR_MONTHS[int(month)], int(year), prepared_by, phone, logo_b64)
    if st.button("💾 حفظ إجماليات الشهر", type="primary", use_container_width=True):
        save_monthly_meta(month_key, {**stats, "prepared_by": prepared_by, "phone": phone})
        _inject_local_backup_js(month_key, export_month_backup(month_key))
        archived = push_takmeel_to_main_archive(
            form_id="tak_injured_monthly",
            html_doc=a4_mon,
            period_key=month_key,
            prepared_by=prepared_by,
            phone=phone,
            fields=stats,
            shift=shift,
        )
        if archived:
            st.success("تم حفظ إجماليات الشهر ولقطة A4 في الأرشيف الرسمي.")
        else:
            st.success("تم حفظ إجماليات الشهر.")

    from khafar_pdf_slot import render_queued_pdf
    render_queued_pdf(a4_mon, file_name=f"تكميل_{month_key}.pdf", key_prefix="tak_mon")
    render_archive_to_main_button(
        form_id="tak_injured_monthly",
        html_doc=a4_mon,
        period_key=month_key,
        prepared_by=prepared_by,
        phone=phone,
        fields=stats,
        shift=shift,
        button_key=f"tak_arch_mon_{month_key}",
    )
    render_backup_controls(month_key)


def _positive_tox_form_fields(prefix: str, seed: dict | None = None) -> dict:
    seed = seed or {}
    a, b = st.columns(2)
    with a:
        incident_no = st.text_input("رقم الحادث", value=str(seed.get("incident_no") or ""), key=f"{prefix}_inc")
        case_date = st.text_input(
            "التاريخ",
            value=str(seed.get("case_date") or _today_ksa().strftime("%Y/%m/%d")),
            key=f"{prefix}_date",
        )
        result_status = st.text_input(
            "النتيجة",
            value=str(seed.get("result_status") or "إيجابية"),
            key=f"{prefix}_res",
        )
        cases_count = int(
            st.number_input(
                "العدد",
                min_value=0,
                step=1,
                value=_i(seed.get("cases_count"), 0),
                key=f"{prefix}_cnt",
            )
        )
    with b:
        drugs_detail = st.text_input(
            "مخدرات (المادة والتركيز ng/ml أو 0)",
            value=str(seed.get("drugs_detail") if seed.get("drugs_detail") not in (None, "") else "0"),
            key=f"{prefix}_drg",
        )
        alcohol_detail = st.text_input(
            "مسكرات (أو 0)",
            value=str(seed.get("alcohol_detail") if seed.get("alcohol_detail") not in (None, "") else "0"),
            key=f"{prefix}_alc",
        )
        combined_opts = [TOX_CHOICE_PLACEHOLDER] + TOX_COMBINED_OPTIONS
        seed_cls = str(seed.get("combined_class") or "")
        combined_class = st.selectbox(
            "مخدرات + مسكرات",
            combined_opts,
            index=combined_opts.index(seed_cls) if seed_cls in combined_opts else 0,
            key=f"{prefix}_cls",
        )
        analysis_code = st.text_input(
            "نوع / رمز التحليل",
            value=str(seed.get("analysis_code") or ""),
            key=f"{prefix}_code",
            placeholder="DOAZ2604058",
        )
    return {
        "incident_no": incident_no,
        "case_date": case_date,
        "result_status": result_status or "إيجابية",
        "cases_count": cases_count,
        "drugs_detail": drugs_detail if drugs_detail not in (None, "") else "0",
        "alcohol_detail": alcohol_detail if alcohol_detail not in (None, "") else "0",
        "combined_class": combined_class,
        "analysis_code": analysis_code,
    }


def render_positive_tox_monthly(logo_b64: str, shift: dict) -> None:
    st.subheader("🧪 بيان الحالات الإيجابية للمخدرات والمسكرات (شهري)")
    today = _today_ksa()
    year = st.number_input("السنة", min_value=2020, max_value=2100, value=today.year, key="tak_tox_year")
    month = st.selectbox(
        "الشهر",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: AR_MONTHS[m],
        key="tak_tox_month",
    )
    month_key = f"{int(year)}-{int(month):02d}"
    cases = list_positive_tox_cases(month_key)
    saved = resolve_positive_tox_summary(month_key, cases)
    st.caption(f"شهر {AR_MONTHS[int(month)]} {int(year)}م — الحالات المحفوظة: {len(cases)}")
    flash = st.session_state.pop("_tak_tox_flash", None)
    if flash:
        st.warning(str(flash))

    edit_id = st.session_state.get(f"edit_tox_{month_key}")
    edit_row = next((r for r in cases if r.get("id") == edit_id), None) if edit_id else None
    if edit_row:
        st.info(f"تعديل الحالة رقم {edit_row.get('incident_no') or edit_id}")
        with st.form(f"tox_edit_form_{edit_id}"):
            data = _positive_tox_form_fields(f"tox_edit_{edit_id}", edit_row)
            c1, c2, c3 = st.columns(3)
            with c1:
                save_edit = st.form_submit_button("حفظ التعديل", width="stretch")
            with c2:
                cancel_edit = st.form_submit_button("إلغاء التعديل", width="stretch")
            with c3:
                delete_edit = st.form_submit_button("حذف الحالة", width="stretch")
            if save_edit:
                if data.get("combined_class") == TOX_CHOICE_PLACEHOLDER:
                    st.session_state["_tak_tox_flash"] = "حدد تصنيف مخدرات + مسكرات بدقة قبل الحفظ."
                    st.rerun()
                ok, msg = update_positive_tox_case(int(edit_id), data)
                if not ok:
                    st.session_state["_tak_tox_flash"] = msg
                    st.rerun()
                st.session_state.pop(f"edit_tox_{month_key}", None)
                st.rerun()
            if cancel_edit:
                st.session_state.pop(f"edit_tox_{month_key}", None)
                st.rerun()
            if delete_edit:
                delete_positive_tox_case(int(edit_id))
                st.session_state.pop(f"edit_tox_{month_key}", None)
                st.rerun()
    else:
        add_nonce = int(st.session_state.get(f"tox_add_nonce_{month_key}") or 0)
        with st.form(f"tox_add_form_{month_key}_{add_nonce}", clear_on_submit=True):
            data = _positive_tox_form_fields(f"tox_add_{month_key}_{add_nonce}")
            if st.form_submit_button("إضافة الحالة الإيجابية", width="stretch"):
                if data.get("combined_class") == TOX_CHOICE_PLACEHOLDER:
                    st.session_state["_tak_tox_flash"] = "حدد تصنيف مخدرات + مسكرات بدقة قبل الحفظ."
                    st.rerun()
                ok, msg = add_positive_tox_case(month_key, data)
                if not ok:
                    st.session_state["_tak_tox_flash"] = msg
                    st.rerun()
                st.session_state[f"tox_add_nonce_{month_key}"] = add_nonce + 1
                st.rerun()

    if not cases:
        st.info("لا توجد حالات إيجابية محفوظة لهذا الشهر. سيظهر في الطباعة صف لا يوجد / ٠.")
    for row in cases:
        cols = st.columns([7, 1, 1])
        with cols[0]:
            st.write(
                f"{_tak_dash(row.get('incident_no'))} | {_tak_dash(row.get('case_date'))} | {_tak_dash(row.get('result_status'))} | "
                f"العدد {_tak_dash(row.get('cases_count'), '0')} | {_tak_dash(row.get('drugs_detail'))} | {_tak_dash(row.get('alcohol_detail'))} | "
                f"{_tak_dash(row.get('combined_class'))} | {_tak_dash(row.get('analysis_code'))}"
            )
        with cols[1]:
            if st.button("تعديل", key=f"edit_tox_btn_{row['id']}"):
                st.session_state[f"edit_tox_{month_key}"] = row["id"]
                st.rerun()
        with cols[2]:
            if st.button("حذف", key=f"del_tox_{row['id']}"):
                delete_positive_tox_case(int(row["id"]))
                st.rerun()

    auto = compute_positive_tox_auto(cases)
    mk = f"{month_key}_{len(cases)}_{auto['drugs_pos']}_{auto['alcohol_pos']}_{saved.get('drugs_pos')}_{saved.get('alcohol_pos')}"
    st.markdown("#### البيان الإجمالي — يُحسب الإيجابي والإجمالي تلقائياً مع إمكانية التعديل")
    d1, d2 = st.columns(2)
    with d1:
        st.markdown("**عدد الحالات (المخدرات)**")
        drugs_neg = _num("سلبي (المخدرات)", f"tox_dn_{mk}", saved.get("drugs_neg", 0))
        drugs_pos = _num("إيجابي (المخدرات)", f"tox_dp_{mk}", saved.get("drugs_pos", auto["drugs_pos"]))
        drugs_total_default = saved.get("drugs_total", drugs_neg + drugs_pos)
        drugs_total = _num("الإجمالي (المخدرات)", f"tox_dt_{mk}", drugs_total_default)
        st.caption(f"الاحتساب التلقائي للإيجابي: {auto['drugs_pos']} — الإجمالي المقترح: {drugs_neg + drugs_pos}")
    with d2:
        st.markdown("**عدد الحالات (مسكرات)**")
        alcohol_neg = _num("سلبي (مسكرات)", f"tox_an_{mk}", saved.get("alcohol_neg", 0))
        alcohol_pos = _num("إيجابي (مسكرات)", f"tox_ap_{mk}", saved.get("alcohol_pos", auto["alcohol_pos"]))
        alcohol_total_default = saved.get("alcohol_total", alcohol_neg + alcohol_pos)
        alcohol_total = _num("الإجمالي (مسكرات)", f"tox_at_{mk}", alcohol_total_default)
        st.caption(f"الاحتساب التلقائي للإيجابي: {auto['alcohol_pos']} — الإجمالي المقترح: {alcohol_neg + alcohol_pos}")

    prepared_by = st.text_input(
        "معد البيان",
        value=saved.get("prepared_by") or shift.get("officer_name") or "",
        key=f"prep_tox_{mk}",
    )
    phone = st.text_input("رقم الجوال", value=saved.get("phone") or "", key=f"phone_tox_{mk}")
    summary = {
        "drugs_neg": drugs_neg,
        "drugs_pos": drugs_pos,
        "drugs_total": drugs_total,
        "alcohol_neg": alcohol_neg,
        "alcohol_pos": alcohol_pos,
        "alcohol_total": alcohol_total,
        "prepared_by": prepared_by,
        "phone": phone,
    }
    if st.button("حفظ الإجماليات الشهرية", type="primary", width="stretch", key=f"save_tox_sum_{month_key}"):
        save_positive_tox_summary(month_key, summary)
        archived = push_takmeel_to_main_archive(
            form_id="tak_positive_tox_monthly",
            html_doc=build_positive_tox_a4(cases, summary, AR_MONTHS[int(month)], int(year), logo_b64),
            period_key=month_key,
            prepared_by=prepared_by,
            phone=phone,
            fields={"cases": cases, "summary": summary, "month_key": month_key},
            shift=shift,
        )
        if archived:
            st.success("تم حفظ إجماليات الشهر ولقطة A4 في الأرشيف الرسمي.")
        else:
            st.success("تم حفظ إجماليات الشهر.")

    a4_tox = build_positive_tox_a4(cases, summary, AR_MONTHS[int(month)], int(year), logo_b64)
    from khafar_pdf_slot import render_queued_pdf
    render_queued_pdf(
        a4_tox,
        file_name=f"حالات_إيجابية_{month_key}.pdf",
        key_prefix="tak_tox",
    )
    render_archive_to_main_button(
        form_id="tak_positive_tox_monthly",
        html_doc=a4_tox,
        period_key=month_key,
        prepared_by=prepared_by,
        phone=phone,
        fields={"cases": cases, "summary": summary, "month_key": month_key},
        shift=shift,
        button_key=f"tak_arch_tox_{month_key}",
    )


def _tak_coerce_jsonish(value):
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in "{[":
            try:
                return json.loads(text)
            except Exception:
                return value
    return value


def _tak_parse_day(value) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    digits = re.sub(r"[^0-9]", "", text)
    for fmt, sample in (("%Y-%m-%d", text[:10]), ("%Y/%m/%d", text[:10]), ("%Y%m%d", digits[:8])):
        try:
            return datetime.strptime(sample, fmt).date()
        except Exception:
            continue
    return None


def _tak_parse_month(value) -> tuple[int, int] | None:
    text = str(value or "").strip()
    if not text:
        return None
    m = re.match(r"^(\d{4})[-/](\d{1,2})$", text)
    if m:
        year, month = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12:
            return year, month
    day = _tak_parse_day(text)
    if day:
        return day.year, day.month
    return None


def _tak_session_set(key: str, value) -> None:
    if value is None:
        return
    try:
        st.session_state[key] = value
    except Exception:
        pass


def apply_takmeel_archive_recall(fid: str, fields: dict | None) -> None:
    """عبّئ حقول نموذج التكميل المستدعى من الأرشيف في مفاتيح جلسة takmeel.py."""
    init_takmeel_db()
    raw = dict(fields or {})
    data = {str(k): _tak_coerce_jsonish(v) for k, v in raw.items()}
    period = str(data.get("period_key") or data.get("g_date") or data.get("month_key") or "").strip()
    dates = data.get("dates") if isinstance(data.get("dates"), dict) else {}
    if not period:
        period = str(dates.get("g_iso") or dates.get("month_key") or "").strip()
    prepared_by = str(data.get("prepared_by") or "").strip()
    phone = str(data.get("phone") or "").strip()
    form_id = str(fid or "").strip()

    if form_id == "tak_daily_incidents":
        day = _tak_parse_day(period) or _tak_parse_day(dates.get("g_iso")) or _today_ksa()
        g_date = day.isoformat()
        _tak_session_set("tak_day_inc", day)
        seed = dict(data)
        seed.pop("dates", None)
        try:
            save_daily_summary(g_date, {**load_daily_summary(g_date), **seed, "prepared_by": prepared_by, "phone": phone})
        except Exception:
            _ARCHIVE_LOG.warning("takmeel daily recall persist failed", exc_info=True)
        _tak_session_set("_tak_daily_seed", seed)
        int_keys = (
            "acc_in", "acc_out", "inj_in", "inj_out", "dead_in", "dead_out",
            "viol_m", "viol_f", "detain_sa", "detain_ns",
            "sev_dmg_in", "sev_dmg_out", "sev_inj_in", "sev_inj_out", "sev_dead_in", "sev_dead_out",
            "drv_m", "drv_f", "drv_sa", "drv_ns",
            "p_inj_m", "p_inj_f", "p_inj_sa", "p_inj_ns",
            "p_dead_m", "p_dead_f", "p_dead_sa", "p_dead_ns",
        )
        for key in int_keys:
            if key in seed:
                try:
                    _tak_session_set(f"{key}_{g_date}", _i(seed.get(key), 0))
                except Exception:
                    pass
        for nest in ("age_drv", "age_inj", "age_dead"):
            block = seed.get(nest) if isinstance(seed.get(nest), dict) else {}
            for sub_key, sub_val in block.items():
                try:
                    _tak_session_set(f"{nest}_{sub_key}_{g_date}", _i(sub_val, 0))
                except Exception:
                    pass
        causes = seed.get("causes") if isinstance(seed.get("causes"), dict) else {}
        for sub_key, sub_val in causes.items():
            try:
                _tak_session_set(f"cause_{sub_key}_{g_date}", _i(sub_val, 0))
            except Exception:
                pass
        injured = seed.get("injured") if isinstance(seed.get("injured"), list) else []
        dead = seed.get("dead") if isinstance(seed.get("dead"), list) else []
        _tak_session_set(f"inj_rows_n_{g_date}", len(injured))
        _tak_session_set(f"dead_rows_n_{g_date}", len(dead))
        if prepared_by:
            _tak_session_set(f"prep_daily_{g_date}", prepared_by)
        if phone:
            _tak_session_set(f"phone_daily_{g_date}", phone)
        return

    if form_id == "tak_accidents_daily":
        day = _tak_parse_day(period) or _tak_parse_day(dates.get("g_iso")) or _today_ksa()
        g_date = day.isoformat()
        _tak_session_set("tak_day_acc", day)
        rows = data.get("rows") if isinstance(data.get("rows"), list) else []
        for row in rows:
            if not isinstance(row, dict):
                continue
            clean = dict(row)
            clean.pop("_id", None)
            try:
                add_accident(g_date, clean)
            except Exception:
                _ARCHIVE_LOG.warning("takmeel accident recall row failed", exc_info=True)
        if prepared_by:
            _tak_session_set(f"prep_acc_{g_date}", prepared_by)
        if phone:
            _tak_session_set(f"phone_acc_{g_date}", phone)
        return

    if form_id == "tak_violations_daily":
        day = _tak_parse_day(period) or _tak_parse_day(dates.get("g_iso")) or _today_ksa()
        g_date = day.isoformat()
        _tak_session_set("tak_day_viol", day)
        rows = data.get("rows") if isinstance(data.get("rows"), list) else []
        for row in rows:
            if not isinstance(row, dict):
                continue
            clean = dict(row)
            clean.pop("_id", None)
            try:
                add_violation(g_date, clean)
            except Exception:
                _ARCHIVE_LOG.warning("takmeel violation recall row failed", exc_info=True)
        if prepared_by:
            _tak_session_set(f"prep_viol_{g_date}", prepared_by)
        if phone:
            _tak_session_set(f"phone_viol_{g_date}", phone)
        return

    if form_id == "tak_injured_monthly":
        parsed = _tak_parse_month(period) or _tak_parse_month(data.get("month_key"))
        today = _today_ksa()
        year, month = parsed if parsed else (today.year, today.month)
        month_key = f"{int(year)}-{int(month):02d}"
        _tak_session_set("tak_year", int(year))
        _tak_session_set("tak_month", int(month))
        cases = data.get("cases") if isinstance(data.get("cases"), list) else []
        for item in cases:
            if isinstance(item, dict):
                try:
                    add_injured_manual(month_key, item)
                except Exception:
                    _ARCHIVE_LOG.warning("takmeel injured recall row failed", exc_info=True)
        try:
            save_monthly_meta(month_key, {**data, "prepared_by": prepared_by, "phone": phone})
        except Exception:
            _ARCHIVE_LOG.warning("takmeel monthly meta recall failed", exc_info=True)
        return

    if form_id == "tak_positive_tox_monthly":
        parsed = _tak_parse_month(period) or _tak_parse_month(data.get("month_key"))
        today = _today_ksa()
        year, month = parsed if parsed else (today.year, today.month)
        month_key = f"{int(year)}-{int(month):02d}"
        _tak_session_set("tak_tox_year", int(year))
        _tak_session_set("tak_tox_month", int(month))
        cases = data.get("cases") if isinstance(data.get("cases"), list) else []
        for item in cases:
            if isinstance(item, dict):
                try:
                    add_positive_tox_case(month_key, item)
                except Exception:
                    _ARCHIVE_LOG.warning("takmeel tox recall row failed", exc_info=True)
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        if summary or prepared_by or phone:
            try:
                save_positive_tox_summary(
                    month_key,
                    {
                        **summary,
                        "prepared_by": prepared_by or summary.get("prepared_by") or "",
                        "phone": phone or summary.get("phone") or "",
                    },
                )
            except Exception:
                _ARCHIVE_LOG.warning("takmeel tox summary recall failed", exc_info=True)
        return


def render_takmeel_form(fid: str, logo_b64: str, shift: dict | None = None) -> None:
    init_takmeel_db()
    shift = shift or {}
    if fid == "tak_daily_incidents":
        render_daily_incidents(logo_b64, shift)
    elif fid == "tak_accidents_daily":
        render_accidents_daily(logo_b64, shift)
    elif fid == "tak_violations_daily":
        render_violations_daily(logo_b64, shift)
    elif fid == "tak_injured_monthly":
        render_injured_monthly(logo_b64, shift)
    elif fid == "tak_positive_tox_monthly":
        render_positive_tox_monthly(logo_b64, shift)
    else:
        st.error("نموذج تكميل غير معروف.")

# --- BEGIN_KHAFAR_TAKMEEL_SAVER_BRIDGE ---
_KHAFAR_UNDERLYING_APP_SAVER = None


def _khafar_riyadh_slash_now():
    from datetime import datetime, timedelta, timezone
    _tz = timezone(timedelta(hours=3))
    return datetime.now(_tz).strftime("%Y/%m/%d - %H:%M")


def _khafar_locate_main_app_and_db():
    import sys as _sys
    from pathlib import Path as _Path
    _app_mod = None
    _db_path = None
    for _mn in ("__main__", "app"):
        _m = _sys.modules.get(_mn)
        if _m is not None and (hasattr(_m, "DB_PATH") or hasattr(_m, "save_record_to_archive") or hasattr(_m, "_KHAFAR_RAW_SAVE_RECORD_TO_ARCHIVE")):
            _app_mod = _m
            if hasattr(_m, "DB_PATH") and getattr(_m, "DB_PATH"):
                _db_path = _Path(str(getattr(_m, "DB_PATH")))
            break
    if _db_path is None or not _db_path.is_file():
        _here = _Path(__file__).resolve().parent
        for _cand_name in ("khafar_archive.db", "archive.db", "khafar.db", "records.db"):
            if (_here / _cand_name).is_file():
                _db_path = _here / _cand_name
                break
        if _db_path is None:
            _dbs = sorted(_here.glob("*.db"), key=lambda p: p.stat().st_size if p.is_file() else 0, reverse=True)
            for _d in _dbs:
                try:
                    import sqlite3 as _sq
                    with _sq.connect(str(_d)) as _c:
                        if _c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='records'").fetchone():
                            _db_path = _d
                            break
                except Exception:
                    pass
    return _app_mod, _db_path


def _khafar_clear_archive_caches(_app_mod=None):
    try:
        import streamlit as _st
        _st.cache_data.clear()
        for _k in list(_st.session_state.keys()):
            _kl = str(_k).lower()
            if ("arch" in _kl or "record" in _kl or "page" in _kl) and ("cache" in _kl or "rows" in _kl or "list" in _kl):
                _st.session_state.pop(_k, None)
    except Exception:
        pass


def _khafar_guaranteed_takmeel_saver(*s_args, **s_kwargs):
    import hashlib as _hl
    import inspect as _insp
    import json as _json
    import sqlite3 as _sq

    _app_mod, _db_path = _khafar_locate_main_app_and_db()

    # 1. Extract or build the record dictionary
    _rec = None
    if s_args and isinstance(s_args[0], dict):
        _rec = dict(s_args[0])
    elif isinstance(s_kwargs.get("record"), dict):
        _rec = dict(s_kwargs["record"])
    elif isinstance(s_kwargs.get("rec"), dict):
        _rec = dict(s_kwargs["rec"])
    elif s_kwargs:
        _rec = dict(s_kwargs)
    else:
        _rec = {}

    _dno = str(_rec.get("doc_no") or _rec.get("id") or "").strip()
    if not _dno:
        _dno = "TAK-" + _khafar_riyadh_slash_now().replace("/", "").replace(" - ", "-").replace(":", "")
    _rec["doc_no"] = _dno

    # Match existing slash timestamp format in `records` so SQLite ORDER BY timestamp DESC puts TAK at #1 (not buried under 2026/...)
    _now_slash = _khafar_riyadh_slash_now()
    _rec["timestamp"] = _now_slash
    if "date_str" in _rec or not _rec.get("date"):
        _rec.setdefault("date", _now_slash.split(" - ")[0])
    if not _rec.get("category"):
        _rec["category"] = "\u062a\u0643\u0645\u064a\u0644"
    if not _rec.get("portal"):
        _rec["portal"] = "\u062a\u0643\u0645\u064a\u0644"
    if not _rec.get("form_id"):
        _rec["form_id"] = "takmeel_report"

    _vhash = ""
    if len(s_args) >= 2 and isinstance(s_args[1], str) and s_args[1].strip():
        _vhash = s_args[1].strip()
    else:
        _vhash = str(_rec.get("verify_hash") or "").strip()
    if not _vhash:
        _seed = (_dno + "|" + _now_slash + "|" + str(len(str(_rec.get("archived_html") or "")))).encode("utf-8")
        _vhash = "KHF-" + _hl.sha256(_seed).hexdigest()[:14].upper()
    _rec["verify_hash"] = _vhash

    # 2. Call underlying unwrapped app saver (triggers app's native SQLite + khafar_cloud_vault shard sync)
    _target_fn = _KHAFAR_UNDERLYING_APP_SAVER
    if not callable(_target_fn) and _app_mod is not None:
        _target_fn = getattr(_app_mod, "_KHAFAR_RAW_SAVE_RECORD_TO_ARCHIVE", None) or getattr(_app_mod, "save_record_to_archive", None)
        if callable(_target_fn) and hasattr(_app_mod, "_khafar_unwrap_raw_fn"):
            _target_fn = _app_mod._khafar_unwrap_raw_fn(_target_fn)

    _saver_ok = False
    if callable(_target_fn) and _target_fn is not _khafar_guaranteed_takmeel_saver:
        _prev_flag = getattr(_app_mod, "_KHAFAR_FORCE_DIRECT_SAVE", False) if _app_mod is not None else False
        try:
            if _app_mod is not None:
                setattr(_app_mod, "_KHAFAR_FORCE_DIRECT_SAVE", True)
            try:
                _sig = _insp.signature(_target_fn)
                _req_pos = [
                    p for p in _sig.parameters.values()
                    if p.kind in (_insp.Parameter.POSITIONAL_ONLY, _insp.Parameter.POSITIONAL_OR_KEYWORD)
                    and p.default is _insp.Parameter.empty
                ]
                _has_varargs = any(p.kind == _insp.Parameter.VAR_POSITIONAL for p in _sig.parameters.values())
                if len(_req_pos) >= 2:
                    _res = _target_fn(_rec, _vhash)
                elif len(_req_pos) == 1:
                    _res = _target_fn(_rec)
                elif _has_varargs:
                    _res = _target_fn(_rec, _vhash)
                else:
                    _res = _target_fn(_rec)
            except TypeError:
                try:
                    _res = _target_fn(_rec, _vhash)
                except TypeError:
                    _res = _target_fn(_rec)
            _saver_ok = bool(_res is not False)
        except Exception as _e_sv:
            _ARCHIVE_LOG.warning("takmeel guaranteed archive saver failed: %s", _e_sv, exc_info=True)
            _saver_ok = False
        finally:
            if _app_mod is not None:
                setattr(_app_mod, "_KHAFAR_FORCE_DIRECT_SAVE", _prev_flag)

    # 3. Direct SQLite verification, self-healing UPSERT, and TOP-OF-PAGE-1 rowid/id promotion!
    if _db_path is not None and _db_path.exists():
        try:
            with _sq.connect(str(_db_path), timeout=20) as _conn:
                _tinfo = _conn.execute("PRAGMA table_info(records)").fetchall()
                if _tinfo:
                    _cols = [r[1] for r in _tinfo]
                    _pk_cols = [r[1] for r in _tinfo if r[5] == 1 and "INT" in str(r[2] or "").upper()]
                    _id_col = _pk_cols[0] if _pk_cols else ("id" if "id" in _cols else None)

                    _html_val = str(_rec.get("archived_html") or _rec.get("html") or "")
                    _fields_obj = _rec.get("fields") if isinstance(_rec.get("fields"), dict) else _rec
                    _fields_json_str = _rec.get("fields_json") if isinstance(_rec.get("fields_json"), str) else _json.dumps(_fields_obj, ensure_ascii=False)

                    _existing = _conn.execute("SELECT rowid FROM records WHERE doc_no=?", (_dno,)).fetchone()

                    _col_values = {
                        "doc_no": _dno,
                        "timestamp": _now_slash,
                        "created_at": _now_slash,
                        "updated_at": _now_slash,
                        "date": str(_rec.get("date") or _now_slash.split(" - ")[0]),
                        "date_str": str(_rec.get("date_str") or _now_slash.split(" - ")[0]),
                        "category": str(_rec.get("category") or "\u062a\u0643\u0645\u064a\u0644"),
                        "portal": str(_rec.get("portal") or "\u062a\u0643\u0645\u064a\u0644"),
                        "section": str(_rec.get("section") or "\u062a\u0643\u0645\u064a\u0644"),
                        "form_id": str(_rec.get("form_id") or "takmeel_report"),
                        "form_title": str(_rec.get("form_title") or _rec.get("title") or _rec.get("doc_type") or "\u062a\u0643\u0645\u064a\u0644"),
                        "title": str(_rec.get("title") or _rec.get("form_title") or _rec.get("doc_type") or "\u062a\u0643\u0645\u064a\u0644"),
                        "doc_type": str(_rec.get("doc_type") or _rec.get("form_title") or _rec.get("title") or "\u062a\u0643\u0645\u064a\u0644"),
                        "party1_name": str(_rec.get("party1_name") or _rec.get("summary") or _rec.get("officer_name") or "\u0642\u0633\u0645 \u0645\u0631\u0648\u0631 \u0627\u0644\u0639\u0627\u0631\u0636\u0629"),
                        "officer_name": str(_rec.get("officer_name") or _rec.get("created_by") or ""),
                        "location": str(_rec.get("location") or "\u0645\u062d\u0627\u0641\u0638\u0629 \u0627\u0644\u0639\u0627\u0631\u0636\u0629"),
                        "verify_hash": _vhash,
                        "archived_html": _html_val,
                        "fields_json": _fields_json_str,
                        "signatures_json": str(_rec.get("signatures_json") or "{}"),
                    }
                    for _rk, _rv in _rec.items():
                        if _rk in _cols and _rk not in ("id", "rowid") and _rv is not None:
                            if isinstance(_rv, (dict, list)):
                                _col_values[_rk] = _json.dumps(_rv, ensure_ascii=False)
                            else:
                                _col_values[_rk] = _rv
                    _col_values["timestamp"] = _now_slash
                    if _html_val:
                        _col_values["archived_html"] = _html_val

                    if not _existing:
                        _ins_cols = [c for c in _cols if c in _col_values and c != _id_col]
                        _placeholders = ",".join("?" for _ in _ins_cols)
                        _sql_ins = f"INSERT INTO records ({','.join(_ins_cols)}) VALUES ({_placeholders})"
                        _conn.execute(_sql_ins, [ _col_values[c] for c in _ins_cols ])
                    else:
                        # Force-update mutable snapshot columns (even if app treated existing row as immutable)
                        _upd_candidates = [
                            c for c in ("timestamp", "updated_at", "archived_html", "fields_json", "verify_hash", "form_title", "title", "doc_type", "party1_name", "officer_name", "category", "portal")
                            if c in _cols and c in _col_values and (_col_values[c] != "" or c != "archived_html")
                        ]
                        if _upd_candidates:
                            _set_clause = ", ".join(f"{c}=?" for c in _upd_candidates)
                            _conn.execute(
                                f"UPDATE records SET {_set_clause} WHERE doc_no=?",
                                [_col_values[c] for c in _upd_candidates] + [_dno],
                            )
                        # Promote rowid / integer PK to MAX + 1 so 20-per-page `ORDER BY id DESC` puts this updated Takmeel at #1!
                        try:
                            if _id_col:
                                _cur_id = _conn.execute(f"SELECT {_id_col} FROM records WHERE doc_no=?", (_dno,)).fetchone()[0]
                                _max_id = _conn.execute(f"SELECT COALESCE(MAX({_id_col}), 0) FROM records").fetchone()[0]
                                if _cur_id is not None and _max_id is not None and int(_cur_id) < int(_max_id):
                                    _conn.execute(f"UPDATE records SET {_id_col}=? WHERE doc_no=?", (int(_max_id) + 1, _dno))
                            else:
                                _cur_rid = _conn.execute("SELECT rowid FROM records WHERE doc_no=?", (_dno,)).fetchone()[0]
                                _max_rid = _conn.execute("SELECT COALESCE(MAX(rowid), 0) FROM records").fetchone()[0]
                                if _cur_rid is not None and _max_rid is not None and int(_cur_rid) < int(_max_rid):
                                    _conn.execute("UPDATE records SET rowid=? WHERE doc_no=?", (int(_max_rid) + 1, _dno))
                        except Exception:
                            pass
                    _conn.commit()
                    _saver_ok = True
        except Exception:
            _ARCHIVE_LOG.warning("takmeel archive sqlite upsert failed", exc_info=True)

        # 4. Trigger Cloud Vault sync if app's saver hadn't already uploaded the updated snapshot
        if not bool(getattr(_khafar_guaranteed_takmeel_saver, "_LOCAL_TEST_NO_CLOUD", False)):
            try:
                import sys as _sys
                _cv = _sys.modules.get("khafar_cloud_vault")
                if _cv is not None:
                    if hasattr(_cv, "schedule_record_cloud_push"):
                        try:
                            _cv.schedule_record_cloud_push(0, _dno, _now_slash, str(_db_path))
                        except Exception:
                            _ARCHIVE_LOG.warning("takmeel archive cloud push schedule failed", exc_info=True)
                    for _sync_fn_name in ():
                        _sfn = getattr(_cv, _sync_fn_name, None)
                        if callable(_sfn):
                            try:
                                _ssig = _insp.signature(_sfn)
                                _sreq = [p for p in _ssig.parameters.values() if p.default is _insp.Parameter.empty and p.kind in (_insp.Parameter.POSITIONAL_ONLY, _insp.Parameter.POSITIONAL_OR_KEYWORD)]
                                if len(_sreq) == 1:
                                    _sfn(str(_db_path))
                                elif len(_sreq) == 2:
                                    _sfn(str(_db_path), _dno)
                                break
                            except Exception:
                                pass
            except Exception:
                pass

    _khafar_clear_archive_caches(_app_mod)
    return True


def _khafar_bind_guaranteed_saver():
    globals()['_ARCHIVE_SAVER'] = _khafar_guaranteed_takmeel_saver

_orig_kh_register_archive_saver = register_archive_saver
def register_archive_saver(saver_fn, *args, **kwargs):
    global _KHAFAR_UNDERLYING_APP_SAVER
    if callable(saver_fn) and saver_fn is not _khafar_guaranteed_takmeel_saver:
        _KHAFAR_UNDERLYING_APP_SAVER = getattr(saver_fn, "_khafar_orig_fn", saver_fn)
    _res = _orig_kh_register_archive_saver(_khafar_guaranteed_takmeel_saver, *args, **kwargs)
    _khafar_bind_guaranteed_saver()
    return _res

_orig_kh_push_takmeel_to_main_archive = push_takmeel_to_main_archive
def push_takmeel_to_main_archive(*args, **kwargs):
    _khafar_bind_guaranteed_saver()
    _out = _orig_kh_push_takmeel_to_main_archive(*args, **kwargs)
    _khafar_clear_archive_caches()
    return _out

_orig_kh_render_archive_to_main_button = render_archive_to_main_button
def render_archive_to_main_button(*args, **kwargs):
    _khafar_bind_guaranteed_saver()
    try:
        import inspect as _insp
        import streamlit as _st
        _bsig = _insp.signature(_orig_kh_render_archive_to_main_button)
        _bound = _bsig.bind_partial(*args, **kwargs)
        _bound.apply_defaults()
        _bmap = dict(_bound.arguments)
        _fid_b = str(_bmap.get("form_id") or "")
        _prd_b = str(_bmap.get("period_key") or "")
        _htm_b = str(_bmap.get("html_doc") or "")
        _fld_b = _bmap.get("fields") if isinstance(_bmap.get("fields"), dict) else {}
        _fp_k = f"_kh_tak_autosync_fp_{_fid_b}_{_prd_b}"
        _cur_fp = hashlib.sha256(_htm_b.encode("utf-8")).hexdigest()[:24] if _htm_b else ""
        _explicit_pending = bool(_st.session_state.pop("_khafar_tk_auto_push_pending", False))
        try:
            from khafar_pdf_slot import consume_pdf_prepare_save
            _pdf_prefix = {
                "tak_daily_incidents": "tak_daily",
                "tak_accidents_daily": "tak_acc",
                "tak_violations_daily": "tak_viol",
                "tak_injured_monthly": "tak_mon",
                "tak_positive_tox_monthly": "tak_tox",
            }.get(_fid_b, "")
            if _pdf_prefix and consume_pdf_prepare_save(_pdf_prefix):
                _explicit_pending = True
        except Exception:
            pass
        if _explicit_pending and "push_takmeel_to_main_archive" in globals():
            _psig = _insp.signature(_orig_kh_push_takmeel_to_main_archive)
            _p_kwargs = {}
            _p_pos = []
            _can_call = True
            for _pname, _pparam in _psig.parameters.items():
                if _pname in _bmap:
                    if _pparam.kind == _insp.Parameter.POSITIONAL_ONLY:
                        _p_pos.append(_bmap[_pname])
                    else:
                        _p_kwargs[_pname] = _bmap[_pname]
                elif _pparam.default is _insp.Parameter.empty and _pparam.kind not in (_insp.Parameter.VAR_POSITIONAL, _insp.Parameter.VAR_KEYWORD):
                    _can_call = False
                    break
            if _can_call:
                if push_takmeel_to_main_archive(*_p_pos, **_p_kwargs):
                    _st.session_state[_fp_k] = _cur_fp
                    if _explicit_pending:
                        try:
                            _st.toast("\u2705 \u062a\u0645 \u062a\u0631\u062d\u064a\u0644 \u0648\u062a\u062d\u062f\u064a\u062b \u0627\u0644\u062a\u0643\u0645\u064a\u0644 \u0641\u064a \u0627\u0644\u0623\u0631\u0634\u064a\u0641 \u0627\u0644\u0631\u0633\u0645\u064a")
                        except Exception:
                            pass
    except Exception:
        pass
    return _orig_kh_render_archive_to_main_button(*args, **kwargs)

_orig_kh_tk_save_save_daily_summary = save_daily_summary
def save_daily_summary(*args, **kwargs):
    _r = _orig_kh_tk_save_save_daily_summary(*args, **kwargs)
    try:
        import streamlit as _st
        _st.session_state["_khafar_tk_auto_push_pending"] = True
    except Exception:
        pass
    return _r

_orig_kh_tk_save_save_monthly_meta = save_monthly_meta
def save_monthly_meta(*args, **kwargs):
    _r = _orig_kh_tk_save_save_monthly_meta(*args, **kwargs)
    try:
        import streamlit as _st
        _st.session_state["_khafar_tk_auto_push_pending"] = True
    except Exception:
        pass
    return _r

_orig_kh_tk_save_upsert_injured_from_daily = upsert_injured_from_daily
def upsert_injured_from_daily(*args, **kwargs):
    _r = _orig_kh_tk_save_upsert_injured_from_daily(*args, **kwargs)
    try:
        import streamlit as _st
        _st.session_state["_khafar_tk_auto_push_pending"] = True
    except Exception:
        pass
    return _r

_orig_kh_tk_save_positive_tox_summary = save_positive_tox_summary
def save_positive_tox_summary(*args, **kwargs):
    _r = _orig_kh_tk_save_positive_tox_summary(*args, **kwargs)
    try:
        import streamlit as _st
        _st.session_state["_khafar_tk_auto_push_pending"] = True
    except Exception:
        pass
    return _r


for _tk_mut_name in (
    "add_accident", "update_accident", "delete_accident",
    "add_violation", "update_violation", "delete_violation",
    "add_injured_manual", "update_injured_case", "update_injured_status", "delete_injured",
    "add_positive_tox_case", "update_positive_tox_case", "delete_positive_tox_case",
):
    _tk_orig_mut = globals().get(_tk_mut_name)
    if callable(_tk_orig_mut) and not getattr(_tk_orig_mut, "_kh_tk_auto_hooked", False):
        def _make_tk_hook(_fn):
            def _hooked(*a, **kw):
                _res = _fn(*a, **kw)
                try:
                    import streamlit as _st
                    _st.session_state["_khafar_tk_auto_push_pending"] = True
                except Exception:
                    pass
                return _res
            _hooked._kh_tk_auto_hooked = True
            return _hooked
        globals()[_tk_mut_name] = _make_tk_hook(_tk_orig_mut)

_khafar_bind_guaranteed_saver()
# --- END_KHAFAR_TAKMEEL_SAVER_BRIDGE ---

khafar_box_fix.patch_takmeel(globals())
