# -*- coding: utf-8 -*-
"""محضر وخطاب تعطل دورية رسمية — مشترك لوحدة الحوادث ووحدة السير."""
from __future__ import annotations

import hashlib
import html
import json
import sqlite3
import streamlit as st

FAULT_OPTIONS = [
    "عطل ميكانيكي بالمحرك",
    "ارتفاع حرارة المحرك",
    "عطل في ناقل الحركة",
    "عطل كهربائي",
    "عطل في البطارية",
    "عطل في الدينمو",
    "عطل في المكابح",
    "عطل في نظام التعليق",
    "تلف إطار",
    "بنشر إطار",
    "عطل في السفتي",
    "عطل في اللاسلكي",
    "أخرى — تحديد يدوي",
]
VEH_STATUS_OPTIONS = [
    "متوقفة تماماً وتحتاج سحب بسطحة إلى وحدة التموين والورشة",
    "قابلة للتحرك بحذر إلى مقر القسم لتسليمها لوحدة التموين",
    "تم تأمينها في مواقف القسم لتسليمها لوحدة التموين",
]
ALT_STATUS_OPTIONS = [
    "بانتظار تأمين دورية بديلة من وحدة التموين",
    "تم استلام دورية بديلة واستكمال المهام الميدانية",
    "تم تغطية الموقع مؤقتاً بدورية مساندة",
]

_FIELD_KEYS = (
    "patrol_no",
    "veh_model",
    "plate_no",
    "odometer",
    "hijri_dt",
    "tm",
    "location",
    "fault_type",
    "fault_other",
    "veh_status",
    "alt_status",
    "off_rank",
    "off_name",
    "off_contact",
    "supply_name",
    "narrative",
)


def _cfg(unit_kind: str) -> dict[str, str]:
    if unit_kind == "accidents":
        return {
            "unit_kind": "accidents",
            "unit_sub": "وحدة الحوادث",
            "pfx": "_kpb_acc_",
            "ref_prefix": "PB-A",
            "form_id": "min_patrol_breakdown",
            "form_type": "patrol_breakdown",
            "category": "محضر",
            "photo_tool": "patrol_breakdown_acc",
            "default_patrol": "دورية حوادث 1",
        }
    return {
        "unit_kind": "sair",
        "unit_sub": "وحدة السير",
        "pfx": "_kpb_sair_",
        "ref_prefix": "PB-S",
        "form_id": "sair_patrol_breakdown",
        "form_type": "patrol_breakdown",
        "category": "السير",
        "photo_tool": "patrol_breakdown",
        "default_patrol": "دورية سير 1",
    }


def apply_recall_fields(unit_kind: str, fields: dict | None) -> None:
    """تعبئة مفاتيح الجلسة من fields_json عند الاستدعاء من الأرشيف."""
    if not isinstance(fields, dict):
        return
    cfg = _cfg(unit_kind)
    pfx = cfg["pfx"]
    for key in _FIELD_KEYS:
        val = fields.get(key)
        if val is None or val == "":
            # توافق مع المفاتيح العربية في الأرشيف
            ar_map = {
                "patrol_no": "رقم / نداء الدورية",
                "veh_model": "نوع وطراز المركبة",
                "plate_no": "رقم اللوحة الرسمية",
                "odometer": "قراءة العداد",
                "hijri_dt": "التاريخ الهجري",
                "tm": "وقت حدوث التعطل",
                "location": "موقع التعطل",
                "fault_type": "تصنيف ونوع العطل",
                "fault_other": "وصف العطل اليدوي",
                "veh_status": "حالة المركبة",
                "alt_status": "التغطية الميدانية",
                "off_rank": "رتبة قائد الدورية",
                "off_name": "اسم قائد الدورية",
                "off_contact": "رقم الجوال / الرقم العسكري",
                "supply_name": "مستلم وحدة التموين",
                "narrative": "نص المحضر",
            }
            val = fields.get(ar_map.get(key, ""), "")
        if val is None or val == "":
            continue
        st.session_state[f"{pfx}{key}"] = val
    ref = str(fields.get("الرقم المرجعي") or fields.get("ref_no") or "").strip()
    if ref:
        st.session_state[f"_sff_stable_ref_{cfg['form_type']}_{cfg['unit_kind']}"] = ref


def _stable_ref(cfg: dict[str, str], sff) -> str:
    rk = f"_sff_stable_ref_{cfg['form_type']}_{cfg['unit_kind']}"
    if not st.session_state.get(rk):
        st.session_state[rk] = f"{cfg['ref_prefix']}-{sff._ksa_now().strftime('%m%d-%H%M%S')}"
    return str(st.session_state[rk])


def _reset_draft(cfg: dict[str, str], sff) -> None:
    pfx = cfg["pfx"]
    st.session_state[f"_sff_stable_ref_{cfg['form_type']}_{cfg['unit_kind']}"] = (
        f"{cfg['ref_prefix']}-{sff._ksa_now().strftime('%m%d-%H%M%S')}"
    )
    st.session_state[f"{pfx}locked"] = False
    st.session_state[f"_sff_locked_pb_{cfg['unit_kind']}"] = False
    st.session_state.pop(f"_sff_saved_fp_{cfg['form_type']}_{cfg['unit_kind']}", None)
    try:
        sff._clear_gated_pdf_bar_state(f"kpb_{cfg['unit_kind']}")
    except Exception:
        pass
    for key in _FIELD_KEYS:
        st.session_state.pop(f"{pfx}{key}", None)
        st.session_state.pop(f"{pfx}{key}__auto_prev", None)
    for state_key in list(st.session_state.keys()):
        sk = str(state_key)
        if sk.startswith(pfx) or (
            sk.startswith("_sff_uri_")
            and not any(tok in sk.lower() for tok in ("officer", "duty", "manager"))
        ):
            st.session_state.pop(state_key, None)
    for ident in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
        st.session_state.pop(ident, None)
    st.session_state.pop(f"{pfx}tm_default", None)
    try:
        import sair as _sair_photos
        _sair_photos.clear_tool_field_photos(cfg["photo_tool"])
    except Exception:
        pass


def _build_auto_narrative(d: dict[str, str]) -> str:
    return (
        f"أرفع لسعادتكم وللمختصين بوحدة التموين أنه أثناء قيامنا بمهام العمل الميداني على الدورية الرسمية رقم "
        f"({d['patrol_no']}) نوع ({d['veh_model']} — لوحة: {d['plate_no']}) في ({d['location']}) بتاريخ "
        f"({d['hijri_dt']} هـ) الساعة ({d['tm']})، طرأ على الدورية عطل فني يتمثل في ({d['fault_desc']})، "
        f"وحالتها الراهنة ({d['veh_status']})، وقد جرى تأمين المركبة فوراً ({d['alt_status']})؛ "
        f"وعليه نرفع لسعادتكم هذا المحضر للإحاطة والتوجيه لوحدة التموين باستلام الدورية وعمل الصيانة اللازمة "
        f"وتأمين البديل لضمان استمرارية العمل الميداني."
    )


def _build_whatsapp(cfg: dict[str, str], d: dict[str, str], off_rank: str, off_name: str) -> str:
    return (
        "*🚓 محضر وخطاب تعطل دورية رسمية*\n"
        f"*قسم مرور محافظة العارضة — {cfg['unit_sub']}*\n"
        f"*من:* قائد الدورية ({off_rank} / {off_name})\n"
        "*إلى:* سعادة مدير قسم مرور محافظة العارضة / وحدة التموين\n"
        "────────────────\n"
        f"• رقم / نداء الدورية: {d['patrol_no']}\n"
        f"• نوع وطراز المركبة: {d['veh_model']}\n"
        f"• رقم اللوحة الرسمية: {d['plate_no']}\n"
        f"• موقع التعطل: {d['location']}\n"
        f"• التاريخ / الوقت: {d['hijri_dt']} هـ — الساعة {d['tm']}\n"
        f"• نوع العطل الفني: {d['fault_desc']}\n"
        f"• حالة المركبة: {d['veh_status']}\n"
        f"• التغطية / البديل: {d['alt_status']}\n"
        f"• الطلب: استلام الدورية من وحدة التموين والصيانة اللازمة وتأمين البديل"
    )


def build_patrol_breakdown_a4(
    *,
    cfg: dict[str, str],
    ref_no: str,
    hijri_dt: str,
    d: dict[str, str],
    off_rank: str,
    off_name: str,
    off_contact: str,
    narrative: str,
    sig_blocks: list,
    seal_info: dict | None,
) -> str:
    import sair_field_forms as sff

    contact_line = html.escape(off_contact) if off_contact else "—"
    odo = html.escape(d.get("odometer") or "—")
    body = (
        '<div class="pb-route-box" style="border:1.6px solid #065F46;background:linear-gradient(90deg,#ECFDF5,#FFFBEB);'
        'border-radius:8px;padding:10px 12px;margin:0 0 10px 0;text-align:right!important;'
        '-webkit-print-color-adjust:exact;print-color-adjust:exact;">'
        f'<div style="font-size:13px;font-weight:900;color:#064E3B;line-height:1.55;">من: قائد الدورية الرسمية '
        f'({html.escape(off_rank)} / {html.escape(off_name)}) — {html.escape(cfg["unit_sub"])}</div>'
        '<div style="font-size:13px;font-weight:800;color:#064E3B;line-height:1.55;margin-top:3px;">'
        "إلى: سعادة مدير قسم مرور محافظة العارضة &nbsp;&nbsp;&nbsp; سلمه الله</div>"
        '<div style="font-size:13px;font-weight:800;color:#064E3B;line-height:1.55;margin-top:3px;">'
        "إلى: وحدة التموين والصيانة بقسم مرور محافظة العارضة &nbsp;&nbsp;&nbsp; (للاستلام وإجراء اللازم)</div>"
        "</div>"
        '<div style="font-size:13.5px;font-weight:800;margin:6px 0 10px 0;">السلام عليكم ورحمة الله وبركاته،،،</div>'
        '<div class="sec-title">أولاً: البيانات الرسمية للدورية المتعطلة وموقع البلاغ</div>'
        '<table class="grid-tbl pb-info-tbl">'
        "<tr>"
        f'<td class="lbl-cell">رقم / نداء الدورية</td><td>{html.escape(d["patrol_no"])}</td>'
        f'<td class="lbl-cell">نوع وطراز المركبة</td><td>{html.escape(d["veh_model"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">رقم اللوحة الرسمية</td><td>{html.escape(d["plate_no"])}</td>'
        f'<td class="lbl-cell">قراءة العداد (كم)</td><td>{odo}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">التاريخ الهجري</td><td>{html.escape(d["hijri_dt"])} هـ</td>'
        f'<td class="lbl-cell">وقت حدوث التعطل</td><td>{html.escape(d["tm"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">موقع التعطل</td><td>{html.escape(d["location"])}</td>'
        f'<td class="lbl-cell">تصنيف العطل الفني</td><td>{html.escape(d["fault_desc"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">حالة المركبة الراهنة</td><td>{html.escape(d["veh_status"])}</td>'
        f'<td class="lbl-cell">التغطية / البديل</td><td>{html.escape(d["alt_status"])}</td>'
        "</tr><tr>"
        f'<td class="lbl-cell">قائد الدورية</td><td>{html.escape(off_rank)} / {html.escape(off_name)}</td>'
        f'<td class="lbl-cell">جوال / رقم عسكري</td><td>{contact_line}</td>'
        "</tr></table>"
        '<div class="sec-title">ثانياً: تفاصيل واقعة التعطل والإجراء المتخذ والطلب</div>'
        f'<div class="note-box pb-note">{html.escape(narrative)}</div>'
        '<div class="closing-line" style="margin-top:12px;font-weight:800;">'
        "آمل الإحاطة والتوجيه بما ترونه، ولسعادتكم خالص التحية والتقدير،،،"
        "</div>"
    )

    out_html = sff._build_a4_shell(
        doc_title="محضر وخطاب تعطل دورية رسمية",
        doc_subtitle=f"{cfg['unit_sub']} — بلاغ فني وإحالة للتموين",
        hijri_date=hijri_dt,
        ref_no=ref_no,
        unit_name="قسم مرور محافظة العارضة",
        meta_line=f"الموقع: {d['location']}",
        body_html=body,
        sig_blocks=sig_blocks or [],
        seal_info=seal_info,
    )
    if cfg["unit_kind"] == "accidents":
        out_html = out_html.replace("<div>وحدة السير</div>", "<div>وحدة الحوادث</div>", 1)

    # ضبط حشوة ملء الصفحة عند غياب الصور
    has_photos = "kh-fp-box" in out_html or "kh-fp-img" in out_html
    if not has_photos:
        tune = (
            '<style id="pb-full-a4-tune">'
            "#print-area .pb-info-tbl td,#print-area .grid-tbl.pb-info-tbl td{"
            "padding:9px 10px!important;font-size:13px!important;line-height:1.4!important;}"
            "#print-area .pb-route-box{margin-bottom:12px!important;}"
            "#print-area .pb-note,#print-area .note-box.pb-note{"
            "padding:14px 16px!important;font-size:13.4px!important;line-height:1.7!important;min-height:120px!important;}"
            "#print-area .sec-title{margin-top:10px!important;margin-bottom:8px!important;}"
            "#print-area .closing-line{margin-top:16px!important;margin-bottom:8px!important;}"
            "</style>"
        )
        if "</head>" in out_html:
            out_html = out_html.replace("</head>", tune + "</head>", 1)
        else:
            out_html = tune + out_html
    return out_html


def _archive_record(
    *,
    cfg: dict[str, str],
    doc_pack: dict,
    a4_html: str,
    sig_blocks: list,
    seal_info: dict | None,
    fields_payload: dict,
) -> tuple[bool, str, str]:
    """حفظ موحّد في records + الخزنة السحابية."""
    import sair_field_forms as sff
    import khafar_cloud_vault as kcv

    if cfg["unit_kind"] == "sair":
        # مسار السير الرسمي (form_id = sair_patrol_breakdown)
        return sff._archive_sair_to_official_vault(doc_pack, a4_html, sig_blocks, seal_info)

    doc_no = str(doc_pack.get("ref_no") or "").strip()
    form_title = str(doc_pack.get("title") or "محضر وخطاب تعطل دورية رسمية").strip()
    hijri_dt = str(doc_pack.get("hijri_date") or "").strip()
    location = str(doc_pack.get("location") or "").strip()
    off_name = str(doc_pack.get("officer_name") or "").strip()
    off_rank = str(doc_pack.get("officer_rank") or "").strip()
    officer_full = f"{off_rank} / {off_name}".strip(" /") or "قائد الدورية"
    wa_text = str(doc_pack.get("wa_text") or "").strip()
    plate_no = str(doc_pack.get("plate_no") or fields_payload.get("plate_no") or "").strip()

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
        verify_hash = "KH-PB-" + hashlib.sha256(
            f"{doc_no}|{form_title}|{sff._ksa_now().isoformat()}".encode("utf-8")
        ).hexdigest().upper()[:8]

    try:
        import sair as _sair_photos
        snap = _sair_photos.field_photos_archive_snapshot()
        if isinstance(snap, dict) and snap.get("photos"):
            fields_payload["field_photos"] = snap["photos"]
            fields_payload["show_field_photos"] = bool(snap.get("show", True))
            fields_payload["photo_tool"] = snap.get("tool") or cfg["photo_tool"]
            fields_payload["photo_ref"] = snap.get("ref") or doc_no
    except Exception:
        pass

    now_str = sff._ksa_now().strftime(sff._CREATED_AT_FMT)
    unified_rec = {
        "doc_no": doc_no,
        "form_id": cfg["form_id"],
        "form_title": form_title,
        "category": cfg["category"],
        "party_name": officer_full,
        "party_id": str(fields_payload.get("off_contact") or ""),
        "plate_no": plate_no,
        "gps_coords": "",
        "created_at": now_str,
        "fields": fields_payload,
        "fields_json": json.dumps(fields_payload, ensure_ascii=False),
        "legal_text": wa_text,
        "officer_full": officer_full,
        "duty_full": officer_full,
        "dept_name": f"قسم مرور محافظة العارضة — {cfg['unit_sub']}",
        "verify_hash": verify_hash,
        "archived_html": a4_html,
        "officer_stamp_b64": sig_uri,
    }
    try:
        if sff.save_unified_archive_record(unified_rec):
            return True, doc_no, "saved:unified"
    except Exception:
        pass

    con = kcv.db_connect() if hasattr(kcv, "db_connect") else sqlite3.connect(str(kcv.get_unified_db_path()))
    saved_id = 0
    try:
        cols_meta = con.execute("PRAGMA table_info(records)").fetchall()
        table_cols = [r[1] for r in cols_meta]
        if not table_cols:
            raise RuntimeError("جدول الأرشيف records غير موجود")

        uses_uri = getattr(sff, "_STAMP_USES_DATA_URI", True)
        formatted_stamp = sff._format_stamp_for_records(sig_uri, uses_uri)
        sigs_obj = (
            [{"role": "قائد الدورية", "name": officer_full, "mode": auth_mode, "stamp": formatted_stamp}]
            if getattr(sff, "_SIGS_JSON_DEFAULT", "[]") == "[]"
            else {"officer": {"name": officer_full, "mode": auth_mode, "stamp": formatted_stamp}}
        )

        row_values = {
            "doc_no": doc_no,
            "form_id": cfg["form_id"],
            "form_title": form_title,
            "category": cfg["category"],
            "party_name": officer_full,
            "party_id": str(fields_payload.get("off_contact") or ""),
            "plate_no": plate_no,
            "gps_coords": "",
            "created_at": now_str,
            "fields_json": json.dumps(fields_payload, ensure_ascii=False),
            "legal_text": wa_text,
            "citizen_stamp_b64": "",
            "citizen_auth_mode": "",
            "officer_stamp_b64": formatted_stamp,
            "attachment_b64": "",
            "officer_full": officer_full,
            "duty_full": officer_full,
            "dept_name": f"قسم مرور محافظة العارضة — {cfg['unit_sub']}",
            "verify_hash": verify_hash,
            "officer_auth_mode": auth_mode,
            "duty_auth_mode": auth_mode,
            "duty_stamp_b64": formatted_stamp,
            "receiver_name": officer_full,
            "receiver_role": "قائد الدورية رافع المحضر",
            "archived_html": a4_html,
            "signatures_json": json.dumps(sigs_obj, ensure_ascii=False),
        }

        existing_id = sff.find_archive_record_id_for_update(
            con, form_id=cfg["form_id"], fields=fields_payload, verify_hash=verify_hash
        )
        existing = (existing_id,) if existing_id else None
        if existing:
            rid = int(existing[0])
            sets = []
            vals = []
            for k, v in row_values.items():
                if k in table_cols and k != "doc_no":
                    sets.append(f"{k}=?")
                    vals.append(v)
            if sets:
                vals.append(rid)
                con.execute(f"UPDATE records SET {', '.join(sets)} WHERE id=?", vals)
            saved_id = rid
            if hasattr(kcv, "revive_deleted_record"):
                try:
                    kcv.revive_deleted_record(con, doc_no=doc_no, verify_hash=verify_hash)
                except Exception:
                    pass
        else:
            insert_cols = [c for c in row_values.keys() if c in table_cols]
            placeholders = ",".join("?" for _ in insert_cols)
            con.execute(
                f"INSERT INTO records ({','.join(insert_cols)}) VALUES ({placeholders})",
                [row_values[c] for c in insert_cols],
            )
            saved_id = int(con.execute("SELECT last_insert_rowid()").fetchone()[0])
        con.commit()
        try:
            kcv.spill_record_heavy(con, int(saved_id))
        except Exception:
            pass
    finally:
        try:
            con.close()
        except Exception:
            pass

    try:
        sff.clear_unified_archive_count_caches()
    except Exception:
        pass
    try:
        push_fn = getattr(kcv, "schedule_record_cloud_push", None)
        if callable(push_fn):
            push_fn(int(saved_id or 0), doc_no, now_str, str(kcv.get_unified_db_path()))
    except Exception:
        pass
    return True, doc_no, f"saved:{saved_id}"


def render_patrol_breakdown_ui(
    unit_kind: str = "sair",
    def_off_name: str = "",
    def_off_rank: str = "",
    def_off_id: str = "",
    def_hijri: str = "",
) -> None:
    import sair_field_forms as sff

    cfg = _cfg(unit_kind)
    pfx = cfg["pfx"]
    lock_key = f"{pfx}locked"
    is_locked = bool(
        st.session_state.get(lock_key, False)
        or st.session_state.get(f"_sff_locked_pb_{cfg['unit_kind']}", False)
    )

    # استدعاء أرشيف معلّق
    recall = st.session_state.pop(f"{pfx}recall", None)
    if isinstance(recall, dict):
        apply_recall_fields(unit_kind, recall)

    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;">🚓 محضر وخطاب تعطل دورية رسمية</div>'
        f'<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">قسم مرور محافظة العارضة — {html.escape(cfg["unit_sub"])} · '
        "توثيق فني وإحالة لوحدة التموين مع واتساب وطباعة A4</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    if not def_hijri:
        def_hijri = sff._today_hijri_str()
    if not def_off_name:
        def_off_name = str(st.session_state.get("_sff_remembered_off_name") or st.session_state.get("sair_officer_name") or "").strip()
    if not def_off_rank:
        def_off_rank = str(st.session_state.get("_sff_remembered_off_rank") or st.session_state.get("sair_officer_rank") or "").strip()

    defaults = {
        f"{pfx}patrol_no": cfg["default_patrol"],
        f"{pfx}veh_model": "",
        f"{pfx}plate_no": "",
        f"{pfx}odometer": "",
        f"{pfx}location": "محافظة العارضة — الطريق العام",
        f"{pfx}off_name": def_off_name or "",
        f"{pfx}off_contact": def_off_id or "",
        f"{pfx}supply_name": "",
        f"{pfx}fault_other": "",
    }
    for _dk, _dv in defaults.items():
        if _dk not in st.session_state:
            st.session_state[_dk] = _dv
    tm_default = st.session_state.get(f"{pfx}tm_default") or sff._ksa_now().strftime("%H:%M")
    st.session_state[f"{pfx}tm_default"] = tm_default
    if f"{pfx}tm" not in st.session_state:
        st.session_state[f"{pfx}tm"] = tm_default

    c1, c2, c3, c4 = st.columns(4)
    patrol_no = c1.text_input("رقم / نداء الدورية", key=f"{pfx}patrol_no", disabled=is_locked)
    veh_model = c2.text_input("نوع وطراز المركبة الرسمية", key=f"{pfx}veh_model", disabled=is_locked)
    plate_no = c3.text_input("رقم اللوحة الرسمية", key=f"{pfx}plate_no", disabled=is_locked)
    odometer = c4.text_input("قراءة العداد الحالية (كم)", key=f"{pfx}odometer", disabled=is_locked)

    d1, d2, d3, d4 = st.columns(4)
    hijri_dt = sff._hijri_date_input(d1, "التاريخ الهجري", def_hijri, f"{pfx}hijri_dt", disabled=is_locked)
    tm = d2.text_input("وقت حدوث التعطل", key=f"{pfx}tm", disabled=is_locked)
    location = d3.text_input("موقع التعطل", key=f"{pfx}location", disabled=is_locked)
    _veh_legacy = "متوقفة تماماً وتحتاج سحب بسطحة إلى وحدة التموين / الورشة"
    if st.session_state.get(f"{pfx}veh_status") == _veh_legacy:
        st.session_state[f"{pfx}veh_status"] = VEH_STATUS_OPTIONS[0]
    fault_type = d4.selectbox(
        "تصنيف ونوع العطل الفني",
        FAULT_OPTIONS,
        key=f"{pfx}fault_type",
        disabled=is_locked,
    )
    fault_other = ""
    if fault_type == "أخرى — تحديد يدوي":
        fault_other = st.text_input("حدد نوع العطل يدوياً", key=f"{pfx}fault_other", disabled=is_locked)
    fault_desc = fault_other.strip() if fault_type == "أخرى — تحديد يدوي" and str(fault_other or "").strip() else fault_type

    s1, s2 = st.columns(2)
    veh_status = s1.selectbox(
        "حالة المركبة الراهنة والإجراء الفوري",
        VEH_STATUS_OPTIONS,
        key=f"{pfx}veh_status",
        disabled=is_locked,
    )
    alt_status = s2.selectbox(
        "وضع التغطية الميدانية / الدورية البديلة",
        ALT_STATUS_OPTIONS,
        key=f"{pfx}alt_status",
        disabled=is_locked,
    )

    o1, o2, o3 = st.columns(3)
    off_rank = sff._rank_selectbox(o1, "رتبة قائد الدورية", def_off_rank, f"{pfx}off_rank", disabled=is_locked)
    off_name = o2.text_input("اسم قائد الدورية", key=f"{pfx}off_name", disabled=is_locked)
    off_contact = o3.text_input(
        "رقم الجوال / الرقم العسكري لقائد الدورية (اختياري)",
        key=f"{pfx}off_contact",
        disabled=is_locked,
    )
    sff._remember_officer(off_name, off_rank)

    supply_name = st.text_input(
        "اسم مستلم وحدة التموين (اختياري — يُترك للتعبئة عند الاستلام)",
        key=f"{pfx}supply_name",
        disabled=is_locked,
    )

    data = {
        "patrol_no": str(patrol_no or "").strip() or cfg["default_patrol"],
        "veh_model": str(veh_model or "").strip() or "فورد تورس — دورية رسمية",
        "plate_no": str(plate_no or "").strip() or "—",
        "odometer": str(odometer or "").strip(),
        "hijri_dt": str(hijri_dt or "").strip() or def_hijri,
        "tm": str(tm or "").strip() or tm_default,
        "location": str(location or "").strip() or "محافظة العارضة — الطريق العام",
        "fault_desc": fault_desc,
        "veh_status": veh_status,
        "alt_status": alt_status,
    }
    auto_nar = _build_auto_narrative(data)
    narrative = sff._auto_sync_textarea(
        "نص الخطاب والمحضر التلقائي (قابل للتعديل)",
        auto_nar,
        f"{pfx}narrative",
        height=140,
        disabled=is_locked,
    )

    wa = _build_whatsapp(cfg, data, off_rank, off_name)
    sff._render_whatsapp_bar(wa, f"pb_{cfg['unit_kind']}")
    st.code(wa, language=None)

    ref_no = _stable_ref(cfg, sff)
    try:
        import sair as _sair_photos
        _sair_photos.prepare_photo_tool(cfg["photo_tool"])
        _sair_photos.render_sair_field_photos(cfg["photo_tool"], ref_no, locked=is_locked)
    except Exception:
        pass

    phone_line = f"جوال / رقم عسكري: {off_contact}" if str(off_contact or "").strip() else ""
    supply_line = str(supply_name or "").strip() or "مستلم وحدة التموين (عند الاستلام)"
    sig_blocks, seal_info = sff.render_accidents_style_signatures_section(
        f"pb_{cfg['unit_kind']}",
        ref_no,
        [
            {
                "role_title": "قائد الدورية رافع المحضر",
                "person_line": f"{off_rank} / {off_name}".strip(" /"),
                "extra_line": phone_line,
                "save_tag": "patrol_commander",
            },
            {
                "role_title": "استلام وإجراء وحدة التموين",
                "person_line": supply_line,
                "extra_line": "وحدة التموين — قسم مرور محافظة العارضة",
                "save_tag": "supply_unit",
            },
        ],
    )

    a4_html = build_patrol_breakdown_a4(
        cfg=cfg,
        ref_no=ref_no,
        hijri_dt=data["hijri_dt"],
        d=data,
        off_rank=off_rank,
        off_name=off_name,
        off_contact=str(off_contact or "").strip(),
        narrative=narrative,
        sig_blocks=sig_blocks,
        seal_info=seal_info,
    )

    fields_payload = {
        "patrol_no": data["patrol_no"],
        "veh_model": data["veh_model"],
        "plate_no": data["plate_no"],
        "odometer": data["odometer"],
        "hijri_dt": data["hijri_dt"],
        "tm": data["tm"],
        "location": data["location"],
        "fault_type": fault_type,
        "fault_other": fault_other,
        "veh_status": veh_status,
        "alt_status": alt_status,
        "off_rank": off_rank,
        "off_name": off_name,
        "off_contact": str(off_contact or "").strip(),
        "supply_name": str(supply_name or "").strip(),
        "narrative": narrative,
        "رقم / نداء الدورية": data["patrol_no"],
        "نوع وطراز المركبة": data["veh_model"],
        "رقم اللوحة الرسمية": data["plate_no"],
        "قراءة العداد": data["odometer"],
        "التاريخ الهجري": data["hijri_dt"],
        "وقت حدوث التعطل": data["tm"],
        "موقع التعطل": data["location"],
        "تصنيف ونوع العطل": fault_desc,
        "حالة المركبة": veh_status,
        "التغطية الميدانية": alt_status,
        "رتبة قائد الدورية": off_rank,
        "اسم قائد الدورية": off_name,
        "رقم الجوال / الرقم العسكري": str(off_contact or "").strip(),
        "مستلم وحدة التموين": str(supply_name or "").strip(),
        "نص المحضر": narrative,
        "الرقم المرجعي": ref_no,
        "الوحدة": cfg["unit_sub"],
    }

    doc_pack = {
        "form_type": cfg["form_type"],
        "title": f"محضر تعطل دورية ({data['patrol_no']})",
        "ref_no": ref_no,
        "hijri_date": data["hijri_dt"],
        "location": data["location"],
        "officer_name": off_name,
        "officer_rank": off_rank,
        "wa_text": wa,
        "plate_no": data["plate_no"],
        "party_name": (
            str(data["patrol_no"] or "").strip()
            if str(data["patrol_no"] or "").strip().startswith("دورية")
            else f"دورية {data['patrol_no']}"
        ),
        "values": fields_payload,
    }
    st.session_state["_sff_last_ready_doc"] = doc_pack
    st.session_state["_sff_last_ready_html"] = a4_html

    pdf_locked = bool(
        is_locked
        or st.session_state.get(f"_sff_locked_pb_{cfg['unit_kind']}", False)
    )
    from khafar_pdf_slot import consume_pdf_prepare_save, render_queued_pdf
    render_queued_pdf(
        a4_html,
        file_name=f"{ref_no}.pdf",
        key_prefix=f"kpb_{cfg['unit_kind']}",
        prepare_now=bool(pdf_locked),
    )
    pdf_save = consume_pdf_prepare_save(f"kpb_{cfg['unit_kind']}")
    st.markdown(
        '<div style="color:#065F46;font-size:14.5px;font-weight:700;margin:8px 2px 10px 2px;">'
        "✅ يُحفظ في الأرشيف الرسمي عند الضغط على زر الحفظ"
        "</div>",
        unsafe_allow_html=True,
    )

    fp_key = f"_sff_saved_fp_{cfg['form_type']}_{cfg['unit_kind']}"
    cur_fp = hashlib.sha256(a4_html.encode("utf-8")).hexdigest()[:24]
    pending_lock_save = bool(pdf_locked and st.session_state.get(fp_key) != cur_fp)

    a1, a2 = st.columns(2)
    with a1:
        force_save = st.button(
            "💾 حفظ / تحديث في الأرشيف الرسمي",
            width="stretch",
            type="primary",
            key=f"{pfx}force_save",
        )
        if force_save or pdf_save or pending_lock_save:
            st.session_state.pop(fp_key, None)
            try:
                ok, saved_no, _note = _archive_record(
                    cfg=cfg,
                    doc_pack=doc_pack,
                    a4_html=a4_html,
                    sig_blocks=sig_blocks,
                    seal_info=seal_info,
                    fields_payload=fields_payload,
                )
                if ok:
                    st.session_state[fp_key] = cur_fp
                    st.success(f"✅ تم الحفظ في الأرشيف الرسمي برقم ({saved_no}).")
                else:
                    st.error("تعذر الحفظ في الأرشيف.")
            except Exception as exc:
                st.error(f"تعذر الحفظ في الأرشيف: {exc}")
    with a2:
        if st.button("🆕 بدء محضر / رقم جديد", use_container_width=True, key=f"{pfx}new_doc"):
            _reset_draft(cfg, sff)
            st.rerun()

