# -*- coding: utf-8 -*-
"""تصنيف سجلات الأرشيف حسب وحدة الحوادث / وحدة السير دون الاعتماد على واجهة Streamlit."""
from __future__ import annotations

import json
from typing import Any

ARCH_SECTION_ALL = "all"
ARCH_SECTION_DECL = "acc_decl"
ARCH_SECTION_MIN = "acc_min"
ARCH_SECTION_MED = "acc_med"
ARCH_SECTION_SAIR = "sair"

ARCH_SECTION_KEYS = (
    ARCH_SECTION_DECL,
    ARCH_SECTION_MIN,
    ARCH_SECTION_MED,
    ARCH_SECTION_SAIR,
)

ARCH_SECTION_LABELS = {
    ARCH_SECTION_ALL: "الكل",
    ARCH_SECTION_DECL: "حوادث — الإقرارات والتعهدات",
    ARCH_SECTION_MIN: "حوادث — المحاضر النظامية",
    ARCH_SECTION_MED: "حوادث — الطبية والجنائية",
    ARCH_SECTION_SAIR: "وحدة السير",
}

ARCH_SECTION_HINTS = {
    ARCH_SECTION_ALL: "إجمالي الأرشيف",
    ARCH_SECTION_DECL: "النماذج الأساسية لوحدة الحوادث بما فيها الإقرارات والتعهدات والتكميل",
    ARCH_SECTION_MIN: "محاضر التفتيش والضبط والوقائع الميدانية في وحدة الحوادث",
    ARCH_SECTION_MED: "نماذج المصابين والجثامين وتحليل السموم وخطاب تسليم الجثمان",
    ARCH_SECTION_SAIR: "كافة نماذج ومحاضر وحدة السير",
}

_SAIR_FORM_ID = "sair_case_report"
_MED_IDS = {
    "med_injury",
    "med_morgue",
    "med_toxicology",
    "letter_body_release",
}
_MIN_IDS = {
    "min_inspection",
    "min_seizure",
    "min_wrong_viol",
    "min_incident",
    "min_patrol_breakdown",
    "abu_arish_impound",
    "invest_s1j1",
    "min_scene_inspect",
}


def _norm(value: Any) -> str:
    return str(value or "").strip()


def _record_fields(rec: dict | None) -> dict:
    rec = rec or {}
    fields = rec.get("fields")
    if isinstance(fields, dict): return fields
    raw = rec.get("fields_json")
    if isinstance(raw, str) and raw.strip().startswith("{"):
        try:
            o = json.loads(raw)
            if isinstance(o, dict): return o
        except Exception: pass
    return {}


def _first_id(*values: Any) -> str:
    for value in values:
        text = _norm(value)
        if text:
            return text
    return ""


def classify_archive_section(rec: dict | None) -> str:
    """اربط السجل بقسم أرشيف واحد. لا يُترك أي سجل خارج الأقسام الأربعة."""
    rec = rec or {}
    fields = _record_fields(rec)
    fid = _first_id(
        rec.get("form_id"),
        rec.get("template"),
        rec.get("form_type"),
        fields.get("form_id"),
        fields.get("template"),
        fields.get("form_type"),
        fields.get("photo_tool"),
    )
    unit = _first_id(
        rec.get("unit"),
        rec.get("portal"),
        rec.get("section"),
        fields.get("unit"),
        fields.get("portal"),
        fields.get("القسم"),
    )
    cat = _first_id(rec.get("category"), fields.get("category"))
    title = _first_id(
        rec.get("form_title"),
        rec.get("title"),
        rec.get("official_title"),
        rec.get("doc_type"),
        fields.get("نوع الوثيقة"),
    )
    blob = " ".join(part for part in (fid, unit, cat, title) if part)

    doc_no = _first_id(rec.get("doc_no"), fields.get("ref_no"))
    if (
        fid in {"sair_case_report","orig_sair","wrong_v","seizure","checkpoint","fleeing","refusal","hazard","takmeel_v","daily52","pb_sair","rd_sair","decl_review_visit_sair"}
        or fid.startswith("sair_")
        or doc_no.startswith(("SAIR-", "TK-S-"))
        or fid.startswith("SAIR-")
        or cat == "السير"
        or "وحدة السير" in blob
        or "قسم السير" in blob
        or "ساهر" in title
        or "رصد آلي" in title
    ):
        return ARCH_SECTION_SAIR

    if fid in _MED_IDS or fid.startswith("med_") or cat == "إحالة طبية":
        return ARCH_SECTION_MED
    if any(tok in title for tok in ("جثمان", "سموم", "مصاب", "إحالة طبية", "ثلاجة الموتى")):
        return ARCH_SECTION_MED

    if fid in _MIN_IDS or fid.startswith("min_") or cat == "محضر":
        return ARCH_SECTION_MIN
    if title.startswith("محضر") and "سير" not in blob:
        return ARCH_SECTION_MIN

    return ARCH_SECTION_DECL


def empty_archive_section_counts() -> dict[str, int]:
    out = {ARCH_SECTION_ALL: 0}
    for key in ARCH_SECTION_KEYS:
        out[key] = 0
    return out


def tally_archive_sections(records: list[dict] | None) -> dict[str, int]:
    """عدّ السجلات حسب القسم. المجموع الرباعي يطابق زر الكل."""
    counts = empty_archive_section_counts()
    for rec in records or []:
        key = classify_archive_section(rec)
        if key not in ARCH_SECTION_KEYS:
            key = ARCH_SECTION_DECL
        counts[key] += 1
        counts[ARCH_SECTION_ALL] += 1
    return counts


def record_matches_archive_section(rec: dict | None, section: str | None) -> bool:
    wanted = _norm(section) or ARCH_SECTION_ALL
    if wanted in ("", ARCH_SECTION_ALL, "الكل"):
        return True
    return classify_archive_section(rec) == wanted
