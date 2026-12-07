from __future__ import annotations

import hashlib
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

_NON_CHAT_TOKENS = (
    "whisper", "tts", "orpheus", "playai", "guard", "safeguard",
    "embed", "rerank", "moderation",
)

_SKIP_TOKENS = (
    "json", "secret", "groq", "token", "sql", "css", "html", "pin", "password",
)

_POP_LABEL = "\U0001f399\ufe0f \u0625\u0645\u0644\u0627\u0621 \u0648\u0635\u064a\u0627\u063a\u0629 \u0628\u0627\u0644\u0635\u0648\u062a"
_MIC_HELP = "\u062a\u062d\u062f\u062b \u0628\u0627\u0644\u0648\u0627\u0642\u0639\u0629 \u062b\u0645 \u0623\u0648\u0642\u0641 \u0627\u0644\u062a\u0633\u062c\u064a\u0644 \u2014 \u0633\u062a\u064f\u0635\u0627\u063a \u0648\u062a\u0646\u0632\u0644 \u0641\u064a \u0627\u0644\u062e\u0627\u0646\u0629 \u062a\u0644\u0642\u0627\u0626\u064a\u0627\u064b"
_APPEND_LBL = "\u0625\u0636\u0627\u0641\u0629 \u0641\u0648\u0642 \u0627\u0644\u0646\u0635 \u0627\u0644\u062d\u0627\u0644\u064a (\u0628\u062f\u0644 \u0627\u0644\u0627\u0633\u062a\u0628\u062f\u0627\u0644)"
_SPIN_MSG = "\U0001f399\ufe0f \u062c\u0627\u0631\u064a \u0627\u0644\u062a\u0641\u0631\u064a\u063a \u0648\u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0645\u0631\u0648\u0631\u064a\u0629..."
_BTN_RAW = "\U0001f4dd \u0627\u0644\u0646\u0635 \u0627\u0644\u062d\u0631\u0641\u064a \u0641\u0642\u0637"
_BTN_FRM = "\u2728 \u0627\u0644\u0635\u064a\u0627\u063a\u0629 \u0627\u0644\u0631\u0633\u0645\u064a\u0629"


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
        raise RuntimeError(f"Groq HTTP {exc.code}: {err_txt[:220]}") from exc


def _rank_chat_models(api_key: str) -> list[str]:
    avail = _get_available_models(api_key)
    chat_avail = [m for m in avail if not any(tok in m.lower() for tok in _NON_CHAT_TOKENS)]
    prefs = [
        "gpt-oss-120b", "llama-4-maverick", "llama-4-scout", "kimi-k2",
        "qwen3-32b", "qwen", "llama-3.3-70b", "gpt-oss-20b", "llama-3.1-8b", "llama",
    ]
    ordered: list[str] = []
    last_ok = str(st.session_state.get("_khai_ok_chat_model") or "").strip()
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


def _groq_chat_complete(api_key: str, messages: list[dict], temperature: float = 0.15, max_tokens: int = 1400) -> str:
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
                st.session_state["_khai_ok_chat_model"] = model_id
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
        "\u0631\u0642\u0645 \u0627\u0644\u0644\u0648\u062d\u0629\u060c \u062a\u0646\u0627\u0632\u0644\u060c \u0635\u0644\u062d\u060c \u0635\u062f\u0645 \u0648\u0647\u0631\u0648\u0628"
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


def _infer_field_style(field_label: str) -> str:
    lbl = str(field_label or "")
    if any(w in lbl for w in ("\u0645\u0642\u062a\u0646\u064a\u0627\u062a", "\u062c\u0631\u062f", "\u0645\u0636\u0628\u0648\u0637\u0627\u062a", "\u0645\u062d\u062a\u0648\u064a\u0627\u062a")):
        return (
            "Format the spoken items into a clean, numbered Arabic vehicle property inventory list "
            "(\u0642\u0627\u0626\u0645\u0629 \u062c\u0631\u062f \u0645\u0642\u062a\u0646\u064a\u0627\u062a \u0645\u0631\u0643\u0628\u0629) with exact condition/quantity mentioned."
        )
    if any(w in lbl for w in ("\u0635\u0644\u062d", "\u062a\u0646\u0627\u0632\u0644", "\u0627\u062a\u0641\u0627\u0642", "\u0634\u0631\u0648\u0637")):
        return (
            "Format into crisp formal Saudi Traffic reconciliation/waiver wording "
            "(\u0635\u064a\u063a\u0629 \u0635\u0644\u062d \u0648\u062a\u0646\u0627\u0632\u0644 \u0645\u0631\u0648\u0631\u064a) preserving exact terms mentioned."
        )
    if "\u0647\u0631\u0648\u0628" in lbl:
        return (
            "Format into formal Saudi Traffic hit-and-run report description "
            "(\u0648\u0635\u0641 \u0648\u0627\u0642\u0639\u0629 \u0635\u062f\u0645 \u0648\u0647\u0631\u0648\u0628)."
        )
    if any(w in lbl for w in ("\u0645\u062d\u0636\u0631", "\u0645\u0639\u0627\u064a\u0646\u0629", "\u0625\u062b\u0628\u0627\u062a \u062d\u0627\u0644\u0629", "\u0645\u0634\u0627\u0647\u062f\u0629")):
        return (
            "Format into formal Saudi Traffic field officer observation report wording "
            "(\u0645\u062d\u0636\u0631 \u0625\u062b\u0628\u0627\u062a \u062d\u0627\u0644\u0629 \u0645\u064a\u062f\u0627\u0646\u064a)."
        )
    if any(w in lbl for w in ("\u0625\u0635\u0627\u0628", "\u0645\u0635\u0627\u0628", "\u0637\u0628\u064a", "\u0633\u0645\u0648\u0645")):
        return (
            "Format into formal Saudi Traffic medical/injury case summary suitable for official referral."
        )
    return (
        "Format into crisp, formal Saudi Traffic Police statement/field wording suitable for the field "
        f'titled "{lbl}". Preserve first-person or third-person perspective accurately.'
    )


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


def install_inline_hooks() -> None:
    try:
        st.session_state["_khai_ta_seq"] = 0
    except Exception:
        pass
    orig = getattr(_DG, "_khai_orig_ta", None)
    if orig is None:
        orig = _DG.text_area
        _DG._khai_orig_ta = orig
    if not getattr(_DG.text_area, "_khai_wrapped", False):
        _DG.text_area = _make_ta_wrapper(orig)
        if hasattr(st, "_main"):
            st.text_area = st._main.text_area


def apply_pending_patches() -> None:
    install_inline_hooks()


def render_ai_assistant() -> None:
    return None
