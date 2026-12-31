# -*- coding: utf-8 -*-
"""إقرار وتعهد مراجعة قسم مرور محافظة العارضة — وحدتا السير والحوادث."""
from __future__ import annotations

import hashlib
import html
import json
import sqlite3
from typing import Any

import streamlit as st

from khafar_choice_rules import (
    MULTISELECT_PLACEHOLDER,
    NO_PLATE_VALUE,
    REVIEW_ACCIDENT_REASONS,
    REVIEW_ACCIDENT_ROLES,
    REVIEW_ATTENDANCE_TIMES,
    REVIEW_ID_TYPES,
    REVIEW_PLATE_STATUS,
    REVIEW_REPRESENTED_KINDS,
    REVIEW_REPRESENTATIVE_ROLES,
    REVIEW_SAIR_REASONS,
    REVIEW_SAIR_ROLES,
    REVIEW_WEEKDAYS,
    choice_is_unset,
    format_official_choices,
    migrate_multiselect_value,
    migrate_select_value,
    plate_text_when_absent,
    plates_are_absent,
    review_case_mode,
)

DOC_TITLE = "إقرار وتعهد مراجعة قسم مرور محافظة العارضة"

_FIELD_KEYS = (
    "full_name",
    "nationality",
    "id_type",
    "id_no",
    "phone",
    "role",
    "represented_nature",
    "veh_type",
    "veh_model",
    "veh_color",
    "plate_status",
    "plate_no",
    "asset_desc",
    "incident_no",
    "incident_date",
    "location",
    "review_day",
    "review_date",
    "attend_time",
    "review_reasons",
    "notes",
    "off_rank",
    "off_name",
)


def _cfg(unit_kind: str) -> dict[str, Any]:
    if unit_kind == "accidents":
        return {
            "unit_kind": "accidents",
            "unit_sub": "وحدة الحوادث",
            "unit_full": "قسم مرور محافظة العارضة - وحدة الحوادث",
            "pfx": "_krd_acc_",
            "ref_prefix": "RD-A",
            "form_id": "decl_review_visit",
            "form_type": "review_decl",
            "category": "إقرار",
            "roles": REVIEW_ACCIDENT_ROLES,
            "reasons": REVIEW_ACCIDENT_REASONS,
            "location_label": "موقع الحادث",
        }
    return {
        "unit_kind": "sair",
        "unit_sub": "وحدة السير",
        "unit_full": "قسم مرور محافظة العارضة - وحدة السير",
        "pfx": "_krd_sair_",
        "ref_prefix": "RD-S",
        "form_id": "sair_review_decl",
        "form_type": "review_decl",
        "category": "السير",
        "roles": REVIEW_SAIR_ROLES,
        "reasons": REVIEW_SAIR_REASONS,
        "location_label": "موقع الضبط",
    }


def _section_two_title(mode: str) -> str:
    if mode == "property":
        return "ثانياً: بيانات العين المتضررة والواقعة المرتبطة"
    if mode == "pedestrian":
        return "ثانياً: بيانات واقعة الحادث المرتبطة"
    if mode == "representative_unset":
        return "ثانياً: بيانات الطرف الممثَّل والواقعة المرتبطة"
    return "ثانياً: بيانات المركبة والواقعة المرتبطة"


def _location_label(cfg: dict[str, Any], mode: str) -> str:
    if cfg.get("unit_kind") == "accidents" and mode == "property":
        return "موقع العين والحادث"
    return str(cfg.get("location_label") or "موقع الحادث")


def _optional_row(label: str, value: str) -> str:
    if not str(value or "").strip():
        return ""
    return (
        "<tr>"
        f'<td class="lbl-cell">{html.escape(label)}</td>'
        f'<td colspan="3">{html.escape(str(value).strip())}</td>'
        "</tr>"
    )


def apply_recall_fields(unit_kind: str, fields: dict | None) -> None:
    if not isinstance(fields, dict):
        return
    cfg = _cfg(unit_kind)
    pfx = cfg["pfx"]
    ar_map = {
        "full_name": "الاسم الرباعي",
        "nationality": "الجنسية",
        "id_type": "نوع الهوية",
        "id_no": "رقم الهوية / الإقامة",
        "phone": "رقم الجوال",
        "role": "صفة المُقِر",
        "represented_nature": "طبيعة الطرف الممثَّل",
        "veh_type": "نوع المركبة",
        "veh_model": "طراز المركبة",
        "veh_color": "لون المركبة",
        "plate_status": "حالة اللوحة",
        "plate_no": "رقم اللوحة",
        "asset_desc": "وصف العين المتضررة",
        "incident_no": "رقم البلاغ",
        "incident_date": "تاريخ البلاغ",
        "location": cfg["location_label"],
        "review_day": "يوم المراجعة",
        "review_date": "تاريخ المراجعة",
        "attend_time": "وقت الحضور",
        "review_reasons": "سبب المراجعة",
        "notes": "ملاحظات إضافية",
        "off_rank": "رتبة رجل المرور",
        "off_name": "اسم رجل المرور",
    }
    for key in _FIELD_KEYS:
        val = fields.get(key)
        if val in (None, ""):
            val = fields.get(ar_map.get(key, ""), "")
        if val in (None, ""):
            continue
        if key == "review_reasons":
            st.session_state[f"{pfx}{key}"] = migrate_multiselect_value(val, cfg["reasons"])
        elif key in {"id_type", "role", "represented_nature", "plate_status", "review_day", "attend_time"}:
            opts = {
                "id_type": REVIEW_ID_TYPES,
                "role": cfg["roles"],
                "represented_nature": REVIEW_REPRESENTED_KINDS,
                "plate_status": REVIEW_PLATE_STATUS,
                "review_day": REVIEW_WEEKDAYS,
                "attend_time": REVIEW_ATTENDANCE_TIMES,
            }[key]
            mapped = migrate_select_value(val, opts)
            if mapped:
                st.session_state[f"{pfx}{key}"] = mapped
        else:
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
    st.session_state[f"_sff_locked_rd_{cfg['unit_kind']}"] = False
    st.session_state.pop(f"_sff_saved_fp_{cfg['form_type']}_{cfg['unit_kind']}", None)
    try:
        sff._clear_gated_pdf_bar_state(f"krd_{cfg['unit_kind']}")
    except Exception:
        pass
    for key in _FIELD_KEYS:
        st.session_state.pop(f"{pfx}{key}", None)
    for state_key in list(st.session_state.keys()):
        sk = str(state_key)
        if sk.startswith(pfx) or (
            sk.startswith("_sff_uri_")
            and not any(tok in sk.lower() for tok in ("officer", "duty", "manager"))
        ):
            st.session_state.pop(state_key, None)
    for ident in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
        st.session_state.pop(ident, None)


def _sig_meta(sig_blocks: list, index: int) -> dict:
    if sig_blocks and len(sig_blocks) > index and len(sig_blocks[index]) > 3:
        meta = sig_blocks[index][3]
        if isinstance(meta, dict):
            return meta
    return {}


def _sig_uri_and_mode(meta: dict) -> tuple[str, str]:
    raw_u = str(meta.get("data_uri") or "")
    if raw_u.startswith("data:image/"):
        mode = "بصمة رقمية" if meta.get("mode") == "fp" else "توقيع حي"
        return raw_u, mode
    return "", "توقيع ورقي"


def build_review_decl_text(cfg: dict[str, Any], d: dict[str, str]) -> str:
    unit_word = cfg["unit_sub"]
    return (
        "أقر أنا الموضح اسمي وبيانات هويتي أعلاه، وأنا بكامل أهليتي المعتبرة شرعاً ونظاماً، "
        f"بأنني تبلغت رسمياً بوجوب مراجعة قسم مرور محافظة العارضة ({unit_word}) "
        f"في الموعد المحدد يوم ({d['review_day']}) الموافق ({d['review_date']}) "
        f"وقت الحضور ({d['attend_time']})، وذلك لغرض: ({d['reasons_text']})، "
        "وأتعهد بالحضور شخصياً في الموعد المقرر دون تأخير مع إحضار أصول الوثائق المطلوبة، "
        "وفي حال تخلفي عن المراجعة في الموعد المحدد أتحمل كافة الإجراءات النظامية المترتبة على ذلك "
        "وفق نظام المرور ولائحته التنفيذية، وعلى ذلك جرى الفهم والإقرار والتوقيع."
    )


def _cell(label: str, value: str) -> str:
    return (
        f'<td class="lbl-cell">{html.escape(label)}</td>'
        f"<td>{html.escape(value or '—')}</td>"
    )


def build_review_decl_a4(
    *,
    cfg: dict[str, Any],
    ref_no: str,
    hijri_dt: str,
    d: dict[str, str],
    legal_text: str,
    sig_blocks: list,
    seal_info: dict | None,
) -> str:
    import sair_field_forms as sff

    notes = d.get("notes") or "لا توجد ملاحظات إضافية"
    mode = str(d.get("case_mode") or "vehicle")
    section_title = str(d.get("section_two_title") or _section_two_title(mode))
    location_label = str(d.get("location_label") or _location_label(cfg, mode))
    role_cell = d["role"]
    if d.get("represented_nature") and not choice_is_unset(d.get("represented_nature")):
        role_cell = f"{d['role']} — {d['represented_nature']}"
    if mode == "property":
        section_two = (
            f'<div class="sec-title">{html.escape(section_title)}</div>'
            '<table class="grid-tbl rd-info-tbl">'
            "<tr>"
            + _cell("وصف العين المتضررة", d.get("asset_desc") or "")
            + _cell(location_label, d["location"])
            + "</tr>"
            + _optional_row("رقم البلاغ", d.get("incident_no") or "")
            + "</table>"
        )
    elif mode == "pedestrian":
        extra = ""
        incident_no = str(d.get("incident_no") or "").strip()
        incident_date = str(d.get("incident_date") or "").strip()
        if incident_no and incident_date:
            extra += "<tr>" + _cell("رقم البلاغ", incident_no) + _cell("تاريخ البلاغ", incident_date) + "</tr>"
        elif incident_no:
            extra += _optional_row("رقم البلاغ", incident_no)
        elif incident_date:
            extra += _optional_row("تاريخ البلاغ", incident_date)
        section_two = (
            f'<div class="sec-title">{html.escape(section_title)}</div>'
            '<table class="grid-tbl rd-info-tbl">'
            "<tr>"
            + _cell(location_label, d["location"])
            + _cell("صفة الطرف", "مشاة")
            + "</tr>"
            + extra
            + "</table>"
        )
    else:
        section_two = (
            f'<div class="sec-title">{html.escape(section_title)}</div>'
            '<table class="grid-tbl rd-info-tbl">'
            "<tr>"
            + _cell("نوع المركبة", d["veh_type"])
            + _cell("طراز المركبة", d["veh_model"])
            + "</tr><tr>"
            + _cell("لون المركبة", d["veh_color"])
            + _cell("حالة اللوحة", d["plate_status"])
            + "</tr><tr>"
            + _cell("رقم اللوحة", d["plate_no"])
            + _cell(location_label, d["location"])
            + "</tr></table>"
        )
    body = (
        '<div class="sec-title">أولاً: بيانات الشخص المُقِر بالمراجعة</div>'
        '<table class="grid-tbl rd-info-tbl">'
        "<tr>"
        + _cell("الاسم الرباعي", d["full_name"])
        + _cell("الجنسية", d["nationality"])
        + "</tr><tr>"
        + _cell("نوع الهوية", d["id_type"])
        + _cell("رقم الهوية / الإقامة", d["id_no"])
        + "</tr><tr>"
        + _cell("رقم الجوال", d["phone"])
        + _cell("صفة المُقِر", role_cell)
        + "</tr></table>"
        + section_two
        + '<div class="sec-title">ثالثاً: موعد المراجعة وسببها</div>'
        '<table class="grid-tbl rd-info-tbl">'
        "<tr>"
        + _cell("يوم المراجعة", d["review_day"])
        + _cell("تاريخ المراجعة", d["review_date"])
        + "</tr><tr>"
        + _cell("وقت الحضور", d["attend_time"])
        + _cell("الجهة", cfg["unit_full"])
        + "</tr><tr>"
        + f'<td class="lbl-cell">سبب المراجعة</td><td colspan="3">{html.escape(d["reasons_text"])}</td>'
        + "</tr><tr>"
        + f'<td class="lbl-cell">ملاحظات / مستندات مطلوبة</td><td colspan="3">{html.escape(notes)}</td>'
        + "</tr></table>"
        + '<div class="sec-title">رابعاً: نص الإقرار والتعهد</div>'
        f'<div class="note-box rd-legal">{html.escape(legal_text)}</div>'
    )

    out_html = sff._build_a4_shell(
        doc_title=DOC_TITLE,
        doc_subtitle=cfg["unit_full"],
        hijri_date=hijri_dt,
        ref_no=ref_no,
        unit_name="قسم مرور محافظة العارضة",
        meta_line=f"{location_label}: {d['location']}",
        body_html=body,
        sig_blocks=sig_blocks or [],
        seal_info=seal_info,
    )
    if cfg["unit_kind"] == "accidents":
        out_html = out_html.replace(
            '<div style="white-space:nowrap!important;text-align:center!important;">وحدة السير</div>',
            '<div style="white-space:nowrap!important;text-align:center!important;">وحدة الحوادث</div>',
            1,
        )

    tune = (
        '<style id="rd-a4-fit">'
        "#print-area .rd-info-tbl td{padding:4px 7px!important;font-size:11.6px!important;line-height:1.32!important;}"
        "#print-area .sec-title{font-size:12.2px!important;padding:3px 8px!important;margin:5px 0 4px 0!important;}"
        "#print-area .rd-legal,#print-area .note-box.rd-legal{"
        "padding:8px 10px!important;font-size:12px!important;line-height:1.55!important;margin-bottom:4px!important;}"
        "#print-area .a4-footer-zone{margin-top:6px!important;padding-top:5px!important;}"
        "#print-area .sig-role-txt{font-size:12px!important;}"
        "#print-area .sig-person-txt{font-size:11.6px!important;}"
        "#print-area .seal-bar{margin-top:4px!important;padding:3px 8px!important;font-size:10px!important;}"
        "@media print{#print-area{page-break-after:avoid!important;break-after:avoid!important;}}"
        "</style>"
    )
    if "</head>" in out_html:
        out_html = out_html.replace("</head>", tune + "</head>", 1)
    else:
        out_html = tune + out_html
    return out_html


def _archive_record(
    *,
    cfg: dict[str, Any],
    doc_pack: dict,
    a4_html: str,
    sig_blocks: list,
    seal_info: dict | None,
    fields_payload: dict,
) -> tuple[bool, str, str]:
    import sair_field_forms as sff
    import khafar_cloud_vault as kcv

    doc_no = str(doc_pack.get("ref_no") or "").strip()
    form_title = str(doc_pack.get("title") or DOC_TITLE).strip()
    hijri_dt = str(doc_pack.get("hijri_date") or "").strip()
    location = str(doc_pack.get("location") or "").strip()
    off_name = str(doc_pack.get("officer_name") or "").strip()
    off_rank = str(doc_pack.get("officer_rank") or "").strip()
    officer_full = f"{off_rank} / {off_name}".strip(" /") or "رجل المرور"
    party_name = str(doc_pack.get("party_name") or "").strip()
    party_id = str(doc_pack.get("party_id") or "").strip()
    plate_no = str(doc_pack.get("plate_no") or "").strip()
    wa_text = str(doc_pack.get("wa_text") or "").strip()

    citizen_uri, citizen_mode = _sig_uri_and_mode(_sig_meta(sig_blocks, 0))
    officer_uri, officer_mode = _sig_uri_and_mode(_sig_meta(sig_blocks, 1))

    verify_hash = ""
    if isinstance(seal_info, dict) and seal_info.get("code"):
        verify_hash = str(seal_info["code"])
    else:
        verify_hash = "KH-RD-" + hashlib.sha256(
            f"{doc_no}|{form_title}|{sff._ksa_now().isoformat()}".encode("utf-8")
        ).hexdigest().upper()[:8]

    now_str = sff._ksa_now().strftime(sff._CREATED_AT_FMT)
    unified_rec = {
        "doc_no": doc_no,
        "form_id": cfg["form_id"],
        "form_title": form_title,
        "category": cfg["category"],
        "party_name": party_name,
        "party_id": party_id,
        "plate_no": plate_no,
        "gps_coords": "",
        "created_at": now_str,
        "fields": fields_payload,
        "fields_json": json.dumps(fields_payload, ensure_ascii=False),
        "legal_text": wa_text,
        "officer_full": officer_full,
        "duty_full": officer_full,
        "dept_name": cfg["unit_full"],
        "verify_hash": verify_hash,
        "archived_html": a4_html,
        "citizen_stamp_b64": citizen_uri,
        "officer_stamp_b64": officer_uri,
    }
    try:
        if sff.save_unified_archive_record(unified_rec):
            return True, doc_no, "saved:unified"
    except Exception:
        pass

    con = kcv.db_connect() if hasattr(kcv, "db_connect") else sqlite3.connect(str(kcv.get_unified_db_path()))
    saved_id = 0
    action_kind = "حفظ"
    try:
        cols_meta = con.execute("PRAGMA table_info(records)").fetchall()
        table_cols = [r[1] for r in cols_meta]
        if not table_cols:
            raise RuntimeError("جدول الأرشيف records غير موجود")

        uses_uri = getattr(sff, "_STAMP_USES_DATA_URI", False)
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

        citizen_stamp = sff._format_stamp_for_records(citizen_uri, uses_uri)
        officer_stamp = sff._format_stamp_for_records(officer_uri, uses_uri)
        sigs_obj = {
            "citizen": {"name": party_name, "mode": citizen_mode, "stamp": citizen_stamp},
            "officer": {"name": officer_full, "mode": officer_mode, "stamp": officer_stamp},
        }

        row_values = {
            "doc_no": doc_no,
            "form_id": cfg["form_id"],
            "form_title": form_title,
            "category": cfg["category"],
            "party_name": party_name,
            "party_id": party_id,
            "plate_no": plate_no,
            "gps_coords": "",
            "created_at": now_str,
            "fields_json": json.dumps(fields_payload, ensure_ascii=False),
            "legal_text": wa_text,
            "citizen_stamp_b64": citizen_stamp,
            "citizen_auth_mode": citizen_mode,
            "officer_stamp_b64": officer_stamp,
            "attachment_b64": "",
            "officer_full": officer_full,
            "duty_full": officer_full,
            "dept_name": cfg["unit_full"],
            "verify_hash": verify_hash,
            "officer_auth_mode": officer_mode,
            "duty_auth_mode": officer_mode,
            "duty_stamp_b64": officer_stamp,
            "receiver_name": officer_full,
            "receiver_role": "رجل المرور محرر الإقرار",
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
            for key, val in row_values.items():
                if key in table_cols and key != "doc_no":
                    sets.append(f"{key}=?")
                    vals.append(val)
            if sets:
                vals.append(rid)
                con.execute(f"UPDATE records SET {', '.join(sets)} WHERE id=?", vals)
            saved_id = rid
            action_kind = "تحديث"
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
            action_kind = "إدراج"
        con.commit()
        try:
            kcv.spill_record_heavy(con, int(saved_id))
            con.commit()
        except Exception:
            pass
    finally:
        try:
            con.close()
        except Exception:
            pass

    if cfg["unit_kind"] == "sair":
        try:
            sff._save_sair_log(cfg["form_type"], form_title, doc_no, hijri_dt, wa_text, fields_payload)
        except Exception:
            pass

    try:
        import khafar_stats as _ks
        _ks.log_document_certified({
            "doc_no": doc_no,
            "form_id": cfg["form_id"],
            "form_title": form_title,
            "category": cfg["category"],
            "officer_full": officer_full,
            "dept_name": cfg["unit_full"],
            "verify_hash": verify_hash,
        })
    except Exception:
        pass

    try:
        sff.clear_unified_archive_count_caches()
    except Exception:
        pass
    try:
        push_fn = getattr(kcv, "schedule_record_cloud_push", None)
        if callable(push_fn):
            push_fn(int(saved_id or 0), doc_no, now_str)
    except Exception:
        pass
    return True, doc_no, f"{action_kind}:{saved_id}"


def _collect_gaps(cfg: dict[str, Any], d: dict[str, str], reasons: list[str]) -> list[str]:
    gaps: list[str] = []
    if not d["full_name"]:
        gaps.append("الاسم الرباعي")
    if choice_is_unset(d["id_type"]):
        gaps.append("نوع الهوية")
    if not d["id_no"]:
        gaps.append("رقم الهوية / الإقامة")
    if not d["phone"]:
        gaps.append("رقم الجوال")
    if choice_is_unset(d["role"]):
        gaps.append("صفة المُقِر")
    mode = str(d.get("case_mode") or "vehicle")
    if d.get("role") in REVIEW_REPRESENTATIVE_ROLES:
        if choice_is_unset(d.get("represented_nature")):
            gaps.append("طبيعة الطرف الممثَّل")
    if mode == "vehicle":
        if not d["veh_type"]:
            gaps.append("نوع المركبة")
        if choice_is_unset(d["plate_status"]):
            gaps.append("حالة اللوحة")
        if not plates_are_absent(d["plate_status"]) and not d["plate_no"]:
            gaps.append("رقم اللوحة")
    elif mode == "property":
        if not d.get("asset_desc"):
            gaps.append("وصف العين المتضررة")
    if not d["location"]:
        gaps.append(str(d.get("location_label") or cfg["location_label"]))
    if choice_is_unset(d["review_day"]):
        gaps.append("يوم المراجعة")
    if not d["review_date"]:
        gaps.append("تاريخ المراجعة")
    if choice_is_unset(d["attend_time"]):
        gaps.append("وقت الحضور")
    if not reasons:
        gaps.append("سبب المراجعة")
    if not d["off_name"]:
        gaps.append("اسم رجل المرور")
    return gaps


def render_review_decl_ui(
    unit_kind: str = "sair",
    def_off_name: str = "",
    def_off_rank: str = "",
    def_off_id: str = "",
    def_hijri: str = "",
) -> None:
    import sair_field_forms as sff

    cfg = _cfg(unit_kind)
    pfx = cfg["pfx"]
    lock_key = f"_sff_locked_rd_{cfg['unit_kind']}"
    is_locked = bool(st.session_state.get(lock_key, False))

    recall = st.session_state.pop(f"{pfx}recall", None)
    if isinstance(recall, dict):
        apply_recall_fields(unit_kind, recall)

    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        f'<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;">{html.escape(DOC_TITLE)}</div>'
        f'<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">{html.escape(cfg["unit_full"])} · '
        "تبليغ رسمي بموعد المراجعة مع توقيع المُقِر ورجل المرور</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    if not def_hijri:
        def_hijri = sff._today_hijri_str()
    if not def_off_name:
        def_off_name = str(
            st.session_state.get("_sff_remembered_off_name")
            or st.session_state.get("sair_officer_name")
            or ""
        ).strip()
    if not def_off_rank:
        def_off_rank = str(
            st.session_state.get("_sff_remembered_off_rank")
            or st.session_state.get("sair_officer_rank")
            or ""
        ).strip()

    if f"{pfx}off_name" not in st.session_state:
        st.session_state[f"{pfx}off_name"] = def_off_name
    if f"{pfx}review_date" not in st.session_state:
        st.session_state[f"{pfx}review_date"] = def_hijri

    st.markdown("#### أولاً: بيانات الشخص المُقِر بالمراجعة")
    c1, c2 = st.columns(2)
    full_name = c1.text_input("الاسم الرباعي", key=f"{pfx}full_name", disabled=is_locked)
    nationality = c2.text_input("الجنسية", key=f"{pfx}nationality", disabled=is_locked)
    c3, c4, c5 = st.columns(3)
    id_type = sff._exclusive_select(c3, "نوع الهوية", REVIEW_ID_TYPES, f"{pfx}id_type", disabled=is_locked)
    id_no = c4.text_input("رقم الهوية / الإقامة", key=f"{pfx}id_no", disabled=is_locked)
    phone = c5.text_input("رقم الجوال للتبليغ والتواصل", key=f"{pfx}phone", disabled=is_locked)
    role = sff._exclusive_select(st, "صفة المُقِر", cfg["roles"], f"{pfx}role", disabled=is_locked)
    represented_nature = ""
    if str(role or "") in REVIEW_REPRESENTATIVE_ROLES:
        represented_nature = sff._exclusive_select(
            st,
            "طبيعة الطرف الممثَّل",
            REVIEW_REPRESENTED_KINDS,
            f"{pfx}represented_nature",
            disabled=is_locked,
        )
    case_mode = review_case_mode(role, represented_nature)
    location_label = _location_label(cfg, case_mode)
    st.markdown(f"#### {_section_two_title(case_mode)}")
    veh_type = veh_model = veh_color = plate_status = plate_no = ""
    asset_desc = incident_no = incident_date = ""
    if case_mode == "vehicle":
        v1, v2, v3 = st.columns(3)
        veh_type = v1.text_input("نوع المركبة", key=f"{pfx}veh_type", disabled=is_locked)
        veh_model = v2.text_input("طراز المركبة", key=f"{pfx}veh_model", disabled=is_locked)
        veh_color = v3.text_input("لون المركبة", key=f"{pfx}veh_color", disabled=is_locked)
        p1, p2 = st.columns(2)
        plate_status = sff._exclusive_select(
            p1, "حالة اللوحة", REVIEW_PLATE_STATUS, f"{pfx}plate_status", disabled=is_locked
        )
        plate_absent = plates_are_absent(plate_status)
        if plate_absent:
            st.session_state[f"{pfx}plate_no"] = plate_text_when_absent(st.session_state.get(f"{pfx}plate_no"))
        elif str(st.session_state.get(f"{pfx}plate_no") or "").strip() == NO_PLATE_VALUE:
            st.session_state[f"{pfx}plate_no"] = ""
        plate_no = p2.text_input(
            "رقم اللوحة",
            key=f"{pfx}plate_no",
            disabled=is_locked or plate_absent,
        )
        if plate_absent:
            plate_no = NO_PLATE_VALUE
            st.caption("المركبة بدون لوحات، ويُعتمد رقم الهيكل أو أوصاف المركبة عند الحاجة.")
        location = st.text_input(location_label, key=f"{pfx}location", disabled=is_locked)
    elif case_mode == "property":
        asset_desc = st.text_input(
            "وصف العين المتضررة",
            key=f"{pfx}asset_desc",
            placeholder="سور منزل سكني، واجهة محل، عمود إنارة",
            disabled=is_locked,
        )
        location = st.text_input(location_label, key=f"{pfx}location", disabled=is_locked)
        incident_no = st.text_input("رقم البلاغ إن وجد", key=f"{pfx}incident_no", disabled=is_locked)
    elif case_mode == "pedestrian":
        location = st.text_input(location_label, key=f"{pfx}location", disabled=is_locked)
        i1, i2 = st.columns(2)
        incident_no = i1.text_input("رقم البلاغ", key=f"{pfx}incident_no", disabled=is_locked)
        incident_date = i2.text_input("تاريخ البلاغ", key=f"{pfx}incident_date", disabled=is_locked)
    else:
        st.caption("حدد طبيعة الطرف الممثَّل لإظهار البيانات المناسبة للواقعة.")
        location = st.text_input(location_label, key=f"{pfx}location", disabled=is_locked)

    st.markdown("#### ثالثاً: موعد المراجعة وسببها")
    t1, t2, t3 = st.columns(3)
    review_day = sff._exclusive_select(t1, "يوم المراجعة", REVIEW_WEEKDAYS, f"{pfx}review_day", disabled=is_locked)
    review_date = sff._hijri_date_input(t2, "تاريخ المراجعة", def_hijri, f"{pfx}review_date", disabled=is_locked)
    attend_time = sff._exclusive_select(
        t3, "وقت الحضور", REVIEW_ATTENDANCE_TIMES, f"{pfx}attend_time", disabled=is_locked
    )
    reasons_key = f"{pfx}review_reasons"
    if reasons_key in st.session_state:
        st.session_state[reasons_key] = migrate_multiselect_value(st.session_state.get(reasons_key), cfg["reasons"])
    review_reasons = st.multiselect(
        "سبب المراجعة",
        cfg["reasons"],
        key=reasons_key,
        placeholder=MULTISELECT_PLACEHOLDER,
        disabled=is_locked,
    )
    notes = st.text_area(
        "ملاحظات إضافية أو مستندات مطلوب إحضارها (اختياري)",
        key=f"{pfx}notes",
        height=80,
        disabled=is_locked,
    )

    st.markdown("#### رابعاً: رجل المرور محرر الإقرار")
    o1, o2 = st.columns(2)
    off_rank = sff._rank_selectbox(o1, "رتبة رجل المرور", def_off_rank, f"{pfx}off_rank", disabled=is_locked)
    off_name = o2.text_input("اسم رجل المرور", key=f"{pfx}off_name", disabled=is_locked)
    sff._remember_officer(str(off_name or ""), str(off_rank or ""))

    reasons_text = format_official_choices(review_reasons)
    data = {
        "full_name": str(full_name or "").strip(),
        "nationality": str(nationality or "").strip(),
        "id_type": str(id_type or "").strip(),
        "id_no": str(id_no or "").strip(),
        "phone": str(phone or "").strip(),
        "role": str(role or "").strip(),
        "represented_nature": str(represented_nature or "").strip(),
        "case_mode": case_mode,
        "section_two_title": _section_two_title(case_mode),
        "location_label": location_label,
        "veh_type": str(veh_type or "").strip(),
        "veh_model": str(veh_model or "").strip(),
        "veh_color": str(veh_color or "").strip(),
        "plate_status": str(plate_status or "").strip(),
        "plate_no": str(plate_no or "").strip(),
        "asset_desc": str(asset_desc or "").strip(),
        "incident_no": str(incident_no or "").strip(),
        "incident_date": str(incident_date or "").strip(),
        "location": str(location or "").strip(),
        "review_day": str(review_day or "").strip(),
        "review_date": str(review_date or "").strip() or def_hijri,
        "attend_time": str(attend_time or "").strip(),
        "reasons_text": reasons_text,
        "notes": str(notes or "").strip(),
        "off_rank": str(off_rank or "").strip(),
        "off_name": str(off_name or "").strip(),
    }
    gaps = _collect_gaps(cfg, data, list(review_reasons or []))
    legal_text = build_review_decl_text(cfg, data)
    st.markdown("##### نص الإقرار الرسمي")
    st.info(legal_text)

    ref_no = _stable_ref(cfg, sff)
    sig_blocks, seal_info = sff.render_accidents_style_signatures_section(
        f"rd_{cfg['unit_kind']}",
        ref_no,
        [
            {
                "role_title": "توقيع المُقِر بالمراجعة",
                "person_line": data["full_name"] or "المُقِر بالمراجعة",
                "extra_line": f"هوية: {data['id_no'] or '—'}  ·  جوال: {data['phone'] or '—'}",
                "save_tag": "review_declarant",
            },
            {
                "role_title": "توقيع رجل المرور (مُحرِّر الإقرار / المُبلِّغ)",
                "person_line": f"{data['off_rank']} / {data['off_name']}".strip(" /"),
                "extra_line": cfg["unit_full"],
                "save_tag": "review_officer",
            },
        ],
    )

    if gaps:
        st.warning("الحفظ والطباعة يتوقفان حتى استكمال الحقول الإلزامية وتحديد الخيارات بدقة: " + "، ".join(gaps))
        return

    a4_html = build_review_decl_a4(
        cfg=cfg,
        ref_no=ref_no,
        hijri_dt=data["review_date"],
        d=data,
        legal_text=legal_text,
        sig_blocks=sig_blocks,
        seal_info=seal_info,
    )

    fields_payload = {
        **{k: data[k] for k in data},
        "review_reasons": list(review_reasons or []),
        "الاسم الرباعي": data["full_name"],
        "الجنسية": data["nationality"],
        "نوع الهوية": data["id_type"],
        "رقم الهوية / الإقامة": data["id_no"],
        "رقم الجوال": data["phone"],
        "صفة المُقِر": data["role"],
        "طبيعة الطرف الممثَّل": data["represented_nature"],
        "نوع المركبة": data["veh_type"],
        "طراز المركبة": data["veh_model"],
        "لون المركبة": data["veh_color"],
        "حالة اللوحة": data["plate_status"],
        "رقم اللوحة": data["plate_no"],
        "وصف العين المتضررة": data["asset_desc"],
        "رقم البلاغ": data["incident_no"],
        "تاريخ البلاغ": data["incident_date"],
        data["location_label"]: data["location"],
        "يوم المراجعة": data["review_day"],
        "تاريخ المراجعة": data["review_date"],
        "وقت الحضور": data["attend_time"],
        "سبب المراجعة": reasons_text,
        "ملاحظات إضافية": data["notes"],
        "رتبة رجل المرور": data["off_rank"],
        "اسم رجل المرور": data["off_name"],
        "نص الإقرار": legal_text,
        "الرقم المرجعي": ref_no,
        "الوحدة": cfg["unit_sub"],
        "ref_no": ref_no,
    }

    wa = (
        f"*{DOC_TITLE}*\n"
        f"*{cfg['unit_full']}*\n"
        f"• المُقِر: {data['full_name']} — هوية {data['id_no']}\n"
        f"• الجوال: {data['phone']}\n"
        f"• الصفة: {data['role']}\n"
        + (
            f"• العين المتضررة: {data['asset_desc']} — {data['location']}\n"
            if data["case_mode"] == "property"
            else (
                f"• الواقعة: مشاة — {data['location']}\n"
                if data["case_mode"] == "pedestrian"
                else f"• المركبة: {data['veh_type']} {data['veh_model']} — {data['plate_status']} {data['plate_no']}\n"
            )
        )
        + f"• الموعد: يوم {data['review_day']} الموافق {data['review_date']} — {data['attend_time']}\n"
        + f"• السبب: {reasons_text}"
    )
    try:
        sff._render_whatsapp_bar(wa, f"rd_{cfg['unit_kind']}")
    except Exception:
        pass

    doc_pack = {
        "form_type": cfg["form_type"],
        "title": DOC_TITLE,
        "ref_no": ref_no,
        "hijri_date": data["review_date"],
        "location": data["location"],
        "officer_name": data["off_name"],
        "officer_rank": data["off_rank"],
        "wa_text": wa,
        "plate_no": data["plate_no"] if data["case_mode"] == "vehicle" else "",
        "party_name": data["full_name"],
        "party_id": data["id_no"],
        "values": fields_payload,
    }
    st.session_state["_sff_last_ready_doc"] = dict(doc_pack)
    st.session_state["_sff_last_ready_html"] = a4_html

    pdf_locked = bool(is_locked or st.session_state.get(f"_sff_locked_rd_{cfg['unit_kind']}", False))
    sff.render_gated_pdf_action_bar(
        a4_html,
        file_name=f"{ref_no}.pdf",
        key_prefix=f"krd_{cfg['unit_kind']}",
        locked=pdf_locked,
    )
    from khafar_pdf_slot import consume_pdf_prepare_save
    pdf_save = consume_pdf_prepare_save(f"krd_{cfg['unit_kind']}")
    st.markdown(
        '<div style="color:#065F46;font-size:14.5px;font-weight:700;margin:8px 2px 10px 2px;">'
        "يُحفظ في الأرشيف الرسمي عند الضغط على زر الحفظ أو تجهيز PDF"
        "</div>",
        unsafe_allow_html=True,
    )

    fp_key = f"_sff_saved_fp_{cfg['form_type']}_{cfg['unit_kind']}"
    cur_fp = hashlib.sha256(a4_html.encode("utf-8")).hexdigest()[:24]
    pending_lock_save = bool(pdf_locked and st.session_state.get(fp_key) != cur_fp)

    a1, a2 = st.columns(2)
    with a1:
        force_save = st.button(
            "حفظ / تحديث في الأرشيف الرسمي",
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
                    st.success(f"تم الحفظ في الأرشيف الرسمي برقم ({saved_no}).")
                else:
                    st.error("تعذر الحفظ في الأرشيف.")
            except Exception as exc:
                st.error(f"تعذر الحفظ في الأرشيف: {exc}")
    with a2:
        if st.button("بدء إقرار / رقم جديد", width="stretch", key=f"{pfx}new_doc"):
            _reset_draft(cfg, sff)
            st.rerun()

