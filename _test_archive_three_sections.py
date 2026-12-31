# -*- coding: utf-8 -*-
"""حفظ تجريبي للمحاضر النظامية والطبية والجنائية وكل مسار في وحدة السير."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone

import khafar_cloud_vault as kcv
from sair_field_forms import (
    _archive_sair_to_official_vault,
    save_unified_archive_record,
)

KSA = timezone(timedelta(hours=3))
TEST_MARK = "KH-ARCHTEST"
NOW = datetime.now(KSA).strftime("%Y/%m/%d - %H:%M")


def _count(conn: sqlite3.Connection) -> int:
    try:
        kcv._ensure_deleted_ids(conn)
        row = conn.execute(
            """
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
        ).fetchone()
        return int((row[0] if row else 0) or 0)
    except Exception:
        row = conn.execute("SELECT COUNT(*) FROM records").fetchone()
        return int((row[0] if row else 0) or 0)


def _test_save_record_to_db(rec: dict, device_hash: str) -> bool:
    payload = dict(rec or {})
    doc_no = str(payload.get("doc_no") or "").strip()
    form_id = str(payload.get("form_id") or "").strip()
    if not doc_no:
        return False
    conn = kcv.db_connect()
    try:
        kcv._ensure_core_tables(conn)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()]
        fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {}
        if not fields:
            raw = payload.get("fields_json")
            try:
                fields = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
            except Exception:
                fields = {}
        row = {
            "doc_no": doc_no,
            "form_id": form_id,
            "form_title": str(payload.get("form_title") or form_id),
            "category": str(payload.get("category") or "محضر"),
            "party_name": str(payload.get("party_name") or "اختبار"),
            "party_id": str(payload.get("party_id") or "-"),
            "plate_no": str(payload.get("plate_no") or "-"),
            "gps_coords": str(payload.get("gps_coords") or "بانتظار رصد الموقع"),
            "created_at": str(payload.get("created_at") or NOW),
            "fields_json": json.dumps(fields, ensure_ascii=False),
            "legal_text": str(payload.get("legal_text") or ""),
            "citizen_stamp_b64": str(payload.get("citizen_stamp_b64") or ""),
            "citizen_auth_mode": str(payload.get("citizen_auth_mode") or ""),
            "officer_stamp_b64": str(payload.get("officer_stamp_b64") or ""),
            "attachment_b64": str(payload.get("attachment_b64") or ""),
            "officer_full": str(payload.get("officer_full") or "اختبار"),
            "duty_full": str(payload.get("duty_full") or ""),
            "dept_name": str(payload.get("dept_name") or "قسم مرور العارضة"),
            "verify_hash": str(payload.get("verify_hash") or f"TEST-{doc_no}"),
            "officer_auth_mode": str(payload.get("officer_auth_mode") or ""),
            "duty_auth_mode": str(payload.get("duty_auth_mode") or ""),
            "duty_stamp_b64": str(payload.get("duty_stamp_b64") or ""),
            "receiver_name": str(payload.get("receiver_name") or ""),
            "receiver_role": str(payload.get("receiver_role") or ""),
            "device_hash": str(device_hash or "KHAFAR-TEST"),
            "signatures_json": str(payload.get("signatures_json") or "{}"),
            "archived_html": str(payload.get("archived_html") or "<div dir='rtl'>اختبار أرشيف</div>"),
        }
        write_cols = [c for c in cols if c != "id" and c in row]
        existing = None
        if form_id:
            existing = conn.execute(
                "SELECT id FROM records WHERE doc_no=? AND COALESCE(form_id,'')=? LIMIT 1",
                (doc_no, form_id),
            ).fetchone()
        if existing is None:
            existing = conn.execute(
                "SELECT id FROM records WHERE doc_no=? LIMIT 1",
                (doc_no,),
            ).fetchone()
        if existing:
            upd = [c for c in write_cols if c != "doc_no"]
            conn.execute(
                f"UPDATE records SET {', '.join(c + '=?' for c in upd)} WHERE id=?",
                [row[c] for c in upd] + [existing[0]],
            )
            rid = int(existing[0])
        else:
            conn.execute(
                f"INSERT INTO records ({', '.join(write_cols)}) VALUES ({', '.join('?' for _ in write_cols)})",
                [row[c] for c in write_cols],
            )
            rid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.commit()
        try:
            kcv.spill_record_heavy(conn, rid)
            conn.commit()
        except Exception:
            pass
    finally:
        conn.close()
    try:
        kcv.schedule_record_cloud_push(int(rid or 0), doc_no, str(row.get("created_at") or NOW))
    except Exception:
        pass
    return True


def _inject_saver() -> None:
    fake = types.ModuleType("app")
    fake.save_record_to_db = _test_save_record_to_db
    fake.DEVICE_HASH = "KHAFAR-TEST"
    sys.modules["app"] = fake


def _sample_rec(doc_no: str, form_id: str, category: str, title: str) -> dict:
    fields = {
        "اختبار": TEST_MARK,
        "form_id": form_id,
        "party_name": "فهد بن اختبار",
        "incident_no": "460999001",
    }
    return {
        "doc_no": doc_no,
        "form_id": form_id,
        "form_title": title,
        "category": category,
        "party_name": "فهد بن اختبار",
        "party_id": "1000000001",
        "plate_no": "أ ب ج 1234",
        "gps_coords": "17.4,42.8",
        "created_at": NOW,
        "fields": fields,
        "legal_text": f"نص رسمي تجريبي لـ {title}",
        "officer_full": "الرقيب / اختبار الحفظ",
        "duty_full": "وحدة الاختبار",
        "dept_name": "قسم مرور محافظة العارضة",
        "verify_hash": f"KHF-TEST-{form_id}",
        "archived_html": f"<div dir='rtl'><h1>{title}</h1><p>{TEST_MARK}</p></div>",
        "device_hash": "KHAFAR-TEST",
    }


def _sair_pack(form_type: str, title: str, doc_no: str) -> dict:
    return {
        "form_type": form_type,
        "title": title,
        "ref_no": doc_no,
        "hijri_date": "1448/07/11",
        "location": "طريق العارضة العام - نقطة اختبار",
        "officer_name": "اختبار الحفظ",
        "officer_rank": "رقيب",
        "party_name": "فهد بن اختبار",
        "party_id": "1000000001",
        "plate_no": "أ ب ج 1234",
        "wa_text": f"محضر تجريبي {title} — {TEST_MARK}",
        "values": {"details": "بيانات حالة تجريبية", "location": "طريق اختبار"},
    }


def _cleanup(conn: sqlite3.Connection) -> int:
    cur = conn.execute(
        "SELECT id, doc_no FROM records WHERE doc_no LIKE ? OR legal_text LIKE ? OR fields_json LIKE ?",
        (f"{TEST_MARK}%", f"%{TEST_MARK}%", f"%{TEST_MARK}%"),
    )
    rows = cur.fetchall()
    ids = [int(r[0]) for r in rows]
    docs = [str(r[1] or "") for r in rows]
    for rid in ids:
        conn.execute("DELETE FROM archive_media WHERE record_id=?", (rid,))
        conn.execute("DELETE FROM records WHERE id=?", (rid,))
    for doc in docs:
        if doc:
            conn.execute("DELETE FROM deleted_ids WHERE doc_no=?", (doc,))
    conn.commit()
    return len(ids)


def main() -> int:
    vault_root = tempfile.mkdtemp(prefix="khafar_test_vault_")
    db_dir = tempfile.mkdtemp(prefix="khafar_test_db_")
    db_path = os.path.join(db_dir, "khafar_unified.db")
    kcv.set_test_vault_root(vault_root)
    os.environ["KHAFAR_TEST_DB_PATH"] = db_path
    _inject_saver()
    conn = kcv.db_connect(db_path)
    kcv._ensure_core_tables(conn)
    try:
        _cleanup(conn)
        before = _count(conn)
        saved = []

        minutes = _sample_rec(f"{TEST_MARK}-MIN-INSPECT", "min_inspection", "محضر", "محضر تفتيش مركبة وجرد مقتنيات")
        if not save_unified_archive_record(minutes):
            raise SystemExit("فشل حفظ محضر نظامي عبر save_unified_archive_record")
        saved.append(("محضر", minutes["doc_no"], minutes["form_id"]))

        medical = _sample_rec(f"{TEST_MARK}-MED-MORGUE", "med_morgue", "إحالة طبية", "نموذج إيداع جثمان")
        if not save_unified_archive_record(medical):
            raise SystemExit("فشل حفظ نموذج طبي/جنائي عبر save_unified_archive_record")
        saved.append(("إحالة طبية", medical["doc_no"], medical["form_id"]))

        sair_paths = [
            ("daily52", "التكميل اليومي للمخالفات (52)"),
            ("takmeel_v", "تكميل مخالفات السير"),
            ("orig_sair", "محضر الرصد الآلي المتنقل (ساهر)"),
            ("wrong_v", "محضر مخالفة بالخطأ"),
            ("seizure", "محضر قبض مركبة ودراجة آلية"),
            ("checkpoint", "تقرير نقطة تفتيش وحملة ضبط مروري"),
            ("fleeing", "محضر هروب مركبة وعدم الانصياع"),
            ("refusal", "محضر امتناع سائق وعرقلة الضبط"),
            ("hazard", "محضر عائق وخطر على الطريق"),
            ("patrol_breakdown", "محضر تعطل دورية رسمية"),
            ("review_decl", "إقرار وتعهد مراجعة قسم مرور محافظة العارضة"),
        ]
        for form_type, title in sair_paths:
            doc_no = f"{TEST_MARK}-SAIR-{form_type.upper()}"
            html_doc = f"<div dir='rtl'><h1>{title}</h1><p>{TEST_MARK}</p></div>"
            ok, saved_no, note = _archive_sair_to_official_vault(
                _sair_pack(form_type, title, doc_no),
                html_doc,
                [],
                {"code": f"KHF-TEST-{form_type}"},
            )
            if not ok:
                raise SystemExit(f"فشل حفظ مسار السير {form_type}: {note}")
            saved.append(("السير", saved_no, f"sair_{form_type}"))

        saher = _sample_rec(
            f"{TEST_MARK}-SAIR-CASE",
            "sair_case_report",
            "السير",
            "محضر إثبات مخالفة رصد آلي متنقل (ساهر)",
        )
        if not save_unified_archive_record(saher):
            raise SystemExit("فشل حفظ محضر ساهر (sair_case_report)")
        saved.append(("السير", saher["doc_no"], saher["form_id"]))

        after_save = _count(conn)
        gained = after_save - before
        if gained < len(saved):
            raise SystemExit(f"عدّاد الأرشيف لم يرتفع كافياً: قبل={before} بعد={after_save} متوقع>={len(saved)}")

        missing = []
        for _cat, doc_no, form_id in saved:
            row = conn.execute(
                "SELECT id, category, form_id FROM records WHERE doc_no=? AND COALESCE(form_id,'')=? LIMIT 1",
                (doc_no, form_id),
            ).fetchone()
            if row is None:
                row = conn.execute(
                    "SELECT id, category, form_id FROM records WHERE doc_no=? LIMIT 1",
                    (doc_no,),
                ).fetchone()
            if row is None:
                missing.append(f"{form_id}:{doc_no}")
        if missing:
            raise SystemExit("سجلات الاختبار غير موجودة بعد الحفظ: " + ", ".join(missing))

        exported = []
        for _cat, doc_no, form_id in saved:
            cur = conn.execute("SELECT * FROM records WHERE doc_no=? ORDER BY id DESC LIMIT 1", (doc_no,))
            colnames = [d[0] for d in cur.description]
            row = cur.fetchone()
            exported.append(dict(zip(colnames, row)))
        ids = [int(item["id"]) for item in exported]
        for rid in ids:
            conn.execute("DELETE FROM archive_media WHERE record_id=?", (rid,))
            conn.execute("DELETE FROM records WHERE id=?", (rid,))
        conn.commit()
        mid = _count(conn)
        upserted = kcv._upsert_records_smart(conn, exported)
        conn.commit()
        if upserted < len(exported):
            raise SystemExit(f"المزامنة/الاسترجاع لم تُعد كل السجلات: {upserted}/{len(exported)}")
        after_restore = _count(conn)
        if after_restore < mid + len(exported):
            raise SystemExit(
                f"السجلات اختفت بعد الاسترجاع: mid={mid} after={after_restore} exported={len(exported)}"
            )
        vanished = []
        for _cat, doc_no, form_id in saved:
            row = conn.execute("SELECT id FROM records WHERE doc_no=? LIMIT 1", (doc_no,)).fetchone()
            if row is None:
                vanished.append(doc_no)
        if vanished:
            raise SystemExit("اختفت بعد الاسترجاع: " + ", ".join(vanished))

        deleted = _cleanup(conn)
        final = _count(conn)
        print("OK")
        print(f"saved={len(saved)} count_before={before} count_after_save={after_save} gained={gained}")
        print(f"upserted={upserted} after_restore={after_restore} deleted={deleted} final={final}")
        for cat, doc_no, form_id in saved:
            print(f"  {cat}\t{form_id}\t{doc_no}")
        if abs(final - before) > 0:
            print(f"WARN leftover_delta={final - before}")
        return 0
    finally:
        try:
            _cleanup(conn)
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        try:
            kcv.set_test_vault_root("")
        except Exception:
            pass
        os.environ.pop("KHAFAR_TEST_DB_PATH", None)
        shutil.rmtree(vault_root, ignore_errors=True)
        shutil.rmtree(db_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
