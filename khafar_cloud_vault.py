# -*- coding: utf-8 -*-
from __future__ import annotations

import base64
import gc
import gzip
import hashlib
import json
import logging
import os
import re
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

try:
    import streamlit as st
except Exception:
    st = None  # type: ignore

KSA_TZ = timezone(timedelta(hours=3))
_ARCHIVE_LOG = logging.getLogger("khafar.archive")
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_VAULT_FILE = "khafar_vault_state.json"
_MANIFEST_FILE = "vault_manifest.json"
_CHUNK_DIR = "vault_chunks"
_CHUNK_MAX = 614400  # 600 KiB — Git Contents PUT is unsafe for large payloads
_HISTORY_RECOVERY_FILE = "vault_history_recovery.json.gz"
_VISIT_BACKUP_MIN_SECONDS = 600
_NET_TIMEOUT = 12.0  # keep Streamlit Cloud restore/upload under memory+time budget
_HISTORY_RECOVERY_APPLIED = False
_LAST_MANIFEST: dict[str, Any] | None = None


def _gc_now() -> None:
    try:
        gc.collect()
    except Exception:
        pass


def _unlink_quiet(*paths: str) -> None:
    for p in paths:
        if not p:
            continue
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass

_backup_lock = threading.RLock()
_record_push_lock = threading.Lock()
_wake_event = threading.Event()
_worker_lock = threading.Lock()
_worker_thread: threading.Thread | None = None

_CFG_MEM: dict[str, Any] = {}
_TABLES_READY: set[str] = set()
_MERGED_PATHS: set[str] = set()
_BOOT_RESTORED = False
_LAST_RESTORE_TRY_TS = 0.0
_FETCH_ERR = ""


def restore_failed_by_exception(result: dict | None) -> bool:
    """هل فشل الاسترجاع بسبب استثناء؟ عندها لا يُعتبر الإقلاع مكتملاً."""
    reason = str((result or {}).get("reason") or "")
    return (
        reason.startswith("boot_guard:")
        or reason.startswith("restore_guard:")
        or reason.startswith("wrapper_guard:")
        or reason.startswith("failsafe")
        or reason.startswith("fetch_exc:")
        or reason.startswith("boot_error:")
        or reason.startswith("boot_outer:")
        or reason.startswith("resync_guard:")
    )

_LAST_REMOTE_SHA: str | None = None
_LAST_CORE_DIGEST = ""
_LAST_AUX_DIGEST = ""
_LAST_UPLOAD_TS = 0.0
_MAX_LOCAL_RECS = 0
_LAST_RECORD_PUSH: dict[str, Any] = {"ok": False, "error": "", "total_count": 0}

_PENDING_SYNC = False
_PENDING_IMMEDIATE = False
_MEM_MONTH_DOCS: dict[str, set[str]] = {}
_MEM_DOCS_SEEDED = False
_last_visit_backup_ts = 0.0
_last_backup_status: dict[str, Any] = {"ok": None, "at": "", "msg": ""}


def get_unified_db_path() -> str:
    override = str(os.environ.get("KHAFAR_TEST_DB_PATH") or "").strip()
    if override:
        return override
    if os.name == "nt":
        return os.path.join(_APP_DIR, "khafar_unified.db")
    return "/tmp/khafar_unified.db"


def _legacy_db_candidates() -> list[str]:
    return [
        os.path.join(_APP_DIR, "khafar_system.db"),
        os.path.join(_APP_DIR, "khafar_stats_independent.db"),
        os.path.join(tempfile.gettempdir(), "khafar_system_writable.db"),
        os.path.join(tempfile.gettempdir(), "khafar_stats_independent.db"),
        os.path.join(tempfile.gettempdir(), "khafar_unified.db"),
    ]


def _now_label() -> str:
    return datetime.now(KSA_TZ).strftime("%Y/%m/%d - %H:%M:%S")


def _secret_lookup(secrets_obj: Any, key: str) -> str:
    """Read Streamlit secrets safely — never assume .get() exists."""
    if secrets_obj is None or not key:
        return ""
    try:
        if hasattr(secrets_obj, "get"):
            val = secrets_obj.get(key)
            if val is not None:
                return str(val).strip()
    except Exception:
        pass
    try:
        val = secrets_obj[key]
        if val is not None:
            return str(val).strip()
    except Exception:
        pass
    try:
        val = getattr(secrets_obj, key)
        if val is not None:
            return str(val).strip()
    except Exception:
        pass
    return ""


def get_vault_config() -> dict:
    global _CFG_MEM
    try:
        if _CFG_MEM.get("configured"):
            return dict(_CFG_MEM)
    except Exception:
        pass
    token = ""
    repo = ""
    # Prefer environment variables first (safe inside @st.cache_resource boot paths).
    try:
        token = str(os.environ.get("GITHUB_VAULT_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
        repo = str(os.environ.get("GITHUB_VAULT_REPO") or os.environ.get("GITHUB_REPO") or "").strip()
    except Exception:
        token, repo = "", ""
    # st.secrets only as a secondary source, never required for boot.
    if st is not None and (not token or not repo):
        try:
            s = st.secrets
            if not token:
                token = _secret_lookup(s, "GITHUB_VAULT_TOKEN") or _secret_lookup(s, "GITHUB_TOKEN")
            if not repo:
                repo = _secret_lookup(s, "GITHUB_VAULT_REPO") or _secret_lookup(s, "GITHUB_REPO")
        except Exception:
            pass
    if token and not repo:
        repo = "fhadvpn-byte/khafar-data-vault"
    try:
        repo = repo.replace("https://github.com/", "").replace(".git", "").strip("/")
    except Exception:
        repo = str(repo or "").strip()
    cfg = {"token": token, "repo": repo, "configured": bool(token and repo and "/" in repo)}
    try:
        if cfg["configured"]:
            _CFG_MEM = dict(cfg)
    except Exception:
        pass
    return cfg


def is_vault_configured() -> bool:
    try:
        return bool(get_vault_config().get("configured"))
    except Exception:
        return False


def db_connect(db_path: str | None = None) -> sqlite3.Connection:
    path = str(db_path or get_unified_db_path())
    abs_p = os.path.abspath(path)
    if not os.path.exists(abs_p) or os.path.getsize(abs_p) == 0:
        _TABLES_READY.discard(abs_p)
        _MERGED_PATHS.discard(abs_p)
    parent = os.path.dirname(abs_p) or "."
    try:
        os.makedirs(parent, exist_ok=True)
    except Exception:
        pass
    conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
    try:
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA cache_size=-16000")
    except Exception:
        pass
    return conn


def checkpoint_wal(db_path: str | None = None) -> bool:
    """Flush WAL into the main DB file before export/upload/copy."""
    path = str(db_path or get_unified_db_path())
    if not path or not os.path.exists(path):
        return False
    conn = None
    try:
        conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _takmeel_db_path() -> str:
    return os.path.join(_APP_DIR, "takmeel_records.db")


_TAKMEEL_TABLES = (
    "daily_summary",
    "accidents_daily",
    "violations_daily",
    "injured_cases",
    "monthly_meta",
)


def _ensure_takmeel_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS daily_summary (
            g_date TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS accidents_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            g_date TEXT NOT NULL,
            row_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS violations_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            g_date TEXT NOT NULL,
            row_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS injured_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month_key TEXT NOT NULL,
            incident_no TEXT,
            name TEXT,
            accident_date TEXT,
            place TEXT,
            place_type TEXT,
            registry_no TEXT,
            gender TEXT,
            nationality TEXT,
            age_group TEXT,
            coverage TEXT,
            hospital_status TEXT,
            source_day TEXT,
            active INTEGER DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS monthly_meta (
            month_key TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )


def _dump_takmeel_sidecar() -> dict[str, list]:
    path = _takmeel_db_path()
    out: dict[str, list] = {t: [] for t in _TAKMEEL_TABLES}
    if not os.path.exists(path):
        return out
    conn = None
    try:
        checkpoint_wal(path)
        conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
        _ensure_takmeel_tables(conn)
        conn.row_factory = sqlite3.Row
        for tbl in _TAKMEEL_TABLES:
            try:
                out[tbl] = [dict(r) for r in conn.execute(f"SELECT * FROM {tbl}").fetchall()]
            except Exception:
                out[tbl] = []
    except Exception:
        pass
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return out


def _import_takmeel_sidecar(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False
    path = _takmeel_db_path()
    conn = None
    try:
        parent = os.path.dirname(path) or "."
        os.makedirs(parent, exist_ok=True)
        conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
        _ensure_takmeel_tables(conn)
        # Prefer logical keys over raw AUTOINCREMENT ids to avoid clobbering.
        key_map = {
            "daily_summary": "g_date",
            "monthly_meta": "month_key",
            "injured_cases": None,
            "accidents_daily": None,
            "violations_daily": None,
        }
        for tbl in _TAKMEEL_TABLES:
            rows = payload.get(tbl) or payload.get(f"takmeel_{tbl}") or []
            if not isinstance(rows, list) or not rows:
                continue
            pk = key_map.get(tbl)
            existing_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            for row in rows:
                if not isinstance(row, dict):
                    continue
                data = {k: v for k, v in row.items() if k in existing_cols}
                if tbl in ("accidents_daily", "violations_daily", "injured_cases"):
                    data.pop("id", None)
                if not data:
                    continue
                cols = list(data.keys())
                ph = ", ".join(["?"] * len(cols))
                csv_c = ", ".join(cols)
                if pk and pk in data:
                    conn.execute(
                        f"INSERT OR REPLACE INTO {tbl} ({csv_c}) VALUES ({ph})",
                        [data[c] for c in cols],
                    )
                else:
                    # امنع إعادة إدراج نفس رقم الحادث أو رقم المخالفة حتى لو اختلف نص JSON.
                    if tbl in ("accidents_daily", "violations_daily") and data.get("g_date") and data.get("row_json"):
                        hit = conn.execute(
                            f"SELECT id FROM {tbl} WHERE g_date=? AND row_json=? LIMIT 1",
                            (data.get("g_date"), data.get("row_json")),
                        ).fetchone()
                        if hit:
                            continue
                        try:
                            incoming = json.loads(data.get("row_json") or "{}")
                        except Exception:
                            incoming = {}
                        if isinstance(incoming, dict):
                            digit_map = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
                            raw_no = incoming.get("incident_no") if tbl == "accidents_daily" else incoming.get("violation_no")
                            incoming_no = str(raw_no or "").strip().translate(digit_map)
                            if incoming_no:
                                for exist_id, exist_json in conn.execute(
                                    f"SELECT id, row_json FROM {tbl} WHERE g_date=?",
                                    (data.get("g_date"),),
                                ).fetchall():
                                    try:
                                        exist_row = json.loads(exist_json or "{}")
                                    except Exception:
                                        exist_row = {}
                                    exist_raw = exist_row.get("incident_no") if tbl == "accidents_daily" else exist_row.get("violation_no")
                                    exist_no = str(exist_raw or "").strip().translate(digit_map)
                                    if exist_no and exist_no == incoming_no:
                                        hit = (exist_id,)
                                        break
                                if hit:
                                    continue
                    if tbl == "injured_cases":
                        hit = conn.execute(
                            "SELECT id FROM injured_cases WHERE month_key=? AND IFNULL(incident_no,'')=? "
                            "AND IFNULL(name,'')=? AND IFNULL(accident_date,'')=? LIMIT 1",
                            (
                                data.get("month_key") or "",
                                data.get("incident_no") or "",
                                data.get("name") or "",
                                data.get("accident_date") or "",
                            ),
                        ).fetchone()
                        if hit:
                            sets = ", ".join(f"{c}=?" for c in cols)
                            conn.execute(
                                f"UPDATE injured_cases SET {sets} WHERE id=?",
                                [data[c] for c in cols] + [hit[0]],
                            )
                            continue
                    conn.execute(f"INSERT OR IGNORE INTO {tbl} ({csv_c}) VALUES ({ph})", [data[c] for c in cols])
        conn.commit()
        checkpoint_wal(path)
        return True
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _truthy_len(val: Any) -> int:
    if val is None:
        return 0
    if isinstance(val, (bytes, bytearray)):
        return len(val)
    return len(str(val))


def _blank_text(val: Any) -> bool:
    text = str(val or "").strip()
    return text in ("", "-", "—", "–", "None", "none", "null", "{}", "[]", "undefined")


def _parse_fields_obj(raw: Any) -> dict:
    if isinstance(raw, dict):
        return dict(raw)
    text = str(raw or "").strip()
    if not text.startswith("{"):
        return {}
    try:
        parsed = json.loads(text)
    except Exception:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _fields_json_blank(raw: Any) -> bool:
    """هل حقول السجل فارغة فعلياً؟ تُستخدم عند الحفظ والدمج حتى لا تُطمس بيانات قائمة."""
    fields = _parse_fields_obj(raw)
    if not fields:
        return True
    for key, value in fields.items():
        if str(key).startswith("__"):
            if not _blank_text(value):
                return False
            continue
        if not _blank_text(value):
            return False
    return True


def fields_json_blank(raw: Any) -> bool:
    """واجهة عامة لنفس فحص فراغ الحقول."""
    return _fields_json_blank(raw)


def merge_fields_json_nondestructive(local_raw: Any, remote_raw: Any) -> str:
    """ادمج حقول السجل دون استبدال قيمة موجودة بقيمة فارغة."""
    local = _parse_fields_obj(local_raw)
    remote = _parse_fields_obj(remote_raw)
    if _fields_json_blank(remote) and not _fields_json_blank(local):
        return json.dumps(local, ensure_ascii=False)
    if _fields_json_blank(local) and not _fields_json_blank(remote):
        return json.dumps(remote, ensure_ascii=False)
    merged = dict(local)
    for key, value in remote.items():
        if key not in merged or _blank_text(merged.get(key)):
            if not _blank_text(value) or key not in merged:
                merged[key] = value
        elif not _blank_text(value) and str(key).startswith("__") and _truthy_len(value) > _truthy_len(merged.get(key)):
            merged[key] = value
    if _fields_json_blank(merged) and not _fields_json_blank(local):
        return json.dumps(local, ensure_ascii=False)
    return json.dumps(merged, ensure_ascii=False)


def _merge_record_nondestructive(local: dict | None, remote: dict | None) -> dict:
    """ادمج صفين دون تصفير الحقول أو البصمات أو التواقيع أو التاريخ أو الرقم المرجعي."""
    base = dict(local or {})
    incoming = dict(remote or {})
    if not base:
        return incoming
    if not incoming:
        return base
    merged = dict(base)
    for key, value in incoming.items():
        if key == "id":
            continue
        if key == "fields_json":
            merged[key] = merge_fields_json_nondestructive(base.get("fields_json"), value)
            continue
        local_val = base.get(key)
        if key in _PROTECTED_RECORD_COLS:
            if _blank_text(local_val) and not _blank_text(value):
                merged[key] = value
            elif not _blank_text(local_val):
                merged[key] = local_val
            continue
        if _blank_text(value):
            if key not in merged:
                merged[key] = value
            continue
        if _blank_text(local_val) or _truthy_len(value) > _truthy_len(local_val):
            merged[key] = value
    merged["fields_json"] = merge_fields_json_nondestructive(
        base.get("fields_json"),
        incoming.get("fields_json"),
    )
    for col in _PROTECTED_RECORD_COLS:
        if col in base and not _blank_text(base.get(col)):
            merged[col] = base.get(col)
    if "id" in base:
        merged["id"] = base.get("id")
    return merged


_HEAVY_RECORD_COLS = (
    "citizen_stamp_b64",
    "officer_stamp_b64",
    "duty_stamp_b64",
    "attachment_b64",
    "signatures_json",
    "archived_html",
)
_HEAVY_FIELD_KEYS = {
    "field_photos",
    "attachments",
    "attachment_b64",
    "__party_stamps",
    "__live_sig_pads",
}
_SHARD_INDEX_CACHE: dict[str, Any] | None = None
_SHARD_TREE_CACHE: dict[str, str] | None = None
_SYNC_LOCK = threading.Lock()
_SYNC_THREAD: threading.Thread | None = None
_SYNC_COOLDOWN_SECONDS = 300.0
_LAST_SYNC_CHECK_TS = 0.0
_SYNC_STATE_FILE = os.path.join(tempfile.gettempdir(), "khafar_vault_sync_state.json")
_MEDIA_DIR_CACHE: dict[str, dict[str, str]] = {}
_TEXT_TREE_CACHE: dict[str, str] | None = None
_LAST_SHARD_DIAG: dict[str, Any] = {}


def invalidate_remote_shard_caches() -> None:
    """امسح كاش الشجرة والفهرس حتى لا يبقى جلب فاشل فارغاً في الذاكرة."""
    global _SHARD_INDEX_CACHE, _SHARD_TREE_CACHE, _TEXT_TREE_CACHE, _MEDIA_DIR_CACHE, _LAST_SHARD_DIAG
    _SHARD_INDEX_CACHE = None
    _SHARD_TREE_CACHE = None
    _TEXT_TREE_CACHE = None
    _MEDIA_DIR_CACHE = {}
    _LAST_SHARD_DIAG = {}
    try:
        cached = globals().get("_KH_PROCESS_RESTORED_DBS")
        if isinstance(cached, dict):
            cached.clear()
    except Exception:
        pass


def get_last_shard_diag() -> dict:
    return dict(_LAST_SHARD_DIAG or {})


def inspect_remote_monthly_shards(*, force_refresh: bool = False) -> dict:
    """تشخيص جلب ملفات الشهور من الخزنة دون افتراض نجاح صامت."""
    global _LAST_SHARD_DIAG
    cfg = get_vault_config()
    diag: dict[str, Any] = {
        "configured": bool(cfg.get("configured")),
        "repo": str(cfg.get("repo") or ""),
        "months": [],
        "errors": [],
        "raw_total": 0,
        "unique_docs": 0,
        "tree_error": "",
        "covers_legacy": False,
        "index_records_count": None,
        "index_months": [],
    }
    if not cfg.get("configured"):
        diag["errors"].append("unconfigured")
        _LAST_SHARD_DIAG = diag
        return dict(diag)
    if force_refresh:
        try:
            invalidate_remote_shard_caches()
        except Exception:
            pass
    try:
        _fetch_monthly_text_shards(cfg)
        out = dict(_LAST_SHARD_DIAG or diag)
        out["configured"] = True
        out["repo"] = str(cfg.get("repo") or "")
        return out
    except Exception as exc:
        diag["errors"].append(f"inspect_exc:{exc}")
        _LAST_SHARD_DIAG = diag
        return dict(diag)


_PROTECTED_RECORD_COLS = (
    "citizen_stamp_b64",
    "officer_stamp_b64",
    "duty_stamp_b64",
    "signatures_json",
    "created_at",
    "gps_coords",
    "doc_no",
    "verify_hash",
    "attachment_b64",
    "archived_html",
)


_DELETED_FILE = "vault_shards/deleted_ids.json"


def _ensure_deleted_ids(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS deleted_ids (
            doc_no TEXT PRIMARY KEY,
            record_id TEXT,
            verify_hash TEXT,
            deleted_at TEXT
        )
        """
    )


def _blank_deleted_index() -> dict[str, set[str]]:
    return {"docs": set(), "ids": set(), "vhs": set(), "vhs_loose": set()}


def _remember_deleted_row(index: dict[str, set[str]], doc_no: str, record_id: Any, verify_hash: str) -> None:
    doc = str(doc_no or "").strip()
    vh = str(verify_hash or "").strip()
    rid = str(record_id or "").strip()
    if doc:
        index["docs"].add(doc)
    if rid and rid not in ("0", "None"):
        index["ids"].add(rid)
        if vh:
            index["vhs"].add(vh)
    elif vh:
        index.setdefault("vhs_loose", set()).add(vh)
        index["vhs"].add(vh)


def _deleted_index_from_conn(conn: sqlite3.Connection) -> dict[str, set[str]]:
    index = _blank_deleted_index()
    try:
        _ensure_deleted_ids(conn)
        for doc_no, record_id, verify_hash in conn.execute(
            "SELECT doc_no, record_id, verify_hash FROM deleted_ids"
        ):
            _remember_deleted_row(index, str(doc_no or ""), record_id, str(verify_hash or ""))
    except Exception:
        return index
    return index


def record_uid_of(row: dict | None) -> str:
    """المعرّف الفريد للمحضر. لا يُشتق من الرقم المرجعي ولا من التاريخ."""
    data = row if isinstance(row, dict) else {}
    direct = str(data.get("record_uid") or data.get("__record_uid") or "").strip()
    if direct:
        return direct
    fields = data.get("fields")
    if not isinstance(fields, dict):
        fields = _parse_fields_obj(data.get("fields_json"))
    if isinstance(fields, dict):
        return str(fields.get("__record_uid") or fields.get("record_uid") or "").strip()
    return ""


def _stable_public_fields_blob(row: dict | None, *, strip_mirror: bool = False) -> str:
    """بصمة الحقول النصية بعد نزع الصور حتى يتطابق السجل المحلي مع ملف الشهر."""
    data = row if isinstance(row, dict) else {}
    raw = data.get("fields_json")
    if not raw and isinstance(data.get("fields"), dict):
        raw = json.dumps(data.get("fields"), ensure_ascii=False)
    light, _heavy = _split_fields_json(str(raw or ""))
    try:
        parsed = json.loads(light) if str(light or "").strip().startswith("{") else {}
    except Exception:
        parsed = {}
    if not isinstance(parsed, dict):
        return str(light or "")
    parsed.pop("__record_uid", None)
    parsed.pop("record_uid", None)
    if strip_mirror:
        for mk in ("form_title", "category", "ref_no", "officer_name", "closed_at", "unit"):
            parsed.pop(mk, None)
    return json.dumps(parsed, ensure_ascii=False, sort_keys=True)


def _legacy_content_hashes(row: dict | None) -> list[str]:
    d = row if isinstance(row, dict) else {}
    out: list[str] = []
    for sm in (False, True):
        raw_s = "|".join([
            str(d.get("verify_hash") or "").strip(), str(d.get("created_at") or "").strip(),
            str(d.get("form_id") or "").strip(), _stable_public_fields_blob(d, strip_mirror=sm),
            str(d.get("legal_text") or ""), str(d.get("party_name") or "").strip(),
            str(d.get("party_id") or "").strip(), str(d.get("plate_no") or "").strip(),
        ])
        h = hashlib.sha256(raw_s.encode("utf-8")).hexdigest()
        if h not in out: out.append(h)
    return out


def record_identity_key(row: dict | None) -> str:
    """مفتاح دمج لا يعتمد على doc_no وحده حتى لا تُطمس محاضر تشترك في الرقم المرجعي."""
    data = row if isinstance(row, dict) else {}
    uid = record_uid_of(data)
    if uid:
        return f"uid:{uid}"
    raw = "|".join(
        [
            str(data.get("verify_hash") or "").strip(),
            str(data.get("created_at") or "").strip(),
            str(data.get("form_id") or "").strip(),
            _stable_public_fields_blob(data),
            str(data.get("legal_text") or ""),
            str(data.get("party_name") or "").strip(),
            str(data.get("party_id") or "").strip(),
            str(data.get("plate_no") or "").strip(),
        ]
    )
    return "leg:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _row_is_deleted(row: dict, index: dict[str, set[str]]) -> bool:
    """شاهد الحذف يُسقط صفاً ببصمته متى وُجدت، لا بمجرد تشابه المعرّف التسلسلي بعد إعادة البناء."""
    if not isinstance(row, dict) or not index:
        return False
    uid = record_uid_of(row)
    if uid and uid in index.get("ids", ()):
        return True
    vh = str(row.get("verify_hash") or "").strip()
    deleted_hashes = set(index.get("vhs") or ()) | set(index.get("vhs_loose") or ())
    if vh:
        # متى وُجدت البصمة يعتمد الاستبعاد عليها حتى لو كان شاهد الحذف يحمل record_id.
        return vh in deleted_hashes
    rid = str(row.get("id") or row.get("record_id") or "").strip()
    if rid and rid not in ("0", "None") and rid in index.get("ids", ()):
        return True
    return False


def note_deleted_record(conn: sqlite3.Connection, *, doc_no: str, record_id: Any, verify_hash: str) -> str:
    """يسجّل شاهد حذف بمعرّف السجل أو بصمته حتى لا يُسقط محضراً آخر بنفس الرقم المرجعي."""
    _ensure_deleted_ids(conn)
    doc = str(doc_no or "").strip()
    vh = str(verify_hash or "").strip()
    rid = str(record_id or "").strip()
    if rid and rid not in ("0", "None"):
        key = f"rid:{rid}"
    elif vh:
        key = f"vh:{vh}"
    else:
        key = doc or "unknown"
    conn.execute(
        """
        INSERT INTO deleted_ids (doc_no, record_id, verify_hash, deleted_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(doc_no) DO UPDATE SET
            record_id=excluded.record_id,
            verify_hash=CASE
                WHEN length(COALESCE(excluded.verify_hash, '')) > length(COALESCE(deleted_ids.verify_hash, ''))
                THEN excluded.verify_hash ELSE deleted_ids.verify_hash END,
            deleted_at=excluded.deleted_at
        """,
        (key, rid, vh, _now_label()),
    )
    return key


def _deleted_items_from_conn(conn: sqlite3.Connection) -> list[dict[str, str]]:
    _ensure_deleted_ids(conn)
    items: list[dict[str, str]] = []
    for doc_no, record_id, verify_hash, deleted_at in conn.execute(
        "SELECT doc_no, record_id, verify_hash, deleted_at FROM deleted_ids ORDER BY deleted_at"
    ):
        items.append(
            {
                "doc_no": str(doc_no or ""),
                "record_id": str(record_id or ""),
                "verify_hash": str(verify_hash or ""),
                "deleted_at": str(deleted_at or ""),
            }
        )
    return items


def absorb_deleted_items(conn: sqlite3.Connection, items: Any) -> None:
    """يضيف شواهد الحذف القادمة من السحابة دون حذف أي شاهد محلي."""
    if not isinstance(items, list):
        return
    _ensure_deleted_ids(conn)
    for item in items:
        if not isinstance(item, dict):
            continue
        doc = str(item.get("doc_no") or "").strip()
        vh = str(item.get("verify_hash") or "").strip()
        rid = str(item.get("record_id") or "").strip()
        if not doc and not vh and not rid:
            continue
        note_deleted_record(conn, doc_no=doc, record_id=rid, verify_hash=vh)




def revive_deleted_record(
    conn: sqlite3.Connection,
    *,
    doc_no: str = "",
    verify_hash: str = "",
) -> int:
    """يرفع شاهد الحذف السابق عند إعادة حفظ أو اعتماد سجل بنفس الرقم المرجعي عن قصد."""
    _ensure_deleted_ids(conn)
    doc = str(doc_no or "").strip()
    vh = str(verify_hash or "").strip()
    removed = 0
    if doc:
        cur = conn.execute("DELETE FROM deleted_ids WHERE doc_no = ?", (doc,))
        removed += int(cur.rowcount or 0)
    if vh:
        cur2 = conn.execute(
            "DELETE FROM deleted_ids WHERE verify_hash = ? OR doc_no = ?",
            (vh, f"vh:{vh}"),
        )
        removed += int(cur2.rowcount or 0)
    return removed


def tombstone_doc_set(db_path: str | None = None) -> set[str]:
    path = str(db_path or get_unified_db_path())
    conn = db_connect(path)
    try:
        return set(_deleted_index_from_conn(conn).get("docs") or ())
    finally:
        conn.close()


def purge_tombstoned_records(conn: sqlite3.Connection) -> int:
    """يحذف من القاعدة المحلية أي صف عاد رغم وجوده في شواهد الحذف، مع وسائطه."""
    index = _deleted_index_from_conn(conn)
    if not index["docs"] and not index["vhs"] and not index["ids"] and not index.get("vhs_loose"):
        return 0
    _ensure_archive_media(conn)
    removed = 0
    targets: list[tuple[int, str]] = []
    conn.row_factory = sqlite3.Row
    for row in conn.execute("SELECT id, doc_no, verify_hash, fields_json FROM records"):
        item = {
            "id": row["id"],
            "doc_no": row["doc_no"],
            "verify_hash": row["verify_hash"],
            "fields_json": row["fields_json"],
        }
        if _row_is_deleted(item, index):
            targets.append((int(row[0] or 0), str(row[1] or "")))
    for rid, doc in targets:
        if rid:
            conn.execute("DELETE FROM archive_media WHERE record_id=?", (rid,))
        cur = conn.execute("DELETE FROM records WHERE id=?", (rid,))
        removed += int(cur.rowcount or 0)
    return removed


def _filter_live_rows(rows: list, index: dict[str, set[str]]) -> list:
    kept = []
    for row in rows or []:
        if isinstance(row, dict) and _row_is_deleted(row, index):
            continue
        kept.append(row)
    return kept


def _ensure_archive_media(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS archive_media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id INTEGER NOT NULL,
            doc_no TEXT,
            slot TEXT NOT NULL,
            payload TEXT NOT NULL,
            updated_at TEXT,
            UNIQUE(record_id, slot)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_archive_media_doc ON archive_media(doc_no, slot)"
    )


def ensure_archive_media(conn: sqlite3.Connection) -> None:
    """اسم عام لإنشاء جدول وسائط الأرشيف."""
    _ensure_archive_media(conn)


def _looks_like_b64(value: str) -> bool:
    text = str(value or "").strip()
    if text.startswith("data:image"):
        return True
    if len(text) < 400:
        return False
    sample = text[:80]
    return all(ch.isalnum() or ch in "+/=\n\r" for ch in sample)


_PHOTO_B64_MIN = 150 * 1024
_HTML_PHOTO_MIN = 160 * 1024
_SIGNATURE_SLOTS = {
    "citizen_stamp_b64",
    "officer_stamp_b64",
    "duty_stamp_b64",
    "signatures_json",
}
_HTML_IMG_RE = re.compile(
    r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=\s]+",
    re.IGNORECASE,
)
_MAINT_META_KEY = "archive_maintenance_once_v1"


def _image_has_transparency(img: Any) -> bool:
    try:
        if img.mode in ("RGBA", "LA"):
            alpha = img.getchannel("A")
            return int(alpha.getextrema()[0]) < 255
        if img.mode == "P" and "transparency" in (img.info or {}):
            converted = img.convert("RGBA")
            alpha = converted.getchannel("A")
            return int(alpha.getextrema()[0]) < 255
    except Exception:
        return False
    return False


def compress_photo_b64(value: str, *, min_chars: int = _PHOTO_B64_MIN) -> str:
    """يصغّر صورة فوتوغرافية مرفقة. التواقيع الشفافة تُترك كما هي."""
    text = str(value or "")
    if len(text) <= int(min_chars or 0):
        return text
    prefix = ""
    payload = text.strip()
    if payload.startswith("data:") and "," in payload:
        prefix, payload = payload.split(",", 1)
    payload = "".join(payload.split())
    try:
        blob = base64.b64decode(payload, validate=False)
    except Exception:
        return text
    if len(blob) < 32:
        return text
    try:
        import io
        from PIL import Image

        img = Image.open(io.BytesIO(blob))
        img.load()
    except Exception:
        return text
    if _image_has_transparency(img):
        return text
    try:
        rgb = img.convert("RGB")
        width, height = rgb.size
        longest = max(int(width or 0), int(height or 0))
        if longest > 1280:
            scale = 1280.0 / float(longest)
            rgb = rgb.resize(
                (max(1, int(width * scale)), max(1, int(height * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=75, optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return text
    if text.strip().startswith("data:"):
        candidate = "data:image/jpeg;base64," + encoded
    else:
        candidate = encoded
    if len(candidate) < len(text):
        return candidate
    return text


def compress_photo_tree(value: Any, *, min_chars: int = _PHOTO_B64_MIN) -> Any:
    if isinstance(value, str):
        if value.startswith("data:image") or _looks_like_b64(value):
            return compress_photo_b64(value, min_chars=min_chars)
        return value
    if isinstance(value, list):
        return [compress_photo_tree(item, min_chars=min_chars) for item in value]
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            key_s = str(key)
            if (
                key_s.startswith("__sig_")
                or key_s in _SIGNATURE_SLOTS
                or key_s in ("__party_stamps", "__live_sig_pads")
            ):
                out[key] = item
            else:
                out[key] = compress_photo_tree(item, min_chars=min_chars)
        return out
    return value


def compress_html_photos(html_doc: str, *, min_chars: int = _HTML_PHOTO_MIN) -> str:
    text = str(html_doc or "")
    if "base64," not in text:
        return text

    def _replace(match: re.Match) -> str:
        chunk = match.group(0)
        payload = chunk.split(",", 1)[-1]
        if len(payload) <= int(min_chars or 0):
            return chunk
        return compress_photo_b64(chunk, min_chars=min_chars)

    return _HTML_IMG_RE.sub(_replace, text)


def compress_record_photos(rec: dict) -> dict:
    """يضغط صور المرفقات والحقول قبل الحفظ، دون المساس بخانات التوقيع."""
    if not isinstance(rec, dict):
        return rec
    attachment = str(rec.get("attachment_b64") or "")
    if attachment:
        rec["attachment_b64"] = compress_photo_b64(attachment)
    fields = rec.get("fields")
    if isinstance(fields, dict):
        rec["fields"] = compress_photo_tree(fields)
    html_doc = str(rec.get("archived_html") or "")
    if html_doc:
        rec["archived_html"] = compress_html_photos(html_doc)
    return rec


def _lighten_month_row(item: dict | None) -> dict:
    """أبقِ ملف الشهر النصي خفيفاً: الصور والتواقيع تُرفع في ملفات media مستقلة."""
    out = dict(item or {})
    light, heavy = _split_fields_json(str(out.get("fields_json") or ""))
    if heavy:
        out["fields_json"] = light
    for col in (
        "citizen_stamp_b64",
        "officer_stamp_b64",
        "duty_stamp_b64",
        "attachment_b64",
        "archived_html",
        "signatures_json",
    ):
        if col in out:
            out.pop(col, None)
    return out


def _encode_media_blob(raw: bytes) -> bytes:
    body = raw if isinstance(raw, (bytes, bytearray)) else bytes(raw or b"")
    if len(body) < 80_000:
        return bytes(body)
    return gzip.compress(bytes(body), compresslevel=6)


def _decode_media_blob(raw: bytes | None) -> bytes:
    body = raw if isinstance(raw, (bytes, bytearray)) else b""
    if len(body) >= 2 and body[:2] == b"\x1f\x8b":
        return gzip.decompress(bytes(body))
    return bytes(body)


def _split_fields_json(raw: str) -> tuple[str, str]:
    """يفصل مفاتيح الصور عن الفهرس النصي دون حذفها."""
    if not raw or not str(raw).strip().startswith("{"):
        return str(raw or ""), ""
    try:
        data = json.loads(raw)
    except Exception:
        return str(raw or ""), ""
    if not isinstance(data, dict):
        return str(raw or ""), ""
    heavy: dict[str, Any] = {}
    light: dict[str, Any] = {}
    for key, val in data.items():
        key_s = str(key)
        bulky = False
        if key_s in _HEAVY_FIELD_KEYS or key_s.startswith("__sig_"):
            bulky = True
        elif isinstance(val, str) and _looks_like_b64(val):
            bulky = True
        elif isinstance(val, list) and val and isinstance(val[0], dict) and any(
            k in val[0] for k in ("b64", "data_url", "data")
        ):
            bulky = True
        if bulky:
            heavy[key_s] = val
        else:
            light[key_s] = val
    light_raw = json.dumps(light, ensure_ascii=False)
    heavy_raw = json.dumps(heavy, ensure_ascii=False) if heavy else ""
    return light_raw, heavy_raw


def _media_weight(conn: sqlite3.Connection, record_id: int) -> int:
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(length(payload)), 0) FROM archive_media WHERE record_id=?",
            (int(record_id),),
        ).fetchone()
        return int(row[0] or 0) if row else 0
    except Exception:
        return 0


def spill_record_heavy(conn: sqlite3.Connection, record_id: int) -> int:
    """ينسخ الحقول الثقيلة إلى archive_media ثم يفرّغها من صف records بعد نجاح النسخ."""
    rid = int(record_id or 0)
    if rid <= 0:
        return 0
    _ensure_archive_media(conn)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM records WHERE id=? LIMIT 1", (rid,)).fetchone()
    if not row:
        return 0
    data = dict(row)
    doc_no = str(data.get("doc_no") or "")
    now = _now_label()
    moved = 0
    for slot in _HEAVY_RECORD_COLS:
        payload = str(data.get(slot) or "")
        if len(payload) <= 40:
            continue
        conn.execute(
            """
            INSERT INTO archive_media (record_id, doc_no, slot, payload, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(record_id, slot) DO UPDATE SET
                doc_no=excluded.doc_no,
                payload=excluded.payload,
                updated_at=excluded.updated_at
            """,
            (rid, doc_no, slot, payload, now),
        )
        empty = "{}" if slot == "signatures_json" else ""
        conn.execute(f"UPDATE records SET {slot}=? WHERE id=?", (empty, rid))
        moved += 1
    light, heavy = _split_fields_json(str(data.get("fields_json") or ""))
    if heavy:
        conn.execute(
            """
            INSERT INTO archive_media (record_id, doc_no, slot, payload, updated_at)
            VALUES (?, ?, 'fields_heavy', ?, ?)
            ON CONFLICT(record_id, slot) DO UPDATE SET
                doc_no=excluded.doc_no,
                payload=excluded.payload,
                updated_at=excluded.updated_at
            """,
            (rid, doc_no, heavy, now),
        )
        conn.execute("UPDATE records SET fields_json=? WHERE id=?", (light, rid))
        moved += 1
    return moved


def hydrate_record_media(conn: sqlite3.Connection, record: dict) -> dict:
    """يعيد الصور والتواقيع إلى مفاتيح السجل المعتادة عند فتح محضر واحد فقط."""
    if not isinstance(record, dict):
        return record
    rid = int(record.get("id") or 0)
    if rid <= 0:
        return record
    try:
        _ensure_archive_media(conn)
        rows = conn.execute(
            "SELECT slot, payload FROM archive_media WHERE record_id=?",
            (rid,),
        ).fetchall()
    except Exception:
        return record
    fields_heavy = ""
    for slot, payload in rows:
        slot_s = str(slot or "")
        text = str(payload or "")
        if not text:
            continue
        if slot_s == "fields_heavy":
            fields_heavy = text
            continue
        current = str(record.get(slot_s) or "")
        if len(text) > len(current):
            record[slot_s] = text
    if fields_heavy:
        try:
            heavy = json.loads(fields_heavy)
            base_raw = str(record.get("fields_json") or "")
            base = json.loads(base_raw) if base_raw.strip().startswith("{") else {}
            if not isinstance(base, dict):
                base = {}
            if isinstance(heavy, dict):
                for heavy_key, heavy_val in heavy.items():
                    if heavy_key not in base or _blank_text(base.get(heavy_key)):
                        base[heavy_key] = heavy_val
                    elif not _blank_text(heavy_val) and _truthy_len(heavy_val) > _truthy_len(base.get(heavy_key)):
                        base[heavy_key] = heavy_val
            if _fields_json_blank(base) and not _fields_json_blank(record.get("fields_json")):
                pass
            else:
                record["fields_json"] = json.dumps(base, ensure_ascii=False)
        except Exception:
            pass
    return record


def migrate_archive_media_once(db_path: str | None = None) -> dict:
    """ترحيل لمرة واحدة: لا يحذف أي محضر، وينفّذ VACUUM مرة واحدة بعد النقل."""
    path = str(db_path or get_unified_db_path())
    out = {"moved": 0, "vacuum": False}
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        _ensure_archive_media(conn)
        ids = [
            int(r[0])
            for r in conn.execute(
                """
                SELECT id FROM records WHERE
                    length(COALESCE(citizen_stamp_b64,'')) > 40
                    OR length(COALESCE(officer_stamp_b64,'')) > 40
                    OR length(COALESCE(duty_stamp_b64,'')) > 40
                    OR length(COALESCE(attachment_b64,'')) > 40
                    OR length(COALESCE(signatures_json,'')) > 80
                    OR length(COALESCE(archived_html,'')) > 80
                    OR fields_json LIKE '%"b64"%'
                    OR fields_json LIKE '%field_photos%'
                    OR fields_json LIKE '%__sig_%'
                """
            ).fetchall()
        ]
        for rid in ids:
            out["moved"] += int(spill_record_heavy(conn, rid) or 0)
        conn.commit()
        if out["moved"] and _table_exists(conn, "khafar_stats_meta"):
            done = conn.execute(
                "SELECT value FROM khafar_stats_meta WHERE key=? LIMIT 1",
                ("media_vacuum_once",),
            ).fetchone()
            if not done:
                conn.commit()
                try:
                    conn.isolation_level = None
                    conn.execute("VACUUM")
                    out["vacuum"] = True
                except Exception:
                    out["vacuum"] = False
                try:
                    conn.isolation_level = ""
                except Exception:
                    pass
                if out["vacuum"]:
                    conn.execute(
                        "INSERT OR REPLACE INTO khafar_stats_meta (key, value) VALUES (?, ?)",
                        ("media_vacuum_once", "1"),
                    )
                    conn.commit()
        return out
    except Exception as exc:
        out["error"] = str(exc)
        return out
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        _gc_now()


def _clone_key(row: Any) -> str:
    return record_identity_key(row if isinstance(row, dict) else {})


def _dedup_exact_clone_rows(conn: sqlite3.Connection) -> list[int]:
    _ensure_archive_media(conn)
    rows_by_id, parent, first_k = {}, {}, {}
    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    conn.row_factory = sqlite3.Row
    for row in conn.execute("SELECT * FROM records ORDER BY id"):
        it = dict(row)
        rid = int(it.get("id") or 0)
        if rid <= 0: continue
        rows_by_id[rid] = it; parent[rid] = rid
        for k in _record_logic_keys(it):
            if k in first_k:
                ra, rb = find(first_k[k]), find(rid)
                if ra != rb: parent[rb] = ra
            else:
                first_k[k] = rid
    groups: dict[int, list[int]] = {}
    for rid in rows_by_id: groups.setdefault(find(rid), []).append(rid)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
    removed: list[int] = []
    for ids in groups.values():
        if len(ids) < 2: continue
        ranked = sorted(ids, key=lambda r: (_media_weight(conn, r), bool(record_uid_of(rows_by_id[r])), -r), reverse=True)
        win = ranked[0]; merged = dict(rows_by_id[win])
        for dup in ranked[1:]:
            merged = _merge_record_nondestructive(merged, rows_by_id[dup])
            conn.execute("INSERT OR IGNORE INTO archive_media (record_id, doc_no, slot, payload, updated_at) SELECT ?, doc_no, slot, payload, updated_at FROM archive_media WHERE record_id=?", (win, dup))
            conn.execute("DELETE FROM archive_media WHERE record_id=?", (dup,))
            conn.execute("DELETE FROM records WHERE id=?", (dup,))
            removed.append(dup)
        upd = {k: merged.get(k) for k in cols if k != "id" and k in merged}
        if upd:
            conn.execute(f"UPDATE records SET {', '.join(f'{c}=?' for c in upd)} WHERE id=?", list(upd.values()) + [win])
    return removed

def _compress_archive_media(conn: sqlite3.Connection) -> int:
    _ensure_archive_media(conn)
    changed = 0
    rows = conn.execute(
        "SELECT id, slot, payload FROM archive_media WHERE length(payload) > 40"
    ).fetchall()
    for media_id, slot, payload in rows:
        slot_s = str(slot or "")
        raw = str(payload or "")
        if slot_s in _SIGNATURE_SLOTS:
            continue
        updated = raw
        if slot_s == "archived_html":
            updated = compress_html_photos(raw)
        elif slot_s == "fields_heavy":
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = None
            if parsed is not None:
                updated = json.dumps(compress_photo_tree(parsed), ensure_ascii=False)
        elif slot_s == "attachment_b64":
            updated = compress_photo_b64(raw)
        if updated != raw and len(updated) < len(raw):
            conn.execute(
                "UPDATE archive_media SET payload=?, updated_at=? WHERE id=?",
                (updated, _now_label(), int(media_id)),
            )
            changed += 1
    cols = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
    if "attachment_b64" in cols:
        for rid, payload in conn.execute(
            "SELECT id, attachment_b64 FROM records WHERE length(COALESCE(attachment_b64,'')) > ?",
            (_PHOTO_B64_MIN,),
        ):
            updated = compress_photo_b64(str(payload or ""))
            if updated != str(payload or ""):
                conn.execute("UPDATE records SET attachment_b64=? WHERE id=?", (updated, int(rid)))
                changed += 1
    if "archived_html" in cols:
        for rid, payload in conn.execute(
            "SELECT id, archived_html FROM records WHERE length(COALESCE(archived_html,'')) > 80"
        ):
            updated = compress_html_photos(str(payload or ""))
            if updated != str(payload or ""):
                conn.execute("UPDATE records SET archived_html=? WHERE id=?", (updated, int(rid)))
                changed += 1
    if "fields_json" in cols:
        for rid, payload in conn.execute("SELECT id, fields_json FROM records"):
            raw = str(payload or "")
            if len(raw) < 80:
                continue
            try:
                parsed = json.loads(raw)
            except Exception:
                continue
            updated_obj = compress_photo_tree(parsed)
            updated = json.dumps(updated_obj, ensure_ascii=False)
            if updated != raw and len(updated) < len(raw):
                conn.execute("UPDATE records SET fields_json=? WHERE id=?", (updated, int(rid)))
                changed += 1
    return changed


def _maint_flag_done(conn: sqlite3.Connection) -> bool:
    if not _table_exists(conn, "khafar_stats_meta"):
        return False
    row = conn.execute(
        "SELECT value FROM khafar_stats_meta WHERE key=? LIMIT 1",
        (_MAINT_META_KEY,),
    ).fetchone()
    return bool(row and str(row[0] or "") == "1")


def _set_maint_flag(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS khafar_stats_meta (key TEXT PRIMARY KEY, value TEXT)"
    )
    conn.execute(
        "INSERT OR REPLACE INTO khafar_stats_meta (key, value) VALUES (?, ?)",
        (_MAINT_META_KEY, "1"),
    )


def _ensure_records_doc_no_index(conn: sqlite3.Connection) -> None:
    try:
        has_records = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='records'"
        ).fetchone()
        if has_records:
            conn.execute("CREATE INDEX IF NOT EXISTS idx_records_doc_no ON records(doc_no)")
    except Exception:
        _ARCHIVE_LOG.warning("archive maintenance index ensure failed", exc_info=True)


def run_archive_maintenance_once(db_path: str | None = None, *, force: bool = False) -> dict:
    """تنظيف النسخ المتطابقة وضغط الصور. خيار force يعيد التشغيل حتى بعد اكتمال الصيانة السابقة."""
    path = str(db_path or get_unified_db_path())
    out = {
        "ok": False,
        "skipped": False,
        "before": 0,
        "after": 0,
        "deduped": [],
        "purged": [],
        "compressed": 0,
        "vacuum": False,
    }
    conn = None
    already = False
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        _ensure_archive_media(conn)
        _ensure_deleted_ids(conn)
        _ensure_records_doc_no_index(conn)
        out["before"] = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        already = _maint_flag_done(conn)
        dropped = _dedup_exact_clone_rows(conn)
        out["deduped"] = sorted(set(dropped))
        if force or not already:
            out["compressed"] = _compress_archive_media(conn)
            ids = [int(r[0]) for r in conn.execute("SELECT id FROM records").fetchall()]
            for rid in ids:
                spill_record_heavy(conn, rid)
        conn.commit()
        out["after"] = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        conn = None
    try:
        if force or not already:
            checkpoint_wal(path)
            vacuum_conn = sqlite3.connect(path, timeout=60.0, check_same_thread=False)
            try:
                vacuum_conn.execute("PRAGMA busy_timeout = 60000")
                vacuum_conn.isolation_level = None
                vacuum_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                vacuum_conn.execute("VACUUM")
                out["vacuum"] = True
            finally:
                vacuum_conn.close()
            flag_conn = db_connect(path)
            try:
                _ensure_records_doc_no_index(flag_conn)
                _set_maint_flag(flag_conn)
                flag_conn.commit()
            finally:
                flag_conn.close()
        else:
            out["skipped"] = True
            if out["deduped"]:
                checkpoint_wal(path)
        out["ok"] = True
        return out
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive maintenance failed: %s", exc)
        out["error"] = str(exc)
        return out
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                _ARCHIVE_LOG.warning("archive maintenance connection close failed", exc_info=True)
        _gc_now()


def _local_media_slots(conn: sqlite3.Connection, record_id: int) -> set[str]:
    try:
        _ensure_archive_media(conn)
        return {
            str(row[0])
            for row in conn.execute(
                "SELECT slot FROM archive_media WHERE record_id=? AND length(payload) > 40",
                (int(record_id),),
            ).fetchall()
        }
    except Exception:
        return set()


def _record_month_and_doc(db_path: str, record_id: int, doc_no: str) -> tuple[str, str]:
    month = "unknown"
    doc = str(doc_no or "").strip()
    conn = None
    try:
        conn = db_connect(db_path)
        row = conn.execute(
            "SELECT doc_no, created_at FROM records WHERE id=? LIMIT 1",
            (int(record_id),),
        ).fetchone()
        if row:
            doc = str(row[0] or doc).strip() or doc
            month = _month_key(str(row[1] or ""))
    except Exception:
        month = "unknown"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return month, doc


def _media_month_tree(cfg: dict, month: str) -> dict[str, str]:
    """يسرد ملفات وسائط شهر واحد فقط، دون شجرة المستودع كاملة."""
    key = str(month or "unknown")
    cached = _MEDIA_DIR_CACHE.get(key)
    if isinstance(cached, dict):
        return cached
    out: dict[str, str] = {}
    try:
        repo = cfg["repo"]
        token = cfg["token"]
        _commit, base_tree, err = _get_branch_head(cfg, "main")
        if err or not base_tree:
            _MEDIA_DIR_CACHE[key] = out
            return out
        code, root = _github_api(
            "GET",
            f"https://api.github.com/repos/{repo}/git/trees/{base_tree}",
            token,
        )
        shards_sha = ""
        if code == 200 and isinstance(root, dict):
            for node in root.get("tree") or []:
                if isinstance(node, dict) and str(node.get("path") or "") == "vault_shards":
                    shards_sha = str(node.get("sha") or "")
                    break
        media_sha = ""
        if shards_sha:
            code, shards = _github_api(
                "GET",
                f"https://api.github.com/repos/{repo}/git/trees/{shards_sha}",
                token,
            )
            if code == 200 and isinstance(shards, dict):
                for node in shards.get("tree") or []:
                    if isinstance(node, dict) and str(node.get("path") or "") == "media":
                        media_sha = str(node.get("sha") or "")
                        break
        month_sha = ""
        if media_sha:
            code, media = _github_api(
                "GET",
                f"https://api.github.com/repos/{repo}/git/trees/{media_sha}",
                token,
            )
            if code == 200 and isinstance(media, dict):
                for node in media.get("tree") or []:
                    if isinstance(node, dict) and str(node.get("path") or "") == key:
                        month_sha = str(node.get("sha") or "")
                        break
        if month_sha:
            code, listing = _github_api(
                "GET",
                f"https://api.github.com/repos/{repo}/git/trees/{month_sha}",
                token,
            )
            if code == 200 and isinstance(listing, dict):
                for node in listing.get("tree") or []:
                    if not isinstance(node, dict) or str(node.get("type") or "") != "blob":
                        continue
                    name = str(node.get("path") or "")
                    sha = str(node.get("sha") or "")
                    if name and sha:
                        out[f"vault_shards/media/{key}/{name}"] = sha
    except Exception:
        out = {}
    _MEDIA_DIR_CACHE[key] = out
    return out


def fetch_record_media_if_missing(record_id: int, doc_no: str, db_path: str | None = None) -> bool:
    """يسحب مرفقات محضر واحد فقط عند المعاينة إن لم تكن محفوظة محلياً."""
    rid = int(record_id or 0)
    doc = str(doc_no or "").strip()
    if rid <= 0:
        return False
    path = str(db_path or get_unified_db_path())
    conn = None
    try:
        conn = db_connect(path)
        have = _local_media_slots(conn, rid)
    except Exception:
        have = set()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    needed = {
        "archived_html",
        "signatures_json",
        "citizen_stamp_b64",
        "officer_stamp_b64",
        "duty_stamp_b64",
        "fields_heavy",
        "attachment_b64",
    }
    if needed.issubset(have):
        return False
    cfg = get_vault_config()
    if not cfg.get("configured"):
        return False
    month, doc = _record_month_and_doc(path, rid, doc)
    token = _safe_shard_token(doc) if doc else ""
    tree = _media_month_tree(cfg, month)
    wanted: list[tuple[str, str, str]] = []
    for rel, sha in (tree or {}).items():
        name = rel.rsplit("/", 1)[-1]
        if "__" not in name or not name.endswith(".json"):
            continue
        stem, slot_part = name.split("__", 1)
        slot = slot_part[:-5]
        if not slot or slot in have:
            continue
        same_doc = bool(token) and (stem.startswith(token + "_") or token in stem)
        same_id = stem.endswith("_" + str(rid))
        if same_doc or same_id:
            wanted.append((slot, rel, sha))
    if not wanted:
        return False
    pulled = False
    conn = None
    try:
        conn = db_connect(path)
        _ensure_archive_media(conn)
        for slot, rel, sha in wanted:
            raw, err = _fetch_blob_bytes(cfg, sha)
            if err or not raw:
                continue
            try:
                body = json.loads(_decode_media_blob(raw).decode("utf-8"))
            except Exception:
                body = {}
            payload = str((body or {}).get("payload") or "")
            if len(payload) <= 40:
                continue
            conn.execute(
                """
                INSERT INTO archive_media (record_id, doc_no, slot, payload, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(record_id, slot) DO UPDATE SET
                    payload=excluded.payload,
                    updated_at=excluded.updated_at
                """,
                (rid, doc, slot, payload, _now_label()),
            )
            pulled = True
            del raw
            _gc_now()
        if pulled:
            conn.commit()
        return pulled
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _row_richness(row: dict) -> tuple:
    """Higher tuple wins when merging two versions of the same logical record."""
    media_w = int(row.get("_media_weight") or 0)
    return (
        _truthy_len(row.get("archived_html")) + media_w,
        _truthy_len(row.get("signatures_json")),
        _truthy_len(row.get("attachment_b64")),
        _truthy_len(row.get("fields_json")),
        _truthy_len(row.get("legal_text")),
        _truthy_len(row.get("verify_hash")),
        str(row.get("created_at") or ""),
        int(row.get("id") or 0),
    )


def _record_logic_keys(row: dict) -> list[str]:
    d = row if isinstance(row, dict) else {}
    keys: list[str] = []
    uid = record_uid_of(d)
    if uid:
        keys.append(f"uid:{uid}")
        if uid.startswith("reb_") and len(uid) > 8: keys.append(f"reb40:{uid[4:44]}")
    for h in _legacy_content_hashes(d):
        for c in (f"leg:{h}", f"reb40:{h[:40]}", f"uid:reb_{h[:40]}"):
            if c not in keys: keys.append(c)
    return keys


def _merge_record_lists(local_rows: list[dict], remote_rows: list[dict]) -> list[dict]:
    """Union archive rows by doc_no / verify_hash, keeping the richer version."""
    merged: dict[str, dict] = {}
    order: list[str] = []

    def _ingest(rows: list[dict]) -> None:
        for row in rows:
            if not isinstance(row, dict):
                continue
            data = dict(row)
            keys = _record_logic_keys(data)
            if not keys:
                # Fallback: synthetic key from content fingerprint
                raw = "|".join(
                    [
                        str(data.get("form_id") or ""),
                        str(data.get("created_at") or ""),
                        str(data.get("party_id") or ""),
                        str(data.get("plate_no") or ""),
                        str(int(data.get("id") or 0)),
                    ]
                )
                keys = [f"fb:{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:20]}"]
            existing_key = None
            for k in keys:
                if k in merged:
                    existing_key = k
                    break
            if existing_key is None:
                primary = keys[0]
                merged[primary] = data
                for k in keys[1:]:
                    merged[k] = data
                order.append(primary)
            else:
                cur = merged[existing_key]
                winner = _merge_record_nondestructive(cur, data)
                for k in list(merged.keys()):
                    if merged[k] is cur or k in keys or k == existing_key:
                        if k in keys or merged.get(k) is cur:
                            merged[k] = winner
                for k in keys:
                    merged[k] = winner
                # Keep canonical entry under first known key in order
                for ok in order:
                    if merged.get(ok) is cur:
                        merged[ok] = winner
                        break

    _ingest(local_rows)
    _ingest(remote_rows)
    seen: set[int] = set()
    out: list[dict] = []
    for ok in order:
        row = merged.get(ok)
        if not isinstance(row, dict):
            continue
        rid = id(row)
        if rid in seen:
            continue
        seen.add(rid)
        clean = dict(row)
        # Avoid forcing remote AUTOINCREMENT ids onto a different local timeline.
        clean.pop("id", None)
        out.append(clean)
    return out


def _pick_better_settings_row(a: dict | None, b: dict | None) -> dict | None:
    if not a:
        return dict(b) if isinstance(b, dict) else None
    if not b:
        return dict(a)
    score_a = (
        str(a.get("updated_at") or ""),
        _truthy_len(a.get("manager_sig_b64") or a.get("duty_sig_b64")),
        _truthy_len(a.get("manager_name") or a.get("officer_name") or a.get("duty_name")),
    )
    score_b = (
        str(b.get("updated_at") or ""),
        _truthy_len(b.get("manager_sig_b64") or b.get("duty_sig_b64")),
        _truthy_len(b.get("manager_name") or b.get("officer_name") or b.get("duty_name")),
    )
    return dict(b if score_b >= score_a else a)


def _vault_records_count(payload: dict | None) -> int:
    if not isinstance(payload, dict):
        return 0
    arch = payload.get("archive")
    if isinstance(arch, list):
        return len(arch)
    try:
        return int(payload.get("records_count") or 0)
    except Exception:
        return 0


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type=? AND name=? LIMIT 1",
        ("table", name),
    ).fetchone()
    return bool(row)


def _ensure_core_tables(conn: sqlite3.Connection) -> None:
    try:
        _ensure_archive_media(conn)
    except Exception:
        pass
    db_list = conn.execute("PRAGMA database_list").fetchall()
    main_file = str(db_list[0][2] or "") if db_list else ""
    abs_m = os.path.abspath(main_file) if main_file else ""
    if abs_m and abs_m in _TABLES_READY:
        return
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS shift_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            dept_name TEXT,
            officer_rank TEXT,
            officer_name TEXT,
            duty_rank TEXT,
            duty_name TEXT,
            default_gps TEXT
        );
        CREATE TABLE IF NOT EXISTS device_shifts (
            device_hash TEXT PRIMARY KEY,
            dept_name TEXT,
            officer_rank TEXT,
            officer_name TEXT,
            duty_rank TEXT,
            duty_name TEXT,
            default_gps TEXT,
            duty_sig_b64 TEXT
        );
        CREATE TABLE IF NOT EXISTS manager_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            manager_name TEXT,
            manager_title TEXT,
            manager_sig_b64 TEXT,
            auto_insert INTEGER DEFAULT 1,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_no TEXT,
            form_id TEXT,
            form_title TEXT,
            category TEXT,
            party_name TEXT,
            party_id TEXT,
            plate_no TEXT,
            gps_coords TEXT,
            created_at TEXT,
            fields_json TEXT,
            legal_text TEXT,
            citizen_stamp_b64 TEXT,
            citizen_auth_mode TEXT,
            officer_stamp_b64 TEXT,
            attachment_b64 TEXT,
            officer_full TEXT,
            duty_full TEXT,
            dept_name TEXT,
            verify_hash TEXT,
            officer_auth_mode TEXT,
            duty_auth_mode TEXT,
            duty_stamp_b64 TEXT,
            receiver_name TEXT,
            receiver_role TEXT,
            device_hash TEXT,
            signatures_json TEXT,
            archived_html TEXT
        );
        CREATE TABLE IF NOT EXISTS khafar_visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            visited_at TEXT NOT NULL,
            device_type TEXT NOT NULL,
            user_agent TEXT,
            session_token TEXT
        );
        CREATE TABLE IF NOT EXISTS khafar_doc_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_no TEXT NOT NULL UNIQUE,
            form_id TEXT,
            form_title TEXT,
            category TEXT,
            officer_name TEXT,
            created_at TEXT NOT NULL,
            has_signature INTEGER DEFAULT 0,
            has_stamp INTEGER DEFAULT 0,
            has_gps INTEGER DEFAULT 0,
            has_attachment INTEGER DEFAULT 0,
            is_complete INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS khafar_stats_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        """
    )
    conn.commit()
    if abs_m:
        _TABLES_READY.add(abs_m)


def merge_legacy_databases_into(unified_path: str) -> None:
    abs_u = os.path.abspath(unified_path)
    if abs_u in _MERGED_PATHS and os.path.exists(abs_u) and os.path.getsize(abs_u) > 0:
        return
    conn = None
    try:
        conn = db_connect(unified_path)
        _ensure_core_tables(conn)
        rec_n = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        visit_n = int(conn.execute("SELECT COUNT(*) FROM khafar_visits").fetchone()[0] or 0)
        ds_n = int(conn.execute("SELECT COUNT(*) FROM device_shifts").fetchone()[0] or 0)
        need_records = rec_n == 0
        need_visits = visit_n == 0
        if need_records or need_visits or ds_n == 0:
            for legacy in _legacy_db_candidates():
                if not legacy or not os.path.exists(legacy):
                    continue
                if os.path.abspath(legacy) == abs_u:
                    continue
                try:
                    conn.execute("ATTACH DATABASE ? AS legacy", (legacy,))
                    for tbl, cond in (
                        ("records", need_records),
                        ("device_shifts", True),
                        ("shift_settings", conn.execute("SELECT COUNT(*) FROM shift_settings").fetchone()[0] == 0),
                        ("manager_settings", conn.execute("SELECT COUNT(*) FROM manager_settings").fetchone()[0] == 0),
                        ("khafar_visits", need_visits),
                        ("khafar_doc_events", True),
                        ("khafar_stats_meta", True),
                    ):
                        if not cond:
                            continue
                        has_t = conn.execute(
                            "SELECT 1 FROM legacy.sqlite_master WHERE type=? AND name=? LIMIT 1",
                            ("table", tbl),
                        ).fetchone()
                        if has_t:
                            cols = [r[1] for r in conn.execute(f"PRAGMA legacy.table_info({tbl})").fetchall()]
                            if cols:
                                csv_c = ", ".join(cols)
                                conn.execute(f"INSERT OR IGNORE INTO {tbl} ({csv_c}) SELECT {csv_c} FROM legacy.{tbl}")
                    conn.commit()
                    conn.execute("DETACH DATABASE legacy")
                except Exception:
                    _ARCHIVE_LOG.warning("archive legacy db merge attach failed", exc_info=True)
                    try:
                        conn.execute("DETACH DATABASE legacy")
                    except Exception:
                        pass
        _MERGED_PATHS.add(abs_u)
    except Exception:
        _ARCHIVE_LOG.warning("archive legacy db merge failed", exc_info=True)
    finally:
        if conn is not None:
            conn.close()


def _compute_digests(db_path: str) -> tuple[str, str, int]:
    if not os.path.exists(db_path):
        return "empty", "empty", 0
    conn = None
    try:
        conn = db_connect(db_path)
        _ensure_core_tables(conn)
        ch = hashlib.sha256()
        recs = conn.execute(
            "SELECT id, doc_no, form_id, party_name, party_id, plate_no, created_at, verify_hash, "
            "fields_json, length(legal_text), length(citizen_stamp_b64), length(officer_stamp_b64), "
            "length(attachment_b64), length(duty_stamp_b64), length(signatures_json), "
            "length(archived_html), substr(archived_html, -48) FROM records ORDER BY id"
        ).fetchall()
        ch.update(repr(recs).encode("utf-8"))
        mgr = conn.execute(
            "SELECT manager_name, manager_title, auto_insert, length(manager_sig_b64) FROM manager_settings ORDER BY id"
        ).fetchall()
        ch.update(repr(mgr).encode("utf-8"))
        ss = conn.execute(
            "SELECT dept_name, officer_rank, officer_name, duty_rank, duty_name FROM shift_settings ORDER BY id"
        ).fetchall()
        ch.update(repr(ss).encode("utf-8"))
        ds = conn.execute(
            "SELECT device_hash, dept_name, officer_rank, officer_name, duty_rank, duty_name, length(duty_sig_b64) FROM device_shifts ORDER BY device_hash"
        ).fetchall()
        ch.update(repr(ds).encode("utf-8"))
        ev = conn.execute("SELECT COUNT(*), MAX(id) FROM khafar_doc_events").fetchone()
        ch.update(repr(ev).encode("utf-8"))

        ah = hashlib.sha256()
        vc = conn.execute("SELECT COUNT(*), MAX(id) FROM khafar_visits").fetchone()
        gps = conn.execute("SELECT device_hash, default_gps FROM device_shifts ORDER BY device_hash").fetchall()
        mt = conn.execute("SELECT key, value FROM khafar_stats_meta ORDER BY key").fetchall()
        ah.update(repr((vc, gps, mt)).encode("utf-8"))
        return ch.hexdigest(), ah.hexdigest(), len(recs)
    except Exception:
        return "", "", 0
    finally:
        if conn is not None:
            conn.close()


def _dump_table(conn: sqlite3.Connection, table: str) -> list[dict]:
    if not _table_exists(conn, table):
        return []
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]


def _export_device_shifts_without_signatures(conn: sqlite3.Connection) -> list[dict]:
    """أسماء المناوبة تُزامن، وصورة توقيع الفرد تبقى على جهازه ولا تُرفع للخزنة."""
    rows = _dump_table(conn, "device_shifts")
    for row in rows:
        if isinstance(row, dict):
            row["duty_sig_b64"] = ""
    return rows


def _history_recovery_path() -> str:
    return os.path.join(_APP_DIR, _HISTORY_RECOVERY_FILE)


def load_history_recovery_payload() -> dict | None:
    """Load the gzipped archive recovered from khafar-data-vault git history."""
    path = _history_recovery_path()
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return None
    try:
        raw = gzip.decompress(open(path, "rb").read())
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def apply_history_recovery_seed(db_path: str | None = None, *, force: bool = False) -> dict:
    """Union-merge historically recovered records into the live DB (never shrinks)."""
    global _HISTORY_RECOVERY_APPLIED
    path = str(db_path or get_unified_db_path())
    out = {"ok": False, "merged": 0, "reason": "", "docs": []}
    if _HISTORY_RECOVERY_APPLIED and not force:
        out["reason"] = "already_applied"
        return out
    payload = load_history_recovery_payload()
    if not payload:
        out["reason"] = "no_seed"
        _HISTORY_RECOVERY_APPLIED = True
        return out
    arch = payload.get("archive") or []
    if not isinstance(arch, list) or not arch:
        out["reason"] = "empty_seed"
        _HISTORY_RECOVERY_APPLIED = True
        return out
    before = 0
    local_deleted: list[dict[str, str]] = []
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        _ensure_deleted_ids(conn)
        before = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        local_deleted = _deleted_items_from_conn(conn)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    seed_deleted = payload.get("deleted_ids") if isinstance(payload.get("deleted_ids"), list) else []
    deleted_ids = list(local_deleted) + [item for item in seed_deleted if isinstance(item, dict)]
    ok = import_vault_state(
        {"archive": arch, "deleted_ids": deleted_ids},
        path,
        replace_if_remote_ahead=False,
    )
    after = before
    conn2 = None
    try:
        conn2 = db_connect(path)
        after = int(conn2.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
    finally:
        if conn2 is not None:
            try:
                conn2.close()
            except Exception:
                pass
    docs = []
    for row in arch:
        if isinstance(row, dict):
            doc = str(row.get("doc_no") or "").strip()
            if doc:
                docs.append(doc)
    out.update(
        {
            "ok": bool(ok),
            "merged": max(0, after - before),
            "before": before,
            "after": after,
            "seed_rows": len(arch),
            "docs": docs,
            "reason": "merged" if ok else "import_failed",
        }
    )
    if ok:
        _HISTORY_RECOVERY_APPLIED = True
        checkpoint_wal(path)
    try:
        del payload
        del arch
    except Exception:
        pass
    _gc_now()
    return out


def export_vault_state(db_path: str | None = None) -> dict:
    path = str(db_path or get_unified_db_path())
    # Ensure committed WAL frames are visible and durable before dumping rows.
    checkpoint_wal(path)
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        tak = _dump_takmeel_sidecar()
        archive = _dump_table(conn, "records")
        for row in archive:
            try:
                hydrate_record_media(conn, row)
            except Exception:
                pass
        deleted_ids = _deleted_items_from_conn(conn)
        deleted_index = _deleted_index_from_conn(conn)
        archive = _filter_live_rows(archive, deleted_index)
        return {
            "version": 2,
            "exported_at": _now_label(),
            "deleted_ids": deleted_ids,
            "archive": archive,
            "shift_settings": _dump_table(conn, "shift_settings"),
            "device_shifts": _export_device_shifts_without_signatures(conn),
            "manager_settings": _dump_table(conn, "manager_settings"),
            "khafar_visits": _dump_table(conn, "khafar_visits"),
            "khafar_doc_events": _dump_table(conn, "khafar_doc_events"),
            "khafar_stats_meta": _dump_table(conn, "khafar_stats_meta"),
            "takmeel": tak,
            "takmeel_daily_summary": tak.get("daily_summary") or [],
            "takmeel_accidents_daily": tak.get("accidents_daily") or [],
            "takmeel_violations_daily": tak.get("violations_daily") or [],
            "takmeel_injured_cases": tak.get("injured_cases") or [],
            "takmeel_monthly_meta": tak.get("monthly_meta") or [],
        }
    finally:
        if conn is not None:
            conn.close()


def _upsert_rows(conn: sqlite3.Connection, table: str, rows: list[dict], pk: str | None = None) -> None:
    if not rows:
        return
    _ensure_core_tables(conn)
    existing_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = {k: v for k, v in row.items() if k in existing_cols}
        if not data:
            continue
        cols = list(data.keys())
        ph = ", ".join(["?"] * len(cols))
        csv_c = ", ".join(cols)
        if pk and pk in data:
            conn.execute(f"INSERT OR REPLACE INTO {table} ({csv_c}) VALUES ({ph})", [data[c] for c in cols])
        else:
            conn.execute(f"INSERT OR IGNORE INTO {table} ({csv_c}) VALUES ({ph})", [data[c] for c in cols])


def _upsert_records_smart(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """Insert/update archive rows keyed by doc_no / verify_hash (not raw id)."""
    if not rows:
        return 0
    _ensure_core_tables(conn)
    existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
    deleted_index = _deleted_index_from_conn(conn)
    changed = 0
    for row in rows:
        if _row_is_deleted(row, deleted_index):
            continue
        if not isinstance(row, dict):
            continue
        data = {k: v for k, v in row.items() if k in existing_cols and k != "id"}
        if not data:
            continue
        existing = None
        existing_cur = None
        in_keys = set(_record_logic_keys(data))
        prev_factory = conn.row_factory
        conn.row_factory = sqlite3.Row
        try:
            for cand in conn.execute("SELECT * FROM records"):
                item = dict(cand)
                if in_keys & set(_record_logic_keys(item)):
                    existing_cur = conn.execute("SELECT * FROM records WHERE id=?", (int(item.get("id") or 0),))
                    existing = existing_cur.fetchone(); break
        finally:
            conn.row_factory = prev_factory
        if existing is not None and existing_cur is not None:
            colnames = [d[0] for d in (existing_cur.description or [])]
            cur = dict(zip(colnames, existing))
            cur["_media_weight"] = _media_weight(conn, int(cur.get("id") or 0))
            merged_row = _merge_record_nondestructive(cur, data)
            winner = {
                key: merged_row.get(key)
                for key in data.keys()
                if key in existing_cols and key != "id"
            }
            if not winner:
                continue
            if (
                _fields_json_blank(winner.get("fields_json"))
                and not _fields_json_blank(cur.get("fields_json"))
                and not str(winner.get("form_title") or cur.get("form_title") or "").strip()
                and not str(winner.get("legal_text") or cur.get("legal_text") or "").strip()
            ):
                winner["fields_json"] = cur.get("fields_json")
            sets = ", ".join(f"{c}=?" for c in winner.keys())
            conn.execute(
                f"UPDATE records SET {sets} WHERE id=?",
                list(winner.values()) + [cur["id"]],
            )
            changed += 1
        else:
            cols = list(data.keys())
            ph = ", ".join(["?"] * len(cols))
            csv_c = ", ".join(cols)
            conn.execute(f"INSERT INTO records ({csv_c}) VALUES ({ph})", [data[c] for c in cols])
            changed += 1
    return changed


def _merge_device_shifts(conn: sqlite3.Connection, rows: list[dict]) -> None:
    if not rows:
        return
    _ensure_core_tables(conn)
    existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(device_shifts)").fetchall()}
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = {k: v for k, v in row.items() if k in existing_cols}
        dh = str(data.get("device_hash") or "").strip()
        if not dh:
            continue
        cur_ex = conn.execute("SELECT * FROM device_shifts WHERE device_hash=?", (dh,))
        cur = cur_ex.fetchone()
        data.pop("duty_sig_b64", None)
        if cur is None:
            cols = list(data.keys())
            conn.execute(
                f"INSERT INTO device_shifts ({', '.join(cols)}) VALUES ({', '.join(['?']*len(cols))})",
                [data[c] for c in cols],
            )
            continue
        colnames = [d[0] for d in (cur_ex.description or [])]
        local = dict(zip(colnames, cur))
        better = _pick_better_settings_row(local, data) or data
        better = dict(better)
        better.pop("duty_sig_b64", None)
        if _truthy_len(data.get("default_gps")) > _truthy_len(local.get("default_gps")):
            better = dict(better)
            better["default_gps"] = data.get("default_gps")
        cols = [c for c in better.keys() if c in existing_cols and c != "device_hash"]
        if not cols:
            continue
        sets = ", ".join(f"{c}=?" for c in cols)
        conn.execute(
            f"UPDATE device_shifts SET {sets} WHERE device_hash=?",
            [better[c] for c in cols] + [dh],
        )


def _merge_kv_table(conn: sqlite3.Connection, table: str, rows: list[dict], pk: str) -> None:
    if not rows:
        return
    _ensure_core_tables(conn)
    existing_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = {k: v for k, v in row.items() if k in existing_cols}
        if pk not in data:
            continue
        cur_ex = conn.execute(f"SELECT * FROM {table} WHERE {pk}=?", (data[pk],))
        cur = cur_ex.fetchone()
        if cur is None:
            cols = list(data.keys())
            conn.execute(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['?']*len(cols))})",
                [data[c] for c in cols],
            )
            continue
        colnames = [d[0] for d in (cur_ex.description or [])]
        local = dict(zip(colnames, cur))
        # Prefer longer / newer values; never blank out a populated local field with empty remote.
        merged = dict(local)
        for k, v in data.items():
            if k == pk:
                continue
            lv = local.get(k)
            if _truthy_len(v) > _truthy_len(lv):
                merged[k] = v
            elif str(data.get("updated_at") or "") > str(local.get("updated_at") or "") and _truthy_len(v) > 0:
                merged[k] = v
        cols = [c for c in merged.keys() if c != pk]
        if not cols:
            continue
        sets = ", ".join(f"{c}=?" for c in cols)
        conn.execute(
            f"UPDATE {table} SET {sets} WHERE {pk}=?",
            [merged[c] for c in cols] + [data[pk]],
        )


def import_vault_state(payload: dict, db_path: str | None = None, *, replace_if_remote_ahead: bool = True) -> bool:
    if not isinstance(payload, dict):
        return False
    path = str(db_path or get_unified_db_path())
    conn = None
    try:
        checkpoint_wal(path)
        conn = db_connect(path)
        _ensure_core_tables(conn)
        absorb_deleted_items(conn, payload.get("deleted_ids") or [])
        deleted_index = _deleted_index_from_conn(conn)
        local_arch = _filter_live_rows(_dump_table(conn, "records"), deleted_index)
        remote_arch = payload.get("archive") or []
        if not isinstance(remote_arch, list):
            remote_arch = []
        remote_arch = _filter_live_rows(remote_arch, deleted_index)
        remote_n = len(remote_arch)
        local_n = len(local_arch)
        merged_rows = _merge_record_lists(local_arch, remote_arch)
        # If cloud is strictly ahead/richer, seed from merged union (never shrink).
        if replace_if_remote_ahead and remote_n > local_n and len(merged_rows) >= remote_n:
            pass  # merged_rows already covers both sides
        _upsert_records_smart(conn, merged_rows)
        purge_tombstoned_records(conn)

        # Singleton settings: keep the richer side.
        for tbl, key in (("shift_settings", "id"), ("manager_settings", "id")):
            remote_rows = payload.get(tbl) or []
            local_rows = _dump_table(conn, tbl)
            local_one = local_rows[0] if local_rows else None
            remote_one = remote_rows[0] if remote_rows else None
            better = _pick_better_settings_row(local_one, remote_one)
            if better:
                better = dict(better)
                better["id"] = 1
                _upsert_rows(conn, tbl, [better], pk="id")

        _merge_device_shifts(conn, payload.get("device_shifts") or [])
        _merge_kv_table(conn, "khafar_stats_meta", payload.get("khafar_stats_meta") or [], "key")
        _upsert_rows(conn, "khafar_doc_events", payload.get("khafar_doc_events") or [], pk="doc_no")
        # Visits: additive only
        _upsert_rows(conn, "khafar_visits", payload.get("khafar_visits") or [], pk="id")
        conn.commit()
        checkpoint_wal(path)

        tak_payload = payload.get("takmeel") if isinstance(payload.get("takmeel"), dict) else {
            "daily_summary": payload.get("takmeel_daily_summary") or [],
            "accidents_daily": payload.get("takmeel_accidents_daily") or [],
            "violations_daily": payload.get("takmeel_violations_daily") or [],
            "injured_cases": payload.get("takmeel_injured_cases") or [],
            "monthly_meta": payload.get("takmeel_monthly_meta") or [],
        }
        _import_takmeel_sidecar(tak_payload)
        return True
    except Exception:
        _ARCHIVE_LOG.exception("archive vault import failed")
        return False
    finally:
        if conn is not None:
            conn.close()


def _github_api(
    method: str,
    url: str,
    token: str,
    body: dict | None = None,
    *,
    timeout: float = _NET_TIMEOUT,
    extra_headers: dict | None = None,
) -> tuple[int, Any]:
    code, payload, _headers = _github_api_ex(
        method,
        url,
        token,
        body,
        timeout=timeout,
        extra_headers=extra_headers,
    )
    return code, payload


def _github_api_ex(
    method: str,
    url: str,
    token: str,
    body: dict | None = None,
    *,
    timeout: float = _NET_TIMEOUT,
    extra_headers: dict | None = None,
) -> tuple[int, Any, dict]:
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "khafar-cloud-vault",
    }
    if extra_headers:
        headers.update({str(k): str(v) for k, v in extra_headers.items() if v})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=float(timeout or _NET_TIMEOUT)) as resp:
            raw = resp.read().decode("utf-8")
            resp_headers = {str(k): str(v) for k, v in dict(resp.headers or {}).items()}
            return int(resp.status), (json.loads(raw) if raw else {}), resp_headers
    except urllib.error.HTTPError as exc:
        resp_headers = {}
        try:
            resp_headers = {str(k): str(v) for k, v in dict(exc.headers or {}).items()}
        except Exception:
            resp_headers = {}
        if int(exc.code) == 304:
            return 304, {}, resp_headers
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            payload = json.loads(raw) if raw else {"message": str(exc)}
        except Exception:
            payload = {"message": raw or str(exc)}
        return int(exc.code), payload, resp_headers
    except Exception as exc:
        return 0, {"message": str(exc)}, {}


def _ensure_vault_repo(cfg: dict) -> str:
    """Return empty string on success, else an error message."""
    repo = cfg["repo"]
    token = cfg["token"]
    rc, _ = _github_api("GET", f"https://api.github.com/repos/{repo}", token)
    if rc == 200:
        return ""
    if rc == 404:
        rn = repo.split("/")[-1]
        cc, _ = _github_api(
            "POST",
            "https://api.github.com/user/repos",
            token,
            {"name": rn, "private": True, "auto_init": True},
        )
        if cc not in (200, 201):
            return f"Repo {repo} missing (404)"
        return ""
    return f"Repo HTTP {rc}"


def _get_branch_head(cfg: dict, branch: str = "main") -> tuple[str | None, str | None, str]:
    """Return (commit_sha, tree_sha, err)."""
    repo = cfg["repo"]
    token = cfg["token"]
    err0 = _ensure_vault_repo(cfg)
    if err0:
        return None, None, err0
    code, ref = _github_api("GET", f"https://api.github.com/repos/{repo}/git/ref/heads/{branch}", token)
    if code != 200 or not isinstance(ref, dict):
        # Empty / just-created repo may need a moment; try default branch tip via commits.
        c2, commits = _github_api("GET", f"https://api.github.com/repos/{repo}/commits?per_page=1", token)
        if c2 == 200 and isinstance(commits, list) and commits:
            commit_sha = str((commits[0] or {}).get("sha") or "") or None
            if not commit_sha:
                return None, None, f"ref HTTP {code}"
        else:
            return None, None, f"ref HTTP {code}: {(ref or {}).get('message') if isinstance(ref, dict) else code}"
    else:
        commit_sha = str(((ref.get("object") or {}) if isinstance(ref, dict) else {}).get("sha") or "") or None
    if not commit_sha:
        return None, None, "empty_commit"
    cc, commit = _github_api("GET", f"https://api.github.com/repos/{repo}/git/commits/{commit_sha}", token)
    if cc != 200 or not isinstance(commit, dict):
        return commit_sha, None, f"commit HTTP {cc}"
    tree_sha = str(((commit.get("tree") or {}) if isinstance(commit, dict) else {}).get("sha") or "") or None
    return commit_sha, tree_sha, ""


def _decode_blob_payload(bp: dict) -> bytes | None:
    if not isinstance(bp, dict):
        return None
    enc = str(bp.get("encoding") or "")
    content = bp.get("content")
    if enc == "base64" or (isinstance(content, str) and content):
        cb64 = "".join(str(content or "").split())
        if not cb64:
            return None
        try:
            return base64.b64decode(cb64)
        except Exception:
            return None
    return None


def _fetch_blob_bytes(cfg: dict, blob_sha: str) -> tuple[bytes | None, str]:
    """Read any blob by SHA via Git Blobs API (never Contents API for large files)."""
    if not blob_sha:
        return None, "empty_sha"
    repo = cfg["repo"]
    token = cfg["token"]
    bc, bp = _github_api(
        "GET",
        f"https://api.github.com/repos/{repo}/git/blobs/{blob_sha}",
        token,
        timeout=_NET_TIMEOUT,
    )
    if bc != 200 or not isinstance(bp, dict):
        msg = (bp or {}).get("message") if isinstance(bp, dict) else f"HTTP {bc}"
        return None, f"Blob HTTP {bc}: {msg}"
    raw = _decode_blob_payload(bp)
    # Drop API payload ASAP — base64 content doubles RAM while both live.
    try:
        if isinstance(bp, dict):
            bp.pop("content", None)
    except Exception:
        pass
    del bp
    if raw is None:
        return None, "empty_blob"
    return raw, ""


def _fetch_blob_to_file(cfg: dict, blob_sha: str, out_path: str, *, append: bool = False) -> tuple[int, str]:
    """Decode one Git blob and write/append bytes to disk. Returns (bytes_written, err)."""
    raw, err = _fetch_blob_bytes(cfg, blob_sha)
    if err or raw is None:
        return 0, err or "empty_blob"
    try:
        with open(out_path, "ab" if append else "wb") as fh:
            fh.write(raw)
        n = len(raw)
    except Exception as exc:
        return 0, f"write:{exc}"
    finally:
        del raw
        _gc_now()
    return n, ""


def _find_tree_entry_sha(cfg: dict, path: str, tree_sha: str | None = None) -> tuple[str | None, str]:
    """Locate a path in the *latest* git tree tip only (no commit-history walk)."""
    repo = cfg["repo"]
    token = cfg["token"]
    tsha = tree_sha
    if not tsha:
        _csha, tsha, err = _get_branch_head(cfg)
        if err or not tsha:
            return None, err or "no_tree"
    code, tree = _github_api(
        "GET",
        f"https://api.github.com/repos/{repo}/git/trees/{tsha}?recursive=1",
        token,
        timeout=_NET_TIMEOUT,
    )
    if code != 200 or not isinstance(tree, dict):
        return None, f"tree HTTP {code}"
    want = str(path).lstrip("/")
    found = None
    for ent in tree.get("tree") or []:
        if isinstance(ent, dict) and str(ent.get("path") or "") == want and ent.get("type") == "blob":
            found = (str(ent.get("sha") or "") or None)
            break
    # Free recursive tree payload before returning.
    try:
        if isinstance(tree, dict):
            tree.pop("tree", None)
    except Exception:
        pass
    del tree
    _gc_now()
    return found, ""


def _create_blob(cfg: dict, raw: bytes) -> tuple[str | None, str]:
    repo = cfg["repo"]
    token = cfg["token"]
    b64 = base64.b64encode(raw).decode("ascii")
    body = {"content": b64, "encoding": "base64"}
    del b64
    code, payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/blobs",
        token,
        body,
        timeout=_NET_TIMEOUT,
    )
    del body
    if code not in (200, 201) or not isinstance(payload, dict):
        msg = (payload or {}).get("message") if isinstance(payload, dict) else f"HTTP {code}"
        return None, f"blob create {code}: {msg}"
    sha = str(payload.get("sha") or "") or None
    if not sha:
        return None, "blob create: empty sha"
    return sha, ""


def _git_blob_sha1(body: bytes) -> str:
    raw = body if isinstance(body, (bytes, bytearray)) else bytes(body or b"")
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def _blob_sha_for_upload(cfg: dict, body: bytes, rel: str) -> tuple[str | None, str]:
    """يعيد بصمة الشجرة إن طابقت المحتوى، وإلا ينشئ blob جديداً."""
    digest = _git_blob_sha1(body)
    cached = ""
    try:
        cached = str(_cached_shard_tree(cfg).get(str(rel or "")) or "")
    except Exception:
        cached = ""
    if cached and cached == digest:
        return digest, ""
    return _create_blob(cfg, body)


def _fetch_remote_archive_for_sync(cfg: dict) -> tuple[dict | None, bool]:
    """يسحب فهرس الشهور النصي، ويضم الملف القديم مرة واحدة فقط قبل covers_legacy."""
    index = None
    try:
        index = _load_shard_index(cfg)
    except Exception:
        index = None
    covers = bool(isinstance(index, dict) and index.get("covers_legacy"))
    shard_state = None
    try:
        shard_state, _shard_index = _fetch_monthly_text_shards(cfg)
    except Exception:
        shard_state = None
    legacy = None
    if (not covers) and not (shard_state and isinstance(shard_state.get("archive"), list) and shard_state.get("archive")):
        try:
            legacy, _sha = _fetch_vault_file(cfg)
        except Exception:
            legacy = None
    archives: list[dict] = []
    if shard_state and isinstance(shard_state.get("archive"), list):
        archives.append(shard_state)
    if (not covers) and legacy and isinstance(legacy.get("archive"), list):
        archives.append(legacy)
    if not archives:
        return None, covers
    data = dict(archives[0])
    merged_arch: list[dict] = []
    for piece in archives:
        merged_arch = _merge_record_lists(merged_arch, piece.get("archive") or [])
        for key, val in piece.items():
            if key == "archive":
                continue
            if val and not data.get(key):
                data[key] = val
    data["archive"] = merged_arch
    deleted_acc: list = []
    for piece in archives:
        extra = piece.get("deleted_ids") if isinstance(piece, dict) else None
        if isinstance(extra, list):
            deleted_acc.extend(extra)
    if deleted_acc:
        data["deleted_ids"] = deleted_acc
    return data, covers


def _chunk_bytes(data: bytes, chunk_max: int = _CHUNK_MAX) -> list[bytes]:
    if not data:
        return [b""]
    size = max(1, int(chunk_max or _CHUNK_MAX))
    return [data[i : i + size] for i in range(0, len(data), size)]


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            buf = fh.read(1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _gzip_file_to_path(src_path: str, gz_path: str, *, compresslevel: int = 9) -> int:
    """Stream-gzip src_path → gz_path. Returns gzip size."""
    with open(src_path, "rb") as src, gzip.open(gz_path, "wb", compresslevel=compresslevel) as dst:
        while True:
            buf = src.read(1024 * 1024)
            if not buf:
                break
            dst.write(buf)
    return int(os.path.getsize(gz_path))


def _gzip_chunk_payload(raw_bytes: bytes) -> tuple[list[bytes], dict[str, Any]]:
    """gzip(level=9) then split into ≤614400-byte parts via tempfile (test/compat helper)."""
    fd_raw, raw_path = tempfile.mkstemp(prefix="khafar_vault_raw_")
    fd_gz, gz_path = tempfile.mkstemp(prefix="khafar_vault_gz_")
    os.close(fd_raw)
    os.close(fd_gz)
    parts: list[bytes] = []
    try:
        with open(raw_path, "wb") as fh:
            fh.write(raw_bytes)
        digest = _sha256_file(raw_path)
        gz_size = _gzip_file_to_path(raw_path, gz_path, compresslevel=9)
        with open(gz_path, "rb") as fh:
            while True:
                part = fh.read(_CHUNK_MAX)
                if not part:
                    break
                parts.append(part)
        meta = {
            "chunk_count": len(parts),
            "total_size": len(raw_bytes),
            "gzip_size": gz_size,
            "sha256": digest,
            "encoding": "gzip",
            "compresslevel": 9,
            "chunk_max": _CHUNK_MAX,
        }
        return parts, meta
    finally:
        _unlink_quiet(raw_path, gz_path)
        _gc_now()


def _reassemble_gzip_chunks(parts: list[bytes], expected_sha256: str) -> tuple[bytes | None, str]:
    """Compat helper for tests — prefer disk path APIs in production restore."""
    fd, gz_path = tempfile.mkstemp(prefix="khafar_vault_reasm_")
    os.close(fd)
    try:
        with open(gz_path, "wb") as fh:
            for part in parts:
                fh.write(part)
        fd2, raw_path = tempfile.mkstemp(prefix="khafar_vault_raw_out_")
        os.close(fd2)
        try:
            with gzip.open(gz_path, "rb") as src, open(raw_path, "wb") as dst:
                while True:
                    buf = src.read(1024 * 1024)
                    if not buf:
                        break
                    dst.write(buf)
            got = _sha256_file(raw_path)
            if expected_sha256 and got != str(expected_sha256).lower() and got != str(expected_sha256):
                return None, f"sha256_mismatch:{got}"
            with open(raw_path, "rb") as fh:
                return fh.read(), ""
        finally:
            _unlink_quiet(raw_path)
    except Exception as exc:
        return None, f"gunzip:{exc}"
    finally:
        _unlink_quiet(gz_path)
        _gc_now()


def _decode_vault_payload_bytes(raw: bytes) -> dict | None:
    """Decode legacy or plain vault JSON bytes into a state dict."""
    if not raw:
        return None
    try:
        data: Any
        if raw[:2] == bytes([31, 139]):
            data = json.loads(gzip.decompress(raw).decode("utf-8"))
        else:
            data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict) and data.get("gz"):
            unz = gzip.decompress(base64.b64decode(str(data["gz"])))
            data = json.loads(unz.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _fetch_manifest(cfg: dict, tree_sha: str | None = None) -> tuple[dict | None, str | None, str]:
    """Return (manifest_dict, manifest_blob_sha, err)."""
    sha, err = _find_tree_entry_sha(cfg, _MANIFEST_FILE, tree_sha)
    if err:
        return None, None, err
    if not sha:
        return None, None, ""
    raw, berr = _fetch_blob_bytes(cfg, sha)
    if berr or raw is None:
        return None, sha, berr or "empty_manifest"
    try:
        man = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        return None, sha, f"manifest_json:{exc}"
    if not isinstance(man, dict):
        return None, sha, "manifest_not_object"
    return man, sha, ""


def _state_from_sqlite_db_path(db_path: str) -> tuple[dict | None, str]:
    """Export vault state from a SQLite file on disk (no second in-memory .db copy)."""
    try:
        if not db_path or not os.path.exists(db_path):
            return None, "missing_db"
        with open(db_path, "rb") as fh:
            head = fh.read(16)
        if not head.startswith(b"SQLite format 3"):
            return None, "not_sqlite"
        checkpoint_wal(db_path)
        return export_vault_state(db_path), ""
    except Exception as exc:
        return None, f"sqlite_export:{exc}"


def _state_from_sqlite_db_bytes(db_bytes: bytes) -> tuple[dict | None, str]:
    """Compat: write bytes to tempfile then export (prefer path-based restore)."""
    raw = bytes(db_bytes or b"")
    if not raw.startswith(b"SQLite format 3"):
        return None, "not_sqlite"
    fd, tmp = tempfile.mkstemp(prefix="khafar_vault_chunk_db_", suffix=".db")
    os.close(fd)
    try:
        with open(tmp, "wb") as fh:
            fh.write(raw)
        del raw
        _gc_now()
        return _state_from_sqlite_db_path(tmp)
    except Exception as exc:
        return None, f"sqlite_export:{exc}"
    finally:
        _unlink_quiet(tmp, tmp + "-wal", tmp + "-shm")
        _gc_now()


def _fetch_chunked_vault(cfg: dict, manifest: dict, tree_sha: str | None = None) -> tuple[dict | None, str]:
    """Assemble latest gzip chunks via Blobs → tempfile (no multi-copy RAM stacks)."""
    chunks_meta = manifest.get("chunks") or []
    n = int(manifest.get("chunk_count") or len(chunks_meta) or 0)
    if n <= 0:
        return None, "manifest_empty_chunks"

    tmp_dir = tempfile.mkdtemp(prefix="khafar_vault_fetch_")
    gz_path = os.path.join(tmp_dir, "payload.gz")
    raw_path = os.path.join(tmp_dir, "payload.bin")
    db_tmp = os.path.join(tmp_dir, "payload.db")

    try:
        # Append each chunk to a single gzip file on disk — never keep parts[] in RAM.
        for i in range(n):
            ent = chunks_meta[i] if i < len(chunks_meta) and isinstance(chunks_meta[i], dict) else {}
            blob_sha = str(ent.get("sha") or "")
            path = str(ent.get("path") or f"{_CHUNK_DIR}/part_{i:04d}.bin")
            if not blob_sha:
                blob_sha, ferr = _find_tree_entry_sha(cfg, path, tree_sha)
                if ferr or not blob_sha:
                    return None, f"chunk_{i}_missing:{ferr}"
            written, berr = _fetch_blob_to_file(cfg, blob_sha, gz_path, append=(i > 0))
            if berr or written <= 0:
                return None, f"chunk_{i}:{berr or 'empty'}"

        try:
            with gzip.open(gz_path, "rb") as src, open(raw_path, "wb") as dst:
                while True:
                    buf = src.read(1024 * 1024)
                    if not buf:
                        break
                    dst.write(buf)
        except Exception as exc:
            return None, f"gunzip:{exc}"
        _unlink_quiet(gz_path)
        _gc_now()

        expect = str(manifest.get("sha256") or "")
        if expect:
            got = _sha256_file(raw_path)
            if got != expect.lower() and got != expect:
                return None, f"sha256_mismatch:{got}"

        payload_kind = str(manifest.get("payload_kind") or "").strip().lower()
        with open(raw_path, "rb") as fh:
            head = fh.read(16)

        if payload_kind in ("sqlite_db", "db", "sqlite") or head.startswith(b"SQLite format 3"):
            os.replace(raw_path, db_tmp)
            data, derr = _state_from_sqlite_db_path(db_tmp)
            if derr or not isinstance(data, dict):
                return None, derr or "sqlite_state_failed"
            return data, ""

        # JSON vault state — load once from disk.
        with open(raw_path, "rb") as fh:
            raw_payload = fh.read()
        _unlink_quiet(raw_path)
        _gc_now()

        data = _decode_vault_payload_bytes(raw_payload)
        if not isinstance(data, dict):
            try:
                data = json.loads(raw_payload.decode("utf-8"))
            except Exception as exc:
                del raw_payload
                _gc_now()
                return None, f"state_json:{exc}"
        del raw_payload
        _gc_now()
        if not isinstance(data, dict):
            return None, "state_not_object"
        return data, ""
    except Exception as exc:
        return None, f"chunk_fetch:{exc}"
    finally:
        try:
            import shutil

            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass
        _gc_now()


def _fetch_legacy_vault_file(cfg: dict, tree_sha: str | None = None) -> tuple[dict | None, str | None, str]:
    """Pull legacy single-file vault (63-record era) via Git Tree + Blobs API by sha."""
    sha, err = _find_tree_entry_sha(cfg, _VAULT_FILE, tree_sha)
    if err:
        return None, None, err
    if not sha:
        return None, None, ""
    raw, berr = _fetch_blob_bytes(cfg, sha)
    if berr or raw is None:
        return None, sha, berr or "empty_legacy"
    data = _decode_vault_payload_bytes(raw)
    if not isinstance(data, dict):
        return None, sha, "legacy_decode"
    return data, sha, ""


def _get_remote_file_sha(cfg: dict) -> tuple[str | None, str]:
    """Compatibility helper: prefer manifest tip, else legacy vault blob sha."""
    _csha, tree_sha, err = _get_branch_head(cfg)
    if err:
        return None, err
    man_sha, merr = _find_tree_entry_sha(cfg, _MANIFEST_FILE, tree_sha)
    if merr:
        return None, merr
    if man_sha:
        return man_sha, ""
    leg_sha, lerr = _find_tree_entry_sha(cfg, _VAULT_FILE, tree_sha)
    if lerr:
        return None, lerr
    return leg_sha, ""


def _fetch_vault_file(cfg: dict) -> tuple[dict | None, str | None]:
    """Restore path: manifest+chunks (Blobs) if present, else legacy single file (Tree+Blobs)."""
    global _FETCH_ERR, _LAST_REMOTE_SHA, _LAST_MANIFEST
    _FETCH_ERR = ""
    started = time.time()
    try:
        _csha, tree_sha, err = _get_branch_head(cfg)
        if err:
            _FETCH_ERR = err
            return None, None
        if (time.time() - started) > 20.0:
            _FETCH_ERR = "fetch_budget_exceeded"
            return None, None
        man, man_sha, merr = _fetch_manifest(cfg, tree_sha)
        if merr and man is None and man_sha:
            _FETCH_ERR = merr
            return None, man_sha
        if isinstance(man, dict) and int(man.get("chunk_count") or 0) > 0:
            _LAST_MANIFEST = dict(man)
            _LAST_REMOTE_SHA = man_sha
            # Prefer JSON vault payloads; sqlite_db snapshots are legacy-only and optional.
            data, derr = _fetch_chunked_vault(cfg, man, tree_sha)
            if derr:
                _FETCH_ERR = derr
                return None, man_sha
            return data, man_sha
        # Legacy 63-record single-file vault.
        data, leg_sha, lerr = _fetch_legacy_vault_file(cfg, tree_sha)
        if lerr and not data:
            _FETCH_ERR = lerr
            return None, leg_sha
        if leg_sha:
            _LAST_REMOTE_SHA = leg_sha
        return data, leg_sha
    except Exception as exc:
        _FETCH_ERR = f"fetch_guard:{exc}"
        return None, None


def _load_sync_state() -> dict:
    try:
        with open(_SYNC_STATE_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_sync_state(state: dict) -> None:
    try:
        with open(_SYNC_STATE_FILE, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False)
    except Exception:
        pass


def _remote_head_unchanged(cfg: dict) -> tuple[bool, str, str]:
    """افحص رأس الفرع بـ ETag. 304 لا يستهلك حصة GitHub."""
    state = _load_sync_state()
    repo = cfg["repo"]
    token = cfg["token"]
    headers = {}
    etag = str(state.get("ref_etag") or "")
    if etag:
        headers["If-None-Match"] = etag
    code, payload, resp_headers = _github_api_ex(
        "GET",
        f"https://api.github.com/repos/{repo}/git/ref/heads/main",
        token,
        extra_headers=headers,
    )
    if code == 304:
        return True, str(state.get("head_sha") or ""), ""
    if code != 200 or not isinstance(payload, dict):
        return False, "", f"ref HTTP {code}"
    sha = str(((payload.get("object") or {}) if isinstance(payload, dict) else {}).get("sha") or "")
    new_etag = str(resp_headers.get("ETag") or resp_headers.get("Etag") or etag)
    state["ref_etag"] = new_etag
    state["head_sha"] = sha
    _save_sync_state(state)
    if sha and sha == str(state.get("seen_sha") or ""):
        return True, sha, ""
    return False, sha, ""


def _mark_sync_seen(sha: str) -> None:
    state = _load_sync_state()
    if sha:
        state["seen_sha"] = sha
        state["head_sha"] = sha
    state["checked_at"] = time.time()
    _save_sync_state(state)


def start_background_vault_sync(db_path: str | None = None) -> dict:
    """ابدأ فحص الخزنة في خيط خلفي واحد دون حجب الإقلاع."""
    global _SYNC_THREAD, _LAST_SYNC_CHECK_TS
    path = str(db_path or get_unified_db_path())
    now = time.time()
    if _LAST_SYNC_CHECK_TS and (now - _LAST_SYNC_CHECK_TS) < _SYNC_COOLDOWN_SECONDS:
        return {"restored": False, "reason": "cooldown", "configured": True, "background": True}
    if _SYNC_THREAD is not None and _SYNC_THREAD.is_alive():
        return {"restored": False, "reason": "sync_running", "configured": True, "background": True}
    if not _SYNC_LOCK.acquire(blocking=False):
        return {"restored": False, "reason": "sync_locked", "configured": True, "background": True}

    def _job() -> None:
        global _LAST_SYNC_CHECK_TS
        try:
            _LAST_SYNC_CHECK_TS = time.time()
            cfg = get_vault_config()
            if not cfg.get("configured"):
                return
            unchanged, sha, err = _remote_head_unchanged(cfg)
            if err:
                return
            if unchanged:
                _mark_sync_seen(sha)
                return
            restore_vault_if_needed(path, force=True)
            _mark_sync_seen(sha)
        except Exception:
            return
        finally:
            try:
                _SYNC_LOCK.release()
            except Exception:
                pass

    _SYNC_THREAD = threading.Thread(target=_job, name="khafar-vault-sync", daemon=True)
    _SYNC_THREAD.start()
    return {"restored": False, "reason": "background_sync", "configured": True, "background": True}


def restore_vault_if_needed(db_path: str | None = None, *, force: bool = False) -> dict:
    """Smart-merge cloud vault into local DB even when db_path already exists."""
    if _test_vault_root():
        path = str(db_path or get_unified_db_path())
        packed = collect_cloud_archive_records()
        rows = list(packed.get("records") or [])
        if rows:
            _insert_restored_records(path, rows, packed.get("deleted_ids"))
        local_after = 0
        conn = db_connect(path)
        try:
            local_after = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        finally:
            conn.close()
        return {
            "restored": True,
            "reason": "test_vault_merge",
            "configured": True,
            "local_before": 0,
            "remote_count": len(rows),
            "local_after": local_after,
            "mode": "test_vault",
        }
    if not force:
        return start_background_vault_sync(db_path)
    global _BOOT_RESTORED, _LAST_RESTORE_TRY_TS, _LAST_CORE_DIGEST, _LAST_AUX_DIGEST, _MAX_LOCAL_RECS, _last_backup_status, _FETCH_ERR
    result = {
        "restored": False,
        "reason": "",
        "configured": False,
        "local_before": 0,
        "remote_count": 0,
        "local_after": 0,
        "mode": "smart_merge",
    }
    try:
        path = str(db_path or get_unified_db_path())
        if not force and _BOOT_RESTORED and os.path.exists(path):
            return {"restored": False, "reason": "already_synced", "configured": True}
        if st is not None and not force:
            try:
                if st.session_state.get("_kh_vault_pull_once"):
                    return {"restored": False, "reason": "session_guard", "configured": True}
            except Exception:
                pass
        now_t = time.time()
        if not force and _LAST_RESTORE_TRY_TS and (now_t - _LAST_RESTORE_TRY_TS < 30.0):
            return {"restored": False, "reason": "throttled", "configured": bool(_CFG_MEM.get("configured"))}
    except Exception as exc:
        # Fail-safe: never block app boot, and allow a later retry.
        result["reason"] = f"boot_guard:{exc}"
        return result

    try:
        with _backup_lock:
            path = str(db_path or get_unified_db_path())
            if not force and _BOOT_RESTORED and os.path.exists(path):
                return {"restored": False, "reason": "already_synced", "configured": True}
            if force:
                try:
                    invalidate_remote_shard_caches()
                except Exception:
                    pass
            _LAST_RESTORE_TRY_TS = time.time()
            try:
                merge_legacy_databases_into(path)
            except Exception as exc:
                result["merge_legacy_error"] = str(exc)
            try:
                checkpoint_wal(path)
            except Exception:
                pass
            cfg = get_vault_config()
            result["configured"] = bool(cfg.get("configured"))

            # Local one-shot seed only when cloud is unavailable — never walk remote git history.
            hist: dict[str, Any] = {"ok": False, "reason": "skipped_cloud"}
            if not cfg.get("configured"):
                try:
                    hist = apply_history_recovery_seed(path)
                except Exception as exc:
                    hist = {"ok": False, "reason": f"history_error:{exc}"}
                result["history_recovery"] = hist
                if hist.get("ok"):
                    result["restored"] = True
                    result["reason"] = "history_seed_only"
                    result["local_after"] = hist.get("after") or 0
                else:
                    result["reason"] = "unconfigured"
                _BOOT_RESTORED = True
                _gc_now()
                return result
            result["history_recovery"] = hist

            local_before = 0
            try:
                c0 = db_connect(path)
                _ensure_core_tables(c0)
                local_before = int(c0.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
                c0.close()
            except Exception:
                _ARCHIVE_LOG.warning("archive restore local count failed", exc_info=True)
                local_before = 0
            result["local_before"] = local_before

            data = None
            covers_legacy = False
            try:
                data, covers_legacy = _fetch_remote_archive_for_sync(cfg)
            except Exception as exc:
                _ARCHIVE_LOG.warning("archive restore remote fetch failed: %s", exc, exc_info=True)
                data, covers_legacy = None, False
                _FETCH_ERR = f"fetch_exc:{exc}"
            if data:
                result["mode"] = (
                    "monthly_text_shards"
                    if covers_legacy
                    else "union_all_months_and_legacy"
                )
            if st is not None:
                try:
                    st.session_state["_kh_vault_pull_once"] = True
                    if isinstance(_SHARD_INDEX_CACHE, dict):
                        st.session_state["_kh_vault_shard_index"] = {
                            "months": _SHARD_INDEX_CACHE.get("months") or [],
                            "covers_legacy": bool(_SHARD_INDEX_CACHE.get("covers_legacy")),
                            "media_count": len(_SHARD_INDEX_CACHE.get("media") or []),
                        }
                except Exception:
                    pass
            result["shard_diag"] = dict(_LAST_SHARD_DIAG or {})
            if _FETCH_ERR and data is None:
                _last_backup_status = {"ok": False, "at": _now_label(), "msg": _FETCH_ERR}
                result["reason"] = _FETCH_ERR
                if not restore_failed_by_exception(result):
                    _BOOT_RESTORED = True
                _gc_now()
                return result
            if not data:
                result["reason"] = "empty_remote"
                shard_errors = list((result.get("shard_diag") or {}).get("errors") or [])
                if not shard_errors:
                    _BOOT_RESTORED = True
                _gc_now()
                return result

            remote_n = _vault_records_count(data)
            result["remote_count"] = remote_n

            # Single-pass smart merge into the live DB — no temp-DB re-export (saves a full RAM copy).
            try:
                ok = import_vault_state(
                    data,
                    path,
                    replace_if_remote_ahead=(remote_n >= local_before),
                )
            finally:
                try:
                    del data
                except Exception:
                    pass
                _gc_now()

            result["restored"] = bool(ok)
            result["shard_diag"] = dict(_LAST_SHARD_DIAG or {})
            if not ok:
                result["reason"] = "import_failed"
                _BOOT_RESTORED = True
                _gc_now()
                return result

            try:
                checkpoint_wal(path)
            except Exception:
                pass
            _BOOT_RESTORED = True
            try:
                cd, ad, rn = _compute_digests(path)
                _LAST_CORE_DIGEST = cd
                _LAST_AUX_DIGEST = ad
                _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn, remote_n, local_before)
                result["local_after"] = rn
            except Exception:
                result["local_after"] = local_before
            result["reason"] = "merged"
            try:
                result["maintenance"] = run_archive_maintenance_once(path)
            except Exception as exc:
                _ARCHIVE_LOG.warning("archive restore maintenance failed: %s", exc, exc_info=True)
                result["maintenance_error"] = str(exc)
            if not covers_legacy:
                try:
                    trigger_vault_backup(immediate=False)
                    result["migration_upload"] = "queued"
                except Exception as exc:
                    result["migration_upload"] = str(exc)
            try:
                _last_backup_status = {
                    "ok": True,
                    "at": _now_label(),
                    "msg": (
                        f"\u062f\u0645\u062c \u0630\u0643\u064a \u0645\u0646 \u0627\u0644\u0633\u062d\u0627\u0628\u0629 "
                        f"({result.get('local_after')} \u0633\u062c\u0644 \u0645\u062d\u0644\u064a\u0627\u064b / {remote_n} \u0633\u062d\u0627\u0628\u064a)"
                    ),
                    "last_success_at": _now_label(),
                    "records": result.get("local_after"),
                }
            except Exception:
                pass
            _gc_now()
            return result
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive vault restore failed: %s", exc)
        result["reason"] = f"restore_guard:{exc}"
        try:
            _last_backup_status = {"ok": False, "at": _now_label(), "msg": result["reason"]}
        except Exception:
            pass
        _gc_now()
        return result


def _pack_vault_raw_bytes(state: dict) -> tuple[bytes, int, str]:
    """Serialize vault state to raw JSON bytes (pre-gzip)."""
    arch_len = len(state.get("archive") or [])
    now_lbl = _now_label()
    payload = dict(state)
    payload.setdefault("version", 2)
    payload["exported_at"] = now_lbl
    payload["records_count"] = arch_len
    raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return raw_bytes, arch_len, now_lbl


def _merge_state_with_remote(local_state: dict, rem_data: dict | None, db_path: str) -> dict:
    """Union-merge remote vault into local DB/state so uploads never shrink the archive."""
    if not isinstance(rem_data, dict):
        return local_state
    remote_n = _vault_records_count(rem_data)
    local_n = len((local_state or {}).get("archive") or [])
    if remote_n <= 0 and not rem_data.get("archive"):
        return local_state
    # Apply remote into live DB (smart union), then drop remote payload before re-export.
    try:
        import_vault_state(rem_data, db_path, replace_if_remote_ahead=True)
    finally:
        try:
            rem_data.clear()
        except Exception:
            pass
        _gc_now()
    merged = export_vault_state(db_path)
    merged_n = len(merged.get("archive") or [])
    if merged_n < max(local_n, remote_n):
        # Safety: keep whatever the DB now holds; avoid rebuilding giant unions in RAM.
        pass
    return merged


def _atomic_git_commit_files(
    cfg: dict,
    *,
    files: dict[str, bytes],
    message: str,
    branch: str = "main",
) -> tuple[bool, str, str | None]:
    """
    Atomic multi-file update via Git Data API: blobs → tree → commit → ref.
    Does NOT use Contents PUT (unsafe for large files).
    """
    global _LAST_REMOTE_SHA, _LAST_MANIFEST
    repo = cfg["repo"]
    token = cfg["token"]
    last_err = ""
    last_commit = None
    for attempt in range(4):
        parent_sha, base_tree, err = _get_branch_head(cfg, branch)
        if err and not parent_sha:
            return False, err, None

        tree_entries: list[dict[str, Any]] = []
        blob_failed = ""
        for path, raw in files.items():
            blob_sha, berr = _blob_sha_for_upload(cfg, raw, path)
            if berr or not blob_sha:
                blob_failed = berr or f"blob:{path}"
                break
            tree_entries.append(
                {
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": blob_sha,
                }
            )
        if blob_failed:
            return False, blob_failed, None

        tree_body: dict[str, Any] = {"tree": tree_entries}
        if base_tree:
            tree_body["base_tree"] = base_tree
        tc, tree_payload = _github_api(
            "POST",
            f"https://api.github.com/repos/{repo}/git/trees",
            token,
            tree_body,
            timeout=_NET_TIMEOUT,
        )
        if tc not in (200, 201) or not isinstance(tree_payload, dict):
            msg = (tree_payload or {}).get("message") if isinstance(tree_payload, dict) else f"HTTP {tc}"
            last_err = f"tree {tc}: {msg}"
            if tc in (409, 422) and attempt < 3:
                invalidate_remote_shard_caches()
                time.sleep(0.35 * (attempt + 1))
                continue
            return False, last_err, None
        new_tree = str(tree_payload.get("sha") or "") or None
        if not new_tree:
            return False, "tree: empty sha", None

        commit_body: dict[str, Any] = {
            "message": message,
            "tree": new_tree,
        }
        if parent_sha:
            commit_body["parents"] = [parent_sha]
        cc, commit_payload = _github_api(
            "POST",
            f"https://api.github.com/repos/{repo}/git/commits",
            token,
            commit_body,
            timeout=_NET_TIMEOUT,
        )
        if cc not in (200, 201) or not isinstance(commit_payload, dict):
            msg = (commit_payload or {}).get("message") if isinstance(commit_payload, dict) else f"HTTP {cc}"
            last_err = f"commit {cc}: {msg}"
            if cc in (409, 422) and attempt < 3:
                invalidate_remote_shard_caches()
                time.sleep(0.35 * (attempt + 1))
                continue
            return False, last_err, None
        new_commit = str(commit_payload.get("sha") or "") or None
        if not new_commit:
            return False, "commit: empty sha", None
        last_commit = new_commit

        # أعد جلب أحدث sha للفرع قبل تحديث المرجع مباشرة حتى لا يُرفع فوق كتابة أحدث.
        fresh_parent, _fresh_tree, fresh_err = _get_branch_head(cfg, branch)
        if fresh_err and not fresh_parent:
            return False, fresh_err, last_commit
        if parent_sha and fresh_parent and fresh_parent != parent_sha:
            last_err = f"ref 409: branch moved from {parent_sha[:12]} to {fresh_parent[:12]}"
            if attempt < 3:
                invalidate_remote_shard_caches()
                time.sleep(0.35 * (attempt + 1))
                continue
            return False, last_err, last_commit

        ref_url = f"https://api.github.com/repos/{repo}/git/refs/heads/{branch}"
        rc, ref_payload = _github_api(
            "PATCH",
            ref_url,
            token,
            {"sha": new_commit, "force": False},
            timeout=_NET_TIMEOUT,
        )
        if rc == 404:
            rc, ref_payload = _github_api(
                "POST",
                f"https://api.github.com/repos/{repo}/git/refs",
                token,
                {"ref": f"refs/heads/{branch}", "sha": new_commit},
                timeout=_NET_TIMEOUT,
            )
        if rc in (200, 201):
            _LAST_REMOTE_SHA = new_commit
            return True, "ok", new_commit
        msg = (ref_payload or {}).get("message") if isinstance(ref_payload, dict) else f"HTTP {rc}"
        last_err = f"ref {rc}: {msg}"
        if rc in (409, 422) and attempt < 3:
            # أعد جلب أحدث sha للفرع قبل إعادة الرفع.
            invalidate_remote_shard_caches()
            time.sleep(0.35 * (attempt + 1))
            continue
        return False, last_err, last_commit
    return False, last_err or "ref 409: conflict", last_commit


def _month_key(created_at: str) -> str:
    matched = re.search(r"(\d{4})[/-](\d{2})", str(created_at or ""))
    if not matched:
        return "unknown"
    return f"{matched.group(1)}_{matched.group(2)}"


def _safe_shard_token(value: str) -> str:
    token = re.sub(r"[^0-9A-Za-z._-]+", "_", str(value or "doc")).strip("._")
    return (token or "doc")[:80]


def _cached_shard_tree(cfg: dict) -> dict[str, str]:
    global _SHARD_TREE_CACHE
    if isinstance(_SHARD_TREE_CACHE, dict):
        return _SHARD_TREE_CACHE
    out: dict[str, str] = {}
    try:
        _parent, base_tree, _err = _get_branch_head(cfg, "main")
        if not base_tree:
            _SHARD_TREE_CACHE = out
            return out
        repo = cfg["repo"]
        token = cfg["token"]
        code, payload = _github_api(
            "GET",
            f"https://api.github.com/repos/{repo}/git/trees/{base_tree}?recursive=1",
            token,
            timeout=_NET_TIMEOUT,
        )
        if code == 200 and isinstance(payload, dict):
            for node in payload.get("tree") or []:
                if isinstance(node, dict) and str(node.get("type") or "") == "blob":
                    path = str(node.get("path") or "")
                    sha = str(node.get("sha") or "")
                    if path and sha:
                        out[path] = sha
            try:
                payload.pop("tree", None)
            except Exception:
                pass
    except Exception:
        out = {}
    _SHARD_TREE_CACHE = out
    return out


def _text_shard_tree(cfg: dict, *, force_refresh: bool = False) -> dict[str, str]:
    """شجرة ملفات النصوص الشهرية فقط، بلا مرفقات archive_media."""
    global _TEXT_TREE_CACHE, _LAST_SHARD_DIAG
    if (not force_refresh) and isinstance(_TEXT_TREE_CACHE, dict) and _TEXT_TREE_CACHE:
        return dict(_TEXT_TREE_CACHE)
    out: dict[str, str] = {}
    tree_error = ""
    try:
        repo = cfg["repo"]
        token = cfg["token"]
        _commit, base_tree, err = _get_branch_head(cfg, "main")
        if err or not base_tree:
            tree_error = str(err or "no_tree")
            if isinstance(_LAST_SHARD_DIAG, dict):
                _LAST_SHARD_DIAG["tree_error"] = tree_error
            return out
        code, root = _github_api(
            "GET",
            f"https://api.github.com/repos/{repo}/git/trees/{base_tree}",
            token,
        )
        shards_sha = ""
        if code == 200 and isinstance(root, dict):
            for node in root.get("tree") or []:
                if isinstance(node, dict) and str(node.get("path") or "") == "vault_shards":
                    shards_sha = str(node.get("sha") or "")
                    break
        elif code != 200:
            tree_error = f"root_tree HTTP {code}"
        if not shards_sha:
            if not tree_error:
                tree_error = "vault_shards_missing"
            if isinstance(_LAST_SHARD_DIAG, dict):
                _LAST_SHARD_DIAG["tree_error"] = tree_error
            return out
        code, listing = _github_api(
            "GET",
            f"https://api.github.com/repos/{repo}/git/trees/{shards_sha}",
            token,
        )
        if code == 200 and isinstance(listing, dict):
            for node in listing.get("tree") or []:
                if not isinstance(node, dict) or str(node.get("type") or "") != "blob":
                    continue
                name = str(node.get("path") or "")
                sha = str(node.get("sha") or "")
                if not name or not sha:
                    continue
                if name in {"index.json", "archive_index.json", "meta.json", "deleted_ids.json"} or (
                    name.startswith("records_") and name.endswith(".json")
                ):
                    out[f"vault_shards/{name}"] = sha
        elif code != 200:
            tree_error = f"shards_tree HTTP {code}"
    except Exception as exc:
        tree_error = f"tree_exc:{exc}"
        out = {}
    if tree_error and isinstance(_LAST_SHARD_DIAG, dict):
        _LAST_SHARD_DIAG["tree_error"] = tree_error
        _LAST_SHARD_DIAG.setdefault("errors", []).append(tree_error)
    if out:
        _TEXT_TREE_CACHE = dict(out)
    return out


def _load_shard_index(cfg: dict) -> dict | None:
    global _SHARD_INDEX_CACHE
    if isinstance(_SHARD_INDEX_CACHE, dict):
        return _SHARD_INDEX_CACHE
    tree = _text_shard_tree(cfg)
    sha = (
        tree.get("archive_index.json")
        or tree.get("vault_shards/archive_index.json")
        or tree.get("vault_shards/index.json")
        or ""
    )
    if not sha:
        return None
    raw, err = _fetch_blob_bytes(cfg, sha)
    if err or not raw:
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    if isinstance(data, dict):
        _SHARD_INDEX_CACHE = data
        return data
    return None


def _fetch_monthly_text_shards(cfg: dict) -> tuple[dict | None, dict]:
    """يسحب كل ملفات النص الشهرية الموجودة في الشجرة، دون ملفات الصور."""
    global _LAST_SHARD_DIAG
    diag: dict[str, Any] = {
        "configured": True,
        "repo": str((cfg or {}).get("repo") or ""),
        "months": [],
        "errors": [],
        "raw_total": 0,
        "unique_docs": 0,
        "tree_error": "",
        "covers_legacy": False,
        "index_records_count": None,
        "index_months": [],
    }
    _LAST_SHARD_DIAG = diag
    index = _load_shard_index(cfg) or {}
    tree = _text_shard_tree(cfg)
    diag["covers_legacy"] = bool(isinstance(index, dict) and index.get("covers_legacy"))
    if isinstance(index, dict):
        diag["index_records_count"] = index.get("records_count")
        diag["index_months"] = list(index.get("months") or [])
    paths = sorted(
        path for path in tree
        if path.startswith("vault_shards/records_") and path.endswith(".json")
    )
    if not paths and index:
        paths = [f"vault_shards/records_{month}.json" for month in (index.get("months") or [])]
    if not paths and not index:
        diag["errors"].append("no_month_files")
        return None, {}
    archive: list[dict] = []
    unique_docs: set[str] = set()
    for rel in paths:
        month_name = str(rel or "").split("/")[-1]
        sha = tree.get(rel) or ""
        month_row: dict[str, Any] = {
            "file": month_name,
            "raw": 0,
            "unique_docs": 0,
            "error": "",
        }
        if not sha:
            month_row["error"] = "missing_sha"
            diag["errors"].append(f"{month_name}:missing_sha")
            diag["months"].append(month_row)
            continue
        raw, err = _fetch_blob_bytes(cfg, sha)
        if err or not raw:
            month_row["error"] = str(err or "empty_blob")
            diag["errors"].append(f"{month_name}:{month_row['error']}")
            diag["months"].append(month_row)
            continue
        try:
            rows = json.loads(raw.decode("utf-8"))
        except Exception as parse_exc:
            month_row["error"] = f"json:{parse_exc}"
            diag["errors"].append(f"{month_name}:{month_row['error']}")
            diag["months"].append(month_row)
            continue
        if isinstance(rows, list):
            recs = [row for row in rows if isinstance(row, dict)]
            month_row["raw"] = len(recs)
            docs = {
                str(row.get("doc_no") or "").strip()
                for row in recs
                if str(row.get("doc_no") or "").strip()
            }
            month_row["unique_docs"] = len(docs)
            unique_docs.update(docs)
            archive.extend(recs)
        else:
            month_row["error"] = f"not_list:{type(rows).__name__}"
            diag["errors"].append(f"{month_name}:{month_row['error']}")
        diag["months"].append(month_row)
        try:
            del raw
        except Exception:
            pass
        _gc_now()
    diag["raw_total"] = len(archive)
    diag["unique_docs"] = len(unique_docs)
    _LAST_SHARD_DIAG = diag
    meta: dict[str, Any] = {}
    meta_sha = tree.get("vault_shards/meta.json") or ""
    if meta_sha:
        raw, err = _fetch_blob_bytes(cfg, meta_sha)
        if raw and not err:
            try:
                parsed = json.loads(raw.decode("utf-8"))
                if isinstance(parsed, dict):
                    meta = parsed
            except Exception:
                meta = {}
            del raw
    deleted_items: list = []
    deleted_sha = tree.get(_DELETED_FILE) or ""
    if deleted_sha:
        raw, err = _fetch_blob_bytes(cfg, deleted_sha)
        if raw and not err:
            try:
                parsed_deleted = json.loads(raw.decode("utf-8"))
                if isinstance(parsed_deleted, list):
                    deleted_items.extend(item for item in parsed_deleted if isinstance(item, dict))
            except Exception:
                pass
            del raw
    meta_deleted = meta.get("deleted_ids") if isinstance(meta, dict) else None
    if isinstance(meta_deleted, list):
        deleted_items.extend(item for item in meta_deleted if isinstance(item, dict))
    if deleted_items:
        deleted_index = _blank_deleted_index()
        for item in deleted_items:
            _remember_deleted_row(
                deleted_index,
                str(item.get("doc_no") or ""),
                item.get("record_id"),
                str(item.get("verify_hash") or ""),
            )
        archive = _filter_live_rows(archive, deleted_index)
        live_docs = {
            str(row.get("doc_no") or "").strip()
            for row in archive
            if isinstance(row, dict) and str(row.get("doc_no") or "").strip()
        }
        diag["raw_total"] = len(archive)
        diag["unique_docs"] = len(live_docs)
        diag["unique_live"] = len(live_docs)
        _LAST_SHARD_DIAG = diag
    state = dict(meta)
    state["deleted_ids"] = deleted_items
    state["archive"] = archive
    state["version"] = 3
    state.setdefault("format", "khafar-monthly-shards")
    return state, index


def _stage_monthly_shards(cfg: dict, db_path: str, tree_entries: list[dict]) -> None:
    """يرفع النص مقسماً بالشهر والصور كملفات مستقلة، دون تجميعها في JSON واحد."""
    global _SHARD_INDEX_CACHE, _SHARD_TREE_CACHE
    migrate_archive_media_once(db_path)
    conn = db_connect(db_path)
    try:
        _ensure_core_tables(conn)
        _ensure_archive_media(conn)
        conn.row_factory = sqlite3.Row
        light_cols = [
            "id", "doc_no", "form_id", "form_title", "category", "party_name", "party_id",
            "plate_no", "gps_coords", "created_at", "fields_json", "legal_text",
            "citizen_auth_mode", "officer_auth_mode", "duty_auth_mode", "verify_hash",
            "device_hash", "officer_full", "duty_full", "dept_name", "receiver_name",
            "receiver_role",
        ]
        present = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
        cols = [c for c in light_cols if c in present]
        by_month: dict[str, list[dict]] = {}
        for row in conn.execute(f"SELECT {', '.join(cols)} FROM records ORDER BY id"):
            item = _lighten_month_row(dict(row))
            month = _month_key(str(item.get("created_at") or ""))
            by_month.setdefault(month, []).append(item)
        media_index: list[dict] = []
        media_rows = conn.execute(
            "SELECT record_id, doc_no, slot, payload FROM archive_media WHERE length(payload) > 40"
        )
        for record_id, doc_no, slot, payload in media_rows:
            month = "unknown"
            try:
                created = conn.execute(
                    "SELECT created_at FROM records WHERE id=? LIMIT 1",
                    (int(record_id),),
                ).fetchone()
                month = _month_key(str(created[0] if created else ""))
            except Exception:
                month = "unknown"
            rel = (
                f"vault_shards/media/{month}/"
                f"{_safe_shard_token(str(doc_no))}_{int(record_id)}__{_safe_shard_token(str(slot))}.json"
            )
            body = json.dumps(
                {
                    "record_id": int(record_id),
                    "doc_no": str(doc_no or ""),
                    "slot": str(slot or ""),
                    "payload": str(payload or ""),
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            blob_sha, berr = _blob_sha_for_upload(cfg, _encode_media_blob(body), rel)
            del body
            if berr or not blob_sha:
                continue
            tree_entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob_sha})
            media_index.append(
                {
                    "doc_no": str(doc_no or ""),
                    "record_id": int(record_id),
                    "slot": str(slot or ""),
                    "month": month,
                    "path": rel,
                }
            )
            _gc_now()
        for month, rows in by_month.items():
            rel = f"vault_shards/records_{month}.json"
            remote_rows = _fetch_remote_month_rows(cfg, month)
            rows = _merge_record_lists(remote_rows, rows)
            raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            blob_sha, berr = _blob_sha_for_upload(cfg, raw, rel)
            del raw
            if berr or not blob_sha:
                continue
            tree_entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob_sha})
        full = export_vault_state(db_path)
        meta = {k: v for k, v in (full or {}).items() if k != "archive"}
        try:
            full.clear()
        except Exception:
            pass
        meta_raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        meta_sha, merr = _blob_sha_for_upload(cfg, meta_raw, "vault_shards/meta.json")
        del meta_raw
        if meta_sha and not merr:
            tree_entries.append(
                {"path": "vault_shards/meta.json", "mode": "100644", "type": "blob", "sha": meta_sha}
            )
        deleted_raw = json.dumps(
            meta.get("deleted_ids") or [],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        deleted_sha, derr = _blob_sha_for_upload(cfg, deleted_raw, _DELETED_FILE)
        del deleted_raw
        if deleted_sha and not derr:
            tree_entries.append(
                {"path": _DELETED_FILE, "mode": "100644", "type": "blob", "sha": deleted_sha}
            )
        index = {
            "version": 1,
            "format": "khafar-monthly-shards",
            "covers_legacy": True,
            "months": sorted(by_month.keys()),
            "records_count": sum(len(v) for v in by_month.values()),
            "media": [
                {
                    "doc_no": str(item.get("doc_no") or ""),
                    "record_id": int(item.get("record_id") or 0),
                    "slot": str(item.get("slot") or ""),
                    "month": str(item.get("month") or ""),
                    "path": str(item.get("path") or ""),
                }
                for item in media_index
                if isinstance(item, dict) and str(item.get("path") or "")
            ],
            "uploaded_at": _now_label(),
        }
        index_raw = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        index_sha, ierr = _blob_sha_for_upload(cfg, index_raw, "vault_shards/index.json")
        archive_index_sha, aerr = _blob_sha_for_upload(cfg, index_raw, "archive_index.json")
        del index_raw
        if index_sha and not ierr:
            tree_entries.append(
                {"path": "vault_shards/index.json", "mode": "100644", "type": "blob", "sha": index_sha}
            )
        if archive_index_sha and not aerr:
            tree_entries.append(
                {"path": "archive_index.json", "mode": "100644", "type": "blob", "sha": archive_index_sha}
            )
        _SHARD_INDEX_CACHE = index
        _SHARD_TREE_CACHE = None
    finally:
        try:
            conn.close()
        except Exception:
            pass
        _gc_now()


def _upload_vault_state(
    cfg: dict,
    state: dict,
    sha: str | None = None,
    *,
    db_path: str | None = None,
    _retry: int = 0,
    allow_delete: bool = False,
) -> tuple[bool, str]:
    """
    يرفع هيكل vault_shards فقط، ويعيد استخدام بصمات Git المطابقة، ويحذف أجزاء vault_chunks القديمة.
    """
    global _LAST_REMOTE_SHA, _LAST_MANIFEST, _SHARD_TREE_CACHE
    del sha
    dbp = str(db_path or get_unified_db_path())
    checkpoint_wal(dbp)
    try:
        migrate_archive_media_once(dbp)
    except Exception:
        pass

    rem_data, _covers = _fetch_remote_archive_for_sync(cfg)
    remote_docs: set[str] = set()
    if rem_data:
        try:
            conn = db_connect(dbp)
            try:
                absorb_deleted_items(conn, rem_data.get("deleted_ids") or [])
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass
        deleted_index = None
        try:
            conn = db_connect(dbp)
            try:
                deleted_index = _deleted_index_from_conn(conn)
            finally:
                conn.close()
        except Exception:
            deleted_index = _blank_deleted_index()
        remote_keys: set[str] = set()
        for row in rem_data.get("archive") or []:
            if not isinstance(row, dict):
                continue
            if _row_is_deleted(row, deleted_index or _blank_deleted_index()):
                continue
            key = record_identity_key(row)
            if key:
                remote_keys.add(key)
            doc = str(row.get("doc_no") or "").strip()
            if doc:
                remote_docs.add(doc)
        state = _merge_state_with_remote(state or {}, rem_data, dbp)
        rem_data = None
        _gc_now()
    else:
        remote_keys = set()

    checkpoint_wal(dbp)
    state = export_vault_state(dbp)
    local_docs: set[str] = set()
    local_keys: set[str] = set()
    for row in (state or {}).get("archive") or []:
        if isinstance(row, dict):
            doc = str(row.get("doc_no") or "").strip()
            if doc:
                local_docs.add(doc)
            key = record_identity_key(row)
            if key:
                local_keys.add(key)
    missing_remote = remote_keys - local_keys
    if missing_remote:
        return False, f"refuse_shrink:{len(missing_remote)}"
    arch_len = len((state or {}).get("archive") or [])
    now_lbl = _now_label()
    try:
        state.clear()
    except Exception:
        pass
    state = {}
    _gc_now()

    repo = cfg["repo"]
    token = cfg["token"]
    parent_sha, base_tree, err = _get_branch_head(cfg, "main")
    if err and not parent_sha:
        return False, err
    # أعد جلب أحدث sha للفرع قبل بناء الالتزام مباشرة.
    parent_sha, base_tree, err = _get_branch_head(cfg, "main")
    if err and not parent_sha:
        return False, err

    tree_entries: list[dict[str, Any]] = []
    tree = _cached_shard_tree(cfg)
    for path in list(tree.keys()):
        if path.startswith(f"{_CHUNK_DIR}/") and path.endswith(".bin"):
            tree_entries.append(
                {
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": None,
                }
            )

    try:
        _stage_monthly_shards(cfg, dbp, tree_entries)
    except Exception as exc:
        return False, f"shards:{exc}"
    if not any(str(ent.get("path") or "") == "vault_shards/index.json" for ent in tree_entries):
        return False, "shards index missing"

    tree_body: dict[str, Any] = {"tree": tree_entries}
    if base_tree:
        tree_body["base_tree"] = base_tree
    tc, tree_payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/trees",
        token,
        tree_body,
        timeout=_NET_TIMEOUT,
    )
    if tc not in (200, 201) or not isinstance(tree_payload, dict):
        msg = (tree_payload or {}).get("message") if isinstance(tree_payload, dict) else f"HTTP {tc}"
        return False, f"tree {tc}: {msg}"
    new_tree = str(tree_payload.get("sha") or "") or None
    if not new_tree:
        return False, "tree: empty sha"

    commit_body: dict[str, Any] = {
        "message": f"vault shards sync {now_lbl} ({arch_len} docs)",
        "tree": new_tree,
    }
    if parent_sha:
        commit_body["parents"] = [parent_sha]
    cc, commit_payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/commits",
        token,
        commit_body,
        timeout=_NET_TIMEOUT,
    )
    if cc not in (200, 201) or not isinstance(commit_payload, dict):
        if _retry < 3 and (
            cc in (409, 422) or "conflict" in str((commit_payload or {}).get("message") or "").lower()
        ):
            invalidate_remote_shard_caches()
            parent_sha, base_tree, _head_err = _get_branch_head(cfg, "main")
            rem2, _covers2 = _fetch_remote_archive_for_sync(cfg)
            if rem2:
                state2 = _merge_state_with_remote({}, rem2, dbp)
                return _upload_vault_state(
                    cfg, state2, None, db_path=dbp, _retry=_retry + 1, allow_delete=allow_delete
                )
            return _upload_vault_state(
                cfg, state, None, db_path=dbp, _retry=_retry + 1, allow_delete=allow_delete
            )
        msg = (commit_payload or {}).get("message") if isinstance(commit_payload, dict) else f"HTTP {cc}"
        return False, f"commit {cc}: {msg}"
    new_commit = str(commit_payload.get("sha") or "") or None
    if not new_commit:
        return False, "commit: empty sha"

    rc, ref_payload = _github_api(
        "PATCH",
        f"https://api.github.com/repos/{repo}/git/refs/heads/main",
        token,
        {"sha": new_commit, "force": False},
        timeout=_NET_TIMEOUT,
    )
    if rc in (409, 422) and _retry < 3:
        invalidate_remote_shard_caches()
        _get_branch_head(cfg, "main")
        rem2, _covers2 = _fetch_remote_archive_for_sync(cfg)
        if rem2:
            state2 = _merge_state_with_remote({}, rem2, dbp)
            return _upload_vault_state(
                cfg, state2, None, db_path=dbp, _retry=_retry + 1, allow_delete=allow_delete
            )
        return _upload_vault_state(
            cfg, state, None, db_path=dbp, _retry=_retry + 1, allow_delete=allow_delete
        )
    if rc == 404:
        rc, ref_payload = _github_api(
            "POST",
            f"https://api.github.com/repos/{repo}/git/refs",
            token,
            {"ref": "refs/heads/main", "sha": new_commit},
            timeout=_NET_TIMEOUT,
        )
    if rc not in (200, 201):
        msg = (ref_payload or {}).get("message") if isinstance(ref_payload, dict) else f"HTTP {rc}"
        return False, f"ref {rc}: {msg}"

    _LAST_REMOTE_SHA = new_commit
    _LAST_MANIFEST = {
        "format": "khafar-monthly-shards",
        "covers_legacy": True,
        "records_count": arch_len,
        "uploaded_at": now_lbl,
    }
    _SHARD_TREE_CACHE = None
    return True, "\u062a\u0645 \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u0633\u062d\u0627\u0628\u064a"


def _run_backup(cfg: dict | None = None, *, force_upload: bool = False) -> dict:
    global _last_backup_status, _LAST_CORE_DIGEST, _LAST_AUX_DIGEST, _LAST_UPLOAD_TS, _MAX_LOCAL_RECS, _BOOT_RESTORED
    with _backup_lock:
        try:
            ac = cfg if (cfg and cfg.get("configured")) else get_vault_config()
            if not ac.get("configured"):
                status = {"ok": False, "at": _now_label(), "msg": "unconfigured"}
                _last_backup_status = status
                return status
            dbp = get_unified_db_path()
            checkpoint_wal(dbp)
            if not _BOOT_RESTORED:
                restore_out = None
                try:
                    restore_out = restore_vault_if_needed(dbp, force=True)
                except Exception as restore_exc:
                    _ARCHIVE_LOG.warning("archive backup restore failed: %s", restore_exc, exc_info=True)
                    restore_out = {"restored": False, "reason": f"restore_guard:{restore_exc}"}
                # لا تُعلَّم الاستعادة مكتملة إذا فشلت بسبب استثناء حتى تُعاد المحاولة.
                if not restore_failed_by_exception(restore_out if isinstance(restore_out, dict) else None):
                    _BOOT_RESTORED = True
            cd, ad, rn = _compute_digests(dbp)
            _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn)
            if not force_upload:
                core_changed = bool(cd and cd != _LAST_CORE_DIGEST)
                aux_due = bool(ad and ad != _LAST_AUX_DIGEST and (time.time() - _LAST_UPLOAD_TS >= _VISIT_BACKUP_MIN_SECONDS))
                if not core_changed and not aux_due:
                    status = dict(_last_backup_status or {})
                    status.setdefault("ok", True)
                    status.setdefault("at", _now_label())
                    status["msg"] = status.get("msg") or "no_changes"
                    return status
                if rn == 0 and _MAX_LOCAL_RECS == 0:
                    status = {"ok": True, "at": _now_label(), "msg": "empty_skip"}
                    return status
            # Checkpoint again immediately before reading rows for upload.
            checkpoint_wal(dbp)
            state = export_vault_state(dbp)
            arch_n = len(state.get("archive") or [])
            ok, msg = _upload_vault_state(
                ac, state, _LAST_REMOTE_SHA, db_path=dbp, allow_delete=True
            )
            at = _now_label()
            if ok:
                cd2, ad2, rn2 = _compute_digests(dbp)
                _LAST_CORE_DIGEST = cd2
                _LAST_AUX_DIGEST = ad2
                _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn2, arch_n)
                _LAST_UPLOAD_TS = time.time()
                status = {
                    "ok": True,
                    "at": at,
                    "msg": f"{msg} ({arch_n} \u0633\u062c\u0644)",
                    "last_success_at": at,
                    "records": arch_n,
                }
            else:
                status = {"ok": False, "at": at, "msg": msg, "records": arch_n}
            _last_backup_status = status
            return status
        except Exception as exc:
            _ARCHIVE_LOG.exception("archive vault backup failed: %s", exc)
            status = {"ok": False, "at": _now_label(), "msg": str(exc)}
            _last_backup_status = status
            return status
        finally:
            _gc_now()


def _backup_worker_loop() -> None:
    global _PENDING_SYNC, _PENDING_IMMEDIATE
    while True:
        _wake_event.wait()
        _wake_event.clear()
        imm = _PENDING_IMMEDIATE
        time.sleep(2.0 if imm else 10.0)
        if not _PENDING_SYNC:
            continue
        gap = time.time() - _LAST_UPLOAD_TS
        if gap < 6.0:
            time.sleep(max(0.2, 6.0 - gap))
        _PENDING_SYNC = False
        _PENDING_IMMEDIATE = False
        _run_backup(dict(_CFG_MEM), force_upload=False)


def _ensure_worker_started() -> None:
    global _worker_thread
    if _worker_thread is not None and _worker_thread.is_alive():
        return
    with _worker_lock:
        if _worker_thread is None or not _worker_thread.is_alive():
            _worker_thread = threading.Thread(target=_backup_worker_loop, name="khafar-vault-worker", daemon=True)
            _worker_thread.start()


def _seed_mem_month_docs(db_path: str) -> None:
    """فهرس أرقام المحاضر في الذاكرة من SQLite المحلي، بدون تنزيل ملفات GitHub."""
    global _MEM_DOCS_SEEDED
    if _MEM_DOCS_SEEDED:
        return
    grouped: dict[str, set[str]] = {}
    conn = db_connect(db_path)
    try:
        for doc, created in conn.execute("SELECT doc_no, created_at FROM records"):
            doc_s = str(doc or "").strip()
            if not doc_s:
                continue
            grouped.setdefault(_month_key(str(created or "")), set()).add(doc_s)
    finally:
        conn.close()
    with _record_push_lock:
        for month, docs in grouped.items():
            _MEM_MONTH_DOCS.setdefault(month, set()).update(docs)
        _MEM_DOCS_SEEDED = True


def _snapshot_record_shard(db_path: str, record_id: int, doc_no: str, created_at: str) -> dict | None:
    """ينسخ صفوف شهر هذا المحضر ومرفقاته فقط إلى قواميس عادية قبل الخيط."""
    month = _month_key(str(created_at or ""))
    rid = int(record_id or 0)
    doc = str(doc_no or "").strip()
    conn = db_connect(db_path)
    try:
        _ensure_core_tables(conn)
        _ensure_archive_media(conn)
        conn.row_factory = sqlite3.Row
        light_cols = [
            "id", "doc_no", "form_id", "form_title", "category", "party_name", "party_id",
            "plate_no", "gps_coords", "created_at", "fields_json", "legal_text",
            "citizen_auth_mode", "officer_auth_mode", "duty_auth_mode", "verify_hash",
            "device_hash", "officer_full", "duty_full", "dept_name", "receiver_name",
            "receiver_role",
        ]
        present = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
        cols = [c for c in light_cols if c in present]
        month_rows: list[dict] = []
        if cols:
            for row in conn.execute(f"SELECT {', '.join(cols)} FROM records ORDER BY id"):
                item = _lighten_month_row({k: row[k] for k in row.keys()})
                if _month_key(str(item.get("created_at") or "")) == month:
                    month_rows.append(item)
        media: list[dict] = []
        if rid > 0:
            media_rows = conn.execute(
                "SELECT record_id, doc_no, slot, payload FROM archive_media "
                "WHERE record_id=? AND length(payload) > 40",
                (rid,),
            )
            for record_id_v, doc_v, slot, payload in media_rows:
                rel = (
                    f"vault_shards/media/{month}/"
                    f"{_safe_shard_token(str(doc_v or doc))}_{int(record_id_v)}__{_safe_shard_token(str(slot))}.json"
                )
                body = json.dumps(
                    {
                        "record_id": int(record_id_v),
                        "doc_no": str(doc_v or doc),
                        "slot": str(slot or ""),
                        "payload": str(payload or ""),
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
                media.append({"path": rel, "body": _encode_media_blob(body), "doc_no": str(doc_v or doc), "slot": str(slot or ""), "record_id": int(record_id_v)})
    finally:
        conn.close()
    local_docs = {str(item.get("doc_no") or "").strip() for item in month_rows if str(item.get("doc_no") or "").strip()}
    if doc and doc not in local_docs:
        local_docs.add(doc)
    index_copy = None
    if isinstance(_SHARD_INDEX_CACHE, dict):
        try:
            index_copy = json.loads(json.dumps(_SHARD_INDEX_CACHE, ensure_ascii=False))
        except Exception:
            index_copy = None
    return {
        "month": month,
        "doc_no": doc,
        "record_id": rid,
        "month_rows": month_rows,
        "local_docs": local_docs,
        "media": media,
        "index": index_copy,
    }


def _fetch_remote_month_rows(cfg: dict, month: str) -> list[dict]:
    """اسحب أحدث ملف شهر من GitHub قبل أي رفع حتى لا تُفقد سجلات سحابية سابقة."""
    rel = f"vault_shards/records_{month}.json"
    try:
        tree = _text_shard_tree(cfg, force_refresh=True)
    except Exception:
        tree = {}
    sha = str((tree or {}).get(rel) or "")
    if not sha:
        return []
    raw, err = _fetch_blob_bytes(cfg, sha)
    if err or not raw:
        return []
    try:
        rows = json.loads(raw.decode("utf-8"))
    except Exception:
        return []
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _push_one_record_shard(cfg: dict, snap: dict) -> tuple[bool, str]:
    """يرفع ملف شهر واحد ومرفقات هذا المحضر. لا يستدعي Streamlit."""
    global _SHARD_INDEX_CACHE, _TEXT_TREE_CACHE, _SHARD_TREE_CACHE
    month = str(snap.get("month") or "unknown")
    remote_rows = _fetch_remote_month_rows(cfg, month)
    merged_rows = _merge_record_lists(remote_rows, list(snap.get("month_rows") or []))
    if snap.get("allow_delete"):
        merged_rows = [
            row
            for row in merged_rows
            if not _row_matches_delete_identity(
                row,
                record_uid=str(snap.get("record_uid") or ""),
                verify_hash=str(snap.get("verify_hash") or ""),
                record_id=int(snap.get("record_id") or 0),
                doc_no=str(snap.get("doc_no") or ""),
            )
        ]
    files: dict[str, bytes] = {
        f"vault_shards/records_{month}.json": json.dumps(
            merged_rows,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    }
    media_index: list[dict] = []
    for item in snap.get("media") or []:
        path = str(item.get("path") or "")
        body = item.get("body")
        if not path or not isinstance(body, (bytes, bytearray)):
            continue
        files[path] = bytes(body)
        media_index.append(
            {
                "doc_no": str(item.get("doc_no") or ""),
                "record_id": int(item.get("record_id") or 0),
                "slot": str(item.get("slot") or ""),
                "month": month,
                "path": path,
            }
        )
    index = snap.get("index") if isinstance(snap.get("index"), dict) else (_load_shard_index(cfg) or {"version": 2, "format": "khafar-monthly-shards", "covers_legacy": True})
    if isinstance(index, dict):
        months = set(index.get("months") or [])
        months.add(month)
        kept = []
        doc = str(snap.get("doc_no") or "")
        rid = int(snap.get("record_id") or 0)
        drop_uid = str(snap.get("record_uid") or "").strip()
        drop_hash = _real_verify_hash(snap.get("verify_hash"))
        dropping = bool(snap.get("allow_delete"))
        for old in index.get("media") or []:
            if not isinstance(old, dict):
                continue
            same_doc = str(old.get("doc_no") or "") == doc
            same_id = rid > 0 and int(old.get("record_id") or 0) == rid
            same_uid = bool(drop_uid) and str(old.get("record_uid") or "").strip() == drop_uid
            same_hash = bool(drop_hash) and _real_verify_hash(old.get("verify_hash")) == drop_hash
            same = same_id or same_uid or same_hash or (same_doc and same_id)
            if dropping and (same_id or same_uid or same_hash or (not drop_uid and not drop_hash and rid <= 0 and same_doc)):
                continue
            if not same:
                kept.append(old)
        kept.extend(media_index)
        index["months"] = sorted(months)
        index["media"] = [
            {
                "doc_no": str(item.get("doc_no") or ""),
                "record_id": int(item.get("record_id") or 0),
                "slot": str(item.get("slot") or ""),
                "month": str(item.get("month") or ""),
                "path": str(item.get("path") or ""),
            }
            for item in kept
            if isinstance(item, dict) and str(item.get("path") or "")
        ]
        index["covers_legacy"] = bool(index.get("covers_legacy"))
        index["uploaded_at"] = _now_label()
        try:
            tree_now = _text_shard_tree(cfg, force_refresh=True)
        except Exception:
            tree_now = {}
        seen_months = {str(m) for m in months if str(m)}
        seen_months.add(month)
        month_total = len(merged_rows)
        for rel, o_sha in (tree_now or {}).items():
            name = str(rel or "").split("/")[-1]
            if not (name.startswith("records_") and name.endswith(".json")):
                continue
            other_month = name[len("records_"):-len(".json")]
            seen_months.add(other_month)
            if other_month == month or not o_sha:
                continue
            o_raw, o_err = _fetch_blob_bytes(cfg, str(o_sha))
            if not o_err and o_raw:
                try:
                    o_rows = json.loads(o_raw.decode("utf-8"))
                    if isinstance(o_rows, list):
                        month_total += sum(1 for r in o_rows if isinstance(r, dict))
                except Exception:
                    pass
        index["months"] = sorted(seen_months)
        index["records_count"] = int(month_total)
        index_bytes = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        files["vault_shards/index.json"] = index_bytes
        files["archive_index.json"] = index_bytes
        files["vault_shards/archive_index.json"] = index_bytes
    deleted_items = snap.get("deleted_items")
    if isinstance(deleted_items, list):
        files[_DELETED_FILE] = json.dumps(deleted_items, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ok, msg, _sha = _atomic_git_commit_files(
        cfg,
        files=files,
        message=f"shard {snap.get('doc_no') or month}",
    )
    if not ok:
        return False, str(msg or "cloud_push_failed")
    docs = {
        str(item.get("doc_no") or "").strip()
        for item in merged_rows
        if isinstance(item, dict) and str(item.get("doc_no") or "").strip()
    }
    docs.update(set(snap.get("local_docs") or ()))
    _MEM_MONTH_DOCS.setdefault(month, set()).update(docs)
    if isinstance(index, dict):
        _SHARD_INDEX_CACHE = index
    _TEXT_TREE_CACHE = None
    _SHARD_TREE_CACHE = None
    return True, "ok"


def _fetch_remote_deleted_items(cfg: dict) -> list[dict]:
    tree = _cached_shard_tree(cfg)
    sha = str(tree.get(_DELETED_FILE) or "")
    if not sha:
        return []
    raw, err = _fetch_blob_bytes(cfg, sha)
    if err or not raw:
        return []
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _union_deleted_items(*groups: list) -> list[dict]:
    merged: dict[str, dict] = {}
    for group in groups:
        for item in group or []:
            if not isinstance(item, dict):
                continue
            doc = str(item.get("doc_no") or "").strip()
            vh = str(item.get("verify_hash") or "").strip()
            rid = str(item.get("record_id") or "").strip()
            if rid and rid not in ("0", "None"):
                key = f"rid:{rid}"
            elif vh:
                key = f"vh:{vh}"
            else:
                key = doc
            if not key:
                continue
            current = {
                "doc_no": doc or key,
                "record_id": rid,
                "verify_hash": vh,
                "deleted_at": str(item.get("deleted_at") or ""),
            }
            prev = merged.get(key)
            if prev is None or current["deleted_at"] >= str(prev.get("deleted_at") or ""):
                merged[key] = current
    return list(merged.values())


def _real_verify_hash(value: Any) -> str:
    text = str(value or "").strip()
    if text in {"", "-", "None", "none"}:
        return ""
    return text


def _row_matches_delete_identity(
    row: dict | None,
    *,
    record_uid: str = "",
    verify_hash: str = "",
    record_id: int = 0,
    doc_no: str = "",
) -> bool:
    data = row if isinstance(row, dict) else {}
    uid = str(record_uid or "").strip()
    vh = _real_verify_hash(verify_hash)
    rid = int(record_id or 0)
    if uid and record_uid_of(data) == uid:
        return True
    row_vh = _real_verify_hash(data.get("verify_hash"))
    if vh and row_vh and row_vh == vh:
        return True
    row_id = int(data.get("id") or data.get("record_id") or 0)
    if rid > 0 and row_id == rid:
        return True
    if uid or vh or rid > 0:
        return False
    doc = str(doc_no or "").strip()
    return bool(doc) and str(data.get("doc_no") or "").strip() == doc


def schedule_record_cloud_delete(
    record_id: int,
    doc_no: str,
    created_at: str,
    db_path: str | None = None,
    verify_hash: str = "",
    record_uid: str = "",
) -> dict:
    """يرفع شاهد الحذف وشهر المحضر في خيط خلفي مع allow_delete حتى لا يعيد السحاب السجل."""
    cfg = dict(get_vault_config() or {})
    if not cfg.get("configured"):
        return {"ok": False, "at": _now_label(), "msg": "unconfigured"}
    cfg_plain = {
        "token": str(cfg.get("token") or ""),
        "repo": str(cfg.get("repo") or ""),
        "configured": True,
    }
    dbp = str(db_path or get_unified_db_path())
    doc = str(doc_no or "").strip()
    month = _month_key(str(created_at or ""))
    try:
        known = _MEM_MONTH_DOCS.get(month)
        if isinstance(known, set) and doc:
            known.discard(doc)
    except Exception:
        pass
    snap: dict | None
    try:
        _seed_mem_month_docs(dbp)
        snap = _snapshot_record_shard(dbp, int(record_id or 0), doc, str(created_at or ""))
    except Exception:
        snap = None
    conn = db_connect(dbp)
    try:
        local_items = _deleted_items_from_conn(conn)
    finally:
        conn.close()
    if not isinstance(snap, dict):
        snap = {
            "month": month,
            "doc_no": doc,
            "record_id": int(record_id or 0),
            "month_rows": [],
            "media": [],
            "index": None,
            "skip_month": True,
        }
    snap["allow_delete"] = True
    snap["deleted_items"] = local_items
    snap["verify_hash"] = _real_verify_hash(verify_hash)
    snap["record_uid"] = str(record_uid or "").strip()

    def _job(box_cfg: dict = cfg_plain, box_snap: dict = snap, box_db: str = dbp) -> None:
        global _SHARD_TREE_CACHE
        with _record_push_lock:
            try:
                remote_items = _fetch_remote_deleted_items(box_cfg)
                union = _union_deleted_items(remote_items, box_snap.get("deleted_items") or [])
                box_snap["deleted_items"] = union
                conn2 = db_connect(box_db)
                try:
                    absorb_deleted_items(conn2, union)
                    conn2.commit()
                finally:
                    conn2.close()
                if box_snap.get("skip_month"):
                    _atomic_git_commit_files(
                        box_cfg,
                        files={
                            _DELETED_FILE: json.dumps(
                                union, ensure_ascii=False, separators=(",", ":")
                            ).encode("utf-8")
                        },
                        message=f"delete {box_snap.get('doc_no') or ''}",
                    )
                else:
                    if not isinstance(box_snap.get("index"), dict):
                        loaded = _load_shard_index(box_cfg)
                        if isinstance(loaded, dict):
                            box_snap["index"] = loaded
                    _push_one_record_shard(box_cfg, box_snap)
                dropped = str(box_snap.get("doc_no") or "").strip()
                bucket = _MEM_MONTH_DOCS.get(str(box_snap.get("month") or ""))
                still_present = False
                for item in box_snap.get("month_rows") or []:
                    if isinstance(item, dict) and str(item.get("doc_no") or "").strip() == dropped:
                        still_present = True
                        break
                if isinstance(bucket, set) and dropped and not still_present:
                    bucket.discard(dropped)
                _SHARD_TREE_CACHE = None
            except Exception:
                return

    threading.Thread(target=_job, name="khafar-record-delete", daemon=True).start()
    return {"ok": None, "at": _now_label(), "msg": "queued_delete", "allow_delete": True}


def schedule_month_text_shards_push(months: list[str], db_path: str | None = None) -> dict:
    """ارفع ملفات النصوص الشهرية المتأثرة فقط، دفعة واحدة بلا 106 طلبات."""
    cfg = dict(get_vault_config() or {})
    if not cfg.get("configured"):
        return {"ok": False, "at": _now_label(), "msg": "unconfigured"}
    wanted = sorted({str(month or "").strip() for month in (months or []) if str(month or "").strip()})
    if not wanted:
        return {"ok": False, "at": _now_label(), "msg": "no_months"}
    payload = {
        "token": str(cfg.get("token") or ""),
        "repo": str(cfg.get("repo") or ""),
        "months": wanted,
        "db_path": str(db_path or get_unified_db_path()),
    }

    def _job(box: dict = payload) -> None:
        box_cfg = {
            "token": str(box.get("token") or ""),
            "repo": str(box.get("repo") or ""),
            "configured": True,
        }
        with _record_push_lock:
            try:
                dbp = str(box.get("db_path") or "")
                for month in box.get("months") or []:
                    snap = _snapshot_month_text_shard(dbp, str(month))
                    if snap:
                        _push_month_text_shard(box_cfg, snap)
            except Exception:
                return

    threading.Thread(target=_job, name="khafar-month-text-shard", daemon=True).start()
    return {"ok": None, "at": _now_label(), "msg": "queued_month_text"}


def _snapshot_month_text_shard(db_path: str, month: str) -> dict | None:
    conn = db_connect(db_path)
    try:
        _ensure_core_tables(conn)
        conn.row_factory = sqlite3.Row
        light_cols = [
            "id", "doc_no", "form_id", "form_title", "category", "party_name", "party_id",
            "plate_no", "gps_coords", "created_at", "fields_json", "legal_text",
            "citizen_auth_mode", "officer_auth_mode", "duty_auth_mode", "verify_hash",
            "device_hash", "officer_full", "duty_full", "dept_name", "receiver_name",
            "receiver_role",
        ]
        present = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
        cols = [c for c in light_cols if c in present]
        rows: list[dict] = []
        if cols:
            for row in conn.execute(f"SELECT {', '.join(cols)} FROM records ORDER BY id"):
                item = _lighten_month_row({k: row[k] for k in row.keys()})
                if _month_key(str(item.get("created_at") or "")) == month:
                    rows.append(item)
        return {"month": month, "month_rows": rows}
    except Exception:
        return None
    finally:
        conn.close()


def _push_month_text_shard(cfg: dict, snap: dict) -> None:
    month = str(snap.get("month") or "unknown")
    try:
        _push_one_record_shard(
            cfg,
            {
                "month": month,
                "doc_no": "",
                "record_id": 0,
                "month_rows": [
                    _lighten_month_row(item) if isinstance(item, dict) else item
                    for item in (snap.get("month_rows") or [])
                ],
                "local_docs": {
                    str(item.get("doc_no") or "").strip()
                    for item in (snap.get("month_rows") or [])
                    if isinstance(item, dict) and str(item.get("doc_no") or "").strip()
                },
                "media": [],
                "index": None,
            },
        )
    except Exception:
        return


def _local_records_count(db_path: str | None = None) -> int:
    path = str(db_path or get_unified_db_path())
    conn = db_connect(path)
    try:
        row = conn.execute("SELECT COUNT(*) FROM records").fetchone()
        return int((row[0] if row else 0) or 0)
    except Exception:
        return 0
    finally:
        try:
            conn.close()
        except Exception:
            pass


def push_record_now(record_id: int, doc_no: str, created_at: str, db_path: str | None = None) -> dict:
    """ارفع هذا المحضر فوراً إلى الخزنة وأعد نتيجة واضحة بلا ابتلاع للخطأ."""
    global _LAST_RECORD_PUSH, _LAST_UPLOAD_TS
    dbp = str(db_path or get_unified_db_path())
    total = _local_records_count(dbp)
    cfg = dict(get_vault_config() or {})
    if _test_vault_root():
        cfg = {"token": "test", "repo": "test/vault", "configured": True}
    if not cfg.get("configured"):
        result = {
            "ok": False,
            "error": "الخزنة السحابية غير مُعدّة: GITHUB_VAULT_TOKEN أو GITHUB_VAULT_REPO غير موجود في Secrets.",
            "total_count": total,
            "http_code": 0,
        }
        _LAST_RECORD_PUSH = dict(result)
        return result
    try:
        _seed_mem_month_docs(dbp)
        snap = _snapshot_record_shard(
            dbp,
            int(record_id or 0),
            str(doc_no or ""),
            str(created_at or ""),
        )
        if not snap:
            result = {
                "ok": False,
                "error": "تعذّر تجهيز لقطة الرفع السحابي لهذا المحضر (لقطة فارغة أو منع تقليص الشهر).",
                "total_count": total,
                "http_code": 0,
            }
            _LAST_RECORD_PUSH = dict(result)
            return result
        with _record_push_lock:
            if _test_vault_root():
                month = str(snap.get("month") or "unknown")
                month_rows = [_ensure_stable_record_uid(row) for row in (snap.get("month_rows") or []) if isinstance(row, dict)]
                remote_rows = []
                remote_payload = _read_vault_json(cfg, f"vault_shards/records_{month}.json")
                if isinstance(remote_payload, list):
                    remote_rows = [row for row in remote_payload if isinstance(row, dict)]
                merged_rows = _merge_record_lists(remote_rows, month_rows)
                ok, msg = _commit_vault_files(
                    cfg,
                    {
                        f"vault_shards/records_{month}.json": json.dumps(
                            merged_rows, ensure_ascii=False, separators=(",", ":")
                        ).encode("utf-8")
                    },
                    f"test shard {month}",
                )
            else:
                ok, msg = _push_one_record_shard(cfg, snap)
            if ok and _test_vault_root():
                synced = sync_archive_index_after_save(dbp)
                if not synced.get("ok"):
                    ok = False
                    msg = str(synced.get("error") or "تعذر تحديث archive_index.json بعد الحفظ")
        result = {
            "ok": bool(ok),
            "error": "" if ok else str(msg or "فشل الرفع السحابي"),
            "total_count": total,
            "http_code": _http_code_from_error("" if ok else str(msg or "")),
        }
        if ok:
            _LAST_UPLOAD_TS = time.time()
        _LAST_RECORD_PUSH = dict(result)
        return result
    except Exception as exc:
        _ARCHIVE_LOG.exception("archive record cloud push failed: %s", exc)
        result = {
            "ok": False,
            "error": str(exc),
            "total_count": total,
            "http_code": 0,
        }
        _LAST_RECORD_PUSH = dict(result)
        return result


def _http_code_from_error(text: str) -> int:
    matched = re.search(r"\b(401|403|404|409|422|500|502|503)\b", str(text or ""))
    if not matched:
        return 0
    try:
        return int(matched.group(1))
    except Exception:
        return 0


def get_last_record_push() -> dict:
    return dict(_LAST_RECORD_PUSH or {})


def probe_vault_write_access() -> dict:
    """اختبر الكتابة الفعلية في مستودع الخزنة وأعد رمز HTTP وسبب الرفض إن وُجد."""
    cfg = dict(get_vault_config() or {})
    if not cfg.get("configured"):
        return {
            "ok": False,
            "error": "الخزنة غير مُعدّة: لا يوجد توكن أو اسم مستودع في Secrets.",
            "http_code": 0,
            "repo": str(cfg.get("repo") or ""),
        }
    repo = str(cfg.get("repo") or "")
    token = str(cfg.get("token") or "")
    code, payload = _github_api("GET", f"https://api.github.com/repos/{repo}", token)
    if code != 200:
        msg = (payload or {}).get("message") if isinstance(payload, dict) else f"HTTP {code}"
        return {
            "ok": False,
            "error": f"GET repo HTTP {code}: {msg}",
            "http_code": int(code or 0),
            "repo": repo,
        }
    stamp = _now_label()
    body = json.dumps(
        {"probe": True, "at": stamp, "source": "streamlit"},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    ok, msg, sha = _atomic_git_commit_files(
        cfg,
        files={"vault_probe/last_check.json": body},
        message=f"vault write probe {stamp}",
    )
    if ok:
        return {
            "ok": True,
            "error": "",
            "http_code": 200,
            "repo": repo,
            "commit": str(sha or ""),
            "at": stamp,
        }
    return {
        "ok": False,
        "error": str(msg or "فشل اختبار الكتابة"),
        "http_code": _http_code_from_error(str(msg or "")),
        "repo": repo,
        "commit": str(sha or ""),
    }


_BACKGROUND_PUSH_LOCK = threading.Lock()
_BACKGROUND_PUSH_THREADS: list[threading.Thread] = []


def push_record_in_background(record_id: int, doc_no: str, created_at: str, db_path: str | None = None) -> dict:
    """ارفع المحضر إلى GitHub في خيط خلفي. الحفظ المحلي لا ينتظر رد الشبكة."""
    cfg = dict(get_vault_config() or {})
    if _test_vault_root():
        return push_record_now(record_id, doc_no, created_at, db_path)
    if not cfg.get("configured"):
        result = push_record_now(record_id, doc_no, created_at, db_path)
        result["pending"] = False
        return result

    def _job() -> None:
        try:
            push_record_now(record_id, doc_no, created_at, db_path)
        except Exception as exc:
            _ARCHIVE_LOG.exception("archive background record push failed: %s", exc)
            global _LAST_RECORD_PUSH
            _LAST_RECORD_PUSH = {
                "ok": False,
                "error": str(exc),
                "total_count": 0,
                "http_code": 0,
                "pending": False,
            }

    worker = threading.Thread(
        target=_job,
        name=f"khafar-record-push-{int(record_id or 0)}",
        daemon=True,
    )
    with _BACKGROUND_PUSH_LOCK:
        _BACKGROUND_PUSH_THREADS.append(worker)
        if len(_BACKGROUND_PUSH_THREADS) > 24:
            _BACKGROUND_PUSH_THREADS[:] = [item for item in _BACKGROUND_PUSH_THREADS if item.is_alive()][-12:]
    worker.start()
    return {
        "ok": False,
        "pending": True,
        "error": "",
        "total_count": _local_records_count(str(db_path or get_unified_db_path())),
        "http_code": 0,
        "record_id": int(record_id or 0),
    }


def wait_background_record_pushes(timeout: float = 30.0) -> int:
    """انتظر خيوط الرفع القائمة. للاختبار فقط حتى لا يضيع الحفظ السحابي."""
    with _BACKGROUND_PUSH_LOCK:
        workers = list(_BACKGROUND_PUSH_THREADS)
    alive = 0
    for worker in workers:
        if worker.is_alive():
            worker.join(timeout)
        if worker.is_alive():
            alive += 1
    return alive


def schedule_record_cloud_push(record_id: int, doc_no: str, created_at: str, db_path: str | None = None) -> dict:
    """ارفع المحضر في الخلفية. الاختبارات ذات الخزنة المحلية تبقى متزامنة."""
    return push_record_in_background(record_id, doc_no, created_at, db_path)


def trigger_vault_backup(*, immediate: bool = False, from_visit: bool = False, wait_seconds: float = 45.0) -> dict:
    """Queue a vault backup. immediate=True runs checkpoint+upload synchronously with a safe wait budget."""
    global _PENDING_SYNC, _PENDING_IMMEDIATE, _last_visit_backup_ts
    cfg = get_vault_config()
    if not cfg.get("configured"):
        return {"ok": False, "at": _now_label(), "msg": "unconfigured"}
    if from_visit and not immediate:
        now = time.time()
        if now - float(_last_visit_backup_ts or 0) < _VISIT_BACKUP_MIN_SECONDS:
            return dict(_last_backup_status or {"ok": True, "at": _now_label(), "msg": "visit_throttled"})
        _last_visit_backup_ts = now

    if immediate:
        # لا يُنتظر الرفع على خيط الواجهة. النسخة الكاملة تبقى للزر اليدوي وفي الخلفية فقط.
        del wait_seconds
        _PENDING_SYNC = True
        _PENDING_IMMEDIATE = True
        _CFG_MEM = dict(cfg)
        _ensure_worker_started()
        _wake_event.set()
        return {"ok": None, "at": _now_label(), "msg": "queued_background"}

    _PENDING_SYNC = True
    _ensure_worker_started()
    _wake_event.set()
    return dict(_last_backup_status or {"ok": None, "at": _now_label(), "msg": "queued"})


def get_last_backup_status() -> dict:
    out = dict(_last_backup_status or {})
    if _LAST_UPLOAD_TS:
        try:
            out.setdefault(
                "last_success_at",
                datetime.fromtimestamp(_LAST_UPLOAD_TS, KSA_TZ).strftime("%Y/%m/%d - %H:%M:%S"),
            )
        except Exception:
            pass
    if "records" not in out and _MAX_LOCAL_RECS:
        out["records"] = _MAX_LOCAL_RECS
    return out


def render_local_db_download(*, key_prefix: str = "settings_local_db") -> None:
    """Prepare a full .db download only after an explicit click — never on every rerun."""
    if st is None:
        return
    ready_key = f"{key_prefix}_bytes"
    name_key = f"{key_prefix}_name"
    if st.button(
        "📦 تجهيز نسخة قاعدة البيانات للتنزيل (.db)",
        key=f"{key_prefix}_prep",
        use_container_width=True,
    ):
        path = get_unified_db_path()
        blob = b""
        try:
            if not path or not os.path.exists(path):
                st.error("ملف قاعدة البيانات غير موجود على هذا الجهاز.")
            else:
                checkpoint_wal(path)
                with open(path, "rb") as fh:
                    blob = fh.read()
                st.session_state[ready_key] = blob
                st.session_state[name_key] = "khafar-archive.db"
                st.success("تم دمج ملف WAL وتجهيز النسخة. استخدم زر التنزيل ثم فرّغ الذاكرة.")
        except Exception as exc:
            st.session_state.pop(ready_key, None)
            st.error(f"تعذر تجهيز النسخة: {exc}")
        finally:
            blob = b""
            _gc_now()
    ready = st.session_state.get(ready_key)
    if ready:
        st.download_button(
            "⬇️ تنزيل ملف قاعدة البيانات (.db)",
            data=ready,
            file_name=str(st.session_state.get(name_key) or "khafar-archive.db"),
            mime="application/octet-stream",
            key=f"{key_prefix}_dl",
            use_container_width=True,
        )
        if st.button("🧹 تفريغ النسخة من الذاكرة", key=f"{key_prefix}_drop", use_container_width=True):
            st.session_state.pop(ready_key, None)
            st.session_state.pop(name_key, None)
            _gc_now()
            st.rerun()


def render_vault_status_badge(*, key_prefix: str = "vault") -> None:
    if st is None:
        return
    try:
        _render_vault_status_badge_impl(key_prefix=key_prefix)
    except Exception:
        # Never let vault UI take down the page.
        try:
            st.caption("الخزنة السحابية غير متاحة مؤقتاً")
        except Exception:
            pass


def _render_vault_status_badge_impl(*, key_prefix: str = "vault") -> None:
    cfg = get_vault_config()
    status = get_last_backup_status()
    if cfg.get("configured"):
        bad = status.get("ok") is False
        bg = "#FEF2F2" if bad else "#0E2920"
        bd = "#B91C1C" if bad else "#34d399"
        fg = "#7F1D1D" if bad else "#ecfdf5"
        msg_txt = str(status.get("msg") or "")
        at_txt = str(status.get("at") or "")
        ok_at = str(status.get("last_success_at") or "")
        rec_n = status.get("records")
        hdr = ("تعذر الدفع السحابي: " + (msg_txt or "سبب غير محدد")) if bad else "الحفظ السحابي الدائم مفعّل (وضع الأداء السريع)"
        st.markdown(f"<div style=\"background:{bg};border:1.5px solid {bd};border-radius:12px;padding:10px 12px;margin:8px 0;color:{fg};font-weight:800;direction:rtl;text-align:right;\">{hdr}</div>", unsafe_allow_html=True)
        if bad:
            st.error("فشل آخر دفع سحابي. راجع الرسالة أعلاه ثم أعد المحاولة بزر الحفظ الآن.")
        c1, c2, c3 = st.columns([1.2, 1.2, 2.2])
        with c1:
            if st.button("\U0001f504 \u062d\u0641\u0638 \u0627\u0644\u0622\u0646", use_container_width=True, key=f"{key_prefix}_s"):
                trigger_vault_backup(immediate=True, wait_seconds=60.0)
                st.rerun()
        with c2:
            if st.button("\U0001f4e5 \u0627\u0633\u062a\u0631\u062c\u0627\u0639 \u0627\u0644\u0633\u062d\u0627\u0628\u0629", use_container_width=True, key=f"{key_prefix}_r"):
                restore_vault_if_needed(force=True)
                st.rerun()
        with c3:
            bits = []
            if ok_at:
                bits.append(f"\u0622\u062e\u0631 \u0631\u0641\u0639 \u0646\u0627\u062c\u062d: {ok_at}")
            elif at_txt:
                bits.append(at_txt)
            if rec_n is not None:
                bits.append(f"{rec_n} \u0633\u062c\u0644")
            if msg_txt:
                bits.append(msg_txt)
            if bits:
                st.caption(" | ".join(bits))
    else:
        st.markdown("<div style=\"background:#13382B;border:1.5px solid #D4AF37;border-radius:12px;padding:10px 12px;margin:8px 0;color:#FEF3C7;font-weight:700;direction:rtl;text-align:right;\">\U0001f510 \u0644\u062a\u0641\u0639\u064a\u0644 \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u062f\u0627\u0626\u0645 \u0623\u0636\u0641 GITHUB_VAULT_TOKEN \u0648 GITHUB_VAULT_REPO \u0641\u064a Streamlit Secrets</div>", unsafe_allow_html=True)


def self_test_chunked_gzip_roundtrip(*, min_raw_bytes: int = 2 * 1024 * 1024 + 64) -> dict:
    """
    Internal smoke test: gzip(level=9) → chunk ≤614400 → reassemble → SHA256 match.
    Uses a temporary payload >2MB; deletes temps on exit. No network / no secrets.
    """
    tmp_dir = tempfile.mkdtemp(prefix="khafar_vault_chunk_test_")
    out: dict[str, Any] = {"ok": False, "tmp_dir": tmp_dir}
    try:
        # Low-compressibility payload >2 MiB so gzip stays large enough to span multiple chunks.
        need = max(int(min_raw_bytes), 2 * 1024 * 1024 + 1)
        # Mix structured header with random body (gzip cannot collapse urandom).
        raw = b"KHAFAR-VAULT-CHUNK-TEST\n" + os.urandom(need)
        raw = raw[:need] if len(raw) > need else raw + os.urandom(need - len(raw))
        raw_path = os.path.join(tmp_dir, "payload.bin")
        with open(raw_path, "wb") as fh:
            fh.write(raw)
        expect = hashlib.sha256(raw).hexdigest()
        parts, meta = _gzip_chunk_payload(raw)
        assert meta["sha256"] == expect
        assert meta["total_size"] == len(raw)
        assert meta["chunk_count"] == len(parts)
        assert all(len(p) <= _CHUNK_MAX for p in parts)
        assert len(parts) >= 1
        # Persist chunks then reload (simulates disk / blob roundtrip).
        reloaded: list[bytes] = []
        for i, part in enumerate(parts):
            p = os.path.join(tmp_dir, f"part_{i:04d}.bin")
            with open(p, "wb") as fh:
                fh.write(part)
            with open(p, "rb") as fh:
                reloaded.append(fh.read())
        restored, err = _reassemble_gzip_chunks(reloaded, expect)
        if err or restored is None:
            out.update({"ok": False, "error": err or "none", "meta": meta})
            return out
        got = hashlib.sha256(restored).hexdigest()
        out.update(
            {
                "ok": got == expect,
                "sha256": got,
                "expected": expect,
                "raw_size": len(raw),
                "gzip_size": meta["gzip_size"],
                "chunk_count": meta["chunk_count"],
                "chunk_max": _CHUNK_MAX,
                "match_pct": 100.0 if got == expect else 0.0,
            }
        )
        return out
    except Exception as exc:
        out["error"] = str(exc)
        return out
    finally:
        try:
            import shutil

            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass
        out.pop("tmp_dir", None)


def cached_boot_vault(db_path: str | None = None) -> dict:
    return restore_vault_if_needed(str(db_path or get_unified_db_path()))

# === KHAFAR_LOAD_REDUCTION_PROCESS_CACHE ===
_KH_PROCESS_MERGED_DBS: set[str] = set()
_KH_PROCESS_RESTORED_DBS: dict[str, dict] = {}
_KH_PROCESS_VACUUMED_DBS: set[str] = set()


def _kh_compact_sqlite_once_if_bloated(db_file) -> None:
    key = str(db_file)
    if key in _KH_PROCESS_VACUUMED_DBS:
        return
    _KH_PROCESS_VACUUMED_DBS.add(key)
    try:
        import os as _os, sqlite3 as _sq
        if not _os.path.exists(key) or _os.path.getsize(key) < 2 * 1024 * 1024:
            return
        _c = _sq.connect(key, timeout=10)
        _fp = int(_c.execute("PRAGMA freelist_count").fetchone()[0])
        _ps = int(_c.execute("PRAGMA page_size").fetchone()[0])
        if (_fp * _ps) > (2 * 1024 * 1024):
            _c.isolation_level = None
            _c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            _c.execute("VACUUM")
        _c.isolation_level = None
        _c.execute("PRAGMA optimize")
        _c.close()
    except Exception:
        pass


if "merge_legacy_databases_into" in globals():
    _orig_merge_legacy_dbs = merge_legacy_databases_into

    def merge_legacy_databases_into(target_db_path, *args, **kwargs):
        _k = str(target_db_path or "")
        try:
            import os as _os
            if _k in _KH_PROCESS_MERGED_DBS and _os.path.exists(_k) and _os.path.getsize(_k) > 4096:
                return None
        except Exception:
            pass
        try:
            _res = _orig_merge_legacy_dbs(target_db_path, *args, **kwargs)
            _KH_PROCESS_MERGED_DBS.add(_k)
            # Skip VACUUM during boot/merge — it can stall Streamlit Cloud cold starts.
            return _res
        except Exception:
            return None


if "restore_vault_if_needed" in globals():
    _orig_restore_vault = restore_vault_if_needed

    def restore_vault_if_needed(target_db_path=None, *args, **kwargs):
        global _BOOT_RESTORED
        _k = str(target_db_path or get_unified_db_path())
        try:
            import os as _os
            # Never skip forced restores; allow smart-merge boot once per process path.
            if (
                not kwargs.get("force")
                and _k in _KH_PROCESS_RESTORED_DBS
                and _os.path.exists(_k)
                and _os.path.getsize(_k) > 4096
            ):
                return _KH_PROCESS_RESTORED_DBS[_k]
        except Exception:
            pass
        try:
            _res = _orig_restore_vault(_k if target_db_path is None else target_db_path, *args, **kwargs)
        except Exception as exc:
            _ARCHIVE_LOG.exception("archive restore wrapper failed: %s", exc)
            _res = {"restored": False, "reason": f"wrapper_guard:{exc}", "configured": False}
        if not isinstance(_res, dict):
            _res = {"restored": False, "reason": "bad_result", "configured": False}
        if restore_failed_by_exception(_res):
            return _res
        _KH_PROCESS_RESTORED_DBS[_k] = _res
        _BOOT_RESTORED = True
        return _res
# === END_KHAFAR_LOAD_REDUCTION_PROCESS_CACHE ===


_TEST_VAULT_ROOT = ""


def set_test_vault_root(path: str = "") -> None:
    """مسار خزنة تجريبية للاختبار المحلي دون لمس المستودع السحابي الحقيقي."""
    global _TEST_VAULT_ROOT
    _TEST_VAULT_ROOT = str(path or "").strip()
    if _TEST_VAULT_ROOT:
        os.environ["KHAFAR_TEST_VAULT_ROOT"] = _TEST_VAULT_ROOT
    else:
        os.environ.pop("KHAFAR_TEST_VAULT_ROOT", None)


def _test_vault_root() -> str:
    return str(os.environ.get("KHAFAR_TEST_VAULT_ROOT") or _TEST_VAULT_ROOT or "").strip()


def _github_recursive_tree(cfg: dict) -> tuple[dict[str, str], str]:
    repo = str((cfg or {}).get("repo") or "")
    token = str((cfg or {}).get("token") or "")
    _commit, base_tree, err = _get_branch_head(cfg, "main")
    if err or not base_tree:
        return {}, str(err or "no_tree")
    code, payload = _github_api(
        "GET",
        f"https://api.github.com/repos/{repo}/git/trees/{base_tree}?recursive=1",
        token,
    )
    if code != 200 or not isinstance(payload, dict):
        return {}, f"tree HTTP {code}"
    out: dict[str, str] = {}
    for node in payload.get("tree") or []:
        if not isinstance(node, dict) or str(node.get("type") or "") != "blob":
            continue
        path = str(node.get("path") or "")
        sha = str(node.get("sha") or "")
        if path and sha:
            out[path] = sha
    return out, ""


def probe_vault_http_200(cfg: dict | None = None) -> dict:
    """تحقق من اتصال الخزنة برمز HTTP 200 قبل أي حذف محلي."""
    test_root = _test_vault_root()
    if test_root:
        if os.path.isdir(test_root):
            return {"ok": True, "http_code": 200, "repo": "test-vault", "error": ""}
        return {"ok": False, "http_code": 0, "repo": "test-vault", "error": "مجلد الخزنة التجريبية غير موجود."}
    cfg = dict(cfg or get_vault_config() or {})
    if not cfg.get("configured"):
        return {
            "ok": False,
            "http_code": 0,
            "repo": str(cfg.get("repo") or ""),
            "error": "الخزنة السحابية غير مُعدّة: لا توجد Secrets أو متغيرات GITHUB_VAULT_TOKEN / GITHUB_VAULT_REPO.",
        }
    code, payload = _github_api(
        "GET",
        f"https://api.github.com/repos/{cfg['repo']}",
        str(cfg.get("token") or ""),
    )
    if code == 200:
        return {"ok": True, "http_code": 200, "repo": str(cfg.get("repo") or ""), "error": ""}
    msg = (payload or {}).get("message") if isinstance(payload, dict) else ""
    return {
        "ok": False,
        "http_code": int(code or 0),
        "repo": str(cfg.get("repo") or ""),
        "error": f"فشل الاتصال بالخزنة السحابية HTTP {code}: {msg or 'بدون رسالة'}",
    }


def _read_vault_json(cfg: dict, rel: str, tree: dict[str, str] | None = None) -> Any:
    test_root = _test_vault_root()
    if test_root:
        path = os.path.join(test_root, rel.replace("/", os.sep))
        if not os.path.isfile(path):
            return None
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    tree = tree if isinstance(tree, dict) else {}
    sha = str(tree.get(rel) or "")
    if not sha:
        return None
    raw, err = _fetch_blob_bytes(cfg, sha)
    if err or not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def _list_vault_paths(cfg: dict) -> tuple[dict[str, str], str]:
    test_root = _test_vault_root()
    if test_root:
        out: dict[str, str] = {}
        for dirpath, _dirs, files in os.walk(test_root):
            for name in files:
                abs_p = os.path.join(dirpath, name)
                rel = os.path.relpath(abs_p, test_root).replace("\\", "/")
                out[rel] = "local"
        return out, ""
    return _github_recursive_tree(cfg)


def _commit_vault_files(cfg: dict, files: dict[str, bytes], message: str) -> tuple[bool, str]:
    test_root = _test_vault_root()
    if test_root:
        for rel, raw in files.items():
            path = os.path.join(test_root, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(path) or test_root, exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(raw)
        return True, "ok"
    ok, msg, _sha = _atomic_git_commit_files(cfg, files=files, message=message)
    return bool(ok), str(msg or "")


def _month_paths_from_tree(tree: dict[str, str]) -> list[str]:
    paths = []
    for rel in tree or {}:
        name = str(rel or "").split("/")[-1]
        if name.startswith("records_") and name.endswith(".json"):
            paths.append(str(rel))
    return sorted(set(paths))


def _index_record_list(index_obj: Any) -> list[dict]:
    if isinstance(index_obj, list):
        return [row for row in index_obj if isinstance(row, dict)]
    if not isinstance(index_obj, dict):
        return []
    for key in ("records", "archive", "rows"):
        rows = index_obj.get(key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    return []


def _ensure_stable_record_uid(row: dict) -> dict:
    item = dict(row or {})
    uid = record_uid_of(item)
    if not uid:
        uid = "reb_" + record_identity_key(item).split(":", 1)[-1][:40]
    item["record_uid"] = uid
    fields = item.get("fields")
    if not isinstance(fields, dict):
        fields = _parse_fields_obj(item.get("fields_json"))
    fields = dict(fields or {})
    fields["__record_uid"] = uid
    fields["record_uid"] = uid
    if not str(fields.get("form_title") or "").strip():
        fields["form_title"] = str(item.get("form_title") or "")
    if not str(fields.get("category") or "").strip():
        fields["category"] = str(item.get("category") or "")
    if not str(fields.get("ref_no") or "").strip():
        fields["ref_no"] = str(item.get("doc_no") or "")
    if not str(fields.get("officer_name") or "").strip():
        fields["officer_name"] = str(item.get("officer_full") or "")
    if not str(fields.get("closed_at") or "").strip():
        fields["closed_at"] = str(item.get("created_at") or "")
    if not str(fields.get("unit") or "").strip():
        fields["unit"] = str(item.get("dept_name") or item.get("category") or "")
    item["fields"] = fields
    item["fields_json"] = json.dumps(fields, ensure_ascii=False)
    return item


def collect_cloud_archive_records(cfg: dict | None = None) -> dict:
    """اجمع سجلات الشهور وأي سجل إضافي في الفهرس دون دمج المحاضر المشتركة في الرقم المرجعي."""
    cfg = dict(cfg or get_vault_config() or {})
    tree, tree_err = _list_vault_paths(cfg)
    if tree_err and not tree:
        return {"ok": False, "error": tree_err, "records": [], "months": {}, "index": {}, "tree": {}}
    months: dict[str, list[dict]] = {}
    collected: list[dict] = []
    seen: set[str] = set()
    raw_months: dict[str, Any] = {}
    del_a = _read_vault_json(cfg, _DELETED_FILE, tree)
    meta_o = _read_vault_json(cfg, "vault_shards/meta.json", tree)
    del_items = _union_deleted_items(del_a if isinstance(del_a, list) else [], (meta_o.get("deleted_ids") if isinstance(meta_o, dict) else []) or [])
    del_idx = _blank_deleted_index()
    for di in del_items:
        _remember_deleted_row(del_idx, str(di.get("doc_no") or ""), di.get("record_id"), str(di.get("verify_hash") or ""))
    for rel in _month_paths_from_tree(tree):
        payload = _read_vault_json(cfg, rel, tree)
        raw_months[rel] = payload
        rows = payload if isinstance(payload, list) else []
        month_name = str(rel).split("/")[-1][len("records_"):-len(".json")]
        kept: list[dict] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            if _row_is_deleted(row, del_idx): continue
            item = _ensure_stable_record_uid(row)
            if _row_is_deleted(item, del_idx): continue
            lks = _record_logic_keys(item)
            if any(k in seen for k in lks): continue
            seen.update(lks)
            kept.append(item)
            collected.append(item)
        months[month_name] = kept
    index_obj = (
        _read_vault_json(cfg, "archive_index.json", tree)
        or _read_vault_json(cfg, "vault_shards/archive_index.json", tree)
        or _read_vault_json(cfg, "vault_shards/index.json", tree)
        or {}
    )
    extra = 0
    for row in _index_record_list(index_obj):
        if _row_is_deleted(row, del_idx): continue
        item = _ensure_stable_record_uid(row)
        if _row_is_deleted(item, del_idx): continue
        lks = _record_logic_keys(item)
        if any(k in seen for k in lks): continue
        seen.update(lks)
        month_name = _month_key(str(item.get("created_at") or ""))
        months.setdefault(month_name, []).append(item)
        collected.append(item)
        extra += 1
    return {
        "ok": True,
        "error": "",
        "records": collected,
        "months": months,
        "index": index_obj if isinstance(index_obj, dict) else {},
        "tree": tree,
        "raw_months": raw_months,
        "extra_from_index": extra,
        "deleted_ids": del_items,
    }


def _close_and_delete_sqlite(db_path: str) -> None:
    path = str(db_path or "")
    abs_p = os.path.abspath(path) if path else ""
    if abs_p:
        _TABLES_READY.discard(abs_p)
        _MERGED_PATHS.discard(abs_p)
    try:
        checkpoint_wal(path)
    except Exception:
        pass
    _gc_now()
    for suffix in ("", "-wal", "-shm", "-journal"):
        _unlink_quiet(path + suffix)


def _insert_restored_records(db_path: str, rows: list[dict], deleted_ids: list | None = None) -> int:
    conn = db_connect(db_path)
    try:
        _ensure_core_tables(conn)
        _ensure_deleted_ids(conn)
        if deleted_ids: absorb_deleted_items(conn, deleted_ids)
        _ensure_archive_media(conn)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_doc_no ON records(doc_no)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_form_id ON records(form_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_created_at ON records(created_at)"
        )
        changed = _upsert_records_smart(conn, rows)
        conn.commit()
        return int(changed or 0)
    finally:
        conn.close()


def _section_counts_for_rows(rows: list[dict]) -> dict[str, int]:
    try:
        import khafar_archive_sections as arch_sec
        return arch_sec.tally_archive_sections(rows)
    except Exception:
        return {"all": len(rows or [])}


def restore_archive_if_sqlite_empty(db_path: str | None = None) -> dict:
    """إذا كانت قاعدة SQLite الجديدة فارغة فاستعد السجلات من الخزنة السحابية الموحدة."""
    path = str(db_path or get_unified_db_path())
    local_n = 0
    if os.path.exists(path) and os.path.getsize(path) > 0:
        conn = None
        try:
            conn = db_connect(path)
            _ensure_core_tables(conn)
            local_n = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        except Exception:
            _ARCHIVE_LOG.warning("archive empty-sqlite local count failed", exc_info=True)
            local_n = 0
        finally:
            if conn is not None:
                conn.close()
    if local_n > 0:
        return {"ok": True, "restored": False, "reason": "local_not_empty", "local_count": local_n}
    probe = probe_vault_http_200()
    if not probe.get("ok"):
        return {"ok": False, "restored": False, "reason": probe.get("error") or "vault_unreachable", "http_code": probe.get("http_code")}
    packed = collect_cloud_archive_records()
    if not packed.get("ok"):
        return {"ok": False, "restored": False, "reason": packed.get("error") or "collect_failed"}
    rows = list(packed.get("records") or [])
    _insert_restored_records(path, rows, packed.get("deleted_ids"))
    if st is not None:
        try:
            st.cache_data.clear()
        except Exception:
            pass
    return {
        "ok": True,
        "restored": True,
        "reason": "empty_sqlite_restored",
        "restored_count": len(rows),
        "section_counts": _section_counts_for_rows(rows),
    }


def reset_and_rebuild_archive_from_cloud(db_path: str | None = None) -> dict:
    """احمِ الخزنة، خذ نسخة احتياطية، أعد بناء الفهرس، ثم صفّر SQLite واستعد السجلات."""
    path = str(db_path or get_unified_db_path())
    result = {
        "ok": False,
        "error": "",
        "backup_path": "",
        "restored_count": 0,
        "index_count": 0,
        "month_count": 0,
        "index_matches_months": False,
        "section_counts": {},
        "http_code": 0,
    }
    probe = probe_vault_http_200()
    result["http_code"] = int(probe.get("http_code") or 0)
    if not probe.get("ok"):
        result["error"] = str(probe.get("error") or "تعذر الاتصال بالخزنة السحابية.")
        return result

    cfg = dict(get_vault_config() or {})
    packed = collect_cloud_archive_records(cfg)
    if not packed.get("ok"):
        result["error"] = str(packed.get("error") or "تعذر قراءة ملفات الشهور السحابية.")
        return result

    stamp = datetime.now(KSA_TZ).strftime("%Y%m%d_%H%M%S")
    backup_path = f"backups/pre_rebuild_{stamp}.json"
    backup_payload = {
        "created_at": _now_label(),
        "archive_index": packed.get("index") or {},
        "months": packed.get("raw_months") or {},
        "records_collected": packed.get("records") or [],
    }
    backup_bytes = json.dumps(backup_payload, ensure_ascii=False, indent=2).encode("utf-8")
    ok_bak, bak_err = _commit_vault_files(cfg, {backup_path: backup_bytes}, f"backup before archive rebuild {stamp}")
    if not ok_bak:
        result["error"] = f"تعذر حفظ النسخة الاحتياطية السحابية: {bak_err}"
        return result
    result["backup_path"] = backup_path

    months = dict(packed.get("months") or {})
    records = list(packed.get("records") or [])
    month_total = sum(len(rows) for rows in months.values())
    index_obj = dict(packed.get("index") or {})
    media = index_obj.get("media") if isinstance(index_obj.get("media"), list) else []
    clean_index = {
        "version": 2,
        "format": "khafar-monthly-shards",
        "covers_legacy": True,
        "months": sorted(months.keys()),
        "records_count": int(month_total),
        "record_uids": [str(row.get("record_uid") or "") for row in records],
        "media": media,
        "uploaded_at": _now_label(),
        "rebuilt_at": _now_label(),
        "backup_path": backup_path,
    }
    files: dict[str, bytes] = {
        "archive_index.json": json.dumps(clean_index, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        "vault_shards/index.json": json.dumps(clean_index, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        "vault_shards/archive_index.json": json.dumps(clean_index, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
    }
    for month, rows in months.items():
        raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        files[f"vault_shards/records_{month}.json"] = raw
    ok_idx, idx_err = _commit_vault_files(cfg, files, f"rebuild unified archive index {stamp}")
    if not ok_idx:
        result["error"] = f"حُفظت النسخة الاحتياطية، لكن تعذر إعادة كتابة الفهرس السحابي: {idx_err}"
        result["backup_path"] = backup_path
        return result

    _close_and_delete_sqlite(path)
    if os.path.exists(path):
        result["error"] = "تعذر حذف ملف SQLite المحلي بعد النسخة الاحتياطية السحابية."
        return result
    _insert_restored_records(path, records, packed.get("deleted_ids"))
    if st is not None:
        try:
            st.cache_data.clear()
        except Exception:
            pass
    restored_n = 0
    conn = db_connect(path)
    try:
        restored_n = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
    finally:
        conn.close()
    result.update(
        {
            "ok": restored_n == len(records) and month_total == len(records),
            "restored_count": restored_n,
            "index_count": int(clean_index.get("records_count") or 0),
            "month_count": int(month_total),
            "index_matches_months": int(clean_index.get("records_count") or 0) == int(month_total) == restored_n,
            "section_counts": _section_counts_for_rows(records),
            "error": "" if restored_n == len(records) else f"عدد المستعاد {restored_n} لا يطابق السحابة {len(records)}",
        }
    )
    return result


def sync_archive_index_after_save(db_path: str | None = None) -> dict:
    """حدّث archive_index.json بعد حفظ محضر حتى يطابق مجموع ملفات الشهور."""
    cfg = dict(get_vault_config() or {})
    if not _test_vault_root() and not cfg.get("configured"):
        return {"ok": False, "error": "unconfigured", "records_count": 0}
    packed = collect_cloud_archive_records(cfg)
    if not packed.get("ok"):
        return {"ok": False, "error": packed.get("error") or "collect_failed", "records_count": 0}
    months = dict(packed.get("months") or {})
    records = list(packed.get("records") or [])
    month_total = sum(len(rows) for rows in months.values())
    index_obj = dict(packed.get("index") or {})
    clean_index = {
        "version": 2,
        "format": "khafar-monthly-shards",
        "covers_legacy": True,
        "months": sorted(months.keys()),
        "records_count": int(month_total),
        "record_uids": [str(row.get("record_uid") or "") for row in records],
        "media": index_obj.get("media") if isinstance(index_obj.get("media"), list) else [],
        "uploaded_at": _now_label(),
    }
    raw = json.dumps(clean_index, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    files = {
        "archive_index.json": raw,
        "vault_shards/index.json": raw,
        "vault_shards/archive_index.json": raw,
    }
    for month, rows in months.items():
        files[f"vault_shards/records_{month}.json"] = json.dumps(
            rows, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    ok, err = _commit_vault_files(cfg, files, "sync archive_index after save")
    return {
        "ok": bool(ok) and month_total == len(records),
        "error": "" if ok else err,
        "records_count": int(month_total),
        "index_matches_months": month_total == len(records),
    }


# === FAIL-SAFE PUBLIC API SHIELDS (never crash app.py / Streamlit Cloud) ===
_VAULT_SOFT_ERRORS: list[str] = []


def _vault_note_error(where: str, exc: BaseException) -> None:
    try:
        msg = f"{where}:{type(exc).__name__}:{exc}"
        _VAULT_SOFT_ERRORS.append(msg[:300])
        if len(_VAULT_SOFT_ERRORS) > 30:
            del _VAULT_SOFT_ERRORS[:-20]
        global _last_backup_status
        cur = dict(_last_backup_status or {})
        cur.setdefault("ok", False)
        cur["at"] = _now_label()
        cur["msg"] = msg[:180]
        _last_backup_status = cur
    except Exception:
        pass


def _failsafe_wrap(fn, *, fallback=None, name: str = ""):
    label = name or getattr(fn, "__name__", "vault_fn")

    def _wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            _vault_note_error(label, exc)
            if callable(fallback):
                try:
                    return fallback(*args, **kwargs)
                except Exception:
                    return None
            return fallback

    try:
        _wrapped.__name__ = getattr(fn, "__name__", label)
        _wrapped.__doc__ = getattr(fn, "__doc__", None)
    except Exception:
        pass
    return _wrapped


def _fb_restore(*args, **kwargs):
    return {"restored": False, "reason": "failsafe", "configured": False}


def _fb_backup(*args, **kwargs):
    return {"ok": False, "at": _now_label(), "msg": "failsafe"}


def _fb_status(*args, **kwargs):
    return dict(_last_backup_status or {"ok": None, "at": "", "msg": "failsafe"})


def _fb_path(*args, **kwargs):
    try:
        if os.name == "nt":
            return os.path.join(_APP_DIR, "khafar_unified.db")
    except Exception:
        pass
    return "/tmp/khafar_unified.db"


# Re-bind public entry points used by app.py so no exception escapes.
get_unified_db_path = _failsafe_wrap(get_unified_db_path, fallback=_fb_path, name="get_unified_db_path")
get_vault_config = _failsafe_wrap(get_vault_config, fallback=lambda *a, **k: {"token": "", "repo": "", "configured": False}, name="get_vault_config")
is_vault_configured = _failsafe_wrap(is_vault_configured, fallback=False, name="is_vault_configured")
merge_legacy_databases_into = _failsafe_wrap(merge_legacy_databases_into, fallback=None, name="merge_legacy_databases_into")
restore_vault_if_needed = _failsafe_wrap(restore_vault_if_needed, fallback=_fb_restore, name="restore_vault_if_needed")
trigger_vault_backup = _failsafe_wrap(trigger_vault_backup, fallback=_fb_backup, name="trigger_vault_backup")
get_last_backup_status = _failsafe_wrap(get_last_backup_status, fallback=_fb_status, name="get_last_backup_status")
render_vault_status_badge = _failsafe_wrap(render_vault_status_badge, fallback=None, name="render_vault_status_badge")
cached_boot_vault = _failsafe_wrap(cached_boot_vault, fallback=_fb_restore, name="cached_boot_vault")
export_vault_state = _failsafe_wrap(export_vault_state, fallback=lambda *a, **k: {"version": 2, "archive": []}, name="export_vault_state")
import_vault_state = _failsafe_wrap(import_vault_state, fallback=False, name="import_vault_state")
checkpoint_wal = _failsafe_wrap(checkpoint_wal, fallback=False, name="checkpoint_wal")
invalidate_remote_shard_caches = _failsafe_wrap(invalidate_remote_shard_caches, fallback=None, name="invalidate_remote_shard_caches")
get_last_shard_diag = _failsafe_wrap(get_last_shard_diag, fallback=lambda *a, **k: {}, name="get_last_shard_diag")
inspect_remote_monthly_shards = _failsafe_wrap(
    inspect_remote_monthly_shards,
    fallback=lambda *a, **k: {"configured": False, "errors": ["failsafe"], "months": [], "raw_total": 0, "unique_docs": 0},
    name="inspect_remote_monthly_shards",
)
# === END FAIL-SAFE PUBLIC API SHIELDS ===
