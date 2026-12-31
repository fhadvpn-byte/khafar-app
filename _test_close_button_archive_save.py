# -*- coding: utf-8 -*-
"""اختبار فعلي: محضران طبيان ثم محضر نظامي ثم محضر سير بنفس الرقم المرجعي."""
from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile

import khafar_archive_sections as arch_sec
import khafar_cloud_vault as kcv

SHARED_REF = "2026/12/31 - 1448/06/18"
HIJRI_STAMP = SHARED_REF


def _search_len(app_mod) -> int:
    try:
        app_mod.search_records_db.clear()
    except Exception:
        pass
    try:
        app_mod.st.cache_data.clear()
    except Exception:
        pass
    return len(app_mod.search_records_db())


def _reset_identity(app_mod) -> None:
    for key in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
        app_mod.st.session_state.pop(key, None)


def _fetch_id(conn: sqlite3.Connection, record_id: int) -> dict | None:
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id, doc_no, form_id, form_title, category, created_at, fields_json, receiver_name FROM records WHERE id=?",
        (int(record_id),),
    ).fetchone()
    return dict(row) if row is not None else None


def _bind_isolated_app(app_mod, db_path: str, vault_root: str) -> None:
    app_mod.DB_PATH = db_path
    app_mod._DB_PRIMARY = db_path
    try:
        app_mod._cached_sqlite_path.clear()
    except Exception:
        pass
    try:
        app_mod._cached_init_db.clear()
    except Exception:
        pass
    app_mod.init_db()
    app_mod.DB_PATH = db_path
    kcv.set_test_vault_root(vault_root)


def main() -> None:
    vault_root = tempfile.mkdtemp(prefix="khafar_test_vault_")
    db_dir = tempfile.mkdtemp(prefix="khafar_test_db_")
    db_path = os.path.join(db_dir, "khafar_unified.db")
    kcv.set_test_vault_root(vault_root)
    os.environ["KHAFAR_TEST_DB_PATH"] = db_path
    try:
        import app as app_mod

        _bind_isolated_app(app_mod, db_path, vault_root)

        shift = {
            "dept_name": "قسم مرور العارضة",
            "officer_name": "فهد اختبار",
            "duty_name": "وحدة الحوادث",
            "default_gps": "17.4,42.8",
        }
        med_def = app_mod.TRAFFIC_FORMS["med_injury"]
        min_def = app_mod.TRAFFIC_FORMS["min_inspection"]
        cases = [
            (
                "med1",
                "med_injury",
                med_def,
                {
                    "incident_no": SHARED_REF,
                    "hospital_name": "مستشفى العارضة العام",
                    "injured_count": "1",
                    "inj1_name": "مصاب اختبار أول",
                    "inj1_id": "1000000091",
                    "inj1_role": "سائق",
                    "receiver_name": "",
                },
                arch_sec.ARCH_SECTION_MED,
            ),
            (
                "med2",
                "med_injury",
                med_def,
                {
                    "incident_no": SHARED_REF,
                    "hospital_name": "مستشفى العارضة العام",
                    "injured_count": "1",
                    "inj1_name": "مصاب اختبار ثان",
                    "inj1_id": "1000000094",
                    "inj1_role": "راكب",
                    "receiver_name": "",
                },
                arch_sec.ARCH_SECTION_MED,
            ),
            (
                "min",
                "min_inspection",
                min_def,
                {
                    "incident_no": SHARED_REF,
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
                    "incident_no": SHARED_REF,
                    "party_name": "مخالف اختبار الإقفال",
                    "party_id": "1000000093",
                    "plate_no": "س ي ر 100",
                },
                arch_sec.ARCH_SECTION_SAIR,
            ),
        ]

        start_n = _search_len(app_mod)
        saved_ids: list[int] = []
        expected = start_n
        for key, fid, form_def, values, section in cases:
            _reset_identity(app_mod)
            app_mod.st.session_state["manual_ref_no"] = SHARED_REF
            app_mod.st.session_state["doc_no"] = SHARED_REF
            app_mod.st.session_state["doc_time"] = HIJRI_STAMP
            app_mod.st.session_state["officer_full_override"] = "رقيب اختبار"
            app_mod.st.session_state["receiver_name"] = ""
            before = _search_len(app_mod)
            if before != expected:
                raise SystemExit(f"العداد قبل {key} = {before} والمتوقع {expected}")
            if key == "sair":
                app_mod.st.session_state["_sff_last_ready_doc"] = {
                    "form_type": "orig_sair",
                    "title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)",
                    "ref_no": SHARED_REF,
                    "party_name": values.get("party_name"),
                    "party_id": values.get("party_id"),
                    "plate_no": values.get("plate_no"),
                    "officer_name": "فهد اختبار",
                    "officer_rank": "رقيب",
                    "wa_text": "محضر سير اختباري لمسار زر الإقفال.",
                    "values": values,
                }
                result = app_mod.save_locked_custom_form_now("orig_sair", SHARED_REF)
            else:
                result = app_mod._save_closed_form_before_rerun(fid, form_def, values, shift)
            if not result.get("local_ok"):
                raise SystemExit(f"فشل حفظ {key}: {result.get('error') or result}")
            rid = int(result.get("record_id") or 0)
            if rid <= 0:
                raise SystemExit(f"لا يوجد record_id بعد حفظ {key}")
            saved_ids.append(rid)
            after = _search_len(app_mod)
            expected = before + 1
            if after != expected:
                raise SystemExit(f"search_records_db بعد {key}: {before} -> {after} والمتوقع {expected}")
            visible_ids = {int(row.get("id") or 0) for row in app_mod.search_records_db()}
            if rid not in visible_ids:
                raise SystemExit(f"السجل {rid} غير ظاهر في search_records_db بعد حفظ {key}")
            conn = kcv.db_connect()
            try:
                row = _fetch_id(conn, rid)
            finally:
                conn.close()
            if not row:
                raise SystemExit(f"السجل {rid} لم يُكتب في SQLite")
            if str(row.get("doc_no") or "") != SHARED_REF:
                raise SystemExit(f"الرقم المرجعي تغيّر لـ {key}: {row.get('doc_no')}")
            if str(row.get("created_at") or "") != HIJRI_STAMP:
                raise SystemExit(f"صيغة التاريخ رُفضت أو تغيّرت لـ {key}: {row.get('created_at')}")
            if key.startswith("med") and str(row.get("receiver_name") or "").strip():
                raise SystemExit("اسم المناوب المستلم لم يبقَ فارغاً كما في الحالة الحقيقية")
            got = arch_sec.classify_archive_section(row)
            if got != section:
                raise SystemExit(f"تصنيف {key} = {got} والمتوقع {section}")
            fields = {}
            try:
                import json
                fields = json.loads(row.get("fields_json") or "{}")
            except Exception:
                fields = {}
            for need in ("form_title", "unit", "category", "ref_no", "officer_name", "closed_at", "__record_uid"):
                if not str((fields or {}).get(need) or "").strip():
                    raise SystemExit(f"الحقل الملخص {need} غير محفوظ في {key}")

        if len(set(saved_ids)) != 4:
            raise SystemExit(f"المعرّفات ليست فريدة: {saved_ids}")
        final_n = _search_len(app_mod)
        if final_n != start_n + 4:
            raise SystemExit(f"الارتفاع النهائي ليس +4: {start_n} -> {final_n}")
        print("CLOSE_SAVE_OK", f"search {start_n}->{start_n+1}->{start_n+2}->{start_n+3}->{start_n+4}", f"ids {saved_ids}")
        print("CLOSE_SAVE_CLEANED")
    finally:
        try:
            kcv.set_test_vault_root("")
        except Exception:
            pass
        os.environ.pop("KHAFAR_TEST_DB_PATH", None)
        shutil.rmtree(vault_root, ignore_errors=True)
        shutil.rmtree(db_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
