"""قسم التكميل الإحصائي — قاعدة تراكمية + 5 نماذج رسمية لقسم مرور العارضة."""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
import sqlite3
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
import khafar_box_fix
import khafar_preview_studio as _kps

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
AGE_BUCKETS = ["أقل من 18", "من 19 إلى 30", "من 31 إلى 40", "من 41 إلى 50", "من 51 وأكثر", "غير معروف"]
AGE_KEYS = ["u18", "a19_30", "a31_40", "a41_50", "a51"]
AGE_LABELS = {
    "u18": "18- أقل من 18",
    "a19_30": "18+ من 19-30",
    "a31_40": "30+ من 31-40",
    "a41_50": "40+ من 41-50",
    "a51": "50+ من 51 فأكثر",
}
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
    "ذكر", "أنثى", "ذكر وأنثى", "مجهول / هروب", "بدون سائق (مركبة واقفة)", "ذكر ومجهول", "أنثى ومجهول",
]
NATIONALITY_DRIVER_OPTIONS = [
    "سعودي", "غير سعودي", "سعودي وغير سعودي", "مجهول / هروب", "بدون سائق (مركبة واقفة)",
    "سعودي ومجهول", "غير سعودي ومجهول",
]
VIOLATION_ACCIDENT_TYPES = [
    "تلفيات", "إصابات", "وفيات", "وفيات وإصابات", "تصادم", "دهس", "انقلاب",
    "صدم جسم ثابت", "صدم حيوان", "أخرى (كتابة يدوية)",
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
    "hijri_inc", "hijri_acc", "hijri_viol", "traffic52",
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
    "tak_daily_traffic_52": {
        "title": "التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً (PDF + واتساب)",
        "icon": "🚦",
        "subtitle": "بيان يومي رسمي بـ 52 بنداً مع نسخ واتساب وPDF صفحة واحدة",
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
    payload_fields = dict(fields or {})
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
                _c.close()
            except Exception:
                pass
        return ok
    except Exception:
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
    if v in ("مجهول", "مجهول / هروب"):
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
    try:
        return int(str(v).strip() or default)
    except Exception:
        return default


def _sum_map(d: dict, keys: list[str]) -> int:
    return sum(_i(d.get(k)) for k in keys)


# ---------- قاعدة البيانات ----------
def init_takmeel_db() -> None:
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
        """
    )
    conn.commit()
    conn.close()


def _now() -> str:
    return _now_ksa().strftime("%Y-%m-%d %H:%M:%S")


def save_daily_summary(g_date: str, payload: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "INSERT INTO daily_summary(g_date, payload_json, updated_at) VALUES(?,?,?) "
        "ON CONFLICT(g_date) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
        (g_date, json.dumps(payload, ensure_ascii=False), _now()),
    )
    conn.commit()
    conn.close()


def load_daily_summary(g_date: str) -> dict:
    conn = sqlite3.connect(TAKMEEL_DB)
    row = conn.execute("SELECT payload_json FROM daily_summary WHERE g_date=?", (g_date,)).fetchone()
    conn.close()
    return json.loads(row[0]) if row else {}


def list_accidents(g_date: str) -> list[dict]:
    conn = sqlite3.connect(TAKMEEL_DB)
    rows = conn.execute(
        "SELECT id, row_json FROM accidents_daily WHERE g_date=? ORDER BY id", (g_date,)
    ).fetchall()
    conn.close()
    out = []
    for rid, payload in rows:
        item = json.loads(payload)
        item["_id"] = rid
        out.append(item)
    return out


def add_accident(g_date: str, row: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "INSERT INTO accidents_daily(g_date, row_json, created_at) VALUES(?,?,?)",
        (g_date, json.dumps(row, ensure_ascii=False), _now()),
    )
    conn.commit()
    conn.close()


def delete_accident(row_id: int) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute("DELETE FROM accidents_daily WHERE id=?", (row_id,))
    conn.commit()
    conn.close()


def update_accident(row_id: int, row: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "UPDATE accidents_daily SET row_json=? WHERE id=?",
        (json.dumps(row, ensure_ascii=False), row_id),
    )
    conn.commit()
    conn.close()


def list_violations(g_date: str) -> list[dict]:
    conn = sqlite3.connect(TAKMEEL_DB)
    rows = conn.execute(
        "SELECT id, row_json FROM violations_daily WHERE g_date=? ORDER BY id", (g_date,)
    ).fetchall()
    conn.close()
    out = []
    for rid, payload in rows:
        item = json.loads(payload)
        item["_id"] = rid
        out.append(item)
    return out


def add_violation(g_date: str, row: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "INSERT INTO violations_daily(g_date, row_json, created_at) VALUES(?,?,?)",
        (g_date, json.dumps(row, ensure_ascii=False), _now()),
    )
    conn.commit()
    conn.close()


def delete_violation(row_id: int) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute("DELETE FROM violations_daily WHERE id=?", (row_id,))
    conn.commit()
    conn.close()


def update_violation(row_id: int, row: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "UPDATE violations_daily SET row_json=? WHERE id=?",
        (json.dumps(row, ensure_ascii=False), row_id),
    )
    conn.commit()
    conn.close()


def upsert_injured_from_daily(month_key: str, source_day: str, injured_list: list[dict]) -> None:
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
    conn.close()


def list_injured(month_key: str, only_active: bool = True) -> list[dict]:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.row_factory = sqlite3.Row
    q = "SELECT * FROM injured_cases WHERE month_key=?"
    args: list = [month_key]
    if only_active:
        q += " AND active=1"
    q += " ORDER BY id"
    out = [dict(r) for r in conn.execute(q, args).fetchall()]
    conn.close()
    return out


def update_injured_status(case_id: int, status: str) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "UPDATE injured_cases SET hospital_status=?, updated_at=? WHERE id=?",
        (status, _now(), case_id),
    )
    conn.commit()
    conn.close()


def update_injured_case(case_id: int, item: dict) -> None:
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
    conn.close()


def delete_injured(case_id: int) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "UPDATE injured_cases SET active=0, updated_at=? WHERE id=?",
        (_now(), case_id),
    )
    conn.commit()
    conn.close()


def add_injured_manual(month_key: str, item: dict) -> None:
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
    conn.close()


def save_monthly_meta(month_key: str, payload: dict) -> None:
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute(
        "INSERT INTO monthly_meta(month_key, payload_json, updated_at) VALUES(?,?,?) "
        "ON CONFLICT(month_key) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
        (month_key, json.dumps(payload, ensure_ascii=False), _now()),
    )
    conn.commit()
    conn.close()


def load_monthly_meta(month_key: str) -> dict:
    conn = sqlite3.connect(TAKMEEL_DB)
    row = conn.execute("SELECT payload_json FROM monthly_meta WHERE month_key=?", (month_key,)).fetchone()
    conn.close()
    return json.loads(row[0]) if row else {}


def clear_month_data(month_key: str) -> None:
    prefix = f"{month_key}%"
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute("UPDATE injured_cases SET active=0, updated_at=? WHERE month_key=?", (_now(), month_key))
    conn.execute("DELETE FROM monthly_meta WHERE month_key=?", (month_key,))
    conn.execute("DELETE FROM daily_summary WHERE g_date LIKE ?", (prefix,))
    conn.execute("DELETE FROM accidents_daily WHERE g_date LIKE ?", (prefix,))
    conn.execute("DELETE FROM violations_daily WHERE g_date LIKE ?", (prefix,))
    conn.commit()
    conn.close()


def export_month_backup(month_key: str) -> dict:
    year, month = month_key.split("-")
    prefix = f"{year}-{month}"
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
    conn.close()
    return {
        "month_key": month_key,
        "exported_at": _now(),
        "daily_summary": {d: json.loads(p) for d, p in days},
        "accidents": [{"g_date": d, **json.loads(p)} for d, p in accidents],
        "violations": [{"g_date": d, **json.loads(p)} for d, p in viols],
        "injured_cases": list_injured(month_key, only_active=False),
        "monthly_meta": load_monthly_meta(month_key),
    }


def import_month_backup(data: dict) -> None:
    month_key = data.get("month_key") or ""
    if not month_key:
        raise ValueError("النسخة الاحتياطية بلا مفتاح شهر")
    prefix = f"{month_key}%"
    conn = sqlite3.connect(TAKMEEL_DB)
    conn.execute("DELETE FROM accidents_daily WHERE g_date LIKE ?", (prefix,))
    conn.execute("DELETE FROM violations_daily WHERE g_date LIKE ?", (prefix,))
    conn.execute("DELETE FROM injured_cases WHERE month_key=?", (month_key,))
    conn.execute("DELETE FROM daily_summary WHERE g_date LIKE ?", (prefix,))
    conn.execute("DELETE FROM monthly_meta WHERE month_key=?", (month_key,))
    conn.commit()
    conn.close()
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


def compute_monthly_stats(cases: list[dict]) -> dict:
    approved = [c for c in cases if _counts_monthly_status(str(c.get("hospital_status") or ""))]
    incidents = set()
    place_inc = {"داخل المدينة": set(), "خارج المدينة": set()}
    place_p = {"داخل المدينة": 0, "خارج المدينة": 0}
    gender = {"ذكر": 0, "أنثى": 0}
    nation = {"سعودي": 0, "غير سعودي": 0}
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
        n = c.get("nationality") or "سعودي"
        if n in nation:
            nation[n] += 1
        ag = c.get("age_group") or AGE_BUCKETS[1]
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
        "ages": ages,
        "approved_count": len(approved),
    }


# ---------- طباعة A4 ----------
_FONT_STACK = '"Cairo","Tajawal","Segoe UI",Tahoma,Arial,sans-serif'
_FONT_IMPORT = "@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700;800;900&family=Tajawal:wght@500;600;700;800;900&display=swap');"


def _zoom_controls_html() -> str:
    return _kps.studio_bar_html()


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
        <th colspan="4">عدد الحوادث الإصابات (حسب المكان)</th>
        <th colspan="9">عدد الأشخاص المصابين</th>
      </tr>
      </thead>
      <tbody>
      <tr>
        <td class="lbl">داخل المدينة</td><td>{stats.get('accidents_in',0)}</td>
        <td class="lbl">خارج المدينة</td><td>{stats.get('accidents_out',0)}</td>
        <td class="lbl">المجموع</td><td>{stats.get('accidents_total',0)}</td>
        <td class="lbl">حسب المكان داخل</td><td>{stats.get('injured_in',0)}</td>
        <td class="lbl">خارج</td><td>{stats.get('injured_out',0)}</td>
        <td class="lbl">المجموع</td><td colspan="2">{stats.get('injured_total',0)}</td>
      </tr>
      <tr>
        <td class="lbl" colspan="2">حسب الجنس</td>
        <td class="lbl">ذكر</td><td>{stats.get('male',0)}</td>
        <td class="lbl">أنثى</td><td>{stats.get('female',0)}</td>
        <td class="lbl">المجموع</td><td>{_i(stats.get('male'))+_i(stats.get('female'))}</td>
        <td class="lbl">سعودي</td><td>{stats.get('saudi',0)}</td>
        <td class="lbl">غير سعودي</td><td>{stats.get('nonsaudi',0)}</td>
        <td>{_i(stats.get('saudi'))+_i(stats.get('nonsaudi'))}</td>
      </tr>
      </tbody>
    </table>
    <table class="takmeel-fill-tbl">
      <thead>
      <tr><th colspan="6">عدد الأشخاص المصابين حسب العمر التي مضى عليهم أكثر من (24) ساعة منومين بسبب الإصابة</th></tr>
      <tr><th>أقل من 18</th><th>من 19 إلى 30</th><th>من 31 إلى 40</th><th>من 41 إلى 50</th><th>من 51 وأكثر</th><th>المجموع</th></tr>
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
                    index=AGE_BUCKETS.index(seed.get("age_group")) if seed.get("age_group") in AGE_BUCKETS else 1,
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
    from khafar_pdf import render_pdf_action_bar
    render_pdf_action_bar(a4_daily, file_name=f"وقوعات_{g_date}.pdf", key_prefix="tak_daily")
    components.html(a4_daily, height=900, scrolling=True)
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


def _accident_form_fields(prefix: str, seed: dict | None = None) -> dict:
    seed = seed or {}
    a, b, c = st.columns(3)
    with a:
        incident_no = st.text_input("رقم الحادث", value=seed.get("incident_no", ""), key=f"{prefix}_inc")
        road_name = st.text_input("اسم الطريق", value=seed.get("road_name", ""), key=f"{prefix}_road")
        road_no = st.text_input("رقم الطريق", value=seed.get("road_no", ""), key=f"{prefix}_roadno")
        drivers_count = st.number_input(
            "عدد السائقين المشتركين بالحادث",
            min_value=0,
            max_value=10,
            value=_i(seed.get("drivers_count"), 2),
            key=f"{prefix}_drv_n",
        )
    with b:
        sev_idx = SEVERITY_OPTIONS.index(seed["severity"]) if seed.get("severity") in SEVERITY_OPTIONS else 0
        severity = st.selectbox("جسامة الحادث", SEVERITY_OPTIONS, index=sev_idx, key=f"{prefix}_sev")
        accident_type = st.text_input("نوع الحادث", value=seed.get("accident_type", ""), key=f"{prefix}_atype")
        cause_idx = CAUSE_LABELS.index(seed["cause_category"]) if seed.get("cause_category") in CAUSE_LABELS else (
            CAUSE_LABELS.index(seed["cause"]) if seed.get("cause") in CAUSE_LABELS else 0
        )
        cause_category = st.selectbox("سبب الحادث", CAUSE_LABELS, index=cause_idx, key=f"{prefix}_cause")
        cause_detail = st.text_input(
            "تفصيل السبب (يظهر في الكشف عند اختيار أخرى)",
            value=seed.get("cause_detail", "") if seed.get("cause_category") == "أخرى" or seed.get("cause") not in CAUSE_LABELS else seed.get("cause_detail", ""),
            key=f"{prefix}_cause_detail",
        )
    with c:
        g_idx = GENDER_DRIVER_OPTIONS.index(seed["gender"]) if seed.get("gender") in GENDER_DRIVER_OPTIONS else 0
        gender = st.selectbox("جنس السائق", GENDER_DRIVER_OPTIONS, index=g_idx, key=f"{prefix}_gender")
        n_idx = NATIONALITY_DRIVER_OPTIONS.index(seed["nationality"]) if seed.get("nationality") in NATIONALITY_DRIVER_OPTIONS else 0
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
    return {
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
    }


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
    rows = list_accidents(g_date)
    st.caption(f"{dates['weekday_ar']} | {dates['g_display']} م | {dates['h_display']} هـ — المحفوظ: {len(rows)}")

    edit_id = st.session_state.get(f"edit_acc_{g_date}")
    edit_row = next((r for r in rows if r.get("_id") == edit_id), None) if edit_id else None

    if edit_row:
        st.info(f"✏️ تعديل الحادث رقم السجل #{edit_id}")
        with st.form(f"acc_edit_form_{edit_id}"):
            data = _accident_form_fields(f"acc_edit_{edit_id}", edit_row)
            c1, c2 = st.columns(2)
            with c1:
                if st.form_submit_button("💾 حفظ التعديل", use_container_width=True):
                    update_accident(edit_id, data)
                    st.session_state.pop(f"edit_acc_{g_date}", None)
                    st.rerun()
            with c2:
                if st.form_submit_button("إلغاء التعديل", use_container_width=True):
                    st.session_state.pop(f"edit_acc_{g_date}", None)
                    st.rerun()
    else:
        with st.form("acc_add_form", clear_on_submit=True):
            data = _accident_form_fields("acc_add")
            if st.form_submit_button("➕ إضافة وحفظ فوري", use_container_width=True):
                add_accident(g_date, data)
                st.rerun()

    for r in rows:
        cols = st.columns([7, 1, 1])
        with cols[0]:
            st.write(
                f"{r.get('incident_no')} | {r.get('road_name')} | {r.get('severity')} | {r.get('cause')} | "
                f"{r.get('gender')} | {r.get('nationality')} | سائقون:{r.get('drivers_count', '')} | {r.get('coverage')}"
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
    a4_acc = build_accidents_a4(rows, dates, prepared_by, phone, logo_b64)
    from khafar_pdf import render_pdf_action_bar
    render_pdf_action_bar(a4_acc, file_name=f"حوادث_{g_date}.pdf", key_prefix="tak_acc")
    components.html(a4_acc, height=900, scrolling=True)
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
        accident_type_other = st.text_input(
            "تفصيل نوع الحادث (عند اختيار أخرى)",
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
    rows = list_violations(g_date)
    st.caption(f"{dates['weekday_ar']} | {dates['g_display']} م | {dates['h_display']} هـ — المحفوظ: {len(rows)}")

    edit_id = st.session_state.get(f"edit_viol_{g_date}")
    edit_row = next((r for r in rows if r.get("_id") == edit_id), None) if edit_id else None
    if edit_row:
        st.info(f"✏️ تعديل المخالفة #{edit_id}")
        with st.form(f"viol_edit_form_{edit_id}"):
            data = _violation_form_fields(f"viol_edit_{edit_id}", edit_row)
            c1, c2 = st.columns(2)
            with c1:
                if st.form_submit_button("💾 حفظ التعديل", use_container_width=True):
                    update_violation(edit_id, data)
                    st.session_state.pop(f"edit_viol_{g_date}", None)
                    st.rerun()
            with c2:
                if st.form_submit_button("إلغاء التعديل", use_container_width=True):
                    st.session_state.pop(f"edit_viol_{g_date}", None)
                    st.rerun()
    else:
        with st.form("viol_add_form", clear_on_submit=True):
            data = _violation_form_fields("viol_add")
            if st.form_submit_button("➕ إضافة وحفظ فوري", use_container_width=True):
                add_violation(g_date, data)
                st.rerun()

    for r in rows:
        cols = st.columns([7, 1, 1])
        with cols[0]:
            st.write(
                f"{r.get('incident_no')} | {r.get('violation_no')} | {r.get('violation_type')} | "
                f"{r.get('accident_type')} | {r.get('gender', 'ذكر')}"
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
    a4_viol = build_violations_a4(rows, dates, prepared_by, phone, logo_b64)
    from khafar_pdf import render_pdf_action_bar
    render_pdf_action_bar(a4_viol, file_name=f"مخالفات_{g_date}.pdf", key_prefix="tak_viol")
    components.html(a4_viol, height=900, scrolling=True)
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
                        index=AGE_BUCKETS.index(c["age_group"]) if c.get("age_group") in AGE_BUCKETS else 1,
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
                    f"المكان: {c.get('place')} ({c.get('place_type')}) | {c.get('gender')} | {c.get('nationality')} | {c.get('age_group')}"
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
        ages = dict(stats.get("ages") or {})
        for bucket in AGE_BUCKETS:
            ages[bucket] = _num(bucket, f"m_age_{bucket}_{mk}", meta.get("ages", {}).get(bucket, ages.get(bucket, 0)))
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

    from khafar_pdf import render_pdf_action_bar
    render_pdf_action_bar(a4_mon, file_name=f"تكميل_{month_key}.pdf", key_prefix="tak_mon")
    components.html(a4_mon, height=900, scrolling=True)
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


# =====================================================================
# التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً (نموذج خامس مستقل)
# =====================================================================
# (مفتاح، التسمية الحرفية، النوع: num|text|total)
DAILY52_ITEMS: list[tuple[str, str, str]] = [
    ("v01_reverse", "عكس السير", "num"),
    ("v02_signal", "تجاوز الإشارة", "num"),
    ("v03_phone", "استخدام جوال", "num"),
    ("v04_distance", "عدم ترك مسافة", "num"),
    ("v05_shoulder", "القيادة على الأكتاف", "num"),
    ("v06_priority", "عدم إعطاء أفضلية", "num"),
    ("v07_weave", "المراوغة بين المركبات", "num"),
    ("v08_overtake", "تجاوز غير نظامي", "num"),
    ("v09_ped_cross", "عبور المشاة للطرق", "num"),
    ("v10_ped_signal", "عدم تقيد المشاة بالإشارات", "num"),
    ("v11_ped_priority", "عدم إعطاء أفضلية للمشاة", "num"),
    ("v12_ped_highway", "المشاة للطرق السريعة", "num"),
    ("v13_passengers", "نقل الركاب في الأماكن غير المخصصة", "num"),
    ("v14_lic_plus18", "عدم وجود رخصة +18", "num"),
    ("v15_lic_minus18", "عدم وجود رخصة -18", "num"),
    ("v16_lic_mismatch", "رخصة لا تتناسب", "num"),
    ("v17_school_bus", "حافلات المدارس", "num"),
    ("v18_lights", "عدم اكتمال أنوار", "num"),
    ("v19_wreck", "المركبات المتهالكة", "num"),
    ("v20_child_seat", "مقاعد الأمان للطفل", "num"),
    ("v21_truck_public", "النقل العام (شاحنات)", "num"),
    ("v22_truck_private", "النقل الخاص (شاحنات)", "num"),
    ("v23_bus_public", "النقل العام (حافلات)", "num"),
    ("v24_bus_private", "النقل الخاص (حافلات)", "num"),
    ("v25_truck_type", "نوع المخالفة على الشاحنات", "text"),
    ("v26_bus_type", "نوع المخالفة على الحافلات", "text"),
    ("v27_total", "إجمالي المخالفات المرورية المسجلة", "total"),
    ("v28_plates_care", "عدم المحافظة على اللوحات", "num"),
    ("v29_no_plates", "عدم وجود لوحات", "num"),
    ("v30_no_front", "عدم وجود لوحة أمامية", "num"),
    ("v31_unofficial", "لوحات غير صادرة من الإدارة", "num"),
    ("v32_wrong_vehicle", "لوحات غير عائدة للمركبة", "num"),
    ("v33_obscured", "طمس اللوحات", "num"),
    ("v34_unfixed", "عدم تثبيت لوحات المركبة", "num"),
    ("v35_passenger_viol", "عدد مخالفي نقل الركاب", "num"),
    ("v36_companions", "عدد الركاب المرافقين", "num"),
    ("v37_tint", "التظليل", "num"),
    ("v38_barriers", "حواجز", "num"),
    ("v39_scrap", "مخالفات نقل الحديد سكراب", "num"),
    ("v40_drifting", "مخالفة التفحيط", "num"),
    ("v41_pocket", "عدد مخالفات الجيوب الربع مفصلة", "text"),
    ("v42_cover_truck", "مخالفات عدم تغطية حمولة للشاحنات", "num"),
    ("v43_cover_car", "مخالفات عدم تغطية حمولة للمركبات", "num"),
    ("v44_build_mat", "شاحنات نقل البضائع ومواد البناء", "num"),
    ("v45_auto_radar", "عدد مخالفات الرصد الآلي", "num"),
    ("v46_body_mod", "عدد مخالفات التعديل على هيكل المركبة", "num"),
    ("v47_speed", "مخالفات السرعة", "num"),
    ("v48_parking", "عدد مخالفات الوقوف الخاطئ", "num"),
    ("v49_noise_car", "عدد مخالفات التعديل والأصوات المزعجة للمركبات", "num"),
    ("v50_noise_bike", "عدد مخالفات التعديل والأصوات المزعجة للدراجات", "num"),
    ("v51_impound_car", "عدد المركبات المحجوزة لمخالفة التعديل والأصوات المزعجة", "num"),
    ("v52_impound_bike", "عدد الدراجات المحجوزة لمخالفة التعديل والأصوات المزعجة", "num"),
]

DAILY52_GROUPS: list[tuple[str, list[str]]] = [
    ("مخالفات السير والسلامة", [f"v{i:02d}" for i in range(1, 14)]),
    ("الرخص والنقل والمدارس", [f"v{i:02d}" for i in range(14, 25)]),
    ("الإجمالي والتفصيل", ["v25", "v26", "v27"]),
    ("اللوحات والتظليل والتفحيط والنقل", [f"v{i:02d}" for i in range(28, 44)]),
    ("الرصد الآلي والتعديل والحجز", [f"v{i:02d}" for i in range(44, 53)]),
]


def _daily52_defaults() -> dict:
    out = {}
    for key, _label, kind in DAILY52_ITEMS:
        out[key] = "0" if kind == "text" else 0
    out["prepared_by"] = ""
    out["phone"] = ""
    return out


def _daily52_items_for_group(prefixes: list[str]) -> list[tuple[str, str, str]]:
    pref = set(prefixes or [])
    return [
        (key, label, kind)
        for key, label, kind in DAILY52_ITEMS
        if key[:3] in pref
    ]


def load_traffic52(g_date: str) -> dict:
    raw = load_daily_summary(g_date).get("traffic52")
    base = _daily52_defaults()
    if isinstance(raw, dict):
        base.update(raw)
    return base


def save_traffic52(g_date: str, payload: dict) -> None:
    data = load_daily_summary(g_date)
    data["traffic52"] = dict(payload or {})
    save_daily_summary(g_date, data)


def _daily52_num_sum(values: dict) -> int:
    total = 0
    for key, _label, kind in DAILY52_ITEMS:
        if kind != "num":
            continue
        total += _i(values.get(key), 0)
    return total


def parse_whatsapp_daily52(text: str) -> dict:
    """يستخرج قيم البنود من رسالة واتساب بالبحث عن التسمية ثم القوس (...)."""
    raw = str(text or "")
    found: dict = {}
    for key, label, kind in DAILY52_ITEMS:
        pat = re.compile(
            re.escape(label) + r"\s*[\(（]\s*([^\)）]*)\s*[\)）]",
            re.IGNORECASE | re.DOTALL,
        )
        m = pat.search(raw)
        if not m:
            continue
        val = str(m.group(1) or "").strip()
        if kind == "text":
            found[key] = val if val != "" else "0"
        else:
            # خذ أول رقم إن وُجد، وإلا حاول تحويل النص كاملاً
            num_m = re.search(r"-?\d+", val.replace(",", "").replace("،", ""))
            if num_m:
                found[key] = _i(num_m.group(0), 0)
            elif kind == "total":
                found[key] = _i(val, 0)
            else:
                found[key] = _i(val, 0)
    return found


def build_daily52_whatsapp(values: dict, dates: dict) -> str:
    day_name = dates.get("weekday_ar") or ""
    hijri = dates.get("h_display") or ""
    lines = [
        "*🚦التكميل اليومي لقسم مرور محافظة العارضة*🚦",
        f"ليوم {day_name} الموافق {hijri} هـ",
    ]
    for key, label, kind in DAILY52_ITEMS:
        if kind == "text":
            val = str(values.get(key) if values.get(key) is not None else "0").strip() or "0"
        else:
            val = str(_i(values.get(key), 0))
        lines.append(f"*▪️{label} ({val})*")
    return "\n".join(lines)


def _render_daily52_whatsapp_bar(wa_text: str, key_tag: str) -> None:
    js_txt = json.dumps(wa_text, ensure_ascii=False)
    wa_url = "https://wa.me/?text=" + urllib.parse.quote(wa_text)
    bar_html = (
        '<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="utf-8">'
        "<style>"
        "body{margin:0;padding:2px;font-family:'Tajawal','Cairo',Arial,sans-serif;background:transparent;direction:rtl;}"
        ".row{display:flex;gap:10px;width:100%;box-sizing:border-box;}"
        ".btn{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:8px;"
        "height:46px;border-radius:12px;border:2px solid #EAB308;cursor:pointer;font-size:14.5px;"
        "font-weight:800;color:#FFFFFF;text-decoration:none;box-sizing:border-box;"
        "background:linear-gradient(135deg,#0B5D46 0%,#0E7A5B 100%);"
        "box-shadow:0 3px 10px rgba(6,78,59,0.18);}"
        ".btn-wa{background:linear-gradient(135deg,#065F46 0%,#15803D 100%);}"
        "</style></head><body>"
        '<div class="row">'
        '<button type="button" id="cpBtn" class="btn" onclick="copyWA()">📋 نسخ نص التكميل للواتساب بضغطة واحدة</button>'
        f'<a class="btn btn-wa" href="{html.escape(wa_url)}" target="_blank" rel="noopener">💬 إرسال مباشر عبر واتساب</a>'
        "</div>"
        "<script>"
        f"var WA_TEXT = {js_txt};"
        "function fallbackCopy(t){"
        "  var ta=document.createElement('textarea');ta.value=t;"
        "  ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);"
        "  ta.focus();ta.select();try{document.execCommand('copy');}catch(e){}"
        "  document.body.removeChild(ta);"
        "}"
        "function copyWA(){"
        "  var b=document.getElementById('cpBtn');"
        "  if(navigator.clipboard&&navigator.clipboard.writeText){"
        "    navigator.clipboard.writeText(WA_TEXT).then(function(){ok(b);}).catch(function(){fallbackCopy(WA_TEXT);ok(b);});"
        "  }else{fallbackCopy(WA_TEXT);ok(b);}"
        "}"
        "function ok(b){"
        "  b.innerHTML='✅ تم النسخ — الصق الآن في مجموعة الواتساب';"
        "  setTimeout(function(){b.innerHTML='📋 نسخ نص التكميل للواتساب بضغطة واحدة';},3200);"
        "}"
        "</script></body></html>"
    )
    components.html(bar_html, height=56, scrolling=False)


def build_daily52_a4(values: dict, dates: dict, logo_b64: str) -> str:
    """وثيقة A4 صفحة واحدة: جدول مزدوج 24×2 للبنود الرقمية + بطاقة الإجمالي والتفصيل."""
    numeric_rows = [(k, lab) for k, lab, kind in DAILY52_ITEMS if kind == "num"]
    left = numeric_rows[:24]
    right = numeric_rows[24:48]
    while len(right) < len(left):
        right.append(("", ""))

    def _val_cell(key: str) -> str:
        if not key:
            return "<td class='d52-empty'>&nbsp;</td>"
        n = _i(values.get(key), 0)
        cls = "d52-hit" if n > 0 else "d52-zero"
        return f"<td class='d52-num {cls}'>{html.escape(str(n))}</td>"

    def _label_cell(lab: str) -> str:
        if not lab:
            return "<td class='d52-empty'>&nbsp;</td>"
        return f"<td class='d52-lab'>{html.escape(lab)}</td>"

    def _idx_cell(i: int, key: str) -> str:
        if not key:
            return "<td class='d52-empty'>&nbsp;</td>"
        return f"<td class='d52-idx'>{i}</td>"

    pair_rows = []
    for i in range(24):
        lk, ll = left[i]
        rk, rl = right[i] if i < len(right) else ("", "")
        li = i + 1
        ri = i + 25 if rk else ""
        pair_rows.append(
            "<tr>"
            + _idx_cell(li, lk)
            + _label_cell(ll)
            + _val_cell(lk)
            + _idx_cell(ri if rk else 0, rk)
            + _label_cell(rl)
            + _val_cell(rk)
            + "</tr>"
        )

    total_n = _i(values.get("v27_total"), 0)
    truck_t = str(values.get("v25_truck_type") or "0").strip() or "0"
    bus_t = str(values.get("v26_bus_type") or "0").strip() or "0"
    pocket_t = str(values.get("v41_pocket") or "0").strip() or "0"
    prepared = str(values.get("prepared_by") or "").strip() or "—"
    phone = str(values.get("phone") or "").strip() or "—"
    day_name = dates.get("weekday_ar") or ""
    hijri = dates.get("h_display") or ""
    greg = dates.get("g_display") or ""
    logo_html = _logo_img(logo_b64, 52)
    sig_b64 = str(st.session_state.get("duty_sig_b64") or "").strip()
    if sig_b64 and not sig_b64.startswith("data:"):
        sig_html = (
            f"<img class='d52-sig' src='data:image/png;base64,{sig_b64}' alt='توقيع' />"
        )
    elif sig_b64.startswith("data:"):
        sig_html = f"<img class='d52-sig' src='{html.escape(sig_b64)}' alt='توقيع' />"
    else:
        sig_html = "<div class='d52-sig-line'>التوقيع: ........................</div>"

    body = f"""
<div class="d52-hdr">
  <div class="d52-logo">{logo_html}</div>
  <div class="d52-titles">
    <div class="d52-org">المملكة العربية السعودية — وزارة الداخلية — الأمن العام</div>
    <div class="d52-org">الإدارة العامة للمرور — إدارة مرور منطقة جازان — قسم مرور محافظة العارضة</div>
    <div class="d52-main">التكميل اليومي للمخالفات المرورية لقسم مرور محافظة العارضة</div>
    <div class="d52-sub">ليوم {html.escape(day_name)} — {html.escape(hijri)} هـ الموافق {html.escape(greg)} م</div>
  </div>
  <div class="d52-logo">{logo_html}</div>
</div>
<table class="d52-tbl">
  <colgroup>
    <col style="width:5%"><col style="width:28%"><col style="width:8%">
    <col style="width:5%"><col style="width:28%"><col style="width:8%">
  </colgroup>
  <thead>
    <tr>
      <th>م</th><th>بند المخالفة</th><th>العدد</th>
      <th>م</th><th>بند المخالفة</th><th>العدد</th>
    </tr>
  </thead>
  <tbody>
    {''.join(pair_rows)}
  </tbody>
</table>
<div class="d52-summary">
  <div class="d52-total-badge">إجمالي المخالفات المرورية المسجلة: ({html.escape(str(total_n))}) مخالفة</div>
  <div class="d52-detail-grid">
    <div class="d52-detail"><span>نوع المخالفة على الشاحنات</span><b>{html.escape(truck_t)}</b></div>
    <div class="d52-detail"><span>نوع المخالفة على الحافلات</span><b>{html.escape(bus_t)}</b></div>
    <div class="d52-detail"><span>تفصيل مخالفات الجيوب الربع</span><b>{html.escape(pocket_t)}</b></div>
  </div>
</div>
<div class="d52-foot">
  <div class="d52-foot-col">
    <div class="d52-foot-lbl">معد البيان / التكميل</div>
    <div class="d52-foot-val">{html.escape(prepared)}</div>
  </div>
  <div class="d52-foot-col">
    <div class="d52-foot-lbl">رقم الجوال</div>
    <div class="d52-foot-val">{html.escape(phone)}</div>
  </div>
  <div class="d52-foot-col d52-foot-sig">
    <div class="d52-foot-lbl">التوقيع</div>
    {sig_html}
  </div>
</div>
"""
    css = f"""
{_FONT_IMPORT}
*,*::before,*::after{{box-sizing:border-box;font-family:{_FONT_STACK}!important}}
html,body{{direction:rtl;margin:0;padding:10px;background:#DDE5DF;color:#111}}
.kh-studio{{background:#DDE5DF;border:1px solid #C5D1C8;border-radius:14px;padding:18px;box-sizing:border-box}}
{_kps.studio_css()}
.a4.takmeel-daily52,#a4Sheet.takmeel-daily52{{
  width:100%!important;max-width:794px;margin:0 auto;background:#FFFFFF!important;color:#000!important;
  display:flex!important;flex-direction:column!important;justify-content:flex-start!important;
  min-height:277mm!important;height:auto!important;max-height:none!important;overflow:visible!important;
  padding:8px 10px 10px 10px!important;direction:rtl;box-sizing:border-box!important;
  border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
  border-radius:0!important;box-shadow:0 10px 30px rgba(6,78,59,0.12);
}}
.d52-hdr{{display:grid;grid-template-columns:72px 1fr 72px;gap:6px;align-items:center;
  border-bottom:2px solid #065F46;padding-bottom:6px;margin-bottom:6px;flex:0 0 auto}}
.d52-logo{{text-align:center}}.d52-logo img,.d52-logo .logo-img{{height:48px!important;width:auto!important}}
.d52-titles{{text-align:center}}.d52-org{{font-size:11px;font-weight:700;line-height:1.35;color:#064E3B}}
.d52-main{{font-size:14.5px;font-weight:900;color:#065F46;margin-top:3px;line-height:1.35}}
.d52-sub{{font-size:12px;font-weight:700;margin-top:2px;color:#111}}
.d52-tbl{{width:100%;border-collapse:collapse;table-layout:fixed;margin:0 0 8px 0;flex:0 0 auto}}
.d52-tbl th{{background:#d9ead3;border:1.2px solid #000;font-size:11px;font-weight:800;padding:3.5px 5px;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-tbl td{{border:1.2px solid #000;padding:3.5px 6px;font-size:11.5px;font-weight:600;vertical-align:middle;
  line-height:1.25;height:auto!important;max-height:none!important}}
.d52-idx{{width:5%;text-align:center;background:#f4f7f6;font-weight:800}}
.d52-lab{{text-align:right;font-weight:700}}
.d52-num{{text-align:center;font-weight:800}}
.d52-num.d52-hit{{background:#ECFDF5!important;font-weight:900!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-empty{{background:#fafafa}}
.d52-summary{{border:1.4px solid #065F46;background:#F0FDF4;border-radius:6px;padding:8px 10px;margin:0 0 8px 0;flex:0 0 auto}}
.d52-total-badge{{display:inline-block;background:linear-gradient(135deg,#065F46,#0E7A5B);color:#fff!important;
  font-weight:900;font-size:13px;padding:6px 12px;border-radius:999px;margin-bottom:8px;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-detail-grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px}}
.d52-detail{{background:#fff;border:1px solid #A7F3D0;border-radius:5px;padding:6px 8px;text-align:center}}
.d52-detail span{{display:block;font-size:10.5px;font-weight:700;color:#065F46;margin-bottom:3px}}
.d52-detail b{{font-size:12px;font-weight:800;color:#111;word-break:break-word}}
.d52-foot{{display:grid;grid-template-columns:1.1fr 0.9fr 1fr;gap:8px;margin-top:auto;flex:0 0 auto;
  border:1.2px solid #065F46;background:#F0FDF4;padding:8px 10px;align-items:end}}
.d52-foot-lbl{{font-size:11px;font-weight:800;color:#065F46;margin-bottom:3px}}
.d52-foot-val{{font-size:12.5px;font-weight:800}}
.d52-sig{{max-height:42px;max-width:160px;object-fit:contain;display:block;margin:0 auto}}
.d52-sig-line{{font-size:11.5px;font-weight:600;color:#374151;margin-top:8px}}
@media print{{
  @page{{size:A4 portrait;margin:5mm}}
  html,body{{margin:0!important;padding:0!important;background:#fff!important}}
  .no-print,.kh-studio-bar,#kh-preview-viewport,.kh-preview-viewport{{display:none!important}}
  #kh-preview-sizer,#kh-preview-paper{{display:block!important;position:static!important;transform:none!important;
    width:100%!important;height:auto!important;overflow:visible!important;box-shadow:none!important}}
  .a4.takmeel-daily52,#a4Sheet.takmeel-daily52{{
    width:100%!important;min-height:277mm!important;height:auto!important;max-height:none!important;
    margin:0!important;box-shadow:none!important}}
}}
"""
    sheet = f'<div class="a4 takmeel-sheet takmeel-daily52 has-photos" id="a4Sheet">{body}</div>'
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=794">
<meta name="format-detection" content="telephone=no">
<title>التكميل اليومي للمخالفات المرورية — 52 بنداً</title>
<style>{css}</style>
</head><body>
<div class="kh-studio">
{_kps.wrap_preview_html(sheet, include_bar=True)}
</div>
{_zoom_script()}
</body></html>"""
    return doc


def render_daily_traffic_52(logo_b64: str, shift: dict) -> None:
    st.subheader("🚦 التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً")
    day = st.date_input("التاريخ الميلادي", value=_today_ksa(), key="tak_day_d52")
    g_iso = day.isoformat()
    saved = load_traffic52(g_iso)
    hijri_manual = st.text_input(
        "تعديل التاريخ الهجري يدوياً (اختياري — الافتراضي أم القرى)",
        value=str(saved.get("hijri_override") or ""),
        key=f"hijri_d52_{g_iso}",
    )
    dates = date_bundle(day, hijri_override=hijri_manual)
    st.caption(
        f"📅 {dates['weekday_ar']} | ميلادي {dates['g_display']} م | هجري {dates['h_display']} هـ "
        f"(أم القرى: {dates['h_auto']})"
    )

    with st.expander("📥 استيراد سريع من رسالة واتساب لتعبئة الحقول تلقائياً", expanded=False):
        wa_paste = st.text_area(
            "الصق نص التكميل اليومي من الواتساب هنا",
            height=160,
            key=f"d52_wa_paste_{g_iso}",
            placeholder="*🚦التكميل اليومي لقسم مرور محافظة العارضة*🚦\nليوم ...\n*▪️عكس السير (0)*\n...",
        )
        if st.button("تعبئة الحقول", key=f"d52_fill_{g_iso}", use_container_width=True):
            parsed = parse_whatsapp_daily52(wa_paste)
            if not parsed:
                st.warning("لم يُعثر على بنود قابلة للقراءة — تأكد من وجود التسمية ثم القيمة بين قوسين.")
            else:
                merged = dict(saved)
                merged.update(parsed)
                # حدّث session_state لكل ويدجت قبل rerun
                for key, _lab, kind in DAILY52_ITEMS:
                    sk = f"d52_{key}_{g_iso}"
                    if key in parsed:
                        st.session_state[sk] = parsed[key] if kind == "text" else int(_i(parsed[key], 0))
                save_traffic52(g_iso, {**merged, "hijri_override": hijri_manual})
                st.success(f"تم تعبئة {len(parsed)} بنداً من رسالة الواتساب.")
                st.rerun()

    c_meta1, c_meta2 = st.columns(2)
    with c_meta1:
        prepared_by = st.text_input(
            "اسم معد التكميل",
            value=saved.get("prepared_by") or shift.get("officer_name") or "",
            key=f"d52_prepared_{g_iso}",
        )
    with c_meta2:
        phone = st.text_input(
            "رقم الجوال",
            value=saved.get("phone") or "",
            key=f"d52_phone_{g_iso}",
        )

    values = dict(saved)
    values["prepared_by"] = prepared_by
    values["phone"] = phone
    values["hijri_override"] = hijri_manual

    # بذر قيم الجلسة مرة واحدة لكل يوم حتى تظهر الأصفار الافتراضية دون تحذير Streamlit
    for key, _lab, kind in DAILY52_ITEMS:
        sk = f"d52_{key}_{g_iso}"
        if sk not in st.session_state:
            if kind == "text":
                st.session_state[sk] = str(values.get(key) if values.get(key) is not None else "0")
            else:
                st.session_state[sk] = int(_i(values.get(key), 0))

    for group_title, prefixes in DAILY52_GROUPS:
        items = _daily52_items_for_group(prefixes)
        if not items:
            continue
        st.markdown(f"##### {group_title}")
        ncols = 3 if len(items) <= 6 else 4
        cols = st.columns(ncols)
        for idx, (key, label, kind) in enumerate(items):
            with cols[idx % ncols]:
                sk = f"d52_{key}_{g_iso}"
                if kind == "text":
                    values[key] = st.text_input(label, key=sk)
                elif kind == "total":
                    values[key] = st.number_input(
                        label,
                        min_value=0,
                        max_value=99999,
                        step=1,
                        key=sk,
                    )
                    if st.button("➕ احتساب مجموع البنود تلقائياً", key=f"d52_autosum_{g_iso}"):
                        # اجمع من session_state الحالي لكل البنود الرقمية
                        tmp = dict(values)
                        for k2, _l2, kind2 in DAILY52_ITEMS:
                            if kind2 == "num":
                                tmp[k2] = st.session_state.get(f"d52_{k2}_{g_iso}", 0)
                        st.session_state[sk] = int(_daily52_num_sum(tmp))
                        st.rerun()
                else:
                    values[key] = st.number_input(
                        label,
                        min_value=0,
                        max_value=99999,
                        step=1,
                        key=sk,
                    )

    save_traffic52(g_iso, values)

    wa_text = build_daily52_whatsapp(values, dates)
    st.markdown("#### 💬 رسالة الواتساب الرسمية")
    st.code(wa_text, language=None)
    _render_daily52_whatsapp_bar(wa_text, f"d52_{g_iso}")

    a4_doc = build_daily52_a4(values, dates, logo_b64)
    from khafar_pdf import render_pdf_action_bar
    render_pdf_action_bar(a4_doc, file_name=f"تكميل_مخالفات_52_{g_iso}.pdf", key_prefix=f"tak_d52_{g_iso}")
    components.html(a4_doc, height=980, scrolling=True)
    render_archive_to_main_button(
        form_id="tak_daily_traffic_52",
        html_doc=a4_doc,
        period_key=g_iso,
        prepared_by=prepared_by,
        phone=phone,
        fields={"traffic52": values, "dates": dates, "wa_text": wa_text},
        shift=shift,
        button_key=f"tak_arch_d52_{g_iso}",
    )
    render_backup_controls(dates["month_key"])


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
    elif fid == "tak_daily_traffic_52":
        render_daily_traffic_52(logo_b64, shift)
    else:
        st.error("نموذج تكميل غير معروف.")

khafar_box_fix.patch_takmeel(globals())
