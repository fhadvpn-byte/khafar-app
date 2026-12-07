import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from datetime import date, datetime, timedelta
import calendar
import sqlite3
import json
import html
import os
import re
import io
import zipfile
import urllib.request
import xml.etree.ElementTree as ET

META_RECORDS_V2 = "khafar_road_accidents_v2"
META_RECORDS_V1 = "khafar_road_accidents_v1"
META_ROADS_KEY = "khafar_road_custom_roads_v1"
META_BASELINES_KEY = "khafar_road_year_baselines_v1"

DEFAULT_ROADS = [
    "الحزام الجنوبي",
    "طريق عرق",
    "طريق الأمير سلطان",
    "قائم أحمديني",
    "الحنبكة",
    "الجوة",
    "سوق الخضار",
    "طريق منتزه المطل",
    "طريق العارضة - أبو عريش",
    "طريق القاع - عبس",
    "الطريق العام - إشارة العارضة",
    "دوار بطحان",
    "دوار الإسكان",
    "دوار البير",
    "دوار المدفعية",
    "طريق العارضة - الحميراء",
    "طريق العارضة - جازان",
]

AR_MONTHS = {
    1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل",
    5: "مايو", 6: "يونيو", 7: "يوليو", 8: "أغسطس",
    9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"
}

MONTH_NAME_MAP = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4,
    "مايو": 5, "يونيو": 6, "يونيه": 6, "يوليو": 7, "يوليه": 7,
    "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12
}

_AR_DIGITS_MAP = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789"
)
_INVISIBLE_MARKS_RE = re.compile(r"[\u200e\u200f\u061c\u202a-\u202e\ufeff]")
_IGNORE_ROAD_TOKENS = {"", "0", "0.0", "-", "", "لا يوجد", "لايوجد", "none", "nan", "null"}

def to_en_digits(val) -> str:
    if val is None:
        return ""
    s = _INVISIBLE_MARKS_RE.sub("", str(val))
    return s.translate(_AR_DIGITS_MAP).strip()

def norm_ar(text: str) -> str:
    s = to_en_digits(text)
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي").replace("ـ", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def _rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    elif hasattr(st, "experimental_rerun"):
        st.experimental_rerun()

def _get_conn(db_path):
    target = db_path if db_path else "absher_road_accidents.db"
    conn = sqlite3.connect(target, timeout=15)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS khafar_stats_meta (key TEXT PRIMARY KEY, value TEXT)"
    )
    return conn

def _load_meta(db_path, key, default_val):
    conn = _get_conn(db_path)
    try:
        row = conn.execute(
            "SELECT value FROM khafar_stats_meta WHERE key=? LIMIT 1", (key,)
        ).fetchone()
        if row and row[0]:
            return json.loads(row[0])
        return default_val
    except Exception:
        return default_val
    finally:
        conn.close()

def _save_meta(db_path, key, payload):
    conn = _get_conn(db_path)
    try:
        conn.execute(
            "INSERT INTO khafar_stats_meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(payload, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()

EXTENDED_MONTH_MAP = {
    "يناير": 1, "ينابر": 1, "كانون الثاني": 1,
    "فبراير": 2, "فبرير": 2, "فيراير": 2, "شباط": 2,
    "مارس": 3, "اذار": 3,
    "ابريل": 4, "ابرايل": 4, "نيسان": 4,
    "مايو": 5, "ماي": 5, "ايار": 5,
    "يونيو": 6, "يونيه": 6, "حزيران": 6,
    "يوليو": 7, "يوليه": 7, "تموز": 7,
    "اغسطس": 8, "اغصطس": 8, "اب": 8,
    "سبتمبر": 9, "سبتبر": 9, "سبتمير": 9, "ايلول": 9,
    "اكتوبر": 10, "اكتوير": 10,
    "نوفمبر": 11, "نوفبر": 11, "نوفمير": 11,
    "ديسمبر": 12, "ديسمير": 12, "ديسبر": 12,
}

def _strip_road_notes(s: str) -> str:
    s = re.sub(r"\([^)]*(?:وفا|اصاب|تلفي|مصاب|متوف)[^)]*\)", " ", s)
    s = re.sub(r"\b(?:حادث\s*)?(?:وفاه|وفاة|وفيات|اصابه|اصابة|إصابة|إصابات|تلفيات)\b", " ", s)
    s = re.sub(r"\b\d{5,12}\b", " ", s); return re.sub(r"\s+", " ", s).strip(" -،,/\\")

def _road_core_key(s: str) -> str:
    n = norm_ar(_strip_road_notes(s))
    stripped = re.sub(r"^(?:طريق\s+قريه|طريق\s+مفرق|طريق|شارع|قريه|مفرق|مدخل|مثلث|كوبري)\s+", "", n).strip()
    return stripped if len(stripped) >= 2 else n

def split_and_canonicalize_roads(raw_road: str, known_roads: list = None) -> list:
    if raw_road is None:
        return []
    txt = _INVISIBLE_MARKS_RE.sub("", str(raw_road)).strip()
    if not txt:
        return []
    canon_map = {}
    core_map = {}
    for kr in (known_roads or DEFAULT_ROADS):
        nk = norm_ar(kr)
        ck = _road_core_key(kr)
        if nk and nk not in canon_map:
            canon_map[nk] = kr
        if ck and ck not in core_map:
            core_map[ck] = kr

    raw_parts = re.split(r"[/\\\r\n،,+|]+", txt)
    out = []
    for part in raw_parts:
        p = _strip_road_notes(part.strip().strip("،,.- "))
        if not p or norm_ar(p).lower() in _IGNORE_ROAD_TOKENS or p.startswith("#"):
            continue
        np = norm_ar(p)
        cp = _road_core_key(p)
        final_name = canon_map.get(np) or core_map.get(cp) or p
        if np not in canon_map:
            canon_map[np] = final_name
        if cp and cp not in core_map:
            core_map[cp] = final_name
        if final_name not in out:
            out.append(final_name)
    return out

def get_roads_list(db_path) -> list:
    raw_custom = _load_meta(db_path, META_ROADS_KEY, [])
    merged = list(DEFAULT_ROADS)
    cleaned_custom = []
    changed = False
    for r in raw_custom:
        parts = split_and_canonicalize_roads(r, merged)
        if len(parts) != 1 or (parts and parts[0] != r):
            changed = True
        for p in parts:
            if p not in merged:
                merged.append(p)
            if p not in DEFAULT_ROADS and p not in cleaned_custom:
                cleaned_custom.append(p)
    if changed:
        _save_meta(db_path, META_ROADS_KEY, cleaned_custom)
    return merged

def _int_part(total: int, count: int, idx: int) -> int:
    if count <= 0 or total <= 0:
        return 0
    return (total // count) + (1 if idx < (total % count) else 0)

def _absher_slice(ids_list: list, count: int, idx: int) -> str:
    if not ids_list or count <= 0:
        return ""
    if idx < count - 1:
        return ids_list[idx] if idx < len(ids_list) else ""
    rem = ids_list[idx:] if idx < len(ids_list) else []
    return " - ".join(rem)

def _normalize_record(r: dict, known_roads: list = None) -> dict:
    dmg = int(r.get("damages", 0) or 0)
    inj_acc = int(r.get("injury_acc", 0) or 0)
    inj = int(r.get("injured", 0) or 0)
    fat_acc = int(r.get("fatal_acc", 0) or 0)
    dth = int(r.get("deaths", 0) or 0)
    fat_inj = int(r.get("fatal_injured", 0) or 0)
    drv = int(r.get("drivers", 0) or 0)

    if "type" in r and dmg == 0 and inj_acc == 0 and fat_acc == 0:
        old_d = int(r.get("deaths", 0) or 0)
        old_i = int(r.get("injuries", 0) or 0)
        ab = to_en_digits(r.get("absher_no", ""))
        if old_d > 0:
            fat_acc, dth, fat_inj = 1, old_d, old_i
            r["absher_fatal"] = ab
        elif old_i > 0:
            inj_acc, inj = 1, old_i
            r["absher_injury"] = ab
        else:
            dmg = 1
            r["absher_damage"] = ab
        if drv == 0:
            drv = 2

    d_str = str(r.get("date", str(date.today())))[:10]
    allocated = bool(r.get("road_allocated", True))
    raw_road = str(r.get("road", "")).strip()
    if allocated and raw_road and not re.search(r"[/\\\r\n،,+|]", raw_road):
        c_parts = split_and_canonicalize_roads(raw_road, known_roads)
        road_val = c_parts[0] if c_parts else raw_road
    else:
        road_val = raw_road or "غير محدد الموقع"

    extra_raw = r.get("extra_roads", [])
    extra_clean = []
    if isinstance(extra_raw, list):
        for er in extra_raw:
            for ep in split_and_canonicalize_roads(er, known_roads):
                if ep != road_val and ep not in extra_clean:
                    extra_clean.append(ep)

    uid = str(r.get("uid", "")).strip()
    if not uid:
        ab_any = to_en_digits(r.get("absher_fatal") or r.get("absher_injury") or r.get("absher_damage") or r.get("absher_no") or "")
        uid = f"rec_{d_str}_{road_val}_{ab_any}_{dmg}_{inj_acc}_{fat_acc}"

    return {
        "uid": uid,
        "date": d_str,
        "road": road_val,
        "extra_roads": extra_clean,
        "road_allocated": allocated,
        "damages": max(0, dmg),
        "injury_acc": max(0, inj_acc),
        "injured": max(0, inj),
        "fatal_acc": max(0, fat_acc),
        "deaths": max(0, dth),
        "fatal_injured": max(0, fat_inj),
        "drivers": max(0, drv),
        "absher_damage": to_en_digits(r.get("absher_damage", "")),
        "absher_injury": to_en_digits(r.get("absher_injury", "")),
        "absher_fatal": to_en_digits(r.get("absher_fatal", "")),
        "source": str(r.get("source", "يدوي")),
        "notes": str(r.get("notes", "")).strip(),
    }

def expand_record_by_slash(raw_rec: dict, known_roads: list = None) -> list:
    orig_road_text = str(raw_rec.get("road", ""))
    rec = _normalize_record(raw_rec, known_roads)
    if not rec["road_allocated"]:
        return [rec]
    roads = split_and_canonicalize_roads(orig_road_text, known_roads)
    for er in rec.get("extra_roads", []):
        for ep in split_and_canonicalize_roads(er, known_roads):
            if ep not in roads:
                roads.append(ep)
    if not roads:
        return [rec]
    if len(roads) == 1:
        rec["road"] = roads[0]
        rec["extra_roads"] = []
        return [rec]

    fat_acc = rec["fatal_acc"]
    inj_acc = rec["injury_acc"]
    dmg = rec["damages"]
    tot_acc = fat_acc + inj_acc + dmg

    if tot_acc <= 1:
        rec["road"] = roads[0]
        rec["extra_roads"] = roads[1:]
        if not rec["notes"]:
            rec["notes"] = "موقع مشترك/تقاطع: " + " - ".join(roads)
        return [rec]

    ab_fat = re.findall(r"\d{7,12}", rec["absher_fatal"])
    ab_inj = re.findall(r"\d{7,12}", rec["absher_injury"])
    ab_dmg = re.findall(r"\d{7,12}", rec["absher_damage"])

    # مطابقة ترتيب الإكسل من اليمين لليسار (إصابات ثم وفيات ثم تلفيات) ما لم يذكر نص الوفاة صراحة مع الطريق الأول
    first_seg_norm = norm_ar(re.split(r"[/\\\r\n،,+|]+", orig_road_text)[0])
    fatal_first = ("وفا" in first_seg_norm or "متوف" in first_seg_norm)

    fat_units = [{
        "damages": 0, "injury_acc": 0, "injured": 0,
        "fatal_acc": 1,
        "deaths": _int_part(rec["deaths"], fat_acc, i),
        "fatal_injured": _int_part(rec["fatal_injured"], fat_acc, i),
        "absher_damage": "", "absher_injury": "",
        "absher_fatal": _absher_slice(ab_fat, fat_acc, i),
    } for i in range(fat_acc)]

    inj_units = [{
        "damages": 0,
        "injury_acc": 1,
        "injured": _int_part(rec["injured"], inj_acc, i),
        "fatal_acc": 0, "deaths": 0, "fatal_injured": 0,
        "absher_damage": "",
        "absher_injury": _absher_slice(ab_inj, inj_acc, i),
        "absher_fatal": "",
    } for i in range(inj_acc)]

    dmg_units = [{
        "damages": 1, "injury_acc": 0, "injured": 0,
        "fatal_acc": 0, "deaths": 0, "fatal_injured": 0,
        "absher_damage": _absher_slice(ab_dmg, dmg, i),
        "absher_injury": "", "absher_fatal": "",
    } for i in range(dmg)]

    units = (fat_units + inj_units + dmg_units) if fatal_first else (inj_units + fat_units + dmg_units)

    grouped = {}
    for idx, u in enumerate(units):
        u_drv = _int_part(rec["drivers"], len(units), idx)
        target_road = roads[idx] if idx < len(roads) else roads[idx % len(roads)]
        if target_road not in grouped:
            grouped[target_road] = {
                "uid": f"{rec['uid']}__sp{len(grouped)+1}_{norm_ar(target_road).replace(' ', '_')}",
                "date": rec["date"],
                "road": target_road,
                "extra_roads": [],
                "road_allocated": True,
                "damages": 0, "injury_acc": 0, "injured": 0,
                "fatal_acc": 0, "deaths": 0, "fatal_injured": 0,
                "drivers": 0,
                "absher_damage_list": [], "absher_injury_list": [], "absher_fatal_list": [],
                "source": rec["source"],
                "notes": rec["notes"],
            }
        g = grouped[target_road]
        g["damages"] += u["damages"]
        g["injury_acc"] += u["injury_acc"]
        g["injured"] += u["injured"]
        g["fatal_acc"] += u["fatal_acc"]
        g["deaths"] += u["deaths"]
        g["fatal_injured"] += u["fatal_injured"]
        g["drivers"] += u_drv
        if u["absher_damage"]:
            g["absher_damage_list"].append(u["absher_damage"])
        if u["absher_injury"]:
            g["absher_injury_list"].append(u["absher_injury"])
        if u["absher_fatal"]:
            g["absher_fatal_list"].append(u["absher_fatal"])

    split_out = []
    for g in grouped.values():
        g["absher_damage"] = " - ".join(dict.fromkeys(g.pop("absher_damage_list")))
        g["absher_injury"] = " - ".join(dict.fromkeys(g.pop("absher_injury_list")))
        g["absher_fatal"] = " - ".join(dict.fromkeys(g.pop("absher_fatal_list")))
        split_out.append(_normalize_record(g, known_roads))
    return split_out

def _register_discovered_roads(db_path, new_road_names: list):
    if not new_road_names:
        return
    current_all = get_roads_list(db_path)
    custom = _load_meta(db_path, META_ROADS_KEY, [])
    added_any = False
    for rn in new_road_names:
        for p in split_and_canonicalize_roads(rn, current_all):
            if p not in current_all:
                current_all.append(p)
                custom.append(p)
                added_any = True
    if added_any:
        _save_meta(db_path, META_ROADS_KEY, custom)

def load_all_records(db_path) -> list:
    known_roads = get_roads_list(db_path)
    recs = _load_meta(db_path, META_RECORDS_V2, None)
    migrated = False
    if recs is None:
        old_v1 = _load_meta(db_path, META_RECORDS_V1, [])
        recs = old_v1
        if recs:
            migrated = True

    final_recs = []
    discovered_roads = []
    for raw in (recs or []):
        raw_rd = str(raw.get("road", ""))
        expanded = expand_record_by_slash(raw, known_roads)
        if len(expanded) > 1 or re.search(r"[/\\\r\n،,+|]", raw_rd) or (expanded and expanded[0]["road"] != raw_rd and raw.get("road_allocated", True)):
            migrated = True
        for ex in expanded:
            final_recs.append(ex)
            if ex["road_allocated"]:
                discovered_roads.append(ex["road"])
                discovered_roads.extend(ex.get("extra_roads", []))

    if discovered_roads:
        _register_discovered_roads(db_path, discovered_roads)
    if migrated and final_recs:
        _save_meta(db_path, META_RECORDS_V2, final_recs)
    return final_recs

def upsert_records(db_path, new_items: list) -> tuple:
    known_roads = get_roads_list(db_path)
    current = load_all_records(db_path)
    by_uid = {r["uid"]: r for r in current}
    existing_absher = set()
    for r in current:
        for k in ("absher_damage", "absher_injury", "absher_fatal"):
            for token in re.findall(r"60\d{6,10}", r.get(k, "")):
                existing_absher.add(token)

    added, updated, skipped = 0, 0, 0
    discovered = []
    for raw in new_items:
        for item in expand_record_by_slash(raw, known_roads):
            if item["road_allocated"]:
                discovered.append(item["road"])
                discovered.extend(item.get("extra_roads", []))
            if item["uid"] in by_uid:
                by_uid[item["uid"]] = item
                updated += 1
                continue
            item_tokens = []
            for k in ("absher_damage", "absher_injury", "absher_fatal"):
                item_tokens.extend(re.findall(r"60\d{6,10}", item.get(k, "")))
            if item_tokens and all(t in existing_absher for t in item_tokens) and not item["uid"].startswith("xl_"):
                skipped += 1
                continue
            by_uid[item["uid"]] = item
            for t in item_tokens:
                existing_absher.add(t)
            added += 1

    if discovered:
        _register_discovered_roads(db_path, discovered)
    merged = sorted(by_uid.values(), key=lambda x: x["date"], reverse=True)
    _save_meta(db_path, META_RECORDS_V2, merged)
    return added, updated, skipped

# ================= محرك قراءة ملفات الإكسل (.xlsx) للأعوام 2023-2026 =================
def _col_letters_to_idx(cell_ref: str) -> int:
    m = re.match(r"([A-Za-z]+)", cell_ref or "")
    if not m:
        return -1
    idx = 0
    for ch in m.group(1).upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1

def _read_xlsx_pure_python(file_bytes: bytes) -> dict:
    sheets_data = {}
    with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
        names = set(zf.namelist())
        shared_strings = []
        if "xl/sharedStrings.xml" in names:
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                    shared_strings.append("".join(parts))

        rels_map = {}
        if "xl/_rels/workbook.xml.rels" in names:
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rels_root.iter():
                if rel.tag.endswith("}Relationship") or rel.tag == "Relationship":
                    rid = rel.attrib.get("Id", "")
                    tgt = rel.attrib.get("Target", "").lstrip("/")
                    if tgt and not tgt.startswith("xl/"):
                        tgt = "xl/" + tgt
                    rels_map[rid] = tgt

        if "xl/workbook.xml" not in names:
            return sheets_data

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        sheet_entries = []
        for el in wb_root.iter():
            if el.tag.endswith("}sheet") or el.tag == "sheet":
                s_name = el.attrib.get("name", "")
                rid = ""
                for attr_k, attr_v in el.attrib.items():
                    if attr_k.endswith("}id") or attr_k == "r:id":
                        rid = attr_v
                        break
                sheet_entries.append((s_name, rels_map.get(rid, "")))

        for s_name, xml_path in sheet_entries:
            if not xml_path or xml_path not in names:
                continue
            ws_root = ET.fromstring(zf.read(xml_path))
            rows_out = []
            for row_el in ws_root.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                row_map = {}
                last_col = -1
                for c_el in row_el:
                    if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                        continue
                    c_ref = c_el.attrib.get("r", "")
                    c_idx = _col_letters_to_idx(c_ref)
                    if c_idx < 0:
                        c_idx = last_col + 1
                    last_col = c_idx
                    c_type = c_el.attrib.get("t", "")
                    val = None
                    if c_type == "inlineStr":
                        t_parts = [t.text or "" for t in c_el.iter() if t.tag.endswith("}t") or t.tag == "t"]
                        val = "".join(t_parts)
                    elif c_type == "e":
                        val = ""
                    else:
                        v_text = None
                        for child in c_el:
                            if child.tag.endswith("}v") or child.tag == "v":
                                v_text = child.text
                                break
                        if v_text is not None:
                            if c_type == "s":
                                try:
                                    val = shared_strings[int(v_text)]
                                except Exception:
                                    val = v_text
                            elif c_type == "str":
                                val = v_text
                            else:
                                try:
                                    f_val = float(v_text)
                                    val = int(f_val) if f_val.is_integer() else f_val
                                except Exception:
                                    val = v_text
                    row_map[c_idx] = val
                if row_map:
                    max_c = max(row_map.keys())
                    rows_out.append([row_map.get(i, None) for i in range(max_c + 1)])
                else:
                    rows_out.append([])
            sheets_data[s_name] = rows_out
    return sheets_data

def read_excel_workbook_any(file_bytes: bytes) -> dict:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        out = {}
        for name in wb.sheetnames:
            ws = wb[name]
            out[name] = [list(r) for r in ws.iter_rows(values_only=True)]
        return out
    except Exception:
        return _read_xlsx_pure_python(file_bytes)

def _match_sheet_month(sheet_name: str) -> int:
    sn = norm_ar(sheet_name)
    if any(skip_w in sn for skip_w in ("مقارن", "اجمالي", "مجموع")):
        return 0
    if sn in EXTENDED_MONTH_MAP:
        return EXTENDED_MONTH_MAP[sn]
    for k_m, v_m in EXTENDED_MONTH_MAP.items():
        if len(k_m) >= 3 and k_m in sn:
            return v_m
    m_num = re.match(r"^(?:شهر\s*)?(1[0-2]|0?[1-9])$", sn)
    if m_num:
        return int(m_num.group(1))
    return 0

def detect_workbook_year(file_bytes: bytes, filename: str, fallback_year: int) -> int:
    base_name = re.sub(r"\.xlsx?$", "", to_en_digits(filename), flags=re.IGNORECASE)
    m4 = re.search(r"(20[1-3]\d)", base_name)
    if m4:
        return int(m4.group(1))
    m2 = re.search(r"(?:^|[^\d])(2[2-9])(?:[^\d]|$)", base_name)
    if m2:
        return 2000 + int(m2.group(1))
    try:
        sheets = read_excel_workbook_any(file_bytes)
        absher_nums = []
        sheet_years = []
        for s_name, rows in sheets.items():
            if not _match_sheet_month(s_name):
                continue
            for r in rows[:45]:
                for cell in r[:14]:
                    if cell is None:
                        continue
                    if isinstance(cell, (datetime, date)):
                        if 2020 <= cell.year <= date.today().year + 1:
                            sheet_years.append(cell.year)
                    else:
                        cs = to_en_digits(cell)
                        for ab in re.findall(r"\b(600\d{7})\b", cs):
                            absher_nums.append(int(ab))
                        ym = re.search(r"\b(202[0-9])\b", cs)
                        if ym and int(ym.group(1)) <= date.today().year + 1:
                            sheet_years.append(int(ym.group(1)))
        if absher_nums:
            absher_nums.sort()
            med = absher_nums[len(absher_nums) // 2]
            if med < 6002750000:
                return 2023
            if med < 6003680000:
                return 2024
            if med < 6004350000:
                return 2025
            return 2026
        if sheet_years:
            return max(sheet_years)
    except Exception:
        pass
    return int(fallback_year)

def _cell_int(row: list, idx: int) -> int:
    if idx < 0 or idx >= len(row) or row[idx] is None:
        return 0
    s = to_en_digits(row[idx]).replace(",", "")
    if not s or s.startswith("#") or s == "-":
        return 0
    try:
        return max(0, int(round(float(s))))
    except Exception:
        return 0

def _cell_str(row: list, idx: int) -> str:
    if idx < 0 or idx >= len(row) or row[idx] is None:
        return ""
    s = _INVISIBLE_MARKS_RE.sub("", str(row[idx])).strip()
    if s.startswith("#") or norm_ar(s).lower() in _IGNORE_ROAD_TOKENS:
        return ""
    return s

def _cell_absher(row: list, idx: int) -> str:
    if idx < 0 or idx >= len(row) or row[idx] is None:
        return ""
    val = row[idx]
    if isinstance(val, float) and val.is_integer():
        val = int(val)
    s = to_en_digits(val)
    s = re.sub(r"\.0$", "", s)
    if not s or s in ("0", "-") or s.startswith("#"):
        return ""
    ids = re.findall(r"\d{7,12}", s)
    return " - ".join(ids) if ids else s

def _extract_day_num(raw_val) -> int:
    if raw_val is None:
        return 0
    if isinstance(raw_val, (datetime, date)):
        return int(raw_val.day)
    if isinstance(raw_val, (int, float)):
        num = int(round(raw_val))
        if 38000 <= num <= 55000:
            return (date(1899, 12, 30) + timedelta(days=num)).day
        if 1 <= num <= 31:
            return num
    s = to_en_digits(raw_val)
    if not s:
        return 0
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10], fmt).day
        except ValueError:
            pass
    s_no_yr = re.sub(r"20\d{2}", " ", s)
    day_m = re.search(r"\b(\d{1,2})\b", s_no_yr)
    if day_m:
        dn = int(day_m.group(1))
        if 1 <= dn <= 31:
            return dn
    return 0

def parse_aridah_excel(file_bytes: bytes, filename: str, fallback_year: int, known_roads: list = None, force_year: bool = False) -> tuple:
    workbook_year = int(fallback_year) if force_year else detect_workbook_year(file_bytes, filename, int(fallback_year))
    sheets = read_excel_workbook_any(file_bytes)
    raw_extracted = []
    found_roads = []
    months_imported = []
    base_roads = list(known_roads or DEFAULT_ROADS)

    for s_name, rows in sheets.items():
        month_num = _match_sheet_month(s_name)
        if not month_num or not rows:
            continue

        day_col = -1
        header_row_idx = -1
        for r_i in range(min(25, len(rows))):
            for c_i, cell in enumerate(rows[r_i]):
                if cell is not None and norm_ar(str(cell)) in ("اليوم", "التاريخ"):
                    header_row_idx = r_i
                    day_col = c_i
                    break
            if header_row_idx >= 0:
                break

        if header_row_idx < 0:
            continue

        hdr_row = rows[header_row_idx]
        c_dmg = day_col + 1
        c_iacc = day_col + 2
        c_inj = day_col + 3
        c_facc = day_col + 4
        c_dth = day_col + 5
        c_finj = -1
        c_drv = -1
        c_loc = -1
        c_ab_fat = -1
        c_ab_inj = -1
        c_ab_any = -1

        inj_cols_seen = []
        for c_idx in range(day_col + 1, min(len(hdr_row), day_col + 16)):
            hn = norm_ar(str(hdr_row[c_idx] or ""))
            if not hn:
                continue
            if "رقم" in hn or "ابشر" in hn:
                if "وفا" in hn or "متوف" in hn:
                    c_ab_fat = c_idx
                elif "اصاب" in hn or "مصاب" in hn:
                    c_ab_inj = c_idx
                else:
                    c_ab_any = c_idx
            elif "تلفي" in hn:
                c_dmg = c_idx
            elif "مصاب" in hn:
                if "وفا" in hn or "متوف" in hn:
                    c_finj = c_idx
                else:
                    inj_cols_seen.append(c_idx)
            elif "متوف" in hn:
                c_dth = c_idx
            elif "اصاب" in hn:
                c_iacc = c_idx
            elif "وفا" in hn or "وفيات" in hn:
                c_facc = c_idx
            elif "سائق" in hn or "اطراف" in hn:
                c_drv = c_idx
            elif "موقع" in hn or "طريق" in hn or "مكان" in hn or "شارع" in hn:
                c_loc = c_idx

        if len(inj_cols_seen) >= 2:
            c_inj = inj_cols_seen[0]
            if c_finj < 0:
                c_finj = inj_cols_seen[1]
        elif len(inj_cols_seen) == 1:
            c_inj = inj_cols_seen[0]

        if c_drv < 0:
            c_drv = (day_col + 7) if c_finj >= 0 else (day_col + 6)
        if c_loc < 0:
            c_loc = c_drv + 1
        if c_ab_fat < 0 and c_ab_any < 0:
            c_ab_fat = c_loc + 1
        if c_ab_inj < 0 and c_ab_any < 0:
            c_ab_inj = c_loc + 2
        if AR_MONTHS[month_num] not in months_imported:
            months_imported.append(AR_MONTHS[month_num])

        max_month_day = calendar.monthrange(workbook_year, month_num)[1]
        last_day_num = 1
        explicit_days_seen = 0
        seq_counter = 0

        for r_i in range(header_row_idx + 1, len(rows)):
            row = rows[r_i]
            if not row:
                continue
            head_txt = " ".join(
                norm_ar(str(row[c]))
                for c in range(max(0, day_col - 1), min(len(row), day_col + 2))
                if c < len(row) and row[c] is not None
            )
            if "مجموع" in head_txt or "اجمالي" in head_txt:
                break

            raw_day = row[day_col] if day_col < len(row) else None
            d_num = _extract_day_num(raw_day)

            dmg = _cell_int(row, c_dmg)
            inj_acc = _cell_int(row, c_iacc)
            inj_cnt = _cell_int(row, c_inj)
            fat_acc = _cell_int(row, c_facc)
            fat_cnt = _cell_int(row, c_dth)
            fat_inj = _cell_int(row, c_finj) if c_finj >= 0 else 0
            drv_cnt = _cell_int(row, c_drv)
            loc_str = _cell_str(row, c_loc)
            ab_fat = _cell_absher(row, c_ab_fat)
            ab_inj = _cell_absher(row, c_ab_inj)
            if c_ab_any >= 0 and not ab_fat and not ab_inj:
                ab_any_val = _cell_absher(row, c_ab_any)
                if fat_acc > 0 or fat_cnt > 0:
                    ab_fat = ab_any_val
                else:
                    ab_inj = ab_any_val

            has_any_data = (dmg > 0 or inj_acc > 0 or inj_cnt > 0 or fat_acc > 0 or fat_cnt > 0 or fat_inj > 0 or drv_cnt > 0 or bool(ab_fat) or bool(ab_inj) or bool(loc_str))
            if d_num > 0:
                explicit_days_seen += 1
                last_day_num = d_num
                seq_counter = d_num
            else:
                if not has_any_data:
                    continue
                if explicit_days_seen > 1:
                    d_num = last_day_num  # صف فرعي مضاف لنفس اليوم
                else:
                    seq_counter += 1
                    if seq_counter > 31:
                        break
                    d_num = seq_counter

            if not has_any_data:
                continue

            safe_day = min(max(1, d_num), max_month_day)
            row_date = date(workbook_year, month_num, safe_day)
            d_iso = str(row_date)
            row_uid_base = f"xl_{workbook_year}_{month_num:02d}_r{r_i}"

            split_locs = split_and_canonicalize_roads(loc_str, base_roads)
            for sl in split_locs:
                if sl not in found_roads:
                    found_roads.append(sl)
                if sl not in base_roads:
                    base_roads.append(sl)

            # حفظ النص الأصلي قبل التجريد ليقرأ expand_record_by_slash أي ملاحظة (وفاة/إصابة) بجانب الطريق
            loc_for_expand = loc_str if split_locs else ""

            ab_fat_cnt = len(re.findall(r"\d{7,12}", ab_fat))
            ab_inj_cnt = len(re.findall(r"\d{7,12}", ab_inj))
            eff_fat_acc = max(fat_acc, ab_fat_cnt, 1 if (fat_cnt > 0 or ab_fat) else 0)

            # إذا كان الحادث وفاة بدون حوادث إصابات مستقلة ووُجد رقم في عمود المصابين فهو مصاب في حادث الوفاة
            if c_finj < 0 and eff_fat_acc > 0 and inj_acc == 0 and ab_inj_cnt == 0 and inj_cnt > 0:
                fat_inj = inj_cnt
                inj_cnt = 0
                eff_inj_acc = 0
            else:
                eff_inj_acc = max(inj_acc, ab_inj_cnt, 1 if (inj_cnt > 0 or ab_inj) and eff_fat_acc == 0 else 0)

            has_serious = (eff_inj_acc > 0 or inj_cnt > 0 or eff_fat_acc > 0 or fat_cnt > 0 or fat_inj > 0 or bool(ab_fat) or bool(ab_inj))

            if not has_serious:
                if dmg > 0 or drv_cnt > 0:
                    raw_extracted.append({
                        "uid": f"{row_uid_base}_dmg",
                        "date": d_iso,
                        "road": loc_for_expand if loc_for_expand else "إجمالي تلفيات يومي (إكسل)",
                        "road_allocated": bool(split_locs),
                        "damages": dmg,
                        "injury_acc": 0, "injured": 0,
                        "fatal_acc": 0, "deaths": 0, "fatal_injured": 0,
                        "drivers": drv_cnt,
                        "absher_damage": "", "absher_injury": "", "absher_fatal": "",
                        "source": f"إكسل {workbook_year} ({s_name})",
                        "notes": "",
                    })
            else:
                serious_cnt = max(1, eff_inj_acc + eff_fat_acc)
                extra_named_dmg = min(dmg, max(0, len(split_locs) - serious_cnt)) if dmg > 0 else 0
                unalloc_dmg = max(0, dmg - extra_named_dmg)

                if unalloc_dmg == 0:
                    raw_extracted.append({
                        "uid": f"{row_uid_base}_ser",
                        "date": d_iso,
                        "road": loc_for_expand if loc_for_expand else "غير محدد الموقع (إكسل)",
                        "road_allocated": bool(split_locs),
                        "damages": extra_named_dmg,
                        "injury_acc": eff_inj_acc, "injured": inj_cnt,
                        "fatal_acc": eff_fat_acc, "deaths": fat_cnt, "fatal_injured": fat_inj,
                        "drivers": drv_cnt,
                        "absher_damage": "", "absher_injury": ab_inj, "absher_fatal": ab_fat,
                        "source": f"إكسل {workbook_year} ({s_name})",
                        "notes": "",
                    })
                else:
                    alloc_acc = serious_cnt + extra_named_dmg
                    s_drivers = min(drv_cnt, alloc_acc * 2) if drv_cnt > 0 else 0
                    rem_drivers = max(0, drv_cnt - s_drivers)
                    raw_extracted.append({
                        "uid": f"{row_uid_base}_ser",
                        "date": d_iso,
                        "road": loc_for_expand if loc_for_expand else "غير محدد الموقع (إكسل)",
                        "road_allocated": bool(split_locs),
                        "damages": extra_named_dmg,
                        "injury_acc": eff_inj_acc, "injured": inj_cnt,
                        "fatal_acc": eff_fat_acc, "deaths": fat_cnt, "fatal_injured": fat_inj,
                        "drivers": s_drivers,
                        "absher_damage": "", "absher_injury": ab_inj, "absher_fatal": ab_fat,
                        "source": f"إكسل {workbook_year} ({s_name})",
                        "notes": "",
                    })
                    raw_extracted.append({
                        "uid": f"{row_uid_base}_unalloc_dmg",
                        "date": d_iso,
                        "road": "إجمالي تلفيات يومي (إكسل)",
                        "road_allocated": False,
                        "damages": unalloc_dmg,
                        "injury_acc": 0, "injured": 0,
                        "fatal_acc": 0, "deaths": 0, "fatal_injured": 0,
                        "drivers": rem_drivers,
                        "absher_damage": "", "absher_injury": "", "absher_fatal": "",
                        "source": f"إكسل {workbook_year} ({s_name})",
                        "notes": "",
                    })

    expanded_all = []
    for item in raw_extracted:
        expanded_all.extend(expand_record_by_slash(item, base_roads))

    return expanded_all, found_roads, months_imported
# ================= محرك الذكاء الاصطناعي (Groq) + المحلل الفوري =================
def _discover_groq_key() -> str:
    env_k = os.environ.get("GROQ_API_KEY", "").strip()
    if env_k.startswith("gsk_"):
        return env_k
    try:
        sec_str = json.dumps(dict(st.secrets), default=str)
        m = re.search(r"(gsk_[A-Za-z0-9_-]{20,})", sec_str)
        if m:
            return m.group(1)
    except Exception:
        pass
    for folder in (".", ".streamlit"):
        if not os.path.isdir(folder):
            continue
        for fname in os.listdir(folder):
            if fname.lower().endswith((".toml", ".key", ".txt", ".env", ".json")):
                fpath = os.path.join(folder, fname)
                try:
                    if os.path.getsize(fpath) <= 65536:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                            m = re.search(r"(gsk_[A-Za-z0-9_-]{20,})", f.read())
                            if m:
                                return m.group(1)
                except Exception:
                    pass
    return ""

def _parse_with_groq(text: str, default_date: date, roads_list: list, api_key: str):
    prompt = (
        f"أنت مساعد إحصاء مروري في قسم مرور العارضة بجازان. التاريخ الافتراضي: {default_date}.\n"
        f"الطرق المعتمدة: {', '.join(roads_list)}\n"
        "استخرج الحوادث من النص التالي (وإذا وجد أكثر من طريق مفصول بعلامة / افصل كل طريق في عنصر مستقل) وأعد JSON فقط بالصيغة:\n"
        '{"items": [{"date": "YYYY-MM-DD", "road": "اسم الطريق", "damages": 0, "injury_acc": 0, '
        '"injured": 0, "fatal_acc": 0, "deaths": 0, "fatal_injured": 0, "drivers": 2, '
        '"absher_damage": "", "absher_injury": "", "absher_fatal": "", "notes": ""}]}\n'
        "ملاحظة: كلمة (طرفين) تعني drivers=2. إذا كان الحادث وفاة وفيه مصابون ضع مصابيه في fatal_injured وليس injured.\n"
        f"النص:\n{text}"
    )
    for model_name in ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"):
        try:
            body = json.dumps({
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=body,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "KhafarApp/2.1",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                items = parsed.get("items", [])
                if isinstance(items, list) and items:
                    return items, f"الذكاء الاصطناعي ({model_name})"
        except Exception:
            continue
    return None, ""

def _parse_with_smart_regex(text: str, default_date: date, roads_list: list) -> list:
    clean_txt = to_en_digits(text)
    segments = [seg.strip() for seg in re.split(r"[\n]+|(?=\bحادث\b)|(?:[،,]\s*(?=و?حادث|\d+\s*تلفيات))", clean_txt) if seg.strip()]
    if not segments:
        segments = [clean_txt]

    norm_roads = [(r, norm_ar(r)) for r in roads_list]
    results = []
    for seg in segments:
        seg_n = norm_ar(seg)
        matched_roads = []
        for orig_r, nr in norm_roads:
            if nr and nr in seg_n and orig_r not in matched_roads:
                matched_roads.append(orig_r)
        if not matched_roads:
            m_rd = re.search(r"(?:طريق|موقع|شارع|دوار|تقاطع|في)\s+([^\d،,\n]{3,40})", seg)
            if m_rd:
                matched_roads = split_and_canonicalize_roads(m_rd.group(1), roads_list)
        if not matched_roads:
            matched_roads = [roads_list[0]]

        absher_ids = re.findall(r"\b60\d{6,10}\b", seg)
        ab_joined = " - ".join(absher_ids)

        deaths = 0
        m_dth = re.search(r"(?:متوفي|متوفين|وفيات|وفاه)\s*[:=]?\s*(\d+)|(\d+)\s*(?:متوفي|متوفين|وفيات|وفاه)", seg_n)
        if m_dth:
            deaths = int(m_dth.group(1) or m_dth.group(2))
        elif "وفاه" in seg_n or "متوفي" in seg_n:
            deaths = 1

        inj = 0
        m_inj = re.search(r"(?:مصابين|مصاب|اصابات|اصابه)\s*[:=]?\s*(\d+)|(\d+)\s*(?:مصابين|مصاب|اصابات)", seg_n)
        if m_inj:
            inj = int(m_inj.group(1) or m_inj.group(2))
        elif ("اصابه" in seg_n or "مصاب" in seg_n) and deaths == 0:
            inj = 1

        dmg = 0
        m_dmg = re.search(r"(?:تلفيات|تلف)\s*[:=]?\s*(\d+)|(\d+)\s*(?:تلفيات|حادث تلفيات)", seg_n)
        if m_dmg:
            dmg = int(m_dmg.group(1) or m_dmg.group(2))
        elif deaths == 0 and inj == 0:
            dmg = max(1, len(absher_ids), len(matched_roads) if "/" in seg else 1)

        drv = 0
        m_drv = re.search(r"(?:سائقين|سائق|اطراف)\s*[:=]?\s*(\d+)|(\d+)\s*(?:سائقين|سائق|اطراف)", seg_n)
        if m_drv:
            drv = int(m_drv.group(1) or m_drv.group(2))
        elif "طرفين" in seg_n or "سائقين" in seg_n:
            drv = 2
        else:
            drv = max(2, (dmg + (1 if deaths > 0 else (1 if inj > 0 else 0))) * 2)

        fat_acc = 1 if deaths > 0 else 0
        fat_inj = inj if deaths > 0 else 0
        inj_acc = (1 if inj > 0 else 0) if deaths == 0 else 0
        clean_inj = 0 if deaths > 0 else inj

        raw_item = {
            "date": str(default_date),
            "road": " / ".join(matched_roads),
            "road_allocated": True,
            "damages": dmg if (fat_acc == 0 and inj_acc == 0) else dmg,
            "injury_acc": inj_acc,
            "injured": clean_inj,
            "fatal_acc": fat_acc,
            "deaths": deaths,
            "fatal_injured": fat_inj,
            "drivers": drv,
            "absher_damage": ab_joined if (fat_acc == 0 and inj_acc == 0) else "",
            "absher_injury": ab_joined if inj_acc > 0 else "",
            "absher_fatal": ab_joined if fat_acc > 0 else "",
            "source": "محلل ذكي فوري",
            "notes": "",
        }
        results.extend(expand_record_by_slash(raw_item, roads_list))
    return results

# ================= السحب التلقائي من التكميل والسير والأرشيف =================
def _scan_internal_app_records(db_path, archive_records, roads_list) -> list:
    candidates = []
    seen_absher = set()

    def _extract_from_blob(blob_text: str, rec_date: str, src_label: str, uid_seed: str):
        txt_en = to_en_digits(blob_text)
        ab_list = re.findall(r"\b600\d{6,9}\b", txt_en)
        if not ab_list:
            return
        if all(a in seen_absher for a in ab_list):
            return
        for a in ab_list:
            seen_absher.add(a)
        d_parsed = rec_date[:10] if re.match(r"20\d{2}-\d{2}-\d{2}", rec_date) else str(date.today())
        parsed_items = _parse_with_smart_regex(txt_en, datetime.strptime(d_parsed, "%Y-%m-%d").date(), roads_list)
        for p_i, item in enumerate(parsed_items):
            item["uid"] = f"autosync_{ab_list[0]}_{p_i}" if len(ab_list) == 1 else f"autosync_{uid_seed}_{p_i}"
            item["source"] = src_label
            candidates.append(item)

    if isinstance(archive_records, list):
        for idx, rec in enumerate(archive_records):
            if not isinstance(rec, dict):
                continue
            r_date = to_en_digits(rec.get("date") or rec.get("created_at") or rec.get("timestamp") or "")
            r_id = str(rec.get("id") or rec.get("doc_id") or idx)
            short_rec = {k: v for k, v in rec.items() if len(str(v)) < 500}
            _extract_from_blob(json.dumps(short_rec, ensure_ascii=False, default=str), r_date, "سحب تلقائي (الأرشيف)", f"arch_{r_id}")

    if db_path and os.path.exists(db_path):
        conn = sqlite3.connect(db_path, timeout=10)
        try:
            tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for t_name in tbls:
                t_low = t_name.lower()
                if t_low in ("khafar_stats_meta",) or t_low.startswith("sqlite_"):
                    continue
                if any(k in t_low for k in ("takmeel", "sair", "accident", "incident", "hawadeth")):
                    rows = conn.execute(f'SELECT * FROM "{t_name}" LIMIT 500').fetchall()
                    cols = [d[1] for d in conn.execute(f'PRAGMA table_info("{t_name}")').fetchall()]
                    for r_idx, r_vals in enumerate(rows):
                        row_dict = dict(zip(cols, r_vals))
                        r_date = to_en_digits(row_dict.get("date") or row_dict.get("created_at") or "")
                        _extract_from_blob(json.dumps(row_dict, ensure_ascii=False, default=str), r_date, f"سحب تلقائي ({t_name})", f"{t_name}_{r_idx}")
        except Exception:
            pass
        finally:
            conn.close()

    return candidates

def _build_clean_excel_bytes(df_monthly: pd.DataFrame, df_quarters: pd.DataFrame, year_val: int) -> tuple:
    try:
        import openpyxl
        out = io.BytesIO()
        with pd.ExcelWriter(out, engine="openpyxl") as writer:
            df_monthly.to_excel(writer, sheet_name=f"شهري_{year_val}", index=False)
            df_quarters.to_excel(writer, sheet_name=f"الأرباع_{year_val}", index=False)
        return out.getvalue(), f"احصاء_مرور_العارضة_{year_val}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    except Exception:
        csv_bytes = ("\ufeff" + df_monthly.to_csv(index=False)).encode("utf-8")
        return csv_bytes, f"احصاء_مرور_العارضة_{year_val}.csv", "text/csv"

# ================= حقن التنسيق البصري المتوافق مع role="tabpanel" =================
def _inject_ra_styles():
    st.markdown('<div id="ra-theme-scope" style="display:none;"></div>', unsafe_allow_html=True)
    S = 'body:not(#_ra1):not(#_ra2):not(#_ra3):not(#_ra4) div[role="tabpanel"]:has(#ra-theme-scope)'
    P = 'body:not(#_ra1):not(#_ra2):not(#_ra3):not(#_ra4) [data-baseweb="popover"]'
    V = 'body:not(#_ra1):not(#_ra2):not(#_ra3):not(#_ra4) [data-testid="stSelectboxVirtualDropdown"]'
    css_lines = [
        f'{S} h1, {S} h1 *, {S} h2, {S} h2 *, {S} h3, {S} h3 *, {S} h4, {S} h4 *, {S} h5, {S} h5 *, {S} h6, {S} h6 * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 800 !important; opacity: 1 !important; }}',
        f'{S} .ra-sec-title, {S} .ra-sec-title * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 800 !important; opacity: 1 !important; }}',
        f'{S} .ra-sec-title {{ background: #f0fdf4 !important; border: 1.5px solid #14532d !important; border-right: 6px solid #c5a059 !important; padding: 8px 12px !important; border-radius: 6px !important; margin: 10px 0 8px 0 !important; font-size: 1.02rem !important; direction: rtl !important; text-align: right !important; }}',
        f'{S} [data-testid="stMarkdownContainer"] p, {S} [data-testid="stMarkdownContainer"] li, {S} [data-testid="stMarkdownContainer"] span, {S} [data-testid="stMarkdownContainer"] strong, {S} [data-testid="stMarkdownContainer"] b, {S} [data-testid="stMarkdownContainer"] small, {S} [data-testid="stText"], {S} [data-testid="stText"] * {{ color: #111827 !important; -webkit-text-fill-color: #111827 !important; opacity: 1 !important; }}',
        f'{S} [data-testid="stCaptionContainer"], {S} [data-testid="stCaptionContainer"] * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 700 !important; opacity: 1 !important; }}',
        f'{S} [data-testid="stSelectbox"] label, {S} [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] *, {S} [data-testid="stTextInput"] label, {S} [data-testid="stTextInput"] [data-testid="stWidgetLabel"] *, {S} [data-testid="stTextArea"] label, {S} [data-testid="stTextArea"] [data-testid="stWidgetLabel"] *, {S} [data-testid="stDateInput"] label, {S} [data-testid="stDateInput"] [data-testid="stWidgetLabel"] *, {S} [data-testid="stNumberInput"] label, {S} [data-testid="stNumberInput"] [data-testid="stWidgetLabel"] *, {S} [data-testid="stFileUploader"] label, {S} [data-testid="stFileUploader"] [data-testid="stWidgetLabel"] * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 800 !important; opacity: 1 !important; }}',
        f'{S} [data-testid="stRadio"] *, {S} [data-testid="stRadio"] [data-testid="stWidgetLabel"] * {{ color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; opacity: 1 !important; }}',
        f'{S} [data-testid="stCheckbox"] * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 700 !important; opacity: 1 !important; }}',
        f'{S} [data-baseweb="input"], {S} [data-baseweb="base-input"], {S} [data-baseweb="textarea"], {S} [data-baseweb="select"] > div {{ background: #FFFFFF !important; background-color: #FFFFFF !important; border: 2px solid #14532d !important; border-radius: 8px !important; }}',
        f'{S} input, {S} textarea {{ background: transparent !important; color: #111827 !important; -webkit-text-fill-color: #111827 !important; caret-color: #14532d !important; font-weight: 700 !important; opacity: 1 !important; }}',
        f'{S} [data-baseweb="select"], {S} [data-baseweb="select"] * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; font-weight: 800 !important; opacity: 1 !important; }}',
        f'{S} [data-baseweb="select"] svg {{ fill: #14532d !important; color: #14532d !important; }}',
        f'{S} input::placeholder, {S} textarea::placeholder {{ color: #6b7280 !important; -webkit-text-fill-color: #6b7280 !important; opacity: 1 !important; }}',
        f'{S} [data-testid="stExpander"], {S} [data-testid="stExpander"] details, {S} [data-testid="stExpanderDetails"] {{ background: #FFFFFF !important; border-color: #14532d !important; border-radius: 8px !important; }}',
        f'{S} [data-testid="stExpander"] summary {{ background: linear-gradient(135deg, #059669 0%, #14532d 100%) !important; border-radius: 6px !important; padding: 8px 12px !important; }}',
        f'{S} [data-testid="stAlert"] {{ background: #f0fdf4 !important; border: 1.5px solid #14532d !important; }}',
        f'{S} [data-testid="stAlert"] * {{ color: #111827 !important; -webkit-text-fill-color: #111827 !important; opacity: 1 !important; }}',
        f'{S} pre, {S} code, {S} [data-testid="stCode"] pre, {S} [data-testid="stCode"] code, {S} [data-testid="stCode"] span {{ background: #f8fafc !important; color: #111827 !important; -webkit-text-fill-color: #111827 !important; }}',
        f'{S} pre {{ border: 1.5px solid #c5a059 !important; border-radius: 8px !important; }}',
        f'{S} [data-testid="stFileUploaderDropzone"] {{ background: #f8fafc !important; border: 2px dashed #14532d !important; border-radius: 8px !important; }}',
        f'{S} [data-testid="stFileUploaderDropzone"] span, {S} [data-testid="stFileUploaderDropzone"] small, {S} [data-testid="stFileUploaderDropzone"] div, {S} [data-testid="stFileUploaderFile"], {S} [data-testid="stFileUploaderFile"] * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; opacity: 1 !important; }}',
        f'{S} .ra-box {{ background: #FFFFFF !important; border: 2px solid #14532d !important; border-top: 6px solid #c5a059 !important; border-radius: 8px !important; padding: 16px !important; margin-bottom: 14px !important; direction: rtl !important; text-align: right !important; }}',
        f'{S} .ra-box, {S} .ra-box p, {S} .ra-box span, {S} .ra-box b, {S} .ra-box small {{ color: #111827 !important; -webkit-text-fill-color: #111827 !important; opacity: 1 !important; }}',
        f'{S} .ra-box h4, {S} .ra-box h4 * {{ color: #14532d !important; -webkit-text-fill-color: #14532d !important; }}',
        f'{S} .ra-box .ra-gold {{ color: #9a7b2c !important; -webkit-text-fill-color: #9a7b2c !important; font-weight: 800 !important; }}',
        f'{S} .stFormSubmitButton > button, {S} .stDownloadButton > button, {S} [data-testid="stFileUploaderDropzone"] button, {S} [data-testid="stNumberInput"] button, {S} [data-testid="stCode"] button {{ background: linear-gradient(135deg, #059669 0%, #14532d 100%) !important; border: 1.5px solid #c5a059 !important; }}',
        f'{S} button[data-baseweb="tab"], {S} button[data-baseweb="tab"] *, {S} .stButton > button, {S} .stButton > button *, {S} .stFormSubmitButton > button, {S} .stFormSubmitButton > button *, {S} .stDownloadButton > button, {S} .stDownloadButton > button *, {S} [data-testid="stPopover"] button, {S} [data-testid="stPopover"] button *, {S} [data-testid="stPopoverButton"], {S} [data-testid="stPopoverButton"] *, {S} [data-testid="stFileUploaderDropzone"] button, {S} [data-testid="stFileUploaderDropzone"] button *, {S} [data-testid="stExpander"] summary, {S} [data-testid="stExpander"] summary *, {S} [data-testid="stNumberInput"] button, {S} [data-testid="stNumberInput"] button *, {S} [data-testid="stCode"] button, {S} [data-testid="stCode"] button * {{ color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; fill: #FFFFFF !important; opacity: 1 !important; }}',
        f'{P} [data-baseweb="menu"], {P} ul[role="listbox"], {V}, {V} ul {{ background: #FFFFFF !important; background-color: #FFFFFF !important; }}',
        f'{P} [role="option"], {P} [role="option"] *, {V} [role="option"], {V} [role="option"] *, {V} li, {V} li * {{ color: #111827 !important; -webkit-text-fill-color: #111827 !important; font-weight: 700 !important; opacity: 1 !important; }}',
        f'{P} [role="option"]:hover, {P} [role="option"][aria-selected="true"], {V} [role="option"]:hover, {V} [role="option"][aria-selected="true"] {{ background: #dcfce7 !important; color: #14532d !important; -webkit-text-fill-color: #14532d !important; }}',
        f'{P} [data-baseweb="calendar"] {{ background: #FFFFFF !important; }}',
        f'{P} [data-baseweb="calendar"] div, {P} [data-baseweb="calendar"] span, {P} [data-baseweb="calendar"] button {{ color: #111827 !important; -webkit-text-fill-color: #111827 !important; opacity: 1 !important; }}',
        f'{P} [data-baseweb="calendar"] [aria-selected="true"], {P} [data-baseweb="calendar"] [aria-selected="true"] * {{ background: #14532d !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }}',
    ]
    st.markdown("<style>\n" + "\n".join(css_lines) + "\n</style>", unsafe_allow_html=True)

# ================= الواجهة الرئيسية للوحدة =================
def render_road_accidents(db_path=None, cloud_vault=None, current_officer_name="", archive_records=None):
    _inject_ra_styles()
    roads_list = get_roads_list(db_path)

    auto_candidates = _scan_internal_app_records(db_path, archive_records, roads_list)
    if auto_candidates:
        added_auto, _, _ = upsert_records(db_path, auto_candidates)
        if added_auto > 0:
            roads_list = get_roads_list(db_path)
            st.toast(f" تم سحب ({added_auto}) حادث تلقائياً من سجلات التطبيق!")

    tab_smart, tab_director, tab_official, tab_excel = st.tabs([
        " الرصد الذكي (بدون تعب)",
        " تقرير طريق لمدير الإدارة",
        " الشهري والأرباع ومقارنة الأعوام",
        " استيراد الإكسل وإدارة السجل",
    ])

    # ------------------------------------------------------------------
    # التبويب الأول: الرصد الذكي بدون تعب
    # ------------------------------------------------------------------
    with tab_smart:
        groq_key = _discover_groq_key()
        ai_badge = " الذكاء الاصطناعي (Groq) متصل وجاهز" if groq_key else " المحلل الفوري الذكي جاهز"
        st.caption(f"{ai_badge} | يفصل المواقع المكتوبة بعلامة ( / ) تلقائياً ويدعم أرقام أبشر (600...)")

        st.markdown('<div class="ra-sec-title">. لصق رسالة التكميل أو بلاغ الوردية (تعبئة وحفظ تلقائي)</div>', unsafe_allow_html=True)
        ai_col1, ai_col2 = st.columns([3, 1])
        with ai_col2:
            paste_date = st.date_input("تاريخ التكميل / الحوادث", value=date.today(), key="ra_paste_date")
        with ai_col1:
            raw_shift_msg = st.text_area(
                "الصق رسالة الواتساب أو التكميل هنا كما هي:",
                placeholder="مثال: الحزام الجنوبي / الحنبكة  تلفيات، وحادث إصابة طريق الأمير سلطان رقم 6003587612 مصابين ...",
                height=95,
                key="ra_shift_msg"
            )
        if st.button(" استخراج وحفظ الحوادث تلقائياً من النص", key="ra_run_ai_btn"):
            if not raw_shift_msg.strip():
                st.warning("الصق نص الرسالة أو البلاغ أولاً.")
            else:
                extracted_items = None
                engine_used = "المحلل الذكي الفوري"
                if groq_key:
                    extracted_items, ai_label = _parse_with_groq(raw_shift_msg, paste_date, roads_list, groq_key)
                    if extracted_items:
                        engine_used = ai_label
                if not extracted_items:
                    extracted_items = _parse_with_smart_regex(raw_shift_msg, paste_date, roads_list)

                expanded_batch = []
                for idx_i, it in enumerate(extracted_items):
                    ab_token = to_en_digits(it.get("absher_fatal") or it.get("absher_injury") or it.get("absher_damage") or "")
                    it["uid"] = f"ai_{ab_token}_{idx_i}" if ab_token else f"ai_{paste_date}_{idx_i}_{abs(hash(raw_shift_msg + str(idx_i))) % 100000}"
                    it["road_allocated"] = True
                    it["source"] = engine_used
                    expanded_batch.extend(expand_record_by_slash(it, roads_list))

                add_c, upd_c, skp_c = upsert_records(db_path, expanded_batch)
                st.success(f" تم الفرز والحفظ عبر ({engine_used})  أضيف: ({add_c}) | حُدث: ({upd_c}) | تُجنب تكراره: ({skp_c})")
                st.dataframe(pd.DataFrame(expanded_batch)[["date", "road", "damages", "injury_acc", "injured", "fatal_acc", "deaths", "fatal_injured", "drivers", "absher_injury", "absher_fatal"]], use_container_width=True)

        st.markdown('<div class="ra-sec-title">. الرصد السريع بضغطة واحدة (للمناوب من الجوال)</div>', unsafe_allow_html=True)
        q_c1, q_c2, q_c3 = st.columns([2, 1, 1])
        with q_c1:
            road_opts = roads_list + ["موقع آخر أو أكثر (يفصل بعلامة /)"]
            q_road_sel = st.selectbox("الموقع / الطريق", road_opts, key="ra_quick_road")
            q_road_manual = ""
            if q_road_sel == "موقع آخر أو أكثر (يفصل بعلامة /)":
                q_road_manual = st.text_input("اكتب اسم الموقع (إذا كتبت موقعين بينهما / سيتم فصلهما تلقائياً)", key="ra_quick_road_manual")
        with q_c2:
            q_date = st.date_input("التاريخ", value=date.today(), key="ra_quick_date")
        with q_c3:
            q_absher = st.text_input("رقم أبشر (600...) اختياري للتلفيات", key="ra_quick_absher")

        final_q_road = q_road_manual.strip() if q_road_sel == "موقع آخر أو أكثر (يفصل بعلامة /)" else q_road_sel

        b1, b2 = st.columns(2)
        with b1:
            if st.button(" +1 حادث تلفيات سريع (سائقَين)", use_container_width=True, key="ra_btn_plus1_dmg"):
                split_q = split_and_canonicalize_roads(final_q_road, roads_list)
                if not split_q:
                    st.error("حدد اسم الموقع أولاً.")
                else:
                    ab_clean = to_en_digits(q_absher)
                    uid_val = f"q_dmg_{ab_clean}" if ab_clean else f"q_dmg_{q_date}_{datetime.now().strftime('%H%M%S%f')}"
                    add_c, _, skp_c = upsert_records(db_path, [{
                        "uid": uid_val,
                        "date": str(q_date),
                        "road": " / ".join(split_q),
                        "road_allocated": True,
                        "damages": len(split_q),
                        "drivers": len(split_q) * 2,
                        "absher_damage": ab_clean,
                        "source": "رصد سريع (+1)",
                    }])
                    if skp_c:
                        st.warning(f"رقم الحادث ({ab_clean}) مسجل مسبقاً.")
                    else:
                        st.success(f" سُجل حادث تلفيات على ({' ، '.join(split_q)})")
        with b2:
            with st.expander(" /  تسجيل حادث إصابات أو وفاة بالتفصيل"):
                with st.form("ra_serious_form", clear_on_submit=True):
                    sc1, sc2, sc3 = st.columns(3)
                    with sc1:
                        s_kind = st.radio("نوع الحادث", ["إصابات", "وفاة"], horizontal=True)
                        s_drivers = st.number_input("عدد السائقين", min_value=1, value=2, step=1)
                    with sc2:
                        s_injured = st.number_input("عدد المصابين في الحادث", min_value=0, value=1, step=1)
                        s_deaths = st.number_input("عدد المتوفين (لحوادث الوفاة)", min_value=0, value=0, step=1)
                    with sc3:
                        s_absher = st.text_input("رقم الحادث في أبشر (600...) *")
                        s_notes = st.text_input("ملاحظات مختصرة")

                    if st.form_submit_button(" حفظ حادث الإصابة / الوفاة"):
                        ab_s = to_en_digits(s_absher)
                        split_q = split_and_canonicalize_roads(final_q_road, roads_list)
                        if not ab_s:
                            st.error("يرجى إدخال رقم الحادث المرصود في أبشر.")
                        elif not split_q:
                            st.error("يرجى تحديد الطريق / الموقع.")
                        else:
                            is_fatal = (s_kind == "وفاة" or int(s_deaths) > 0)
                            rec_s = {
                                "uid": f"absher_{ab_s}",
                                "date": str(q_date),
                                "road": " / ".join(split_q),
                                "road_allocated": True,
                                "damages": 0,
                                "injury_acc": 0 if is_fatal else 1,
                                "injured": 0 if is_fatal else max(1, int(s_injured)),
                                "fatal_acc": 1 if is_fatal else 0,
                                "deaths": max(1, int(s_deaths)) if is_fatal else 0,
                                "fatal_injured": int(s_injured) if is_fatal else 0,
                                "drivers": int(s_drivers),
                                "absher_injury": "" if is_fatal else ab_s,
                                "absher_fatal": ab_s if is_fatal else "",
                                "source": "رصد ميداني",
                                "notes": s_notes,
                            }
                            add_s, _, skp_s = upsert_records(db_path, [rec_s])
                            if skp_s:
                                st.warning(f" رقم أبشر ({ab_s}) محفوظ مسبقاً، لم يتم تكراره.")
                            else:
                                st.success(f" تم حفظ حادث ({'وفاة' if is_fatal else 'إصابات'}) رقم ({ab_s}) على ({' ، '.join(split_q)}).")

    # ------------------------------------------------------------------
    # التبويب الثاني: استعلام طريق فوري لمدير إدارة مرور جازان
    # ------------------------------------------------------------------
    with tab_director:
        records = load_all_records(db_path)
        roads_list = get_roads_list(db_path)

        _GENERIC_ROAD_WORDS = {
            "طريق", "شارع", "قريه", "قائم", "مفرق", "مدخل", "مثلث", "كوبري",
            "تقاطع", "دوار", "اشاره", "حي", "وادي", "جبل", "عقبه", "طلعه",
            "نزله", "خط", "منتزه", "حديقه", "سوق", "العام", "عام", "الرئيسي",
            "رئيسي", "الفرعي", "فرعي", "الداخلي", "الخارجي", "باتجاه", "اتجاه",
            "مقابل", "بجوار", "امام", "خلف", "قرب", "محافظه", "العارضه", "جازان"
        }

        def _strip_def_al(word: str) -> str:
            if word.startswith("ال") and len(word) >= 4 and word not in ("الله", "الذي", "التي", "الذين"):
                return word[2:]
            return word

        def _road_tokens(name: str) -> set:
            n = norm_ar(name)
            raw_words = [w for w in re.split(r"[\s\-/\\،,()]+", n) if w]
            tokens = set()
            for w in raw_words:
                w_clean = _strip_def_al(w)
                if w not in _GENERIC_ROAD_WORDS and w_clean not in _GENERIC_ROAD_WORDS and len(w_clean) >= 2:
                    tokens.add(w_clean)
            return tokens

        def _roads_are_related(target_rd: str, cand_rd: str, allow_branches: bool) -> bool:
            if not cand_rd:
                return False
            if not allow_branches:
                return norm_ar(target_rd) == norm_ar(cand_rd)
            nt, nc = norm_ar(target_rd), norm_ar(cand_rd)
            if nt == nc:
                return True
            t_toks = _road_tokens(target_rd)
            c_toks = _road_tokens(cand_rd)
            if t_toks and c_toks:
                return t_toks.issubset(c_toks)
            return (nt in nc) or (nc in nt)

        df = pd.DataFrame(records) if records else pd.DataFrame(columns=[
            "uid", "date", "road", "extra_roads", "road_allocated", "damages",
            "injury_acc", "injured", "fatal_acc", "deaths", "fatal_injured",
            "drivers", "absher_damage", "absher_injury", "absher_fatal", "source", "notes"
        ])

        num_fields = ["damages", "injury_acc", "injured", "fatal_acc", "deaths", "fatal_injured", "drivers"]
        for nf in num_fields:
            if nf not in df.columns:
                df[nf] = 0
            df[nf] = pd.to_numeric(df[nf], errors="coerce").fillna(0).astype(int)
        for sf in ["absher_damage", "absher_injury", "absher_fatal", "road", "notes", "source"]:
            if sf not in df.columns:
                df[sf] = ""
            df[sf] = df[sf].fillna("").astype(str)
        if "extra_roads" not in df.columns:
            df["extra_roads"] = [[] for _ in range(len(df))]
        if "road_allocated" not in df.columns:
            df["road_allocated"] = True

        today_d = date.today()
        if not df.empty:
            dt_parsed = pd.to_datetime(df["date"], errors="coerce")
            df["date_dt"] = dt_parsed.dt.date
            df["year_num"] = dt_parsed.dt.year.fillna(today_d.year).astype(int)
            rec_years = sorted(df["year_num"].dropna().unique().tolist())
        else:
            df["date_dt"] = pd.Series(dtype="object")
            df["year_num"] = pd.Series(dtype="int64")
            rec_years = []

        default_span_years = sorted(set(rec_years) | {2023, 2024, 2025, today_d.year})

        fc1, fc2 = st.columns([2, 2])
        with fc2:
            dir_period = st.radio(
                "الفترة الزمنية",
                ["من سنة إلى سنة", "كامل السجل", "هذا العام", "هذا الشهر", "اليوم", "فترة محددة"],
                index=0,
                horizontal=True,
                key="ra_dir_period_v2"
            )
            if dir_period == "من سنة إلى سنة":
                yc1, yc2 = st.columns(2)
                with yc1:
                    y_from = st.selectbox("من سنة", default_span_years, index=0, key="ra_dir_y_from")
                with yc2:
                    y_to = st.selectbox("إلى سنة", default_span_years, index=len(default_span_years) - 1, key="ra_dir_y_to")
                if y_from > y_to:
                    y_from, y_to = y_to, y_from
                d_from, d_to = date(int(y_from), 1, 1), date(int(y_to), 12, 31)
            elif dir_period == "اليوم":
                d_from, d_to = today_d, today_d
            elif dir_period == "هذا الشهر":
                d_from, d_to = date(today_d.year, today_d.month, 1), today_d
            elif dir_period == "هذا العام":
                d_from, d_to = date(today_d.year, 1, 1), today_d
            elif dir_period == "فترة محددة":
                dc1, dc2 = st.columns(2)
                with dc1:
                    d_from = st.date_input("من تاريخ", value=date(2023, 1, 1), key="ra_dir_from")
                with dc2:
                    d_to = st.date_input("إلى تاريخ", value=today_d, key="ra_dir_to")
            else:
                valid_dts = df["date_dt"].dropna() if not df.empty else pd.Series(dtype="object")
                d_from = valid_dts.min() if not valid_dts.empty else date(2023, 1, 1)
                d_to = valid_dts.max() if not valid_dts.empty else today_d

        period_df = df[(df["date_dt"] >= d_from) & (df["date_dt"] <= d_to)] if not df.empty else df

        all_clean_roads = []
        for r_item in roads_list:
            for sp in split_and_canonicalize_roads(r_item, roads_list):
                if sp not in all_clean_roads:
                    all_clean_roads.append(sp)
        if not df.empty:
            for _, r_row in df[df["road_allocated"] == True].iterrows():
                for sp in split_and_canonicalize_roads(r_row.get("road", ""), all_clean_roads):
                    if sp not in all_clean_roads:
                        all_clean_roads.append(sp)
                for er in (r_row.get("extra_roads") or []):
                    for sp in split_and_canonicalize_roads(er, all_clean_roads):
                        if sp not in all_clean_roads:
                            all_clean_roads.append(sp)

        with fc1:
            inc_branches = st.checkbox(
                " شمول التفرعات والمسميات المرتبطة بالطريق تلقائياً (مثل: عرق / طريق عرق / مفرق عرق)",
                value=True,
                key="ra_inc_branches"
            )

            def _row_hits_road(row_obj, target_name: str) -> bool:
                if not bool(row_obj.get("road_allocated", True)):
                    return False
                cands = [str(row_obj.get("road", ""))]
                ex = row_obj.get("extra_roads")
                if isinstance(ex, list):
                    cands.extend([str(x) for x in ex])
                return any(_roads_are_related(target_name, c, inc_branches) for c in cands)

            road_counts = {}
            for rn in all_clean_roads:
                if period_df.empty:
                    road_counts[rn] = 0
                else:
                    m_rn = period_df.apply(lambda r_o: _row_hits_road(r_o, rn), axis=1)
                    sub_rn = period_df[m_rn]
                    road_counts[rn] = int(sub_rn["damages"].sum() + sub_rn["injury_acc"].sum() + sub_rn["fatal_acc"].sum())

            sorted_roads = sorted(all_clean_roads, key=lambda r: (-road_counts.get(r, 0), all_clean_roads.index(r)))
            ALL_LABEL = "جميع الطرق والمواقع (شامل المحافظة)"
            ordered_roads = [ALL_LABEL] + sorted_roads
            all_period_total = int(period_df["damages"].sum() + period_df["injury_acc"].sum() + period_df["fatal_acc"].sum()) if not period_df.empty else 0

            sel_q_road = st.selectbox(
                "اختر الطريق المطلوب من مدير الإدارة",
                ordered_roads,
                format_func=lambda r: f"{r}    ({all_period_total} حادث)" if r == ALL_LABEL else f"{r}    ({road_counts.get(r, 0)})",
                key="ra_dir_road"
            )
            kw_search = st.text_input(
                " أو اكتب اسم طريق / قرية / رقم أبشر للبحث الحر الشامل (اختياري  مثل: عرق)",
                value="",
                key="ra_dir_kw_search"
            ).strip()

        if kw_search:
            kw_norm = norm_ar(kw_search)
            kw_words = [_strip_def_al(w) for w in kw_norm.split() if w]

            def _row_hits_kw(row_obj) -> bool:
                blob = " ".join([
                    str(row_obj.get("road", "")),
                    " ".join(row_obj.get("extra_roads") or []) if isinstance(row_obj.get("extra_roads"), list) else "",
                    str(row_obj.get("notes", "")),
                    str(row_obj.get("absher_fatal", "")),
                    str(row_obj.get("absher_injury", "")),
                    str(row_obj.get("absher_damage", "")),
                ])
                if not bool(row_obj.get("road_allocated", True)) and not re.search(r"\d{6,}", kw_norm):
                    return False
                bn = norm_ar(blob)
                b_tokens = [_strip_def_al(x) for x in re.split(r"[\s\-/\\،,()]+", bn) if x]
                return all((w in b_tokens or w in bn) for w in kw_words)

            sub = period_df[period_df.apply(_row_hits_kw, axis=1)].sort_values(by="date", ascending=False) if not period_df.empty else period_df
            active_road_title = f"بحث شامل: {kw_search}"
        elif sel_q_road == ALL_LABEL:
            sub = period_df.sort_values(by="date", ascending=False) if not period_df.empty else period_df
            active_road_title = ALL_LABEL
        else:
            if not period_df.empty:
                m_sel = period_df.apply(lambda r_o: _row_hits_road(r_o, sel_q_road), axis=1)
                sub = period_df[m_sel].sort_values(by="date", ascending=False)
            else:
                sub = period_df
            active_road_title = sel_q_road

        matched_variants = []
        if not sub.empty:
            for _, mr in sub[sub["road_allocated"] == True].iterrows():
                r_main = str(mr.get("road", "")).strip()
                if r_main and r_main not in matched_variants:
                    matched_variants.append(r_main)

        tot_dmg = int(sub["damages"].sum()) if not sub.empty else 0
        tot_inj_acc = int(sub["injury_acc"].sum()) if not sub.empty else 0
        tot_injured = int(sub["injured"].sum()) if not sub.empty else 0
        tot_fat_acc = int(sub["fatal_acc"].sum()) if not sub.empty else 0
        tot_deaths = int(sub["deaths"].sum()) if not sub.empty else 0
        tot_fat_inj = int(sub["fatal_injured"].sum()) if not sub.empty else 0
        tot_drivers = int(sub["drivers"].sum()) if not sub.empty else 0
        tot_all_acc = tot_dmg + tot_inj_acc + tot_fat_acc

        def _collect_ids_df(target_df, col_name):
            if target_df.empty:
                return "لا يوجد"
            vals = []
            for v in target_df[col_name].tolist():
                for tk in [x.strip() for x in str(v).split(" - ") if x.strip()]:
                    if tk not in vals:
                        vals.append(tk)
            return " - ".join(vals) if vals else "لا يوجد"

        def _collect_roads_df(filter_col):
            if sel_q_road != ALL_LABEL and not kw_search:
                return " ، ".join(matched_variants) if matched_variants else sel_q_road
            if sub.empty:
                return ""
            sub_r = sub[(sub[filter_col] > 0) & (sub["road_allocated"] == True)]["road"].unique().tolist()
            return " ، ".join(sub_r) if sub_r else (active_road_title if kw_search else "متفرقة بالمحافظة")

        dmg_absher = _collect_ids_df(sub, "absher_damage")
        inj_absher = _collect_ids_df(sub, "absher_injury")
        fat_absher = _collect_ids_df(sub, "absher_fatal")

        dmg_roads_str = _collect_roads_df("damages")
        inj_roads_str = _collect_roads_df("injury_acc")
        fat_roads_str = _collect_roads_df("fatal_acc")

        variants_note_html = ""
        if (sel_q_road != ALL_LABEL or kw_search) and len(matched_variants) > 1:
            variants_note_html = f"<p style='margin:4px 0 8px 0; font-size:0.92rem;'><b> المواقع والتفرعات المشمولة:</b> {html.escape(' ، '.join(matched_variants))}</p>"

        card_html = (
            f'<div class="ra-box">'
            f'<h4 style="color:#14532d; margin-top:0;">إحصائية الحوادث المرورية  {html.escape(active_road_title)}</h4>'
            f'<p class="ra-gold">الفترة من: {d_from} إلى: {d_to} | إجمالي الحوادث: ({tot_all_acc}) | إجمالي السائقين: ({tot_drivers})</p>'
            f'{variants_note_html}'
            f'<hr style="border-color:#c5a059;">'
            f'<p><b>. حوادث التلفيات:</b> ({tot_dmg}) حادث | <b>الطريق:</b> {html.escape(dmg_roads_str)}<br>'
            f'<span>أرقام الحوادث في نظام أبشر: <b>{html.escape(dmg_absher)}</b></span></p>'
            f'<p><b>. حوادث الإصابات:</b> ({tot_inj_acc}) حادث | <b>عدد المصابين:</b> ({tot_injured}) مصاب | <b>الطريق:</b> {html.escape(inj_roads_str)}<br>'
            f'<span>أرقام الحوادث في نظام أبشر: <b>{html.escape(inj_absher)}</b></span></p>'
            f'<p><b>. حوادث الوفيات:</b> ({tot_fat_acc}) حادث | <b>عدد المتوفين:</b> ({tot_deaths}) متوفى | <b>عدد المصابين في حوادث الوفيات:</b> ({tot_fat_inj}) مصاب | <b>الطريق:</b> {html.escape(fat_roads_str)}<br>'
            f'<span>أرقام الحوادث في نظام أبشر: <b>{html.escape(fat_absher)}</b></span></p>'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)

        # تنبيه توضيحي إذا كانت التلفيات في الإكسل مرصودة كإجمالي يومي بدون كتابة اسم الطريق أمامها
        if (sel_q_road != ALL_LABEL or kw_search) and tot_dmg == 0 and not period_df.empty:
            unalloc_dmg_sum = int(period_df[period_df["road_allocated"] == False]["damages"].sum())
            if unalloc_dmg_sum > 0:
                st.info(
                    f" ملاحظة حول ملفات الإكسل السابقة: يوجد ({unalloc_dmg_sum}) حادث تلفيات في هذه الفترة مسجل في الإكسل كرقم يومي عام للمحافظة بدون كتابة اسم الطريق أمامه في عمود (الموقع). الحوادث التي دُوّن أمامها اسم الطريق تظهر هنا تلقائياً."
                )

        # بناء جدول التوزيع السنوي للطريق (سنةً بسنة من سنة البداية إلى سنة النهاية)
        yr_range = list(range(int(d_from.year), int(d_to.year) + 1))
        yearly_data_rows = []
        yearly_html_trs = ""
        yearly_text_lines = []

        for y_item in yr_range:
            y_sub = sub[sub["year_num"] == y_item] if not sub.empty else pd.DataFrame()
            yd_dmg = int(y_sub["damages"].sum()) if not y_sub.empty else 0
            yd_iacc = int(y_sub["injury_acc"].sum()) if not y_sub.empty else 0
            yd_inj = int(y_sub["injured"].sum()) if not y_sub.empty else 0
            yd_facc = int(y_sub["fatal_acc"].sum()) if not y_sub.empty else 0
            yd_dth = int(y_sub["deaths"].sum()) if not y_sub.empty else 0
            yd_finj = int(y_sub["fatal_injured"].sum()) if not y_sub.empty else 0
            yd_drv = int(y_sub["drivers"].sum()) if not y_sub.empty else 0
            yd_tot = yd_dmg + yd_iacc + yd_facc

            y_ab_list = []
            if not y_sub.empty:
                for col_ab in ("absher_fatal", "absher_injury", "absher_damage"):
                    for v_ab in y_sub[col_ab].tolist():
                        for tk in [x.strip() for x in str(v_ab).split(" - ") if x.strip()]:
                            if tk not in y_ab_list:
                                y_ab_list.append(tk)
            y_ab_str = " - ".join(y_ab_list) if y_ab_list else ""

            yearly_data_rows.append((y_item, yd_tot, yd_dmg, yd_iacc, yd_inj, yd_facc, yd_dth, yd_finj, yd_drv, y_ab_str))
            yearly_html_trs += (
                f'<tr>'
                f'<td style="border:1px solid #888; padding:6px; font-weight:bold; color:#14532d;">{y_item}م</td>'
                f'<td style="border:1px solid #888; padding:6px; font-weight:bold;">{yd_tot}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_dmg}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_iacc}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_inj}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_facc}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_dth}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_finj}</td>'
                f'<td style="border:1px solid #888; padding:6px;">{yd_drv}</td>'
                f'<td style="border:1px solid #888; padding:6px; font-size:12px;">{html.escape(y_ab_str)}</td>'
                f'</tr>'
            )
            yearly_text_lines.append(
                f" عام {y_item}م: إجمالي ({yd_tot}) | تلفيات ({yd_dmg}) | إصابات ({yd_iacc} - مصابين: {yd_inj}) | "
                f"وفيات ({yd_facc} - متوفين: {yd_dth} / مصابين بالحادث: {yd_finj}) | أبشر: [{y_ab_str}]"
            )

        all_ab_combined = " - ".join([x for x in (fat_absher, inj_absher, dmg_absher) if x != "لا يوجد"]) or ""
        yearly_html_trs += (
            f'<tr style="background:#fefce8; font-weight:bold;">'
            f'<td style="border:1.5px solid #14532d; padding:7px; color:#14532d;">الإجمالي العام</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_all_acc}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_dmg}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_inj_acc}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_injured}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_fat_acc}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_deaths}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_fat_inj}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px;">{tot_drivers}</td>'
            f'<td style="border:1.5px solid #14532d; padding:7px; font-size:12px;">{html.escape(all_ab_combined)}</td>'
            f'</tr>'
        )

        st.markdown('<div class="ra-sec-title"> التوزيع السنوي للحوادث على الطريق المختار (سنةً بسنة)</div>', unsafe_allow_html=True)
        yearly_box_html = (
            f'<div class="ra-box" style="overflow-x:auto; padding:12px;">'
            f'<table style="width:100%; border-collapse:collapse; text-align:center; font-size:13.5px; background:#FFFFFF; color:#111827;">'
            f'<thead><tr style="border-bottom:3px solid #c5a059;">'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">السنة</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">الإجمالي</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">التلفيات</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">ح/ الإصابات</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">المصابين</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">ح/ الوفيات</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">المتوفين</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">مصابين الوفاة</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">السائقين</th>'
            f'<th style="border:1.5px solid #14532d; padding:7px; color:#14532d;">أرقام الحوادث (أبشر)</th>'
            f'</tr></thead><tbody>{yearly_html_trs}</tbody></table></div>'
        )
        st.markdown(yearly_box_html, unsafe_allow_html=True)

        fatal_rows = sub[sub["fatal_acc"] > 0] if not sub.empty else pd.DataFrame()
        fatal_lines = []
        for _, f_r in fatal_rows.iterrows():
            fatal_lines.append(
                f" حادث وفاة رقم أبشر ({f_r['absher_fatal'] or 'غير مدون'}) | التاريخ: {f_r['date']} | "
                f"الطريق: {f_r['road']} | المتوفين: ({int(f_r['deaths'])}) | المصابين في نفس الحادث: ({int(f_r['fatal_injured'])})"
            )
        fatal_breakdown = "\n".join(fatal_lines) if fatal_lines else "لا توجد حوادث وفيات في هذه الفترة"

        inj_rows = sub[sub["injury_acc"] > 0] if not sub.empty else pd.DataFrame()
        inj_lines = []
        for _, i_r in inj_rows.iterrows():
            inj_lines.append(
                f" حادث إصابة رقم أبشر ({i_r['absher_injury'] or 'غير مدون'}) | التاريخ: {i_r['date']} | "
                f"الطريق: {i_r['road']} | عدد المصابين: ({int(i_r['injured'])})"
            )

        if fatal_lines:
            st.markdown("**تفصيل حوادث الوفيات (كل حادث بعدد متوفيه ومصابيه ورقم أبشر):**")
            for fl in fatal_lines:
                st.write(fl)
        if inj_lines:
            with st.expander(f"عرض تفصيل حوادث الإصابات ({len(inj_lines)} قيد)"):
                for il in inj_lines:
                    st.write(il)

        yearly_text_block = "\n".join(yearly_text_lines)
        director_msg = (
            f"إحصائية الحوادث المرورية - قسم مرور محافظة العارضة\n"
            f"الطريق / النطاق: {active_road_title}\n"
            f"الفترة: من {d_from} إلى {d_to} | إجمالي الحوادث: ({tot_all_acc}) | عدد السائقين: ({tot_drivers})\n"
            f"----------------------------------------\n"
            f"1) حوادث التلفيات: ({tot_dmg})\n"
            f"   - الطريق: {dmg_roads_str}\n"
            f"   - أرقام أبشر: [{dmg_absher}]\n\n"
            f"2) حوادث الإصابات: ({tot_inj_acc})\n"
            f"   - الطريق: {inj_roads_str}\n"
            f"   - عدد المصابين: ({tot_injured})\n"
            f"   - أرقام أبشر: [{inj_absher}]\n\n"
            f"3) حوادث الوفيات: ({tot_fat_acc})\n"
            f"   - الطريق: {fat_roads_str}\n"
            f"   - عدد المتوفين: ({tot_deaths}) | عدد المصابين في الحادث: ({tot_fat_inj})\n"
            f"   - أرقام أبشر: [{fat_absher}]\n"
            f"----------------------------------------\n"
            f"التوزيع السنوي على الطريق:\n{yearly_text_block}\n"
            f"----------------------------------------\n"
            f"تفصيل حوادث الوفيات:\n{fatal_breakdown}"
        )
        st.markdown("** بيان رسمي جاهز للنسخ والإرسال لمدير الإدارة (اضغط أيقونة النسخ أعلى المربع):**")
        st.code(director_msg, language=None)

        with st.expander(" طباعة كشف رسمي A4 لمدير الإدارة (شامل الجدول السنوي 2023-2026 بهوية أخضر وذهبي)"):
            detail_rows_html = ""
            serious_or_alloc = sub[sub["road_allocated"] == True] if not sub.empty else pd.DataFrame()
            for idx_r, (_, r_it) in enumerate(serious_or_alloc.iterrows(), start=1):
                ab_combined = " | ".join([x for x in (r_it["absher_fatal"], r_it["absher_injury"], r_it["absher_damage"]) if x]) or ""
                detail_rows_html += (
                    f"<tr><td>{idx_r}</td><td>{html.escape(str(r_it['date']))}</td>"
                    f"<td>{html.escape(str(r_it['road']))}</td>"
                    f"<td>{int(r_it['damages'])}</td>"
                    f"<td>{int(r_it['injury_acc'])} ({int(r_it['injured'])} مصاب)</td>"
                    f"<td>{int(r_it['fatal_acc'])} ({int(r_it['deaths'])} متوفى / {int(r_it['fatal_injured'])} مصاب)</td>"
                    f"<td>{int(r_it['drivers'])}</td>"
                    f"<td><b>{html.escape(ab_combined)}</b></td></tr>"
                )
            if not detail_rows_html:
                detail_rows_html = "<tr><td colspan='8'>لا توجد حوادث مفصلة مسجلة لهذا النطاق في الفترة المحددة</td></tr>"

            a4_html = f"""
            <div dir="rtl" style="font-family: Tahoma, Arial, sans-serif; background:#FFFFFF; color:#111; padding:18px; border:2px solid #14532d; border-top:6px solid #c5a059;">
                <style>
                    @media print {{ .no-print {{ display:none !important; }} body {{ background:#FFFFFF !important; }} }}
                    table.pt {{ width:100%; border-collapse:collapse; margin-top:10px; font-size:12px; }}
                    table.pt th {{ background:#FFFFFF; color:#14532d; border:1.5px solid #14532d; border-bottom:3px solid #c5a059; padding:6px; }}
                    table.pt td {{ border:1px solid #777; padding:5px; text-align:center; }}
                </style>
                <div class="no-print" style="text-align:left; margin-bottom:8px;">
                    <button onclick="window.print()" style="background:#14532d; color:#fff; border:2px solid #c5a059; padding:7px 16px; border-radius:6px; cursor:pointer; font-weight:bold;">
                         طباعة تقرير الطريق الشامل (A4)
                    </button>
                </div>
                <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #c5a059; padding-bottom:10px;">
                    <div style="line-height:1.6; font-weight:bold; color:#14532d; font-size:13.5px;">
                        المملكة العربية السعودية<br>وزارة الداخلية - الأمن العام<br>إدارة مرور منطقة جازان<br>قسم مرور محافظة العارضة - وحدة الحوادث
                    </div>
                    <div style="text-align:center;">
                        <h3 style="margin:0; color:#14532d;">إحصائية الحوادث المرورية المرصودة في نظام أبشر</h3>
                        <p style="margin:5px 0 0 0; color:#9a7b2c; font-weight:bold;">الطريق: {html.escape(active_road_title)} | من {d_from} إلى {d_to}</p>
                    </div>
                </div>
                <h4 style="color:#14532d; margin:12px 0 4px 0;">أولاً: الملخص الإجمالي للفترة:</h4>
                <table class="pt">
                    <thead>
                        <tr><th>الفئة</th><th>عدد الحوادث</th><th>الطريق / التفرعات</th><th>التفصيل البشري</th><th>أرقام الحوادث في أبشر</th></tr>
                    </thead>
                    <tbody>
                        <tr><td><b>حوادث التلفيات</b></td><td>{tot_dmg}</td><td>{html.escape(dmg_roads_str)}</td><td></td><td>{html.escape(dmg_absher)}</td></tr>
                        <tr><td><b>حوادث الإصابات</b></td><td>{tot_inj_acc}</td><td>{html.escape(inj_roads_str)}</td><td>المصابين: ({tot_injured})</td><td>{html.escape(inj_absher)}</td></tr>
                        <tr><td><b>حوادث الوفيات</b></td><td>{tot_fat_acc}</td><td>{html.escape(fat_roads_str)}</td><td>المتوفين: ({tot_deaths}) | المصابين بالحادث: ({tot_fat_inj})</td><td>{html.escape(fat_absher)}</td></tr>
                    </tbody>
                </table>
                <h4 style="color:#14532d; margin:14px 0 4px 0;">ثانياً: التوزيع السنوي للحوادث على الطريق ({d_from.year}م - {d_to.year}م):</h4>
                <table class="pt">
                    <thead>
                        <tr><th>السنة</th><th>الإجمالي</th><th>التلفيات</th><th>ح/ الإصابات</th><th>المصابين</th><th>ح/ الوفيات</th><th>المتوفين</th><th>مصابين الوفاة</th><th>السائقين</th><th>أرقام الحوادث (أبشر)</th></tr>
                    </thead>
                    <tbody>{yearly_html_trs}</tbody>
                </table>
                <h4 style="color:#14532d; margin:14px 0 4px 0;">ثالثاً: البيان التفصيلي للحوادث (إجمالي السائقين: {tot_drivers}):</h4>
                <table class="pt">
                    <thead>
                        <tr><th>م</th><th>التاريخ</th><th>الطريق</th><th>التلفيات</th><th>الإصابات</th><th>الوفيات</th><th>السائقين</th><th>رقم الحادث (أبشر)</th></tr>
                    </thead>
                    <tbody>{detail_rows_html}</tbody>
                </table>
            </div>
            """
            components.html(a4_html, height=620, scrolling=True)

    # ------------------------------------------------------------------
    # التبويب الثالث: الجدول الشهري (1-31) والأرباع ومقارنة الأعوام
    # ------------------------------------------------------------------
    with tab_official:
        records = load_all_records(db_path)
        df_all = pd.DataFrame(records) if records else pd.DataFrame(columns=[
            "date", "road", "road_allocated", "damages", "injury_acc", "injured",
            "fatal_acc", "deaths", "fatal_injured", "drivers", "absher_fatal", "absher_injury"
        ])
        if not df_all.empty:
            dt_series = pd.to_datetime(df_all["date"], errors="coerce")
            df_all["year"] = dt_series.dt.year.fillna(date.today().year).astype(int)
            df_all["month"] = dt_series.dt.month.fillna(date.today().month).astype(int)
            df_all["day"] = dt_series.dt.day.fillna(1).astype(int)
            avail_years = sorted(df_all["year"].unique().tolist(), reverse=True)
        else:
            avail_years = [date.today().year]

        if date.today().year not in avail_years:
            avail_years = [date.today().year] + avail_years

        view_mode = st.radio(
            "اختر الكشف المطلوب:",
            [" الكشف الشهري اليومي (1 - 31)", " إحصاء الأرباع الأربعة", " مقارنة الأعوام ونسب التغير %"],
            horizontal=True,
            key="ra_official_view"
        )

        if view_mode == " الكشف الشهري اليومي (1 - 31)":
            mc1, mc2 = st.columns(2)
            with mc1:
                sel_yr = st.selectbox("السنة", avail_years, key="ra_m_yr")
            with mc2:
                sel_mo = st.selectbox("الشهر", list(range(1, 13)), index=date.today().month - 1, format_func=lambda m: f"{m} - {AR_MONTHS[m]}", key="ra_m_mo")

            days_in_mo = calendar.monthrange(int(sel_yr), int(sel_mo))[1]
            sub_m = df_all[(df_all["year"] == sel_yr) & (df_all["month"] == sel_mo)] if not df_all.empty else pd.DataFrame()

            month_rows = []
            for d_num in range(1, days_in_mo + 1):
                d_grp = sub_m[sub_m["day"] == d_num] if not sub_m.empty else pd.DataFrame()
                locs, ab_f_list, ab_i_list = [], [], []
                if not d_grp.empty:
                    locs = [str(r) for r in d_grp[d_grp["road_allocated"] == True]["road"].unique().tolist() if str(r).strip()]
                    ab_f_list = [str(x) for x in d_grp["absher_fatal"].tolist() if str(x).strip()]
                    ab_i_list = [str(x) for x in d_grp["absher_injury"].tolist() if str(x).strip()]

                month_rows.append({
                    "اليوم": f"{d_num:02d} {AR_MONTHS[sel_mo]} , {sel_yr}",
                    "عدد التلفيات": int(d_grp["damages"].sum()) if not d_grp.empty else 0,
                    "عدد حوادث الإصابات": int(d_grp["injury_acc"].sum()) if not d_grp.empty else 0,
                    "عدد المصابين": int(d_grp["injured"].sum()) if not d_grp.empty else 0,
                    "عدد حوادث الوفيات": int(d_grp["fatal_acc"].sum()) if not d_grp.empty else 0,
                    "عدد المتوفين": int(d_grp["deaths"].sum()) if not d_grp.empty else 0,
                    "مصابين حوادث الوفاة": int(d_grp["fatal_injured"].sum()) if not d_grp.empty else 0,
                    "عدد السائقين": int(d_grp["drivers"].sum()) if not d_grp.empty else 0,
                    "الموقع": " ، ".join(dict.fromkeys(locs)),
                    "رقم حادث الوفاة": " - ".join(dict.fromkeys(ab_f_list)),
                    "رقم حادث الإصابة": " - ".join(dict.fromkeys(ab_i_list)),
                })

            df_m_view = pd.DataFrame(month_rows)
            num_cols = ["عدد التلفيات", "عدد حوادث الإصابات", "عدد المصابين", "عدد حوادث الوفيات", "عدد المتوفين", "مصابين حوادث الوفاة", "عدد السائقين"]
            tot_row = {c: int(df_m_view[c].sum()) for c in num_cols}
            tot_row.update({"اليوم": "المجموع", "الموقع": "", "رقم حادث الوفاة": "", "رقم حادث الإصابة": ""})
            df_m_full = pd.concat([df_m_view, pd.DataFrame([tot_row])], ignore_index=True)
            st.dataframe(df_m_full, use_container_width=True, height=520)

        elif view_mode == " إحصاء الأرباع الأربعة":
            q_yr = st.selectbox("اختر السنة لعرض الأرباع الأربعة", avail_years, key="ra_q_yr")
            sub_y = df_all[df_all["year"] == q_yr] if not df_all.empty else pd.DataFrame()

            quarters_def = [
                ("الربع الأول", [1, 2, 3]),
                ("الربع الثاني", [4, 5, 6]),
                ("الربع الثالث", [7, 8, 9]),
                ("الربع الرابع", [10, 11, 12]),
            ]
            q_rows = []
            for q_name, q_months in quarters_def:
                q_dmg = q_iacc = q_inj = q_facc = q_dth = q_drv = q_finj = 0
                for m_num in q_months:
                    m_grp = sub_y[sub_y["month"] == m_num] if not sub_y.empty else pd.DataFrame()
                    d1 = int(m_grp["damages"].sum()) if not m_grp.empty else 0
                    d2 = int(m_grp["injury_acc"].sum()) if not m_grp.empty else 0
                    d3 = int(m_grp["injured"].sum()) if not m_grp.empty else 0
                    d4 = int(m_grp["fatal_acc"].sum()) if not m_grp.empty else 0
                    d5 = int(m_grp["deaths"].sum()) if not m_grp.empty else 0
                    d6 = int(m_grp["drivers"].sum()) if not m_grp.empty else 0
                    d7 = int(m_grp["fatal_injured"].sum()) if not m_grp.empty else 0
                    q_dmg += d1; q_iacc += d2; q_inj += d3; q_facc += d4; q_dth += d5; q_drv += d6; q_finj += d7
                    q_rows.append({
                        "الربع": q_name, "الشهر": AR_MONTHS[m_num],
                        "التلفيات": d1, "ح/ الإصابات": d2, "المصابين": d3,
                        "ح/ الوفيات": d4, "المتوفين": d5, "السائقين": d6, "مصابين حوادث الوفاة": d7
                    })
                q_rows.append({
                    "الربع": q_name, "الشهر": f" مجموع {q_name}",
                    "التلفيات": q_dmg, "ح/ الإصابات": q_iacc, "المصابين": q_inj,
                    "ح/ الوفيات": q_facc, "المتوفين": q_dth, "السائقين": q_drv, "مصابين حوادث الوفاة": q_finj
                })

            df_q_view = pd.DataFrame(q_rows)
            st.dataframe(df_q_view, use_container_width=True, height=580)
            xl_bytes, xl_name, xl_mime = _build_clean_excel_bytes(df_q_view, df_q_view, q_yr)
            st.download_button(
                " تحميل كشف الأرباع كملف Excel نظيف (بدون مراجع خارجية)",
                data=xl_bytes, file_name=xl_name, mime=xl_mime,
            )

        else:
            baselines = _load_meta(db_path, META_BASELINES_KEY, {})
            all_cmp_years = sorted(set(avail_years) | {int(k) for k in baselines.keys()}, reverse=True)
            if len(all_cmp_years) < 2:
                all_cmp_years = sorted(set(all_cmp_years) | {date.today().year - 1}, reverse=True)

            yc1, yc2 = st.columns(2)
            with yc1:
                yr_base = st.selectbox("السنة السابقة (سنة الأساس)", all_cmp_years, index=min(1, len(all_cmp_years) - 1), key="ra_cmp_y1")
            with yc2:
                yr_curr = st.selectbox("السنة الحالية (سنة المقارنة)", all_cmp_years, index=0, key="ra_cmp_y2")

            def _year_totals(y_target: int) -> dict:
                sub_t = df_all[df_all["year"] == y_target] if not df_all.empty else pd.DataFrame()
                if not sub_t.empty:
                    return {
                        "التلفيات": int(sub_t["damages"].sum()),
                        "حوادث الإصابات": int(sub_t["injury_acc"].sum()),
                        "المصابين": int(sub_t["injured"].sum()),
                        "حوادث الوفيات": int(sub_t["fatal_acc"].sum()),
                        "المتوفين": int(sub_t["deaths"].sum()),
                        "عدد السائقين": int(sub_t["drivers"].sum()),
                        "مصابين حوادث الوفاة": int(sub_t["fatal_injured"].sum()),
                    }
                b_val = baselines.get(str(y_target), {})
                return {
                    "التلفيات": int(b_val.get("damages", 0)),
                    "حوادث الإصابات": int(b_val.get("injury_acc", 0)),
                    "المصابين": int(b_val.get("injured", 0)),
                    "حوادث الوفيات": int(b_val.get("fatal_acc", 0)),
                    "المتوفين": int(b_val.get("deaths", 0)),
                    "عدد السائقين": int(b_val.get("drivers", 0)),
                    "مصابين حوادث الوفاة": int(b_val.get("fatal_injured", 0)),
                }

            t_base = _year_totals(int(yr_base))
            t_curr = _year_totals(int(yr_curr))

            cmp_rows = []
            for metric_name in ["التلفيات", "حوادث الإصابات", "المصابين", "حوادث الوفيات", "المتوفين", "عدد السائقين", "مصابين حوادث الوفاة"]:
                v1 = t_base[metric_name]
                v2 = t_curr[metric_name]
                diff = v2 - v1
                pct = f"{((diff / v1) * 100):+.1f}%" if v1 > 0 else ("0.0%" if v2 == 0 else "+100%")
                cmp_rows.append({
                    "المؤشر المروري": metric_name,
                    f"إجمالي عام {yr_base}م": v1,
                    f"إجمالي عام {yr_curr}م": v2,
                    "الفرق": diff,
                    "نسبة التغير %": pct,
                })
            st.dataframe(pd.DataFrame(cmp_rows), use_container_width=True)

            chart_df = pd.DataFrame({
                f"عام {yr_base}": [t_base[k] for k in ["التلفيات", "حوادث الإصابات", "المصابين", "حوادث الوفيات", "المتوفين"]],
                f"عام {yr_curr}": [t_curr[k] for k in ["التلفيات", "حوادث الإصابات", "المصابين", "حوادث الوفيات", "المتوفين"]],
            }, index=["التلفيات", "حوادث الإصابات", "المصابين", "حوادث الوفيات", "المتوفين"])
            st.bar_chart(chart_df)

            with st.expander(" إدخال إجمالي سنة سابقة يدوياً (مثل 2022 أو 2023) في حال لم ترفع ملف الإكسل الخاص بها"):
                with st.form("ra_baseline_form"):
                    bc1, bc2, bc3, bc4 = st.columns(4)
                    with bc1:
                        b_yr = st.number_input("السنة", min_value=2018, max_value=2035, value=2023, step=1)
                        b_dmg = st.number_input("إجمالي التلفيات", min_value=0, value=806, step=1)
                    with bc2:
                        b_iacc = st.number_input("حوادث الإصابات", min_value=0, value=41, step=1)
                        b_inj = st.number_input("المصابين", min_value=0, value=69, step=1)
                    with bc3:
                        b_facc = st.number_input("حوادث الوفيات", min_value=0, value=18, step=1)
                        b_dth = st.number_input("المتوفين", min_value=0, value=26, step=1)
                    with bc4:
                        b_drv = st.number_input("عدد السائقين", min_value=0, value=1641, step=1)
                        b_finj = st.number_input("مصابين حوادث الوفاة", min_value=0, value=21, step=1)
                    if st.form_submit_button(" حفظ إجمالي السنة للمقارنة"):
                        baselines[str(int(b_yr))] = {
                            "damages": int(b_dmg), "injury_acc": int(b_iacc), "injured": int(b_inj),
                            "fatal_acc": int(b_facc), "deaths": int(b_dth), "drivers": int(b_drv), "fatal_injured": int(b_finj)
                        }
                        _save_meta(db_path, META_BASELINES_KEY, baselines)
                        st.success(f"تم حفظ إجمالي عام {int(b_yr)}م للمقارنات السنوية.")
                        _rerun()

    # ------------------------------------------------------------------
    # التبويب الرابع: استيراد ملف الإكسل الحالي + إدارة السجل والطرق
    # ------------------------------------------------------------------
    with tab_excel:
        st.markdown('<div class="ra-sec-title"> استيراد ملفات الإكسل للأعوام (2023 - 2026) دفعة واحدة أو منفردة</div>', unsafe_allow_html=True)
        st.caption("اختر جميع ملفات الإكسل (2023، 2024، 2025، 2026) معاً وتأكد من سنة كل ملف؛ يوحّد النظام المسميات مثل (عرق / طريق عرق / قرية عرق) ويفصل المواقع المكتوبة بعلامة ( / أو فاصلة أو سطر جديد ) تلقائياً.")

        wipe_old_xl = st.checkbox(
            " مسح بيانات الإكسل السابقة المتداخلة قبل الاستيراد الجديد (موصى به لتصحيح التواريخ)",
            value=True,
            key="ra_wipe_old_xl"
        )

        xl_files = st.file_uploader(
            "اختر ملف أو أكثر من ملفات الإكسل (.xlsx)",
            type=["xlsx"],
            accept_multiple_files=True,
            key="ra_xl_multi_uploader"
        )

        file_configs = []
        if xl_files:
            st.markdown("**تأكيد سنة كل ملف قبل الاستيراد:**")
            for idx_f, uf in enumerate(xl_files):
                f_bytes = uf.getvalue()
                guessed_yr = detect_workbook_year(f_bytes, uf.name, date.today().year)
                fc1, fc2 = st.columns([3, 1])
                with fc1:
                    st.write(f" **{uf.name}**")
                with fc2:
                    chosen_yr = st.number_input(
                        f"سنة الملف #{idx_f + 1}",
                        min_value=2018,
                        max_value=2035,
                        value=int(guessed_yr),
                        step=1,
                        key=f"ra_yr_file_{idx_f}_{uf.name}"
                    )
                file_configs.append((uf.name, f_bytes, int(chosen_yr)))

            if st.button(" بدء استيراد وفحص جميع الملفات المختارة الآن", key="ra_xl_import_btn"):
                if wipe_old_xl:
                    kept_non_xl = [
                        r for r in _load_meta(db_path, META_RECORDS_V2, [])
                        if not str(r.get("uid", "")).startswith("xl_")
                    ]
                    _save_meta(db_path, META_RECORDS_V2, kept_non_xl)
                    _save_meta(db_path, META_ROADS_KEY, [])
                    roads_list = get_roads_list(db_path)

                summary_rows = []
                all_batch_recs = []
                all_batch_roads = []
                for f_name, f_bytes, f_yr in file_configs:
                    try:
                        p_recs, p_roads, p_months = parse_aridah_excel(f_bytes, f_name, f_yr, roads_list, force_year=True)
                        all_batch_recs.extend(p_recs)
                        for rd in p_roads:
                            if rd not in all_batch_roads:
                                all_batch_roads.append(rd)
                        summary_rows.append({
                            "الملف": f_name,
                            "السنة المعتمدة": f_yr,
                            "الشهور المقروءة": len(p_months),
                            "إجمالي التلفيات": sum(int(x.get("damages", 0)) for x in p_recs),
                            "حوادث الإصابات": sum(int(x.get("injury_acc", 0)) for x in p_recs),
                            "المصابين": sum(int(x.get("injured", 0)) for x in p_recs),
                            "حوادث الوفيات": sum(int(x.get("fatal_acc", 0)) for x in p_recs),
                            "المتوفين": sum(int(x.get("deaths", 0)) for x in p_recs),
                            "مصابين حوادث الوفاة": sum(int(x.get("fatal_injured", 0)) for x in p_recs),
                        })
                    except Exception as xl_err:
                        st.error(f"تعذر قراءة الملف ({f_name}): {xl_err}")

                if all_batch_recs:
                    add_x, upd_x, _ = upsert_records(db_path, all_batch_recs)
                    _register_discovered_roads(db_path, all_batch_roads)
                    st.success(f" اكتمل الاستيراد النظيف بنجاح! السجلات المضافة: ({add_x}) | المحدثة: ({upd_x}) | المواقع المعتمدة: ({len(all_batch_roads)})")
                    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True)
                elif summary_rows:
                    st.warning("لم يتم العثور على صفوف حوادث داخل أوراق الشهور في الملفات المرفوعة.")

        st.markdown('<div class="ra-sec-title"> إضافة موقع / طريق جديد للقائمة المنسدلة (يدعم الفصل بعلامة /)</div>', unsafe_allow_html=True)
        nr_c1, nr_c2 = st.columns([3, 1])
        with nr_c1:
            new_rd_txt = st.text_input("اسم الطريق أو الموقع الجديد (مثال: طريق العبادل / قرية دبير)", key="ra_manage_new_road").strip()
        with nr_c2:
            st.write("")
            if st.button("إضافة للقائمة", key="ra_manage_add_road_btn") and new_rd_txt:
                parts_to_add = split_and_canonicalize_roads(new_rd_txt, roads_list)
                if parts_to_add:
                    _register_discovered_roads(db_path, parts_to_add)
                    st.success(f"تمت إضافة: ({' ، '.join(parts_to_add)}) كطرق مستقلة في القائمة.")
                    _rerun()

        st.markdown('<div class="ra-sec-title"> مراجعة السجل أو حذف قيد خاطئ</div>', unsafe_allow_html=True)
        all_recs = load_all_records(db_path)
        if all_recs:
            df_mng = pd.DataFrame(all_recs)
            st.dataframe(
                df_mng[["date", "road", "damages", "injury_acc", "injured", "fatal_acc", "deaths", "fatal_injured", "drivers", "absher_injury", "absher_fatal", "source"]],
                use_container_width=True,
                height=320,
            )
            del_opts = ["اختر قيداً لحذفه..."] + [
                f"{r['uid']} | {r['date']} | {r['road']} (تلفيات:{r['damages']} إصابات:{r['injury_acc']} وفيات:{r['fatal_acc']})"
                for r in all_recs[:250]
            ]
            sel_del = st.selectbox("حذف قيد محدد", del_opts, key="ra_del_uid_sel")
            if sel_del != "اختر قيداً لحذفه..." and st.button(" تأكيد حذف القيد المحدد", key="ra_del_uid_btn"):
                target_uid = sel_del.split(" | ")[0]
                kept = [r for r in all_recs if r["uid"] != target_uid]
                _save_meta(db_path, META_RECORDS_V2, kept)
                st.success("تم حذف القيد بنجاح.")
                _rerun()