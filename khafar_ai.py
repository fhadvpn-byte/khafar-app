from __future__ import annotations

import ast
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

_APP_DIR = Path(__file__).resolve().parent
_GROQ_BASE = "https://api.groq.com/openai/v1"
_UA = "groq-python/0.18.0"

_EXP_TITLE = (
    "\U0001f916 \u0627\u0644\u0645\u0633\u0627\u0639\u062f \u0627\u0644\u0645\u064a\u062f\u0627\u0646\u064a "
    "\u0627\u0644\u0630\u0643\u064a (Groq AI) \u2014 \u0635\u0648\u062a \u00b7 \u0643\u0627\u0645\u064a\u0631\u0627 "
    "\u00b7 \u0635\u064a\u0627\u063a\u0629 \u0645\u0631\u0648\u0631\u064a\u0629"
)

_DRAFT_MODES = {
    "statement": "\u0625\u0641\u0627\u062f\u0629 \u0648\u0623\u0642\u0648\u0627\u0644 \u0637\u0631\u0641 \u0641\u064a \u062d\u0627\u062f\u062b \u0645\u0631\u0648\u0631\u064a",
    "mahdar": "\u0645\u062d\u0636\u0631 \u0625\u062b\u0628\u0627\u062a \u062d\u0627\u0644\u0629 \u0645\u064a\u062f\u0627\u0646\u064a \u0631\u0633\u0645\u064a",
    "hit_run": "\u0648\u0635\u0641 \u0628\u0644\u0627\u063a \u0635\u062f\u0645 \u0648\u0647\u0631\u0648\u0628",
    "inventory": "\u0642\u0627\u0626\u0645\u0629 \u062c\u0631\u062f \u0645\u0642\u062a\u0646\u064a\u0627\u062a \u0645\u0631\u0643\u0628\u0629",
    "verbatim": "\u062a\u0641\u0631\u064a\u063a \u0646\u0635\u064a \u0645\u0635\u062d\u062d \u0641\u0642\u0637 (\u0628\u062f\u0648\u0646 \u0625\u0639\u0627\u062f\u0629 \u0635\u064a\u0627\u063a\u0629)",
}

_OCR_FIELDS = [
    ("party_name", "\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0643\u0627\u0645\u0644"),
    ("party_id", "\u0631\u0642\u0645 \u0627\u0644\u0647\u0648\u064a\u0629 / \u0627\u0644\u0625\u0642\u0627\u0645\u0629"),
    ("nationality", "\u0627\u0644\u062c\u0646\u0633\u064a\u0629"),
    ("plate_no", "\u0631\u0642\u0645 \u0627\u0644\u0644\u0648\u062d\u0629"),
    ("vehicle_desc", "\u0646\u0648\u0639 \u0648\u0644\u0648\u0646 \u0627\u0644\u0645\u0631\u0643\u0628\u0629"),
    ("phone", "\u0631\u0642\u0645 \u0627\u0644\u062c\u0648\u0627\u0644"),
    ("incident_no", "\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u062f\u062b / \u0627\u0644\u0645\u0631\u062c\u0639"),
    ("road_name", "\u0627\u0644\u0645\u0648\u0642\u0639 / \u0627\u0633\u0645 \u0627\u0644\u0637\u0631\u064a\u0642"),
]

_NON_CHAT_TOKENS = (
    "whisper", "tts", "orpheus", "playai", "guard", "safeguard",
    "embed", "rerank", "moderation",
)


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
    return s.strip()


def _groq_json_post(api_key: str, endpoint: str, payload: dict, timeout: int = 38) -> dict:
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
        raise RuntimeError(f"Groq HTTP {exc.code}: {err_txt[:240]}") from exc


def _rank_chat_models(api_key: str) -> list[str]:
    avail = _get_available_models(api_key)
    chat_avail = [m for m in avail if not any(tok in m.lower() for tok in _NON_CHAT_TOKENS)]
    preferred_patterns = [
        "gpt-oss-120b",
        "llama-4-maverick",
        "llama-4-scout",
        "kimi-k2",
        "qwen3-32b",
        "qwen",
        "llama-3.3-70b",
        "deepseek-r1",
        "gpt-oss-20b",
        "llama-3.1-8b",
        "gemma",
        "compound",
        "llama",
    ]
    ordered: list[str] = []
    try:
        last_ok = str(st.session_state.get("_khai_ok_chat_model") or "").strip()
    except Exception:
        last_ok = ""
    if last_ok and (not chat_avail or last_ok in chat_avail):
        ordered.append(last_ok)

    if chat_avail:
        for pat in preferred_patterns:
            for m in chat_avail:
                if pat in m.lower() and m not in ordered:
                    ordered.append(m)
        for m in chat_avail:
            if m not in ordered:
                ordered.append(m)

    static_fallbacks = [
        "openai/gpt-oss-120b",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "meta-llama/llama-4-maverick-17b-128e-instruct",
        "moonshotai/kimi-k2-instruct",
        "qwen/qwen3-32b",
        "openai/gpt-oss-20b",
        "llama-3.1-8b-instant",
        "gemma2-9b-it",
        "compound-beta",
    ]
    for fb in static_fallbacks:
        if fb not in ordered:
            ordered.append(fb)
    return ordered


def _groq_chat_complete(api_key: str, messages: list[dict], temperature: float = 0.15, max_tokens: int = 1800) -> str:
    candidates = _rank_chat_models(api_key)
    errors: list[str] = []
    for model_id in candidates[:12]:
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
                timeout=40,
            )
            msg = (res.get("choices") or [{}])[0].get("message") or {}
            out = _clean_llm_output(str(msg.get("content") or ""))
            if out:
                try:
                    st.session_state["_khai_ok_chat_model"] = model_id
                except Exception:
                    pass
                return out
            errors.append(f"{model_id}: empty")
        except Exception as exc:
            errors.append(f"{model_id} -> {exc}")
            continue
    avail_str = ", ".join(_get_available_models(api_key)[:10]) or "none"
    raise RuntimeError(f"Models unavailable ({avail_str}). Last: {errors[-1] if errors else 'unknown'}")


def transcribe_audio_groq(api_key: str, audio_bytes: bytes, filename: str = "voice.wav") -> str:
    audio_hash = hashlib.sha256(audio_bytes).hexdigest()[:16]
    cache_map = st.session_state.setdefault("_khai_audio_cache", {})
    if isinstance(cache_map, dict) and cache_map.get(audio_hash):
        return str(cache_map[audio_hash])

    ext = (Path(filename).suffix or ".wav").lower()
    if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac", ".mp4"):
        ext = ".wav"
    fname = f"speech{ext}"
    prompt_hint = (
        "\u062d\u0627\u062f\u062b \u0645\u0631\u0648\u0631\u064a\u060c \u0642\u0633\u0645 \u0645\u0631\u0648\u0631 "
        "\u0627\u0644\u0639\u0627\u0631\u0636\u0629\u060c \u0647\u0648\u064a\u0629 \u0648\u0637\u0646\u064a\u0629\u060c "
        "\u0625\u0642\u0627\u0645\u0629\u060c \u0631\u0642\u0645 \u0627\u0644\u0644\u0648\u062d\u0629\u060c "
        "\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0623\u0648\u0644\u060c \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a\u060c "
        "\u0635\u062f\u0645 \u0648\u0647\u0631\u0648\u0628\u060c \u062a\u0646\u0627\u0632\u0644\u060c \u0643\u0641\u0627\u0644\u0629"
    )
    avail_whisper = [m for m in _get_available_models(api_key) if "whisper" in m.lower()]
    w_models = []
    for cand in ["whisper-large-v3-turbo", "whisper-large-v3", *avail_whisper]:
        if cand not in w_models:
            w_models.append(cand)

    last_err = ""
    for model_id in w_models:
        boundary = f"----KhafarBoundary{uuid.uuid4().hex}"
        parts: list[bytes] = []
        for k, v in (("model", model_id), ("language", "ar"), ("temperature", "0"), ("response_format", "json"), ("prompt", prompt_hint)):
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fname}\"\r\n"
            f"Content-Type: application/octet-stream\r\n\r\n".encode("utf-8")
            + audio_bytes
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        body = b"".join(parts)
        req = urllib.request.Request(
            f"{_GROQ_BASE}/audio/transcriptions",
            data=body,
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
                cache_map[audio_hash] = txt
            return txt
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Transcription failed")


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


def draft_legal_text_groq(api_key: str, raw_notes: str, mode_key: str) -> str:
    if mode_key == "verbatim":
        sys_prompt = (
            "Correct only Arabic spelling and punctuation of the following spoken traffic statement "
            "without adding, removing, or changing any word or fact. Output ONLY the corrected Arabic text."
        )
    else:
        mode_label = _DRAFT_MODES.get(mode_key, _DRAFT_MODES["statement"])
        sys_prompt = (
            "You are an expert traffic investigation drafter for Saudi Public Security - Traffic Police "
            "(\u0627\u0644\u0623\u0645\u0646 \u0627\u0644\u0639\u0627\u0645 - \u0627\u0644\u0645\u0631\u0648\u0631 \u0627\u0644\u0633\u0639\u0648\u062f\u064a). "
            "Convert the spoken/colloquial Arabic notes into crisp, formal, legally sound Saudi Traffic Arabic "
            f"suitable for: ({mode_label}). "
            "STRICT RULES:\n"
            "1. Output ONLY the final Arabic text ready to be placed inside the official form body (no introductions, no markdown).\n"
            "2. NEVER invent names, ID numbers, plate numbers, times, or facts not present in the input.\n"
            "3. If mode is vehicle inventory, format items clearly separated by dashes or numbered points in Arabic."
        )
    return _groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": raw_notes.strip()},
        ],
        temperature=0.15,
        max_tokens=1800,
    )


def _prepare_image_b64(img_bytes: bytes) -> str:
    try:
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(img_bytes))
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.thumbnail((1400, 1400))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        img_bytes = buf.getvalue()
    except Exception:
        pass
    return "data:image/jpeg;base64," + base64.b64encode(img_bytes).decode("ascii")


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


def extract_document_ocr_groq(api_key: str, img_bytes: bytes) -> dict:
    data_url = _prepare_image_b64(img_bytes)
    prompt = (
        "Read this Saudi official document / vehicle registration (Istimarah) / National ID / Iqama / "
        "Saudi license plate / traffic dispatch screen carefully. "
        "Return ONLY a valid JSON object with these exact keys (use empty string \"\" if a field is not visible):\n"
        "{\n"
        "  \"party_name\": \"Full Arabic name if visible\",\n"
        "  \"party_id\": \"10-digit National ID or Iqama number in Western digits 0-9\",\n"
        "  \"nationality\": \"Nationality in Arabic\",\n"
        "  \"plate_no\": \"Saudi plate letters and digits clearly\",\n"
        "  \"vehicle_desc\": \"Vehicle make, model, color, year in Arabic\",\n"
        "  \"phone\": \"Mobile number in 05xxxxxxxx format if visible\",\n"
        "  \"incident_no\": \"Accident/report number if visible\",\n"
        "  \"road_name\": \"Road or location name in Arabic if visible\"\n"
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
                return parsed
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "Vision OCR failed")


def classify_takmeel_groq(api_key: str, desc: str) -> dict:
    sys_p = (
        "You assist the Traffic Accident Statistics Unit (\u0648\u062d\u062f\u0629 \u0627\u0644\u062d\u0648\u0627\u062f\u062b). "
        "Given a short Arabic accident description, return ONLY a JSON object with:\n"
        "{\n"
        "  \"severity\": one of [\"\u062a\u0644\u0641\u064a\u0627\u062a\", \"\u0625\u0635\u0627\u0628\u0627\u062a\", \"\u0648\u0641\u064a\u0627\u062a\", \"\u0648\u0641\u064a\u0627\u062a \u0648\u0625\u0635\u0627\u0628\u0627\u062a\"],\n"
        "  \"accident_type\": concise Arabic type (e.g. \u062a\u0635\u0627\u062f\u0645, \u062f\u0647\u0633, \u0627\u0646\u0642\u0644\u0627\u0628, \u0635\u062f\u0645 \u0639\u0645\u0648\u062f, \u0635\u062f\u0645 \u062d\u064a\u0648\u0627\u0646),\n"
        "  \"cause_category\": one of [\"\u0627\u0646\u062d\u0631\u0627\u0641 \u0645\u0641\u0627\u062c\u0626\", \"\u062f\u0648\u0631\u0627\u0646 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a\", \"\u062a\u062c\u0627\u0648\u0632 \u063a\u064a\u0631 \u0646\u0638\u0627\u0645\u064a\", \"\u0639\u062f\u0645 \u0627\u0644\u062a\u0642\u064a\u062f \u0628\u0627\u0644\u0625\u0634\u0627\u0631\u0629\", \"\u0627\u0644\u0633\u0631\u0639\u0629 \u0627\u0644\u0632\u0627\u0626\u062f\u0629\", \"\u0627\u0644\u0633\u0627\u0626\u0642 \u062a\u062d\u062a \u062a\u0623\u062b\u064a\u0631 \u0627\u0644\u0645\u062e\u062f\u0631\", \"\u0623\u062e\u0631\u0649\"],\n"
        "  \"table_cause_short\": \"3 to 5 Arabic words concise cause for Takmeel Form 2 table cell\",\n"
        "  \"brief_summary\": \"1-sentence formal traffic summary\"\n"
        "}"
    )
    raw = _groq_chat_complete(
        api_key,
        [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": desc.strip()},
        ],
        temperature=0.1,
        max_tokens=900,
    )
    return _extract_json_obj(raw)


@st.cache_resource(show_spinner=False)
def _discover_safe_text_widgets() -> dict[str, tuple[str, bool]]:
    safe_exact: dict[str, tuple[str, bool]] = {}
    unsafe_keys: set[str] = set()
    non_text = {"selectbox", "radio", "multiselect", "number_input", "checkbox", "toggle", "date_input", "time_input", "slider"}
    for py_f in _APP_DIR.glob("*.py"):
        if py_f.name == "khafar_ai.py":
            continue
        try:
            tree = ast.parse(py_f.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = getattr(node.func, "attr", "")
            if fn not in ("text_input", "text_area") and fn not in non_text:
                continue
            key_val = None
            for kw in node.keywords:
                if kw.arg == "key" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    key_val = kw.value.value
            if not key_val:
                continue
            if fn in non_text:
                unsafe_keys.add(key_val)
            else:
                lbl = ""
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    lbl = node.args[0].value
                safe_exact[key_val] = (lbl, fn == "text_area")
    for uk in unsafe_keys:
        safe_exact.pop(uk, None)
    return safe_exact


def _match_slot_for_label(label: str, key_name: str, is_area: bool) -> str:
    lbl = f"{label} {key_name}".lower()
    if is_area or any(w in lbl for w in ("\u0623\u0642\u0648\u0627\u0644", "\u0625\u0641\u0627\u062f\u0629", "\u062a\u0641\u0627\u0635\u064a\u0644", "\u0645\u0644\u062e\u0635", "\u0645\u0642\u062a\u0646\u064a\u0627\u062a", "\u0645\u0636\u0628\u0648\u0637\u0627\u062a", "\u0648\u0635\u0641")):
        return "statement"
    if any(w in lbl for w in ("\u0647\u0648\u064a\u0629", "\u0625\u0642\u0627\u0645\u0629", "\u0627\u0642\u0627\u0645\u0629", "\u0633\u062c\u0644")):
        return "party_id"
    if "\u0644\u0648\u062d\u0629" in lbl or "plate" in lbl:
        return "plate_no"
    if "\u062c\u0648\u0627\u0644" in lbl or "\u0647\u0627\u062a\u0641" in lbl or "phone" in lbl:
        return "phone"
    if "\u0631\u0642\u0645 \u0627\u0644\u062d\u0627\u062f\u062b" in lbl or "\u0631\u0642\u0645 \u0627\u0644\u0628\u0644\u0627\u063a" in lbl or "\u0645\u0631\u062c\u0639" in lbl:
        return "incident_no"
    if "\u0637\u0631\u064a\u0642" in lbl or "\u0645\u0648\u0642\u0639 \u0627\u0644\u062d\u0627\u062f\u062b" in lbl or "\u0645\u0643\u0627\u0646 \u0627\u0644\u062d\u0627\u062f\u062b" in lbl:
        return "road_name"
    if "\u0646\u0648\u0639 \u0627\u0644\u0645\u0631\u0643\u0628\u0629" in lbl or "\u0637\u0631\u0627\u0632" in lbl:
        return "vehicle_desc"
    if "\u062c\u0646\u0633\u064a\u0629" in lbl:
        return "nationality"
    if "\u0627\u0633\u0645" in lbl and not any(x in lbl for x in ("\u0645\u0633\u062a\u0644\u0645", "\u0645\u0646\u0627\u0648\u0628", "\u0645\u0639\u062f", "\u0637\u0631\u064a\u0642")):
        return "party_name"
    return ""


def apply_pending_patches() -> None:
    patch = st.session_state.pop("_khai_pending_patch", None)
    if not isinstance(patch, dict) or not patch:
        return
    safe_map = _discover_safe_text_widgets()
    filled = 0
    for sk in list(st.session_state.keys()):
        if sk.startswith("_khai_") or sk not in safe_map:
            continue
        if not isinstance(st.session_state.get(sk), str):
            continue
        lbl, is_area = safe_map[sk]
        slot = _match_slot_for_label(lbl, sk, is_area)
        val = str(patch.get(slot) or "").strip()
        if slot and val:
            st.session_state[sk] = val
            filled += 1
    st.session_state["_khai_fill_count"] = filled


def render_ai_assistant() -> None:
    fill_cnt = st.session_state.pop("_khai_fill_count", None)
    if fill_cnt is not None:
        if fill_cnt > 0:
            st.success(f"\u2705 \u062a\u0645 \u062a\u0639\u0628\u0626\u0629 ({fill_cnt}) \u062d\u0642\u0648\u0644 \u0646\u0635\u064a\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b \u0641\u064a \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0645\u0641\u062a\u0648\u062d.")
        else:
            st.info("\u2139\ufe0f \u0627\u0644\u0646\u0635 \u062c\u0627\u0647\u0632 \u062f\u0627\u062e\u0644 \u0627\u0644\u0645\u0633\u0627\u0639\u062f \u0627\u0644\u0630\u0643\u064a \u2014 \u0627\u0636\u063a\u0637 \u0623\u064a\u0642\u0648\u0646\u0629 \u0627\u0644\u0646\u0633\u062e \u0628\u062c\u0627\u0646\u0628 \u0627\u0644\u062d\u0642\u0644 \u0644\u0644\u0635\u0642\u0647 \u0645\u0628\u0627\u0634\u0631\u0629.")

    with st.expander(_EXP_TITLE, expanded=False):
        api_key = _get_groq_key()
        if not api_key:
            st.warning("\U0001f511 \u0623\u062f\u062e\u0644 \u0645\u0641\u062a\u0627\u062d Groq (\u064a\u0628\u062f\u0623 \u0628\u0640 gsk_) \u0644\u0644\u062a\u062c\u0631\u0628\u0629 \u0623\u0648 \u0623\u0636\u0641\u0647 \u0641\u064a Secrets \u0628\u0627\u0633\u0645 GROQ_API_KEY:")
            st.text_input("GROQ_API_KEY", type="password", key="_khai_manual_key")
            api_key = _get_groq_key()
            if not api_key:
                return

        t1, t2, t3 = st.tabs([
            "\U0001f399\ufe0f \u0627\u0644\u0625\u0645\u0644\u0627\u0621 \u0648\u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0646\u0638\u0627\u0645\u064a\u0629",
            "\U0001f4f7 \u0633\u062d\u0628 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0628\u0627\u0644\u0643\u0627\u0645\u064a\u0631\u0627",
            "\U0001f9e0 \u062a\u0635\u0646\u064a\u0641 \u0627\u0644\u062d\u0648\u0627\u062f\u062b \u0644\u0644\u062a\u0643\u0645\u064a\u0644",
        ])

        with t1:
            mode_keys = list(_DRAFT_MODES.keys())
            sel_mode = st.selectbox(
                "\u0646\u0648\u0639 \u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0645\u0637\u0644\u0648\u0628\u0629",
                mode_keys,
                format_func=lambda k: _DRAFT_MODES[k],
                key="_khai_draft_mode",
            )
            aud_bytes, aud_name = b"", "voice.wav"
            audio_fn = getattr(st, "audio_input", None)
            c_mic, c_up = st.columns(2)
            with c_mic:
                if callable(audio_fn):
                    rec_aud = audio_fn("\U0001f3a4 \u062a\u0633\u062c\u064a\u0644 \u0635\u0648\u062a\u064a \u0645\u0628\u0627\u0634\u0631", key="_khai_mic")
                    if rec_aud is not None:
                        aud_bytes = rec_aud.getvalue()
                        aud_name = getattr(rec_aud, "name", "mic.wav") or "mic.wav"
            with c_up:
                up_aud = st.file_uploader(
                    "\U0001f4e4 \u0623\u0648 \u0631\u0641\u0639 \u0645\u0642\u0637\u0639 \u0635\u0648\u062a\u064a (\u0648\u0627\u062a\u0633\u0627\u0628/\u062c\u0648\u0627\u0644)",
                    type=["wav", "mp3", "m4a", "ogg", "webm", "mp4"],
                    key="_khai_aud_up",
                )
                if up_aud is not None and not aud_bytes:
                    aud_bytes = up_aud.getvalue()
                    aud_name = up_aud.name or "upload.ogg"

            manual_notes = st.text_area(
                "\u270d\ufe0f \u0623\u0648 \u0627\u0643\u062a\u0628 \u0631\u0624\u0648\u0633 \u0623\u0642\u0644\u0627\u0645 \u0628\u0627\u0644\u0639\u0627\u0645\u064a\u0629 (\u0627\u062e\u062a\u064a\u0627\u0631\u064a)",
                height=75,
                key="_khai_raw_notes",
            )

            if st.button("\u2728 \u062a\u0641\u0631\u064a\u063a \u0648\u0635\u064a\u0627\u063a\u0629 \u0631\u0633\u0645\u064a\u0629 \u0627\u0644\u0622\u0646", type="primary", use_container_width=True, key="_khai_run_voice"):
                if not aud_bytes and not manual_notes.strip():
                    st.warning("\u0633\u062c\u0651\u0644 \u0635\u0648\u062a\u0627\u064b \u0623\u0648 \u0627\u0643\u062a\u0628 \u0645\u0644\u0627\u062d\u0638\u0629 \u0623\u0648\u0644\u0627\u064b.")
                else:
                    try:
                        with st.spinner("\u062c\u0627\u0631\u064a \u0627\u0644\u0645\u0639\u0627\u0644\u062c\u0629 \u0648\u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0646\u0638\u0627\u0645\u064a\u0629..."):
                            base_txt = ""
                            if aud_bytes:
                                base_txt = transcribe_audio_groq(api_key, aud_bytes, aud_name)
                            if manual_notes.strip():
                                base_txt = (base_txt + "\n" + manual_notes.strip()).strip()
                            st.session_state["_khai_transcript"] = base_txt
                            st.session_state["_khai_draft_out"] = draft_legal_text_groq(api_key, base_txt, sel_mode)
                    except Exception as exc:
                        st.error(f"\u062a\u0639\u0630\u0631\u062a \u0627\u0644\u0645\u0639\u0627\u0644\u062c\u0629: {exc}")

            heard_txt = str(st.session_state.get("_khai_transcript") or "")
            draft_out = str(st.session_state.get("_khai_draft_out") or "")
            if heard_txt and not draft_out:
                st.caption("\u0627\u0644\u0646\u0635 \u0627\u0644\u0645\u0633\u0645\u0648\u0639 (\u0645\u062d\u0641\u0648\u0638):")
                st.code(heard_txt, language=None)
            if draft_out:
                if heard_txt:
                    st.caption("\u0627\u0644\u0646\u0635 \u0627\u0644\u0645\u0633\u0645\u0648\u0639: " + heard_txt)
                st.markdown("**\U0001f4cb \u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0631\u0633\u0645\u064a\u0629 \u0627\u0644\u062c\u0627\u0647\u0632\u0629 (\u0627\u0636\u063a\u0637 \u0623\u064a\u0642\u0648\u0646\u0629 \u0627\u0644\u0646\u0633\u062e \u0623\u0639\u0644\u0649 \u0627\u0644\u064a\u0633\u0627\u0631):**")
                st.code(draft_out, language=None)
                if st.button("\U0001f4e5 \u0625\u062f\u0631\u0627\u062c \u0641\u064a \u062e\u0627\u0646\u0629 \u0627\u0644\u0623\u0642\u0648\u0627\u0644/\u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644 \u0628\u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0645\u0641\u062a\u0648\u062d", use_container_width=True, key="_khai_fill_stmt"):
                    st.session_state["_khai_pending_patch"] = {"statement": draft_out}
                    st.rerun()

        with t2:
            img_file = st.file_uploader(
                "\U0001f4f8 \u0635\u0648\u0651\u0631 \u0623\u0648 \u0627\u0631\u0641\u0639 \u0635\u0648\u0631\u0629 (\u0647\u0648\u064a\u0629 / \u0625\u0642\u0627\u0645\u0629 / \u0627\u0633\u062a\u0645\u0627\u0631\u0629 / \u0644\u0648\u062d\u0629 / \u0634\u0627\u0634\u0629 \u0628\u0644\u0627\u063a)",
                type=["jpg", "jpeg", "png", "webp"],
                key="_khai_ocr_img",
            )
            if img_file is not None and st.button("\U0001f50d \u0627\u0633\u062a\u062e\u0631\u0627\u062c \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0645\u0646 \u0627\u0644\u0635\u0648\u0631\u0629", type="primary", use_container_width=True, key="_khai_run_ocr"):
                try:
                    with st.spinner("\u062c\u0627\u0631\u064a \u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0648\u062b\u064a\u0642\u0629 \u0628\u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0628\u0635\u0631\u064a..."):
                        st.session_state["_khai_ocr_res"] = extract_document_ocr_groq(api_key, img_file.getvalue())
                except Exception as exc:
                    st.error(f"\u062a\u0639\u0630\u0631\u062a \u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0635\u0648\u0631\u0629: {exc}")

            ocr_res = st.session_state.get("_khai_ocr_res")
            if isinstance(ocr_res, dict) and any(str(v).strip() for v in ocr_res.values()):
                cols = st.columns(2)
                idx_c = 0
                for fk, flabel in _OCR_FIELDS:
                    fval = str(ocr_res.get(fk) or "").strip()
                    if fval:
                        with cols[idx_c % 2]:
                            st.caption(flabel)
                            st.code(fval, language=None)
                        idx_c += 1
                if st.button("\U0001f4e5 \u062a\u0639\u0628\u0626\u0629 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b \u0641\u064a \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0645\u0641\u062a\u0648\u062d", use_container_width=True, key="_khai_fill_ocr"):
                    st.session_state["_khai_pending_patch"] = dict(ocr_res)
                    st.rerun()

        with t3:
            tak_desc = st.text_input(
                "\u0627\u0643\u062a\u0628 \u0648\u0635\u0641\u0627\u064b \u0633\u0631\u064a\u0639\u0627\u064b \u0644\u0644\u062d\u0627\u062f\u062b (\u0645\u062b\u0627\u0644: \u062e\u0631\u0648\u062c \u0645\u0646 \u0641\u0631\u0639\u064a \u0628\u062f\u0648\u0646 \u062a\u0623\u0643\u062f \u0648\u0627\u0635\u0637\u062f\u0627\u0645 \u062a\u0644\u0641\u064a\u0627\u062a \u0628\u0637\u0631\u064a\u0642 \u0628\u0637\u062d\u0627\u0646)",
                key="_khai_tak_in",
            )
            if st.button("\U0001f9e0 \u062a\u062d\u0644\u064a\u0644 \u0648\u062a\u0635\u0646\u064a\u0641 \u0644\u0643\u0634\u0641 \u0627\u0644\u062a\u0643\u0645\u064a\u0644", type="primary", use_container_width=True, key="_khai_run_tak"):
                if tak_desc.strip():
                    try:
                        with st.spinner("\u062c\u0627\u0631\u064a \u0627\u0644\u062a\u0635\u0646\u064a\u0641..."):
                            st.session_state["_khai_tak_res"] = classify_takmeel_groq(api_key, tak_desc)
                    except Exception as exc:
                        st.error(f"\u062a\u0639\u0630\u0631 \u0627\u0644\u062a\u0635\u0646\u064a\u0641: {exc}")
            t_res = st.session_state.get("_khai_tak_res")
            if isinstance(t_res, dict) and t_res:
                k1, k2 = st.columns(2)
                with k1:
                    st.caption("\u0627\u0644\u062c\u0633\u0627\u0645\u0629 / \u0646\u0648\u0639 \u0627\u0644\u062d\u0627\u062f\u062b")
                    st.code(f"{t_res.get('severity', '')}  {t_res.get('accident_type', '')}", language=None)
                with k2:
                    st.caption("\u0641\u0626\u0629 \u0627\u0644\u0633\u0628\u0628 (\u0627\u0644\u0648\u0642\u0648\u0639\u0627\u062a) / \u0633\u0628\u0628 \u0627\u0644\u062c\u062f\u0648\u0644 (\u0646\u0645\u0648\u0630\u062c 2)")
                    st.code(f"{t_res.get('cause_category', '')} | {t_res.get('table_cause_short', '')}", language=None)
                if t_res.get("brief_summary"):
                    st.caption("\u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0645\u062e\u062a\u0635\u0631\u0629:")
                    st.code(str(t_res["brief_summary"]), language=None)
