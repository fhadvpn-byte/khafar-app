# -*- coding: utf-8 -*-
"""اختبار فعلي لمسار زر الإقفال: معالجة مصابين + محضر نظامي + وحدة السير."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import khafar_archive_sections as arch_sec
import khafar_cloud_vault as kcv

TEST_PREFIX = "KH-CLOSETEST"
KSA = timezone(timedelta(hours=3))
NOW = datetime.now(KSA).strftime("%Y/%m/%d - %H:%M")
HIJRI_STAMP = "2026/12/31 - 1448/06/18"


def _count(conn: sqlite3.Connection) -> int:
    try:
        kcv._ensure_deleted_ids(conn)
        row = conn.execute(
            """
            SELECT COUNT(*) FROM records r
            WHERE NOT EXISTS (
                SELECT 1 FROM deleted_ids d
                WHERE (COALESCE(d.doc_no, '') != '' AND d.doc_no = r.doc_no)
                   OR (COALESCE(d.verify_hash, '') != '' AND d.verify_hash = r.verify_hash)
            )
            """
        ).fetchone()
        return int((row[0] if row else 0) or 0)
    except Exception:
        row = conn.execute("SELECT COUNT(*) FROM records").fetchone()
        return int((row[0] if row else 0) or 0)


def _section_counts(conn: sqlite3.Connection) -> dict[str, int]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT form_id, form_title, category, fields_json FROM records"
    ).fetchall()
    recs = []
    for row in rows:
        recs.append(
            {
                "form_id": row["form_id"],
                "form_title": row["form_title"],
                "category": row["category"],
                "fields_json": row["fields_json"],
            }
        )
    return arch_sec.tally_archive_sections(recs)


def _fetch(conn: sqlite3.Connection, doc_no: str) -> dict | None:
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id, doc_no, form_id, form_title, category, created_at FROM records WHERE doc_no=? ORDER BY id DESC LIMIT 1",
        (doc_no,),
    ).fetchone()
    return dict(row) if row is not None else None


def _cleanup(app_mod, docs: list[str]) -> None:
    for doc in docs:
        try:
            app_mod.delete_record_db(doc, "KHAFAR-CLOSETEST", force=True)
        except Exception:
            conn = kcv.db_connect()
            try:
                conn.execute("DELETE FROM records WHERE doc_no=?", (doc,))
                conn.commit()
            finally:
                conn.close()


def main() -> None:
    import app as app_mod

    stamp = datetime.now(KSA).strftime("%H%M%S")
    docs = {
        "med": f"{TEST_PREFIX}-MED-{stamp}",
        "min": f"{TEST_PREFIX}-MIN-{stamp}",
        "sair": f"{TEST_PREFIX}-SAIR-{stamp}",
    }
    shift = {
        "dept_name": "قسم مرور العارضة",
        "officer_name": "فهد اختبار",
        "duty_name": "وحدة الحوادث",
        "default_gps": "17.4,42.8",
    }
    cases = [
        (
            "med",
            "med_injury",
            app_mod.TRAFFIC_FORMS["med_injury"],
            {
                "incident_no": docs["med"],
                "hospital_name": "مستشفى العارضة العام",
                "injured_count": "1",
                "inj1_name": "مصاب اختبار الإقفال",
                "inj1_id": "1000000091",
                "inj1_role": "سائق",
            },
            arch_sec.ARCH_SECTION_MED,
        ),
        (
            "min",
            "min_inspection",
            app_mod.TRAFFIC_FORMS["min_inspection"],
            {
                "incident_no": docs["min"],
                "driver_status": "تم ضبطه في الموقع",
                "legal_reason": "تفتيش احترازي لوجود شبهة مرورية بالموقع",
                "plate_no": "اختبار 1234",
                "driver_license_status": "يحمل رخصة قيادة سارية المفعول",
                "vehicle_plate_status": "تحمل لوحات رسمية مطابقة",
                "party_name": "قائد اختبار الإقفال",
                "party_id": "1000000092",
            },
            arch_sec.ARCH_SECTION_MIN,
        ),
        (
            "sair",
            "sair_case_report",
            {
                "title": "محضر ضبط مخالفة مرورية",
                "official_title": "محضر ضبط مخالفة مرورية",
                "category": "السير",
                "fields": [],
                "legal_fn": lambda _m: "محضر سير اختباري لمسار زر الإقفال.",
            },
            {
                "incident_no": docs["sair"],
                "party_name": "مخالف اختبار الإقفال",
                "party_id": "1000000093",
                "plate_no": "س ي ر 100",
            },
            arch_sec.ARCH_SECTION_SAIR,
        ),
    ]

    conn = kcv.db_connect()
    try:
        before_total = _count(conn)
        before_sec = _section_counts(conn)
    finally:
        conn.close()

    saved_docs: list[str] = []
    try:
        for key, fid, form_def, values, section in cases:
            app_mod.st.session_state["manual_ref_no"] = docs[key]
            app_mod.st.session_state["doc_no"] = docs[key]
            app_mod.st.session_state["doc_time"] = HIJRI_STAMP
            app_mod.st.session_state["officer_full_override"] = "رقيب اختبار"
            if key == "sair":
                app_mod.st.session_state["_sff_last_ready_doc"] = {
                    "form_type": "orig_sair",
                    "title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)",
                    "ref_no": docs[key],
                    "party_name": values.get("party_name"),
                    "party_id": values.get("party_id"),
                    "plate_no": values.get("plate_no"),
                    "officer_name": "فهد اختبار",
                    "officer_rank": "رقيب",
                    "wa_text": "محضر سير اختباري لمسار زر الإقفال.",
                    "values": values,
                }
                result = app_mod.save_locked_custom_form_now("orig_sair", docs[key])
            else:
                result = app_mod._save_closed_form_before_rerun(fid, form_def, values, shift)
            if not result.get("local_ok"):
                raise SystemExit(f"فشل حفظ {fid}: {result.get('error') or result}")
            saved_docs.append(docs[key])
            conn = kcv.db_connect()
            try:
                row = _fetch(conn, docs[key])
            finally:
                conn.close()
            if not row:
                raise SystemExit(f"السجل {docs[key]} لم يُكتب في SQLite بعد زر الإقفال")
            if str(row.get("created_at") or "") != HIJRI_STAMP:
                raise SystemExit(f"صيغة التاريخ رُفضت أو تغيّرت لـ {fid}: {row.get('created_at')}")
            got = arch_sec.classify_archive_section(row)
            if got != section:
                raise SystemExit(f"تصنيف {fid} = {got} والمتوقع {section}")

        conn = kcv.db_connect()
        try:
            after_total = _count(conn)
            after_sec = _section_counts(conn)
        finally:
            conn.close()
        if after_total < before_total + 3:
            raise SystemExit(f"العداد لم يزد كما يجب: قبل {before_total} بعد {after_total}")
        for section in (
            arch_sec.ARCH_SECTION_MED,
            arch_sec.ARCH_SECTION_MIN,
            arch_sec.ARCH_SECTION_SAIR,
        ):
            if int(after_sec.get(section) or 0) < int(before_sec.get(section) or 0) + 1:
                raise SystemExit(
                    f"فلتر {section} لم يزد: قبل {before_sec.get(section)} بعد {after_sec.get(section)}"
                )
        print(
            "CLOSE_SAVE_OK",
            f"total {before_total}->{after_total}",
            f"med {before_sec.get(arch_sec.ARCH_SECTION_MED)}->{after_sec.get(arch_sec.ARCH_SECTION_MED)}",
            f"min {before_sec.get(arch_sec.ARCH_SECTION_MIN)}->{after_sec.get(arch_sec.ARCH_SECTION_MIN)}",
            f"sair {before_sec.get(arch_sec.ARCH_SECTION_SAIR)}->{after_sec.get(arch_sec.ARCH_SECTION_SAIR)}",
        )
    finally:
        _cleanup(app_mod, saved_docs or list(docs.values()))
        conn = kcv.db_connect()
        try:
            leftover = [
                doc
                for doc in docs.values()
                if conn.execute("SELECT 1 FROM records WHERE doc_no=? LIMIT 1", (doc,)).fetchone()
            ]
        finally:
            conn.close()
        if leftover:
            raise SystemExit("بقيت سجلات الاختبار بعد الحذف: " + ", ".join(leftover))
        print("CLOSE_SAVE_CLEANED")


if __name__ == "__main__":
    main()
