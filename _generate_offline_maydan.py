#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يولّد واجهة الميدان المحلية المطابقة لواجهة المتصل من مصادر المستودع."""
from __future__ import annotations

import ast
import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_HTML = ROOT / "android-apk" / "app" / "src" / "main" / "assets" / "offline_maydan.html"


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _b64_file(path: Path) -> str:
    if not path.is_file():
        return ""
    return base64.b64encode(path.read_bytes()).decode("ascii")


def _logo_payload() -> dict[str, str]:
    app_logo = _b64_file(ROOT / "khafar_app_logo.jpg")
    traffic = ""
    for cand in (ROOT / "loooo.png", ROOT / "traffic_logo.png", ROOT / "loooo.jpg"):
        traffic = _b64_file(cand)
        if traffic:
            break
    return {
        "logo_b64": app_logo or traffic,
        "logo_mime": "image/jpeg" if app_logo else "image/png",
        "traffic_logo_b64": traffic or app_logo,
        "traffic_logo_mime": "image/png" if traffic else "image/jpeg",
    }


def _extract_assign_block(src: str, name: str) -> str:
    match = re.search(rf"^{re.escape(name)}(?:\s*:[^=]+)?\s*=\s*", src, re.M)
    if not match:
        raise RuntimeError(f"missing assignment: {name}")
    idx = match.start()
    brace = src.find("{", idx)
    bracket = src.find("[", idx)
    candidates = [pos for pos in (brace, bracket) if pos >= 0]
    if not candidates:
        raise RuntimeError(f"missing opener for assignment: {name}")
    start = min(candidates)
    opener = src[start]
    closer = "}" if opener == "{" else "]"
    depth = 0
    for pos in range(start, len(src)):
        ch = src[pos]
        if ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return src[idx : pos + 1]
    raise RuntimeError(f"unclosed assignment: {name}")


def _extract_func(src: str, name: str) -> str:
    match = re.search(rf"^def {re.escape(name)}\(.*$", src, re.M)
    if not match:
        raise RuntimeError(f"missing function: {name}")
    start = match.start()
    nxt = re.search(r"^def |^class |^[A-Z_][A-Z0-9_]* = |^TRAFFIC_FORMS", src[match.end() :], re.M)
    end = match.end() + nxt.start() if nxt else len(src)
    return src[start:end].rstrip() + "\n"


def _strip_legal_fns(block: str) -> str:
    needle = '"legal_fn":'
    out: list[str] = []
    i = 0
    while True:
        idx = block.find(needle, i)
        if idx < 0:
            out.append(block[i:])
            break
        out.append(block[i:idx])
        out.append('"legal_fn": None')
        j = idx + len(needle)
        depth_paren = depth_brace = depth_brack = 0
        in_str = None
        escape = False
        while j < len(block):
            ch = block[j]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == in_str:
                    in_str = None
            else:
                if ch in ("'", '"'):
                    in_str = ch
                elif ch == "(":
                    depth_paren += 1
                elif ch == ")":
                    depth_paren -= 1
                elif ch == "{":
                    depth_brace += 1
                elif ch == "}":
                    if depth_brace == 0 and depth_paren == 0 and depth_brack == 0:
                        break
                    depth_brace -= 1
                elif ch == "[":
                    depth_brack += 1
                elif ch == "]":
                    depth_brack -= 1
                elif ch == "," and depth_paren == 0 and depth_brace == 0 and depth_brack == 0:
                    break
            j += 1
        i = j
    return "".join(out)


def _literal_list_from_py(src: str, name: str) -> list:
    block = _extract_assign_block(src, name)
    raw = block.split("=", 1)[1].strip()
    return ast.literal_eval(raw)


def _sair_tools(src: str) -> list[dict[str, str]]:
    block = _extract_assign_block(src, "SAIR_TOOLS")
    pairs = re.findall(r'\("([^"]+)",\s*"([^"]+)"\)', block)
    return [{"id": key, "title": title} for key, title in pairs]


def _auth_modes(src: str) -> list[str]:
    modes = []
    for key in ("_AUTH_LIVE", "_AUTH_FP", "_AUTH_UPLOAD", "_AUTH_PAPER"):
        match = re.search(rf'{key}\s*=\s*"([^"]+)"', src)
        if match:
            modes.append(match.group(1).strip())
    if len(modes) != 4:
        modes = [
            "توقيع حي بالإصبع على الشاشة",
            "بصمة منفذ الشحن (USB Type-C)",
            "صورة توقيع محفوظة / مرفقة",
            "توقيع ورقي بالقلم بعد الطباعة",
        ]
    return modes


def _patrol_options() -> dict[str, list[str]]:
    src = _read("khafar_patrol_breakdown.py")
    return {
        "fault_type": _literal_list_from_py(src, "FAULT_OPTIONS"),
        "veh_status": _literal_list_from_py(src, "VEH_STATUS_OPTIONS"),
        "alt_status": _literal_list_from_py(src, "ALT_STATUS_OPTIONS"),
    }


def _choice_lists() -> dict[str, list[str]]:
    import khafar_choice_rules as rules

    names = [
        "SELECT_PLACEHOLDER",
        "TRAFFIC_PLATE_STATUS",
        "TRAFFIC_LICENSE_STATUS",
        "ACCIDENT_PLATE_STATUS",
        "ACCIDENT_LICENSE_STATUS",
        "ACCIDENT_DRIVER_STATUS",
        "ACCIDENT_KIND_OPTIONS",
        "ACCIDENT_RESULT_OPTIONS",
        "ACCIDENT_INSURANCE_STATUS",
        "SAIR_DRIVER_STATUS",
        "SAIR_SEIZURE_REASONS",
        "REVIEW_ACCIDENT_ROLES",
        "REVIEW_SAIR_ROLES",
        "REVIEW_ACCIDENT_REASONS",
        "REVIEW_SAIR_REASONS",
        "REVIEW_WEEKDAYS",
        "REVIEW_ATTENDANCE_TIMES",
        "REVIEW_REPRESENTED_KINDS",
        "REVIEW_PLATE_STATUS",
        "WALL_WAIVER_SUBJECTS",
        "WALL_CAPACITY_OPTIONS",
        "WALL_OWNERSHIP_OPTIONS",
        "WALL_DAMAGE_OPTIONS",
        "WALL_BASIS_OPTIONS",
    ]
    out: dict[str, list[str]] = {}
    for name in names:
        val = getattr(rules, name)
        if isinstance(val, str):
            out[name] = [val]
        else:
            out[name] = [str(x) for x in list(val)]
    return out


def _serialize_field(field: dict) -> dict:
    item = {
        "key": str(field.get("key") or ""),
        "label": str(field.get("label") or field.get("key") or ""),
        "type": str(field.get("type") or "text"),
        "options": [str(x) for x in (field.get("options") or [])],
        "placeholder": str(field.get("placeholder") or ""),
        "require_choice": bool(field.get("require_choice")),
    }
    for cond_key in ("visible_if", "hide_if", "ui_hide_if", "show_if"):
        if field.get(cond_key):
            item[cond_key] = field.get(cond_key)
    return item


def _load_traffic_forms() -> dict[str, dict]:
    import khafar_choice_rules as rules
    from abu_arish_impound import ABU_ARISH_IMPOUND_TEMPLATE

    src = _read("app.py")
    ns: dict = {
        "rules": rules,
        "with_placeholder": rules.with_placeholder,
        "SELECT_PLACEHOLDER": rules.SELECT_PLACEHOLDER,
        "ACCIDENT_DRIVER_STATUS": rules.ACCIDENT_DRIVER_STATUS,
        "ACCIDENT_LICENSE_STATUS": rules.ACCIDENT_LICENSE_STATUS,
        "ACCIDENT_PLATE_STATUS": rules.ACCIDENT_PLATE_STATUS,
        "ACCIDENT_INSURANCE_STATUS": rules.ACCIDENT_INSURANCE_STATUS,
        "ACCIDENT_KIND_OPTIONS": rules.ACCIDENT_KIND_OPTIONS,
        "ACCIDENT_RESULT_OPTIONS": rules.ACCIDENT_RESULT_OPTIONS,
        "WALL_WAIVER_SUBJECTS": rules.WALL_WAIVER_SUBJECTS,
        "WALL_CAPACITY_OPTIONS": rules.WALL_CAPACITY_OPTIONS,
        "WALL_OWNERSHIP_OPTIONS": rules.WALL_OWNERSHIP_OPTIONS,
        "WALL_DAMAGE_OPTIONS": rules.WALL_DAMAGE_OPTIONS,
        "WALL_BASIS_OPTIONS": rules.WALL_BASIS_OPTIONS,
        "WALL_HOME_ROLE": rules.WALL_HOME_ROLE,
        "WALL_SHOP_ROLE": rules.WALL_SHOP_ROLE,
        "NO_VEHICLE_ROLE_TOKENS": rules.NO_VEHICLE_ROLE_TOKENS,
        "OTHER_OPTION": "أخرى (تحديد يدوي)",
        "_PARTY_ORDINALS": ["", "الأول", "الثاني", "الثالث", "الرابع", "الخامس"],
        "_COUNT_TOKEN": {1: "(2)", 2: "(2)", 3: "(3)", 4: "(4)", 5: "(5)"},
        "_MED_INJURY_HEALTH_OPTS": ["خفيفة", "متوسطة", "بليغة"],
        "_MED_INJURY_ROLE_OPTS": [
            "سائق", "راكب", "مشاة", "سقوط", "دهس",
            "قائد دباب", "قائد سكوتر", "قائد دراجة هوائية",
        ],
        "_MED_INJURY_COUNT_OPTS": [str(n) for n in range(1, 11)],
        "_MED_INJURY_SAMPLES": [{}, {}, {}, {}, {}, {}],
    }
    for assign_name in (
        "_SETTLEMENT_PARTY_SAMPLES",
        "_ABSENT_DRIVER_UI_HIDE",
        "_NO_VEHICLE_PARTY_TOKENS",
        "_PEDESTRIAN_OR_NON_DRIVER_HIDE",
        "_FAULT_NO_VEHICLE_HIDE",
        "_SINGLE_PARTY_HIDE",
        "_NO_INSURANCE_HIDE",
        "_DAMAGE_ONLY_HIDE",
        "_MED_INJURY_SAMPLES",
        "_DEMO_SCENE_OFFICER",
    ):
        try:
            exec(_extract_assign_block(src, assign_name), ns, ns)
        except Exception:
            pass
    for fn in (
        "_other_field",
        "_count_visible_tokens",
        "_injured_person_block",
        "_med_injury_fields",
        "_party_block",
        "_settlement_fields",
    ):
        exec(_extract_func(src, fn), ns, ns)

    start = src.find("TRAFFIC_FORMS = {")
    end = src.find("\n}\nimport khafar_med_age", start)
    if start < 0 or end < 0:
        raise RuntimeError("TRAFFIC_FORMS block not found")
    block = src[start : end + 2]
    block = _strip_legal_fns(block)
    for _attempt in range(40):
        try:
            exec(block, ns, ns)
            break
        except NameError as exc:
            missing = str(exc).split("'")[1] if "'" in str(exc) else ""
            if not missing:
                raise
            hydrated = False
            if f"{missing} = " in src:
                try:
                    exec(_extract_assign_block(src, missing), ns, ns)
                    hydrated = True
                except Exception:
                    ns[missing] = {}
                    hydrated = True
            elif f"def {missing}(" in src:
                exec(_extract_func(src, missing), ns, ns)
                hydrated = True
            elif hasattr(rules, missing):
                ns[missing] = getattr(rules, missing)
                hydrated = True
            if not hydrated:
                raise
    else:
        raise RuntimeError("TRAFFIC_FORMS extraction did not converge")
    forms = dict(ns["TRAFFIC_FORMS"])

    bail_src = _read("khafar_bail.py")
    specs_match = re.search(r"BAIL_SPECS = (\[[\s\S]*?\n\])\n", bail_src)
    bail_fields = []
    if specs_match:
        specs = ast.literal_eval(specs_match.group(1))
        for spec in specs:
            key, label, typ, _sample, options_or_ph, _wide = spec
            item = {"key": key, "label": label, "type": typ}
            if typ == "select" and isinstance(options_or_ph, list):
                item["options"] = options_or_ph
            elif isinstance(options_or_ph, str):
                item["placeholder"] = options_or_ph
            bail_fields.append(item)
    forms["decl_accident_bail"] = {
        "title": "إقرار كفالة حضورية وغرامية في حادث مروري",
        "icon": "🛡️",
        "subtitle": "توثيق كفالة طرف في حادث مروري والتزام الكفيل بالحضور وسداد الحقوق المترتبة",
        "category": "إقرار",
        "fields": bail_fields,
    }

    abu_fields = []
    for raw in ABU_ARISH_IMPOUND_TEMPLATE.get("fields") or []:
        abu_fields.append(
            {
                "key": raw["key"],
                "label": raw["label"],
                "type": raw.get("type") or "text",
                "options": list(raw.get("options") or []),
                "ui_hide_if": raw.get("ui_hide_if"),
                "require_choice": raw.get("require_choice"),
            }
        )
    forms[ABU_ARISH_IMPOUND_TEMPLATE["id"]] = {
        "title": ABU_ARISH_IMPOUND_TEMPLATE["title"],
        "icon": ABU_ARISH_IMPOUND_TEMPLATE.get("icon") or "🅿️",
        "subtitle": ABU_ARISH_IMPOUND_TEMPLATE.get("subtitle") or "",
        "category": "محضر",
        "fields": abu_fields,
        "allow_absence": True,
    }

    catalog = {}
    for fid, form in forms.items():
        catalog[fid] = {
            "id": fid,
            "title": str(form.get("title") or fid),
            "icon": str(form.get("icon") or "📄"),
            "subtitle": str(form.get("subtitle") or ""),
            "category": str(form.get("category") or "إقرار"),
            "allow_absence": bool(form.get("allow_absence")),
            "officer_only": False,
            "gate": "acc",
            "fields": [_serialize_field(f) for f in (form.get("fields") or []) if isinstance(f, dict)],
        }
    return catalog


def _sair_form_defs(choices: dict[str, list[str]], patrol: dict[str, list[str]]) -> dict[str, dict]:
    placeholder = (choices.get("SELECT_PLACEHOLDER") or ["-- حدد الخيار بدقة --"])[0]
    seizure_reasons = [x for x in choices.get("SAIR_SEIZURE_REASONS") or [] if x != placeholder]
    plate_status = choices.get("TRAFFIC_PLATE_STATUS") or [placeholder]
    license_status = choices.get("TRAFFIC_LICENSE_STATUS") or [placeholder]
    driver_status = choices.get("SAIR_DRIVER_STATUS") or [placeholder]
    review_roles = choices.get("REVIEW_SAIR_ROLES") or [placeholder]
    review_reasons = choices.get("REVIEW_SAIR_REASONS") or []
    forms = {
        "sair_seizure": {
            "id": "sair_seizure",
            "title": "محضر قبض مركبة ودراجة آلية",
            "icon": "🚓",
            "subtitle": "قبض وحجز ميداني لوحدة السير",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "seizure",
            "fields": [
                {"key": "cat", "label": "تصنيف المضبوط", "type": "select", "options": [placeholder, "دراجة آلية", "مركبة خصوصي", "مركبة نقل خاص", "شاحنة", "مركبة أجرة", "معدة ثقيلة"]},
                {"key": "incident_loc", "label": "موقع الضبط / الطريق", "type": "text"},
                {"key": "veh_desc", "label": "النوع والطراز واللون", "type": "text"},
                {"key": "vehicle_plate_status", "label": "حالة اللوحة", "type": "select", "options": plate_status, "require_choice": True},
                {"key": "plate_no", "label": "رقم وفئة اللوحة (إن وجدت)", "type": "text"},
                {"key": "chassis", "label": "رقم الهيكل (الشاصي VIN)", "type": "text"},
                {"key": "driver_status", "label": "حالة القائد وقت الضبط", "type": "select", "options": driver_status, "require_choice": True},
                {"key": "party_name", "label": "اسم القائد / الحائز", "type": "text", "ui_hide_if": {"key": "driver_status", "contains_any": ["ضبط المركبة دون قائد", "هروب القائد قبل الضبط", "هروب القائد من موقع الضبط", "مركبة متوقفة دون سائق", "طرف هارب أو مجهول"]}},
                {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text", "ui_hide_if": {"key": "driver_status", "contains_any": ["ضبط المركبة دون قائد", "هروب القائد قبل الضبط", "هروب القائد من موقع الضبط", "مركبة متوقفة دون سائق", "طرف هارب أو مجهول"]}},
                {"key": "party_phone", "label": "الجنسية / الجوال", "type": "text", "ui_hide_if": {"key": "driver_status", "contains_any": ["ضبط المركبة دون قائد", "هروب القائد قبل الضبط", "هروب القائد من موقع الضبط", "مركبة متوقفة دون سائق", "طرف هارب أو مجهول"]}},
                {"key": "driver_license_status", "label": "حالة رخصة قيادة القائد", "type": "select", "options": license_status, "ui_hide_if": {"key": "driver_status", "contains_any": ["ضبط المركبة دون قائد", "هروب القائد قبل الضبط", "هروب القائد من موقع الضبط", "مركبة متوقفة دون سائق", "طرف هارب أو مجهول"]}},
                {"key": "seize_reason", "label": "أسباب القبض والحجز النظامي", "type": "multiselect", "options": seizure_reasons},
                {"key": "condition", "label": "الحالة الظاهرية والمقتنيات", "type": "text"},
                {"key": "tow_info", "label": "واسطة السحب (السطحة / السائق)", "type": "text"},
                {"key": "yard", "label": "جهة الإيداع والتسليم", "type": "select", "options": [placeholder, "حجز مرور محافظة العارضة", "شرطة محافظة العارضة", "حجز بلدية محافظة العارضة", "جهة الاختصاص"]},
                {"key": "facts_detail", "label": "تفاصيل واقعة القبض والملاحظات الميدانية", "type": "textarea"},
            ],
        },
        "sair_wrong_v": {
            "id": "sair_wrong_v",
            "title": "محضر مخالفة بالخطأ",
            "icon": "📋",
            "subtitle": "إلغاء أو تعديل مخالفة مسجلة بالخطأ",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "wrong_v",
            "fields": [
                {"key": "viol_no", "label": "رقم المخالفة", "type": "text"},
                {"key": "incident_loc", "label": "موقع الرصد", "type": "text"},
                {"key": "tool", "label": "أداة الرصد", "type": "select", "options": [placeholder, "تطبيق باشر الميداني", "سجل المخالفات الورقي", "رصد ميداني مباشر"]},
                {"key": "err_type", "label": "سبب وتصنيف الخطأ", "type": "select", "options": [placeholder, "خطأ في رقم اللوحة", "خطأ في أحرف اللوحة", "خطأ في اختيار فئة اللوحة", "خطأ في اختيار مسمى المخالفة", "خطأ في اختيار رمز المخالفة", "خطأ في رقم الهوية", "خطأ في رقم السجل المدني", "تكرار رصد نفس المخالفة بالخطأ", "أخرى"]},
                {"key": "req_action", "label": "الإجراء النظامي المطلوب", "type": "select", "options": [placeholder, "إلغاء المخالفة المسجلة بالخطأ", "إلغاء المخالفة الخاطئة بعد قيدها على اللوحة الصحيحة", "تعديل بيانات المخالفة في النظام"]},
                {"key": "plate_no", "label": "رقم اللوحة", "type": "text"},
                {"key": "facts_detail", "label": "تفاصيل الإفادة", "type": "textarea"},
            ],
        },
        "sair_checkpoint": {
            "id": "sair_checkpoint",
            "title": "تقرير نقطة تفتيش وحملة ضبط مروري",
            "icon": "🛂",
            "subtitle": "تقرير نقطة تفتيش أو حملة ضبط مروري",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "checkpoint",
            "fields": [
                {"key": "camp_title", "label": "نوع المهمة", "type": "select", "options": [placeholder, "نقطة تفتيش وضبط مروري", "حملة ضبط الشاحنات", "حملة ضبط الدراجات الآلية", "تغطية ذروة وتنظيم سير"]},
                {"key": "incident_loc", "label": "الموقع / الطريق", "type": "text"},
                {"key": "period", "label": "وقت البداية والنهاية", "type": "text"},
                {"key": "patrols", "label": "عدد الدوريات", "type": "text"},
                {"key": "checked", "label": "مركبات تم فحصها", "type": "text"},
                {"key": "viols", "label": "مخالفات مضبوطة", "type": "text"},
                {"key": "facts_detail", "label": "تفاصيل ونتائج الحملة / الملاحظات الميدانية", "type": "textarea"},
            ],
        },
        "sair_fleeing": {
            "id": "sair_fleeing",
            "title": "محضر هروب مركبة وعدم الانصياع",
            "icon": "🚨",
            "subtitle": "إثبات واقعة هروب وعدم انصياع",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "fleeing",
            "fields": [
                {"key": "incident_loc", "label": "موقع النقطة / الدورية", "type": "text"},
                {"key": "escape_dir", "label": "اتجاه الهروب", "type": "text"},
                {"key": "vehicle_desc", "label": "نوع المركبة / الدراجة ولونها", "type": "text"},
                {"key": "vehicle_plate_status", "label": "حالة اللوحة المرصودة", "type": "select", "options": [placeholder, "لوحة كاملة مرصودة", "لوحة جزئية مرصودة", "بدون لوحات", "اللوحة غير واضحة"]},
                {"key": "plate_no", "label": "رقم اللوحة المرصود (كامل أو جزئي)", "type": "text"},
                {"key": "ops_note", "label": "وقت إبلاغ العمليات / رقم البلاغ", "type": "text"},
                {"key": "facts_detail", "label": "تفاصيل واقعة عدم الانصياع والهروب", "type": "textarea"},
                {"key": "taken_measure", "label": "الإجراء الميداني المتخذ", "type": "textarea"},
            ],
        },
        "sair_refusal": {
            "id": "sair_refusal",
            "title": "محضر امتناع سائق وعرقلة الضبط",
            "icon": "⛔",
            "subtitle": "امتناع سائق أو عرقلة إجراء ضبط مروري",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "refusal",
            "fields": [
                {"key": "incident_loc", "label": "الموقع", "type": "text"},
                {"key": "ref_case", "label": "نوع الامتناع", "type": "select", "options": [placeholder, "الامتناع عن إبراز الهوية", "الامتناع عن إبراز رخصة القيادة", "الامتناع عن إبراز رخصة السير", "الامتناع عن تسليم المركبة للسطحة لتنفيذ الحجز", "عرقلة رجل المرور أثناء أداء مهامه"]},
                {"key": "driver_known", "label": "حالة إثبات هوية السائق", "type": "select", "options": [placeholder, "السائق حاضر وأبرز هويته", "امتنع ولم تُعرف هويته"]},
                {"key": "party_name", "label": "اسم السائق ورقم الهوية (إن عُرف)", "type": "text"},
                {"key": "plate_no", "label": "نوع المركبة ورقم اللوحة", "type": "text"},
                {"key": "taken_measure", "label": "الإجراء المتخذ", "type": "select", "options": [placeholder, "إحالة لشرطة محافظة العارضة بمحضر رسمي", "طلب مساندة دورية أمنية واستكمال الحجز", "ضبط الحالة وإحالتها لجهة الاختصاص"]},
                {"key": "facts_detail", "label": "تفاصيل الواقعة", "type": "textarea"},
            ],
        },
        "sair_hazard": {
            "id": "sair_hazard",
            "title": "محضر عائق وخطر على الطريق",
            "icon": "⚠️",
            "subtitle": "رصد عائق أو خطر على سلامة الطريق",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "hazard",
            "fields": [
                {"key": "incident_loc", "label": "الطريق / الموقع الدقيق", "type": "text"},
                {"key": "hz_type", "label": "نوع الخطر المرصود", "type": "select", "options": [placeholder, "تساقط صخور على الطريق", "تساقط أتربة على الطريق", "حفريات وأعمال طريق بدون وسائل سلامة تحذيرية", "شاحنة متعطلة في مسار خطر", "مركبة متعطلة في مسار خطر", "تلف سياج حماية على الطريق", "تلف لوحة إرشادية على الطريق", "هبوط أسفلت في الطريق", "تجمع مياه أمطار يؤثر على السير", "جريان وادٍ يؤثر على السير"]},
                {"key": "impact", "label": "التأثير على حركة السير", "type": "select", "options": [placeholder, "إعاقة جزئية مع استمرار الحركة بحذر", "إغلاق مسار واحد", "إغلاق كلي للطريق"]},
                {"key": "entity", "label": "الجهة المختصة المبلّغة", "type": "select", "options": [placeholder, "بلدية محافظة العارضة", "فرع وزارة النقل والخدمات اللوجستية", "الدفاع المدني", "غرفة العمليات", "المقاول المنفذ للمشروع"]},
                {"key": "facts_detail", "label": "وصف العائق والإجراء التأميني المتخذ في الميدان", "type": "textarea"},
            ],
        },
        "sair_patrol_breakdown": {
            "id": "sair_patrol_breakdown",
            "title": "محضر تعطل دورية رسمية",
            "icon": "🚓",
            "subtitle": "توثيق عطل دورية السير وطلب الصيانة والبديل",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "patrol_breakdown",
            "fields": _patrol_fields(patrol, placeholder),
        },
        "sair_review_decl": {
            "id": "sair_review_decl",
            "title": "إقرار وتعهد مراجعة قسم مرور محافظة العارضة",
            "icon": "📝",
            "subtitle": "تبليغ المقر بموعد مراجعة القسم",
            "category": "السير",
            "officer_only": False,
            "gate": "sair",
            "tool": "review_decl",
            "review": True,
            "fields": _review_fields(review_roles, review_reasons, choices, placeholder),
        },
        "sair_daily52": {
            "id": "sair_daily52",
            "title": "التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً",
            "icon": "🚦",
            "subtitle": "حفظ بيان يومي ميداني لحين المزامنة",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "daily52",
            "fields": [
                {"key": "incident_loc", "label": "موقع التكليف / الدورية", "type": "text"},
                {"key": "facts_detail", "label": "ملخص البنود والمخالفات المرصودة", "type": "textarea"},
            ],
        },
        "sair_takmeel_v": {
            "id": "sair_takmeel_v",
            "title": "تكميل المخالفات",
            "icon": "📝",
            "subtitle": "تكميل مخالفات ميداني لحين المزامنة",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "takmeel_v",
            "fields": [
                {"key": "incident_loc", "label": "الموقع", "type": "text"},
                {"key": "facts_detail", "label": "بيان المخالفات", "type": "textarea"},
            ],
        },
        "sair_orig_sair": {
            "id": "sair_orig_sair",
            "title": "محضر الرصد الآلي المتنقل (ساهر)",
            "icon": "📸",
            "subtitle": "رصد آلي ميداني",
            "category": "السير",
            "officer_only": True,
            "gate": "sair",
            "tool": "orig_sair",
            "fields": [
                {"key": "incident_loc", "label": "موقع الرصد", "type": "text"},
                {"key": "plate_no", "label": "رقم اللوحة", "type": "text"},
                {"key": "facts_detail", "label": "تفاصيل الرصد", "type": "textarea"},
            ],
        },
    }
    return forms


def _patrol_fields(patrol: dict[str, list[str]], placeholder: str) -> list[dict]:
    return [
        {"key": "patrol_no", "label": "رقم / نداء الدورية", "type": "text"},
        {"key": "veh_model", "label": "نوع وطراز المركبة", "type": "text"},
        {"key": "plate_no", "label": "رقم اللوحة الرسمية", "type": "text"},
        {"key": "odometer", "label": "قراءة العداد (كم)", "type": "text"},
        {"key": "incident_loc", "label": "موقع التعطل", "type": "text"},
        {"key": "fault_type", "label": "تصنيف العطل الفني", "type": "select", "options": [placeholder] + list(patrol.get("fault_type") or [])},
        {"key": "fault_other", "label": "وصف العطل اليدوي", "type": "text", "visible_if": {"key": "fault_type", "contains_any": ["أخرى"]}},
        {"key": "veh_status", "label": "حالة المركبة الراهنة", "type": "select", "options": [placeholder] + list(patrol.get("veh_status") or [])},
        {"key": "alt_status", "label": "التغطية / البديل", "type": "select", "options": [placeholder] + list(patrol.get("alt_status") or [])},
        {"key": "narrative", "label": "وصف واقعة التعطل", "type": "textarea"},
    ]


def _review_fields(roles: list[str], reasons: list[str], choices: dict[str, list[str]], placeholder: str) -> list[dict]:
    return [
        {"key": "party_name", "label": "الاسم الرباعي للمُقِر", "type": "text"},
        {"key": "party_id", "label": "رقم الهوية / الإقامة", "type": "text"},
        {"key": "party_phone", "label": "رقم الجوال", "type": "text"},
        {"key": "role", "label": "صفة المُقِر", "type": "select", "options": roles, "require_choice": True},
        {"key": "represented_nature", "label": "طبيعة الطرف الممثَّل", "type": "select", "options": choices.get("REVIEW_REPRESENTED_KINDS") or [placeholder], "visible_if": {"key": "role", "contains_any": ["وكيل شرعي مفوض", "ولي أمر طرف في الحادث"]}},
        {"key": "vehicle_plate_status", "label": "حالة اللوحات", "type": "select", "options": choices.get("REVIEW_PLATE_STATUS") or choices.get("ACCIDENT_PLATE_STATUS") or [placeholder]},
        {"key": "plate_no", "label": "رقم اللوحة", "type": "text"},
        {"key": "asset_desc", "label": "وصف العين المتضررة", "type": "text"},
        {"key": "incident_no", "label": "رقم البلاغ / الحادث", "type": "text"},
        {"key": "incident_loc", "label": "موقع الواقعة", "type": "text"},
        {"key": "review_day", "label": "يوم المراجعة", "type": "select", "options": choices.get("REVIEW_WEEKDAYS") or [placeholder]},
        {"key": "attend_time", "label": "وقت الحضور", "type": "select", "options": choices.get("REVIEW_ATTENDANCE_TIMES") or [placeholder]},
        {"key": "review_reasons", "label": "أسباب المراجعة", "type": "multiselect", "options": [x for x in reasons if x != placeholder]},
    ]


def _load_takmeel_forms() -> dict[str, dict]:
    src = _read("takmeel.py")
    start = src.find("TAKMEEL_FORMS = {")
    if start < 0:
        return {}
    end = src.find("\n}\n", start)
    block = src[start : end + 2]
    block = _strip_legal_fns(block)
    ns: dict = {}
    exec(block, ns, ns)
    catalog = {}
    for fid, form in dict(ns.get("TAKMEEL_FORMS") or {}).items():
        catalog[fid] = {
            "id": fid,
            "title": str(form.get("title") or fid),
            "icon": str(form.get("icon") or "📊"),
            "subtitle": str(form.get("subtitle") or ""),
            "category": "تكميل",
            "allow_absence": bool(form.get("allow_absence")),
            "officer_only": True,
            "gate": "acc",
            "fields": [
                {"key": "incident_loc", "label": "نطاق التكميل / الموقع", "type": "text", "options": [], "placeholder": "", "require_choice": False},
                {"key": "facts_detail", "label": "بيان التكميل الميداني", "type": "textarea", "options": [], "placeholder": "", "require_choice": False},
            ],
        }
    return catalog


def _apply_sair_titles(forms: dict[str, dict], tools: list[dict[str, str]]) -> None:
    by_tool = {item["id"]: item["title"] for item in tools}
    mapping = {
        "sair_daily52": "daily52",
        "sair_takmeel_v": "takmeel_v",
        "sair_orig_sair": "orig_sair",
        "sair_wrong_v": "wrong_v",
        "sair_seizure": "seizure",
        "sair_checkpoint": "checkpoint",
        "sair_fleeing": "fleeing",
        "sair_refusal": "refusal",
        "sair_hazard": "hazard",
        "sair_patrol_breakdown": "patrol_breakdown",
        "sair_review_decl": "review_decl",
    }
    for fid, tool in mapping.items():
        if fid in forms and tool in by_tool:
            forms[fid]["title"] = by_tool[tool]


def _fill_custom_forms(catalog: dict[str, dict], choices: dict[str, list[str]], patrol: dict[str, list[str]]) -> None:
    placeholder = (choices.get("SELECT_PLACEHOLDER") or ["-- حدد الخيار بدقة --"])[0]
    if "min_patrol_breakdown" in catalog:
        catalog["min_patrol_breakdown"]["fields"] = _patrol_fields(patrol, placeholder)
        catalog["min_patrol_breakdown"]["officer_only"] = True
    if "decl_review_visit" in catalog:
        catalog["decl_review_visit"]["fields"] = _review_fields(
            choices.get("REVIEW_ACCIDENT_ROLES") or [placeholder],
            choices.get("REVIEW_ACCIDENT_REASONS") or [],
            choices,
            placeholder,
        )
        catalog["decl_review_visit"]["review"] = True
    if "letter_body_release" in catalog and not catalog["letter_body_release"]["fields"]:
        catalog["letter_body_release"]["fields"] = [
            {"key": "incident_no", "label": "رقم الحادث", "type": "text"},
            {"key": "incident_loc", "label": "موقع الحادث", "type": "text"},
            {"key": "hospital_pick", "label": "المستشفى المودع به الجثمان", "type": "select", "options": [placeholder, "مستشفى العارضة العام", "مستشفى صامطة العام", "مستشفى أبو عريش العام", "مستشفى الملك فهد المركزي بجازان", "مستشفى آخر (تحديد يدوي)"]},
            {"key": "hospital_manual", "label": "اسم المستشفى اليدوي", "type": "text", "visible_if": {"key": "hospital_pick", "contains_any": ["مستشفى آخر"]}},
            {"key": "deceased_name", "label": "اسم المتوفى", "type": "text"},
            {"key": "deceased_id", "label": "هوية المتوفى", "type": "text"},
            {"key": "receiver_name", "label": "اسم المستلم", "type": "text"},
            {"key": "receiver_id", "label": "هوية المستلم", "type": "text"},
            {"key": "delivery_basis", "label": "مسوغ التسليم", "type": "select", "options": [placeholder, "طلب ذوي المتوفى بعد استكمال الإجراءات", "صدور توجيه النيابة العامة بالموافقة على تسليم الجثمان"]},
            {"key": "pros_letter_no", "label": "رقم خطاب النيابة", "type": "text", "visible_if": {"key": "delivery_basis", "contains_any": ["النيابة"]}},
            {"key": "receiver_capacity", "label": "صفة المستلم", "type": "select", "options": [placeholder, "قريب المتوفى", "وكيل شرعي بموجب وكالة رسمية سارية", "مفوض رسمي بموجب تفويض معتمد"]},
            {"key": "wakala_no", "label": "رقم الوكالة وتاريخها", "type": "text", "visible_if": {"key": "receiver_capacity", "contains_any": ["وكيل شرعي"]}},
            {"key": "tafwid_no", "label": "رقم التفويض وجهة صدوره", "type": "text", "visible_if": {"key": "receiver_capacity", "contains_any": ["مفوض رسمي"]}},
        ]
    if "decl_settlement" in catalog:
        for field in catalog["decl_settlement"]["fields"]:
            if field.get("key") == "party_count":
                field["options"] = ["طرف واحد (1)", "طرفان (2)", "ثلاثة أطراف (3)", "أربعة أطراف (4)", "خمسة أطراف (5)"]
    officer_only_ids = {"min_inspection", "min_seizure", "min_wrong_viol", "min_incident", "min_patrol_breakdown", "abu_arish_impound"}
    for fid, form in catalog.items():
        if fid in officer_only_ids or str(form.get("category") or "") == "السير":
            if fid not in {"decl_review_visit", "sair_review_decl"}:
                form["officer_only"] = fid.startswith("sair_") or fid in officer_only_ids
        if fid.startswith("min_") or fid == "abu_arish_impound":
            form["officer_only"] = True
        if form.get("category") == "تكميل":
            form["officer_only"] = True
            if not form.get("fields"):
                form["fields"] = [
                    {"key": "incident_loc", "label": "نطاق التكميل / الموقع", "type": "text"},
                    {"key": "facts_detail", "label": "بيان التكميل الميداني", "type": "textarea"},
                ]


def build_payload() -> dict:
    logos = _logo_payload()
    choices = _choice_lists()
    patrol = _patrol_options()
    sair_src = _read("sair_field_forms.py")
    catalog = _load_traffic_forms()
    _fill_custom_forms(catalog, choices, patrol)
    catalog.update(_load_takmeel_forms())
    sair_forms = _sair_form_defs(choices, patrol)
    _apply_sair_titles(sair_forms, _sair_tools(sair_src))
    catalog.update(sair_forms)
    decl_n = sum(1 for f in catalog.values() if f.get("gate") == "acc" and f.get("category") == "إقرار")
    min_n = sum(1 for f in catalog.values() if f.get("gate") == "acc" and f.get("category") == "محضر")
    med_n = sum(1 for f in catalog.values() if f.get("gate") == "acc" and f.get("category") == "إحالة طبية")
    tak_n = sum(1 for f in catalog.values() if f.get("gate") == "acc" and f.get("category") == "تكميل")
    return {
        **logos,
        "placeholder": (choices.get("SELECT_PLACEHOLDER") or ["-- حدد الخيار بدقة --"])[0],
        "multi_placeholder": "حدد السبب أو المخالفة بدقة",
        "joiner": " ، بالإضافة إلى ",
        "auth_modes": _auth_modes(sair_src),
        "sair_tools": _sair_tools(sair_src),
        "forms": catalog,
        "cat_labels": {
            "إقرار": f"✍️ الإقرارات الميدانية ({decl_n})",
            "محضر": f"🚓 المحاضر النظامية ({min_n})",
            "إحالة طبية": f"🚑 الطبية والجنائية ({med_n})",
            "تكميل": f"📊 التكميل ({tak_n})",
        },
        "party_ordinals": ["", "الأول", "الثاني", "الثالث", "الرابع", "الخامس"],
        "absent_tokens": [
            "ضبط المركبة دون قائد",
            "هروب القائد قبل الضبط",
            "هروب القائد من موقع الضبط",
            "مركبة متوقفة دون سائق",
            "طرف هارب أو مجهول",
        ],
    }


HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
  <title>منظومة ميدان الخفر</title>
  <style>
    @font-face { font-family: Cairo; src: url("fonts/cairo.ttf") format("truetype"); font-weight: 400 800; }
    :root { --green:#0B5D3B; --gold:#C5A059; --navy:#1E3A5F; --bg:#F4F7F5; --ink:#0F172A; --card:#FFFFFF; --line:#D6DED8; }
    * { box-sizing: border-box; }
    html, body { margin:0; padding:0; background:#F4F7F5; color:var(--ink); font-family:Cairo, Tahoma, sans-serif; direction:rtl; }
    .khafar-top-header { background:linear-gradient(135deg,#0E6E45 0%,#0B5D3B 58%,#07442B 100%); border-bottom:2px solid #C5A059; color:#fff; padding:13px 16px; box-shadow:0 6px 18px rgba(6,78,59,.18); }
    .header-brand-inline { display:flex; align-items:center; gap:12px; }
    .logo-frame { width:64px; height:64px; border-radius:12px; overflow:hidden; background:#fff; display:flex; align-items:center; justify-content:center; flex:0 0 64px; }
    .logo-frame img { width:100%; height:100%; object-fit:contain; }
    .official-line-1, .official-line-2, .header-ui-title { color:#fff; font-weight:800; line-height:1.45; }
    .official-line-1 { font-size:14px; }
    .official-line-2 { font-size:13px; color:#F5D77F; }
    .header-ui-title { font-size:18px; margin-top:2px; }
    .compact-status-bar { display:flex; flex-wrap:wrap; gap:6px; padding:8px 12px; background:#fff; border-bottom:1px solid var(--line); }
    .status-chip { background:#ECFDF5; color:#064E3B; border:1px solid #A7F3D0; border-radius:999px; padding:4px 10px; font-size:12px; font-weight:800; }
    .status-chip.gold { background:#FFFBEB; border-color:#C5A059; color:#1E3A5F; }
    .wrap { padding:12px; max-width:980px; margin:0 auto 24px; }
    .nav-tabs, .cat-tabs, .mode-row, .gates { display:flex; gap:8px; flex-wrap:wrap; }
    .nav-tabs { margin:10px 0; }
    button, .btn { appearance:none; border:0; border-radius:12px; padding:10px 12px; font-family:inherit; font-weight:800; cursor:pointer; font-size:14px; }
    .nav-tabs button, .cat-tabs button { flex:1; min-width:120px; background:#fff; color:#064E3B; border:1.5px solid #CBD5E1; box-shadow:0 2px 6px rgba(15,23,42,.05); }
    .nav-tabs button.active, .cat-tabs button.active { background:linear-gradient(135deg,#0E6E45,#0B5D3B); color:#fff; border-color:#C5A059; box-shadow:0 4px 12px rgba(11,93,59,.2); }
    .btn-gold { background:var(--gold); color:#1E3A5F; }
    .btn-navy { background:var(--navy); color:#fff; }
    .btn-green { background:var(--green); color:#fff; }
    .btn-ghost { background:#fff; color:var(--green); border:1.5px solid var(--green); }
    .btn-danger { background:#9F1239; color:#fff; }
    .gates { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
    .gate, .card, .form-item-card { background:#fff; border:1.5px solid var(--line); border-radius:14px; padding:12px; }
    .gate { text-align:center; border:1.5px solid #C5A059; border-top:4px solid #0B5D3B; box-shadow:0 8px 18px rgba(11,93,59,.1); }
    .gate h2, .khafar-field-gates-title { margin:0 0 8px; color:var(--green); font-size:18px; font-weight:800; }
    .form-item-card { width:100%; text-align:right; margin-bottom:8px; border-right:5px solid #047857; }
    .form-item-card strong { display:block; color:#064E3B; }
    .hint { color:#475569; font-size:12.5px; font-weight:700; }
    label { display:block; font-weight:800; color:#064E3B; margin:8px 0 4px; font-size:13.5px; }
    input, select, textarea { width:100%; border:1.5px solid #CBD5E1; border-radius:10px; padding:10px; font-family:inherit; font-size:15px; background:#fff; color:#111827; direction:rtl; text-align:right; }
    textarea { min-height:84px; }
    .multi { display:grid; gap:6px; background:#fff; border:1.5px solid #CBD5E1; border-radius:10px; padding:8px; direction:rtl; text-align:right; }
    .multi label { font-weight:700; margin:0; display:flex; flex-direction:row; gap:8px; align-items:flex-start; direction:rtl; text-align:right; justify-content:flex-start; }
    .multi label input { width:auto; flex:0 0 auto; margin-top:3px; }
    .multi label span { flex:1 1 auto; text-align:right; }
    .photos { display:grid; grid-template-columns:repeat(3,1fr); gap:6px; }
    .photos .ph { background:#F8FAFC; border:1px dashed #94A3B8; min-height:78px; border-radius:8px; overflow:hidden; position:relative; }
    .photos img { width:100%; height:78px; object-fit:cover; display:block; }
    .photos .rot { position:absolute; bottom:4px; left:4px; padding:2px 6px; font-size:11px; }
    canvas.sig { width:100%; height:140px; background:#fff; border:1.5px solid var(--navy); border-radius:10px; touch-action:none; }
    .fp-status { background:#ECFDF5; color:#065F46; border:1px solid #A7F3D0; border-radius:10px; padding:8px; font-weight:800; margin:8px 0; }
    .fp-status.warn { background:#FFF7ED; color:#9A3412; border-color:#FDBA74; }
    .fp-badge { background:#ECFDF5; color:#065F46; border:1px solid #6EE7B7; border-radius:10px; padding:8px; font-weight:800; margin:8px 0; text-align:center; }
    .auth-grid { display:flex; flex-direction:column; gap:8px; width:100%; }
    .auth-grid label { display:flex; justify-content:space-between; align-items:center; width:100%; box-sizing:border-box; gap:12px; margin:0; padding:10px 12px; border:1.5px solid var(--line); border-radius:12px; background:#fff; font-weight:700; white-space:nowrap; }
    .auth-grid label span { flex:1 1 auto; text-align:right; white-space:nowrap; overflow:visible; }
    .auth-grid label input { width:auto; flex:0 0 auto; }
    .hidden { display:none !important; }
    .kh-toast { position:fixed; bottom:18px; left:12px; right:12px; z-index:50; background:#064E3B; color:#fff; border:1.5px solid #C5A059; border-radius:12px; padding:12px 14px; font-weight:800; box-shadow:0 10px 24px rgba(6,78,59,.25); }
    .kh-toast.warn { background:#9A3412; }
    .saved-item { display:flex; justify-content:space-between; gap:8px; align-items:center; border-bottom:1px solid var(--line); padding:8px 0; }
    .preview-wrap { overflow:auto; background:#E5E7EB; padding:8px; border-radius:12px; }
    .a4-sheet { width:794px; min-height:1123px; margin:0 auto; background:#fff; color:#111827; padding:22px 26px; border:2.5px solid #064E3B; outline:1.2px solid #D4AF37; outline-offset:-6px; }
    table.hdr-tbl { width:100%; table-layout:fixed; border-collapse:collapse; border-bottom:2.5px solid #064E3B; margin-bottom:10px; }
    table.hdr-tbl td { vertical-align:middle; padding:4px; }
    .hdr-right { width:32%; text-align:center; font-weight:800; color:#064E3B; font-size:12.4px; line-height:1.48; }
    .hdr-center { width:40%; text-align:center; }
    .hdr-left { width:28%; text-align:right; font-size:12px; line-height:1.55; font-weight:700; }
    .hdr-logo { width:72px; height:72px; object-fit:contain; }
    .doc-badge { display:inline-block; background:#064E3B; color:#fff; border-radius:8px; padding:4px 10px; font-weight:800; }
    .kv { width:100%; border-collapse:collapse; margin:8px 0; }
    .kv th, .kv td { border:1px solid #CBD5E1; padding:6px; text-align:right; font-size:13px; }
    .kv th { width:32%; background:#F4F7F5; color:#064E3B; }
    .sig-row { display:flex; justify-content:space-between; gap:12px; margin-top:16px; flex-wrap:wrap; }
    .sig-box { flex:1; min-width:140px; border:1px solid #CBD5E1; min-height:110px; padding:8px; text-align:center; }
    .sig-box img { max-width:100%; max-height:80px; }
    .photo-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:6px; margin-top:8px; }
    .photo-grid img { width:100%; height:92px; object-fit:cover; border:1px solid #9CA3AF; }
    @media screen and (max-width:720px) {
      .multi, .multi label { direction:rtl; text-align:right; }
      .multi label { flex-direction:row; justify-content:flex-start; }
      .gates { grid-template-columns:1fr; }
      .a4-sheet { transform:scale(0.46); transform-origin:top right; margin-bottom:-560px; }
    }
  </style>
</head>
<body>
  <div class="khafar-top-header no-print">
    <div class="header-brand-inline">
      <div class="logo-frame"><img id="hdrLogo" alt="شعار الأمن العام" /></div>
      <div class="header-text-stack">
        <div class="official-line-1">المملكة العربية السعودية — وزارة الداخلية</div>
        <div class="official-line-2">الأمن العام • مرور منطقة جازان — قسم مرور العارضة</div>
        <div class="header-ui-title">منظومة ميدان الخفر</div>
      </div>
    </div>
  </div>
  <div class="compact-status-bar no-print">
    <span class="status-chip">📵 وضع عدم توفر إنترنت</span>
    <span class="status-chip gold" id="gpsChip">بانتظار رصد الموقع</span>
    <button class="btn-gold" type="button" onclick="switchConnected()">🌐 الوضع المتصل</button>
    <button class="btn-navy" type="button" onclick="captureGps()">📍 تحديث موقعي</button>
  </div>
  <div id="toast" class="kh-toast hidden"></div>
  <div class="wrap">
    <div class="nav-tabs no-print">
      <button id="tabForms" class="active" type="button" onclick="showHome()">📋 النماذج</button>
      <button id="tabArch" type="button" onclick="showSaved()">📁 الأرشيف</button>
      <button id="tabStats" type="button" onclick="showStats()">📊 الإحصائيات</button>
      <button id="tabSet" type="button" onclick="showSettings()">⚙️ الإعدادات</button>
    </div>

    <div id="homePanel">
      <div class="khafar-field-gates-title">اختر الوحدة</div>
      <div class="gates">
        <button class="gate" type="button" onclick="openGate('acc')"><h2>🚗 وحدة الحوادث</h2><div class="hint">الإقرارات والمحاضر والإحالات الطبية والتكميل</div></button>
        <button class="gate" type="button" onclick="openGate('sair')"><h2>🚦 وحدة السير</h2><div class="hint">قبض وحجز وضبط وهروب ومراجعة</div></button>
      </div>
    </div>

    <div id="gatePanel" class="hidden">
      <button class="btn-ghost no-print" type="button" onclick="showHome()">↩️ رجوع إلى البوابتين</button>
      <div id="gateTitle" class="khafar-field-gates-title"></div>
      <input id="formSearch" class="no-print" type="text" placeholder="🔍 بحث سريع في النماذج (مثال: كفالة، حجز، سموم، مصاب)..." oninput="renderGateForms()" />
      <div id="catTabs" class="cat-tabs no-print"></div>
      <div id="formList"></div>
    </div>

    <div id="formPanel" class="hidden">
      <button class="btn-ghost no-print" type="button" onclick="backToGate()">↩️ العودة للنماذج</button>
      <div id="formTitle" class="card"></div>
      <div id="formFields"></div>
      <div class="card no-print">
        <label>الصور الميدانية (حتى 6)</label>
        <div class="mode-row">
          <button class="btn-green" type="button" onclick="openCam()">📷 الكاميرا</button>
          <button class="btn-ghost" type="button" onclick="document.getElementById('inp_gallery').click()">🖼️ المعرض</button>
        </div>
        <input id="inp_cam" class="hidden" type="file" accept="image/*" capture="environment" />
        <input id="inp_gallery" class="hidden" type="file" accept="image/*" />
        <div id="photoGrid" class="photos"></div>
      </div>
      <div id="sigHost"></div>
      <div class="mode-row no-print">
        <button class="btn-gold" type="button" onclick="previewDoc()">معاينة ورقة A4</button>
        <button class="btn-ghost" type="button" onclick="saveDraft()">حفظ المسودة أوفلاين</button>
        <button class="btn-green" type="button" onclick="saveRecord()">حفظ المحضر أوفلاين</button>
      </div>
    </div>

    <div id="previewPanel" class="hidden">
      <div class="mode-row no-print">
        <button class="btn-ghost" type="button" onclick="closePreview()">إغلاق المعاينة</button>
        <button class="btn-navy" type="button" onclick="printA4()">طباعة / حفظ PDF مقاس A4</button>
      </div>
      <div class="preview-wrap"><div id="a4Sheet" class="a4-sheet"></div></div>
    </div>

    <div id="savedPanel" class="hidden">
      <div class="card">
        <strong>📁 الأرشيف المحلي — محاضر بانتظار المزامنة</strong>
        <p class="hint">تُحفظ المسودات والمحاضر في الجهاز ثم تُعاد صياغتها بالقوالب الرسمية عند عودة الاتصال.</p>
        <div id="savedList"></div>
      </div>
    </div>
    <div id="statsPanel" class="hidden"><div class="card"><strong>📊 الإحصائيات</strong><p class="hint" id="statsText"></p></div></div>
    <div id="settingsPanel" class="hidden"><div class="card"><strong>⚙️ الإعدادات والبصمة</strong><p class="hint">البصمة عبر منفذ الشحن USB Type-C متاحة داخل تطبيق الأندرويد. يمكن حفظ المسودة في أي وقت دون إيقاف العمل الميداني.</p><label>رتبة مستلم الخفر المناوب</label><input id="set_off_rank" type="text" /><label>اسم مستلم الخفر المناوب</label><input id="set_off_name" type="text" /><button class="btn-green" type="button" onclick="saveOfficerSettings()">حفظ اسم ورتبة المناوب</button><p class="hint" id="setOfficerHint"></p></div></div>
  </div>

<script>
window.KHAFAR_OFFLINE = __PAYLOAD__;
(function () {
  var DATA = window.KHAFAR_OFFLINE || {};
  var FORMS = DATA.forms || {};
  var PLACEHOLDER = DATA.placeholder || "-- حدد الخيار بدقة --";
  var JOINER = DATA.joiner || " ، بالإضافة إلى ";
  var AUTH = DATA.auth_modes || [];
  var ORDS = DATA.party_ordinals || ["", "الأول", "الثاني", "الثالث", "الرابع", "الخامس"];
  var ABSENT = DATA.absent_tokens || [];
  var state = { gate:"", cat:"", formId:"", photos:[], gps:"", sigs:{}, auth:{}, pendingPad:"", partyCount:"", editingId:"" };
  var captureBusy = false;
  var capturePollTimer = null;
  var captureInitTimer = null;
  var FP_POLL_MS = 250;
  var FP_CAPTURE_GUARD_MS = 16000;
  var FP_INIT_GUARD_MS = 20000;
  var FP_WAIT_MSG = "🟢 ضع إصبعك على القارئ المضيء...";
  var FP_OK_MSG = "✅ تم توثيق البصمة بنجاح";
  var FP_INK = { r: 13, g: 62, b: 158 };

  function $(id){ return document.getElementById(id); }
  function bridge(){ try { if (window.KhafarAndroid) return window.KhafarAndroid; } catch(e){} return null; }
  function toast(msg, warn){
    var el = $("toast");
    el.textContent = msg;
    el.classList.toggle("warn", !!warn);
    el.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(function(){ el.classList.add("hidden"); }, 3200);
  }
  function nowStamp(){
    var d = new Date();
    function z(n){ return (n<10?"0":"") + n; }
    return d.getFullYear() + "/" + z(d.getMonth()+1) + "/" + z(d.getDate()) + " - " + z(d.getHours()) + ":" + z(d.getMinutes());
  }
  function officialDocNo(){
    var d = new Date();
    function z(n){ return (n<10?"0":"") + n; }
    return String(d.getFullYear()).slice(2) + z(d.getMonth()+1) + z(d.getDate()) + z(d.getHours()) + z(d.getMinutes()) + z(d.getSeconds());
  }
  function hijriApprox(d){
    d = d || new Date();
    var jd = Math.floor((d.getTime()/86400000) + 2440587.5);
    var l = jd - 1948440 + 10632;
    var n = Math.floor((l-1)/10631);
    l = l - 10631*n + 354;
    var j = Math.floor((10985-l)/5316) * Math.floor((50*l)/17719) + Math.floor(l/5670) * Math.floor((43*l)/15238);
    l = l - Math.floor((30-j)/15) * Math.floor((17719*j)/50) - Math.floor(j/16) * Math.floor((15238*j)/43) + 29;
    var m = Math.floor((24*l)/709);
    var day = l - Math.floor((709*m)/24);
    var y = 30*n + j - 30;
    return y + "/" + m + "/" + day;
  }
  function joinOfficial(arr){
    arr = (arr || []).filter(Boolean);
    if (!arr.length) return "";
    if (arr.length === 1) return arr[0];
    return arr.join(JOINER);
  }
  function absentDriver(v){ return ABSENT.indexOf(v) >= 0; }
  function noPlates(v){ return /بدون لوحات|قيادة مركبة بدون لوحات/.test(String(v||"")); }
  function noVehicleRole(role, represented){
    return /مشاة|صاحب منزل متضرر|صاحب محل تجاري متضرر|صاحب ممتلكات ثابتة متضررة|ممثل جهة حكومية متضررة|بدون مركبة/.test(String(role||"") + " " + String(represented||""));
  }
  function partyCountOf(form){
    var raw = String(fieldValue("party_count") || state.partyCount || "");
    var m = raw.match(/[1-5]/);
    if (m) return parseInt(m[0], 10);
    if (form && form.id === "decl_settlement") return 2;
    return 1;
  }
  function needsPartyScaffold(form){
    if (!form || form.officer_only || form.review) return false;
    if (form.gate === "sair") return false;
    if (form.id === "decl_settlement") return true;
    var keys = (form.fields || []).map(function(f){ return f.key; });
    return keys.indexOf("party_count") >= 0 || keys.indexOf("p2_name") >= 0;
  }
  function partyFieldDefs(index){
    var ord = ORDS[index] || String(index);
    var prefix = "p" + index + "_";
    return [
      {key: prefix + "name", label: "اسم الطرف " + ord, type: "text"},
      {key: prefix + "id", label: "هوية الطرف " + ord, type: "text"},
      {key: prefix + "phone", label: "جوال الطرف " + ord, type: "text"},
      {key: prefix + "vehicle", label: "مركبة ولوحة الطرف " + ord, type: "text"},
      {key: prefix + "role", label: "صفة الطرف " + ord, type: "text"}
    ];
  }
  function ensurePartyScaffold(form){
    if (!needsPartyScaffold(form)) return form;
    form.fields = form.fields || [];
    var keys = {};
    form.fields.forEach(function(f){ keys[f.key] = true; });
    if (!keys.party_count) {
      form.fields.unshift({
        key: "party_count",
        label: "عدد الأطراف",
        type: "select",
        options: ["طرف واحد (1)", "طرفان (2)", "ثلاثة أطراف (3)", "أربعة أطراف (4)", "خمسة أطراف (5)"],
        require_choice: true
      });
    } else {
      form.fields.forEach(function(f){
        if (f.key === "party_count") {
          f.options = ["طرف واحد (1)", "طرفان (2)", "ثلاثة أطراف (3)", "أربعة أطراف (4)", "خمسة أطراف (5)"];
        }
      });
    }
    for (var i = 1; i <= 5; i++) {
      partyFieldDefs(i).forEach(function(def){
        if (!keys[def.key] && i > 1) {
          def.visible_if = {key: "party_count", contains_any: ["(" + i + ")", String(i)]};
          if (i === 2) def.visible_if.contains_any = ["(2)","(3)","(4)","(5)","طرفان","ثلاثة","أربعة","خمسة"];
          if (i === 3) def.visible_if.contains_any = ["(3)","(4)","(5)","ثلاثة","أربعة","خمسة"];
          if (i === 4) def.visible_if.contains_any = ["(4)","(5)","أربعة","خمسة"];
          if (i === 5) def.visible_if.contains_any = ["(5)","خمسة"];
          form.fields.push(def);
          keys[def.key] = true;
        }
      });
    }
    return form;
  }
  function setNav(which){
    ["tabForms","tabArch","tabStats","tabSet"].forEach(function(id){ $(id).classList.remove("active"); });
    $(which).classList.add("active");
  }
  function hideAll(){
    ["homePanel","gatePanel","formPanel","previewPanel","savedPanel","statsPanel","settingsPanel"].forEach(function(id){ $(id).classList.add("hidden"); });
  }
  window.showHome = function(){
    state.formId = ""; hideAll(); $("homePanel").classList.remove("hidden"); setNav("tabForms");
  };
  window.openGate = function(gate){
    state.gate = gate; state.cat = gate === "acc" ? "إقرار" : "السير";
    hideAll(); $("gatePanel").classList.remove("hidden"); setNav("tabForms");
    $("gateTitle").textContent = gate === "acc" ? "🚗 وحدة الحوادث" : "🚦 وحدة السير";
    renderGateForms();
  };
  window.backToGate = function(){
    var keepCat = state.cat;
    openGate(state.gate || "acc");
    if (keepCat) { state.cat = keepCat; renderGateForms(); }
  };
  window.showSaved = function(){ hideAll(); $("savedPanel").classList.remove("hidden"); setNav("tabArch"); renderSaved(); };
  window.showStats = function(){
    hideAll(); $("statsPanel").classList.remove("hidden"); setNav("tabStats");
    $("statsText").textContent = "المحاضر المحفوظة محلياً: " + pendingRecords().length;
  };
  function readOfficerSettings(){
    try { return JSON.parse(localStorage.getItem("khafar_offline_officer") || "{}") || {}; } catch(e){ return {}; }
  }
  function applyOfficerSettingsToForm(){
    var saved = readOfficerSettings();
    if ($("f_off_rank") && saved.rank) $("f_off_rank").value = saved.rank;
    if ($("f_off_name") && saved.name) $("f_off_name").value = saved.name;
  }
  window.saveOfficerSettings = function(){
    var rank = ($("set_off_rank") && $("set_off_rank").value) || "";
    var name = ($("set_off_name") && $("set_off_name").value) || "";
    try { localStorage.setItem("khafar_offline_officer", JSON.stringify({rank: rank, name: name})); } catch(e){}
    if ($("setOfficerHint")) $("setOfficerHint").textContent = "حُفظ اسم ورتبة المناوب على هذا الجهاز.";
  };
  window.showSettings = function(){
    hideAll(); $("settingsPanel").classList.remove("hidden"); setNav("tabSet");
    var saved = readOfficerSettings();
    if ($("set_off_rank")) $("set_off_rank").value = saved.rank || "";
    if ($("set_off_name")) $("set_off_name").value = saved.name || "";
  };
  window.closePreview = function(){ $("previewPanel").classList.add("hidden"); if (state.formId) $("formPanel").classList.remove("hidden"); };

  function renderGateForms(){
    var q = String(($("formSearch") && $("formSearch").value) || "").trim();
    var tabs = $("catTabs");
    tabs.innerHTML = "";
    if (state.gate === "acc") {
      var labels = DATA.cat_labels || {};
      [["إقرار", labels["إقرار"] || "✍️ الإقرارات الميدانية"],["محضر", labels["محضر"] || "🚓 المحاضر النظامية"],["إحالة طبية", labels["إحالة طبية"] || "🚑 الطبية والجنائية"],["تكميل", labels["تكميل"] || "📊 التكميل"]].forEach(function(pair){
        var b = document.createElement("button");
        b.type = "button"; b.textContent = pair[1];
        if (state.cat === pair[0]) b.className = "active";
        b.onclick = function(){ state.cat = pair[0]; renderGateForms(); };
        tabs.appendChild(b);
      });
    }
    var html = "";
    Object.keys(FORMS).forEach(function(id){
      var f = FORMS[id];
      if (state.gate === "acc" && f.gate !== "acc") return;
      if (state.gate === "sair" && f.gate !== "sair") return;
      if (state.gate === "acc" && !q && f.category !== state.cat) return;
      if (q && (f.title + " " + f.subtitle).indexOf(q) < 0) return;
      html += '<button class="form-item-card" type="button" onclick="openForm(\'' + id + '\')"><strong>' + (f.icon||"") + " " + f.title + '</strong><span class="hint">' + (f.subtitle||"") + "</span></button>";
    });
    $("formList").innerHTML = html || "<p class='hint'>لا توجد نماذج مطابقة.</p>";
  }

  window.openForm = function(id){
    state.formId = id; state.photos = []; state.sigs = {}; state.auth = {};
    state.partyCount = ""; state.editingId = "";
    var form = ensurePartyScaffold(FORMS[id]);
    FORMS[id] = form;
    hideAll(); $("formPanel").classList.remove("hidden");
    $("formTitle").innerHTML = "<strong>" + (form.icon||"") + " " + form.title + "</strong><div class='hint'>" + (form.subtitle||"") + "</div>";
    renderFields(form);
    renderPhotos();
    renderSignatures(form);
  };

  function condMatch(rule, values){
    if (!rule) return true;
    if (rule.all) return rule.all.every(function(r){ return condMatch(r, values); });
    if (rule.any) return rule.any.some(function(r){ return condMatch(r, values); });
    var cur = values[rule.key];
    if (rule.min_count) {
      var n = parseInt(String(cur||"1").replace(/[^\d]/g,""), 10) || 1;
      return n >= Number(rule.min_count);
    }
    var hay = Array.isArray(cur) ? cur.join(" ") : String(cur||"");
    if (rule.contains_any) return rule.contains_any.some(function(tok){ return hay.indexOf(tok) >= 0; });
    if (rule.val) return hay.indexOf(rule.val) >= 0;
    return true;
  }
  function currentValues(){
    var form = FORMS[state.formId] || {fields:[]};
    var out = {};
    (form.fields || []).forEach(function(f){ out[f.key] = fieldValue(f.key); });
    return out;
  }
  function renderFields(form){
    var box = $("formFields");
    box.innerHTML = "";
    (form.fields || []).forEach(function(f){
      var wrap = document.createElement("div");
      wrap.className = "card";
      wrap.setAttribute("data-key", f.key);
      var lab = document.createElement("label"); lab.textContent = f.label; wrap.appendChild(lab);
      if (f.type === "textarea") {
        var ta = document.createElement("textarea"); ta.id = "f_" + f.key; ta.addEventListener("input", refreshConditional); wrap.appendChild(ta);
      } else if (f.type === "select") {
        var sel = document.createElement("select"); sel.id = "f_" + f.key;
        var opts = (f.options && f.options.length) ? f.options.slice() : [PLACEHOLDER];
        if (opts[0] !== PLACEHOLDER && f.require_choice) opts.unshift(PLACEHOLDER);
        opts.forEach(function(opt){ var o = document.createElement("option"); o.value = opt; o.textContent = opt; sel.appendChild(o); });
        sel.addEventListener("change", function(){ refreshConditional(); renderSignatures(form); });
        if (f.key === "party_count") {
          sel.addEventListener("change", function(){ state.partyCount = sel.value; refreshConditional(); renderSignatures(form); });
        }
        wrap.appendChild(sel);
      } else if (f.type === "multiselect" || f.type === "multi") {
        var multi = document.createElement("div"); multi.className = "multi"; multi.id = "f_" + f.key;
        (f.options || []).forEach(function(opt){
          var row = document.createElement("label");
          row.innerHTML = '<input type="checkbox" value="' + String(opt).replace(/"/g,"") + '" /> <span>' + opt + "</span>";
          multi.appendChild(row);
        });
        wrap.appendChild(multi);
        var hint = document.createElement("div"); hint.className = "hint"; hint.textContent = DATA.multi_placeholder; wrap.appendChild(hint);
      } else {
        var inp = document.createElement("input"); inp.id = "f_" + f.key; inp.type = "text";
        if (f.placeholder) inp.placeholder = f.placeholder;
        inp.addEventListener("input", refreshConditional); wrap.appendChild(inp);
      }
      box.appendChild(wrap);
    });
    var off = document.createElement("div");
    off.className = "card";
    off.innerHTML = '<label>رتبة رجل المرور</label><input id="f_off_rank" type="text" value="رقيب" /><label>اسم رجل المرور</label><input id="f_off_name" type="text" />';
    box.appendChild(off);
    applyOfficerSettingsToForm();
    refreshConditional();
  }
  function fieldValue(key){
    var form = FORMS[state.formId] || {fields:[]};
    var def = (form.fields || []).filter(function(f){ return f.key === key; })[0];
    if (def && (def.type === "multiselect" || def.type === "multi")) {
      var box = $("f_" + key); if (!box) return [];
      return Array.prototype.map.call(box.querySelectorAll("input:checked"), function(n){ return n.value; });
    }
    var el = $("f_" + key);
    return el ? String(el.value || "").trim() : "";
  }
  function refreshConditional(){
    var form = FORMS[state.formId]; if (!form) return;
    var values = currentValues();
    var driver = values.driver_status;
    var plateSt = values.vehicle_plate_status;
    (form.fields || []).forEach(function(f){
      var wrap = document.querySelector('[data-key="' + f.key + '"]'); if (!wrap) return;
      var hide = false;
      var partyMatch = String(f.key || "").match(/^p([1-5])_/);
      if (partyMatch) {
        hide = partyCountOf(form) < parseInt(partyMatch[1], 10);
      } else {
        if (f.visible_if && !condMatch(f.visible_if, values)) hide = true;
        if (f.show_if && !condMatch(f.show_if, values)) hide = true;
        if (f.hide_if && condMatch(f.hide_if, values)) hide = true;
        if (f.ui_hide_if && condMatch(f.ui_hide_if, values)) hide = true;
      }
      if ((f.key === "party_name" || f.key === "party_id" || f.key === "party_phone" || f.key === "driver_license_status") && absentDriver(driver)) hide = true;
      if ((f.key === "vehicle_plate_status" || f.key === "plate_no" || f.key === "driver_license_status") && noVehicleRole(values.role, values.represented_nature)) hide = true;
      if (f.key === "asset_desc" && !noVehicleRole(values.role, values.represented_nature) && form.review) hide = true;
      wrap.classList.toggle("hidden", hide);
    });
    var plateEl = $("f_plate_no");
    if (plateEl && noPlates(plateSt)) { plateEl.value = "بدون لوحات"; plateEl.disabled = true; }
    else if (plateEl) plateEl.disabled = false;
  }
  function collectFields(){
    var form = FORMS[state.formId];
    var out = {};
    (form.fields || []).forEach(function(f){ out[f.key] = fieldValue(f.key); });
    out.off_rank = ($("f_off_rank") && $("f_off_rank").value) || "";
    out.off_name = ($("f_off_name") && $("f_off_name").value) || "";
    out.officer_rank = out.off_rank;
    out.officer_name = out.off_name;
    out.sair_officer_rank = out.off_rank;
    out.sair_officer_name = out.off_name;
    if (noPlates(out.vehicle_plate_status)) out.plate_no = "بدون لوحات";
    if (absentDriver(out.driver_status)) {
      var fill = out.driver_status === "مركبة متوقفة دون سائق" ? "لا ينطبق (مركبة متوقفة دون سائق)" : (String(out.driver_status).indexOf("هروب") >= 0 ? "غير معروف (هروب من الموقع)" : "غير متوفر (ضبط المركبة دون قائد)");
      out.party_name = fill; out.party_id = fill; out.driver_name = fill; out.driver_id = fill;
    }
    Object.keys(out).forEach(function(k){ if (Array.isArray(out[k])) out[k] = joinOfficial(out[k]); });
    return out;
  }
  function escapeHtml(s){
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }
  function firstFilled(fields, keys){
    fields = fields || {};
    for (var i = 0; i < keys.length; i++) {
      var val = fields[keys[i]];
      if (Array.isArray(val)) val = joinOfficial(val);
      val = String(val == null ? "" : val).trim();
      if (val) return val;
    }
    return "";
  }
  function fillFormFields(fields){
    fields = fields || {};
    Object.keys(fields).forEach(function(key){
      var el = $("f_" + key);
      var val = fields[key];
      if (!el) return;
      if (el.classList && el.classList.contains("multi")) {
        var wanted = Array.isArray(val) ? val : String(val || "").split(JOINER);
        Array.prototype.forEach.call(el.querySelectorAll("input[type=checkbox]"), function(box){
          box.checked = wanted.indexOf(box.value) >= 0;
        });
        return;
      }
      if (Array.isArray(val)) val = joinOfficial(val);
      el.value = val == null ? "" : String(val);
    });
    if ($("f_off_rank") && (fields.off_rank || fields.officer_rank || fields.sair_officer_rank)) {
      $("f_off_rank").value = fields.off_rank || fields.officer_rank || fields.sair_officer_rank;
    }
    if ($("f_off_name") && (fields.off_name || fields.officer_name || fields.sair_officer_name)) {
      $("f_off_name").value = fields.off_name || fields.officer_name || fields.sair_officer_name;
    }
    if (fields.party_count) state.partyCount = String(fields.party_count);
    refreshConditional();
  }

  function signerList(form){
    var list = [];
    if (!form.officer_only) {
      var n = partyCountOf(form);
      if (form.review) n = 1;
      for (var i = 1; i <= n; i++) {
        list.push({ pad: "p" + i, title: form.review ? "توقيع الشخص المُقِر بالمراجعة" : ("توقيع الطرف " + (ORDS[i] || i)) });
      }
    }
    list.push({ pad: "officer", title: "توقيع رجل المرور" });
    return list;
  }
  function renderSignatures(form){
    var host = $("sigHost");
    host.innerHTML = "";
    signerList(form).forEach(function(sig){
      var card = document.createElement("div");
      card.className = "card no-print";
      card.innerHTML = "<label>" + sig.title + "</label><div class='auth-grid' id='auth_" + sig.pad + "'></div><div id='padwrap_" + sig.pad + "'></div>";
      host.appendChild(card);
      var grid = card.querySelector("#auth_" + sig.pad);
      AUTH.forEach(function(mode, idx){
        var lab = document.createElement("label");
        lab.innerHTML = '<input type="radio" name="auth_' + sig.pad + '" value="' + mode.replace(/"/g,"") + '" ' + (idx===0?"checked":"") + " /> <span>" + mode + "</span>";
        lab.querySelector("input").addEventListener("change", function(){ state.auth[sig.pad] = mode; paintPad(sig.pad); });
        grid.appendChild(lab);
      });
      state.auth[sig.pad] = state.auth[sig.pad] || AUTH[0];
      paintPad(sig.pad);
    });
  }
  function paintPad(pad){
    var wrap = $("padwrap_" + pad); if (!wrap) return;
    var mode = state.auth[pad] || AUTH[0];
    wrap.innerHTML = "";
    if (mode.indexOf("ورقي") >= 0) {
      wrap.innerHTML = "<p class='hint'>تُترك خانة التوقيع فارغة ليُوقَّع بالقلم بعد الطباعة.</p>";
      state.sigs[pad] = "";
      return;
    }
    if (mode.indexOf("صورة") >= 0) {
      wrap.innerHTML = '<input type="file" accept="image/*" id="up_' + pad + '" />';
      $("up_" + pad).addEventListener("change", function(ev){
        var file = ev.target.files && ev.target.files[0]; if (!file) return;
        var reader = new FileReader();
        reader.onload = function(){ state.sigs[pad] = String(reader.result||""); toast("تم إرفاق صورة التوقيع."); };
        reader.readAsDataURL(file);
      });
      return;
    }
    if (mode.indexOf("بصمة") >= 0) {
      wrap.innerHTML = '<div class="fp-status hidden" id="fpst_' + pad + '"></div>'
        + '<canvas class="sig" id="cv_' + pad + '"></canvas>'
        + '<div class="fp-badge hidden" id="fpok_' + pad + '">' + FP_OK_MSG + '</div>'
        + '<div class="mode-row">'
        + '<button class="btn-navy" type="button" id="fpbtn_' + pad + '" onclick="captureFp(\'' + pad + '\')">التقاط البصمة عبر USB Type-C</button>'
        + '<button class="btn-ghost" type="button" onclick="clearPad(\'' + pad + '\')">مسح البصمة</button>'
        + '</div>';
      setupFpPad("cv_" + pad);
      if (state.sigs[pad]) drawFingerprintOnPad(pad, state.sigs[pad], true);
      return;
    }
    wrap.innerHTML = '<canvas class="sig" id="cv_' + pad + '"></canvas><div class="mode-row"><button class="btn-ghost" type="button" onclick="clearPad(\'' + pad + '\')">مسح التوقيع</button></div>';
    setupPad("cv_" + pad, pad);
    if (state.sigs[pad]) {
      var restored = new Image();
      restored.onload = function(){
        var canvas = $("cv_" + pad); if (!canvas) return;
        canvas.getContext("2d").drawImage(restored, 0, 0, canvas.width, canvas.height);
      };
      restored.src = state.sigs[pad];
    }
  }
  function setupPad(id, pad){
    var canvas = $(id); if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var r = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(r.width)); canvas.height = 140;
    ctx.fillStyle = "#fff"; ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.strokeStyle = "#0D47A1"; ctx.lineWidth = 2; ctx.lineCap = "round";
    var drawing = false;
    function pos(ev){ var b = canvas.getBoundingClientRect(); var t = ev.touches ? ev.touches[0] : ev; return { x:(t.clientX-b.left)*(canvas.width/b.width), y:(t.clientY-b.top)*(canvas.height/b.height) }; }
    function start(ev){ drawing = true; var p = pos(ev); ctx.beginPath(); ctx.moveTo(p.x,p.y); ev.preventDefault(); }
    function move(ev){ if (!drawing) return; var p = pos(ev); ctx.lineTo(p.x,p.y); ctx.stroke(); ev.preventDefault(); }
    function end(){ if (!drawing) return; drawing = false; state.sigs[pad] = canvas.toDataURL("image/png"); }
    canvas.onmousedown = start; canvas.onmousemove = move; canvas.onmouseup = end; canvas.onmouseleave = end;
    canvas.ontouchstart = start; canvas.ontouchmove = move; canvas.ontouchend = end;
  }
  window.clearPad = function(pad){ state.sigs[pad] = ""; paintPad(pad); };
  function parseJson(raw){
    try { return typeof raw === "string" ? JSON.parse(raw) : raw; } catch(e){ return null; }
  }
  function imageDataUrl(raw){
    var s = String(raw || "").replace(/\s+/g, "");
    if (!s) return "";
    if (s.indexOf("data:image/") === 0) return s;
    if (s.indexOf("iVBOR") === 0) return "data:image/png;base64," + s;
    return "data:image/bmp;base64," + s;
  }
  function statusKey(payload){
    return String((payload && payload.status) || "").toUpperCase();
  }
  function javaStatusMessage(payload, fallback){
    var message = payload && payload.message ? String(payload.message) : "";
    if (!message) return fallback || "تعذر التقاط البصمة.";
    return message;
  }
  function fpStatusEl(pad){ return $("fpst_" + pad); }
  function fpBadgeEl(pad){ return $("fpok_" + pad); }
  function fpButtonEl(pad){ return $("fpbtn_" + pad); }
  function setFpStatus(pad, text, warn){
    var el = fpStatusEl(pad);
    if (!el) return;
    if (!text) { el.classList.add("hidden"); el.textContent = ""; return; }
    el.textContent = text;
    el.classList.toggle("warn", !!warn);
    el.classList.remove("hidden");
  }
  function setFpBadge(pad, on){
    var el = fpBadgeEl(pad);
    if (!el) return;
    el.classList.toggle("hidden", !on);
  }
  function setFpBusy(pad, busy){
    var btn = fpButtonEl(pad);
    if (btn) btn.disabled = !!busy;
  }
  function clearCaptureTimers(){
    if (capturePollTimer) { clearTimeout(capturePollTimer); capturePollTimer = null; }
    if (captureInitTimer) { clearTimeout(captureInitTimer); captureInitTimer = null; }
  }
  function finishCaptureUi(pad, message, warn){
    captureBusy = false;
    clearCaptureTimers();
    setFpBusy(pad, false);
    if (state.sigs[pad]) {
      setFpStatus(pad, "");
      setFpBadge(pad, true);
      return;
    }
    if (message) setFpStatus(pad, message, warn !== false);
  }
  function setupFpPad(id){
    var canvas = $(id); if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var r = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(r.width || 300));
    canvas.height = 140;
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }
  function fingerprintPixelLum(r, g, b){ return (r * 77 + g * 150 + b * 29) >> 8; }
  function fingerprintIsGlassGap(r, g, b, a){
    if (a < 26) return true;
    var lum = fingerprintPixelLum(r, g, b);
    if (lum >= 242) return true;
    var mn = Math.min(r, g, b);
    var mx = Math.max(r, g, b);
    return mn >= 236 && (mx - mn) <= 18;
  }
  function enhanceFingerprintInk(pix){
    if (!pix || !pix.data || !pix.data.length) return pix;
    var data = pix.data;
    var densities = [];
    var i;
    for (i = 0; i < data.length; i += 4) {
      var r = data[i], g = data[i + 1], b = data[i + 2], a = data[i + 3];
      if (fingerprintIsGlassGap(r, g, b, a)) continue;
      densities.push((a / 255) * (255 - fingerprintPixelLum(r, g, b)));
    }
    if (!densities.length) return pix;
    densities.sort(function(x, y){ return x - y; });
    var peak = 95;
    var p90 = densities[Math.max(0, Math.min(densities.length - 1, Math.round(0.90 * (densities.length - 1))))];
    if (p90 > peak) peak = p90;
    if (!(peak > 0)) peak = 95;
    for (i = 0; i < data.length; i += 4) {
      var rr = data[i], gg = data[i + 1], bb = data[i + 2], aa = data[i + 3];
      if (fingerprintIsGlassGap(rr, gg, bb, aa)) {
        data[i] = 0; data[i + 1] = 0; data[i + 2] = 0; data[i + 3] = 0;
        continue;
      }
      var density = (aa / 255) * (255 - fingerprintPixelLum(rr, gg, bb));
      var normalized = Math.min(1, Math.max(0, density / peak));
      var boosted = Math.pow(normalized, 0.68) * 255;
      data[i] = FP_INK.r;
      data[i + 1] = FP_INK.g;
      data[i + 2] = FP_INK.b;
      data[i + 3] = Math.max(0, Math.min(255, Math.round(boosted)));
    }
    return pix;
  }
  function blueInkFingerprint(url, done){
    if (!url) { done(url); return; }
    var img = new Image();
    img.onload = function(){
      try {
        var w = Math.max(1, img.naturalWidth || img.width || 1);
        var h = Math.max(1, img.naturalHeight || img.height || 1);
        var off = document.createElement("canvas");
        off.width = w; off.height = h;
        var octx = off.getContext("2d", { willReadFrequently: true, alpha: true });
        octx.drawImage(img, 0, 0, w, h);
        var pix = octx.getImageData(0, 0, w, h);
        enhanceFingerprintInk(pix);
        octx.putImageData(pix, 0, 0);
        done(off.toDataURL("image/png"));
      } catch (eInk) {
        done(url);
      }
    };
    img.onerror = function(){ done(url); };
    img.src = url;
  }
  function drawFingerprintOnPad(pad, url, keepStored){
    var canvas = $("cv_" + pad);
    if (!canvas || !url) return;
    setupFpPad("cv_" + pad);
    var ctx = canvas.getContext("2d");
    var img = new Image();
    img.onload = function(){
      var sizeW = img.naturalWidth || img.width || 1;
      var sizeH = img.naturalHeight || img.height || 1;
      var fit = Math.min(canvas.width / sizeW, canvas.height / sizeH) * 0.92;
      var dw = sizeW * fit;
      var dh = sizeH * fit;
      var dx = (canvas.width - dw) / 2;
      var dy = (canvas.height - dh) / 2;
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, dx, dy, dw, dh);
      if (!keepStored) state.sigs[pad] = url;
      setFpBadge(pad, true);
    };
    img.src = url;
  }
  function acceptFingerprint(pad, rawUrl){
    var url = imageDataUrl(rawUrl);
    if (!url) { finishCaptureUi(pad, "تعذر قراءة صورة البصمة.", true); return; }
    blueInkFingerprint(url, function(inked){
      var finalUrl = inked || url;
      state.sigs[pad] = finalUrl;
      drawFingerprintOnPad(pad, finalUrl, true);
      captureBusy = false;
      clearCaptureTimers();
      setFpBusy(pad, false);
      setFpStatus(pad, "");
      setFpBadge(pad, true);
    });
  }
  function pollCaptureResult(bridgeObj, pad, startedAt){
    var payload = null;
    try { payload = parseJson(bridgeObj.getCaptureResultJson()); } catch(ePoll){ payload = null; }
    var status = statusKey(payload);
    if (status === "CAPTURING" || status === "IDLE" || !status) {
      if ((Date.now() - startedAt) < FP_CAPTURE_GUARD_MS) {
        capturePollTimer = setTimeout(function(){ pollCaptureResult(bridgeObj, pad, startedAt); }, FP_POLL_MS);
        return;
      }
      finishCaptureUi(pad, "انتهت المهلة دون استشعار بصمة واضحة — ضع باطن الإصبع وسط الضوء الأخضر", true);
      return;
    }
    if ((status === "SUCCESS" || Number(payload && payload.ErrorCode) === 0) && payload && payload.BMPBase64) {
      acceptFingerprint(pad, payload.BMPBase64);
      return;
    }
    finishCaptureUi(pad, javaStatusMessage(payload, "تعذر التقاط البصمة."), true);
  }
  function startCaptureNow(bridgeObj, pad){
    var started = "";
    try {
      if (typeof bridgeObj.startCaptureAsync === "function") started = String(bridgeObj.startCaptureAsync() || "");
    } catch(eStart){ started = ""; }
    if (started === "NOT_READY") {
      var notReady = null;
      try { notReady = parseJson(bridgeObj.getCaptureResultJson()); } catch(eReady){ notReady = null; }
      finishCaptureUi(pad, javaStatusMessage(notReady, "وصّل سلك البصمة بمنفذ الشحن (OTG) أولاً ثم اضغط الزر"), true);
      return;
    }
    setFpStatus(pad, FP_WAIT_MSG, false);
    pollCaptureResult(bridgeObj, pad, Date.now());
  }
  function pollReaderInit(bridgeObj, pad, startedAt){
    var st = null;
    try { st = parseJson(bridgeObj.getReaderInitStatusJson()); } catch(eInit){ st = null; }
    var status = statusKey(st);
    if (status === "READY") {
      startCaptureNow(bridgeObj, pad);
      return;
    }
    if (status === "NO_DEVICE" || status === "NOT_READY") {
      finishCaptureUi(pad, javaStatusMessage(st, "وصّل سلك البصمة بمنفذ الشحن (OTG) أولاً ثم اضغط الزر"), true);
      return;
    }
    if ((Date.now() - startedAt) < FP_INIT_GUARD_MS) {
      if (status === "WAIT_PERMISSION" || status === "WAITING_PERMISSION" || status === "NEED_PERMISSION") {
        setFpStatus(pad, javaStatusMessage(st, "اقبل إذن الـ USB الظاهر على الشاشة ثم انتظر اكتمال القراءة"), false);
      } else {
        setFpStatus(pad, FP_WAIT_MSG, false);
      }
      captureInitTimer = setTimeout(function(){ pollReaderInit(bridgeObj, pad, startedAt); }, FP_POLL_MS);
      return;
    }
    startCaptureNow(bridgeObj, pad);
  }
  window.captureFp = function(pad){
    if (captureBusy) {
      setFpStatus(pad, "العدسة مضاءة حالياً — أكمل البصمة الحالية أولاً", true);
      return;
    }
    var b = bridge();
    if (!b || typeof b.startCaptureAsync !== "function") {
      setFpStatus(pad, "جسر البصمة يعمل داخل تطبيق الأندرويد.", true);
      return;
    }
    captureBusy = true;
    state.pendingPad = pad;
    clearCaptureTimers();
    setFpBusy(pad, true);
    setFpBadge(pad, false);
    setFpStatus(pad, FP_WAIT_MSG, false);
    try { if (typeof b.initSecuGenReader === "function") b.initSecuGenReader(); } catch(eInitStart){}
    pollReaderInit(b, pad, Date.now());
  };

  function renderPhotos(){
    var grid = $("photoGrid"); grid.innerHTML = "";
    for (var i = 0; i < 6; i++) {
      var cell = document.createElement("div"); cell.className = "ph";
      if (state.photos[i]) cell.innerHTML = '<img src="' + state.photos[i] + '" alt="صورة ميدانية" /><button class="btn-gold rot" type="button" onclick="rotatePhoto(' + i + ')">90°</button>';
      grid.appendChild(cell);
    }
  }
  window.rotatePhoto = function(idx){
    var src = state.photos[idx]; if (!src) return;
    var img = new Image();
    img.onload = function(){
      var c = document.createElement("canvas"); c.width = img.height; c.height = img.width;
      var ctx = c.getContext("2d"); ctx.translate(c.width/2, c.height/2); ctx.rotate(Math.PI/2); ctx.drawImage(img, -img.width/2, -img.height/2);
      state.photos[idx] = c.toDataURL("image/jpeg", 0.82); renderPhotos();
    };
    img.src = src;
  };
  function addPhotoDataUrl(url){
    if (state.photos.length >= 6) { toast("الحد الأقصى ست صور لهذا المحضر.", true); return; }
    state.photos.push(url); renderPhotos(); toast("تم إرفاق الصورة ومعاينتها.");
  }
  window.khafarOnNativePhoto = function(b64){ addPhotoDataUrl("data:image/jpeg;base64," + b64); };
  window.openCam = function(){
    var b = bridge();
    if (b && b.openDirectCamera) { b.openDirectCamera(); return; }
    $("inp_cam").click();
  };
  function bindPhotoInput(id){
    var el = $(id); if (!el) return;
    el.addEventListener("change", function(ev){
      var file = ev.target.files && ev.target.files[0]; if (!file) return;
      var reader = new FileReader();
      reader.onload = function(){ addPhotoDataUrl(String(reader.result || "")); };
      reader.readAsDataURL(file); ev.target.value = "";
    });
  }
  bindPhotoInput("inp_cam");
  bindPhotoInput("inp_gallery");

  window.captureGps = function(){
    var b = bridge();
    if (b && b.captureGpsFromSatellites) {
      b.captureGpsFromSatellites();
      var n = 0;
      var timer = setInterval(function(){
        n += 1;
        var gps = {};
        try { gps = JSON.parse(b.getLastGpsJson() || "{}"); } catch(e){}
        if (gps.ok && gps.coords) {
          clearInterval(timer); state.gps = gps.coords; $("gpsChip").textContent = "موقع فعلي " + gps.coords;
        } else if (n > 20) {
          clearInterval(timer); $("gpsChip").textContent = gps.error || "تعذر التقاط GPS";
        }
      }, 500);
      return;
    }
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(function(pos){
        state.gps = pos.coords.latitude.toFixed(6) + ", " + pos.coords.longitude.toFixed(6);
        $("gpsChip").textContent = "الموقع: " + state.gps;
      }, function(){ $("gpsChip").textContent = "تعذر قراءة الموقع."; }, { enableHighAccuracy:true, timeout:20000 });
    }
  };

  function klishaHtml(title, ref, when, hijri){
    var logoSrc = DATA.logo_b64 || DATA.traffic_logo_b64 || "";
    var logoMime = DATA.logo_b64 ? (DATA.logo_mime || "image/jpeg") : (DATA.traffic_logo_mime || "image/png");
    var logo = logoSrc ? ('<img class="hdr-logo" src="data:' + logoMime + ';base64,' + logoSrc + '" alt="شعار الأمن العام" />') : "";
    return '<table class="hdr-tbl"><tr>'
      + '<td class="hdr-right"><div>المملكة العربية السعودية</div><div>وزارة الداخلية</div><div>الأمن العام</div><div>الإدارة العامة للمرور</div><div>مرور منطقة جازان</div><div>قسم مرور العارضة</div></td>'
      + '<td class="hdr-center">' + logo + '<div class="doc-badge">' + escapeHtml(title) + '</div></td>'
      + '<td class="hdr-left"><div>الرقم المرجعي: ' + escapeHtml(ref) + '</div><div>التاريخ الهجري: ' + escapeHtml(hijri) + ' هـ</div><div>الموافق: ' + escapeHtml(when) + '</div></td>'
      + "</tr></table>";
  }
  function fieldLabel(key){
    var form = FORMS[state.formId] || {};
    var found = (form.fields || []).filter(function(f){ return f.key === key; })[0];
    if (found && found.label) return found.label;
    var extras = {
      off_rank: "رتبة رجل المرور",
      off_name: "اسم رجل المرور",
      officer_rank: "رتبة رجل المرور",
      officer_name: "اسم رجل المرور",
      sair_officer_rank: "رتبة رجل المرور",
      sair_officer_name: "اسم رجل المرور",
      vehicle_plate_status: "حالة لوحات المركبة",
      plate_no: "رقم اللوحة"
    };
    return extras[key] || "";
  }
  function previewFieldHidden(f, values, form){
    if (!f) return true;
    var hide = false;
    var partyMatch = String(f.key || "").match(/^p([1-5])_/);
    if (partyMatch) hide = partyCountOf(form) < parseInt(partyMatch[1], 10);
    if (f.visible_if && !condMatch(f.visible_if, values)) hide = true;
    if (f.show_if && !condMatch(f.show_if, values)) hide = true;
    if (f.hide_if && condMatch(f.hide_if, values)) hide = true;
    if (f.ui_hide_if && condMatch(f.ui_hide_if, values)) hide = true;
    if ((f.key === "party_name" || f.key === "party_id" || f.key === "party_phone" || f.key === "driver_license_status") && absentDriver(values.driver_status)) hide = true;
    if ((f.key === "vehicle_plate_status" || f.key === "plate_no" || f.key === "driver_license_status") && noVehicleRole(values.role, values.represented_nature)) hide = true;
    if (f.key === "asset_desc" && !noVehicleRole(values.role, values.represented_nature) && form.review) hide = true;
    var role = String(values.receiver_role || values.role || "");
    if ((f.key === "kin_relation" || f.key === "kin_relation_other" || f.key === "handover_reason" || f.key === "owner_absent_name") && role.indexOf("قريب المالك") < 0) hide = true;
    return hide;
  }
  function buildA4(rec){
    var rows = "";
    var form = FORMS[rec.form_id] || FORMS[state.formId] || {};
    var values = rec.fields || {};
    var seen = {};
    function addPreviewRow(label, value){
      if (!label) return;
      var text = Array.isArray(value) ? joinOfficial(value) : String(value == null ? "" : value).trim();
      if (!text || text === PLACEHOLDER || text === DATA.multi_placeholder) return;
      rows += "<tr><th>" + escapeHtml(label) + "</th><td>" + escapeHtml(text) + "</td></tr>";
    }
    (form.fields || []).forEach(function(f){
      if (!f || !f.key || seen[f.key]) return;
      if (previewFieldHidden(f, values, form)) return;
      seen[f.key] = true;
      addPreviewRow(f.label || fieldLabel(f.key), values[f.key]);
    });
    if (!seen.vehicle_plate_status && values.vehicle_plate_status && !noVehicleRole(values.role, values.represented_nature)) {
      addPreviewRow("حالة لوحات المركبة", values.vehicle_plate_status);
    }
    if (!seen.plate_no && values.plate_no && !noVehicleRole(values.role, values.represented_nature)) {
      addPreviewRow("رقم اللوحة", values.plate_no);
    }
    addPreviewRow("رتبة رجل المرور", values.off_rank || values.officer_rank || values.sair_officer_rank);
    addPreviewRow("اسم رجل المرور", values.off_name || values.officer_name || values.sair_officer_name);
    var photos = (rec.photos || []).map(function(p){ return '<img src="' + p + '" alt="مرفق" />'; }).join("");
    var sigs = rec.party_stamps || {};
    var boxes = "";
    var form = FORMS[rec.form_id] || FORMS[state.formId] || {};
    signerList(form).forEach(function(sig){
      var stamp = sigs[sig.pad] || "";
      boxes += '<div class="sig-box"><div>' + escapeHtml(sig.title) + "</div>" + (stamp ? '<img src="' + stamp + '" />' : "<div>توقيع ورقي بعد الطباعة</div>") + "</div>";
    });
    return klishaHtml(rec.form_title, rec.doc_no, rec.created_at, rec.hijri)
      + "<table class='kv'>" + rows + "<tr><th>الإحداثيات</th><td>" + escapeHtml(rec.gps_coords || "") + "</td></tr></table>"
      + (photos ? "<div class='photo-grid'>" + photos + "</div>" : "")
      + "<div class='sig-row'>" + boxes + "</div>";
  }
  function currentRecord(isDraft){
    var form = FORMS[state.formId];
    var fields = collectFields();
    fields.offline_source = "mountain_field_mode";
    fields.offline_form_id = state.formId;
    var stamps = {};
    signerList(form).forEach(function(sig){ stamps[sig.pad] = state.sigs[sig.pad] || ""; });
    var rec = {
      id: state.editingId || ("off-" + Date.now()),
      synced: false,
      draft: !!isDraft,
      doc_no: officialDocNo(),
      form_id: state.formId,
      form_title: form.title,
      category: form.category,
      party_name: firstFilled(fields, ["party_name", "p1_name", "driver_name", "guarantor_name", "bailed_name", "inj1_name", "deceased_name", "receiver_name"]) || fields.off_name || "غير محدد",
      party_id: firstFilled(fields, ["party_id", "p1_id", "driver_id", "guarantor_id", "bailed_id", "inj1_id", "deceased_id", "receiver_id"]) || "-",
      plate_no: firstFilled(fields, ["plate_no", "p1_vehicle", "bailed_vehicle", "vehicle_plate"]) || "-",
      gps_coords: state.gps || "بانتظار رصد الموقع",
      created_at: nowStamp(),
      hijri: hijriApprox(new Date()),
      fields: fields,
      legal_text: "",
      photos: state.photos.slice(),
      attachment_b64: (state.photos[0] || "").replace(/^data:image\/[a-zA-Z]+;base64,/, ""),
      citizen_stamp_b64: form.officer_only ? "" : (stamps.p1 || ""),
      officer_stamp_b64: stamps.officer || "",
      officer_only: !!form.officer_only,
      officer_full: ((fields.off_rank || "") + " / " + (fields.off_name || "")).replace(/^ \/ | \/ $/g, ""),
      duty_full: "",
      dept_name: "قسم مرور العارضة",
      citizen_auth_mode: form.officer_only ? "" : (state.auth.p1 || AUTH[0]),
      officer_auth_mode: state.auth.officer || AUTH[0],
      party_stamps: stamps,
      signatures_json: JSON.stringify(stamps)
    };
    rec.archived_html = "<!DOCTYPE html><html lang='ar' dir='rtl'><head><meta charset='utf-8'><title>" + rec.form_title + "</title></head><body>" + buildA4(rec) + "</body></html>";
    rec._kh_a4_prebuilt = true;
    return rec;
  }
  window.previewDoc = function(){
    var rec = currentRecord(true);
    $("a4Sheet").innerHTML = buildA4(rec);
    $("formPanel").classList.add("hidden");
    $("previewPanel").classList.remove("hidden");
  };
  window.printA4 = function(){
    var b = bridge();
    if (b && b.printCurrentPage) { b.printCurrentPage(FORMS[state.formId] ? FORMS[state.formId].title : "محضر ميداني"); return; }
    window.print();
  };
  function persist(rec){
    var b = bridge();
    if (b && b.saveOfflineRecord) {
      if (state.editingId && b.deleteOfflineRecord) {
        try { b.deleteOfflineRecord(state.editingId); } catch (eDel) {}
      }
      var res = {};
      try { res = JSON.parse(b.saveOfflineRecord(JSON.stringify(rec)) || "{}"); } catch(e){}
      if (res.ok) { toast(rec.draft ? "تم حفظ المسودة أوفلاين." : "تم حفظ المحضر أوفلاين وبانتظار المزامنة."); showSaved(); return; }
      toast(res.error || "تعذر الحفظ المحلي.", true); return;
    }
    try {
      var all = JSON.parse(localStorage.getItem("khafar_offline_records") || "[]");
      var replaced = false;
      if (state.editingId) {
        all = all.map(function(row){
          if (row && row.id === rec.id) { replaced = true; return rec; }
          return row;
        });
      }
      if (!replaced) all.push(rec);
      localStorage.setItem("khafar_offline_records", JSON.stringify(all));
      toast(rec.draft ? "تم حفظ المسودة أوفلاين." : "تم حفظ المحضر أوفلاين."); showSaved();
    } catch(e2) { toast("تعذر الحفظ المحلي.", true); }
  }
  window.saveDraft = function(){ persist(currentRecord(true)); };
  window.saveRecord = function(){ persist(currentRecord(false)); };
  function pendingRecords(){
    var b = bridge();
    if (b && b.getPendingOfflineRecords) { try { return JSON.parse(b.getPendingOfflineRecords() || "[]"); } catch(e){ return []; } }
    if (b && b.getOfflineRecords) { try { return JSON.parse(b.getOfflineRecords() || "[]").filter(function(r){ return !r.synced; }); } catch(e2){ return []; } }
    try { return JSON.parse(localStorage.getItem("khafar_offline_records") || "[]"); } catch(e3){ return []; }
  }
  function renderSaved(){
    var rows = pendingRecords();
    if (!rows.length) { $("savedList").innerHTML = "<p class='hint'>لا توجد محاضر بانتظار المزامنة.</p>"; return; }
    $("savedList").innerHTML = rows.map(function(r){
      var rid = String(r.id || "").replace(/'/g, "");
      return '<div class="saved-item"><div><strong>' + escapeHtml(r.form_title || "") + (r.draft ? " — مسودة" : "") + '</strong><div class="hint">' + escapeHtml(r.doc_no || "") + " — " + escapeHtml(r.created_at || "") + '</div></div>'
        + '<button class="btn-gold" type="button" onclick="resumeSaved(\'' + rid + '\')">استكمال / تعديل</button>'
        + '<button class="btn-danger" type="button" onclick="deleteSaved(\'' + rid + '\')">حذف</button></div>';
    }).join("");
  }
  window.resumeSaved = function(id){
    var rec = null;
    pendingRecords().forEach(function(row){ if (row && row.id === id) rec = row; });
    if (!rec || !rec.form_id || !FORMS[rec.form_id]) { toast("تعذر فتح المحضر المحفوظ.", true); return; }
    openForm(rec.form_id);
    state.editingId = rec.id;
    state.photos = (rec.photos || []).slice();
    state.sigs = rec.party_stamps || {};
    state.auth = {};
    if (rec.citizen_auth_mode) state.auth.p1 = rec.citizen_auth_mode;
    if (rec.officer_auth_mode) state.auth.officer = rec.officer_auth_mode;
    state.gps = rec.gps_coords || state.gps;
    fillFormFields(rec.fields || {});
    renderPhotos();
    renderSignatures(FORMS[rec.form_id] || {});
    if (state.gps && $("gpsChip")) $("gpsChip").textContent = "الموقع: " + state.gps;
  };
  window.deleteSaved = function(id){
    var b = bridge();
    if (b && b.deleteOfflineRecord) b.deleteOfflineRecord(id);
    else {
      try {
        var all = JSON.parse(localStorage.getItem("khafar_offline_records") || "[]").filter(function(r){ return r.id !== id; });
        localStorage.setItem("khafar_offline_records", JSON.stringify(all));
      } catch(e){}
    }
    renderSaved();
  };
  window.switchConnected = function(){
    var b = bridge();
    if (b && b.openConnectedMode) { b.openConnectedMode(); return; }
    try {
      if (window.location && window.location.protocol !== "file:") {
        window.location.href = "/";
        return;
      }
    } catch (eConn) {}
    toast("افتح المنظومة المتصلة من المتصفح بعد عودة الشبكة، أو من تطبيق الأندرويد.", true);
  };

  if (DATA.logo_b64) $("hdrLogo").src = "data:" + (DATA.logo_mime || "image/jpeg") + ";base64," + DATA.logo_b64;
  else if (DATA.traffic_logo_b64) $("hdrLogo").src = "data:" + (DATA.traffic_logo_mime || "image/png") + ";base64," + DATA.traffic_logo_b64;
  captureGps();
})();
</script>
</body>
</html>
'''


def main() -> int:
    payload = build_payload()
    html = HTML_TEMPLATE.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    if "alert(" in html:
        raise RuntimeError("generated HTML still contains alert()")
    if "footer-bar" in html:
        raise RuntimeError("generated HTML still contains footer-bar")
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    static_html = ROOT / "static" / "offline_maydan.html"
    static_html.parent.mkdir(parents=True, exist_ok=True)
    static_html.write_text(html, encoding="utf-8")
    print(f"wrote {OUT_HTML} ({OUT_HTML.stat().st_size} bytes, forms={len(payload['forms'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
