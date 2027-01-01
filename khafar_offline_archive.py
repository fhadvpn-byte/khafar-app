# -*- coding: utf-8 -*-
"""إعادة بناء محاضر الميدان الجبلي إلى القوالب الرسمية المعتمدة على السيرفر."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

KSA_TZ = timezone(timedelta(hours=3))

MOUNTAIN_PHRASES = (
    "وضع الميدان الجبلي بدون اتصال",
    "على أن تُزامن لاحقاً",
    "حُرر هذا المستند الميداني",
    "وثيقة ميدانية رسمية",
    "أصل ميداني",
)

OFFLINE_FORM_IDS = {
    "decl_settlement_vehicles",
    "decl_settlement_wall_home",
    "decl_settlement_wall_shop",
    "decl_review_visit_acc",
    "decl_review_visit_sair",
    "invest_s1j1",
    "min_scene_inspect",
    "min_patrol_breakdown",
    "sair_seizure",
    "sair_violation",
    "sair_fleeing",
    "sair_wrong_v",
    "sair_checkpoint",
    "sair_refusal",
    "sair_hazard",
    "sair_patrol_breakdown",
    "sair_review_decl",
    "offline_maydan",
}

_INVEST_FORM_DEF = {
    "title": "استمارة تحقيق س١/ج١",
    "official_title": "استمارة تحقيق س١/ج١",
    "category": "محضر",
    "fields": [
        {"key": "incident_no", "label": "رقم الحادث / البلاغ", "type": "text", "a4_keep_pair": True},
        {"key": "incident_loc", "label": "موقع الحادث", "type": "text", "a4_keep_pair": True},
        {"key": "accident_kind", "label": "نوع الحادث", "type": "text", "a4_keep_pair": True},
        {"key": "accident_result", "label": "نتيجة الحادث", "type": "text", "a4_keep_pair": True},
        {"key": "p1_name", "label": "اسم الطرف الأول", "type": "text", "a4_keep_pair": True,
         "a4_compose": {"keys": ["p1_id"], "fmt": "{value} — هوية: {p1_id}"}},
        {"key": "p1_id", "label": "هوية الطرف الأول", "type": "text", "a4_hidden": True},
        {"key": "p1_q", "label": "س١: إفادة الطرف الأول", "type": "textarea"},
        {"key": "p1_a", "label": "ج١: تدوين الإجابة النظامية للطرف الأول", "type": "textarea"},
        {"key": "p2_name", "label": "اسم الطرف الثاني", "type": "text", "a4_keep_pair": True},
        {"key": "p2_q", "label": "س١: إفادة الطرف الثاني", "type": "textarea"},
        {"key": "p2_a", "label": "ج١: تدوين الإجابة النظامية للطرف الثاني", "type": "textarea"},
        {"key": "plate_no", "label": "لوحات المركبات", "type": "text", "a4_keep_pair": True},
    ],
}

_SCENE_FORM_DEF = {
    "title": "محضر معاينة حادث ميداني",
    "official_title": "محضر معاينة حادث ميداني",
    "category": "محضر",
    "fields": [
        {"key": "incident_no", "label": "رقم الحادث", "type": "text", "a4_keep_pair": True},
        {"key": "incident_loc", "label": "موقع المعاينة", "type": "text", "a4_keep_pair": True},
        {"key": "weather_road", "label": "حالة الطريق والطقس وقت المعاينة", "type": "text", "a4_keep_pair": True},
        {"key": "plate_no", "label": "المركبات واللوحات المشمولة بالمعاينة", "type": "text", "a4_keep_pair": True},
        {"key": "accident_result", "label": "نتيجة الحادث", "type": "text", "a4_keep_pair": True},
        {"key": "facts_detail", "label": "ما شوهد عياناً في موقع الحادث", "type": "textarea"},
        {"key": "taken_measure", "label": "الإجراء الميداني المتخذ", "type": "textarea"},
    ],
}


def _host_app():
    for name in ("app", "__main__"):
        mod = sys.modules.get(name)
        if mod is not None and hasattr(mod, "build_official_a4_html"):
            return mod
    import app as mod  # noqa: WPS433
    return mod


def _fields_of(rec: dict) -> dict:
    fields = rec.get("fields")
    if isinstance(fields, dict):
        return dict(fields)
    raw = rec.get("fields_json")
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def _text(value: Any, default: str = "") -> str:
    if isinstance(value, (list, tuple)):
        try:
            from khafar_choice_rules import format_official_choices
            joined = format_official_choices(value)
            return joined or default
        except Exception:
            items = [str(x).strip() for x in value if str(x).strip()]
            if not items:
                return default
            if len(items) == 1:
                return items[0]
            return " ، بالإضافة إلى ".join(items)
    if value is None:
        return default
    if isinstance(value, bool):
        text = str(value).strip()
    elif isinstance(value, (int, float)):
        text = str(value).strip()
    else:
        text = str(value).strip()
    return text if text else default


def _first_kept(*values: Any, default: Any = "") -> Any:
    """أبقِ الصفر والقيم المدخلة، وتجاوز الفراغ فقط."""
    for value in values:
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if value == "":
            continue
        return value
    return default


def _stamp_payload(value: Any) -> Any:
    if isinstance(value, dict):
        return value.get("stamp") or value.get("data_uri") or value.get("b64") or value.get("payload") or ""
    return value


def _strip_b64(value: Any) -> str:
    text = str(_stamp_payload(value) or "").strip()
    if text.startswith("data:") and "," in text:
        return text.split(",", 1)[1]
    return text


def _data_uri(value: Any, mime: str = "image/png") -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("data:image/"):
        return text
    raw = _strip_b64(text)
    if not raw:
        return ""
    return f"data:{mime};base64,{raw}"


def contains_mountain_phrase(text: Any) -> bool:
    blob = str(text or "")
    return any(phrase in blob for phrase in MOUNTAIN_PHRASES)


def strip_mountain_phrases(text: Any) -> str:
    blob = str(text or "")
    if not blob:
        return ""
    blob = re.sub(
        r"حُرر هذا المستند الميداني.*?الأرشيف الرسمي لقسم مرور محافظة العارضة\.?",
        "",
        blob,
        flags=re.S,
    )
    for phrase in MOUNTAIN_PHRASES:
        blob = blob.replace(phrase, "")
    return re.sub(r"\s{2,}", " ", blob).strip()


def is_offline_archive_record(rec: dict | None) -> bool:
    rec = rec or {}
    fields = _fields_of(rec)
    doc_no = str(rec.get("doc_no") or "")
    form_id = str(rec.get("form_id") or fields.get("offline_form_id") or "")
    legal = str(rec.get("legal_text") or "")
    html = str(rec.get("archived_html") or "")
    if doc_no.startswith("KH-OFF"):
        return True
    if form_id in OFFLINE_FORM_IDS and (
        doc_no.startswith("KH-OFF")
        or str(fields.get("offline_source") or "") == "mountain_field_mode"
        or str(fields.get("offline_form_id") or "").strip()
    ):
        return True
    if str(fields.get("offline_source") or "") == "mountain_field_mode":
        upgraded = str(fields.get("offline_official_upgraded") or "") == "1"
        if upgraded and not contains_mountain_phrase(legal) and not contains_mountain_phrase(html) and "KH-OFF" not in doc_no:
            return False
        return True
    if contains_mountain_phrase(legal) or contains_mountain_phrase(html):
        return True
    return False


def _parse_created(rec: dict) -> datetime:
    raw = str(rec.get("created_at") or "").strip()
    for fmt in ("%Y/%m/%d - %H:%M", "%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(raw[:19], fmt).replace(tzinfo=KSA_TZ)
        except Exception:
            continue
    doc_no = str(rec.get("doc_no") or "")
    match = re.search(r"KH-OFF-(\d{8})-(\d{6})", doc_no)
    if match:
        try:
            return datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M%S").replace(tzinfo=KSA_TZ)
        except Exception:
            pass
    digits = re.sub(r"\D+", "", doc_no)
    for size, fmt in ((14, "%Y%m%d%H%M%S"), (12, "%y%m%d%H%M%S")):
        if len(digits) >= size:
            try:
                return datetime.strptime(digits[:size], fmt).replace(tzinfo=KSA_TZ)
            except Exception:
                continue
    return datetime.now(KSA_TZ)


def _hijri_of(when: datetime) -> str:
    try:
        import sair_field_forms as sff
        return sff._umm_al_qura_from_date(when.date())
    except Exception:
        return ""


def pure_numeric_doc_no(value: Any, when: datetime | None = None) -> str:
    """رقم مرجعي رسمي بأرقام فقط، بلا بادئات إنجليزية."""
    text = str(value or "").strip()
    digits = re.sub(r"\D+", "", text)
    if len(digits) >= 10:
        return digits
    stamp_when = when or datetime.now(KSA_TZ)
    return digits or stamp_when.strftime("%y%m%d%H%M%S")


def official_doc_no(rec: dict, mapped_form_id: str) -> str:
    current = str(rec.get("doc_no") or "").strip()
    when = _parse_created(rec)
    if current and not re.search(r"[A-Za-z]", current):
        return pure_numeric_doc_no(current, when)
    match = re.search(r"KH-OFF-(\d{8})-(\d{6})", current)
    if match:
        return match.group(1)[2:] + match.group(2)
    converted = pure_numeric_doc_no(current, when)
    if converted:
        return converted
    return when.strftime("%y%m%d%H%M%S")


def map_offline_form_id(form_id: str) -> str:
    fid = str(form_id or "").strip()
    mapping = {
        "decl_settlement_vehicles": "decl_settlement",
        "decl_settlement_wall_home": "decl_settlement",
        "decl_settlement_wall_shop": "decl_settlement",
        "decl_review_visit_acc": "decl_review_visit",
        "decl_review_visit_sair": "sair_review_decl",
        "invest_s1j1": "invest_s1j1",
        "min_scene_inspect": "min_scene_inspect",
        "min_patrol_breakdown": "min_patrol_breakdown",
        "sair_seizure": "sair_seizure",
        "sair_violation": "sair_wrong_v",
        "sair_wrong_v": "sair_wrong_v",
        "sair_fleeing": "sair_fleeing",
        "sair_checkpoint": "sair_checkpoint",
        "sair_refusal": "sair_refusal",
        "sair_hazard": "sair_hazard",
        "sair_patrol_breakdown": "sair_patrol_breakdown",
        "sair_review_decl": "sair_review_decl",
    }
    return mapping.get(fid, fid)


def _photos_of(rec: dict, fields: dict) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()

    def _add(raw: Any, name: str) -> None:
        b64 = _strip_b64(raw)
        if not b64 or b64 in seen or len(b64) < 40:
            return
        seen.add(b64)
        items.append({"name": name, "mime": "image/jpeg", "b64": b64, "kind": "image"})

    photos = rec.get("photos")
    if isinstance(photos, list):
        for idx, photo in enumerate(photos, start=1):
            if isinstance(photo, dict):
                _add(photo.get("b64") or photo.get("data") or "", str(photo.get("name") or f"مرفق-{idx}.jpg"))
            else:
                _add(photo, f"مرفق-{idx}.jpg")
    raw_att = rec.get("attachment_b64") or fields.get("attachment_b64") or fields.get("attachments")
    if isinstance(raw_att, str) and raw_att.strip().startswith("["):
        try:
            parsed = json.loads(raw_att)
            if isinstance(parsed, list):
                for idx, att in enumerate(parsed, start=1):
                    if isinstance(att, dict):
                        _add(att.get("b64"), str(att.get("name") or f"مرفق-{idx}.jpg"))
        except Exception:
            pass
    elif raw_att:
        _add(raw_att, "مرفق-1.jpg")
    field_photos = fields.get("field_photos")
    if isinstance(field_photos, list):
        for idx, photo in enumerate(field_photos, start=1):
            if isinstance(photo, dict):
                _add(photo.get("b64"), str(photo.get("name") or f"مرفق-{idx}.jpg"))
            else:
                _add(photo, f"مرفق-{idx}.jpg")
    return items[:6]


def _sig_meta(stamp: Any, auth_mode: str) -> dict | None:
    uri = _data_uri(stamp)
    if not uri:
        return None
    mode = "fp" if "بصمة" in str(auth_mode or "") else "sig"
    badge = "بصمة رقمية معتمدة" if mode == "fp" else "توقيع حي معتمد"
    return {"mode": mode, "data_uri": uri, "badge": badge}


def _officer_line(fields: dict, rec: dict) -> tuple[str, str, str]:
    rank = _text(
        fields.get("off_rank")
        or fields.get("officer_rank")
        or fields.get("sair_officer_rank")
        or rec.get("officer_rank")
    )
    name = _text(
        fields.get("off_name")
        or fields.get("officer_name")
        or fields.get("sair_officer_name")
        or rec.get("officer_name")
    )
    full = _text(rec.get("officer_full"))
    if (not rank or not name) and "/" in full:
        left, right = [part.strip() for part in full.split("/", 1)]
        rank = rank or left
        name = name or right
    rank = rank or "رقيب"
    name = name or full or "رجل المرور"
    full = f"{rank} / {name}".strip(" /")
    return rank, name, full or "رجل المرور"


def _seal(rec: dict) -> dict:
    code = str(rec.get("verify_hash") or "").strip()
    if not code:
        code = hashlib.sha256(
            f"{rec.get('doc_no')}|{rec.get('created_at')}|{rec.get('form_id')}".encode("utf-8")
        ).hexdigest()[:16].upper()
        rec["verify_hash"] = code
    return {"code": code, "ts": str(rec.get("created_at") or "")}


def _ensure_logo(html: str, logo_b64: str) -> str:
    html = str(html or "")
    logo = str(logo_b64 or "").strip()
    if not html or not logo:
        return html
    if "a4-logo-img" in html or f"data:image/png;base64,{logo[:24]}" in html:
        return html
    uri = logo if logo.startswith("data:image/") else f"data:image/png;base64,{logo}"
    img = (
        f'<img class="a4-logo-img" src="{uri}" alt="شعار المرور" '
        'style="width:62px;height:62px;object-fit:contain;display:block;margin:0 auto 4px auto;" />'
    )
    if "a4-logo-fallback" in html:
        html = re.sub(
            r'<div class="a4-logo-fallback"[^>]*>.*?</div>',
            img,
            html,
            count=1,
            flags=re.S,
        )
    return html


def _inject_photos(html: str, photos: list[dict]) -> str:
    html = str(html or "")
    if not html or not photos or "kh-fp-img" in html:
        return html
    try:
        import sair_field_forms as sff
        block = sff.build_sair_field_photos_section_html(
            [{"b64": item["b64"]} for item in photos],
            show=True,
        )
    except Exception:
        block = ""
    if not block:
        return html
    marker = '<div class="a4-footer-zone">'
    if marker in html:
        return html.replace(marker, block + marker, 1)
    if "</body>" in html:
        return html.replace("</body>", block + "</body>", 1)
    return html + block


def _preserve_official_fields(mapped_form_id: str, fields: dict) -> dict:
    """أبقِ الصفر وغياب القائد والعمر الطبي كما أُدخلت قبل بناء المحضر الرسمي."""
    out = dict(fields or {})
    for key, value in list(out.items()):
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            out[key] = str(value)
    try:
        from khafar_choice_rules import apply_conditional_form_values

        out = apply_conditional_form_values(mapped_form_id, out, _form_def_for(mapped_form_id))
    except Exception:
        pass
    if str(mapped_form_id or "").startswith("med_"):
        age = ""
        for key in (f"{mapped_form_id}_person_age", "med_person_age", "person_age", "inj1_age", "age"):
            raw = out.get(key)
            if raw not in (None, "") and str(raw).strip() != "":
                age = str(raw).strip()
                break
        if age:
            if out.get(f"{mapped_form_id}_person_age") in (None, ""):
                out[f"{mapped_form_id}_person_age"] = age
            if out.get("person_age") in (None, ""):
                out["person_age"] = age
            if out.get("med_person_age") in (None, ""):
                out["med_person_age"] = age
            if mapped_form_id == "med_injury" and out.get("inj1_age") in (None, ""):
                out["inj1_age"] = age
    return out


def _normalize_settlement_fields(src_form_id: str, fields: dict) -> dict:
    out = dict(fields)
    if src_form_id == "decl_settlement_wall_home":
        out["waiver_subject"] = "تنازل عن تلفيات سور منزل"
        out["party_count"] = out.get("party_count") or "طرفان (2)"
        out["p1_role"] = out.get("p1_role") or "مالك سور منزل متضرر"
        out["p2_role"] = out.get("p2_role") or "متنازل له"
        out["p2_vehicle"] = out.get("p2_vehicle") or out.get("plate_no") or ""
        out["p1_capacity"] = out.get("p1_capacity") or out.get("wall_capacity") or "أصالة عن نفسه"
        out["p2_capacity"] = out.get("p2_capacity") or "أصالة عن نفسه"
        out["wall_damage_detail"] = out.get("wall_damage_detail") or _text(out.get("wall_damage"))
    elif src_form_id == "decl_settlement_wall_shop":
        out["waiver_subject"] = "تنازل عن تلفيات سور تجاري"
        out["party_count"] = out.get("party_count") or "طرفان (2)"
        out["p1_role"] = out.get("p1_role") or "ممثل سور منشأة تجارية متضرر"
        out["p2_role"] = out.get("p2_role") or "متنازل له"
        out["p2_vehicle"] = out.get("p2_vehicle") or out.get("plate_no") or ""
        out["p1_capacity"] = out.get("p1_capacity") or out.get("wall_capacity") or "أصالة عن نفسه"
        out["p2_capacity"] = out.get("p2_capacity") or "أصالة عن نفسه"
        out["wall_damage_detail"] = out.get("wall_damage_detail") or _text(out.get("wall_damage"))
    else:
        out["waiver_subject"] = out.get("waiver_subject") or "تنازل بين مركبات الأطراف"
        out["party_count"] = out.get("party_count") or "طرفان (2)"
        out["p1_role"] = out.get("p1_role") or "صلح وتنازل متبادل"
        out["p2_role"] = out.get("p2_role") or "صلح وتنازل متبادل"
        out["p1_capacity"] = out.get("p1_capacity") or "أصالة عن نفسه"
        out["p2_capacity"] = out.get("p2_capacity") or "أصالة عن نفسه"
        if "ثلاثة" in str(out.get("party_count") or ""):
            out["p3_role"] = out.get("p3_role") or "صلح وتنازل متبادل"
            out["p3_capacity"] = out.get("p3_capacity") or "أصالة عن نفسه"
    result = _text(out.get("accident_result"), "تلفيات مادية فقط")
    out["accident_result"] = result
    if not _text(out.get("injury_statement")):
        if "تلفيات مادية فقط" in result:
            out["injury_statement"] = "الحادث تلفيات مادية فقط ولا توجد أي إصابات بشرية أو وفيات أو تلفيات في الممتلكات العامة"
        else:
            detail = _text(out.get("injury_detail") or out.get("hospital_name"))
            out["injury_statement"] = detail or result
    out["p1_phone"] = out.get("p1_phone") or ""
    out["p2_phone"] = out.get("p2_phone") or ""
    return out


def _invest_legal(fields: dict) -> str:
    second = ""
    if _text(fields.get("p2_name") or fields.get("p2_q") or fields.get("p2_a")):
        second = (
            f" ثم دُوّنت إفادة الطرف الثاني ({_text(fields.get('p2_name'), 'الطرف الثاني')}) "
            f"جواباً عن السؤال الأول: ({_text(fields.get('p2_q'))})، "
            f"وكانت إجابته النظامية: ({_text(fields.get('p2_a'))})."
        )
    plates = _text(fields.get("plate_no"))
    plate_clause = f" واللوحات ({plates})" if plates else ""
    return (
        f"إنه في موقع الحادث ({_text(fields.get('incident_loc'))}) والبلاغ رقم ({_text(fields.get('incident_no'))}) "
        f"من نوع ({_text(fields.get('accident_kind'))}) ونتيجته ({_text(fields.get('accident_result'))}){plate_clause}، "
        f"جرى سؤال الطرف الأول ({_text(fields.get('p1_name'))}) هوية رقم ({_text(fields.get('p1_id'))}) "
        f"بالسؤال الأول: ({_text(fields.get('p1_q'))})، فكانت إجابته النظامية: ({_text(fields.get('p1_a'))})."
        f"{second} وعليه حُررت هذه الاستمارة الرسمية لإثبات الأقوال في موقع الحادث ورفعها لاستكمال التحقيق نظاماً."
    )


def _scene_legal(fields: dict) -> str:
    return (
        f"إنه في موقع المعاينة ({_text(fields.get('incident_loc'))}) للحادث رقم ({_text(fields.get('incident_no'))})، "
        f"وحالة الطريق والطقس ({_text(fields.get('weather_road'))})، "
        f"والمركبات المشمولة ({_text(fields.get('plate_no'))})، ونتيجة الحادث ({_text(fields.get('accident_result'))})، "
        f"ثبت لنا بالمعاينة المباشرة الآتي: ({_text(fields.get('facts_detail'))}). "
        f"وجرى اتخاذ الإجراء الميداني التالي: ({_text(fields.get('taken_measure'))}). "
        "وعليه حُرر هذا المحضر الرسمي إثباتاً لما شوهد عياناً في موقع الحادث ورفعه لاستكمال اللازم نظاماً."
    )


def _accident_legal(mapped_form_id: str, fields: dict, rec: dict) -> str:
    host = _host_app()
    if mapped_form_id == "decl_settlement" and hasattr(host, "_settlement_legal"):
        return host.normalize_official_legal_text(host._settlement_legal(fields))
    if mapped_form_id == "invest_s1j1":
        return _invest_legal(fields)
    if mapped_form_id == "min_scene_inspect":
        return _scene_legal(fields)
    form_def = None
    traffic = getattr(host, "TRAFFIC_FORMS", {}) or {}
    form_def = traffic.get(mapped_form_id)
    legal_fn = (form_def or {}).get("legal_fn")
    if callable(legal_fn):
        try:
            return host.normalize_official_legal_text(legal_fn(fields))
        except Exception:
            pass
    return strip_mountain_phrases(rec.get("legal_text"))


def _form_def_for(mapped_form_id: str):
    host = _host_app()
    traffic = getattr(host, "TRAFFIC_FORMS", {}) or {}
    if mapped_form_id in traffic:
        return traffic.get(mapped_form_id)
    if mapped_form_id == "invest_s1j1":
        return dict(_INVEST_FORM_DEF)
    if mapped_form_id == "min_scene_inspect":
        return dict(_SCENE_FORM_DEF)
    return None


def _build_accident_html(rec: dict, mapped_form_id: str, logo_b64: str) -> str:
    host = _host_app()
    form_def = _form_def_for(mapped_form_id)
    html = host.build_official_a4_html(rec, form_def, logo_b64, interactive_sig=False)
    signatures = {}
    try:
        signatures = host.collect_signatures_map(rec, include_session=False)
    except Exception:
        signatures = {}
    citizen = _strip_b64(rec.get("citizen_stamp_b64"))
    officer = _strip_b64(rec.get("officer_stamp_b64"))
    if citizen:
        signatures.setdefault("citizen", citizen)
        signatures.setdefault("p1", citizen)
        signatures.setdefault("party_1", citizen)
    if officer:
        signatures.setdefault("officer", officer)
    party_stamps = rec.get("party_stamps") if isinstance(rec.get("party_stamps"), dict) else {}
    raw_json = rec.get("signatures_json")
    if isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                party_stamps = {**parsed, **party_stamps}
        except Exception:
            pass
    for key, value in party_stamps.items():
        b64 = _strip_b64(value)
        if b64:
            signatures[str(key)] = b64
    try:
        html = host.embed_signatures_in_html(html, signatures)
    except Exception:
        pass
    return html


def _build_review_html(rec: dict, fields: dict, unit_kind: str, logo_b64: str) -> tuple[str, str]:
    import khafar_review_decl as krd
    from khafar_choice_rules import review_case_mode

    cfg = krd._cfg(unit_kind)
    role = _text(fields.get("role"))
    represented = _text(fields.get("represented_nature"))
    mode = review_case_mode(role, represented)
    hijri = _text(fields.get("review_date") or fields.get("التاريخ الهجري")) or _hijri_of(_parse_created(rec))
    data = {
        "full_name": _text(_first_kept(fields.get("full_name"), fields.get("party_name"), rec.get("party_name"))),
        "nationality": _text(fields.get("nationality"), "سعودي"),
        "id_type": _text(fields.get("id_type"), "هوية وطنية"),
        "id_no": _text(_first_kept(fields.get("id_no"), fields.get("party_id"), rec.get("party_id"))),
        "phone": _text(_first_kept(fields.get("phone"), fields.get("party_phone"))),
        "role": role,
        "represented_nature": represented,
        "case_mode": mode,
        "section_two_title": krd._section_two_title(mode),
        "location_label": krd._location_label(cfg, mode),
        "veh_type": _text(fields.get("veh_type")),
        "veh_model": _text(fields.get("veh_model")),
        "veh_color": _text(fields.get("veh_color")),
        "plate_status": _text(fields.get("plate_status") or fields.get("vehicle_plate_status")),
        "plate_no": _text(_first_kept(fields.get("plate_no"), rec.get("plate_no"))),
        "asset_desc": _text(fields.get("asset_desc")),
        "incident_no": _text(fields.get("incident_no")),
        "incident_date": _text(fields.get("incident_date")),
        "location": _text(fields.get("location") or fields.get("incident_loc")),
        "review_day": _text(fields.get("review_day")),
        "review_date": hijri,
        "attend_time": _text(fields.get("attend_time")),
        "reasons_text": _text(fields.get("reasons_text") or fields.get("review_reasons")),
        "notes": _text(fields.get("notes")),
        "off_rank": _officer_line(fields, rec)[0],
        "off_name": _officer_line(fields, rec)[1],
    }
    legal = krd.build_review_decl_text(cfg, data)
    rank, name, _full = _officer_line(fields, rec)
    sig_blocks = [
        (
            "توقيع المُقِر بالمراجعة",
            data["full_name"] or "المُقِر بالمراجعة",
            f"هوية: {data['id_no'] or '—'}  ·  جوال: {data['phone'] or '—'}",
            _sig_meta(rec.get("citizen_stamp_b64"), rec.get("citizen_auth_mode") or ""),
        ),
        (
            "توقيع رجل المرور (مُحرِّر الإقرار / المُبلِّغ)",
            f"{rank} / {name}".strip(" /"),
            cfg["unit_full"],
            _sig_meta(rec.get("officer_stamp_b64"), rec.get("officer_auth_mode") or ""),
        ),
    ]
    html = krd.build_review_decl_a4(
        cfg=cfg,
        ref_no=str(rec.get("doc_no") or ""),
        hijri_dt=hijri,
        d=data,
        legal_text=legal,
        sig_blocks=sig_blocks,
        seal_info=_seal(rec),
    )
    return _ensure_logo(html, logo_b64), legal


def _build_patrol_html(rec: dict, fields: dict, logo_b64: str) -> tuple[str, str]:
    import khafar_patrol_breakdown as kpb

    unit_kind = "sair" if str(rec.get("form_id") or "").startswith("sair_") else "accidents"
    cfg = kpb._cfg(unit_kind)
    rank, name, _full = _officer_line(fields, rec)
    hijri = _text(fields.get("hijri_dt")) or _hijri_of(_parse_created(rec))
    when = _parse_created(rec)
    data = {
        "patrol_no": _text(fields.get("patrol_no"), cfg["default_patrol"]),
        "veh_model": _text(fields.get("veh_model"), "دورية رسمية"),
        "plate_no": _text(_first_kept(fields.get("plate_no"), rec.get("plate_no")), "—"),
        "odometer": _text(fields.get("odometer")),
        "hijri_dt": hijri,
        "tm": _text(fields.get("tm"), when.strftime("%H:%M")),
        "location": _text(fields.get("location") or fields.get("incident_loc"), "محافظة العارضة"),
        "fault_desc": _text(fields.get("fault_desc") or fields.get("fault_type") or fields.get("fault_other")),
        "veh_status": _text(fields.get("veh_status")),
        "alt_status": _text(fields.get("alt_status"), "بانتظار تأمين دورية بديلة من وحدة التموين"),
    }
    narrative = _text(fields.get("narrative")) or kpb._build_auto_narrative(data)
    sig_blocks = [
        (
            "قائد الدورية / محرر المحضر",
            f"{rank} / {name}".strip(" /"),
            cfg["unit_sub"],
            _sig_meta(rec.get("officer_stamp_b64"), rec.get("officer_auth_mode") or ""),
        )
    ]
    html = kpb.build_patrol_breakdown_a4(
        cfg=cfg,
        ref_no=str(rec.get("doc_no") or ""),
        hijri_dt=hijri,
        d=data,
        off_rank=rank,
        off_name=name,
        off_contact=_text(fields.get("off_contact")),
        narrative=narrative,
        sig_blocks=sig_blocks,
        seal_info=_seal(rec),
    )
    return _ensure_logo(html, logo_b64), narrative


def _build_seizure_html(rec: dict, fields: dict, logo_b64: str) -> tuple[str, str]:
    import sair_field_forms as sff
    from khafar_choice_rules import absent_driver_fill, driver_is_absent, plates_are_absent

    rank, name, _full = _officer_line(fields, rec)
    hijri = _hijri_of(_parse_created(rec))
    when = _parse_created(rec)
    driver_status = _text(fields.get("driver_status"))
    absent = driver_is_absent(fields if isinstance(fields, dict) else {"driver_status": driver_status})
    fill = absent_driver_fill(fields if isinstance(fields, dict) else driver_status) if absent else ""
    if absent and not driver_status:
        driver_status = fill
    plate_status = _text(fields.get("plate_status") or fields.get("vehicle_plate_status"))
    plate_no = _text(_first_kept(fields.get("plate_no"), rec.get("plate_no")))
    if plates_are_absent(plate_status):
        plate_no = "بدون لوحات"
    reasons = _text(_first_kept(fields.get("reasons"), fields.get("seize_reason")))
    payload = {
        "unit_name": "قسم مرور محافظة العارضة",
        "hijri_date": hijri,
        "ref_no": str(rec.get("doc_no") or ""),
        "cat": _text(fields.get("cat"), "مركبة خصوصي"),
        "time": _text(fields.get("time"), when.strftime("%H:%M")),
        "location": _text(fields.get("location") or fields.get("incident_loc")),
        "veh_desc": _text(fields.get("veh_desc") or fields.get("vehicle_desc") or fields.get("cat")),
        "plate_status": plate_status,
        "plate_no": plate_no,
        "chassis": _text(fields.get("chassis")),
        "driver_status": driver_status,
        "driver_name": fill or _text(_first_kept(fields.get("driver_name"), fields.get("party_name"), rec.get("party_name"))),
        "driver_id": fill or _text(_first_kept(fields.get("driver_id"), fields.get("party_id"), rec.get("party_id"))),
        "license_status": fill or _text(fields.get("license_status"), "—"),
        "nationality": fill or _text(fields.get("nationality")),
        "phone": fill or _text(_first_kept(fields.get("phone"), fields.get("party_phone"))),
        "reasons": reasons,
        "details": _text(fields.get("details") or fields.get("facts_detail") or reasons),
        "condition": _text(fields.get("condition"), "بحالتها الراهنة وقت الضبط ولا توجد مقتنيات ثمينة"),
        "tow_info": _text(fields.get("tow_info"), "سطحة الحجز المعتمدة"),
        "yard": _text(fields.get("yard") or fields.get("impound_loc"), "ساحة الحجز المعتمدة"),
        "off_rank": rank,
        "off_name": name,
        "off_id": _text(fields.get("off_id")),
        "partner_name": "",
    }
    sig_blocks = [
        (
            "رجل المرور راصد الحالة / القابض",
            f"{rank} / {name}".strip(" /"),
            "",
            _sig_meta(rec.get("officer_stamp_b64"), rec.get("officer_auth_mode") or ""),
        )
    ]
    html = sff.build_seizure_a4_html(payload, sig_blocks=sig_blocks, seal_info=_seal(rec))
    legal = reasons or "مخالفة أنظمة وتعليمات المرور الموجبة للحجز"
    return _ensure_logo(html, logo_b64), legal


def _build_generic_sair_html(rec: dict, fields: dict, mapped_form_id: str, logo_b64: str) -> tuple[str, str]:
    import sair_field_forms as sff

    rank, name, full = _officer_line(fields, rec)
    hijri = _hijri_of(_parse_created(rec))
    when = _parse_created(rec)
    loc = _text(fields.get("incident_loc") or fields.get("location"))
    plate_status = _text(fields.get("vehicle_plate_status") or fields.get("plate_status"))
    plate_no = _text(_first_kept(fields.get("plate_no"), rec.get("plate_no")))
    if mapped_form_id == "sair_fleeing":
        title = "محضر هروب مركبة وعدم الانصياع لأمر الدورية"
        subtitle = "إثبات واقعة ميدانية وتعميم"
        narrative_title = "تفاصيل واقعة عدم الانصياع والهروب"
        narrative = _text(fields.get("facts_detail"))
        action_title = "الإجراءات النظامية المتخذة"
        action = "إثبات حالة عدم الانصياع وتعميم أوصاف المركبة على غرفة العمليات لاستكمال اللازم نظاماً."
        rows = [
            ("موقع الدورية / النقطة", loc, "اتجاه الهروب", _text(fields.get("escape_dir"))),
            ("أوصاف المركبة / الدراجة", _text(fields.get("vehicle_desc")), "رقم اللوحة المرصود", plate_no or plate_status),
            ("بلاغ غرفة العمليات", _text(fields.get("ops_note")), "راصد الحالة", full),
        ]
        legal = narrative or action
    elif mapped_form_id == "sair_checkpoint":
        title = "تقرير نقطة تفتيش / حملة ضبط مروري"
        subtitle = "توثيق مهمة ميدانية لوحدة السير"
        narrative_title = "تفاصيل ونتائج الحملة"
        narrative = _text(fields.get("facts_detail"))
        action_title = "الإجراء النظامي"
        action = "رفع نتائج النقطة أو الحملة لمستلم الخفر المناوب لاستكمال اللازم نظاماً."
        rows = [
            ("نوع المهمة", _text(fields.get("camp_title")), "الموقع / الطريق", loc),
            ("وقت البداية والنهاية", _text(fields.get("period")), "عدد الدوريات", _text(fields.get("patrols"))),
            ("مركبات تم فحصها", _text(fields.get("checked")), "مخالفات مضبوطة", _text(fields.get("viols"))),
        ]
        legal = narrative or action
    elif mapped_form_id == "sair_refusal":
        title = "محضر امتناع / عرقلة ضبط مروري"
        subtitle = "إثبات امتناع أو عرقلة إجراء نظامي"
        narrative_title = "تفاصيل الواقعة"
        narrative = _text(fields.get("facts_detail"))
        action_title = "الإجراء المتخذ"
        action = _text(fields.get("taken_measure"), "إحالة الحالة لجهة الاختصاص بمحضر رسمي.")
        rows = [
            ("الموقع", loc, "نوع الامتناع", _text(fields.get("ref_case"))),
            ("حالة إثبات الهوية", _text(fields.get("driver_known")), "السائق / الهوية", _text(fields.get("party_name"))),
            ("المركبة واللوحة", _text(fields.get("plate_no") or plate_no), "راصد الحالة", full),
        ]
        legal = narrative or action
    elif mapped_form_id == "sair_hazard":
        title = "محضر عائق / خطر على الطريق"
        subtitle = "رصد خطر ميداني وتأمين الموقع"
        narrative_title = "وصف العائق والإجراء التأميني"
        narrative = _text(fields.get("facts_detail"))
        action_title = "الجهة المختصة المبلّغة"
        action = _text(fields.get("entity"), "إبلاغ الجهة المختصة وتأمين الموقع.")
        rows = [
            ("الطريق / الموقع", loc, "نوع الخطر", _text(fields.get("hz_type"))),
            ("التأثير على السير", _text(fields.get("impact")), "راصد الحالة", full),
        ]
        legal = narrative or action
    elif mapped_form_id in {"sair_wrong_v", "sair_violation"}:
        title = "محضر مخالفة بالخطأ"
        subtitle = "إلغاء أو تعديل مخالفة مسجلة بالخطأ"
        narrative_title = "تفاصيل الإفادة"
        narrative = _text(fields.get("facts_detail"))
        action_title = "الإجراء النظامي المطلوب"
        action = _text(fields.get("req_action"), "عرض المحضر على الهيئة المرورية لاستكمال اللازم نظاماً.")
        rows = [
            ("رقم المخالفة", _text(fields.get("viol_no")), "موقع الرصد", loc),
            ("أداة الرصد", _text(fields.get("tool")), "سبب الخطأ", _text(fields.get("err_type"))),
            ("رقم اللوحة", plate_no, "راصد الحالة", full),
        ]
        legal = narrative or action
    else:
        title = "محضر ضبط مخالفة مرورية"
        subtitle = "ضبط ميداني  وحدة السير"
        narrative_title = "وصف واقعة الضبط والمخالفات المرصودة"
        narrative = _text(fields.get("facts_detail") or fields.get("violations"))
        action_title = "الإجراء النظامي المتخذ"
        action = "إثبات المخالفة المرورية في الموقع واستكمال الإجراءات النظامية وفق نظام المرور ولائحته التنفيذية."
        driver_status = _text(fields.get("driver_status"))
        absent = False
        fill = ""
        try:
            from khafar_choice_rules import absent_driver_fill, driver_is_absent

            absent = driver_is_absent(fields)
            fill = absent_driver_fill(fields) if absent else ""
        except Exception:
            absent = False
            fill = ""
        if absent and not driver_status:
            driver_status = fill
        party = fill or _text(_first_kept(fields.get("party_name"), rec.get("party_name")))
        party_id = fill or _text(_first_kept(fields.get("party_id"), rec.get("party_id")))
        rows = [
            ("موقع الضبط", loc, "حالة القائد", driver_status),
            ("اسم المخالف / الهوية", f"{party} — {party_id}", "حالة اللوحات", plate_status),
            ("رقم اللوحة", plate_no, "راصد الحالة", full),
            ("المخالفات المرصودة", _text(fields.get("violations")), "وقت الضبط", when.strftime("%H:%M")),
        ]
        legal = narrative or _text(fields.get("violations"))
    sigs = [
        (
            "رجل المرور محرر المحضر / راصد الحالة",
            f"{rank} / {name}".strip(" /"),
            "",
            _sig_meta(rec.get("officer_stamp_b64"), rec.get("officer_auth_mode") or ""),
        )
    ]
    html = sff.build_generic_sair_report_a4_html(
        doc_title=title,
        doc_subtitle=subtitle,
        unit_name="قسم مرور محافظة العارضة",
        hijri_date=hijri,
        ref_no=str(rec.get("doc_no") or ""),
        meta_line=f"وقت الواقعة: {when.strftime('%H:%M')}",
        info_rows=rows,
        narrative_title=narrative_title,
        narrative_body=narrative,
        action_title=action_title,
        action_body=action,
        sigs=sigs,
        seal_info=_seal(rec),
    )
    return _ensure_logo(html, logo_b64), legal


def prepare_official_offline_record(rec: dict, logo_b64: str = "") -> dict:
    """حوّل سجل الميدان الجبلي إلى محضر رسمي كامل جاهز للأرشيف والطباعة."""
    out = dict(rec or {})
    fields = _fields_of(out)
    src_form_id = str(fields.get("offline_form_id") or out.get("form_id") or "").strip()
    mapped = map_offline_form_id(src_form_id)
    photos = _photos_of(out, fields)
    rank, name, officer_full = _officer_line(fields, out)
    fields["off_rank"] = rank
    fields["off_name"] = name
    fields["officer_rank"] = rank
    fields["officer_name"] = name
    fields["sair_officer_rank"] = rank
    fields["sair_officer_name"] = name
    fields["offline_form_id"] = src_form_id if src_form_id in OFFLINE_FORM_IDS else fields.get("offline_form_id") or src_form_id
    fields["offline_source"] = fields.get("offline_source") or "mountain_field_mode"
    current_doc = str(out.get("doc_no") or "")
    if current_doc.startswith("KH-OFF") or re.search(r"[A-Za-z]", current_doc):
        fields["offline_doc_no"] = current_doc
    if mapped == "decl_settlement":
        fields = _normalize_settlement_fields(src_form_id, fields)
    fields = _preserve_official_fields(mapped, fields)
    if photos:
        fields["field_photos"] = [{"b64": item["b64"], "name": item["name"]} for item in photos]
        fields["show_field_photos"] = True
        out["attachment_b64"] = json.dumps(photos, ensure_ascii=False)
        out["attachments"] = photos
        out["show_attachments_in_print"] = True

    out["form_id"] = mapped
    out["doc_no"] = official_doc_no(out, mapped)
    if not str(out.get("verify_hash") or "").strip():
        out["verify_hash"] = hashlib.sha256(
            f"{out.get('doc_no')}|{out.get('created_at')}|{mapped}".encode("utf-8")
        ).hexdigest()[:16]
    out.setdefault("gps_coords", "")
    out.setdefault("created_at", datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M"))
    out.setdefault("party_id", "-")
    out.setdefault("plate_no", "-")
    out.setdefault("party_name", "غير محدد")
    out["officer_full"] = officer_full
    incoming_stamps = rec.get("party_stamps") if isinstance(rec.get("party_stamps"), dict) else {}
    raw_json_early = rec.get("signatures_json")
    if isinstance(raw_json_early, str) and raw_json_early.strip():
        try:
            parsed_early = json.loads(raw_json_early)
            if isinstance(parsed_early, dict):
                incoming_stamps = {**parsed_early, **incoming_stamps}
        except Exception:
            pass
    if incoming_stamps:
        out["party_stamps"] = incoming_stamps
        if incoming_stamps.get("p1") and not out.get("citizen_stamp_b64"):
            out["citizen_stamp_b64"] = _strip_b64(incoming_stamps.get("p1"))
        _oi = incoming_stamps.get("officer") or incoming_stamps.get("sair_officer")
        if _oi and not out.get("officer_stamp_b64"):
            out["officer_stamp_b64"] = _strip_b64(_oi)
        out["signatures_json"] = json.dumps(incoming_stamps, ensure_ascii=False)
    out["dept_name"] = out.get("dept_name") or "قسم مرور محافظة العارضة"
    if not out.get("duty_full"):
        out["duty_full"] = "وحدة الحوادث" if mapped not in {"sair_seizure", "sair_violation", "sair_fleeing", "sair_review_decl"} else "وحدة السير"
    if photos and not out.get("citizen_auth_mode") and mapped == "decl_settlement":
        out["citizen_auth_mode"] = "توقيع حي بالإصبع على الشاشة"
    if out.get("citizen_stamp_b64") and not out.get("citizen_auth_mode"):
        out["citizen_auth_mode"] = "توقيع حي بالإصبع على الشاشة"
    if out.get("officer_stamp_b64") and not out.get("officer_auth_mode"):
        out["officer_auth_mode"] = "توقيع حي بالإصبع على الشاشة"

    titles = {
        "decl_settlement": "إقرار صلح وتنازل بين طرفين أو أكثر",
        "decl_review_visit": "إقرار وتعهد مراجعة قسم مرور محافظة العارضة",
        "sair_review_decl": "إقرار وتعهد مراجعة قسم مرور محافظة العارضة",
        "invest_s1j1": "استمارة تحقيق س١/ج١",
        "min_scene_inspect": "محضر معاينة حادث ميداني",
        "min_patrol_breakdown": "محضر وخطاب تعطل دورية رسمية",
        "sair_seizure": "محضر قبض وحجز مركبة",
        "sair_violation": "محضر ضبط مخالفة",
        "sair_wrong_v": "محضر مخالفة بالخطأ",
        "sair_fleeing": "محضر هروب وعدم انصياع",
        "sair_checkpoint": "تقرير نقطة تفتيش / حملة",
        "sair_refusal": "محضر امتناع / عرقلة ضبط",
        "sair_hazard": "محضر عائق / خطر طريق",
        "sair_patrol_breakdown": "محضر تعطل دورية رسمية",
    }
    categories = {
        "decl_settlement": "إقرار",
        "decl_review_visit": "إقرار",
        "sair_review_decl": "السير",
        "invest_s1j1": "محضر",
        "min_scene_inspect": "محضر",
        "min_patrol_breakdown": "محضر",
        "sair_seizure": "السير",
        "sair_violation": "السير",
        "sair_wrong_v": "السير",
        "sair_fleeing": "السير",
        "sair_checkpoint": "السير",
        "sair_refusal": "السير",
        "sair_hazard": "السير",
        "sair_patrol_breakdown": "السير",
    }
    out["form_title"] = str(out.get("form_title") or titles.get(mapped) or "محضر رسمي")
    if mapped in titles and (not out.get("form_title") or out.get("form_title") in {"محضر ميدان جبلي", "محضر رسمي"}):
        out["form_title"] = titles[mapped]
    out["category"] = categories.get(mapped, out.get("category") or "محضر")
    if mapped == "decl_settlement":
        out["party_name"] = _text(_first_kept(fields.get("p1_name"), out.get("party_name")), "غير محدد")
        out["party_id"] = _text(_first_kept(fields.get("p1_id"), out.get("party_id")), "-")
        out["plate_no"] = _text(_first_kept(fields.get("p1_vehicle"), fields.get("plate_no"), out.get("plate_no")), "-")
    else:
        out["party_name"] = _text(_first_kept(out.get("party_name"), fields.get("party_name"), fields.get("p1_name")), "غير محدد")
        out["party_id"] = _text(_first_kept(out.get("party_id"), fields.get("party_id"), fields.get("p1_id")), "-")
        out["plate_no"] = _text(_first_kept(out.get("plate_no"), fields.get("plate_no")), "-")

    html = ""
    legal = ""
    if mapped in {"decl_review_visit", "sair_review_decl"}:
        html, legal = _build_review_html(out, fields, "accidents" if mapped == "decl_review_visit" else "sair", logo_b64)
    elif mapped in {"min_patrol_breakdown", "sair_patrol_breakdown"}:
        html, legal = _build_patrol_html(out, fields, logo_b64)
    elif mapped == "sair_seizure":
        html, legal = _build_seizure_html(out, fields, logo_b64)
    elif mapped in {"sair_violation", "sair_wrong_v", "sair_fleeing", "sair_checkpoint", "sair_refusal", "sair_hazard"}:
        html, legal = _build_generic_sair_html(out, fields, mapped, logo_b64)
    else:
        legal = _accident_legal(mapped, fields, out)
        out["legal_text"] = legal
        out["fields"] = fields
        html = _build_accident_html(out, mapped, logo_b64)

    html = _inject_photos(html, photos)
    legal = strip_mountain_phrases(legal)
    fields["offline_official_upgraded"] = "1"
    fields["الرقم المرجعي"] = out["doc_no"]
    _hc = _hijri_of(_parse_created(out)).replace("هـ", "").strip()
    fields["التاريخ الهجري"] = f"{_hc} هـ" if _hc else ""
    out["fields"] = fields
    out["legal_text"] = legal
    out["archived_html"] = html
    out["_kh_a4_prebuilt"] = True
    stamps = {}
    incoming = rec.get("party_stamps") if isinstance(rec.get("party_stamps"), dict) else {}
    raw_json = rec.get("signatures_json")
    if isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                incoming = {**parsed, **incoming}
        except Exception:
            pass
    for key, value in incoming.items():
        b64 = _strip_b64(value)
        if b64:
            stamps[str(key)] = b64
    _off_only = mapped.startswith(("sair_", "min_", "med_"))
    if out.get("citizen_stamp_b64") and not _off_only:
        stamps["citizen"] = _strip_b64(out.get("citizen_stamp_b64"))
        stamps.setdefault("p1", stamps["citizen"])
    if out.get("officer_stamp_b64"):
        stamps["officer"] = _strip_b64(out.get("officer_stamp_b64"))
    out["signatures_json"] = json.dumps(stamps, ensure_ascii=False)
    party_only = {} if _off_only else {
        str(k): v
        for k, v in stamps.items()
        if str(k) not in {"officer", "duty", "manager", "sair_officer", "officer_personal"} and str(v or "").strip()
    }
    if stamps.get("p1"):
        party_only.setdefault("p1", stamps["p1"])
        party_only.setdefault("party_1", stamps["p1"])
    out["party_stamps"] = party_only
    return out
