# -*- coding: utf-8 -*-
"""اختبار: نسخة احتياطية ثم حذف القاعدة ثم الاستعادة ثم حفظ محضر من كل قسم."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile

import khafar_archive_sections as arch_sec
import khafar_cloud_vault as kcv

SHARED_REF = "2026/12/31 - 1448/06/18"


def _write_json(path: str, payload) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def _read_json(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _month_total(vault_root: str) -> int:
    total = 0
    shard_dir = os.path.join(vault_root, "vault_shards")
    if not os.path.isdir(shard_dir):
        return 0
    for name in os.listdir(shard_dir):
        if name.startswith("records_") and name.endswith(".json"):
            rows = _read_json(os.path.join(shard_dir, name))
            total += len(rows) if isinstance(rows, list) else 0
    return total


def _seed_old_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "CREATE TABLE records (id INTEGER PRIMARY KEY AUTOINCREMENT, doc_no TEXT, form_id TEXT, fields_json TEXT)"
        )
        conn.execute(
            "INSERT INTO records (doc_no, form_id, fields_json) VALUES (?, ?, ?)",
            ("OLD-LOCAL", "legacy", "{}"),
        )
        conn.commit()
    finally:
        conn.close()


def _prepare_vault(vault_root: str) -> None:
    month_a = [
        {
            "doc_no": SHARED_REF,
            "form_id": "med_injury",
            "form_title": "معالجة مصابين",
            "category": "إحالة طبية",
            "party_name": "مصاب أول",
            "party_id": "1001",
            "plate_no": "أ 1",
            "created_at": SHARED_REF,
            "fields_json": json.dumps({"inj1_name": "مصاب أول", "receiver_name": ""}, ensure_ascii=False),
            "legal_text": "محضر طبي أول",
            "verify_hash": "KHF-AAA111",
            "record_uid": "uid-med-1",
        },
        {
            "doc_no": SHARED_REF,
            "form_id": "med_injury",
            "form_title": "معالجة مصابين",
            "category": "إحالة طبية",
            "party_name": "مصاب ثان",
            "party_id": "1002",
            "plate_no": "أ 2",
            "created_at": SHARED_REF,
            "fields_json": json.dumps({"inj1_name": "مصاب ثان", "receiver_name": ""}, ensure_ascii=False),
            "legal_text": "محضر طبي ثان",
            "verify_hash": "KHF-BBB222",
            "record_uid": "uid-med-2",
        },
    ]
    index_only = {
        "doc_no": SHARED_REF,
        "form_id": "decl_statement",
        "form_title": "أقوال سريعة في موقع الحادث",
        "category": "إقرار",
        "party_name": "طرف الفهرس",
        "party_id": "1003",
        "plate_no": "أ 3",
        "created_at": SHARED_REF,
        "fields_json": json.dumps({"party_name": "طرف الفهرس"}, ensure_ascii=False),
        "legal_text": "إقرار موجود في الفهرس فقط",
        "verify_hash": "KHF-CCC333",
        "record_uid": "uid-decl-index",
    }
    _write_json(os.path.join(vault_root, "vault_shards", "records_2026_12.json"), month_a)
    _write_json(
        os.path.join(vault_root, "archive_index.json"),
        {
            "records_count": 1,
            "months": ["2026_12"],
            "records": [index_only],
            "media": [{"path": "vault_shards/media/2026_12/keep.json", "slot": "officer_stamp_b64"}],
        },
    )
    media_path = os.path.join(vault_root, "vault_shards", "media", "2026_12", "keep.json")
    _write_json(media_path, {"payload": "keep-media"})


def main() -> None:
    vault_root = tempfile.mkdtemp(prefix="khafar_test_vault_")
    db_dir = tempfile.mkdtemp(prefix="khafar_test_db_")
    db_path = os.path.join(db_dir, "khafar_unified.db")
    _prepare_vault(vault_root)
    _seed_old_db(db_path)
    kcv.set_test_vault_root(vault_root)
    os.environ["KHAFAR_TEST_DB_PATH"] = db_path

    report = kcv.reset_and_rebuild_archive_from_cloud(db_path)
    if not report.get("ok"):
        raise SystemExit(f"فشلت إعادة البناء: {report}")
    backup_rel = str(report.get("backup_path") or "")
    backup_abs = os.path.join(vault_root, backup_rel.replace("/", os.sep))
    if not backup_rel.startswith("backups/pre_rebuild_") or not os.path.isfile(backup_abs):
        raise SystemExit(f"النسخة الاحتياطية السحابية غير موجودة: {backup_rel}")
    media_keep = os.path.join(vault_root, "vault_shards", "media", "2026_12", "keep.json")
    if not os.path.isfile(media_keep):
        raise SystemExit("مجلد المرفقات السحابية تغيّر أو حُذف")
    if int(report.get("restored_count") or 0) != 3:
        raise SystemExit(f"المتوقع استعادة 3 سجلات، والنتيجة {report.get('restored_count')}")
    if not report.get("index_matches_months"):
        raise SystemExit("فهرس السحابة لا يطابق مجموع ملفات الشهور بعد إعادة البناء")

    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("SELECT doc_no, form_id, fields_json FROM records").fetchall()
    finally:
        conn.close()
    if any(str(row[0]) == "OLD-LOCAL" for row in rows):
        raise SystemExit("بقيت القاعدة المحلية القديمة بعد إعادة البناء")
    uids = []
    for _doc, _fid, fields_json in rows:
        fields = json.loads(fields_json or "{}")
        uid = str(fields.get("__record_uid") or "")
        if not uid:
            raise SystemExit("سجل مستعاد بلا record_uid")
        uids.append(uid)
    if len(set(uids)) != 3:
        raise SystemExit(f"المعرّفات المستعادة ليست فريدة: {uids}")

    import app as app_mod

    app_mod.DB_PATH = db_path
    app_mod._DB_PRIMARY = db_path
    try:
        app_mod._cached_sqlite_path.clear()
    except Exception:
        pass
    app_mod.init_db()
    app_mod.DB_PATH = db_path
    kcv.set_test_vault_root(vault_root)

    shift = {
        "dept_name": "قسم مرور العارضة",
        "officer_name": "فهد اختبار",
        "duty_name": "وحدة الحوادث",
        "default_gps": "17.4,42.8",
    }
    cases = [
        (
            "decl",
            "decl_statement",
            app_mod.TRAFFIC_FORMS["decl_statement"],
            {
                "incident_no": SHARED_REF,
                "party_name": "مقر اختبار الإقرار",
                "party_id": "1000000201",
                "plate_no": "ب 11",
            },
        ),
        (
            "min",
            "min_inspection",
            app_mod.TRAFFIC_FORMS["min_inspection"],
            {
                "incident_no": SHARED_REF,
                "driver_status": "تم ضبطه في الموقع",
                "legal_reason": "تفتيش احترازي لوجود شبهة مرورية بالموقع",
                "plate_no": "اختبار 1234",
                "driver_license_status": "يحمل رخصة قيادة سارية المفعول",
                "vehicle_plate_status": "تحمل لوحات رسمية مطابقة",
                "party_name": "قائد اختبار الإقفال",
                "party_id": "1000000202",
            },
        ),
        (
            "med",
            "med_injury",
            app_mod.TRAFFIC_FORMS["med_injury"],
            {
                "incident_no": SHARED_REF,
                "hospital_name": "مستشفى العارضة العام",
                "injured_count": "1",
                "inj1_name": "مصاب اختبار الحفظ",
                "inj1_id": "1000000203",
                "inj1_role": "سائق",
                "receiver_name": "",
            },
        ),
    ]

    def _counts():
        try:
            app_mod.search_records_db.clear()
            app_mod.count_records_db.clear()
            app_mod.st.cache_data.clear()
        except Exception:
            pass
        return int(app_mod.count_records_db() or 0), len(app_mod.search_records_db())

    conn = sqlite3.connect(db_path)
    try:
        dbg = conn.execute("SELECT id, form_id, fields_json FROM records ORDER BY id").fetchall()
    finally:
        conn.close()
    before_n, before_s = _counts()
    if before_n != 3 or before_s != 3:
        raise SystemExit(f"بعد الاستعادة العدد {before_n}/{before_s} والمتوقع 3")

    for key, fid, form_def, values in cases:
        for ident in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
            app_mod.st.session_state.pop(ident, None)
        app_mod.st.session_state["manual_ref_no"] = SHARED_REF
        app_mod.st.session_state["doc_no"] = SHARED_REF
        app_mod.st.session_state["doc_time"] = SHARED_REF
        app_mod.st.session_state["officer_full_override"] = "رقيب اختبار"
        app_mod.st.session_state["receiver_name"] = ""
        result = app_mod._save_closed_form_before_rerun(fid, form_def, values, shift)
        if not result.get("local_ok") or not result.get("cloud_ok"):
            raise SystemExit(f"فشل حفظ {key}: {result}")

    for ident in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
        app_mod.st.session_state.pop(ident, None)
    app_mod.st.session_state["_sff_last_ready_doc"] = {
        "form_type": "orig_sair",
        "title": "محضر إثبات مخالفة رصد آلي متنقل (ساهر)",
        "ref_no": SHARED_REF,
        "party_name": "مخالف اختبار الإقفال",
        "party_id": "1000000204",
        "plate_no": "س ي ر 100",
        "officer_name": "فهد اختبار",
        "officer_rank": "رقيب",
        "wa_text": "محضر سير اختباري بعد إعادة البناء.",
        "values": {"party_name": "مخالف اختبار الإقفال", "party_id": "1000000204", "plate_no": "س ي ر 100"},
    }
    sair_result = app_mod.save_locked_custom_form_now("orig_sair", SHARED_REF)
    if not sair_result.get("local_ok") or not sair_result.get("cloud_ok"):
        raise SystemExit(f"فشل حفظ السير: {sair_result}")

    count_n, search_n = _counts()
    if count_n != search_n:
        raise SystemExit(f"count_records_db={count_n} لا يطابق len(search_records_db())={search_n}")
    if count_n != 7:
        raise SystemExit(f"بعد حفظ الأقسام الأربعة العدد {count_n} والمتوقع 7")
    index_obj = _read_json(os.path.join(vault_root, "archive_index.json"))
    month_n = _month_total(vault_root)
    if int(index_obj.get("records_count") or 0) != month_n or month_n != count_n:
        raise SystemExit(
            f"الفهرس السحابي غير متطابق: index={index_obj.get('records_count')} months={month_n} local={count_n}"
        )
    sections = arch_sec.tally_archive_sections(app_mod.search_records_db())
    if int(sections.get(arch_sec.ARCH_SECTION_ALL) or 0) != count_n:
        raise SystemExit("مجموع الأقسام لا يطابق العدد الكلي")
    print(
        "REBUILD_OK",
        f"backup {backup_rel}",
        f"restored 3",
        f"after_save {count_n}",
        f"index {index_obj.get('records_count')}",
        sections,
    )


if __name__ == "__main__":
    main()
