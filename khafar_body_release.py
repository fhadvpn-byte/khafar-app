# -*- coding: utf-8 -*-
"""خطاب تسليم جثمان — وحدة الحوادث."""
from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
import sys
from typing import Any

import streamlit as st

from khafar_choice_rules import (
    BODY_DECEASED_ID_TYPES,
    BODY_DECEASED_ROLES,
    BODY_HOSPITAL_OTHER,
    BODY_HOSPITALS,
    BODY_RECEIVER_AGENT,
    BODY_RECEIVER_DELEGATE,
    BODY_RECEIVER_ID_TYPES,
    BODY_RECEIVER_RELATIONS,
    BODY_RELEASE_BASIS,
    BODY_RELEASE_BASIS_PROSECUTION,
    BODY_RELEASE_PURPOSES,
    choice_is_unset,
    migrate_select_value,
)

DOC_TITLE = "خطاب تسليم جثمان"
FORM_ID = "letter_body_release"
PFX = "_kbr_"
DEFAULT_MGR_TITLE = "مدير قسم مرور العارضة"
DEFAULT_MGR_RANK = "رئيس رقباء"
DEFAULT_MGR_NAME = "سلمان بن علي دوشي"

_FIELD_KEYS = (
    "hospital",
    "hospital_other",
    "incident_no",
    "incident_date",
    "incident_time",
    "incident_place",
    "letter_date",
    "attachments",
    "deceased_name",
    "deceased_nat",
    "deceased_id_type",
    "deceased_id",
    "deceased_role",
    "death_notice",
    "release_basis",
    "pros_no",
    "pros_date",
    "release_purpose",
    "receiver_name",
    "receiver_nat",
    "receiver_phone",
    "receiver_id_type",
    "receiver_id",
    "receiver_relation",
    "agency_no",
    "agency_date",
    "mandate_no",
    "mandate_issuer",
    "include_receiver_sig",
    "off_rank",
    "off_name",
    "mgr_title",
    "mgr_rank",
    "mgr_name",
)


def apply_recall_fields(fields: dict | None) -> None:
    if not isinstance(fields, dict):
        return
    select_opts = {
        "hospital": BODY_HOSPITALS,
        "deceased_id_type": BODY_DECEASED_ID_TYPES,
        "deceased_role": BODY_DECEASED_ROLES,
        "release_basis": BODY_RELEASE_BASIS,
        "release_purpose": BODY_RELEASE_PURPOSES,
        "receiver_id_type": BODY_RECEIVER_ID_TYPES,
        "receiver_relation": BODY_RECEIVER_RELATIONS,
    }
    ar_map = {
        "hospital": "المستشفى",
        "hospital_other": "اسم المستشفى اليدوي",
        "incident_no": "رقم بلاغ / ملف الحادث",
        "incident_date": "تاريخ وقوع الحادث",
        "incident_time": "وقت الحادث",
        "incident_place": "موقع وقوع الحادث",
        "letter_date": "تاريخ الخطاب",
        "attachments": "المرفقات",
        "deceased_name": "اسم المتوفى",
        "deceased_nat": "جنسية المتوفى",
        "deceased_id_type": "نوع إثبات هوية المتوفى",
        "deceased_id": "رقم هوية المتوفى",
        "deceased_role": "صفة المتوفى في الحادث",
        "death_notice": "إشعار الوفاة الطبي",
        "release_basis": "مسوغ التسليم",
        "pros_no": "رقم خطاب النيابة",
        "pros_date": "تاريخ خطاب النيابة",
        "release_purpose": "الغرض من التسليم",
        "receiver_name": "اسم المستلم",
        "receiver_nat": "جنسية المستلم",
        "receiver_phone": "جوال المستلم",
        "receiver_id_type": "نوع هوية المستلم",
        "receiver_id": "رقم هوية المستلم",
        "receiver_relation": "صفة المستلم",
        "agency_no": "رقم الوكالة",
        "agency_date": "تاريخ الوكالة",
        "mandate_no": "رقم التفويض",
        "mandate_issuer": "جهة صدور التفويض",
        "off_rank": "رتبة معد الإجراء",
        "off_name": "اسم معد الإجراء",
        "mgr_title": "مسمى مدير القسم",
        "mgr_rank": "رتبة مدير القسم",
        "mgr_name": "اسم مدير القسم",
    }
    for key in _FIELD_KEYS:
        val = fields.get(key)
        if val in (None, ""):
            val = fields.get(ar_map.get(key, ""), "")
        if val in (None, ""):
            continue
        if key in select_opts:
            mapped = migrate_select_value(val, select_opts[key])
            if mapped:
                st.session_state[f"{PFX}{key}"] = mapped
        elif key == "include_receiver_sig":
            st.session_state[f"{PFX}{key}"] = bool(val) if not isinstance(val, str) else val not in {"0", "false", "لا"}
        else:
            st.session_state[f"{PFX}{key}"] = val
    ref = str(fields.get("الرقم المرجعي") or fields.get("ref_no") or "").strip()
    if ref:
        st.session_state["_kbr_stable_ref"] = ref


def _stable_ref(sff) -> str:
    if not st.session_state.get("_kbr_stable_ref"):
        st.session_state["_kbr_stable_ref"] = f"BR-{sff._ksa_now().strftime('%m%d-%H%M%S')}"
    return str(st.session_state["_kbr_stable_ref"])


def _hospital_name(d: dict[str, str]) -> str:
    if d.get("hospital") == BODY_HOSPITAL_OTHER:
        return str(d.get("hospital_other") or "").strip()
    return str(d.get("hospital") or "").strip()


def _basis_text(d: dict[str, str]) -> str:
    basis = str(d.get("release_basis") or "").strip()
    if basis == BODY_RELEASE_BASIS_PROSECUTION:
        extra = []
        if d.get("pros_no"):
            extra.append(f"رقم ({d['pros_no']})")
        if d.get("pros_date"):
            extra.append(f"تاريخ ({d['pros_date']})")
        if extra:
            return f"{basis} {' '.join(extra)}"
    return basis


def _relation_text(d: dict[str, str]) -> str:
    rel = str(d.get("receiver_relation") or "").strip()
    if rel == BODY_RECEIVER_AGENT:
        bits = [rel]
        if d.get("agency_no"):
            bits.append(f"رقم الوكالة ({d['agency_no']})")
        if d.get("agency_date"):
            bits.append(f"تاريخها ({d['agency_date']})")
        return " — ".join(bits)
    if rel == BODY_RECEIVER_DELEGATE:
        bits = [rel]
        if d.get("mandate_no"):
            bits.append(f"رقم التفويض ({d['mandate_no']})")
        if d.get("mandate_issuer"):
            bits.append(f"جهة صدوره ({d['mandate_issuer']})")
        return " — ".join(bits)
    return rel


def build_body_release_text(d: dict[str, str]) -> str:
    notice = ""
    if str(d.get("death_notice") or "").strip():
        notice = f" ورقم وتاريخ إشعار الوفاة الطبي ({d['death_notice']})."
    return (
        "السلام عليكم ورحمة الله وبركاته، وبعد:\n"
        "إشارةً إلى الحادث المروري المباشر من قِبل قسم مرور محافظة العارضة (وحدة الحوادث) "
        f"رقم ({d['incident_no']}) وتاريخ ({d['incident_date']}) الواقع في ({d['incident_place']})، "
        "والذي نتج عنه وفاة المذكور أدناه (رحمه الله) والمودع جثمانه بثلاجة الموتى في مستشفاكم؛ "
        f"ونظراً لـ {_basis_text(d)}، نفيد سعادتكم بأنه لا مانع لدينا من تسليم جثمان المتوفى إلى مستلمه "
        "الموضحة هويته وصفته في البيان أدناه، "
        f"وذلك لـ {d['release_purpose']}، بعد استكمال الإجراءات الطبية والنظامية المتبعة لديكم "
        f"وأخذ التوقيع اللازم بالاستلام.{notice}"
    )


def _manager_settings() -> dict[str, Any]:
    main = sys.modules.get("__main__")
    getter = getattr(main, "get_manager_signature_settings", None) if main else None
    if callable(getter):
        try:
            data = getter()
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _rank_with_slash(rank: str) -> str:
    text = str(rank or "").strip().rstrip("/").strip()
    return f"{text} /" if text else ""


def _sig_uri(meta: dict | None) -> str:
    raw = str((meta or {}).get("data_uri") or "")
    return raw if raw.startswith("data:image/") else ""


def _manager_sig_meta() -> dict:
    cfg = _manager_settings()
    raw = str(cfg.get("manager_sig_b64") or "").strip()
    meta = {"mode": "paper", "data_uri": "", "badge": ""}
    if bool(cfg.get("auto_insert", True)) and raw:
        uri = raw if raw.startswith("data:image/") else "data:image/png;base64," + raw
        meta = {"mode": "sig", "data_uri": uri, "badge": ""}
    return meta


def _manager_sig_block(d: dict[str, str] | None = None) -> tuple[str, str, str, dict]:
    data = d or {}
    title = str(data.get("mgr_title") or DEFAULT_MGR_TITLE).strip() or DEFAULT_MGR_TITLE
    rank = str(data.get("mgr_rank") or DEFAULT_MGR_RANK).strip() or DEFAULT_MGR_RANK
    name = str(data.get("mgr_name") or DEFAULT_MGR_NAME).strip() or DEFAULT_MGR_NAME
    return (title, _rank_with_slash(rank), name, _manager_sig_meta())


def _official_footer_html(
    d: dict[str, str],
    *,
    preparer_meta: dict | None,
    receiver_meta: dict | None,
    include_receiver: bool,
) -> str:
    preparer_line = " ".join(
        part for part in (str(d.get("off_rank") or "").strip(), str(d.get("off_name") or "").strip()) if part
    ) or "—"
    preparer_uri = _sig_uri(preparer_meta)
    if preparer_uri:
        endorse_html = (
            f'<img class="br-endorse-img" src="{preparer_uri}" alt="تأشيرة معد الإجراء" '
            'style="max-height:22px;max-width:72px;object-fit:contain;display:block;margin:2px 0 0 auto;" />'
        )
    else:
        endorse_html = '<div class="br-endorse-space" style="height:18px;margin-top:2px;"></div>'

    mgr_title = html.escape(str(d.get("mgr_title") or DEFAULT_MGR_TITLE).strip() or DEFAULT_MGR_TITLE)
    mgr_rank = html.escape(_rank_with_slash(str(d.get("mgr_rank") or DEFAULT_MGR_RANK).strip() or DEFAULT_MGR_RANK))
    mgr_name = html.escape(str(d.get("mgr_name") or DEFAULT_MGR_NAME).strip() or DEFAULT_MGR_NAME)
    mgr_uri = _sig_uri(_manager_sig_meta())
    if mgr_uri:
        mgr_sig_html = (
            f'<img class="br-mgr-sig" src="{mgr_uri}" alt="توقيع مدير القسم" '
            'style="max-height:52px;max-width:180px;object-fit:contain;display:block;margin:4px auto 0 auto;" />'
        )
    else:
        mgr_sig_html = (
            '<div class="br-mgr-sig-space" style="height:46px;margin-top:4px;"></div>'
            '<div style="width:140px;border-bottom:1px dotted #6B7280;margin:0 auto;"></div>'
        )

    receiver_html = ""
    if include_receiver:
        recv_uri = _sig_uri(receiver_meta)
        recv_name = html.escape(str(d.get("receiver_name") or "مستلم أصل الخطاب"))
        if recv_uri:
            recv_mark = (
                f'<img src="{recv_uri}" alt="توقيع مستلم أصل الخطاب" '
                'style="max-height:28px;max-width:90px;object-fit:contain;display:inline-block;vertical-align:middle;" />'
            )
        else:
            recv_mark = '<span style="display:inline-block;min-width:90px;border-bottom:1px dotted #9CA3AF;">&nbsp;</span>'
        receiver_html = (
            '<div class="br-receiver-row" style="margin:0 0 6px 0;padding:4px 8px;border:1px solid #D1D5DB;'
            'border-radius:4px;font-size:11px;color:#374151;text-align:right;">'
            f"استلام أصل الخطاب: {recv_name} &nbsp;&nbsp; التوقيع: {recv_mark}"
            "</div>"
        )

    return (
        receiver_html
        + '<table class="br-official-foot" style="width:100%;border-collapse:collapse;margin-top:2px;">'
        "<tr>"
        '<td class="br-endorse-cell" style="width:42%;vertical-align:top;text-align:right;padding:4px 8px 2px 8px;border:none;">'
        '<div style="font-size:11.5px;font-weight:600;color:#374151;line-height:1.45;">'
        f"معد الإجراء: {html.escape(preparer_line)}</div>"
        '<div style="font-size:11px;font-weight:600;color:#4B5563;line-height:1.4;margin-top:2px;">التأشيرة:</div>'
        + endorse_html
        + "</td>"
        '<td class="br-mgr-cell" style="width:58%;vertical-align:top;text-align:center;padding:2px 8px;border:none;">'
        f'<div style="font-size:13.4px;font-weight:900;color:#064E3B;line-height:1.45;">{mgr_title}</div>'
        f'<div style="font-size:13px;font-weight:800;color:#111827;line-height:1.4;">{mgr_rank}</div>'
        f'<div style="font-size:13.2px;font-weight:900;color:#111827;line-height:1.4;">{mgr_name}</div>'
        + mgr_sig_html
        + "</td>"
        "</tr></table>"
    )


def _cell(label: str, value: str) -> str:
    return f'<td class="lbl-cell">{html.escape(label)}</td><td>{html.escape(value or "—")}</td>'


def build_body_release_a4(
    *,
    ref_no: str,
    letter_date: str,
    attachments: str,
    d: dict[str, str],
    legal_text: str,
    sig_blocks: list,
    seal_info: dict | None,
    include_receiver: bool = False,
) -> str:
    import sair_field_forms as sff

    hospital = _hospital_name(d)
    heading = f"سعادة مدير ({hospital}) — وفقه الله / المحترم"
    body = (
        f'<div class="br-addr">{html.escape(heading)}</div>'
        '<div class="br-dept">إلى وحدة شؤون الوفيات / ثلاجة الموتى</div>'
        f'<div class="note-box br-legal" style="white-space:pre-wrap;">{html.escape(legal_text)}</div>'
        '<div class="sec-title">بيانات المتوفى (رحمه الله)</div>'
        '<table class="grid-tbl br-info-tbl">'
        "<tr>" + _cell("الاسم الرباعي", d["deceased_name"]) + _cell("الجنسية", d["deceased_nat"]) + "</tr>"
        "<tr>" + _cell("نوع الهوية", d["deceased_id_type"]) + _cell("رقم الهوية", d["deceased_id"]) + "</tr>"
        "<tr>" + _cell("الصفة في الحادث", d["deceased_role"]) + _cell("رقم الحادث وتاريخه", f"{d['incident_no']} — {d['incident_date']}") + "</tr>"
        "</table>"
        '<div class="sec-title">بيانات المستلم المعتمد للجثمان</div>'
        '<table class="grid-tbl br-info-tbl">'
        "<tr>" + _cell("الاسم الرباعي", d["receiver_name"]) + _cell("الجنسية", d["receiver_nat"]) + "</tr>"
        "<tr>" + _cell("نوع الهوية", d["receiver_id_type"]) + _cell("رقم الهوية", d["receiver_id"]) + "</tr>"
        "<tr>" + _cell("صلة القرابة / الصفة", _relation_text(d)) + _cell("رقم الجوال", d["receiver_phone"]) + "</tr>"
        "</table>"
    )
    out_html = sff._build_a4_shell(
        doc_title=DOC_TITLE,
        doc_subtitle="قسم مرور محافظة العارضة - وحدة الحوادث",
        hijri_date=letter_date,
        ref_no=ref_no,
        unit_name="قسم مرور محافظة العارضة",
        meta_line=f"المرفقات: {attachments or 'لا يوجد'}",
        body_html=body,
        sig_blocks=[],
        seal_info=seal_info,
    )
    out_html = out_html.replace(
        '<div style="white-space:nowrap!important;text-align:center!important;">وحدة السير</div>',
        '<div style="white-space:nowrap!important;text-align:center!important;">وحدة الحوادث</div>',
        1,
    )
    out_html = out_html.replace(
        '<div style="white-space:nowrap!important;">المرفقات:',
        '<div class="br-attach-line" style="white-space:normal!important;line-height:1.45!important;">المرفقات:',
        1,
    )
    out_html = out_html.replace(
        '<div id="print-area" class="',
        '<div id="print-area" class="juthman-handover-a4 ',
        1,
    )
    out_html = out_html.replace(
        '<div id="print-area"',
        '<div id="juthman-handover-a4"><div id="print-area"',
        1,
    )
    if "</body>" in out_html:
        out_html = out_html.replace("</body>", "</div></body>", 1)
    sheet = "#juthman-handover-a4,#print-area.juthman-handover-a4"
    inner = "#juthman-handover-a4 #print-area,#print-area.juthman-handover-a4"
    tune = (
        '<style id="br-a4-fit">'
        f"{sheet}{{box-sizing:border-box!important;display:flex!important;flex-direction:column!important;"
        "justify-content:space-between!important;width:100%!important;margin:0 auto!important;"
        "min-height:1086px!important;}"
        f"{inner}{{box-sizing:border-box!important;display:flex!important;flex-direction:column!important;"
        "justify-content:space-between!important;width:100%!important;"
        "min-height:1086px!important;"
        "page-break-after:avoid!important;break-after:avoid!important;}"
        "@media print{"
        f"{sheet},{inner}{{min-height:calc(297mm - 14mm - 3mm)!important;}}"
        "}"
        "#juthman-handover-a4 .a4-top-zone,#print-area.juthman-handover-a4 .a4-top-zone{margin-bottom:8px!important;}"
        "#juthman-handover-a4 .br-attach-line,#print-area.juthman-handover-a4 .br-attach-line{"
        "white-space:normal!important;overflow-wrap:anywhere!important;word-break:break-word!important;"
        "line-height:1.45!important;max-width:100%!important;}"
        "#juthman-handover-a4 .a4-body-zone,#print-area.juthman-handover-a4 .a4-body-zone{"
        "flex:1 1 auto!important;display:flex!important;flex-direction:column!important;"
        "justify-content:flex-start!important;gap:0!important;padding:4px 0 0 0!important;}"
        "#juthman-handover-a4 .br-addr,#print-area.juthman-handover-a4 .br-addr{"
        "font-size:15px!important;font-weight:900!important;color:#064E3B!important;"
        "margin:10px 0 6px 0!important;line-height:1.7!important;}"
        "#juthman-handover-a4 .br-dept,#print-area.juthman-handover-a4 .br-dept{"
        "font-size:13.5px!important;font-weight:800!important;color:#064E3B!important;margin:0 0 12px 0!important;}"
        "#juthman-handover-a4 .br-legal,#juthman-handover-a4 .note-box.br-legal,"
        "#print-area.juthman-handover-a4 .br-legal,#print-area.juthman-handover-a4 .note-box.br-legal{"
        "padding:10px 12px!important;font-size:14.5px!important;line-height:1.95!important;margin:0 0 14px 0!important;}"
        "#juthman-handover-a4 .sec-title,#print-area.juthman-handover-a4 .sec-title{"
        "font-size:13.5px!important;padding:5px 10px!important;margin:12px 0 7px 0!important;}"
        "#juthman-handover-a4 .br-info-tbl,#print-area.juthman-handover-a4 .br-info-tbl{margin:0 0 10px 0!important;}"
        "#juthman-handover-a4 .br-info-tbl td,#print-area.juthman-handover-a4 .br-info-tbl td{"
        "padding:8px 10px!important;font-size:13.2px!important;line-height:1.55!important;}"
        "#juthman-handover-a4 .a4-footer-zone,#print-area.juthman-handover-a4 .a4-footer-zone{"
        "margin-top:auto!important;padding-top:16px!important;}"
        "#juthman-handover-a4 .br-official-foot td,#print-area.juthman-handover-a4 .br-official-foot td{"
        "border:none!important;background:transparent!important;}"
        "#juthman-handover-a4 .br-endorse-cell,#print-area.juthman-handover-a4 .br-endorse-cell{font-size:11.5px!important;}"
        "#juthman-handover-a4 .br-mgr-cell,#print-area.juthman-handover-a4 .br-mgr-cell{text-align:center!important;}"
        "#juthman-handover-a4 .seal-bar,#print-area.juthman-handover-a4 .seal-bar{"
        "margin-top:8px!important;padding:5px 8px!important;font-size:10.5px!important;}"
        "</style>"
    )
    if "</head>" in out_html:
        out_html = out_html.replace("</head>", tune + "</head>", 1)
    else:
        out_html = tune + out_html

    receiver_meta = None
    preparer_meta = None
    if include_receiver:
        receiver_meta = _sig_meta(sig_blocks, 0)
        preparer_meta = _sig_meta(sig_blocks, 1)
    else:
        preparer_meta = _sig_meta(sig_blocks, 0)
    footer_html = _official_footer_html(
        d,
        preparer_meta=preparer_meta,
        receiver_meta=receiver_meta,
        include_receiver=include_receiver,
    )
    out_html = re.sub(
        r'(<div class="a4-footer-zone">)\s*<table class="sig-tbl">.*?</table>',
        lambda match: match.group(1) + footer_html,
        out_html,
        count=1,
        flags=re.S,
    )
    return out_html


def _sig_meta(sig_blocks: list, index: int) -> dict:
    if sig_blocks and len(sig_blocks) > index and len(sig_blocks[index]) > 3 and isinstance(sig_blocks[index][3], dict):
        return sig_blocks[index][3]
    return {}


def _stamp_parts(meta: dict) -> tuple[str, str]:
    raw = str(meta.get("data_uri") or "")
    if raw.startswith("data:image/"):
        return raw, ("بصمة رقمية" if meta.get("mode") == "fp" else "توقيع حي")
    return "", "توقيع ورقي"


def _archive_record(doc_pack: dict, a4_html: str, sig_blocks: list, seal_info: dict | None, fields_payload: dict) -> tuple[bool, str, str]:
    import sair_field_forms as sff
    import khafar_cloud_vault as kcv

    doc_no = str(doc_pack.get("ref_no") or "").strip()
    form_title = DOC_TITLE
    officer_full = str(doc_pack.get("officer_full") or "").strip()
    include_receiver = bool(fields_payload.get("include_receiver_sig"))
    receiver_idx = 0 if include_receiver else None
    officer_idx = 1 if include_receiver else 0
    manager_idx = 2 if include_receiver else 1

    citizen_uri, citizen_mode = ("", "")
    if receiver_idx is not None:
        citizen_uri, citizen_mode = _stamp_parts(_sig_meta(sig_blocks, receiver_idx))
    officer_uri, officer_mode = _stamp_parts(_sig_meta(sig_blocks, officer_idx))
    manager_uri, manager_mode = _stamp_parts(_sig_meta(sig_blocks, manager_idx))

    verify_hash = str((seal_info or {}).get("code") or "")
    if not verify_hash:
        verify_hash = "KH-BR-" + hashlib.sha256(f"{doc_no}|{form_title}".encode("utf-8")).hexdigest().upper()[:8]

    now_str = sff._ksa_now().strftime(sff._CREATED_AT_FMT)
    unified_rec = {
        "doc_no": doc_no,
        "form_id": FORM_ID,
        "form_title": form_title,
        "category": "إحالة طبية",
        "party_name": str(doc_pack.get("party_name") or ""),
        "party_id": str(doc_pack.get("party_id") or ""),
        "plate_no": "",
        "gps_coords": "",
        "created_at": now_str,
        "fields": fields_payload,
        "fields_json": json.dumps(fields_payload, ensure_ascii=False),
        "legal_text": str(doc_pack.get("wa_text") or ""),
        "officer_full": officer_full,
        "duty_full": str(doc_pack.get("manager_name") or ""),
        "dept_name": "قسم مرور محافظة العارضة - وحدة الحوادث",
        "verify_hash": verify_hash,
        "archived_html": a4_html,
        "receiver_name": str(fields_payload.get("receiver_name") or ""),
        "receiver_role": str(fields_payload.get("receiver_relation") or ""),
    }
    try:
        if sff.save_unified_archive_record(unified_rec):
            return True, doc_no, "saved:unified"
    except Exception:
        pass

    con = kcv.db_connect() if hasattr(kcv, "db_connect") else sqlite3.connect(str(kcv.get_unified_db_path()))
    saved_id = 0
    try:
        table_cols = [r[1] for r in con.execute("PRAGMA table_info(records)").fetchall()]
        if not table_cols:
            raise RuntimeError("جدول الأرشيف records غير موجود")
        uses_uri = getattr(sff, "_STAMP_USES_DATA_URI", False)
        citizen_stamp = sff._format_stamp_for_records(citizen_uri, uses_uri)
        officer_stamp = sff._format_stamp_for_records(officer_uri, uses_uri)
        manager_stamp = sff._format_stamp_for_records(manager_uri, uses_uri)
        row_values = {
            "doc_no": doc_no,
            "form_id": FORM_ID,
            "form_title": form_title,
            "category": "إحالة طبية",
            "party_name": str(doc_pack.get("party_name") or ""),
            "party_id": str(doc_pack.get("party_id") or ""),
            "plate_no": "",
            "gps_coords": "",
            "created_at": now_str,
            "fields_json": json.dumps(fields_payload, ensure_ascii=False),
            "legal_text": str(doc_pack.get("wa_text") or ""),
            "citizen_stamp_b64": citizen_stamp,
            "citizen_auth_mode": citizen_mode,
            "officer_stamp_b64": officer_stamp,
            "officer_auth_mode": officer_mode,
            "duty_stamp_b64": manager_stamp,
            "duty_auth_mode": manager_mode,
            "officer_full": officer_full,
            "duty_full": str(doc_pack.get("manager_name") or ""),
            "dept_name": "قسم مرور محافظة العارضة - وحدة الحوادث",
            "verify_hash": verify_hash,
            "receiver_name": str(fields_payload.get("receiver_name") or ""),
            "receiver_role": str(fields_payload.get("receiver_relation") or ""),
            "archived_html": a4_html,
            "signatures_json": json.dumps(
                {
                    "receiver": {"name": fields_payload.get("receiver_name"), "mode": citizen_mode, "stamp": citizen_stamp},
                    "officer": {"name": officer_full, "mode": officer_mode, "stamp": officer_stamp},
                    "manager": {"name": doc_pack.get("manager_name"), "mode": manager_mode, "stamp": manager_stamp},
                },
                ensure_ascii=False,
            ),
        }
        existing_id = sff.find_archive_record_id_for_update(
            con, form_id=FORM_ID, fields=fields_payload, verify_hash=verify_hash
        )
        existing = (existing_id,) if existing_id else None
        if existing:
            rid = int(existing[0])
            sets, vals = [], []
            for key, val in row_values.items():
                if key in table_cols and key != "doc_no":
                    sets.append(f"{key}=?")
                    vals.append(val)
            if sets:
                vals.append(rid)
                con.execute(f"UPDATE records SET {', '.join(sets)} WHERE id=?", vals)
            saved_id = rid
        else:
            insert_cols = [c for c in row_values if c in table_cols]
            con.execute(
                f"INSERT INTO records ({','.join(insert_cols)}) VALUES ({','.join('?' for _ in insert_cols)})",
                [row_values[c] for c in insert_cols],
            )
            saved_id = int(con.execute("SELECT last_insert_rowid()").fetchone()[0])
        con.commit()
        try:
            kcv.spill_record_heavy(con, int(saved_id))
            con.commit()
        except Exception:
            pass
    finally:
        con.close()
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
    try:
        import khafar_stats as _ks
        _ks.log_document_certified({
            "doc_no": doc_no,
            "form_id": FORM_ID,
            "form_title": form_title,
            "category": "إحالة طبية",
            "officer_full": officer_full,
            "dept_name": "قسم مرور محافظة العارضة - وحدة الحوادث",
            "verify_hash": verify_hash,
        })
    except Exception:
        pass
    return True, doc_no, f"saved:{saved_id}"


def _gaps(d: dict[str, str]) -> list[str]:
    gaps: list[str] = []
    if choice_is_unset(d["hospital"]):
        gaps.append("المستشفى الموجّه إليه الخطاب")
    if d["hospital"] == BODY_HOSPITAL_OTHER and not d["hospital_other"]:
        gaps.append("اسم المستشفى")
    if not d["incident_no"]:
        gaps.append("رقم بلاغ / ملف الحادث")
    if not d["incident_date"]:
        gaps.append("تاريخ وقوع الحادث")
    if not d["incident_place"]:
        gaps.append("موقع وقوع الحادث")
    if not d["deceased_name"]:
        gaps.append("اسم المتوفى الرباعي")
    if not d["deceased_nat"]:
        gaps.append("جنسية المتوفى")
    if choice_is_unset(d["deceased_id_type"]):
        gaps.append("نوع إثبات هوية المتوفى")
    if not d["deceased_id"]:
        gaps.append("رقم هوية / وثيقة المتوفى")
    if choice_is_unset(d["deceased_role"]):
        gaps.append("صفة المتوفى في الحادث")
    if choice_is_unset(d["release_basis"]):
        gaps.append("مسوغ التسليم النظامي")
    if d["release_basis"] == BODY_RELEASE_BASIS_PROSECUTION:
        if not d["pros_no"]:
            gaps.append("رقم خطاب / توجيه النيابة العامة")
        if not d["pros_date"]:
            gaps.append("تاريخ توجيه النيابة العامة")
    if choice_is_unset(d["release_purpose"]):
        gaps.append("الغرض من التسليم")
    if not d["receiver_name"]:
        gaps.append("اسم المستلم الرباعي")
    if not d["receiver_phone"]:
        gaps.append("رقم جوال المستلم")
    if choice_is_unset(d["receiver_id_type"]):
        gaps.append("نوع هوية المستلم")
    if not d["receiver_id"]:
        gaps.append("رقم هوية المستلم")
    if choice_is_unset(d["receiver_relation"]):
        gaps.append("صفة المستلم وصلة القرابة")
    if d["receiver_relation"] == BODY_RECEIVER_AGENT:
        if not d["agency_no"]:
            gaps.append("رقم الوكالة الشرعية")
        if not d["agency_date"]:
            gaps.append("تاريخ الوكالة الشرعية")
    if d["receiver_relation"] == BODY_RECEIVER_DELEGATE:
        if not d["mandate_no"]:
            gaps.append("رقم التفويض الرسمي")
        if not d["mandate_issuer"]:
            gaps.append("جهة صدور التفويض")
    if not d["off_name"]:
        gaps.append("اسم معد الإجراء")
    if not d.get("mgr_name"):
        gaps.append("اسم مدير القسم")
    return gaps


def render_body_release_ui(def_off_name: str = "", def_off_rank: str = "", def_hijri: str = "") -> None:
    import sair_field_forms as sff

    recall = st.session_state.pop("_kbr_recall", None)
    if isinstance(recall, dict):
        apply_recall_fields(recall)

    if not def_hijri:
        def_hijri = sff._today_hijri_str()
    if not def_off_name:
        def_off_name = str(st.session_state.get("_sff_remembered_off_name") or st.session_state.get("officer_full_override") or "").strip()
    if not def_off_rank:
        def_off_rank = str(st.session_state.get("_sff_remembered_off_rank") or "").strip()
    if f"{PFX}off_name" not in st.session_state:
        st.session_state[f"{PFX}off_name"] = def_off_name
    if f"{PFX}letter_date" not in st.session_state:
        st.session_state[f"{PFX}letter_date"] = def_hijri
    if f"{PFX}incident_date" not in st.session_state:
        st.session_state[f"{PFX}incident_date"] = def_hijri
    if f"{PFX}attachments" not in st.session_state:
        st.session_state[f"{PFX}attachments"] = "لا يوجد"
    if f"{PFX}include_receiver_sig" not in st.session_state:
        st.session_state[f"{PFX}include_receiver_sig"] = False
    if f"{PFX}mgr_title" not in st.session_state:
        st.session_state[f"{PFX}mgr_title"] = DEFAULT_MGR_TITLE
    if f"{PFX}mgr_rank" not in st.session_state:
        st.session_state[f"{PFX}mgr_rank"] = DEFAULT_MGR_RANK
    if f"{PFX}mgr_name" not in st.session_state:
        st.session_state[f"{PFX}mgr_name"] = DEFAULT_MGR_NAME

    is_locked = bool(st.session_state.get("_sff_locked_br_acc", False))
    st.markdown(
        '<div class="khafar-form-header-card" style="background:#F8FAFC;border:1.5px solid #CBD5E1;border-right:5px solid #047857;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#334155;">'
        '<div class="khafar-form-header-title" style="font-size:17px;font-weight:800;color:#064E3B;">خطاب تسليم جثمان</div>'
        '<div class="khafar-form-header-sub" style="font-size:13px;color:#334155;font-weight:600;margin-top:3px;">قسم مرور محافظة العارضة - وحدة الحوادث · '
        "خطاب رسمي إلى مدير المستشفى لتسليم الجثمان لمستلمه المعتمد</div></div>",
        unsafe_allow_html=True,
    )

    st.markdown("#### أولاً: توجيه الخطاب وملف الحادث")
    hospital = sff._exclusive_select(st, "المستشفى الموجّه إليه الخطاب", BODY_HOSPITALS, f"{PFX}hospital", disabled=is_locked)
    hospital_other = ""
    if hospital == BODY_HOSPITAL_OTHER:
        hospital_other = st.text_input("اسم المستشفى", key=f"{PFX}hospital_other", disabled=is_locked)
    c1, c2, c3 = st.columns(3)
    incident_no = c1.text_input("رقم بلاغ / ملف الحادث", key=f"{PFX}incident_no", disabled=is_locked)
    incident_date = sff._hijri_date_input(c2, "تاريخ وقوع الحادث", def_hijri, f"{PFX}incident_date", disabled=is_locked)
    incident_time = c3.text_input("وقت الحادث", key=f"{PFX}incident_time", disabled=is_locked)
    incident_place = st.text_input("موقع وقوع الحادث", key=f"{PFX}incident_place", disabled=is_locked)
    d1, d2 = st.columns(2)
    letter_date = sff._hijri_date_input(d1, "تاريخ الخطاب", def_hijri, f"{PFX}letter_date", disabled=is_locked)
    attachments = d2.text_input("المرفقات", key=f"{PFX}attachments", disabled=is_locked)

    st.markdown("#### ثانياً: بيانات المتوفى (رحمه الله)")
    n1, n2 = st.columns(2)
    deceased_name = n1.text_input("اسم المتوفى الرباعي", key=f"{PFX}deceased_name", disabled=is_locked)
    deceased_nat = n2.text_input("الجنسية", key=f"{PFX}deceased_nat", disabled=is_locked)
    n3, n4, n5 = st.columns(3)
    deceased_id_type = sff._exclusive_select(n3, "نوع إثبات هوية المتوفى", BODY_DECEASED_ID_TYPES, f"{PFX}deceased_id_type", disabled=is_locked)
    deceased_id = n4.text_input("رقم هوية / وثيقة المتوفى", key=f"{PFX}deceased_id", disabled=is_locked)
    deceased_role = sff._exclusive_select(n5, "صفة المتوفى في الحادث", BODY_DECEASED_ROLES, f"{PFX}deceased_role", disabled=is_locked)
    death_notice = st.text_input("رقم وتاريخ إشعار الوفاة الطبي (اختياري)", key=f"{PFX}death_notice", disabled=is_locked)

    st.markdown("#### ثالثاً: المسوغ النظامي والغرض من التسليم")
    release_basis = sff._exclusive_select(st, "مسوغ التسليم النظامي", BODY_RELEASE_BASIS, f"{PFX}release_basis", disabled=is_locked)
    pros_no = ""
    pros_date = ""
    if release_basis == BODY_RELEASE_BASIS_PROSECUTION:
        p1, p2 = st.columns(2)
        pros_no = p1.text_input("رقم خطاب / توجيه النيابة العامة", key=f"{PFX}pros_no", disabled=is_locked)
        pros_date = p2.text_input("تاريخه", key=f"{PFX}pros_date", disabled=is_locked)
    release_purpose = sff._exclusive_select(st, "الغرض من التسليم", BODY_RELEASE_PURPOSES, f"{PFX}release_purpose", disabled=is_locked)

    st.markdown("#### رابعاً: بيانات مستلم الجثمان")
    r1, r2, r3 = st.columns(3)
    receiver_name = r1.text_input("اسم المستلم الرباعي", key=f"{PFX}receiver_name", disabled=is_locked)
    receiver_nat = r2.text_input("جنسية المستلم", key=f"{PFX}receiver_nat", disabled=is_locked)
    receiver_phone = r3.text_input("رقم الجوال", key=f"{PFX}receiver_phone", disabled=is_locked)
    r4, r5 = st.columns(2)
    receiver_id_type = sff._exclusive_select(r4, "نوع هوية المستلم", BODY_RECEIVER_ID_TYPES, f"{PFX}receiver_id_type", disabled=is_locked)
    receiver_id = r5.text_input("رقم هوية المستلم", key=f"{PFX}receiver_id", disabled=is_locked)
    receiver_relation = sff._exclusive_select(st, "صفة المستلم وصلة القرابة", BODY_RECEIVER_RELATIONS, f"{PFX}receiver_relation", disabled=is_locked)
    agency_no = agency_date = mandate_no = mandate_issuer = ""
    if receiver_relation == BODY_RECEIVER_AGENT:
        a1, a2 = st.columns(2)
        agency_no = a1.text_input("رقم الوكالة الشرعية", key=f"{PFX}agency_no", disabled=is_locked)
        agency_date = a2.text_input("تاريخها", key=f"{PFX}agency_date", disabled=is_locked)
    elif receiver_relation == BODY_RECEIVER_DELEGATE:
        m1, m2 = st.columns(2)
        mandate_no = m1.text_input("رقم التفويض الرسمي", key=f"{PFX}mandate_no", disabled=is_locked)
        mandate_issuer = m2.text_input("جهة صدوره", key=f"{PFX}mandate_issuer", disabled=is_locked)

    st.markdown("#### خامساً: معد الإجراء")
    o1, o2 = st.columns(2)
    off_rank = sff._rank_selectbox(o1, "رتبة معد الإجراء", def_off_rank, f"{PFX}off_rank", disabled=is_locked)
    off_name = o2.text_input("اسم معد الإجراء", key=f"{PFX}off_name", disabled=is_locked)
    sff._remember_officer(str(off_name or ""), str(off_rank or ""))

    st.markdown("#### سادساً: اعتماد مدير قسم مرور العارضة")
    st.caption("البيانات مثبتة افتراضياً، ويمكن تعديلها عند التكليف.")
    m1, m2, m3 = st.columns(3)
    mgr_title = m1.text_input("المسمى", key=f"{PFX}mgr_title", disabled=is_locked)
    mgr_rank = m2.text_input("الرتبة", key=f"{PFX}mgr_rank", disabled=is_locked)
    mgr_name = m3.text_input("الاسم", key=f"{PFX}mgr_name", disabled=is_locked)
    include_receiver_sig = st.checkbox(
        "تضمين خانة استلام وتوقيع مستلم أصل الخطاب",
        key=f"{PFX}include_receiver_sig",
        disabled=is_locked,
    )

    data = {
        "hospital": str(hospital or "").strip(),
        "hospital_other": str(hospital_other or "").strip(),
        "incident_no": str(incident_no or "").strip(),
        "incident_date": str(incident_date or "").strip(),
        "incident_time": str(incident_time or "").strip(),
        "incident_place": str(incident_place or "").strip(),
        "letter_date": str(letter_date or "").strip() or def_hijri,
        "attachments": str(attachments or "").strip() or "لا يوجد",
        "deceased_name": str(deceased_name or "").strip(),
        "deceased_nat": str(deceased_nat or "").strip(),
        "deceased_id_type": str(deceased_id_type or "").strip(),
        "deceased_id": str(deceased_id or "").strip(),
        "deceased_role": str(deceased_role or "").strip(),
        "death_notice": str(death_notice or "").strip(),
        "release_basis": str(release_basis or "").strip(),
        "pros_no": str(pros_no or "").strip(),
        "pros_date": str(pros_date or "").strip(),
        "release_purpose": str(release_purpose or "").strip(),
        "receiver_name": str(receiver_name or "").strip(),
        "receiver_nat": str(receiver_nat or "").strip(),
        "receiver_phone": str(receiver_phone or "").strip(),
        "receiver_id_type": str(receiver_id_type or "").strip(),
        "receiver_id": str(receiver_id or "").strip(),
        "receiver_relation": str(receiver_relation or "").strip(),
        "agency_no": str(agency_no or "").strip(),
        "agency_date": str(agency_date or "").strip(),
        "mandate_no": str(mandate_no or "").strip(),
        "mandate_issuer": str(mandate_issuer or "").strip(),
        "off_rank": str(off_rank or "").strip(),
        "off_name": str(off_name or "").strip(),
        "mgr_title": str(mgr_title or "").strip() or DEFAULT_MGR_TITLE,
        "mgr_rank": str(mgr_rank or "").strip() or DEFAULT_MGR_RANK,
        "mgr_name": str(mgr_name or "").strip() or DEFAULT_MGR_NAME,
    }
    legal_text = build_body_release_text(data)
    st.markdown("##### نص الخطاب")
    st.info(legal_text)

    ref_no = _stable_ref(sff)
    signatories = []
    if include_receiver_sig:
        signatories.append({
            "role_title": "إقرار وتوقيع مستلم أصل الخطاب",
            "person_line": data["receiver_name"] or "مستلم أصل الخطاب",
            "extra_line": f"هوية: {data['receiver_id'] or '—'}  ·  جوال: {data['receiver_phone'] or '—'}",
            "save_tag": "body_receiver",
        })
    signatories.append({
        "role_title": "تأشيرة معد الإجراء",
        "person_line": f"{data['off_rank']} {data['off_name']}".strip(),
        "extra_line": "تأشيرة إدارية مختصرة على أصل الخطاب",
        "save_tag": "body_release_officer",
    })
    pad_blocks, seal_info = sff.render_accidents_style_signatures_section("br_acc", ref_no, signatories)
    sig_blocks = list(pad_blocks) + [_manager_sig_block(data)]

    gaps = _gaps(data)
    if gaps:
        st.warning("الحفظ والطباعة يتوقفان حتى استكمال الحقول الإلزامية وتحديد الخيارات بدقة: " + "، ".join(gaps))
        return

    a4_html = build_body_release_a4(
        ref_no=ref_no,
        letter_date=data["letter_date"],
        attachments=data["attachments"],
        d=data,
        legal_text=legal_text,
        sig_blocks=sig_blocks,
        seal_info=seal_info,
        include_receiver=bool(include_receiver_sig),
    )
    manager_block = sig_blocks[-1]
    fields_payload = {
        **data,
        "include_receiver_sig": bool(include_receiver_sig),
        "المستشفى": _hospital_name(data),
        "رقم بلاغ / ملف الحادث": data["incident_no"],
        "اسم المتوفى": data["deceased_name"],
        "اسم المستلم": data["receiver_name"],
        "نص الخطاب": legal_text,
        "الرقم المرجعي": ref_no,
        "ref_no": ref_no,
    }
    doc_pack = {
        "ref_no": ref_no,
        "party_name": data["deceased_name"],
        "party_id": data["deceased_id"],
        "officer_full": f"{data['off_rank']} {data['off_name']}".strip(),
        "manager_name": data["mgr_name"],
        "wa_text": legal_text,
        "form_type": "br_acc",
        "title": DOC_TITLE,
        "values": fields_payload,
    }
    st.session_state["_sff_last_ready_doc"] = dict(doc_pack)
    st.session_state["_sff_last_ready_html"] = a4_html
    from khafar_pdf_slot import consume_pdf_prepare_save, render_queued_pdf
    render_queued_pdf(a4_html, file_name=f"{ref_no}.pdf", key_prefix="kbr_acc", prepare_now=bool(is_locked))

    fp_key = "_kbr_saved_fp"
    cur_fp = hashlib.sha256(a4_html.encode("utf-8")).hexdigest()[:24]
    pdf_save = consume_pdf_prepare_save("kbr_acc")
    pending_lock_save = bool(is_locked and st.session_state.get(fp_key) != cur_fp)

    b1, b2 = st.columns(2)
    with b1:
        force_save = st.button("حفظ / تحديث في الأرشيف الرسمي", type="primary", width="stretch", key="_kbr_force_save")
        if force_save or pdf_save or pending_lock_save:
            st.session_state.pop(fp_key, None)
            try:
                ok, saved_no, _note = _archive_record(doc_pack, a4_html, sig_blocks, seal_info, fields_payload)
                if ok:
                    st.session_state[fp_key] = cur_fp
                    st.success(f"تم الحفظ في الأرشيف الرسمي برقم ({saved_no}).")
                else:
                    st.error("تعذر الحفظ في الأرشيف.")
            except Exception as exc:
                st.error(f"تعذر الحفظ في الأرشيف: {exc}")
    with b2:
        if st.button("بدء خطاب / رقم جديد", width="stretch", key="_kbr_new"):
            st.session_state["_kbr_stable_ref"] = f"BR-{sff._ksa_now().strftime('%m%d-%H%M%S')}"
            st.session_state["_sff_locked_br_acc"] = False
            st.session_state.pop(fp_key, None)
            for key in _FIELD_KEYS:
                st.session_state.pop(f"{PFX}{key}", None)
            for state_key in list(st.session_state.keys()):
                sk = str(state_key)
                if sk.startswith("_kbr_") or (
                    sk.startswith("_sff_uri_")
                    and not any(tok in sk.lower() for tok in ("officer", "duty", "manager"))
                ):
                    st.session_state.pop(state_key, None)
            for ident in ("_kh_archive_edit_id", "_kh_close_record_id", "_kh_close_record_uid"):
                st.session_state.pop(ident, None)
            st.rerun()

