# -*- coding: utf-8 -*-
"""تحقق من تطابق عدّادات فلاتر الأرشيف مع إجمالي السجلات."""
from __future__ import annotations

import os
import shutil
import tempfile

import khafar_archive_sections as sec
import khafar_cloud_vault as kcv

_LIVE_COUNT_SQL = """
                SELECT r.form_id, r.form_title, r.category
                FROM records r
                WHERE NOT (
                    (
                        COALESCE(r.verify_hash, '') != ''
                        AND EXISTS (
                            SELECT 1 FROM deleted_ids d
                            WHERE COALESCE(d.verify_hash, '') != ''
                              AND d.verify_hash = r.verify_hash
                        )
                    )
                    OR (
                        COALESCE(r.verify_hash, '') = ''
                        AND EXISTS (
                            SELECT 1 FROM deleted_ids d
                            WHERE COALESCE(d.record_id, '') != ''
                              AND d.record_id NOT IN ('0', 'None')
                              AND d.record_id = CAST(r.id AS TEXT)
                        )
                    )
                )
"""

_LIVE_TOTAL_SQL = """
                SELECT COUNT(*) FROM records r
                WHERE NOT (
                    (
                        COALESCE(r.verify_hash, '') != ''
                        AND EXISTS (
                            SELECT 1 FROM deleted_ids d
                            WHERE COALESCE(d.verify_hash, '') != ''
                              AND d.verify_hash = r.verify_hash
                        )
                    )
                    OR (
                        COALESCE(r.verify_hash, '') = ''
                        AND EXISTS (
                            SELECT 1 FROM deleted_ids d
                            WHERE COALESCE(d.record_id, '') != ''
                              AND d.record_id NOT IN ('0', 'None')
                              AND d.record_id = CAST(r.id AS TEXT)
                        )
                    )
                )
"""

CATALOG = [
    ("decl_handover", "إقرار", "إقرار تسليم مركبة"),
    ("decl_fault", "إقرار", "إقرار نسبة الخطأ"),
    ("decl_hit_run", "إقرار", "إقرار صدم وهروب"),
    ("decl_statement", "إقرار", "إفادة طرف"),
    ("decl_settlement", "إقرار", "إقرار صلح وتنازل"),
    ("decl_flee_waiver", "إقرار", "تنازل عن صدم وهروب"),
    ("decl_review_visit", "إقرار", "إقرار وتعهد مراجعة"),
    ("decl_animal_hit", "إقرار", "إقرار دهس حيوان"),
    ("decl_accident_bail", "إقرار", "كفالة حادث"),
    ("tak_accidents_daily", "تكميل", "التكميل اليومي للحوادث"),
    ("min_inspection", "محضر", "محضر تفتيش مركبة وجرد مقتنيات"),
    ("min_seizure", "محضر", "محضر ضبط وحجز مركبة"),
    ("min_wrong_viol", "محضر", "محضر مخالفة مرصودة بالخطأ"),
    ("min_incident", "محضر", "محضر إثبات واقعة ميدانية"),
    ("min_patrol_breakdown", "محضر", "محضر تعطل دورية رسمية"),
    ("abu_arish_impound", "محضر", "خطاب حجز أبو عريش"),
    ("invest_s1j1", "محضر", "استمارة تحقيق س١/ج١"),
    ("min_scene_inspect", "محضر", "محضر معاينة حادث ميداني"),
    ("med_injury", "إحالة طبية", "نموذج معالجة مصاب"),
    ("med_morgue", "إحالة طبية", "نموذج إيداع جثمان"),
    ("med_toxicology", "إحالة طبية", "نموذج إحالة وطلب تحليل سموم"),
    ("letter_body_release", "إحالة طبية", "خطاب تسليم جثمان"),
    ("sair_case_report", "السير", "محضر إثبات مخالفة رصد آلي متنقل"),
    ("sair_daily52", "السير", "التكميل اليومي للمخالفات"),
    ("sair_takmeel_v", "السير", "تكميل مخالفات السير"),
    ("sair_orig_sair", "السير", "محضر الرصد الآلي المتنقل"),
    ("sair_wrong_v", "السير", "محضر مخالفة بالخطأ"),
    ("sair_seizure", "السير", "محضر قبض مركبة"),
    ("sair_checkpoint", "السير", "تقرير نقطة تفتيش"),
    ("sair_fleeing", "السير", "محضر هروب مركبة"),
    ("sair_refusal", "السير", "محضر امتناع سائق"),
    ("sair_hazard", "السير", "محضر عائق وخطر"),
    ("sair_patrol_breakdown", "السير", "محضر تعطل دورية"),
    ("sair_review_decl", "السير", "إقرار مراجعة وحدة السير"),
]

EXPECT = {
    "decl_handover": sec.ARCH_SECTION_DECL,
    "decl_fault": sec.ARCH_SECTION_DECL,
    "decl_hit_run": sec.ARCH_SECTION_DECL,
    "decl_statement": sec.ARCH_SECTION_DECL,
    "decl_settlement": sec.ARCH_SECTION_DECL,
    "decl_flee_waiver": sec.ARCH_SECTION_DECL,
    "decl_review_visit": sec.ARCH_SECTION_DECL,
    "decl_animal_hit": sec.ARCH_SECTION_DECL,
    "decl_accident_bail": sec.ARCH_SECTION_DECL,
    "tak_accidents_daily": sec.ARCH_SECTION_DECL,
    "min_inspection": sec.ARCH_SECTION_MIN,
    "min_seizure": sec.ARCH_SECTION_MIN,
    "min_wrong_viol": sec.ARCH_SECTION_MIN,
    "min_incident": sec.ARCH_SECTION_MIN,
    "min_patrol_breakdown": sec.ARCH_SECTION_MIN,
    "abu_arish_impound": sec.ARCH_SECTION_MIN,
    "invest_s1j1": sec.ARCH_SECTION_MIN,
    "min_scene_inspect": sec.ARCH_SECTION_MIN,
    "med_injury": sec.ARCH_SECTION_MED,
    "med_morgue": sec.ARCH_SECTION_MED,
    "med_toxicology": sec.ARCH_SECTION_MED,
    "letter_body_release": sec.ARCH_SECTION_MED,
    "sair_case_report": sec.ARCH_SECTION_SAIR,
    "sair_daily52": sec.ARCH_SECTION_SAIR,
    "sair_takmeel_v": sec.ARCH_SECTION_SAIR,
    "sair_orig_sair": sec.ARCH_SECTION_SAIR,
    "sair_wrong_v": sec.ARCH_SECTION_SAIR,
    "sair_seizure": sec.ARCH_SECTION_SAIR,
    "sair_checkpoint": sec.ARCH_SECTION_SAIR,
    "sair_fleeing": sec.ARCH_SECTION_SAIR,
    "sair_refusal": sec.ARCH_SECTION_SAIR,
    "sair_hazard": sec.ARCH_SECTION_SAIR,
    "sair_patrol_breakdown": sec.ARCH_SECTION_SAIR,
    "sair_review_decl": sec.ARCH_SECTION_SAIR,
}


def _count_live() -> tuple[int, dict[str, int]]:
    conn = kcv.db_connect()
    try:
        try:
            kcv._ensure_deleted_ids(conn)
            rows = conn.execute(_LIVE_COUNT_SQL).fetchall()
            total = conn.execute(_LIVE_TOTAL_SQL).fetchone()[0]
        except Exception:
            rows = conn.execute("SELECT form_id, form_title, category FROM records").fetchall()
            total = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        recs = [{"form_id": r[0], "form_title": r[1], "category": r[2]} for r in (rows or [])]
        return int(total or 0), sec.tally_archive_sections(recs)
    finally:
        conn.close()


def _ensure_records_table() -> None:
    """يهيّئ جدول records حتى يعمل الاختبار مستقلاً من أول تشغيل."""
    conn = kcv.db_connect()
    try:
        kcv._ensure_core_tables(conn)
        if hasattr(kcv, "_ensure_deleted_ids"):
            kcv._ensure_deleted_ids(conn)
        conn.commit()
    finally:
        conn.close()


def main() -> int:
    owned_tmp = ""
    prev_db = os.environ.get("KHAFAR_TEST_DB_PATH")
    if not str(prev_db or "").strip():
        owned_tmp = tempfile.mkdtemp(prefix="khafar_section_filters_")
        os.environ["KHAFAR_TEST_DB_PATH"] = os.path.join(owned_tmp, "khafar_unified.db")
    try:
        return _run_checks()
    finally:
        if owned_tmp:
            if prev_db is None:
                os.environ.pop("KHAFAR_TEST_DB_PATH", None)
            else:
                os.environ["KHAFAR_TEST_DB_PATH"] = prev_db
            shutil.rmtree(owned_tmp, ignore_errors=True)


def _run_checks() -> int:
    _ensure_records_table()
    mismatches = []
    for fid, cat, title in CATALOG:
        got = sec.classify_archive_section({"form_id": fid, "category": cat, "form_title": title})
        want = EXPECT[fid]
        if got != want:
            mismatches.append(f"{fid}: {got} != {want}")
    # سجلات قديمة بلا form_id
    legacy_cases = [
        ({"category": "إقرار", "form_title": "إقرار صلح وتنازل"}, sec.ARCH_SECTION_DECL),
        ({"category": "محضر", "form_title": "محضر تفتيش مركبة"}, sec.ARCH_SECTION_MIN),
        ({"form_title": "خطاب تسليم جثمان"}, sec.ARCH_SECTION_MED),
        ({"form_title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)"}, sec.ARCH_SECTION_SAIR),
        ({"unit": "وحدة السير", "form_title": "تقرير نقطة"}, sec.ARCH_SECTION_SAIR),
        ({"form_id": "", "category": "", "form_title": "وثيقة مستردة"}, sec.ARCH_SECTION_DECL),
    ]
    for rec, want in legacy_cases:
        got = sec.classify_archive_section(rec)
        if got != want:
            mismatches.append(f"legacy {rec}: {got} != {want}")
    if mismatches:
        raise SystemExit("تصنيف خاطئ:\n" + "\n".join(mismatches))

    catalog_tally = sec.tally_archive_sections(
        [{"form_id": fid, "category": cat, "form_title": title} for fid, cat, title in CATALOG]
    )
    four = sum(catalog_tally[k] for k in sec.ARCH_SECTION_KEYS)
    if catalog_tally[sec.ARCH_SECTION_ALL] != four or four != len(CATALOG):
        raise SystemExit(f"مجموع الكتالوج غير مطابق: {catalog_tally} len={len(CATALOG)}")

    live_total, live_counts = _count_live()
    four_live = sum(live_counts[k] for k in sec.ARCH_SECTION_KEYS)
    if live_counts[sec.ARCH_SECTION_ALL] != four_live:
        raise SystemExit(f"مجموع الأقسام لا يطابق الكل: {live_counts}")
    if live_counts[sec.ARCH_SECTION_ALL] != live_total:
        raise SystemExit(
            f"عدّاد الكل {live_counts[sec.ARCH_SECTION_ALL]} لا يطابق إجمالي الأرشيف {live_total}"
        )
    print("OK")
    print(f"catalog={len(CATALOG)} live_total={live_total} sections={live_counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
