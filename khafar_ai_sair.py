from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

import streamlit as st
import khafar_ai as _khai

_APP_DIR = Path(__file__).resolve().parent

_PROTECTED_SAIR_KEYS = (
    "sair_officer_name",
    "sair_officer_rank",
    "sair_officer_id",
    "sair_coords",
    "sair_hijri",
)

_PROTECTED_TOKENS = (
    "officer", "coords", "gps", "hijri", "search", "filter", "pin", "password", "token",
    "\u0631\u062c\u0644 \u0627\u0644\u0645\u0631\u0648\u0631",
    "\u0645\u0633\u062a\u0644\u0645 \u0627\u0644\u062e\u0641\u0631",
    "\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0639\u0633\u0643\u0631\u064a",
    "\u0625\u062d\u062f\u0627\u062b\u064a\u0627\u062a",
    "\u0628\u062d\u062b",
)

_BTN_SAIR = (
    "\U0001f694 \u0627\u0644\u0645\u0633\u0627\u0639\u062f \u0627\u0644\u0630\u0643\u064a \u0644\u0636\u0628\u0637 \u0627\u0644\u0633\u064a\u0631 "
    "(\u0635\u0648\u062a \u00b7 \u0643\u0627\u0645\u064a\u0631\u0627 \u00b7 \u0646\u0638\u0627\u0645 \u0627\u0644\u0645\u0631\u0648\u0631)"
)


@st.cache_resource(show_spinner=False)
def _discover_sair_widgets() -> dict[str, dict]:
    out: dict[str, dict] = {}
    sp = _APP_DIR / "sair.py"
    if not sp.exists():
        return out
    try:
        tree = ast.parse(sp.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return out

    target_fns = {"text_input", "text_area", "selectbox", "radio"}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        wtype = getattr(node.func, "attr", "")
        if wtype not in target_fns:
            continue
        kval = None
        max_c = None
        opts: list[str] = []
        for kw in node.keywords:
            if kw.arg == "key" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                kval = kw.value.value
            elif kw.arg == "max_chars" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, int):
                max_c = kw.value.value
            elif kw.arg == "options" and isinstance(kw.value, (ast.List, ast.Tuple)):
                opts = [str(e.value) for e in kw.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        if not kval or kval in _PROTECTED_SAIR_KEYS:
            continue
        lbl = ""
        if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            lbl = node.args[0].value
        if wtype in ("selectbox", "radio") and not opts and len(node.args) >= 2 and isinstance(node.args[1], (ast.List, ast.Tuple)):
            opts = [str(e.value) for e in node.args[1].elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]

        comb = f"{lbl} {kval}".lower()
        if any(t in comb for t in _PROTECTED_TOKENS):
            continue

        slot = _map_sair_slot(kval, lbl, wtype)
        if slot:
            out[kval] = {"wtype": wtype, "label": lbl, "slot": slot, "options": opts, "max_chars": max_c}
    return out


def _map_sair_slot(key_name: str, label: str, wtype: str) -> str:
    kl = key_name.lower()
    lbl = label.lower()
    comb = f"{lbl} {kl}"

    exact_map = {
        "sair_case_no": "case_no",
        "sair_location": "location",
        "sair_classification": "classification",
        "sair_vehicle_type": "vehicle_type",
        "sair_plate": "plate_no",
        "sair_plate_class": "plate_class",
        "sair_owner_name": "owner_name",
    }
    if key_name in exact_map:
        return exact_map[key_name]

    if wtype == "text_area" or any(w in comb for w in ("\u062a\u0641\u0627\u0635\u064a\u0644", "\u0648\u0635\u0641", "\u0645\u0644\u0627\u062d\u0638\u0627\u062a", "\u0645\u0644\u062e\u0635", "\u0625\u062c\u0631\u0627\u0621", "\u0645\u062d\u0636\u0631", "notes", "details", "report", "action")):
        return "violation_report"
    if any(w in comb for w in ("\u0641\u0626\u0629 \u0627\u0644\u0644\u0648\u062d\u0629", "\u0646\u0648\u0639 \u0627\u0644\u0644\u0648\u062d\u0629", "plate_class", "plate_type")):
        return "plate_class"
    if any(w in comb for w in ("\u0644\u0648\u062d\u0629", "plate")):
        return "plate_no"
    if any(w in comb for w in ("\u0647\u0648\u064a\u0629", "\u0625\u0642\u0627\u0645\u0629", "\u0627\u0642\u0627\u0645\u0629", "\u0633\u062c\u0644", "owner_id", "driver_id", "national_id")):
        return "owner_id"
    if any(w in comb for w in ("\u062c\u0648\u0627\u0644", "\u0647\u0627\u062a\u0641", "phone", "mobile")):
        return "phone"
    if any(w in comb for w in ("\u0647\u064a\u0643\u0644", "\u0634\u0627\u0635\u064a", "chassis", "vin")):
        return "chassis_no"
    if any(w in comb for w in ("\u062a\u0635\u0646\u064a\u0641", "\u0646\u0648\u0639 \u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0629", "\u0645\u0633\u0645\u0649 \u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0629", "classification", "violation_type")):
        return "classification"
    if any(w in comb for w in ("\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u0644\u0629", "\u0631\u0642\u0645 \u0627\u0644\u0628\u0644\u0627\u063a", "\u0631\u0642\u0645 \u0627\u0644\u0642\u0636\u064a\u0629", "\u0645\u0631\u062c\u0639", "case_no")):
        return "case_no"
    if any(w in comb for w in ("\u0645\u0648\u0642\u0639", "\u0637\u0631\u064a\u0642", "\u0634\u0627\u0631\u0639", "\u0645\u0643\u0627\u0646", "location")):
        return "location"
    if any(w in comb for w in ("\u0646\u0648\u0639 \u0627\u0644\u0645\u0631\u0643\u0628\u0629", "\u0637\u0631\u0627\u0632", "\u0627\u0644\u0645\u0631\u0643\u0628\u0629", "vehicle_type")):
        return "vehicle_type"
    if any(w in comb for w in ("\u0645\u0627\u0644\u0643", "\u0633\u0627\u0626\u0642", "\u0645\u062e\u0627\u0644\u0641", "owner_name", "driver_name")):
        return "owner_name"
    return ""


def _clean_sair_payload(raw: dict) -> dict:
    d = {k: str(v or "").strip() for k, v in (raw or {}).items() if not isinstance(v, (dict, list))}
    d["case_no"] = _khai._norm_digits(d.get("case_no", "")).strip()
    d["plate_no"] = re.sub(r"\s+", " ", _khai._norm_digits(d.get("plate_no", "")).replace("-", " ")).strip()

    oid = re.sub(r"\D", "", _khai._norm_digits(d.get("owner_id", "")))
    if len(oid) >= 10:
        m = re.search(r"[12]\d{9}", oid)
        oid = m.group(0) if m else oid[:10]
    d["owner_id"] = oid

    ph = re.sub(r"[^\d+]", "", _khai._norm_digits(d.get("phone", "")))
    if ph.startswith("9665") and len(ph) == 12:
        ph = "0" + ph[3:]
    elif ph.startswith("+9665") and len(ph) == 13:
        ph = "0" + ph[4:]
    elif ph.startswith("5") and len(ph) == 9:
        ph = "0" + ph
    d["phone"] = ph

    d["chassis_no"] = _khai._norm_digits(d.get("chassis_no", "")).upper().replace(" ", "")
    d["vehicle_type"] = _khai._norm_digits(d.get("vehicle_type", "")).strip()
    return d


def analyze_sair_text_groq(api_key: str, raw_text: str) -> dict:
    sys_p = (
        "You are an expert Saudi Traffic Police (\u0627\u0644\u0645\u0631\u0648\u0631 \u0627\u0644\u0633\u0639\u0648\u062f\u064a) enforcement assistant applying "
        "Saudi Traffic Law (\u0646\u0638\u0627\u0645 \u0627\u0644\u0645\u0631\u0648\u0631 \u0627\u0644\u0633\u0639\u0648\u062f\u064a \u0648\u062c\u062f\u0627\u0648\u0644 \u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0627\u062a). "
        "Extract vehicle, driver, location, and traffic violation data from the officer's spoken Arabic or dispatch note.\n"
        "Return ONLY valid JSON with these exact keys (use \"\" if not mentioned, NEVER invent facts):\n"
        "{\n"
        '  "case_no": "Case/report number in digits 0-9 if mentioned",\n'
        '  "location": "Road/street/location in Arabic",\n'
        '  "classification": "Concise official Saudi Traffic violation title in Arabic (e.g. \u0639\u0643\u0633 \u0627\u062a\u062c\u0627\u0647 \u0627\u0644\u0633\u064a\u0631, \u0627\u0644\u062a\u0641\u062d\u064a\u0637, \u0637\u0645\u0633 \u0627\u0644\u0644\u0648\u062d\u0627\u062a, \u062a\u0638\u0644\u064a\u0644 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a, \u0642\u064a\u0627\u062f\u0629 \u0628\u062f\u0648\u0646 \u0631\u062e\u0635\u0629)",\n'
        '  "vehicle_type": "Vehicle make, model, color, year in Arabic",\n'
        '  "plate_no": "Saudi plate Arabic letters separated by spaces + digits (e.g. \u0628 \u0631 \u062f 3318)",\n'
        '  "plate_class": "One of [\u062e\u0635\u0648\u0635\u064a, \u0646\u0642\u0644 \u062e\u0627\u0635, \u0646\u0642\u0644 \u0639\u0627\u0645, \u0623\u062c\u0631\u0629, \u062f\u0631\u0627\u062c\u0629 \u0622\u0644\u064a\u0629, \u062f\u0628\u0644\u0648\u0645\u0627\u0633\u064a\u0629, \u0645\u0624\u0642\u062a\u0629] if mentioned or inferable from vehicle type",\n'
        '  "owner_name": "Driver or owner full Arabic name if mentioned",\n'
        '  "owner_id": "10-digit ID/Iqama if mentioned",\n'
        '  "phone": "05xxxxxxxx if mentioned",\n'
        '  "chassis_no": "VIN/Chassis if mentioned",\n'
        '  "violation_report": "Crisp formal Saudi Traffic seizure/violation statement ready for official form",\n'
        '  "traffic_law_ref": "Brief advisory note citing the applicable Saudi Traffic Law violation schedule/rule in Arabic"\n'
        "}"
    )
    out = _khai._groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": raw_text.strip()},
        ],
        temperature=0.08,
        max_tokens=1100,
    )
    return _clean_sair_payload(_khai._extract_json_obj(out))


def extract_sair_ocr_groq(api_key: str, img_bytes: bytes) -> dict:
    data_url = _khai._prepare_image_b64(img_bytes)
    prompt = (
        "Read this Saudi license plate / Vehicle Istimarah (\u0631\u062e\u0635\u0629 \u0633\u064a\u0631) / National ID / Iqama / "
        "Basher traffic violation screen carefully.\n"
        "Infer Saudi plate_class from Istimarah or plate side-bar color if visible "
        "(white=\u062e\u0635\u0648\u0635\u064a, blue=\u0646\u0642\u0644 \u062e\u0627\u0635, yellow=\u0623\u062c\u0631\u0629/\u0646\u0642\u0644 \u0639\u0627\u0645, green=\u062f\u0628\u0644\u0648\u0645\u0627\u0633\u064a\u0629, motorcycle=\u062f\u0631\u0627\u062c\u0629 \u0622\u0644\u064a\u0629).\n"
        "Return ONLY valid JSON with these exact keys (use \"\" if not visible):\n"
        "{\n"
        '  "case_no": "Violation/case/reference number if visible",\n'
        '  "location": "Road/location in Arabic if visible on screen",\n'
        '  "classification": "Violation title in Arabic if visible on screen",\n'
        '  "vehicle_type": "Vehicle make, model, color, year in Arabic",\n'
        '  "plate_no": "Arabic plate letters separated by spaces + Western digits (e.g. \u0628 \u0631 \u062f 3318)",\n'
        '  "plate_class": "\u062e\u0635\u0648\u0635\u064a or \u0646\u0642\u0644 \u062e\u0627\u0635 or \u0646\u0642\u0644 \u0639\u0627\u0645 or \u0623\u062c\u0631\u0629 or \u062f\u0631\u0627\u062c\u0629 \u0622\u0644\u064a\u0629 or \u062f\u0628\u0644\u0648\u0645\u0627\u0633\u064a\u0629",\n'
        '  "owner_name": "Full Arabic owner/driver name if visible",\n'
        '  "owner_id": "10-digit National ID or Iqama in digits 0-9 if visible",\n'
        '  "phone": "05xxxxxxxx if visible",\n'
        '  "chassis_no": "VIN / Chassis number if visible"\n'
        "}"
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
                    "max_tokens": 800,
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
                return _clean_sair_payload(parsed)
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Sair Vision OCR failed")


def apply_pending_sair_patch() -> None:
    patch = st.session_state.pop("_khai_sair_pending", None)
    if not isinstance(patch, dict) or not patch:
        return
    wmap = _discover_sair_widgets()
    filled = 0
    for kname, meta in wmap.items():
        slot = meta["slot"]
        val = str(patch.get(slot) or "").strip()
        if not val:
            continue
        wtype = meta["wtype"]
        if wtype in ("selectbox", "radio"):
            opts = meta.get("options") or []
            if not opts:
                continue
            matched = next((o for o in opts if o == val), "") or next((o for o in opts if val in o or o in val), "")
            if not matched:
                continue
            val = matched
        mc = meta.get("max_chars")
        if isinstance(mc, int) and mc > 0:
            val = val[:mc]
        try:
            st.session_state[kname] = val
            filled += 1
        except Exception:
            pass
    st.session_state["_khai_sair_last_cnt"] = filled
    if patch.get("traffic_law_ref"):
        st.session_state["_khai_sair_law_ref"] = str(patch["traffic_law_ref"]).strip()


def on_app_rerun() -> None:
    st.session_state["_khai_sair_bar_drawn"] = False
    apply_pending_sair_patch()


def render_sair_ai_bar() -> None:
    pop_fn = getattr(st, "popover", None)
    ctx = pop_fn(_BTN_SAIR, use_container_width=True) if callable(pop_fn) else st.expander(_BTN_SAIR, expanded=False)
    with ctx:
        api_key = _khai._get_groq_key()
        if not api_key:
            mk = st.text_input("GROQ_API_KEY (gsk_...)", type="password", key="_khai_sair_mk")
            if mk.strip().startswith("gsk_"):
                st.session_state["_khai_manual_key"] = mk.strip()
                api_key = mk.strip()
            if not api_key:
                return

        audio_fn = getattr(st, "audio_input", None)
        if callable(audio_fn):
            aud = audio_fn(
                "\U0001f399\ufe0f \u0625\u0645\u0644\u0627\u0621 \u0627\u0644\u0636\u0628\u0637 \u0643\u0627\u0645\u0644\u0627\u064b (\u0627\u0644\u0645\u0631\u0643\u0628\u0629\u060c \u0627\u0644\u0644\u0648\u062d\u0629\u060c \u0627\u0644\u0645\u0648\u0642\u0639\u060c \u0627\u0644\u0633\u0627\u0626\u0642\u060c \u0648\u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0629) \u2014 \u062a\u0639\u0628\u0626\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0629",
                key="_khai_sair_mic",
            )
            if aud is not None:
                ab = aud.getvalue()
                if ab:
                    ah = hashlib.sha256(ab).hexdigest()[:16]
                    if ah != st.session_state.get("_khai_sair_ah"):
                        with st.spinner("\U0001f694 \u062c\u0627\u0631\u064a \u062a\u0641\u0631\u064a\u063a \u0627\u0644\u0636\u0628\u0637 \u0648\u062a\u0643\u064a\u064a\u0641 \u0627\u0644\u0645\u062e\u0627\u0644\u0641\u0629 \u0646\u0638\u0627\u0645\u064a\u0627\u064b..."):
                            tr = _khai.transcribe_audio_groq(api_key, ab, "sair.wav")
                            res = analyze_sair_text_groq(api_key, tr) if tr else {}
                        st.session_state["_khai_sair_ah"] = ah
                        if res:
                            st.session_state["_khai_sair_pending"] = res
                            st.rerun()

        img = st.file_uploader(
            "\U0001f4f8 \u062a\u0635\u0648\u064a\u0631 (\u0644\u0648\u062d\u0629 \u0627\u0644\u0645\u0631\u0643\u0628\u0629 / \u0627\u0644\u0627\u0633\u062a\u0645\u0627\u0631\u0629 / \u0627\u0644\u0647\u0648\u064a\u0629 / \u0634\u0627\u0634\u0629 \u0628\u0627\u0634\u0631) \u2014 \u062f\u0645\u062c \u062a\u0644\u0642\u0627\u0626\u064a",
            type=["jpg", "jpeg", "png", "webp"],
            key="_khai_sair_img",
        )
        if img is not None:
            ib = img.getvalue()
            if ib:
                ih = hashlib.sha256(ib).hexdigest()[:16]
                if ih != st.session_state.get("_khai_sair_ih"):
                    with st.spinner("\U0001f50d \u062c\u0627\u0631\u064a \u0642\u0631\u0627\u0621\u0629 \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0645\u0631\u0643\u0628\u0629 \u0648\u0627\u0644\u0644\u0648\u062d\u0629..."):
                        ocr_d = extract_sair_ocr_groq(api_key, ib)
                    st.session_state["_khai_sair_ih"] = ih
                    if ocr_d:
                        st.session_state["_khai_sair_pending"] = ocr_d
                        st.rerun()

        txt = st.text_input(
            "\U0001f4cb \u0623\u0648 \u0627\u0644\u0635\u0642 \u0628\u0644\u0627\u063a \u0627\u0644\u0639\u0645\u0644\u064a\u0627\u062a / \u0627\u0644\u0648\u0627\u062a\u0633\u0627\u0628 \u0647\u0646\u0627",
            key="_khai_sair_txt",
        )
        if txt.strip() and st.button("\u26a1 \u062a\u0641\u0631\u064a\u063a \u0641\u064a \u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0633\u064a\u0631", use_container_width=True, key="_khai_sair_go"):
            with st.spinner("\u26a1 \u062c\u0627\u0631\u064a \u0627\u0644\u062a\u0641\u0631\u064a\u063a..."):
                res = analyze_sair_text_groq(api_key, txt)
            if res:
                st.session_state["_khai_sair_pending"] = res
                st.rerun()

    law_ref = str(st.session_state.get("_khai_sair_law_ref") or "").strip()
    cnt = st.session_state.pop("_khai_sair_last_cnt", None)
    if cnt:
        msg = f"\u2705 \u062a\u0645 \u062a\u0639\u0628\u0626\u0629 ({cnt}) \u062d\u0642\u0648\u0644 \u0641\u064a \u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0633\u064a\u0631."
        if law_ref:
            msg += f" | \U0001f4d6 \u0646\u0638\u0627\u0645 \u0627\u0644\u0645\u0631\u0648\u0631: {law_ref}"
        st.success(msg)
    elif law_ref:
        st.caption(f"\U0001f4d6 \u0627\u0644\u062a\u0643\u064a\u064a\u0641 \u0627\u0644\u0627\u0633\u062a\u0631\u0634\u0627\u062f\u064a (\u0646\u0638\u0627\u0645 \u0627\u0644\u0645\u0631\u0648\u0631): {law_ref}")


def wrap_sair_form(orig_fn):
    if getattr(orig_fn, "_khai_sair_wrapped", False):
        return orig_fn

    def _wrapped(*args, **kwargs):
        apply_pending_sair_patch()
        if not st.session_state.get("_khai_sair_bar_drawn"):
            st.session_state["_khai_sair_bar_drawn"] = True
            try:
                render_sair_ai_bar()
            except Exception as exc:
                st.caption(f"\u26a0\ufe0f {exc}")
        prev_ti = getattr(_khai, "_IN_TI_WRAP", False)
        _khai._IN_TI_WRAP = True
        try:
            return orig_fn(*args, **kwargs)
        finally:
            _khai._IN_TI_WRAP = prev_ti

    _wrapped._khai_sair_wrapped = True
    return _wrapped
