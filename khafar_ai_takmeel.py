from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

import streamlit as st
import khafar_ai as _khai

_APP_DIR = Path(__file__).resolve().parent

_BTN_TAK = (
    "\U0001f4ca \u0627\u0644\u0645\u0633\u0627\u0639\u062f \u0627\u0644\u0630\u0643\u064a \u0644\u0643\u0634\u0648\u0641 \u0627\u0644\u062a\u0643\u0645\u064a\u0644 "
    "(\u0625\u0645\u0644\u0627\u0621 \u0627\u0644\u062d\u0648\u0627\u062f\u062b \u00b7 \u0643\u0627\u0645\u064a\u0631\u0627 \u00b7 \u062a\u062f\u0642\u064a\u0642 \u0625\u062d\u0635\u0627\u0626\u064a)"
)

_PROTECTED_TAK_TOKENS = (
    "prepared_by", "officer", "duty", "search", "filter", "pin", "password", "token", "hijri",
    "\u0645\u0639\u062f \u0627\u0644\u0628\u064a\u0627\u0646",
    "\u0645\u0633\u062a\u0644\u0645 \u0627\u0644\u062e\u0641\u0631",
    "\u0627\u0644\u0645\u0646\u0627\u0648\u0628",
    "\u0645\u062f\u064a\u0631",
    "\u0631\u0626\u064a\u0633",
    "\u0628\u062d\u062b",
)

_CAUSE_MAP = {
    "\u0627\u0646\u062d\u0631\u0627\u0641 \u0645\u0641\u0627\u062c\u0626": "cause_swerve",
    "\u062f\u0648\u0631\u0627\u0646 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a": "cause_uturn",
    "\u062a\u062c\u0627\u0648\u0632 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a": "cause_overtake",
    "\u0639\u062f\u0645 \u0627\u0644\u062a\u0642\u064a\u062f \u0628\u0627\u0644\u0625\u0634\u0627\u0631\u0629": "cause_signal",
    "\u0627\u0644\u0633\u0631\u0639\u0629 \u0627\u0644\u0632\u0627\u0626\u062f\u0629": "cause_speed",
    "\u0627\u0644\u0633\u0627\u0626\u0642 \u062a\u062d\u062a \u062a\u0623\u062b\u064a\u0631 \u0627\u0644\u0645\u062e\u062f\u0631": "cause_drug",
    "\u0623\u062e\u0631\u0649": "cause_other",
}


def _to_int(val) -> int:
    s = re.sub(r"\D", "", _khai._norm_digits(str(val or "")))
    return int(s) if s.isdigit() else 0


@st.cache_resource(show_spinner=False)
def _discover_takmeel_schema() -> dict:
    schema = {"static": {}, "dynamic": []}
    tp = _APP_DIR / "takmeel.py"
    if not tp.exists():
        return schema
    try:
        tree = ast.parse(tp.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return schema

    const_lists: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if isinstance(node.value, (ast.List, ast.Tuple)):
                vals = [str(e.value) for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if vals:
                    const_lists[node.targets[0].id] = vals

    target_fns = {"text_input", "number_input", "selectbox", "radio", "text_area"}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        wtype = getattr(node.func, "attr", "")
        if wtype not in target_fns:
            continue

        lbl = ""
        if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            lbl = node.args[0].value

        opts: list[str] = []
        opt_node = None
        if wtype in ("selectbox", "radio") and len(node.args) >= 2:
            opt_node = node.args[1]
        key_node = None
        for kw in node.keywords:
            if kw.arg == "key":
                key_node = kw.value
            elif kw.arg == "label" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                lbl = kw.value.value
            elif kw.arg == "options":
                opt_node = kw.value

        if isinstance(opt_node, (ast.List, ast.Tuple)):
            opts = [str(e.value) for e in opt_node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        elif isinstance(opt_node, ast.Name) and opt_node.id in const_lists:
            opts = const_lists[opt_node.id]

        if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
            kval = key_node.value
            comb = f"{lbl} {kval}".lower()
            if any(t in comb for t in _PROTECTED_TAK_TOKENS):
                continue
            slot = _map_summary_slot(kval, lbl)
            if slot:
                schema["static"][kval] = {"wtype": wtype, "label": lbl, "slot": slot, "options": opts}
        elif isinstance(key_node, ast.JoinedStr):
            parts_tpl = []
            has_idx = False
            for part in key_node.values:
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    parts_tpl.append(part.value)
                elif isinstance(part, ast.FormattedValue) and not has_idx:
                    parts_tpl.append("{i}")
                    has_idx = True
                else:
                    parts_tpl = []
                    break
            if has_idx and parts_tpl:
                tpl = "".join(parts_tpl)
                comb = f"{lbl} {tpl}".lower()
                if not any(t in comb for t in _PROTECTED_TAK_TOKENS):
                    rslot = _map_row_slot(tpl, lbl)
                    if rslot:
                        schema["dynamic"].append({"tpl": tpl, "wtype": wtype, "label": lbl, "slot": rslot, "options": opts})
    return schema


def _map_summary_slot(key_name: str, label: str) -> str:
    comb = f"{label} {key_name}".lower()
    if "\u0627\u0646\u062d\u0631\u0627\u0641" in comb or "swerve" in comb:
        return "cause_swerve"
    if "\u062f\u0648\u0631\u0627\u0646" in comb or "uturn" in comb:
        return "cause_uturn"
    if "\u062a\u062c\u0627\u0648\u0632" in comb or "overtak" in comb:
        return "cause_overtake"
    if "\u0625\u0634\u0627\u0631\u0629" in comb or "\u0627\u0634\u0627\u0631\u0629" in comb or "signal" in comb:
        return "cause_signal"
    if "\u0633\u0631\u0639\u0629" in comb or "speed" in comb:
        return "cause_speed"
    if "\u0645\u062e\u062f\u0631" in comb or "\u0645\u0633\u0643\u0631" in comb or "drug" in comb:
        return "cause_drug"
    if ("\u0623\u062e\u0631\u0649" in comb or "\u0627\u062e\u0631\u0649" in comb or "other" in comb) and any(x in comb for x in ("cause", "\u0633\u0628\u0628", "\u0623\u0633\u0628\u0627\u0628", "tak")):
        return "cause_other"
    if "\u0645\u062e\u0627\u0644\u0641" in comb or "violat" in comb:
        return "cnt_violations"
    if "\u0645\u062d\u062c\u0648\u0632" in comb or "\u062d\u062c\u0632" in comb or "impound" in comb:
        return "cnt_impounded"
    if any(w in comb for w in ("\u0639\u062f\u062f \u0627\u0644\u0645\u0635\u0627\u0628\u064a\u0646", "\u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u0645\u0635\u0627\u0628\u064a\u0646", "injured_count", "injuries_cnt")):
        return "cnt_injured"
    if any(w in comb for w in ("\u0639\u062f\u062f \u0627\u0644\u0645\u062a\u0648\u0641\u064a\u0646", "\u0639\u062f\u062f \u0627\u0644\u0648\u0641\u064a\u0627\u062a", "deaths_count", "dead_cnt")):
        return "cnt_dead"
    if "\u062a\u0644\u0641\u064a\u0627\u062a" in comb or "damage" in comb:
        return "sev_damage"
    if "\u0625\u0635\u0627\u0628\u0627\u062a" in comb or "\u0627\u0635\u0627\u0628\u0627\u062a" in comb:
        return "sev_injury"
    if "\u0648\u0641\u064a\u0627\u062a" in comb:
        return "sev_death"
    if any(w in comb for w in ("\u0639\u062f\u062f \u0627\u0644\u062d\u0648\u0627\u062f\u062b", "\u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u062d\u0648\u0627\u062f\u062b", "\u0645\u062c\u0645\u0648\u0639 \u0627\u0644\u062d\u0648\u0627\u062f\u062b", "num_acc", "acc_count", "rows_count")):
        return "total_accidents"
    return ""


def _map_row_slot(tpl: str, label: str) -> str:
    comb = f"{label} {tpl}".lower()
    if any(w in comb for w in ("\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u062f\u062b", "\u0631\u0642\u0645 \u0627\u0644\u0628\u0644\u0627\u063a", "acc_no", "inc_no", "case_no")):
        return "incident_no"
    if any(w in comb for w in ("\u0648\u0642\u062a", "\u0633\u0627\u0639\u0629", "time")):
        return "time"
    if any(w in comb for w in ("\u0645\u0648\u0642\u0639", "\u0645\u0643\u0627\u0646", "\u0637\u0631\u064a\u0642", "loc", "road")):
        return "location"
    if any(w in comb for w in ("\u0646\u0648\u0639 \u0627\u0644\u062d\u0627\u062f\u062b", "acc_type", "_type")):
        return "accident_type"
    if any(w in comb for w in ("\u062c\u0633\u0627\u0645\u0629", "\u0646\u062a\u064a\u062c\u0629", "sev")):
        return "severity"
    if any(w in comb for w in ("\u0633\u0628\u0628", "cause", "reason")):
        return "table_cause_short"
    if any(w in comb for w in ("\u0645\u0635\u0627\u0628", "inj")):
        return "injuries_count"
    if any(w in comb for w in ("\u0648\u0641\u064a\u0627\u062a", "\u0645\u062a\u0648\u0641", "dead", "death")):
        return "deaths_count"
    if any(w in comb for w in ("\u0639\u062f\u062f \u0627\u0644\u0645\u0631\u0643\u0628\u0627\u062a", "\u0623\u0637\u0631\u0627\u0641", "veh_cnt", "parties_cnt")):
        return "vehicles_count"
    return ""


def _normalize_batch(raw_obj: dict) -> dict:
    accs_in = raw_obj.get("accidents") if isinstance(raw_obj.get("accidents"), list) else []
    if not accs_in and any(k in raw_obj for k in ("accident_type", "cause_category", "severity")):
        accs_in = [raw_obj]

    accidents: list[dict] = []
    for item in accs_in:
        if not isinstance(item, dict):
            continue
        sev = str(item.get("severity") or "\u062a\u0644\u0641\u064a\u0627\u062a").strip()
        ccat = str(item.get("cause_category") or "\u0623\u062e\u0631\u0649").strip()
        if ccat not in _CAUSE_MAP:
            matched_c = next((c for c in _CAUSE_MAP if c in ccat or ccat in c), "\u0623\u062e\u0631\u0649")
            ccat = matched_c
        inj = _to_int(item.get("injuries_count", 0))
        dead = _to_int(item.get("deaths_count", 0))
        if dead > 0 and inj > 0:
            sev = "\u0648\u0641\u064a\u0627\u062a \u0648\u0625\u0635\u0627\u0628\u0627\u062a"
        elif dead > 0 and "\u0648\u0641\u064a\u0627\u062a" not in sev:
            sev = "\u0648\u0641\u064a\u0627\u062a"
        elif inj > 0 and "\u0625\u0635\u0627\u0628\u0627\u062a" not in sev and "\u0648\u0641\u064a\u0627\u062a" not in sev:
            sev = "\u0625\u0635\u0627\u0628\u0627\u062a"

        accidents.append({
            "incident_no": _khai._norm_digits(str(item.get("incident_no") or "")).strip(),
            "time": _khai._norm_digits(str(item.get("time") or "")).strip(),
            "location": str(item.get("location") or "").strip(),
            "accident_type": str(item.get("accident_type") or "\u062a\u0635\u0627\u062f\u0645").strip(),
            "severity": sev,
            "cause_category": ccat,
            "table_cause_short": str(item.get("table_cause_short") or ccat).strip(),
            "injuries_count": inj,
            "deaths_count": dead,
            "vehicles_count": max(1, _to_int(item.get("vehicles_count", 2)) or 2),
        })

    st_in = raw_obj.get("stats") if isinstance(raw_obj.get("stats"), dict) else {}
    summary = {v: 0 for v in _CAUSE_MAP.values()}
    summary.update({
        "total_accidents": len(accidents),
        "sev_damage": 0,
        "sev_injury": 0,
        "sev_death": 0,
        "cnt_injured": 0,
        "cnt_dead": 0,
        "cnt_violations": _to_int(st_in.get("violations_count", 0)),
        "cnt_impounded": _to_int(st_in.get("impounded_count", 0)),
    })

    for a in accidents:
        summary[_CAUSE_MAP.get(a["cause_category"], "cause_other")] += 1
        summary["cnt_injured"] += a["injuries_count"]
        summary["cnt_dead"] += a["deaths_count"]
        if "\u0648\u0641\u064a\u0627\u062a" in a["severity"]:
            summary["sev_death"] += 1
        elif "\u0625\u0635\u0627\u0628\u0627\u062a" in a["severity"]:
            summary["sev_injury"] += 1
        else:
            summary["sev_damage"] += 1

    if not accidents and st_in:
        summary["total_accidents"] = _to_int(st_in.get("total_accidents", 0))
        summary["sev_damage"] = _to_int(st_in.get("damages_accidents", 0))
        summary["sev_injury"] = _to_int(st_in.get("injury_accidents", 0))
        summary["sev_death"] = _to_int(st_in.get("death_accidents", 0))
        summary["cnt_injured"] = _to_int(st_in.get("injured_persons", 0))
        summary["cnt_dead"] = _to_int(st_in.get("dead_persons", 0))

    return {"accidents": accidents, "summary": summary}


def analyze_takmeel_text_groq(api_key: str, raw_text: str) -> dict:
    sys_p = (
        "You assist the Traffic Accidents Statistical Unit (\u0648\u062d\u062f\u0629 \u0627\u0644\u062d\u0648\u0627\u062f\u062b - \u0643\u0634\u0648\u0641 \u0627\u0644\u062a\u0643\u0645\u064a\u0644 \u0627\u0644\u064a\u0648\u0645\u064a) in Saudi Traffic Police.\n"
        "Extract ALL mentioned traffic accidents and daily statistics from the Arabic input.\n"
        "Return ONLY valid JSON with this exact structure:\n"
        "{\n"
        '  "accidents": [\n'
        "    {\n"
        '      "incident_no": "accident number in digits 0-9 if mentioned else empty",\n'
        '      "time": "time like 14:30 or 02:15 \u0645 if mentioned else empty",\n'
        '      "location": "road or location in Arabic",\n'
        '      "accident_type": "concise Arabic type (\u062a\u0635\u0627\u062f\u0645 / \u0627\u0646\u0642\u0644\u0627\u0628 / \u062f\u0647\u0633 / \u0635\u062f\u0645 \u062c\u0633\u0645 \u062b\u0627\u0628\u062a / \u0635\u062f\u0645 \u062d\u064a\u0648\u0627\u0646)",\n'
        '      "severity": "one of [\u062a\u0644\u0641\u064a\u0627\u062a, \u0625\u0635\u0627\u0628\u0627\u062a, \u0648\u0641\u064a\u0627\u062a, \u0648\u0641\u064a\u0627\u062a \u0648\u0625\u0635\u0627\u0628\u0627\u062a]",\n'
        '      "cause_category": "one of [\u0627\u0646\u062d\u0631\u0627\u0641 \u0645\u0641\u0627\u062c\u0626, \u062f\u0648\u0631\u0627\u0646 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a, \u062a\u062c\u0627\u0648\u0632 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a, \u0639\u062f\u0645 \u0627\u0644\u062a\u0642\u064a\u062f \u0628\u0627\u0644\u0625\u0634\u0627\u0631\u0629, \u0627\u0644\u0633\u0631\u0639\u0629 \u0627\u0644\u0632\u0627\u0626\u062f\u0629, \u0627\u0644\u0633\u0627\u0626\u0642 \u062a\u062d\u062a \u062a\u0623\u062b\u064a\u0631 \u0627\u0644\u0645\u062e\u062f\u0631, \u0623\u062e\u0631\u0649]",\n'
        '      "table_cause_short": "3 to 5 Arabic words concise official cause for Form 2 table",\n'
        '      "injuries_count": 0,\n'
        '      "deaths_count": 0,\n'
        '      "vehicles_count": 2\n'
        "    }\n"
        "  ],\n"
        '  "stats": {\n'
        '    "violations_count": 0,\n'
        '    "impounded_count": 0,\n'
        '    "total_accidents": 0,\n'
        '    "damages_accidents": 0,\n'
        '    "injury_accidents": 0,\n'
        '    "death_accidents": 0,\n'
        '    "injured_persons": 0,\n'
        '    "dead_persons": 0\n'
        "  }\n"
        "}\n"
        "NEVER invent accidents or numbers not present in the input."
    )
    out = _khai._groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": raw_text.strip()},
        ],
        temperature=0.05,
        max_tokens=1500,
    )
    return _normalize_batch(_khai._extract_json_obj(out))


def extract_takmeel_ocr_groq(api_key: str, img_bytes: bytes) -> dict:
    data_url = _khai._prepare_image_b64(img_bytes)
    prompt = (
        "Read this Saudi Traffic daily accident log / handwritten shift sheet / dispatch screen carefully.\n"
        "Extract every visible accident row and any daily totals (violations, impounded vehicles, accident counts).\n"
        "Return ONLY valid JSON with keys \"accidents\" (list of objects with incident_no, time, location, "
        "accident_type, severity [\u062a\u0644\u0641\u064a\u0627\u062a / \u0625\u0635\u0627\u0628\u0627\u062a / \u0648\u0641\u064a\u0627\u062a], "
        "cause_category [\u0627\u0646\u062d\u0631\u0627\u0641 \u0645\u0641\u0627\u062c\u0626 / \u062f\u0648\u0631\u0627\u0646 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a / \u062a\u062c\u0627\u0648\u0632 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a / \u0639\u062f\u0645 \u0627\u0644\u062a\u0642\u064a\u062f \u0628\u0627\u0644\u0625\u0634\u0627\u0631\u0629 / \u0627\u0644\u0633\u0631\u0639\u0629 \u0627\u0644\u0632\u0627\u0626\u062f\u0629 / \u0627\u0644\u0633\u0627\u0626\u0642 \u062a\u062d\u062a \u062a\u0623\u062b\u064a\u0631 \u0627\u0644\u0645\u062e\u062f\u0631 / \u0623\u062e\u0631\u0649], "
        "table_cause_short, injuries_count, deaths_count, vehicles_count) and \"stats\" (violations_count, impounded_count, total_accidents)."
    )
    last_err = ""
    for v_model in _khai._pick_vision_models(api_key):
        try:
            res = _khai._groq_json_post(
                api_key,
                "chat/completions",
                {
                    "model": v_model,
                    "temperature": 0.0,
                    "max_tokens": 1400,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": data_url}},
                            ],
                        }
                    ],
                },
                timeout=45,
            )
            raw_out = str((res.get("choices") or [{}])[0].get("message", {}).get("content") or "")
            parsed = _khai._extract_json_obj(raw_out)
            if parsed:
                return _normalize_batch(parsed)
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Takmeel Vision OCR failed")


def audit_batch_data(batch: dict) -> tuple[list[str], str]:
    warnings: list[str] = []
    accs = (batch or {}).get("accidents") or []
    summ = (batch or {}).get("summary") or {}

    seen_nos: set[str] = set()
    for idx, a in enumerate(accs, 1):
        no = str(a.get("incident_no") or "").strip()
        if no:
            if no in seen_nos:
                warnings.append(f"\u26a0\ufe0f \u062a\u0643\u0631\u0627\u0631 \u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u062f\u062b ({no}) \u0641\u064a \u0627\u0644\u0635\u0641 ({idx}).")
            seen_nos.add(no)
        sev = str(a.get("severity") or "")
        inj = int(a.get("injuries_count") or 0)
        dead = int(a.get("deaths_count") or 0)
        if "\u0648\u0641\u064a\u0627\u062a" in sev and dead <= 0:
            warnings.append(f"\u26a0\ufe0f \u0627\u0644\u062d\u0627\u062f\u062b ({no or idx}) \u0645\u0635\u0646\u0641 (\u0648\u0641\u064a\u0627\u062a) \u0648\u0639\u062f\u062f \u0627\u0644\u0645\u062a\u0648\u0641\u064a\u0646 = 0.")
        if "\u0625\u0635\u0627\u0628\u0627\u062a" in sev and inj <= 0 and dead <= 0:
            warnings.append(f"\u26a0\ufe0f \u0627\u0644\u062d\u0627\u062f\u062b ({no or idx}) \u0645\u0635\u0646\u0641 (\u0625\u0635\u0627\u0628\u0627\u062a) \u0648\u0639\u062f\u062f \u0627\u0644\u0645\u0635\u0627\u0628\u064a\u0646 = 0.")
        if sev == "\u062a\u0644\u0641\u064a\u0627\u062a" and (inj > 0 or dead > 0):
            warnings.append(f"\u26a0\ufe0f \u0627\u0644\u062d\u0627\u062f\u062b ({no or idx}) \u0645\u0635\u0646\u0641 (\u062a\u0644\u0641\u064a\u0627\u062a) \u0645\u0639 \u0648\u062c\u0648\u062f \u0645\u0635\u0627\u0628\u064a\u0646/\u0648\u0641\u064a\u0627\u062a.")
        if not str(a.get("location") or "").strip():
            warnings.append(f"\u2139\ufe0f \u0627\u0644\u062d\u0627\u062f\u062b ({no or idx}) \u0628\u062f\u0648\u0646 \u062a\u062d\u062f\u064a\u062f \u0627\u0644\u0645\u0648\u0642\u0639/\u0627\u0644\u0637\u0631\u064a\u0642.")

    tot = int(summ.get("total_accidents") or len(accs))
    cause_sum = sum(int(summ.get(ck) or 0) for ck in _CAUSE_MAP.values())
    if accs and cause_sum != tot:
        warnings.append(f"\u26a0\ufe0f \u0645\u062c\u0645\u0648\u0639 \u0623\u0633\u0628\u0627\u0628 \u0627\u0644\u062d\u0648\u0627\u062f\u062b ({cause_sum}) \u0644\u0627 \u064a\u0637\u0627\u0628\u0642 \u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u062d\u0648\u0627\u062f\u062b ({tot}).")

    brief_lines = [
        "\U0001f4cb \u0645\u0644\u062e\u0635 \u062a\u0633\u0644\u064a\u0645 \u0627\u0644\u062a\u0643\u0645\u064a\u0644 \u0627\u0644\u064a\u0648\u0645\u064a \u2014 \u0642\u0633\u0645 \u0645\u0631\u0648\u0631 \u0627\u0644\u0639\u0627\u0631\u0636\u0629:",
        (
            f"\u2022 \u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u062d\u0648\u0627\u062f\u062b: ({tot}) | "
            f"\u062a\u0644\u0641\u064a\u0627\u062a: ({summ.get('sev_damage', 0)}) | "
            f"\u0625\u0635\u0627\u0628\u0627\u062a: ({summ.get('sev_injury', 0)} - \u0627\u0644\u0645\u0635\u0627\u0628\u0648\u0646: {summ.get('cnt_injured', 0)}) | "
            f"\u0648\u0641\u064a\u0627\u062a: ({summ.get('sev_death', 0)} - \u0627\u0644\u0645\u062a\u0648\u0641\u0648\u0646: {summ.get('cnt_dead', 0)})"
        ),
    ]
    if summ.get("cnt_violations") or summ.get("cnt_impounded"):
        brief_lines.append(
            f"\u2022 \u0627\u0644\u0636\u0628\u0637 \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a: \u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0627\u062a ({summ.get('cnt_violations', 0)}) | "
            f"\u0627\u0644\u0645\u0631\u0643\u0628\u0627\u062a \u0627\u0644\u0645\u062d\u062c\u0648\u0632\u0629 ({summ.get('cnt_impounded', 0)})"
        )
    for idx, a in enumerate(accs, 1):
        tag = f"#{a['incident_no']}" if a.get("incident_no") else f"({idx})"
        loc_s = a.get("location") or "\u2014"
        brief_lines.append(f"  - \u062d\u0627\u062f\u062b {tag}: {a.get('accident_type', '')} ({a.get('severity', '')}) \u2014 {loc_s} \u2014 \u0627\u0644\u0633\u0628\u0628: {a.get('table_cause_short', '')}")

    return warnings, "\n".join(brief_lines)


def _set_widget_safe(kname: str, wtype: str, raw_val, opts: list[str]) -> bool:
    if raw_val is None or raw_val == "":
        return False
    try:
        if wtype == "number_input":
            iv = int(raw_val)
            if iv < 0:
                iv = 0
            cur = st.session_state.get(kname)
            st.session_state[kname] = float(iv) if isinstance(cur, float) else iv
            return True
        sval = str(raw_val).strip()
        if not sval:
            return False
        if wtype in ("selectbox", "radio"):
            if not opts:
                return False
            matched = next((o for o in opts if o == sval), "") or next((o for o in opts if sval in o or o in sval), "")
            if not matched:
                return False
            st.session_state[kname] = matched
            return True
        st.session_state[kname] = sval
        return True
    except Exception:
        return False


def apply_pending_takmeel_patch() -> None:
    batch = st.session_state.pop("_khai_tak_pending", None)
    if not isinstance(batch, dict) or not batch:
        return
    schema = _discover_takmeel_schema()
    summ = batch.get("summary") or {}
    accs = batch.get("accidents") or []
    filled = 0

    for kname, meta in schema["static"].items():
        slot = meta["slot"]
        val = summ.get(slot)
        if slot == "total_accidents" and (not val or int(val) <= 0):
            continue
        if isinstance(val, int) and val == 0 and slot in ("cnt_violations", "cnt_impounded"):
            continue
        if _set_widget_safe(kname, meta["wtype"], val, meta.get("options") or []):
            filled += 1

    if accs and schema["dynamic"]:
        sample_tpl = schema["dynamic"][0]["tpl"]
        one_based = (sample_tpl.replace("{i}", "1") in st.session_state) and (sample_tpl.replace("{i}", "0") not in st.session_state)
        base_idx = 1 if one_based else 0
        for offset, acc in enumerate(accs):
            r_idx = base_idx + offset
            for dmeta in schema["dynamic"]:
                rk = dmeta["tpl"].replace("{i}", str(r_idx))
                rslot = dmeta["slot"]
                rval = acc.get(rslot)
                if rslot == "table_cause_short" and dmeta["wtype"] in ("selectbox", "radio"):
                    rval = acc.get("cause_category") or rval
                if _set_widget_safe(rk, dmeta["wtype"], rval, dmeta.get("options") or []):
                    filled += 1

    if accs:
        for sk, sv in list(st.session_state.items()):
            if str(sk).startswith("_khai_") or not isinstance(sv, list) or not sv or not isinstance(sv[0], dict):
                continue
            sample_keys = set(sv[0].keys())
            if "doc_no" in sample_keys or "fields_json" in sample_keys:
                continue
            key_map = {}
            for col_k in sample_keys:
                rs = _map_row_slot(str(col_k), str(col_k))
                if rs:
                    key_map[col_k] = rs
            if len(key_map) >= 2:
                new_rows = []
                for acc in accs:
                    nr = dict(sv[0])
                    for ck in nr:
                        if isinstance(nr[ck], str):
                            nr[ck] = ""
                        elif isinstance(nr[ck], (int, float)):
                            nr[ck] = 0
                    for ck, rs in key_map.items():
                        if acc.get(rs) not in (None, ""):
                            nr[ck] = acc[rs]
                    new_rows.append(nr)
                if new_rows:
                    st.session_state[sk] = new_rows
                    filled += len(new_rows)

    st.session_state["_khai_tak_last_cnt"] = filled


def on_app_rerun() -> None:
    st.session_state["_khai_tak_bar_drawn"] = False
    apply_pending_takmeel_patch()


def render_takmeel_ai_bar() -> None:
    pop_fn = getattr(st, "popover", None)
    ctx = pop_fn(_BTN_TAK, use_container_width=True) if callable(pop_fn) else st.expander(_BTN_TAK, expanded=False)
    with ctx:
        api_key = _khai._get_groq_key()
        if not api_key:
            mk = st.text_input("GROQ_API_KEY (gsk_...)", type="password", key="_khai_tak_mk")
            if mk.strip().startswith("gsk_"):
                st.session_state["_khai_manual_key"] = mk.strip()
                api_key = mk.strip()
            if not api_key:
                return

        audio_fn = getattr(st, "audio_input", None)
        if callable(audio_fn):
            aud = audio_fn(
                "\U0001f399\ufe0f \u0627\u0646\u0637\u0642 \u062d\u0648\u0627\u062f\u062b \u0627\u0644\u0645\u0646\u0627\u0648\u0628\u0629 (\u0627\u0644\u0631\u0642\u0645\u060c \u0627\u0644\u0648\u0642\u062a\u060c \u0627\u0644\u0645\u0648\u0642\u0639\u060c \u0627\u0644\u0646\u0648\u0639\u060c \u0627\u0644\u062c\u0633\u0627\u0645\u0629\u060c \u0627\u0644\u0633\u0628\u0628) \u2014 \u062a\u0635\u0646\u064a\u0641 \u0648\u062a\u0639\u0628\u0626\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0629",
                key="_khai_tak_mic",
            )
            if aud is not None:
                ab = aud.getvalue()
                if ab:
                    ah = hashlib.sha256(ab).hexdigest()[:16]
                    if ah != st.session_state.get("_khai_tak_ah"):
                        with st.spinner("\U0001f4ca \u062c\u0627\u0631\u064a \u062a\u0641\u0631\u064a\u063a \u0648\u062a\u0635\u0646\u064a\u0641 \u062d\u0648\u0627\u062f\u062b \u0627\u0644\u062a\u0643\u0645\u064a\u0644 \u0648\u0627\u0644\u062a\u062f\u0642\u064a\u0642 \u0627\u0644\u0625\u062d\u0635\u0627\u0626\u064a..."):
                            tr = _khai.transcribe_audio_groq(api_key, ab, "takmeel.wav")
                            batch = analyze_takmeel_text_groq(api_key, tr) if tr else {}
                        st.session_state["_khai_tak_ah"] = ah
                        if batch:
                            st.session_state["_khai_tak_batch"] = batch
                            st.session_state["_khai_tak_pending"] = batch
                            st.rerun()

        img = st.file_uploader(
            "\U0001f4f8 \u062a\u0635\u0648\u064a\u0631 \u0643\u0634\u0641 \u0627\u0644\u062d\u0648\u0627\u062f\u062b \u0627\u0644\u064a\u062f\u0648\u064a \u0623\u0648 \u0634\u0627\u0634\u0629 \u0627\u0644\u0628\u0644\u0627\u063a\u0627\u062a \u2014 \u0627\u0633\u062a\u062e\u0631\u0627\u062c \u062a\u0644\u0642\u0627\u0626\u064a",
            type=["jpg", "jpeg", "png", "webp"],
            key="_khai_tak_img",
        )
        if img is not None:
            ib = img.getvalue()
            if ib:
                ih = hashlib.sha256(ib).hexdigest()[:16]
                if ih != st.session_state.get("_khai_tak_ih"):
                    with st.spinner("\U0001f50d \u062c\u0627\u0631\u064a \u0642\u0631\u0627\u0621\u0629 \u0643\u0634\u0641 \u0627\u0644\u062d\u0648\u0627\u062f\u062b \u0648\u062a\u0635\u0646\u064a\u0641 \u0627\u0644\u0623\u0633\u0628\u0627\u0628..."):
                        batch = extract_takmeel_ocr_groq(api_key, ib)
                    st.session_state["_khai_tak_ih"] = ih
                    if batch:
                        st.session_state["_khai_tak_batch"] = batch
                        st.session_state["_khai_tak_pending"] = batch
                        st.rerun()

        raw_txt = st.text_area(
            "\U0001f4cb \u0623\u0648 \u0627\u0644\u0635\u0642 \u0645\u0644\u062e\u0635 \u062d\u0648\u0627\u062f\u062b \u0627\u0644\u0645\u0646\u0627\u0648\u0628\u0629 (\u0648\u0627\u062a\u0633\u0627\u0628 / \u0627\u0644\u0639\u0645\u0644\u064a\u0627\u062a)",
            height=70,
            key="_khai_tak_txt",
        )
        if raw_txt.strip() and st.button("\u26a1 \u062a\u062d\u0644\u064a\u0644 \u0648\u062a\u0639\u0628\u0626\u0629 \u0643\u0634\u0641 \u0627\u0644\u062a\u0643\u0645\u064a\u0644", use_container_width=True, key="_khai_tak_go"):
            with st.spinner("\u26a1 \u062c\u0627\u0631\u064a \u0627\u0644\u062a\u0635\u0646\u064a\u0641 \u0648\u0627\u0644\u062a\u0639\u0628\u0626\u0629..."):
                batch = analyze_takmeel_text_groq(api_key, raw_txt)
            if batch:
                st.session_state["_khai_tak_batch"] = batch
                st.session_state["_khai_tak_pending"] = batch
                st.rerun()

        cur_batch = st.session_state.get("_khai_tak_batch")
        if isinstance(cur_batch, dict) and (cur_batch.get("accidents") or cur_batch.get("summary")):
            warns, brief = audit_batch_data(cur_batch)
            if warns:
                for w in warns:
                    st.warning(w)
            else:
                st.success("\U0001f6e1\ufe0f \u0627\u0644\u062a\u062f\u0642\u064a\u0642 \u0627\u0644\u0625\u062d\u0635\u0627\u0626\u064a \u0633\u0644\u064a\u0645: \u0644\u0627 \u062a\u0648\u062c\u062f \u062a\u0639\u0627\u0631\u0636\u0627\u062a \u0623\u0648 \u062a\u0643\u0631\u0627\u0631 \u0641\u064a \u0623\u0631\u0642\u0627\u0645 \u0627\u0644\u062d\u0648\u0627\u062f\u062b.")
            st.caption("\U0001f4cb \u0628\u0631\u0642\u064a\u0629 / \u0645\u0644\u062e\u0635 \u062a\u0633\u0644\u064a\u0645 \u0627\u0644\u0645\u0646\u0627\u0648\u0628\u0629 (\u062c\u0627\u0647\u0632 \u0644\u0644\u0646\u0633\u062e):")
            st.code(brief, language=None)

    cnt = st.session_state.pop("_khai_tak_last_cnt", None)
    if cnt is not None:
        if cnt > 0:
            st.success(f"\u2705 \u062a\u0645 \u062a\u062d\u062f\u064a\u062b ({cnt}) \u062e\u0627\u0646\u0627\u062a \u0625\u062d\u0635\u0627\u0626\u064a\u0629 \u0641\u064a \u0643\u0634\u0641 \u0627\u0644\u062a\u0643\u0645\u064a\u0644 \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b.")
        else:
            st.info("\u2705 \u062a\u0645 \u062a\u0635\u0646\u064a\u0641 \u0627\u0644\u062d\u0648\u0627\u062f\u062b \u0648\u062a\u062f\u0642\u064a\u0642\u0647\u0627 \u062f\u0627\u062e\u0644 \u0634\u0631\u064a\u0637 \u0627\u0644\u0645\u0633\u0627\u0639\u062f \u0627\u0644\u0630\u0643\u064a \u0623\u0639\u0644\u0627\u0647.")


def wrap_takmeel_form(orig_fn):
    if getattr(orig_fn, "_khai_tak_wrapped", False):
        return orig_fn

    def _wrapped(*args, **kwargs):
        apply_pending_takmeel_patch()
        if not st.session_state.get("_khai_tak_bar_drawn"):
            st.session_state["_khai_tak_bar_drawn"] = True
            try:
                render_takmeel_ai_bar()
            except Exception as exc:
                st.caption(f"\u26a0\ufe0f {exc}")
        prev_ti = getattr(_khai, "_IN_TI_WRAP", False)
        prev_ni = getattr(_khai, "_IN_NI_WRAP", False)
        _khai._IN_TI_WRAP = True
        _khai._IN_NI_WRAP = True
        try:
            return orig_fn(*args, **kwargs)
        finally:
            _khai._IN_TI_WRAP = prev_ti
            _khai._IN_NI_WRAP = prev_ni

    _wrapped._khai_tak_wrapped = True
    return _wrapped
