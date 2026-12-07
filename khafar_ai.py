from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import streamlit as st

try:
    from streamlit.delta_generator import DeltaGenerator as _DG
except Exception:
    _DG = type(getattr(st, "_main", st))

_GROQ_BASE = "https://api.groq.com/openai/v1"
_UA = "groq-python/0.18.0"
_IN_TA_WRAP = False
_IN_TI_WRAP = False
_IN_NI_WRAP = False

_NON_CHAT_TOKENS = (
    "whisper", "tts", "orpheus", "playai", "guard", "safeguard",
    "embed", "rerank", "moderation",
)

_SKIP_TOKENS = (
    "json", "secret", "groq", "token", "sql", "css", "html", "pin", "password",
)

_PROTECTED_OFFICER_TOKENS = (
    "\u0645\u0633\u062a\u0644\u0645 \u0627\u0644\u062e\u0641\u0631",
    "\u0627\u0644\u0645\u0646\u0627\u0648\u0628",
    "\u0636\u0627\u0628\u0637 \u0627\u0644\u062e\u0641\u0631",
    "\u0645\u0639\u062f \u0627\u0644\u0628\u064a\u0627\u0646",
    "\u0645\u062d\u0631\u0631",
    "\u0631\u062c\u0644 \u0627\u0644\u0645\u0631\u0648\u0631",
    "\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0639\u0633\u0643\u0631\u064a",
    "\u0639\u0633\u0643\u0631\u064a",
    "officer",
    "duty_",
    "prepared_by",
)

_EXCLUDED_TI_TOKENS = (
    "\u0628\u062d\u062b",
    "\u0641\u0644\u062a\u0631",
    "\u062a\u0635\u0641\u064a\u0629",
    "\u0627\u0633\u062a\u0639\u0644\u0627\u0645",
    "\u0631\u0645\u0632",
    "\u0633\u0631\u064a",
    "\u0625\u062d\u062f\u0627\u062b\u064a\u0627\u062a",
    "\u0627\u062d\u062f\u0627\u062b\u064a\u0627\u062a",
    "search",
    "filter",
    "coords",
    "gps",
    "pin",
    "password",
    "token",
    "groq",
    "gsk_",
)

_POP_LABEL = "\U0001f399\ufe0f \u0625\u0645\u0644\u0627\u0621 \u0648\u0635\u064a\u0627\u063a\u0629 \u0628\u0627\u0644\u0635\u0648\u062a"
_MIC_HELP = "\u062a\u062d\u062f\u062b \u0628\u0627\u0644\u0648\u0627\u0642\u0639\u0629 \u062b\u0645 \u0623\u0648\u0642\u0641 \u0627\u0644\u062a\u0633\u062c\u064a\u0644 \u2014 \u0633\u062a\u064f\u0635\u0627\u063a \u0648\u062a\u0646\u0632\u0644 \u0641\u064a \u0627\u0644\u062e\u0627\u0646\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b"
_APPEND_LBL = "\u0625\u0636\u0627\u0641\u0629 \u0641\u0648\u0642 \u0627\u0644\u0646\u0635 \u0627\u0644\u062d\u0627\u0644\u064a (\u0628\u062f\u0644 \u0627\u0644\u0627\u0633\u062a\u0628\u062f\u0627\u0644)"
_SPIN_MSG = "\U0001f399\ufe0f \u062c\u0627\u0631\u064a \u0627\u0644\u062a\u0641\u0631\u064a\u063a \u0648\u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0645\u0631\u0648\u0631\u064a\u0629..."
_BTN_RAW = "\U0001f4dd \u0627\u0644\u0646\u0635 \u0627\u0644\u062d\u0631\u0641\u064a \u0641\u0642\u0637"
_BTN_FRM = "\u2728 \u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0631\u0633\u0645\u064a\u0629"

_CORE_SPLIT_SLOTS = frozenset({"party_name", "party_id", "plate_no", "vehicle_and_plate"})
_ANCHOR_ELIGIBLE_SLOTS = frozenset({"party_name", "party_id", "plate_no", "vehicle_and_plate", "vehicle_desc"})


def _norm_digits(val: str) -> str:
    out = []
    for ch in str(val or ""):
        o = ord(ch)
        if 0x0660 <= o <= 0x0669:
            out.append(chr(48 + (o - 0x0660)))
        elif 0x06F0 <= o <= 0x06F9:
            out.append(chr(48 + (o - 0x06F0)))
        else:
            out.append(ch)
    return "".join(out)


def _get_groq_key() -> str:
    try:
        for k in ("GROQ_API_KEY", "groq_api_key", "GROQ_KEY", "KEY"):
            val = str(st.secrets.get(k, "")).strip()
            if val.startswith("gsk_"):
                return val
        for val in st.secrets.values():
            if isinstance(val, str) and val.strip().startswith("gsk_"):
                return val.strip()
    except Exception:
        pass
    env_k = os.environ.get("GROQ_API_KEY", "").strip()
    if env_k.startswith("gsk_"):
        return env_k
    return str(st.session_state.get("_khai_manual_key") or "").strip()


def _get_available_models(api_key: str) -> list[str]:
    cache_k = "_khai_models_" + hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:10]
    try:
        cached = st.session_state.get(cache_k)
        if isinstance(cached, list) and cached:
            return cached
    except Exception:
        pass
    try:
        req = urllib.request.Request(
            f"{_GROQ_BASE}/models",
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": _UA},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        ids = [
            str(m.get("id") or "").strip()
            for m in (data.get("data") or [])
            if m.get("id") and m.get("active", True) is not False
        ]
        if ids:
            try:
                st.session_state[cache_k] = ids
            except Exception:
                pass
        return ids
    except Exception:
        return []


def _clean_llm_output(text: str) -> str:
    s = str(text or "").strip()
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.DOTALL).strip()
    if "<think>" in s:
        s = s.split("</think>")[-1].split("<think>")[0].strip()
    s = re.sub(r"^```(?:json|text|arabic)?\s*", "", s, flags=re.I)
    s = re.sub(r"\s*```$", "", s)
    return s.strip().strip('"')


def _extract_json_obj(text: str) -> dict:
    s = _clean_llm_output(text)
    m = re.search(r"\{.*\}", s, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _groq_json_post(api_key: str, endpoint: str, payload: dict, timeout: int = 40) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{_GROQ_BASE}/{endpoint.lstrip('/')}",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": _UA,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_txt = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Groq HTTP {exc.code}: {err_txt[:220]}") from exc


def _rank_chat_models(api_key: str) -> list[str]:
    avail = _get_available_models(api_key)
    chat_avail = [m for m in avail if not any(tok in m.lower() for tok in _NON_CHAT_TOKENS)]
    prefs = [
        "gpt-oss-120b", "llama-4-maverick", "llama-4-scout", "kimi-k2",
        "qwen3-32b", "qwen", "llama-3.3-70b", "gpt-oss-20b", "llama-3.1-8b", "llama",
    ]
    ordered: list[str] = []
    try:
        last_ok = str(st.session_state.get("_khai_ok_chat_model") or "").strip()
    except Exception:
        last_ok = ""
    if last_ok and (not chat_avail or last_ok in chat_avail):
        ordered.append(last_ok)
    for pat in prefs:
        for m in chat_avail:
            if pat in m.lower() and m not in ordered:
                ordered.append(m)
    for m in chat_avail:
        if m not in ordered:
            ordered.append(m)
    for fb in (
        "openai/gpt-oss-120b",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "meta-llama/llama-4-maverick-17b-128e-instruct",
        "moonshotai/kimi-k2-instruct",
        "qwen/qwen3-32b",
        "llama-3.1-8b-instant",
    ):
        if fb not in ordered:
            ordered.append(fb)
    return ordered


def _pick_vision_models(api_key: str) -> list[str]:
    avail = _get_available_models(api_key)
    prefs = [
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "meta-llama/llama-4-maverick-17b-128e-instruct",
    ]
    chosen: list[str] = []
    for p in prefs:
        if not avail or p in avail:
            chosen.append(p)
    for m in avail:
        low = m.lower()
        if any(w in low for w in ("scout", "maverick", "vision", "pixtral", "vl", "llama-4")) and m not in chosen:
            chosen.append(m)
    for p in prefs:
        if p not in chosen:
            chosen.append(p)
    return chosen


def _groq_chat_complete(api_key: str, messages: list[dict], temperature: float = 0.12, max_tokens: int = 1400) -> str:
    errors: list[str] = []
    for model_id in _rank_chat_models(api_key)[:10]:
        try:
            res = _groq_json_post(
                api_key,
                "chat/completions",
                {
                    "model": model_id,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "messages": messages,
                },
            )
            msg = (res.get("choices") or [{}])[0].get("message") or {}
            out = _clean_llm_output(str(msg.get("content") or ""))
            if out:
                try:
                    st.session_state["_khai_ok_chat_model"] = model_id
                except Exception:
                    pass
                return out
        except Exception as exc:
            errors.append(f"{model_id}: {exc}")
    raise RuntimeError(errors[-1] if errors else "No active Groq chat model responded")


def transcribe_audio_groq(api_key: str, audio_bytes: bytes, filename: str = "mic.wav") -> str:
    ahash = hashlib.sha256(audio_bytes).hexdigest()[:16]
    cache_map = st.session_state.setdefault("_khai_audio_cache", {})
    if isinstance(cache_map, dict) and cache_map.get(ahash):
        return str(cache_map[ahash])

    ext = (Path(filename).suffix or ".wav").lower()
    if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac", ".mp4"):
        ext = ".wav"
    prompt_hint = (
        "\u062d\u0627\u062f\u062b \u0645\u0631\u0648\u0631\u064a\u060c \u0642\u0633\u0645 \u0645\u0631\u0648\u0631 \u0627\u0644\u0639\u0627\u0631\u0636\u0629\u060c "
        "\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0623\u0648\u0644\u060c \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a\u060c "
        "\u0647\u0648\u064a\u0629\u060c \u0625\u0642\u0627\u0645\u0629\u060c \u062c\u0648\u0627\u0644\u060c \u0631\u0642\u0645 \u0627\u0644\u0644\u0648\u062d\u0629\u060c \u062a\u0646\u0627\u0632\u0644\u060c \u0643\u0641\u0627\u0644\u0629"
    )
    avail_w = [m for m in _get_available_models(api_key) if "whisper" in m.lower()]
    w_models = []
    for c in ("whisper-large-v3-turbo", "whisper-large-v3", *avail_w):
        if c not in w_models:
            w_models.append(c)

    last_err = ""
    for model_id in w_models:
        boundary = f"----KhafarBoundary{uuid.uuid4().hex}"
        parts: list[bytes] = []
        for k, v in (("model", model_id), ("language", "ar"), ("temperature", "0"), ("response_format", "json"), ("prompt", prompt_hint)):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="speech{ext}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode("utf-8")
            + audio_bytes
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        req = urllib.request.Request(
            f"{_GROQ_BASE}/audio/transcriptions",
            data=b"".join(parts),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "User-Agent": _UA,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            txt = str(res.get("text") or "").strip()
            if txt and isinstance(cache_map, dict):
                cache_map[ahash] = txt
            return txt
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Audio transcription failed")


def _prepare_image_b64(img_bytes: bytes) -> str:
    try:
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(img_bytes))
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.thumbnail((1500, 1500))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=86)
        img_bytes = buf.getvalue()
    except Exception:
        pass
    return "data:image/jpeg;base64," + base64.b64encode(img_bytes).decode("ascii")


def _postprocess_party_dict(raw: dict) -> dict:
    d = {k: str(v or "").strip() for k, v in (raw or {}).items() if not isinstance(v, (dict, list))}

    pid = re.sub(r"\D", "", _norm_digits(d.get("party_id", "")))
    if len(pid) >= 10:
        m10 = re.search(r"[12]\d{9}", pid)
        pid = m10.group(0) if m10 else pid[:10]
    d["party_id"] = pid

    ph = re.sub(r"[^\d+]", "", _norm_digits(d.get("phone", "")))
    if ph.startswith("+9665") and len(ph) == 13:
        ph = "0" + ph[4:]
    elif ph.startswith("9665") and len(ph) == 12:
        ph = "0" + ph[3:]
    elif ph.startswith("5") and len(ph) == 9:
        ph = "0" + ph
    d["phone"] = ph

    d["incident_no"] = _norm_digits(d.get("incident_no", "")).strip()
    d["chassis_no"] = _norm_digits(d.get("chassis_no", "")).upper().replace(" ", "")
    d["vehicle_year"] = re.sub(r"\D", "", _norm_digits(d.get("vehicle_year", "")))[:4]
    d["dob"] = _norm_digits(d.get("dob", "")).strip()

    plate = _norm_digits(d.get("plate_no", "")).strip()
    plate = re.sub(r"\s+", " ", plate.replace("-", " ").replace("_", " ")).strip()
    d["plate_no"] = plate

    nat = d.get("nationality", "").strip()
    if not nat and len(pid) == 10 and pid.startswith("1"):
        nat = "\u0633\u0639\u0648\u062f\u064a"
    d["nationality"] = nat

    age_s = re.sub(r"\D", "", _norm_digits(d.get("age", "")))
    age_val = int(age_s) if age_s.isdigit() and 1 <= int(age_s) <= 120 else 0
    if not age_val and d["dob"]:
        years = [int(y) for y in re.findall(r"\b(13\d{2}|14[0-4]\d|19\d{2}|20[0-2]\d)\b", d["dob"])]
        if years:
            y = years[0]
            calc = (1448 - y) if y < 1600 else (2026 - y)
            if 1 <= calc <= 115:
                age_val = calc
    d["age"] = str(age_val) if age_val else ""

    v_desc = _norm_digits(d.get("vehicle_desc", "")).strip()
    v_col = d.get("vehicle_color", "").strip()
    v_yr = d["vehicle_year"]
    if v_desc and v_col and v_col not in v_desc:
        v_desc = f"{v_desc} {v_col}".strip()
    if v_desc and v_yr and v_yr not in v_desc:
        v_desc = f"{v_desc} {v_yr}".strip()
    d["vehicle_desc"] = v_desc

    if v_desc and plate:
        d["vehicle_and_plate"] = f"{v_desc} - {plate}"
    elif v_desc or plate:
        d["vehicle_and_plate"] = v_desc or plate
    else:
        d["vehicle_and_plate"] = ""

    return d


def extract_party_ocr_groq(api_key: str, img_bytes: bytes) -> dict:
    data_url = _prepare_image_b64(img_bytes)
    prompt = (
        "Read this Saudi document / National ID (\u0647\u0648\u064a\u0629 \u0648\u0637\u0646\u064a\u0629) / Iqama (\u0625\u0642\u0627\u0645\u0629) / "
        "Vehicle Registration Istimarah (\u0631\u062e\u0635\u0629 \u0633\u064a\u0631) / Driver License / Saudi License Plate / "
        "Najm or Basher traffic screen carefully. Current year is 2026 AD / 1448 AH.\n"
        "Return ONLY a valid JSON object with these exact keys (use \"\" if not visible):\n"
        "{\n"
        '  "party_name": "Full Arabic person/owner name",\n'
        '  "party_id": "10-digit National ID or Iqama number in digits 0-9",\n'
        '  "nationality": "Nationality in Arabic (e.g. \u0633\u0639\u0648\u062f\u064a, \u064a\u0645\u0646\u064a, \u0645\u0635\u0631\u064a)",\n'
        '  "dob": "Date of birth as printed (YYYY/MM/DD)",\n'
        '  "age": "Calculated age in years if DOB is visible, else empty",\n'
        '  "phone": "Mobile number 05xxxxxxxx if visible",\n'
        '  "plate_no": "Arabic plate letters separated by spaces + digits (e.g. \u0639 \u0645 \u0646 2039)",\n'
        '  "vehicle_desc": "Vehicle make, model, and color in Arabic (e.g. \u0643\u064a\u0627 K5 \u0631\u0635\u0627\u0635\u064a)",\n'
        '  "vehicle_color": "Vehicle color in Arabic",\n'
        '  "vehicle_year": "4-digit model year",\n'
        '  "chassis_no": "Vehicle VIN / Chassis number if visible",\n'
        '  "license_no": "Driving license number if visible",\n'
        '  "workplace": "Employer / sponsor / workplace if visible",\n'
        '  "incident_no": "Accident or report reference number if visible",\n'
        '  "road_name": "Accident road or location name in Arabic if visible"\n'
        "}"
    )
    last_err = ""
    for v_model in _pick_vision_models(api_key):
        try:
            res = _groq_json_post(
                api_key,
                "chat/completions",
                {
                    "model": v_model,
                    "temperature": 0.0,
                    "max_tokens": 900,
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
            parsed = _extract_json_obj(raw_out)
            if parsed:
                return _postprocess_party_dict(parsed)
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Vision OCR failed")


def parse_party_text_groq(api_key: str, raw_text: str) -> dict:
    sys_p = (
        "Extract Saudi traffic accident / party data from the Arabic voice transcript or WhatsApp dispatch text. "
        "Current year is 2026 AD / 1448 AH. "
        "Return ONLY valid JSON with this structure:\n"
        "{\n"
        '  "incident_no": "accident/case number if mentioned else empty",\n'
        '  "road_name": "road/location if mentioned else empty",\n'
        '  "parties": [\n'
        "    {\n"
        '      "party_name": "", "party_id": "", "nationality": "", "dob": "", "age": "",\n'
        '      "phone": "", "plate_no": "", "vehicle_desc": "", "vehicle_color": "",\n'
        '      "vehicle_year": "", "chassis_no": "", "workplace": ""\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Include 1 object in parties if one person/vehicle is described, or multiple objects in order if multiple parties (e.g. Party 1 & Party 2, or Makfool & Kafeel) are described. Never invent missing values."
    )
    out = _groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": raw_text.strip()},
        ],
        temperature=0.05,
        max_tokens=1200,
    )
    obj = _extract_json_obj(out)
    parties_raw = obj.get("parties") if isinstance(obj.get("parties"), list) else ([obj] if obj else [])
    parties = [_postprocess_party_dict(p) for p in parties_raw if isinstance(p, dict)]
    return {
        "incident_no": _norm_digits(str(obj.get("incident_no") or "")).strip(),
        "road_name": str(obj.get("road_name") or "").strip(),
        "parties": parties,
    }


def _infer_field_style(field_label: str) -> str:
    lbl = str(field_label or "")
    if any(w in lbl for w in ("\u0645\u0642\u062a\u0646\u064a\u0627\u062a", "\u062c\u0631\u062f", "\u0645\u0636\u0628\u0648\u0637\u0627\u062a", "\u0645\u062d\u062a\u0648\u064a\u0627\u062a")):
        return "Format the spoken items into a clean, numbered Arabic vehicle property inventory list with exact quantities/condition."
    if any(w in lbl for w in ("\u0635\u0644\u062d", "\u062a\u0646\u0627\u0632\u0644", "\u0627\u062a\u0641\u0627\u0642", "\u0634\u0631\u0648\u0637")):
        return "Format into crisp formal Saudi Traffic reconciliation/waiver wording preserving exact terms mentioned."
    if "\u0647\u0631\u0648\u0628" in lbl:
        return "Format into formal Saudi Traffic hit-and-run report description."
    if any(w in lbl for w in ("\u0645\u062d\u0636\u0631", "\u0645\u0639\u0627\u064a\u0646\u0629", "\u0625\u062b\u0628\u0627\u062a \u062d\u0627\u0644\u0629", "\u0645\u0634\u0627\u0647\u062f\u0629")):
        return "Format into formal Saudi Traffic field officer observation report wording."
    if any(w in lbl for w in ("\u0625\u0635\u0627\u0628", "\u0645\u0635\u0627\u0628", "\u0637\u0628\u064a", "\u0633\u0645\u0648\u0645")):
        return "Format into formal Saudi Traffic medical/injury case summary suitable for official referral."
    return f'Format into crisp, formal Saudi Traffic Police statement/field wording suitable for "{lbl}".'


def draft_for_field_groq(api_key: str, raw_notes: str, field_label: str) -> str:
    style_rule = _infer_field_style(field_label)
    sys_p = (
        "You are an official traffic field report drafter for Saudi Public Security - Traffic Department "
        "(\u0627\u0644\u0645\u0631\u0648\u0631 \u0627\u0644\u0633\u0639\u0648\u062f\u064a). "
        f"{style_rule}\n"
        "STRICT RULES:\n"
        "1. Output ONLY the final Arabic text ready to sit directly inside the form box (no greetings, no titles, no asterisks).\n"
        "2. NEVER invent names, IDs, plates, dates, times, injuries, or facts that were not spoken.\n"
        "3. Keep it concise, clear, and legally sound."
    )
    return _groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": raw_notes.strip()},
        ],
        temperature=0.12,
        max_tokens=1200,
    )


def _is_inside_form(dg) -> bool:
    for mod_path in ("streamlit.elements.lib.form_utils", "streamlit.elements.form"):
        try:
            mod = __import__(mod_path, fromlist=["current_form_id"])
            if mod.current_form_id(dg):
                return True
        except Exception:
            pass
    try:
        adg = getattr(dg, "_active_dg", dg)
        fd = getattr(adg, "_form_data", None)
        if fd and getattr(fd, "form_id", ""):
            return True
    except Exception:
        pass
    return False


def _classify_ti_slot(label: str, key_str: str) -> str:
    comb = f"{label} {key_str}".lower().strip()
    lbl = str(label or "").lower().strip()
    if any(tok in comb for tok in _PROTECTED_OFFICER_TOKENS):
        return ""
    if any(tok in comb for tok in _EXCLUDED_TI_TOKENS):
        return ""

    has_veh = any(w in lbl for w in ("\u0645\u0631\u0643\u0628\u0629", "\u0645\u0631\u0643\u0628\u0647", "\u0633\u064a\u0627\u0631\u0629", "\u0633\u064a\u0627\u0631\u0647"))
    has_plt = any(w in lbl for w in ("\u0644\u0648\u062d\u0629", "\u0644\u0648\u062d\u0647"))
    if has_veh and has_plt:
        return "vehicle_and_plate"

    if any(w in comb for w in ("\u0647\u0648\u064a\u0629", "\u0647\u0648\u064a\u0647", "\u0625\u0642\u0627\u0645\u0629", "\u0627\u0642\u0627\u0645\u0629", "\u0627\u0642\u0627\u0645\u0647", "\u0633\u062c\u0644 \u0645\u062f\u0646\u064a", "\u0627\u0644\u0633\u062c\u0644 \u0627\u0644\u0645\u062f\u0646\u064a", "national_id", "iqama", "party_id")):
        return "party_id"

    if any(w in comb for w in ("\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u062f\u062b", "\u0631\u0642\u0645 \u0627\u0644\u0628\u0644\u0627\u063a", "\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0645\u0631\u062c\u0639\u064a", "\u0645\u0631\u062c\u0639 \u0627\u0644\u062d\u0627\u062f\u062b", "\u0631\u0642\u0645 \u0627\u0644\u0642\u0636\u064a\u0629", "\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u0644\u0629", "case_no", "incident_no", "acc_no", "doc_no")):
        return "incident_no"

    if any(w in comb for w in ("\u0645\u0648\u0642\u0639 \u0627\u0644\u062d\u0627\u062f\u062b", "\u0645\u0643\u0627\u0646 \u0627\u0644\u062d\u0627\u062f\u062b", "\u0627\u0633\u0645 \u0627\u0644\u0637\u0631\u064a\u0642", "\u0627\u0644\u0637\u0631\u064a\u0642 /", "\u0627\u0644\u0645\u0648\u0642\u0639", "sair_location", "road_name", "acc_loc")):
        return "road_name"

    if any(w in comb for w in ("\u062c\u0648\u0627\u0644", "\u0647\u0627\u062a\u0641", "\u062a\u0648\u0627\u0635\u0644", "phone", "mobile")):
        return "phone"

    if any(w in comb for w in ("\u062c\u0646\u0633\u064a\u0629", "\u062c\u0646\u0633\u064a\u0647", "nationality")):
        return "nationality"

    if any(w in comb for w in ("\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f", "\u0645\u064a\u0644\u0627\u062f", "dob", "birth")):
        return "dob"

    if any(w in lbl for w in ("\u0627\u0644\u0639\u0645\u0631", "\u0639\u0645\u0631 \u0627\u0644\u0645\u0635\u0627\u0628", "\u0627\u0644\u0633\u0646")) or re.search(r"(?:^|_)(?:age)(?:$|_)", key_str.lower()):
        return "age"

    if any(w in comb for w in ("\u0647\u064a\u0643\u0644", "\u0634\u0627\u0635\u064a", "chassis", "vin")):
        return "chassis_no"

    if (has_plt or "plate" in comb) and not any(x in comb for x in ("\u0641\u0626\u0629 \u0627\u0644\u0644\u0648\u062d\u0629", "\u0646\u0648\u0639 \u0627\u0644\u0644\u0648\u062d\u0629", "plate_class", "plate_type")):
        return "plate_no"

    if any(w in lbl for w in ("\u0644\u0648\u0646 \u0627\u0644\u0645\u0631\u0643\u0628\u0629", "\u0644\u0648\u0646 \u0627\u0644\u0633\u064a\u0627\u0631\u0629")) or "vehicle_color" in comb:
        return "vehicle_color"

    if any(w in lbl for w in ("\u0633\u0646\u0629 \u0627\u0644\u0635\u0646\u0639", "\u0645\u0648\u062f\u064a\u0644 \u0627\u0644\u0645\u0631\u0643\u0628\u0629")) or "vehicle_year" in comb:
        return "vehicle_year"

    if (any(w in lbl for w in ("\u0646\u0648\u0639 \u0627\u0644\u0645\u0631\u0643\u0628\u0629", "\u0627\u0644\u0645\u0631\u0643\u0628\u0629", "\u0646\u0648\u0639 \u0627\u0644\u0633\u064a\u0627\u0631\u0629", "\u0637\u0631\u0627\u0632")) or "vehicle_type" in comb or "vehicle_desc" in comb) and not any(
        x in lbl for x in ("\u062a\u0644\u0641\u064a\u0627\u062a", "\u0623\u0636\u0631\u0627\u0631", "\u062d\u0627\u0644\u0629 \u0627\u0644\u0645\u0631\u0643\u0628\u0629", "\u0645\u0643\u0627\u0646 \u062d\u062c\u0632")
    ):
        return "vehicle_desc"

    if any(w in lbl for w in ("\u062c\u0647\u0629 \u0627\u0644\u0639\u0645\u0644", "\u0645\u0642\u0631 \u0627\u0644\u0639\u0645\u0644")):
        return "workplace"

    if any(w in lbl for w in ("\u0631\u0642\u0645 \u0627\u0644\u0631\u062e\u0635\u0629", "\u0631\u062e\u0635\u0629 \u0627\u0644\u0642\u064a\u0627\u062f\u0629")):
        return "license_no"

    name_Blockers = (
        "\u0637\u0631\u064a\u0642", "\u0634\u0627\u0631\u0639", "\u0645\u0648\u0642\u0639", "\u062d\u064a", "\u0645\u062f\u064a\u0646\u0629",
        "\u0645\u0633\u062a\u0634\u0641\u0649", "\u062c\u0647\u0629", "\u0645\u0631\u0643\u0628\u0629", "\u0633\u064a\u0627\u0631\u0629",
        "\u0645\u062e\u0627\u0644\u0641\u0629", "\u0646\u0645\u0648\u0630\u062c", "\u0642\u0633\u0645", "\u0625\u062f\u0627\u0631\u0629",
    )
    if not any(b in lbl for b in name_Blockers):
        if any(w in lbl for w in ("\u0627\u0633\u0645", "\u0627\u0644\u0627\u0633\u0645", "\u0627\u0644\u0645\u0642\u0631", "\u0627\u0644\u0645\u0633\u062a\u0644\u0645", "\u0627\u0644\u0645\u0628\u0644\u063a", "\u0627\u0644\u0645\u0628\u0644\u0651\u063a", "\u0627\u0644\u0645\u0643\u0641\u0648\u0644", "\u0627\u0644\u0643\u0641\u064a\u0644", "\u0627\u0644\u0645\u0635\u0627\u0628", "\u0627\u0644\u0645\u0627\u0644\u0643", "\u0627\u0644\u0633\u0627\u0626\u0642")) or any(
            k in comb for k in ("owner_name", "party_name", "driver_name")
        ):
            return "party_name"

    return ""


def _detect_explicit_party_tag(label: str, key_str: str) -> tuple[str, str]:
    comb = _norm_digits(f"{label} {key_str}").lower()
    if "\u0627\u0644\u0645\u0643\u0641\u0648\u0644" in comb or "makfool" in comb or "bailed" in comb:
        return "makfool", "\U0001f4f7 \u0645\u0633\u062d \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0645\u0643\u0641\u0648\u0644 (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    if "\u0627\u0644\u0643\u0641\u064a\u0644" in comb or "kafeel" in comb or "guarantor" in comb:
        return "kafeel", "\U0001f4f7 \u0645\u0633\u062d \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0643\u0641\u064a\u0644 (\u0647\u0648\u064a\u0629 / \u0635\u0648\u062a)"
    if "\u0647\u0627\u0631\u0628" in comb or "flee" in comb:
        return "fleeing", "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0645\u0631\u0643\u0628\u0629 \u0627\u0644\u0647\u0627\u0631\u0628\u0629 (\u0644\u0648\u062d\u0629 / \u0628\u0644\u0627\u063a)"

    m_inj = re.search(r"(?:\u0645\u0635\u0627\u0628|inj(?:ured)?)[^\d]{0,6}([1-9])", comb)
    if m_inj:
        n = m_inj.group(1)
        return f"injured_{n}", f"\U0001f4f7 \u0645\u0633\u062d \u0647\u0648\u064a\u0629 \u0627\u0644\u0645\u0635\u0627\u0628 ({n})"

    if any(x in comb for x in ("\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a", "\u0637\u0631\u0641 \u062b\u0627\u0646\u064a", "\u0637\u0631\u0641 2", "\u0637\u0631\u0641 (2)")) or re.search(r"(?:^|_)(?:p2|party_?2)(?:$|_)", comb):
        return "party_2", "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    if any(x in comb for x in ("\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0644\u062b", "\u0637\u0631\u0641 \u062b\u0627\u0644\u062b", "\u0637\u0631\u0641 3", "\u0637\u0631\u0641 (3)")) or re.search(r"(?:^|_)(?:p3|party_?3)(?:$|_)", comb):
        return "party_3", "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0644\u062b (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    if any(x in comb for x in ("\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0631\u0627\u0628\u0639", "\u0637\u0631\u0641 4", "\u0637\u0631\u0641 (4)")) or re.search(r"(?:^|_)(?:p4|party_?4)(?:$|_)", comb):
        return "party_4", "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0631\u0627\u0628\u0639 (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    if any(x in comb for x in ("\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0623\u0648\u0644", "\u0637\u0631\u0641 \u0623\u0648\u0644", "\u0637\u0631\u0641 1", "\u0637\u0631\u0641 (1)")) or re.search(r"(?:^|_)(?:p1|party_?1)(?:$|_)", comb):
        return "party_1", "\U0001f4f7 \u0645\u0633\u062d \u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629 / \u0628\u0644\u0627\u063a"
    return "", ""


def _default_group_btn_label(auto_idx: int) -> str:
    if auto_idx <= 1:
        return "\U0001f4f7 \u0645\u0633\u062d \u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629 / \u0628\u0644\u0627\u063a"
    if auto_idx == 2:
        return "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    if auto_idx == 3:
        return "\U0001f4f7 \u0645\u0633\u062d \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0644\u062b (\u0647\u0648\u064a\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629)"
    return f"\U0001f4f7 \u0645\u0633\u062d \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0637\u0631\u0641 ({auto_idx})"


def _enqueue_party_data(
    gid: str,
    party_data: dict,
    shared_data: dict | None = None,
    extra_parties: list[dict] | None = None,
    current_wid: str = "",
    current_slot: str = "",
) -> tuple[int, bool]:
    snap_groups: dict = st.session_state.get("_khai_snap_groups") or {}
    live_groups: dict = st.session_state.get("_khai_live_groups") or {}
    snap_shared: dict = st.session_state.get("_khai_snap_shared") or {}
    live_shared: dict = st.session_state.get("_khai_live_shared") or {}
    rendered_now: set = st.session_state.get("_khai_rendered_wids") or set()
    q: dict = st.session_state.setdefault("_khai_queued_fills", {})

    grp_slots = {}
    if gid in snap_groups:
        grp_slots.update(snap_groups[gid].get("slots", {}))
    if gid in live_groups:
        grp_slots.update(live_groups[gid].get("slots", {}))
    if current_wid and current_slot:
        grp_slots.setdefault(current_slot, current_wid)

    queued_cnt = 0
    needs_rerun = False

    def _put_slot(slot_map: dict, sk: str, val: str, only_if_empty: bool = False):
        nonlocal queued_cnt, needs_rerun
        v = str(val or "").strip()
        if not v or sk not in slot_map:
            return
        wid = slot_map[sk]
        if only_if_empty and wid.startswith("k:"):
            uk = wid[2:]
            cur_v = str(st.session_state.get(uk) or "").strip()
            if cur_v and cur_v not in ("-", "\u2014", "\u064a\u062d\u062f\u062f \u0644\u0627\u062d\u0642\u0627", "\u0628\u062f\u0648\u0646"):
                return
        q[wid] = v
        queued_cnt += 1
        if wid in rendered_now:
            needs_rerun = True

    for sk, sval in (party_data or {}).items():
        _put_slot(grp_slots, sk, sval, only_if_empty=False)

    merged_shared = {**snap_shared, **live_shared}
    sd = shared_data or party_data or {}
    for s_key in ("incident_no", "road_name"):
        _put_slot(merged_shared, s_key, sd.get(s_key, ""), only_if_empty=True)

    if extra_parties:
        g_order = list(snap_groups.keys()) or list(live_groups.keys())
        start_pos = (g_order.index(gid) + 1) if gid in g_order else 1
        for offset, ep in enumerate(extra_parties):
            idx_g = start_pos + offset
            if idx_g < len(g_order):
                other_gid = g_order[idx_g]
                other_slots = snap_groups.get(other_gid, {}).get("slots", {})
                for sk, sval in ep.items():
                    _put_slot(other_slots, sk, sval, only_if_empty=False)

    return queued_cnt, (needs_rerun or not grp_slots)


def _render_party_scanner_popover(dg_self, gid: str, btn_label: str, current_wid: str, current_slot: str) -> None:
    pop_fn = getattr(dg_self, "popover", None)
    ctx = pop_fn(btn_label) if callable(pop_fn) else dg_self.expander(btn_label, expanded=False)
    with ctx:
        api_key = _get_groq_key()
        if not api_key:
            mk = st.text_input("GROQ_API_KEY (gsk_...)", type="password", key=f"_khai_pmk_{gid}")
            if mk.strip().startswith("gsk_"):
                st.session_state["_khai_manual_key"] = mk.strip()
                api_key = mk.strip()
            if not api_key:
                return

        up_img = st.file_uploader(
            "\U0001f4f8 \u0635\u0648\u0651\u0631 \u0623\u0648 \u0627\u062e\u062a\u0631 (\u0647\u0648\u064a\u0629 / \u0625\u0642\u0627\u0645\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629 / \u0644\u0648\u062d\u0629) \u2014 \u062a\u0639\u0628\u0626\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0629",
            type=["jpg", "jpeg", "png", "webp"],
            key=f"_khai_pimg_{gid}",
        )
        if up_img is not None:
            ibytes = up_img.getvalue()
            if ibytes:
                ihash = hashlib.sha256(ibytes).hexdigest()[:16]
                if ihash != st.session_state.get(f"_khai_pih_{gid}"):
                    with st.spinner("\U0001f50d \u062c\u0627\u0631\u064a \u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0648\u062b\u064a\u0642\u0629 \u0648\u062a\u0639\u0628\u0626\u0629 \u0627\u0644\u062e\u0627\u0646\u0627\u062a..."):
                        p_dict = extract_party_ocr_groq(api_key, ibytes)
                    st.session_state[f"_khai_pih_{gid}"] = ihash
                    summary_vals = [v for k, v in p_dict.items() if v and k in ("party_name", "party_id", "plate_no", "vehicle_desc", "nationality")]
                    st.session_state[f"_khai_pok_{gid}"] = " \u00b7 ".join(summary_vals[:4])
                    _, rerun_needed = _enqueue_party_data(gid, p_dict, current_wid=current_wid, current_slot=current_slot)
                    if rerun_needed:
                        st.rerun()

        ok_msg = str(st.session_state.get(f"_khai_pok_{gid}") or "").strip()
        if ok_msg:
            st.caption(f"\u2705 \u062a\u0645 \u0627\u0644\u0633\u062d\u0628: {ok_msg} (\u064a\u0645\u0643\u0646\u0643 \u062a\u0635\u0648\u064a\u0631 \u0648\u062b\u064a\u0642\u0629 \u062b\u0627\u0646\u064a\u0629 \u0644\u062f\u0645\u062c \u0627\u0644\u0645\u0631\u0643\u0628\u0629 \u0645\u0639 \u0627\u0644\u0647\u0648\u064a\u0629)")

        audio_fn = getattr(st, "audio_input", None)
        if callable(audio_fn):
            p_aud = audio_fn(
                "\U0001f399\ufe0f \u0623\u0648 \u0627\u0646\u0637\u0642 \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0637\u0631\u0641 (\u0627\u0644\u0627\u0633\u0645\u060c \u0627\u0644\u0647\u0648\u064a\u0629\u060c \u0627\u0644\u062c\u0648\u0627\u0644\u060c \u0627\u0644\u0645\u0631\u0643\u0628\u0629\u060c \u0627\u0644\u0644\u0648\u062d\u0629)",
                key=f"_khai_paud_{gid}",
            )
            if p_aud is not None:
                abytes = p_aud.getvalue()
                if abytes:
                    ah = hashlib.sha256(abytes).hexdigest()[:16]
                    if ah != st.session_state.get(f"_khai_pah_{gid}"):
                        with st.spinner("\U0001f399\ufe0f \u062c\u0627\u0631\u064a \u062a\u0648\u0632\u064a\u0639 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0639\u0644\u0649 \u0627\u0644\u062e\u0627\u0646\u0627\u062a..."):
                            tr = transcribe_audio_groq(api_key, abytes, "party.wav")
                            parsed = parse_party_text_groq(api_key, tr) if tr else {"parties": []}
                        st.session_state[f"_khai_pah_{gid}"] = ah
                        plist = parsed.get("parties") or []
                        if plist:
                            st.session_state[f"_khai_pok_{gid}"] = tr[:70]
                            _, rn = _enqueue_party_data(
                                gid, plist[0], shared_data=parsed, extra_parties=plist[1:],
                                current_wid=current_wid, current_slot=current_slot,
                            )
                            if rn:
                                st.rerun()

        msg_txt = st.text_input(
            "\U0001f4cb \u0623\u0648 \u0627\u0644\u0635\u0642 \u0646\u0635 \u0628\u0644\u0627\u063a / \u0631\u0633\u0627\u0644\u0629 \u0648\u0627\u062a\u0633\u0627\u0628 \u0647\u0646\u0627",
            key=f"_khai_pmsg_{gid}",
        )
        if msg_txt.strip() and st.button("\u26a1 \u062a\u0641\u0631\u064a\u063a \u0627\u0644\u0628\u0644\u0627\u063a \u0641\u064a \u0627\u0644\u062e\u0627\u0646\u0627\u062a", use_container_width=True, key=f"_khai_pbtn_{gid}"):
            with st.spinner("\u26a1 \u062c\u0627\u0631\u064a \u062a\u0641\u0631\u064a\u063a \u0627\u0644\u0628\u0644\u0627\u063a..."):
                parsed = parse_party_text_groq(api_key, msg_txt)
            plist = parsed.get("parties") or []
            if plist or parsed.get("incident_no") or parsed.get("road_name"):
                p0 = plist[0] if plist else {}
                _, rn = _enqueue_party_data(
                    gid, p0, shared_data=parsed, extra_parties=plist[1:],
                    current_wid=current_wid, current_slot=current_slot,
                )
                if rn:
                    st.rerun()


def _make_ti_wrapper(orig_fn):
    def _wrapped_ti(dg_self, *args, **kwargs):
        global _IN_TI_WRAP
        if _IN_TI_WRAP:
            return orig_fn(dg_self, *args, **kwargs)

        label = str(args[0]) if len(args) >= 1 else str(kwargs.get("label") or "")
        user_key = kwargs.get("key") if "key" in kwargs else (args[4] if len(args) >= 5 else None)
        disabled = bool(kwargs.get("disabled", False))
        pw_type = str(kwargs.get("type") if "type" in kwargs else (args[5] if len(args) >= 6 else "default")).lower()

        if disabled or pw_type == "password" or str(user_key or "").startswith("_khai_") or _is_inside_form(dg_self):
            return orig_fn(dg_self, *args, **kwargs)

        _IN_TI_WRAP = True
        try:
            seq = int(st.session_state.get("_khai_ti_seq", 0)) + 1
            st.session_state["_khai_ti_seq"] = seq
            if user_key is not None:
                wid = f"k:{user_key}"
            else:
                wid = f"u:{seq}:" + hashlib.md5(label.encode("utf-8")).hexdigest()[:10]

            slot = _classify_ti_slot(label, str(user_key or ""))
            is_anchor = False
            gid = ""
            btn_lbl = ""

            if slot in ("incident_no", "road_name"):
                shared_map = st.session_state.setdefault("_khai_live_shared", {})
                shared_map.setdefault(slot, wid)
            elif slot:
                live_groups = st.session_state.setdefault("_khai_live_groups", {})
                etag, elbl = _detect_explicit_party_tag(label, str(user_key or ""))
                if etag:
                    gid = etag
                    if gid not in live_groups:
                        live_groups[gid] = {"label": elbl, "slots": {}, "anchored": False}
                    st.session_state["_khai_cur_gid"] = gid
                else:
                    cur_gid = str(st.session_state.get("_khai_cur_gid") or "")
                    need_new = False
                    if not cur_gid or cur_gid not in live_groups:
                        need_new = True
                    elif slot in _CORE_SPLIT_SLOTS:
                        existing = live_groups[cur_gid]["slots"]
                        if slot in existing:
                            need_new = True
                        elif slot in ("plate_no", "vehicle_and_plate") and ("plate_no" in existing or "vehicle_and_plate" in existing):
                            need_new = True
                    if need_new and slot in _ANCHOR_ELIGIBLE_SLOTS:
                        aidx = int(st.session_state.get("_khai_auto_gidx", 0)) + 1
                        st.session_state["_khai_auto_gidx"] = aidx
                        gid = f"auto_{aidx}"
                        live_groups[gid] = {"label": _default_group_btn_label(aidx), "slots": {}, "anchored": False}
                        st.session_state["_khai_cur_gid"] = gid
                    else:
                        gid = cur_gid

                if gid and gid in live_groups:
                    gobj = live_groups[gid]
                    gobj["slots"].setdefault(slot, wid)
                    if not gobj.get("anchored") and slot in _ANCHOR_ELIGIBLE_SLOTS:
                        gobj["anchored"] = True
                        is_anchor = True
                        btn_lbl = gobj["label"]

            if is_anchor and gid:
                try:
                    _render_party_scanner_popover(dg_self, gid, btn_lbl, wid, slot)
                except Exception as pop_exc:
                    try:
                        st.caption(f"\u26a0\ufe0f {pop_exc}")
                    except Exception:
                        pass

            q = st.session_state.get("_khai_queued_fills")
            if isinstance(q, dict) and wid in q:
                inj_val = str(q.pop(wid) or "")
                mc = kwargs.get("max_chars") if "max_chars" in kwargs else (args[2] if len(args) >= 3 else None)
                if isinstance(mc, int) and mc > 0:
                    inj_val = inj_val[:mc]
                if user_key is not None:
                    try:
                        st.session_state[user_key] = inj_val
                    except Exception:
                        pass
                    if len(args) >= 2:
                        args = (args[0], inj_val, *args[2:])
                    elif "value" in kwargs:
                        kwargs = dict(kwargs)
                        kwargs["value"] = inj_val
                else:
                    st.session_state[f"_khai_tiv_{wid}"] = inj_val

            if user_key is None and f"_khai_tiv_{wid}" in st.session_state:
                ov_v = st.session_state[f"_khai_tiv_{wid}"]
                if len(args) >= 2:
                    args = (args[0], ov_v, *args[2:])
                else:
                    kwargs = dict(kwargs)
                    kwargs["value"] = ov_v

            rendered_set = st.session_state.setdefault("_khai_rendered_wids", set())
            rendered_set.add(wid)
            return orig_fn(dg_self, *args, **kwargs)
        finally:
            _IN_TI_WRAP = False

    _wrapped_ti._khai_wrapped = True
    return _wrapped_ti


def _make_ni_wrapper(orig_fn):
    def _wrapped_ni(dg_self, *args, **kwargs):
        global _IN_NI_WRAP
        if _IN_NI_WRAP:
            return orig_fn(dg_self, *args, **kwargs)
        label = str(args[0]) if len(args) >= 1 else str(kwargs.get("label") or "")
        user_key = kwargs.get("key")
        disabled = bool(kwargs.get("disabled", False))
        lbl_low = label.lower()
        is_age = any(w in lbl_low for w in ("\u0627\u0644\u0639\u0645\u0631", "\u0639\u0645\u0631 \u0627\u0644\u0645\u0635\u0627\u0628", "\u0627\u0644\u0633\u0646")) or "age" in str(user_key or "").lower()
        if disabled or not is_age or _is_inside_form(dg_self):
            return orig_fn(dg_self, *args, **kwargs)

        _IN_NI_WRAP = True
        try:
            nseq = int(st.session_state.get("_khai_ni_seq", 0)) + 1
            st.session_state["_khai_ni_seq"] = nseq
            wid = f"nk:{user_key}" if user_key is not None else f"nu:{nseq}"

            live_groups = st.session_state.get("_khai_live_groups") or {}
            cur_gid = str(st.session_state.get("_khai_cur_gid") or "")
            if cur_gid and cur_gid in live_groups:
                live_groups[cur_gid]["slots"].setdefault("age", wid)

            q = st.session_state.get("_khai_queued_fills")
            if isinstance(q, dict) and wid in q:
                raw_age = re.sub(r"\D", "", str(q.pop(wid) or ""))
                if raw_age.isdigit():
                    aval = int(raw_age)
                    min_v = kwargs.get("min_value") if "min_value" in kwargs else (args[1] if len(args) >= 2 else None)
                    max_v = kwargs.get("max_value") if "max_value" in kwargs else (args[2] if len(args) >= 3 else None)
                    if isinstance(min_v, (int, float)) and aval < min_v:
                        aval = int(min_v)
                    if isinstance(max_v, (int, float)) and aval > max_v:
                        aval = int(max_v)
                    if isinstance(min_v, float) or isinstance(max_v, float):
                        aval = float(aval)
                    if user_key is not None:
                        try:
                            st.session_state[user_key] = aval
                        except Exception:
                            pass
                    else:
                        st.session_state[f"_khai_niv_{wid}"] = aval

            if user_key is None and f"_khai_niv_{wid}" in st.session_state:
                ov_n = st.session_state[f"_khai_niv_{wid}"]
                if len(args) >= 4:
                    args = (*args[:3], ov_n, *args[4:])
                else:
                    kwargs = dict(kwargs)
                    kwargs["value"] = ov_n

            st.session_state.setdefault("_khai_rendered_wids", set()).add(wid)
            return orig_fn(dg_self, *args, **kwargs)
        finally:
            _IN_NI_WRAP = False

    _wrapped_ni._khai_wrapped = True
    return _wrapped_ni


def _should_skip_ta(label: str, key_str: str, disabled: bool) -> bool:
    if disabled or key_str.startswith("_khai_"):
        return True
    comb = f"{label} {key_str}".lower()
    return any(tok in comb for tok in _SKIP_TOKENS)


def _make_ta_wrapper(orig_fn):
    def _wrapped_ta(dg_self, *args, **kwargs):
        global _IN_TA_WRAP
        if _IN_TA_WRAP:
            return orig_fn(dg_self, *args, **kwargs)

        label = str(args[0]) if len(args) >= 1 else str(kwargs.get("label") or "")
        user_key = kwargs.get("key") if "key" in kwargs else (args[4] if len(args) >= 5 else None)
        disabled = bool(kwargs.get("disabled", False))

        if _should_skip_ta(label, str(user_key or ""), disabled) or _is_inside_form(dg_self):
            return orig_fn(dg_self, *args, **kwargs)

        _IN_TA_WRAP = True
        try:
            if user_key is not None:
                fid = "k_" + hashlib.md5(str(user_key).encode("utf-8")).hexdigest()[:12]
            else:
                seq = int(st.session_state.get("_khai_ta_seq", 0)) + 1
                st.session_state["_khai_ta_seq"] = seq
                fid = f"u_{seq}_" + hashlib.md5(label.encode("utf-8")).hexdigest()[:10]

            new_inject: str | None = None
            append_on = False

            try:
                pop_fn = getattr(dg_self, "popover", None)
                ctx = pop_fn(_POP_LABEL) if callable(pop_fn) else dg_self.expander(_POP_LABEL, expanded=False)
                with ctx:
                    api_key = _get_groq_key()
                    if not api_key:
                        mk = st.text_input("GROQ_API_KEY (gsk_...)", type="password", key=f"_khai_mk_{fid}")
                        if mk.strip().startswith("gsk_"):
                            st.session_state["_khai_manual_key"] = mk.strip()
                            api_key = mk.strip()
                    if api_key:
                        if label.strip():
                            st.caption(f"\u0627\u0644\u062d\u0642\u0644: {label.strip()}")
                        append_on = st.checkbox(_APPEND_LBL, value=False, key=f"_khai_ap_{fid}")
                        audio_fn = getattr(st, "audio_input", None)
                        rec = audio_fn(_MIC_HELP, key=f"_khai_au_{fid}") if callable(audio_fn) else None
                        if rec is not None:
                            aud_bytes = rec.getvalue()
                            if aud_bytes:
                                ahash = hashlib.sha256(aud_bytes).hexdigest()[:16]
                                if ahash != st.session_state.get(f"_khai_h_{fid}"):
                                    with st.spinner(_SPIN_MSG):
                                        raw_t = transcribe_audio_groq(api_key, aud_bytes, "mic.wav")
                                        frm_t = draft_for_field_groq(api_key, raw_t, label) if raw_t else ""
                                    st.session_state[f"_khai_h_{fid}"] = ahash
                                    st.session_state[f"_khai_raw_{fid}"] = raw_t
                                    st.session_state[f"_khai_frm_{fid}"] = frm_t or raw_t
                                    new_inject = frm_t or raw_t

                        saved_raw = str(st.session_state.get(f"_khai_raw_{fid}") or "").strip()
                        saved_frm = str(st.session_state.get(f"_khai_frm_{fid}") or "").strip()
                        if saved_raw:
                            st.caption(f"\u0627\u0644\u0645\u0633\u0645\u0648\u0639: {saved_raw}")
                            b1, b2 = st.columns(2)
                            if b1.button(_BTN_RAW, use_container_width=True, key=f"_khai_br_{fid}"):
                                new_inject = saved_raw
                            if saved_frm and b2.button(_BTN_FRM, use_container_width=True, key=f"_khai_bf_{fid}"):
                                new_inject = saved_frm
            except Exception as ui_exc:
                try:
                    st.caption(f"\u26a0\ufe0f {ui_exc}")
                except Exception:
                    pass

            if new_inject is not None and new_inject.strip():
                mc = kwargs.get("max_chars") if "max_chars" in kwargs else (args[3] if len(args) >= 4 else None)
                if user_key is not None:
                    prev = str(st.session_state.get(user_key) or "")
                    final_v = (prev.rstrip() + "\n" + new_inject.strip()).strip() if (append_on and prev.strip()) else new_inject.strip()
                    if isinstance(mc, int) and mc > 0:
                        final_v = final_v[:mc]
                    try:
                        st.session_state[user_key] = final_v
                    except Exception:
                        pass
                else:
                    prev_default = args[1] if len(args) >= 2 else kwargs.get("value", "")
                    prev = str(st.session_state.get(f"_khai_uv_{fid}") or prev_default or "")
                    final_v = (prev.rstrip() + "\n" + new_inject.strip()).strip() if (append_on and prev.strip()) else new_inject.strip()
                    if isinstance(mc, int) and mc > 0:
                        final_v = final_v[:mc]
                    st.session_state[f"_khai_uv_{fid}"] = final_v

            if user_key is None and f"_khai_uv_{fid}" in st.session_state:
                ov_val = st.session_state[f"_khai_uv_{fid}"]
                if len(args) >= 2:
                    args = (args[0], ov_val, *args[2:])
                else:
                    kwargs = dict(kwargs)
                    kwargs["value"] = ov_val

            return orig_fn(dg_self, *args, **kwargs)
        finally:
            _IN_TA_WRAP = False

    _wrapped_ta._khai_wrapped = True
    return _wrapped_ta


def _active_form_scope() -> str:
    parts = []
    try:
        for k in sorted(st.session_state.keys()):
            ks = str(k)
            if ks.startswith("_khai_"):
                continue
            kl = ks.lower()
            if any(w in kl for w in ("form", "model", "template", "tab", "page", "nav", "cat")):
                v = st.session_state.get(k)
                if isinstance(v, (str, int)):
                    parts.append(f"{ks}={v}")
    except Exception:
        pass
    return "|".join(parts)[:240]


def install_inline_hooks() -> None:
    try:
        import khafar_ai_takmeel as _khai_tak_mod
        _khai_tak_mod.on_app_rerun()
    except Exception:
        pass
    try:
        import khafar_ai_sair as _khai_sair_mod
        _khai_sair_mod.on_app_rerun()
    except Exception:
        pass
    try:
        cur_scope = _active_form_scope()
        prev_scope = st.session_state.get("_khai_last_scope")
        if prev_scope is not None and cur_scope != prev_scope:
            for sk in list(st.session_state.keys()):
                if str(sk).startswith(("_khai_tiv_", "_khai_niv_", "_khai_uv_", "_khai_pok_")):
                    st.session_state.pop(sk, None)
            st.session_state.pop("_khai_live_groups", None)
            st.session_state.pop("_khai_live_shared", None)
        st.session_state["_khai_last_scope"] = cur_scope

        prev_g = st.session_state.get("_khai_live_groups")
        if isinstance(prev_g, dict) and prev_g:
            st.session_state["_khai_snap_groups"] = prev_g
        prev_s = st.session_state.get("_khai_live_shared")
        if isinstance(prev_s, dict) and prev_s:
            st.session_state["_khai_snap_shared"] = prev_s

        st.session_state["_khai_live_groups"] = {}
        st.session_state["_khai_live_shared"] = {}
        st.session_state["_khai_rendered_wids"] = set()
        st.session_state["_khai_cur_gid"] = ""
        st.session_state["_khai_auto_gidx"] = 0
        st.session_state["_khai_ta_seq"] = 0
        st.session_state["_khai_ti_seq"] = 0
        st.session_state["_khai_ni_seq"] = 0
    except Exception:
        pass

    orig_ta = getattr(_DG, "_khai_orig_ta", None)
    if orig_ta is None:
        orig_ta = _DG.text_area
        _DG._khai_orig_ta = orig_ta
    if not getattr(_DG.text_area, "_khai_wrapped", False):
        _DG.text_area = _make_ta_wrapper(orig_ta)
        if hasattr(st, "_main"):
            st.text_area = st._main.text_area

    orig_ti = getattr(_DG, "_khai_orig_ti", None)
    if orig_ti is None:
        orig_ti = _DG.text_input
        _DG._khai_orig_ti = orig_ti
    if not getattr(_DG.text_input, "_khai_wrapped", False):
        _DG.text_input = _make_ti_wrapper(orig_ti)
        if hasattr(st, "_main"):
            st.text_input = st._main.text_input

    orig_ni = getattr(_DG, "_khai_orig_ni", None)
    if orig_ni is None:
        orig_ni = _DG.number_input
        _DG._khai_orig_ni = orig_ni
    if not getattr(_DG.number_input, "_khai_wrapped", False):
        _DG.number_input = _make_ni_wrapper(orig_ni)
        if hasattr(st, "_main"):
            st.number_input = st._main.number_input


def apply_pending_patches() -> None:
    install_inline_hooks()


def render_ai_assistant() -> None:
    return None
