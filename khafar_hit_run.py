# -*- coding: utf-8 -*-
"""مساعد إقرار صدم وهروب: صياغة الشرح، حفظ الكروكي، وقالب جداول A4."""
from __future__ import annotations

import html
import json
from typing import Any

from khafar_choice_rules import (
    HIT_RUN_KROKY_ATTACH,
    HIT_RUN_KROKY_BLANK,
    HIT_RUN_KROKY_INTERACTIVE,
    HIT_RUN_NO_VEHICLE_NA,
    SELECT_PLACEHOLDER,
    display_choice,
    party_has_no_vehicle,
    party_is_pedestrian,
)

SESSION_SCENE = "hit_run_kroky_scene"
SESSION_PNG = "hit_run_kroky_png"
SESSION_TS = "hit_run_kroky_ts"
FIELD_SCENE = "__hit_run_kroky_scene"
FIELD_PNG = "__hit_run_kroky_png"
PNG_MAX_BYTES = 80 * 1024


def _plain(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        text = str(value).strip()
    elif isinstance(value, (int, float)):
        text = str(value).strip()
    else:
        text = display_choice(value)
    if not text or text == SELECT_PLACEHOLDER:
        return ""
    return text.strip()


def _shown(values: dict | None, key: str, fallback: str = "....................") -> str:
    raw = (values or {}).get(key)
    if raw == 0 or raw == 0.0:
        return "0"
    text = _plain(raw)
    return text or fallback


def kroky_png_bytes_len(payload: str) -> int:
    text = str(payload or "").strip()
    if not text:
        return 0
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[-1]
    pad = text.count("=")
    return max(0, (len(text) * 3) // 4 - pad)


def normalize_png_data_url(payload: str) -> str:
    text = str(payload or "").strip()
    if not text:
        return ""
    if text.startswith("data:image/"):
        return text
    if text.startswith("iVBOR"):
        return "data:image/png;base64," + text
    return text


def persist_kroky_to_session(st_state: Any, scene: Any, png: str) -> None:
    if scene is None:
        scene_text = ""
    elif isinstance(scene, str):
        scene_text = scene
    else:
        scene_text = json.dumps(scene, ensure_ascii=False)
    st_state[SESSION_SCENE] = scene_text
    st_state[SESSION_PNG] = normalize_png_data_url(png)


def clear_kroky_session(st_state: Any) -> None:
    st_state[SESSION_SCENE] = ""
    st_state[SESSION_PNG] = ""
    st_state[SESSION_TS] = ""


def restore_kroky_from_fields(st_state: Any, fields: dict | None) -> None:
    fields = fields or {}
    scene = fields.get(FIELD_SCENE) or fields.get("kroky_scene_json") or ""
    png = fields.get(FIELD_PNG) or fields.get("kroky_png") or ""
    if scene:
        persist_kroky_to_session(st_state, scene, str(png if png not in (None, "") else ""))
    elif png:
        st_state[SESSION_SCENE] = ""
        st_state[SESSION_PNG] = normalize_png_data_url(str(png))
        st_state[SESSION_TS] = ""
    else:
        clear_kroky_session(st_state)


def inject_kroky_into_fields(fields: dict | None, st_state: Any) -> dict:
    out = dict(fields or {})
    scene = str(st_state.get(SESSION_SCENE) or "").strip()
    png = normalize_png_data_url(str(st_state.get(SESSION_PNG) or ""))
    if scene:
        out[FIELD_SCENE] = scene
    if png:
        out[FIELD_PNG] = png
    return out


def consume_kroky_result(result: Any, st_state: Any) -> bool:
    """يدمج نتيجة المكوّن مرة واحدة لكل ختم زمني حتى لا تختفي الرسمة عند تحديث حقل."""
    if not isinstance(result, dict):
        return False
    ts = str(result.get("ts") or "")
    scene = result.get("scene_json")
    png = str(result.get("png") or result.get("png_b64") or "")
    if scene in (None, "") and not png:
        return False
    marker = ts or (str(scene)[:48] + ":" + str(len(png)))
    if marker and st_state.get(SESSION_TS) == marker:
        return False
    persist_kroky_to_session(st_state, scene, png)
    if marker:
        st_state[SESSION_TS] = marker
    return True


def build_hit_run_narrative(values: dict | None) -> str:
    values = values or {}
    role = _shown(values, "reporter_role", "المبلّغ")
    name = _shown(values, "party_name")
    loc = _shown(values, "incident_loc")
    date = _shown(values, "incident_date")
    hour = _shown(values, "incident_time")
    kind = _shown(values, "accident_kind")
    flee_kind = _shown(values, "flee_vehicle_type")
    flee_plate = _shown(values, "flee_plate_no", "غير مرصود بدقة")
    flee_color = _shown(values, "flee_color")
    flee_model = _shown(values, "flee_model")
    flee_dir = _shown(values, "flee_dir")
    witness1 = _plain(values.get("witness_1"))
    witness2 = _plain(values.get("witness_2"))
    patrol = _shown(values, "patrol_attended", "غير محدد")
    if party_has_no_vehicle(values.get("reporter_role")):
        if party_is_pedestrian(role) or "مشاة" in role:
            victim = f"وأنا من المشاة، وقد تعرضت للصدم في ({_shown(values, 'impact_spot', 'موضع الإصابة المدون أعلاه')})"
        else:
            victim = f"بصفتي ({role}) وقد لحق الضرر بـ ({_shown(values, 'property_desc')})"
    else:
        victim = (
            f"بشأن مركبتي ({_shown(values, 'vehicle_type')}، لوحة {_shown(values, 'plate_no')}، "
            f"اللون {_shown(values, 'vehicle_color')}، الموديل {_shown(values, 'vehicle_model')}) "
            f"وموضع الصدمة ({_shown(values, 'impact_spot')})"
        )
    witnesses = "لا يوجد شهود مدونون"
    bits = [w for w in (witness1, witness2) if w]
    if bits:
        witnesses = " ، ".join(bits)
    return (
        f"أتقدم أنا ({name}) بصفتي ({role}) بهذا الإقرار إلى قسم مرور العارضة، "
        f"وأفيد بأنه في تاريخ ({date}) عند الساعة ({hour}) وفي الموقع ({loc}) "
        f"وقع حادث مروري من نوع ({kind}). {victim}. "
        f"وقد صدر الصدم عن مركبة ({flee_kind}) لونها ({flee_color}) وموديلها ({flee_model}) "
        f"ولوحتها المرصودة ({flee_plate})، ثم غادر قائدها موقع الحادث بالهروب باتجاه ({flee_dir}) "
        f"دون التوقف ودون تقديم المساعدة النظامية. "
        f"الشهود: ({witnesses}). حضور الدورية للموقع: ({patrol}). "
        f"وأقر بصحة هذه الوقائع وأتحمل المسؤولية النظامية الكاملة في حال ثبوت خلاف ما ذكر."
    )


def _cell(label: str, value: str, *, span: int = 1, isolate: bool = False) -> str:
    safe_label = html.escape(label)
    raw = str(value if value not in (None, "") else "").strip()
    if not raw:
        raw = "...................."
    if isolate:
        safe_val = (
            '<span dir="ltr" style="direction:ltr;unicode-bidi:isolate;display:inline;">'
            + html.escape(raw)
            + "</span>"
        )
    else:
        safe_val = html.escape(raw).replace("\n", "<br>")
    colspan = f" colspan='{span}'" if span > 1 else ""
    return (
        f"<td class='lbl' style='width:18%;font-weight:800;background:#f3f4f6;'>{safe_label}</td>"
        f"<td class='val'{colspan}>{safe_val}</td>"
    )


def _pair_row(l1: str, v1: str, l2: str, v2: str, *, iso1: bool = False, iso2: bool = False) -> str:
    return "<tr>" + _cell(l1, v1, isolate=iso1) + _cell(l2, v2, isolate=iso2) + "</tr>"


def _wide_row(label: str, value: str) -> str:
    return "<tr>" + _cell(label, value, span=3) + "</tr>"


def hit_run_kroky_box_html(fields: dict | None) -> str:
    fields = fields or {}
    method = _plain(fields.get("kroky_method"))
    png = normalize_png_data_url(str(fields.get(FIELD_PNG) or fields.get("kroky_png") or ""))
    empty_label = (
        "مربع الرسم اليدوي بعد الطباعة"
        if method == HIT_RUN_KROKY_BLANK
        else "لا يوجد رسم كروكي محفوظ"
    )
    empty = (
        "<div style='height:198px;border:1.4px dashed #111827;background:#ffffff;"
        "display:flex;align-items:center;justify-content:center;color:#111827;"
        f"font-size:12px;font-weight:700;'>{html.escape(empty_label)}</div>"
    )
    if method == HIT_RUN_KROKY_BLANK:
        return empty
    if png:
        return (
            "<div style='height:198px;border:1px solid #111827;background:#ffffff;"
            "display:flex;align-items:center;justify-content:center;overflow:hidden;'>"
            f"<img src='{html.escape(png, quote=True)}' alt='رسم كروكي توضيحي' "
            "style='max-width:100%;max-height:198px;width:auto;height:auto;"
            "object-fit:contain;object-position:center;image-rendering:auto;"
            "background:#ffffff;border:0;' />"
            "</div>"
        )
    return empty


def build_hit_run_a4_tables_html(fields: dict | None) -> str:
    fields = fields or {}
    role = _plain(fields.get("reporter_role"))
    no_vehicle = party_has_no_vehicle(role)
    reporter_rows = [
        _pair_row("نوع الطرف المتضرر", _shown(fields, "reporter_role"), "الاسم الرباعي", _shown(fields, "party_name")),
        _pair_row("رقم الهوية", _shown(fields, "party_id"), "الجنسية", _shown(fields, "party_nationality"), iso1=True),
        _pair_row("رقم الجوال", _shown(fields, "party_phone"), "صفة البلاغ", "صدم وهروب", iso1=True),
    ]
    if no_vehicle:
        extra_label = "موضع الإصابة" if party_is_pedestrian(role) or ("مشاة" in role) else "وصف العين المتضررة"
        extra_key = "impact_spot" if party_is_pedestrian(role) or ("مشاة" in role) else "property_desc"
        reporter_rows.append(_wide_row(extra_label, _shown(fields, extra_key)))
    else:
        reporter_rows.extend(
            [
                _pair_row("نوع المركبة", _shown(fields, "vehicle_type"), "رقم اللوحة", _shown(fields, "plate_no"), iso2=True),
                _pair_row("اللون", _shown(fields, "vehicle_color"), "الموديل", _shown(fields, "vehicle_model")),
                _wide_row("مكان الصدمة", _shown(fields, "impact_spot")),
            ]
        )
    flee_rows = [
        _pair_row("نوع المركبة", _shown(fields, "flee_vehicle_type"), "اللوحة المرصودة", _shown(fields, "flee_plate_no"), iso2=True),
        _pair_row("اللون", _shown(fields, "flee_color"), "الموديل", _shown(fields, "flee_model")),
        _pair_row("ساعة الحادث", _shown(fields, "incident_time"), "تاريخ الحادث", _shown(fields, "incident_date")),
        _pair_row("موقع الحادث", _shown(fields, "incident_loc"), "نوع الحادث", _shown(fields, "accident_kind")),
        _wide_row("اتجاه الهروب", _shown(fields, "flee_dir")),
    ]
    witness_line = (
        "<table class='data-tbl' style='width:100%;border-collapse:collapse;margin:4px 0 6px 0;'>"
        "<tr>"
        + _cell("الشاهد الأول", _shown(fields, "witness_1", "لا يوجد"))
        + _cell("الشاهد الثاني", _shown(fields, "witness_2", "لا يوجد"))
        + "</tr><tr>"
        + _cell("حضور الدورية للموقع", _shown(fields, "patrol_attended"), span=3)
        + "</tr></table>"
    )
    narrative = _plain(fields.get("incident_narrative")) or "...................."
    mid = (
        "<table style='width:100%;border-collapse:collapse;margin:4px 0 6px 0;table-layout:fixed;'>"
        "<tr>"
        "<td style='width:50%;vertical-align:top;border:1.4px solid #111827;padding:6px;height:215px;'>"
        "<div style='font-weight:800;font-size:12.5px;margin-bottom:4px;border-bottom:1px solid #111827;padding-bottom:3px;'>"
        "شرح مفصل عن كيفية وقوع الحادث</div>"
        f"<div style='font-size:12px;line-height:1.55;text-align:justify;height:186px;overflow:hidden;'>"
        f"{html.escape(narrative).replace(chr(10), '<br>')}</div>"
        "</td>"
        "<td style='width:50%;vertical-align:top;border:1.4px solid #111827;padding:6px;height:215px;'>"
        "<div style='font-weight:800;font-size:12.5px;margin-bottom:4px;border-bottom:1px solid #111827;padding-bottom:3px;'>"
        "رسم كروكي توضيحي</div>"
        + hit_run_kroky_box_html(fields)
        + "</td></tr></table>"
    )
    head = (
        "<div style='font-weight:800;font-size:12.5px;margin:4px 0 2px 0;'>أولاً: بيانات المبلّغ</div>"
        "<table class='data-tbl' style='width:100%;border-collapse:collapse;margin-bottom:6px;'>"
        + "".join(reporter_rows)
        + "</table>"
        "<div style='font-weight:800;font-size:12.5px;margin:4px 0 2px 0;'>ثانياً: بيانات المركبة الهاربة</div>"
        "<table class='data-tbl' style='width:100%;border-collapse:collapse;margin-bottom:6px;'>"
        + "".join(flee_rows)
        + "</table>"
        "<div style='font-weight:800;font-size:12.5px;margin:4px 0 2px 0;'>ثالثاً: الشهود وحضور الدورية</div>"
        + witness_line
        + mid
    )
    return head


def hit_run_legal_text(values: dict | None) -> str:
    values = values or {}
    role = _shown(values, "reporter_role")
    name = _shown(values, "party_name")
    nid = _shown(values, "party_id")
    if party_has_no_vehicle(values.get("reporter_role")):
        victim_bit = f"بصفتي ({role}) ودون مركبة تخصني وقت البلاغ"
    else:
        victim_bit = (
            f"بشأن تعرض مركبتي ({_shown(values, 'vehicle_type')} لوحة {_shown(values, 'plate_no')}) "
            f"للصدم في ({_shown(values, 'impact_spot')})"
        )
    return (
        f"أقر أنا المبلّغ ({name})، حامل الهوية رقم ({nid})، الجنسية ({_shown(values, 'party_nationality')})، "
        f"{victim_bit}، بأن المركبة ({_shown(values, 'flee_vehicle_type')}) "
        f"ذات اللوحة المرصودة ({_shown(values, 'flee_plate_no', 'غير واضحة')}) "
        f"قد صدمت ثم لاذت بالفرار باتجاه ({_shown(values, 'flee_dir')}) "
        f"من موقع الحادث ({_shown(values, 'incident_loc')}) بتاريخ ({_shown(values, 'incident_date')}) "
        f"الساعة ({_shown(values, 'incident_time')}). "
        f"وأقر بأن جميع البيانات والشرح والكروكي المدونة أعلاه صحيحة، "
        f"وأتحمل المسؤولية النظامية الكاملة في حال ثبوت كيدية البلاغ أو خلاف ما ذُكر، "
        f"مع احتفاظ الجهة المختصة بحق اتخاذ ما يلزم نظاماً حيال واقعة الهروب من موقع الحادث."
    )


def kroky_component_payload(values: dict | None, st_state: Any) -> dict:
    values = values or {}
    reporter_label = "مركبة المبلّغ"
    if party_has_no_vehicle(values.get("reporter_role")):
        reporter_label = _plain(values.get("reporter_role")) or "الطرف المتضرر"
    else:
        bits = [
            _plain(values.get("vehicle_type")),
            _plain(values.get("plate_no")),
            _plain(values.get("vehicle_color")),
        ]
        reporter_label = " ".join(b for b in bits if b) or "مركبة المبلّغ"
    flee_bits = [
        _plain(values.get("flee_vehicle_type")),
        _plain(values.get("flee_plate_no")),
        _plain(values.get("flee_color")),
    ]
    flee_label = " ".join(b for b in flee_bits if b) or "المركبة الهاربة"
    scene = st_state.get(SESSION_SCENE) or ""
    png = st_state.get(SESSION_PNG) or ""
    return {
        "scene_json": scene if isinstance(scene, str) else json.dumps(scene, ensure_ascii=False),
        "png": png,
        "reporter_label": reporter_label,
        "flee_label": flee_label,
        "reporter_kind": _plain(values.get("vehicle_type")) or _plain(values.get("reporter_role")),
        "flee_kind": _plain(values.get("flee_vehicle_type")),
        "accident_kind": _plain(values.get("accident_kind")),
        "flee_dir": _plain(values.get("flee_dir")),
        "road_name": _plain(values.get("incident_loc")),
        "locked": bool(st_state.get("citizen_locked")),
    }
