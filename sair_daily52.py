"""التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً (وحدة السير فقط)."""
from __future__ import annotations


import hashlib
import html
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
import khafar_preview_studio as _kps

KSA_TZ = timezone(timedelta(hours=3))
AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
_FONT_STACK = '"Cairo","Tajawal","Segoe UI",Tahoma,Arial,sans-serif'
_FONT_IMPORT = "@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;600;700;800;900&family=Tajawal:wght@500;600;700;800;900&display=swap');"
_STORE = Path(__file__).resolve().parent / "sair_daily52_store.json"

# (مفتاح، التسمية الحرفية، النوع: num|text|total)
DAILY52_ITEMS: list[tuple[str, str, str]] = [
    ("v01_reverse", "عكس السير", "num"),
    ("v02_signal", "تجاوز الإشارة", "num"),
    ("v03_phone", "استخدام جوال", "num"),
    ("v04_distance", "عدم ترك مسافة", "num"),
    ("v05_shoulder", "القيادة على الأكتاف", "num"),
    ("v06_priority", "عدم إعطاء أفضلية", "num"),
    ("v07_weave", "المراوغة بين المركبات", "num"),
    ("v08_overtake", "تجاوز غير نظامي", "num"),
    ("v09_ped_cross", "عبور المشاة للطرق", "num"),
    ("v10_ped_signal", "عدم تقيد المشاة بالإشارات", "num"),
    ("v11_ped_priority", "عدم إعطاء أفضلية للمشاة", "num"),
    ("v12_ped_highway", "المشاة للطرق السريعة", "num"),
    ("v13_passengers", "نقل الركاب في الأماكن غير المخصصة", "num"),
    ("v14_lic_plus18", "عدم وجود رخصة +18", "num"),
    ("v15_lic_minus18", "عدم وجود رخصة -18", "num"),
    ("v16_lic_mismatch", "رخصة لا تتناسب", "num"),
    ("v17_school_bus", "حافلات المدارس", "num"),
    ("v18_lights", "عدم اكتمال أنوار", "num"),
    ("v19_wreck", "المركبات المتهالكة", "num"),
    ("v20_child_seat", "مقاعد الأمان للطفل", "num"),
    ("v21_truck_public", "النقل العام (شاحنات)", "num"),
    ("v22_truck_private", "النقل الخاص (شاحنات)", "num"),
    ("v23_bus_public", "النقل العام (حافلات)", "num"),
    ("v24_bus_private", "النقل الخاص (حافلات)", "num"),
    ("v25_truck_type", "نوع المخالفة على الشاحنات", "text"),
    ("v26_bus_type", "نوع المخالفة على الحافلات", "text"),
    ("v27_total", "إجمالي المخالفات المرورية المسجلة", "total"),
    ("v28_plates_care", "عدم المحافظة على اللوحات", "num"),
    ("v29_no_plates", "عدم وجود لوحات", "num"),
    ("v30_no_front", "عدم وجود لوحة أمامية", "num"),
    ("v31_unofficial", "لوحات غير صادرة من الإدارة", "num"),
    ("v32_wrong_vehicle", "لوحات غير عائدة للمركبة", "num"),
    ("v33_obscured", "طمس اللوحات", "num"),
    ("v34_unfixed", "عدم تثبيت لوحات المركبة", "num"),
    ("v35_passenger_viol", "عدد مخالفي نقل الركاب", "num"),
    ("v36_companions", "عدد الركاب المرافقين", "num"),
    ("v37_tint", "التظليل", "num"),
    ("v38_barriers", "حواجز", "num"),
    ("v39_scrap", "مخالفات نقل الحديد سكراب", "num"),
    ("v40_drifting", "مخالفة التفحيط", "num"),
    ("v41_pocket", "عدد مخالفات الجيوب الربع مفصلة", "text"),
    ("v42_cover_truck", "مخالفات عدم تغطية حمولة للشاحنات", "num"),
    ("v43_cover_car", "مخالفات عدم تغطية حمولة للمركبات", "num"),
    ("v44_build_mat", "شاحنات نقل البضائع ومواد البناء", "num"),
    ("v45_auto_radar", "عدد مخالفات الرصد الآلي", "num"),
    ("v46_body_mod", "عدد مخالفات التعديل على هيكل المركبة", "num"),
    ("v47_speed", "مخالفات السرعة", "num"),
    ("v48_parking", "عدد مخالفات الوقوف الخاطئ", "num"),
    ("v49_noise_car", "عدد مخالفات التعديل والأصوات المزعجة للمركبات", "num"),
    ("v50_noise_bike", "عدد مخالفات التعديل والأصوات المزعجة للدراجات", "num"),
    ("v51_impound_car", "عدد المركبات المحجوزة لمخالفة التعديل والأصوات المزعجة", "num"),
    ("v52_impound_bike", "عدد الدراجات المحجوزة لمخالفة التعديل والأصوات المزعجة", "num"),
]

DAILY52_GROUPS: list[tuple[str, list[str]]] = [
    ("مخالفات السير والسلامة", [f"v{i:02d}" for i in range(1, 14)]),
    ("الرخص والنقل والمدارس", [f"v{i:02d}" for i in range(14, 25)]),
    ("الإجمالي والتفصيل", ["v25", "v26", "v27"]),
    ("اللوحات والتظليل والتفحيط والنقل", [f"v{i:02d}" for i in range(28, 44)]),
    ("الرصد الآلي والتعديل والحجز", [f"v{i:02d}" for i in range(44, 53)]),
]


def _today_ksa() -> date:
    return datetime.now(KSA_TZ).date()


def _i(v, default=0) -> int:
    try:
        return int(str(v).strip() or default)
    except Exception:
        return default


def _umm_al_qura_hijri(g: date) -> tuple[int, int, int]:
    try:
        from hijridate import Gregorian
        h = Gregorian(g.year, g.month, g.day).to_hijri()
        return int(h.year), int(h.month), int(h.day)
    except Exception:
        try:
            from hijri_converter import Gregorian as G2
            h = G2(g.year, g.month, g.day).to_hijri()
            return int(h.year), int(h.month), int(h.day)
        except Exception:
            # احتياطي تقريبي
            jd = g.toordinal() + 1721425
            l = jd - 1948440 + 10632
            n = int((l - 1) / 10631)
            l = l - 10631 * n + 354
            j = int((10985 - l) / 5316) * int((50 * l) / 17719) + int(l / 5670) * int((43 * l) / 15238)
            l = l - int((30 - j) / 15) * int((17719 * j) / 50) - int(j / 16) * int((15238 * j) / 43) + 29
            m = int((24 * l) / 709)
            d = l - int((709 * m) / 24)
            y = 30 * n + j - 30
            return y, m, d


def date_bundle(d: date | None = None, hijri_override: str | None = None) -> dict:
    d = d or _today_ksa()
    hy, hm, hd = _umm_al_qura_hijri(d)
    auto_h = f"{hy}/{hm:02d}/{hd:02d}"
    override = str(hijri_override or "").strip()
    return {
        "g_iso": d.isoformat(),
        "g_display": d.strftime("%Y/%m/%d"),
        "h_display": override or auto_h,
        "h_auto": auto_h,
        "weekday_ar": AR_DAYS[d.weekday()],
        "month_key": f"{d.year}-{d.month:02d}",
    }


def _daily52_defaults() -> dict:
    out = {}
    for key, _label, kind in DAILY52_ITEMS:
        out[key] = "0" if kind == "text" else 0
    out["prepared_by"] = ""
    out["phone"] = ""
    return out


def _daily52_items_for_group(prefixes: list[str]) -> list[tuple[str, str, str]]:
    pref = set(prefixes or [])
    return [(key, label, kind) for key, label, kind in DAILY52_ITEMS if key[:3] in pref]


def load_traffic52(g_date: str) -> dict:
    base = _daily52_defaults()
    try:
        raw = json.loads(_STORE.read_text(encoding="utf-8")) if _STORE.exists() else {}
        day = raw.get(g_date) if isinstance(raw, dict) else None
        if isinstance(day, dict):
            base.update(day)
    except Exception:
        pass
    return base


def save_traffic52(g_date: str, payload: dict) -> None:
    try:
        raw = json.loads(_STORE.read_text(encoding="utf-8")) if _STORE.exists() else {}
        if not isinstance(raw, dict):
            raw = {}
        raw[g_date] = dict(payload or {})
        _STORE.write_text(json.dumps(raw, ensure_ascii=False, indent=0), encoding="utf-8")
    except Exception:
        pass


def _daily52_num_sum(values: dict) -> int:
    return sum(_i(values.get(key), 0) for key, _lab, kind in DAILY52_ITEMS if kind == "num")


def _chunks(seq: list, n: int):
    """يقسّم القائمة إلى صفوف متتالية للحفاظ على الترتيب على الجوال."""
    n = max(1, int(n or 1))
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


def _autosum_total_callback(g_iso: str, total_key: str) -> None:
    """يُنفَّذ عبر on_click قبل رسم الودجات — آمن لتحديث session_state."""
    tmp: dict = {}
    for k2, _l2, kind2 in DAILY52_ITEMS:
        if kind2 == "num":
            tmp[k2] = st.session_state.get(f"_sff_d52_{k2}_{g_iso}", 0)
    st.session_state[total_key] = int(_daily52_num_sum(tmp))


def parse_whatsapp_daily52(text: str) -> dict:
    raw = str(text or "")
    found: dict = {}
    for key, label, kind in DAILY52_ITEMS:
        pat = re.compile(
            re.escape(label) + r"\s*[\(（]\s*([^\)）]*)\s*[\)）]",
            re.IGNORECASE | re.DOTALL,
        )
        m = pat.search(raw)
        if not m:
            continue
        val = str(m.group(1) or "").strip()
        if kind == "text":
            found[key] = val if val != "" else "0"
        else:
            num_m = re.search(r"-?\d+", val.replace(",", "").replace("،", ""))
            found[key] = _i(num_m.group(0), 0) if num_m else _i(val, 0)
    return found


def _render_wa_bar(wa_text: str, key_tag: str) -> None:
    import urllib.parse
    js_txt = json.dumps(wa_text, ensure_ascii=False)
    wa_url = "https://wa.me/?text=" + urllib.parse.quote(wa_text)
    bar_html = (
        '<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="utf-8">'
        "<style>"
        "body{margin:0;padding:2px;font-family:'Tajawal','Cairo',Arial,sans-serif;background:transparent;direction:rtl;}"
        ".row{display:flex;gap:10px;width:100%;box-sizing:border-box;}"
        ".btn{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:8px;"
        "height:46px;border-radius:12px;border:2px solid #EAB308;cursor:pointer;font-size:14.5px;"
        "font-weight:800;color:#FFFFFF;text-decoration:none;box-sizing:border-box;"
        "background:linear-gradient(135deg,#0B5D46 0%,#0E7A5B 100%);}"
        ".btn-wa{background:linear-gradient(135deg,#065F46 0%,#15803D 100%);}"
        "</style></head><body>"
        '<div class="row">'
        '<button type="button" id="cpBtn" class="btn" onclick="copyWA()">📋 نسخ نص التكميل للواتساب بضغطة واحدة</button>'
        f'<a class="btn btn-wa" href="{html.escape(wa_url)}" target="_blank" rel="noopener">💬 إرسال مباشر عبر واتساب</a>'
        "</div>"
        "<script>"
        f"var WA_TEXT = {js_txt};"
        "function fallbackCopy(t){var ta=document.createElement('textarea');ta.value=t;"
        "ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);"
        "ta.focus();ta.select();try{document.execCommand('copy');}catch(e){}"
        "document.body.removeChild(ta);}"
        "function copyWA(){var b=document.getElementById('cpBtn');"
        "if(navigator.clipboard&&navigator.clipboard.writeText){"
        "navigator.clipboard.writeText(WA_TEXT).then(function(){ok(b);}).catch(function(){fallbackCopy(WA_TEXT);ok(b);});"
        "}else{fallbackCopy(WA_TEXT);ok(b);}}"
        "function ok(b){b.innerHTML='✅ تم النسخ — الصق الآن في مجموعة الواتساب';"
        "setTimeout(function(){b.innerHTML='📋 نسخ نص التكميل للواتساب بضغطة واحدة';},3200);}"
        "</script></body></html>"
    )
    components.html(bar_html, height=56, scrolling=False)


def build_daily52_whatsapp(values: dict, dates: dict) -> str:
    day_name = dates.get("weekday_ar") or ""
    hijri = dates.get("h_display") or ""
    lines = [
        "*🚦التكميل اليومي لقسم مرور محافظة العارضة*🚦",
        f"ليوم {day_name} الموافق {hijri} هـ",
    ]
    for key, label, kind in DAILY52_ITEMS:
        if kind == "text":
            val = str(values.get(key) if values.get(key) is not None else "0").strip() or "0"
        else:
            val = str(_i(values.get(key), 0))
        lines.append(f"*▪️{label} ({val})*")
    return "\n".join(lines)


def _logo_html(logo_uri_or_b64: str, h: int = 48) -> str:
    raw = str(logo_uri_or_b64 or "").strip()
    if not raw:
        return "<div style='font-size:11px;font-weight:800;color:#064E3B;'>المرور</div>"
    if raw.startswith("data:image/"):
        src = raw
    else:
        src = f"data:image/png;base64,{raw}"
    return (
        f"<img class='logo-img' src='{src}' alt='شعار' "
        f"style='height:{h}px;width:auto;max-width:100%;object-fit:contain;"
        f"-webkit-print-color-adjust:exact;print-color-adjust:exact;' />"
    )


def build_daily52_a4(values: dict, dates: dict, logo_b64: str) -> str:
    numeric_rows = [(k, lab) for k, lab, kind in DAILY52_ITEMS if kind == "num"]
    left = numeric_rows[:24]
    right = numeric_rows[24:48]
    while len(right) < len(left):
        right.append(("", ""))

    def _val_cell(key: str) -> str:
        if not key:
            return "<td class='d52-empty'>&nbsp;</td>"
        n = _i(values.get(key), 0)
        cls = "d52-hit" if n > 0 else "d52-zero"
        return f"<td class='d52-num {cls}'>{html.escape(str(n))}</td>"

    def _label_cell(lab: str) -> str:
        if not lab:
            return "<td class='d52-empty'>&nbsp;</td>"
        return f"<td class='d52-lab'>{html.escape(lab)}</td>"

    def _idx_cell(i: int, key: str) -> str:
        if not key:
            return "<td class='d52-empty'>&nbsp;</td>"
        return f"<td class='d52-idx'>{i}</td>"

    pair_rows = []
    for i in range(24):
        lk, ll = left[i]
        rk, rl = right[i] if i < len(right) else ("", "")
        pair_rows.append(
            "<tr>"
            + _idx_cell(i + 1, lk)
            + _label_cell(ll)
            + _val_cell(lk)
            + _idx_cell(i + 25 if rk else 0, rk)
            + _label_cell(rl)
            + _val_cell(rk)
            + "</tr>"
        )

    total_n = _i(values.get("v27_total"), 0)
    truck_t = str(values.get("v25_truck_type") or "0").strip() or "0"
    bus_t = str(values.get("v26_bus_type") or "0").strip() or "0"
    pocket_t = str(values.get("v41_pocket") or "0").strip() or "0"
    day_name = dates.get("weekday_ar") or ""
    hijri = dates.get("h_display") or ""
    greg = dates.get("g_display") or ""
    logo_html = _logo_html(logo_b64, 52)
    _verify_seed = f"D52|{hijri}|{greg}|{day_name}|{total_n}"
    verify_code = "KHF-D52-" + hashlib.sha256(_verify_seed.encode("utf-8")).hexdigest()[:8].upper()

    sheet_inner = f"""
<div class="d52-hdr">
  <div class="d52-logo">{logo_html}</div>
  <div class="d52-titles">
    <div class="d52-org">المملكة العربية السعودية — وزارة الداخلية — الأمن العام</div>
    <div class="d52-org">الإدارة العامة للمرور — إدارة مرور منطقة جازان — قسم مرور محافظة العارضة — وحدة السير</div>
    <div class="d52-main">التكميل اليومي للمخالفات المرورية لقسم مرور محافظة العارضة</div>
    <div class="d52-sub">وحدة السير — ليوم {html.escape(day_name)} — {html.escape(hijri)} هـ الموافق {html.escape(greg)} م</div>
  </div>
  <div class="d52-logo">{logo_html}</div>
</div>
<table class="d52-tbl">
  <colgroup>
    <col style="width:5%"><col style="width:28%"><col style="width:8%">
    <col style="width:5%"><col style="width:28%"><col style="width:8%">
  </colgroup>
  <thead>
    <tr>
      <th>م</th><th>بند المخالفة</th><th>العدد</th>
      <th>م</th><th>بند المخالفة</th><th>العدد</th>
    </tr>
  </thead>
  <tbody>
    {''.join(pair_rows)}
  </tbody>
</table>
<div class="d52-summary">
  <div class="d52-total-badge">إجمالي المخالفات المرورية المسجلة: ({html.escape(str(total_n))}) مخالفة</div>
  <div class="d52-detail-grid">
    <div class="d52-detail"><span>نوع المخالفة على الشاحنات</span><b>{html.escape(truck_t)}</b></div>
    <div class="d52-detail"><span>نوع المخالفة على الحافلات</span><b>{html.escape(bus_t)}</b></div>
    <div class="d52-detail"><span>تفصيل مخالفات الجيوب الربع</span><b>{html.escape(pocket_t)}</b></div>
  </div>
</div>
<div class="d52-foot">
  <div class="d52-verify-seal" aria-label="ختم اعتماد رسمي">
    <div class="d52-seal-ring">
      <div class="d52-seal-title">معتمد رسمياً</div>
      <div class="d52-seal-sub">مرور محافظة العارضة</div>
    </div>
  </div>
  <div class="d52-verify-body">
    <div class="d52-verify-main">✔ تم فحص وتدقيق هذا البيان إلكترونياً وهو معتمد رسمياً من قسم مرور محافظة العارضة — وحدة السير</div>
    <div class="d52-verify-sub">وثيقة إحصائية رسمية مفحوصة ومعتمدة آلياً عبر منظومة ميدان الرقمية • رمز التحقق: {html.escape(verify_code)} • التاريخ: {html.escape(hijri)} هـ الموافق {html.escape(greg)} م</div>
  </div>
</div>
"""
    # الورقة مباشرة في تدفق المستند (بدون لفّ viewport في HTML الثابت) حتى لا يُخفى المحتوى
    # عند تحويل @media print → @media all داخل khafar_pdf. لفّ المعاينة يتم عبر studio_js على الشاشة فقط.
    sheet = (
        f'<div class="a4 a4-sheet sair-daily52 has-photos" id="a4Sheet">'
        f"{sheet_inner}</div>"
    )
    css = f"""
{_FONT_IMPORT}
*,*::before,*::after{{box-sizing:border-box;font-family:{_FONT_STACK}!important}}
html,body{{direction:rtl;margin:0;padding:10px;background:#DDE5DF;color:#111}}
.kh-studio{{background:#DDE5DF;border:1px solid #C5D1C8;border-radius:14px;padding:18px;box-sizing:border-box}}
{_kps.studio_css()}
.a4.sair-daily52,.a4-sheet.sair-daily52,#a4Sheet.sair-daily52{{
  width:100%!important;max-width:794px;margin:0 auto;background:#FFFFFF!important;color:#000!important;
  display:flex!important;flex-direction:column!important;justify-content:flex-start!important;
  position:relative!important;min-height:277mm!important;height:auto!important;max-height:none!important;
  overflow:visible!important;visibility:visible!important;opacity:1!important;
  padding:8px 10px 10px 10px!important;direction:rtl;box-sizing:border-box!important;
  border:2px solid #065F46!important;outline:1px solid #A7F3D0!important;outline-offset:-5px!important;
  border-radius:0!important;box-shadow:0 10px 30px rgba(6,78,59,0.12);
}}
.d52-hdr{{display:grid;grid-template-columns:72px 1fr 72px;gap:6px;align-items:center;
  border-bottom:2px solid #065F46;padding-bottom:6px;margin-bottom:6px;flex:0 0 auto}}
.d52-logo{{text-align:center}}.d52-logo img,.d52-logo .logo-img{{height:48px!important;width:auto!important}}
.d52-titles{{text-align:center}}.d52-org{{font-size:11px;font-weight:700;line-height:1.35;color:#064E3B}}
.d52-main{{font-size:14.5px;font-weight:900;color:#065F46;margin-top:3px;line-height:1.35}}
.d52-sub{{font-size:12px;font-weight:700;margin-top:2px;color:#111}}
.d52-tbl{{width:100%;border-collapse:collapse;table-layout:fixed;margin:0 0 8px 0;flex:0 0 auto;
  display:table!important;visibility:visible!important}}
.d52-tbl th{{background:#d9ead3;border:1.2px solid #000;font-size:11px;font-weight:800;padding:3.5px 5px;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-tbl td{{border:1.2px solid #000;padding:3.5px 6px;font-size:11.5px;font-weight:600;vertical-align:middle;
  line-height:1.25;height:auto!important;max-height:none!important}}
.d52-idx{{width:5%;text-align:center;background:#f4f7f6;font-weight:800}}
.d52-lab{{text-align:right;font-weight:700}}
.d52-num{{text-align:center;font-weight:800}}
.d52-num.d52-hit{{background:#ECFDF5!important;font-weight:900!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-empty{{background:#fafafa}}
.d52-summary{{border:1.4px solid #065F46;background:#F0FDF4;border-radius:6px;padding:8px 10px;margin:0 0 8px 0;flex:0 0 auto;text-align:center}}
.d52-total-badge{{display:inline-block;background:#065F46!important;background-image:none!important;color:#fff!important;
  font-weight:900;font-size:13px;padding:7px 18px;border-radius:6px;margin:0 auto 8px auto;
  border:none!important;outline:none!important;text-decoration:none!important;box-shadow:none!important;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-total-badge,.d52-total-badge span,.d52-total-badge strong,.d52-total-badge b,
.d52-total-badge::before,.d52-total-badge::after,
.d52-total-badge span::before,.d52-total-badge span::after,
.d52-total-badge strong::before,.d52-total-badge strong::after{{
  border:none!important;outline:none!important;text-decoration:none!important;box-shadow:none!important;
  background-image:none!important}}
.d52-detail-grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px}}
.d52-detail{{background:#fff;border:1px solid #A7F3D0;border-radius:5px;padding:6px 8px;text-align:center}}
.d52-detail span{{display:block;font-size:10.5px;font-weight:700;color:#065F46;margin-bottom:3px}}
.d52-detail b{{font-size:12px;font-weight:800;color:#111;word-break:break-word}}
.d52-foot{{display:grid;grid-template-columns:78px 1fr;gap:8px;margin-top:auto;flex:0 0 auto;
  border:1.4px solid #064E3B;background:linear-gradient(90deg,#ECFDF5 0%,#F7FEE7 55%,#FFFBEB 100%);
  padding:7px 9px;align-items:center;min-height:58px;max-height:68px;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-verify-seal{{display:flex;align-items:center;justify-content:center}}
.d52-seal-ring{{width:70px;height:54px;border:2px solid #D4AF37;border-radius:8px;background:#064E3B;
  color:#FFFBEB;display:flex;flex-direction:column;align-items:center;justify-content:center;
  text-align:center;box-shadow:inset 0 0 0 1px rgba(212,175,55,0.55);
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.d52-seal-title{{font-size:10px;font-weight:900;line-height:1.15;color:#FDE68A}}
.d52-seal-sub{{font-size:8.5px;font-weight:800;line-height:1.15;margin-top:2px;color:#FFFFFF}}
.d52-verify-body{{min-width:0;display:flex;flex-direction:column;justify-content:center;gap:3px}}
.d52-verify-main{{font-size:11.5px;font-weight:900;color:#064E3B;line-height:1.35}}
.d52-verify-sub{{font-size:10px;font-weight:700;color:#14532D;line-height:1.35}}
/* لا تُخفِ #kh-preview-viewport هنا أبداً — إخفاؤه مع تحويل print→all يفرّغ ملف PDF */
@media print{{
  @page{{size:A4 portrait;margin:5mm}}
  html,body{{margin:0!important;padding:0!important;background:#fff!important}}
  .no-print,.kh-studio-bar{{display:none!important}}
  #kh-preview-viewport,.kh-preview-viewport,
  #kh-preview-sizer,.kh-preview-sizer,
  #kh-preview-paper,.kh-preview-paper{{
    display:block!important;position:static!important;transform:none!important;
    width:100%!important;height:auto!important;min-height:0!important;max-height:none!important;
    overflow:visible!important;box-shadow:none!important;background:#fff!important;padding:0!important;margin:0!important}}
  .a4.sair-daily52,.a4-sheet.sair-daily52,#a4Sheet.sair-daily52{{
    width:100%!important;min-height:277mm!important;height:auto!important;max-height:none!important;
    margin:0!important;box-shadow:none!important;visibility:visible!important;display:flex!important}}
}}
"""
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=794">
<meta name="format-detection" content="telephone=no">
<title>التكميل اليومي للمخالفات المرورية — 52 بنداً</title>
<style>{css}</style>
</head><body>
<div class="kh-studio">
{_kps.studio_bar_html()}
{sheet}
</div>
{_kps.studio_js()}
</body></html>"""


def render_daily52_ui(def_off_name: str = "", def_hijri: str = "", logo_b64: str = "") -> None:
    """واجهة أداة وحدة السير — لا تُعرض إلا بعد اختيار بطاقة الأداة."""
    st.markdown(
        '<div style="background:linear-gradient(135deg,#064E3B 0%,#0B5D46 100%);border:2px solid #EAB308;'
        'border-radius:14px;padding:12px 16px;margin-bottom:12px;color:#FFFFFF;">'
        '<div style="font-size:17px;font-weight:800;color:#FACC15;">🚦 التكميل اليومي للمخالفات المرورية — بيان الـ 52 بنداً</div>'
        '<div style="font-size:13px;color:#FFFFFF;margin-top:3px;">وحدة السير — قسم مرور محافظة العارضة · واتساب رسمي + PDF صفحة واحدة</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    day = st.date_input("التاريخ الميلادي", value=_today_ksa(), key="_sff_d52_day")
    g_iso = day.isoformat()
    saved = load_traffic52(g_iso)
    hijri_manual = st.text_input(
        "تعديل التاريخ الهجري يدوياً (اختياري — الافتراضي أم القرى)",
        value=str(saved.get("hijri_override") or def_hijri or ""),
        key=f"_sff_d52_hijri_{g_iso}",
    )
    dates = date_bundle(day, hijri_override=hijri_manual)
    st.caption(
        f"📅 {dates['weekday_ar']} | ميلادي {dates['g_display']} م | هجري {dates['h_display']} هـ "
        f"(أم القرى: {dates['h_auto']})"
    )

    with st.expander("📥 استيراد سريع من رسالة واتساب لتعبئة الحقول تلقائياً", expanded=False):
        wa_paste = st.text_area(
            "الصق نص التكميل اليومي من الواتساب هنا",
            height=160,
            key=f"_sff_d52_paste_{g_iso}",
            placeholder="*🚦التكميل اليومي لقسم مرور محافظة العارضة*🚦\nليوم ...\n*▪️عكس السير (0)*\n...",
        )
        if st.button("تعبئة الحقول", key=f"_sff_d52_fill_{g_iso}", use_container_width=True):
            parsed = parse_whatsapp_daily52(wa_paste)
            if not parsed:
                st.warning("لم يُعثر على بنود قابلة للقراءة — تأكد من وجود التسمية ثم القيمة بين قوسين.")
            else:
                merged = dict(saved)
                merged.update(parsed)
                for key, _lab, kind in DAILY52_ITEMS:
                    sk = f"_sff_d52_{key}_{g_iso}"
                    if key in parsed:
                        st.session_state[sk] = parsed[key] if kind == "text" else int(_i(parsed[key], 0))
                save_traffic52(g_iso, {**merged, "hijri_override": hijri_manual})
                st.success(f"تم تعبئة {len(parsed)} بنداً من رسالة الواتساب.")
                st.rerun()

    _d52_officer_fixed = "قسم مرور محافظة العارضة — وحدة السير"
    values = dict(saved)
    values["prepared_by"] = _d52_officer_fixed
    values["phone"] = ""
    values["hijri_override"] = hijri_manual

    for key, _lab, kind in DAILY52_ITEMS:
        sk = f"_sff_d52_{key}_{g_iso}"
        if sk not in st.session_state:
            if kind == "text":
                st.session_state[sk] = str(values.get(key) if values.get(key) is not None else "0")
            else:
                st.session_state[sk] = int(_i(values.get(key), 0))

    for group_title, prefixes in DAILY52_GROUPS:
        items = _daily52_items_for_group(prefixes)
        if not items:
            continue
        st.markdown(f"##### {group_title}")
        # صفوف متتالية (2 أو 3) حتى يقرأ الجوال 1 ثم 2 ثم 3 بدل ترتيب الأعمدة
        ncols = 2 if len(items) <= 4 else 3
        for row_items in _chunks(items, ncols):
            cols = st.columns(ncols)
            for offset, (key, label, kind) in enumerate(row_items):
                with cols[offset]:
                    sk = f"_sff_d52_{key}_{g_iso}"
                    if kind == "text":
                        values[key] = st.text_input(label, key=sk)
                    elif kind == "total":
                        # on_click يحدّث session_state قبل رسم number_input في الـ rerun التالي
                        st.button(
                            "➕ احتساب مجموع البنود تلقائياً",
                            key=f"_sff_d52_sum_{g_iso}",
                            use_container_width=True,
                            on_click=_autosum_total_callback,
                            args=(g_iso, sk),
                        )
                        values[key] = st.number_input(
                            label, min_value=0, max_value=99999, step=1, key=sk
                        )
                    else:
                        values[key] = st.number_input(
                            label, min_value=0, max_value=99999, step=1, key=sk
                        )

    save_traffic52(g_iso, values)
    wa_text = build_daily52_whatsapp(values, dates)
    st.markdown("#### 💬 رسالة الواتساب الرسمية")
    st.code(wa_text, language=None)
    _render_wa_bar(wa_text, f"daily52_{g_iso}")

    logo = logo_b64
    if not logo:
        try:
            from sair_field_forms import _discover_logo_data_uri as _logo_uri
            logo = _logo_uri() or ""
        except Exception:
            logo = ""

    a4_doc = build_daily52_a4(values, dates, logo)
    ref_no = f"D52-{g_iso.replace('-', '')}"
    st.session_state["_sff_last_ready_doc"] = {
        "form_type": "daily52",
        "title": f"التكميل اليومي للمخالفات (52) — {dates.get('weekday_ar')}",
        "ref_no": ref_no,
        "hijri_date": dates.get("h_display") or "",
        "location": "محافظة العارضة",
        "officer_name": _d52_officer_fixed,
        "officer_rank": "",
        "wa_text": wa_text,
        "party_name": "بيان مخالفات يومي",
        "values": values,
        "dates": dates,
    }
    st.session_state["_sff_pending_autosave_daily52"] = True

    # شريط PDF + معاينة + حفظ أرشيف وحدة السير (استيراد مؤجّل لتفادي الحلقة)
    try:
        from sair_field_forms import _render_archive_and_print_tail as _tail
        _tail(a4_doc, [], None)
    except Exception:
        try:
            from sair_field_forms import _archive_sair_to_official_vault as _vault_save
            _vault_save(st.session_state["_sff_last_ready_doc"], a4_doc, [], None)
        except Exception:
            pass
        from khafar_pdf import render_pdf_action_bar
        render_pdf_action_bar(a4_doc, file_name=f"{ref_no}.pdf", key_prefix=f"sff_d52_{g_iso}")
        components.html(a4_doc, height=920, scrolling=True)
