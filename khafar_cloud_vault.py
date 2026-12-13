# -*- coding: utf-8 -*-
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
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
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_VAULT_FILE = "khafar_vault_state.json"
_MANIFEST_FILE = "vault_manifest.json"
_CHUNK_DIR = "vault_chunks"
_CHUNK_MAX = 614400  # 600 KiB — Git Contents PUT is unsafe for large payloads
_HISTORY_RECOVERY_FILE = "vault_history_recovery.json.gz"
_VISIT_BACKUP_MIN_SECONDS = 600
_HISTORY_RECOVERY_APPLIED = False
_LAST_MANIFEST: dict[str, Any] | None = None

_backup_lock = threading.RLock()
_wake_event = threading.Event()
_worker_lock = threading.Lock()
_worker_thread: threading.Thread | None = None

_CFG_MEM: dict[str, Any] = {}
_TABLES_READY: set[str] = set()
_MERGED_PATHS: set[str] = set()
_BOOT_RESTORED = False
_LAST_RESTORE_TRY_TS = 0.0
_FETCH_ERR = ""

_LAST_REMOTE_SHA: str | None = None
_LAST_CORE_DIGEST = ""
_LAST_AUX_DIGEST = ""
_LAST_UPLOAD_TS = 0.0
_MAX_LOCAL_RECS = 0

_PENDING_SYNC = False
_PENDING_IMMEDIATE = False
_last_visit_backup_ts = 0.0
_last_backup_status: dict[str, Any] = {"ok": None, "at": "", "msg": ""}


def get_unified_db_path() -> str:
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
    if st is not None:
        try:
            s = st.secrets
            token = _secret_lookup(s, "GITHUB_VAULT_TOKEN") or _secret_lookup(s, "GITHUB_TOKEN")
            repo = _secret_lookup(s, "GITHUB_VAULT_REPO") or _secret_lookup(s, "GITHUB_REPO")
        except Exception:
            token = token or ""
            repo = repo or ""
    try:
        if not token:
            token = str(os.environ.get("GITHUB_VAULT_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
        if not repo:
            repo = str(os.environ.get("GITHUB_VAULT_REPO") or os.environ.get("GITHUB_REPO") or "").strip()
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
                    # Dedup soft content rows by JSON body + date when possible.
                    if tbl in ("accidents_daily", "violations_daily") and data.get("g_date") and data.get("row_json"):
                        hit = conn.execute(
                            f"SELECT id FROM {tbl} WHERE g_date=? AND row_json=? LIMIT 1",
                            (data.get("g_date"), data.get("row_json")),
                        ).fetchone()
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


def _row_richness(row: dict) -> tuple:
    """Higher tuple wins when merging two versions of the same logical record."""
    return (
        _truthy_len(row.get("archived_html")),
        _truthy_len(row.get("signatures_json")),
        _truthy_len(row.get("attachment_b64")),
        _truthy_len(row.get("fields_json")),
        _truthy_len(row.get("legal_text")),
        _truthy_len(row.get("verify_hash")),
        str(row.get("created_at") or ""),
        int(row.get("id") or 0),
    )


def _record_logic_keys(row: dict) -> list[str]:
    keys: list[str] = []
    doc = str(row.get("doc_no") or "").strip()
    vh = str(row.get("verify_hash") or "").strip()
    if doc:
        keys.append(f"doc:{doc}")
    if vh:
        keys.append(f"vh:{vh}")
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
                winner = data if _row_richness(data) > _row_richness(cur) else cur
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
                    try:
                        conn.execute("DETACH DATABASE legacy")
                    except Exception:
                        pass
        _MERGED_PATHS.add(abs_u)
    except Exception:
        pass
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
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        before = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    ok = import_vault_state({"archive": arch}, path, replace_if_remote_ahead=False)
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
    return out


def read_db_file_bytes(db_path: str | None = None) -> bytes | None:
    """Checkpoint WAL then return a consistent snapshot of the SQLite file."""
    path = str(db_path or get_unified_db_path())
    if not path or not os.path.exists(path):
        return None
    checkpoint_wal(path)
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        return data if data else None
    except Exception:
        return None


def _parse_html_record(html_text: str, filename: str = "") -> dict:
    """Build a minimal archive row from a saved A4/HTML export."""
    import re

    text = str(html_text or "")
    doc = ""
    vh = ""
    m = re.search(r"DOC:([^|<\s\"']+)", text, re.I)
    if m:
        doc = m.group(1).strip()
    if not doc:
        m = re.search(
            r"(?:رقم\s*(?:المعاملة|المحضر|الوثيقة)|doc[_ ]?no)\s*[:：]?\s*([^\s<]{3,80})",
            text,
            re.I,
        )
        if m:
            doc = re.sub(r"<[^>]+>", "", m.group(1)).strip()
    m = re.search(r"(KHF-[0-9A-F]{10,})", text, re.I)
    if m:
        vh = m.group(1).upper()
    if not vh:
        m = re.search(r"SEAL:([0-9A-Za-z\-]+)", text)
        if m:
            vh = m.group(1).strip()
    if not doc:
        stem = os.path.splitext(os.path.basename(filename or "import"))[0]
        doc = stem or f"HTML-{datetime.now(KSA_TZ).strftime('%y%m%d-%H%M%S')}"
    if not vh:
        vh = "KHF-" + hashlib.sha256((doc + "|" + text[:2000]).encode("utf-8")).hexdigest()[:16].upper()
    return {
        "doc_no": doc,
        "form_id": "html_import",
        "form_title": "استيراد HTML",
        "category": "مستورد",
        "party_name": "",
        "party_id": "",
        "plate_no": "",
        "gps_coords": "",
        "created_at": _now_label(),
        "fields_json": "{}",
        "legal_text": "",
        "verify_hash": vh,
        "archived_html": text,
        "signatures_json": "{}",
        "device_hash": "html-import",
    }


def import_merge_from_upload(file_name: str, file_bytes: bytes, db_path: str | None = None) -> dict:
    """Smart-merge records from a .db / .html / vault .json upload without dropping locals."""
    path = str(db_path or get_unified_db_path())
    name = str(file_name or "").lower()
    raw = bytes(file_bytes or b"")
    out: dict[str, Any] = {"ok": False, "merged": 0, "reason": "", "source": name}
    try:
        if not raw:
            out["reason"] = "empty_file"
            return out
        before = 0
        conn = None
        try:
            conn = db_connect(path)
            _ensure_core_tables(conn)
            before = int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

        payload: dict | None = None
        if (
            name.endswith(".html")
            or name.endswith(".htm")
            or raw.lstrip()[:15].lower().startswith(b"<!doctype")
            or raw.lstrip()[:6].lower().startswith(b"<html")
        ):
            try:
                html_txt = raw.decode("utf-8")
            except Exception:
                html_txt = raw.decode("utf-8", errors="replace")
            payload = {"archive": [_parse_html_record(html_txt, file_name)]}
            out["source"] = "html"
        elif name.endswith(".json") or raw.lstrip()[:1] == b"{":
            try:
                data = json.loads(raw.decode("utf-8"))
                if isinstance(data, dict) and data.get("gz"):
                    data = json.loads(gzip.decompress(base64.b64decode(str(data["gz"]))).decode("utf-8"))
                if isinstance(data, dict):
                    payload = data
                    out["source"] = "json"
            except Exception as exc:
                out["reason"] = f"json_decode:{exc}"
                return out
        else:
            # Treat as SQLite DB (or .db upload).
            fd, tmp = tempfile.mkstemp(prefix="khafar_import_", suffix=".db")
            os.close(fd)
            try:
                with open(tmp, "wb") as fh:
                    fh.write(raw)
                checkpoint_wal(tmp)
                # Validate SQLite header
                with open(tmp, "rb") as fh:
                    hdr = fh.read(16)
                if not hdr.startswith(b"SQLite format 3"):
                    out["reason"] = "not_sqlite"
                    return out
                payload = export_vault_state(tmp)
                out["source"] = "db"
            except Exception as exc:
                out["reason"] = f"db_read:{exc}"
                return out
            finally:
                for side in (tmp, tmp + "-wal", tmp + "-shm"):
                    try:
                        if os.path.exists(side):
                            os.remove(side)
                    except Exception:
                        pass

        if not payload:
            out["reason"] = "unsupported"
            return out
        ok = import_vault_state(payload, path, replace_if_remote_ahead=False)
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
        out.update(
            {
                "ok": bool(ok),
                "merged": max(0, after - before),
                "before": before,
                "after": after,
                "reason": "merged" if ok else "import_failed",
            }
        )
        if ok:
            checkpoint_wal(path)
            # Push union to cloud when credentials exist so recovery sticks.
            try:
                if is_vault_configured():
                    trigger_vault_backup(immediate=True, wait_seconds=60.0)
            except Exception:
                pass
        return out
    except Exception as exc:
        out["reason"] = f"exception:{exc}"
        out["ok"] = False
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
        return {
            "version": 2,
            "exported_at": _now_label(),
            "archive": _dump_table(conn, "records"),
            "shift_settings": _dump_table(conn, "shift_settings"),
            "device_shifts": _dump_table(conn, "device_shifts"),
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
    changed = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = {k: v for k, v in row.items() if k in existing_cols and k != "id"}
        if not data:
            continue
        doc = str(data.get("doc_no") or "").strip()
        vh = str(data.get("verify_hash") or "").strip()
        existing = None
        existing_cur = None
        if doc:
            existing_cur = conn.execute(
                "SELECT * FROM records WHERE doc_no=? ORDER BY id DESC LIMIT 1",
                (doc,),
            )
            existing = existing_cur.fetchone()
        if existing is None and vh:
            existing_cur = conn.execute(
                "SELECT * FROM records WHERE verify_hash=? ORDER BY id DESC LIMIT 1",
                (vh,),
            )
            existing = existing_cur.fetchone()
        if existing is not None and existing_cur is not None:
            colnames = [d[0] for d in (existing_cur.description or [])]
            cur = dict(zip(colnames, existing))
            winner = data if _row_richness(data) >= _row_richness(cur) else None
            if winner is None:
                continue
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
        # Prefer longer duty signature / GPS explicitly.
        if _truthy_len(data.get("duty_sig_b64")) > _truthy_len(local.get("duty_sig_b64")):
            better = dict(better)
            better["duty_sig_b64"] = data.get("duty_sig_b64")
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
        local_arch = _dump_table(conn, "records")
        remote_arch = payload.get("archive") or []
        if not isinstance(remote_arch, list):
            remote_arch = []
        remote_n = len(remote_arch)
        local_n = len(local_arch)
        merged_rows = _merge_record_lists(local_arch, remote_arch)
        # If cloud is strictly ahead/richer, seed from merged union (never shrink).
        if replace_if_remote_ahead and remote_n > local_n and len(merged_rows) >= remote_n:
            pass  # merged_rows already covers both sides
        _upsert_records_smart(conn, merged_rows)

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
    timeout: float = 90.0,
) -> tuple[int, Any]:
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "khafar-cloud-vault",
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=float(timeout or 90.0)) as resp:
            raw = resp.read().decode("utf-8")
            return int(resp.status), (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            payload = json.loads(raw) if raw else {"message": str(exc)}
        except Exception:
            payload = {"message": raw or str(exc)}
        return int(exc.code), payload
    except Exception as exc:
        return 0, {"message": str(exc)}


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
        timeout=35.0,
    )
    if bc != 200 or not isinstance(bp, dict):
        msg = (bp or {}).get("message") if isinstance(bp, dict) else f"HTTP {bc}"
        return None, f"Blob HTTP {bc}: {msg}"
    raw = _decode_blob_payload(bp)
    if raw is None:
        return None, "empty_blob"
    return raw, ""


def _find_tree_entry_sha(cfg: dict, path: str, tree_sha: str | None = None) -> tuple[str | None, str]:
    """Locate a path in the git tree (recursive) and return its blob sha."""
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
        timeout=90.0,
    )
    if code != 200 or not isinstance(tree, dict):
        return None, f"tree HTTP {code}"
    want = str(path).lstrip("/")
    for ent in tree.get("tree") or []:
        if isinstance(ent, dict) and str(ent.get("path") or "") == want and ent.get("type") == "blob":
            return (str(ent.get("sha") or "") or None), ""
    return None, ""


def _create_blob(cfg: dict, raw: bytes) -> tuple[str | None, str]:
    repo = cfg["repo"]
    token = cfg["token"]
    body = {"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"}
    code, payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/blobs",
        token,
        body,
        timeout=120.0,
    )
    if code not in (200, 201) or not isinstance(payload, dict):
        msg = (payload or {}).get("message") if isinstance(payload, dict) else f"HTTP {code}"
        return None, f"blob create {code}: {msg}"
    sha = str(payload.get("sha") or "") or None
    if not sha:
        return None, "blob create: empty sha"
    return sha, ""


def _chunk_bytes(data: bytes, chunk_max: int = _CHUNK_MAX) -> list[bytes]:
    if not data:
        return [b""]
    size = max(1, int(chunk_max or _CHUNK_MAX))
    return [data[i : i + size] for i in range(0, len(data), size)]


def _gzip_chunk_payload(raw_bytes: bytes) -> tuple[list[bytes], dict[str, Any]]:
    """gzip(level=9) then split into ≤614400-byte parts. Returns (chunks, meta)."""
    gz = gzip.compress(raw_bytes, compresslevel=9)
    digest = hashlib.sha256(raw_bytes).hexdigest()
    parts = _chunk_bytes(gz, _CHUNK_MAX)
    meta = {
        "chunk_count": len(parts),
        "total_size": len(raw_bytes),
        "gzip_size": len(gz),
        "sha256": digest,
        "encoding": "gzip",
        "compresslevel": 9,
        "chunk_max": _CHUNK_MAX,
    }
    return parts, meta


def _reassemble_gzip_chunks(parts: list[bytes], expected_sha256: str) -> tuple[bytes | None, str]:
    gz = b"".join(parts)
    try:
        raw = gzip.decompress(gz)
    except Exception as exc:
        return None, f"gunzip:{exc}"
    got = hashlib.sha256(raw).hexdigest()
    if expected_sha256 and got != str(expected_sha256).lower() and got != str(expected_sha256):
        return None, f"sha256_mismatch:{got}"
    return raw, ""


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


def _state_from_sqlite_db_bytes(db_bytes: bytes) -> tuple[dict | None, str]:
    """Import a raw SQLite .db snapshot into an in-memory vault state dict."""
    raw = bytes(db_bytes or b"")
    if not raw.startswith(b"SQLite format 3"):
        return None, "not_sqlite"
    fd, tmp = tempfile.mkstemp(prefix="khafar_vault_chunk_db_", suffix=".db")
    os.close(fd)
    try:
        with open(tmp, "wb") as fh:
            fh.write(raw)
        checkpoint_wal(tmp)
        return export_vault_state(tmp), ""
    except Exception as exc:
        return None, f"sqlite_export:{exc}"
    finally:
        for side in (tmp, tmp + "-wal", tmp + "-shm"):
            try:
                if os.path.exists(side):
                    os.remove(side)
            except Exception:
                pass


def _fetch_chunked_vault(cfg: dict, manifest: dict, tree_sha: str | None = None) -> tuple[dict | None, str]:
    """Assemble gzip chunks listed in vault_manifest.json via Blobs API."""
    chunks_meta = manifest.get("chunks") or []
    n = int(manifest.get("chunk_count") or len(chunks_meta) or 0)
    if n <= 0:
        return None, "manifest_empty_chunks"
    parts: list[bytes] = []
    for i in range(n):
        ent = chunks_meta[i] if i < len(chunks_meta) and isinstance(chunks_meta[i], dict) else {}
        blob_sha = str(ent.get("sha") or "")
        path = str(ent.get("path") or f"{_CHUNK_DIR}/part_{i:04d}.bin")
        if not blob_sha:
            blob_sha, ferr = _find_tree_entry_sha(cfg, path, tree_sha)
            if ferr or not blob_sha:
                return None, f"chunk_{i}_missing:{ferr}"
        raw, berr = _fetch_blob_bytes(cfg, blob_sha)
        if berr or raw is None:
            return None, f"chunk_{i}:{berr}"
        parts.append(raw)
    raw_payload, rerr = _reassemble_gzip_chunks(parts, str(manifest.get("sha256") or ""))
    if rerr or raw_payload is None:
        return None, rerr or "reassemble_failed"

    payload_kind = str(manifest.get("payload_kind") or "").strip().lower()
    if payload_kind in ("sqlite_db", "db", "sqlite") or raw_payload.startswith(b"SQLite format 3"):
        data, derr = _state_from_sqlite_db_bytes(raw_payload)
        if derr or not isinstance(data, dict):
            return None, derr or "sqlite_state_failed"
        return data, ""

    data = _decode_vault_payload_bytes(raw_payload)
    if not isinstance(data, dict):
        # Payload is plain UTF-8 JSON of the vault state (not the legacy gz wrapper).
        try:
            data = json.loads(raw_payload.decode("utf-8"))
        except Exception as exc:
            return None, f"state_json:{exc}"
    if not isinstance(data, dict):
        return None, "state_not_object"
    return data, ""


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
    _csha, tree_sha, err = _get_branch_head(cfg)
    if err:
        _FETCH_ERR = err
        return None, None
    man, man_sha, merr = _fetch_manifest(cfg, tree_sha)
    if merr and man is None and man_sha:
        _FETCH_ERR = merr
        return None, man_sha
    if isinstance(man, dict) and int(man.get("chunk_count") or 0) > 0:
        _LAST_MANIFEST = dict(man)
        _LAST_REMOTE_SHA = man_sha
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


def restore_vault_if_needed(db_path: str | None = None, *, force: bool = False) -> dict:
    """Smart-merge cloud vault into local DB even when db_path already exists."""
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
        now_t = time.time()
        if not force and _LAST_RESTORE_TRY_TS and (now_t - _LAST_RESTORE_TRY_TS < 30.0):
            return {"restored": False, "reason": "throttled", "configured": bool(_CFG_MEM.get("configured"))}
    except Exception as exc:
        # Fail-safe: never block app boot.
        _BOOT_RESTORED = True
        result["reason"] = f"boot_guard:{exc}"
        return result

    try:
      with _backup_lock:
        path = str(db_path or get_unified_db_path())
        if not force and _BOOT_RESTORED and os.path.exists(path):
            return {"restored": False, "reason": "already_synced", "configured": True}
        _LAST_RESTORE_TRY_TS = time.time()
        try:
            merge_legacy_databases_into(path)
        except Exception as exc:
            result["merge_legacy_error"] = str(exc)
        try:
            checkpoint_wal(path)
        except Exception:
            pass
        # Re-inject records recovered from vault git history (doc_no / verify_hash union).
        try:
            hist = apply_history_recovery_seed(path)
        except Exception as exc:
            hist = {"ok": False, "reason": f"history_error:{exc}"}
        result["history_recovery"] = hist
        cfg = get_vault_config()
        result["configured"] = bool(cfg.get("configured"))
        if not cfg.get("configured"):
            # Even without cloud creds, local history seed still applies.
            if hist.get("ok"):
                result["restored"] = True
                result["reason"] = "history_seed_only"
                result["local_after"] = hist.get("after") or 0
            else:
                result["reason"] = "unconfigured"
            _BOOT_RESTORED = True
            return result

        local_before = 0
        try:
            c0 = db_connect(path)
            _ensure_core_tables(c0)
            local_before = int(c0.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
            c0.close()
        except Exception:
            local_before = 0
        result["local_before"] = local_before

        try:
            data, _sha = _fetch_vault_file(cfg)
        except Exception as exc:
            data, _sha = None, None
            _FETCH_ERR = f"fetch_exc:{exc}"
        if _FETCH_ERR:
            _last_backup_status = {"ok": False, "at": _now_label(), "msg": _FETCH_ERR}
            result["reason"] = _FETCH_ERR
            # Critical: mark boot restored so saves never re-block on a broken cloud fetch.
            _BOOT_RESTORED = True
            return result
        if not data:
            result["reason"] = "empty_remote"
            _BOOT_RESTORED = True
            return result

        remote_n = _vault_records_count(data)
        result["remote_count"] = remote_n

        # Always pull cloud into a temp file first, then smart-merge into target.
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="khafar_vault_restore_", suffix=".db")
            os.close(fd)
            try:
                os.remove(tmp_path)
            except Exception:
                pass
            ok_tmp = import_vault_state(data, tmp_path, replace_if_remote_ahead=True)
            if not ok_tmp:
                # Fallback: merge payload directly into the live DB.
                ok = import_vault_state(data, path, replace_if_remote_ahead=True)
            else:
                # Merge temp DB tables into the live path via payload re-export semantics.
                tmp_state = export_vault_state(tmp_path)
                # Prefer the richer of local vs remote counts without discarding either side.
                if remote_n >= local_before:
                    ok = import_vault_state(tmp_state, path, replace_if_remote_ahead=True)
                else:
                    # Cloud older/smaller: still union-merge so local extras survive and
                    # any cloud-only rows (by doc_no/hash) are recovered.
                    ok = import_vault_state(tmp_state, path, replace_if_remote_ahead=False)
            result["restored"] = bool(ok)
            if not ok:
                result["reason"] = "import_failed"
                _BOOT_RESTORED = True
                return result
        finally:
            if tmp_path:
                for side in (tmp_path, tmp_path + "-wal", tmp_path + "-shm"):
                    try:
                        if os.path.exists(side):
                            os.remove(side)
                    except Exception:
                        pass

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
            rn = local_before
            result["local_after"] = rn
        result["reason"] = "merged"
        # If history seed brought rows the cloud lacked, push the union in background later —
        # never block boot/save on a synchronous re-upload here.
        hist_info = result.get("history_recovery") or {}
        if hist_info.get("ok") and int(hist_info.get("seed_rows") or 0) > 0:
            try:
                trigger_vault_backup(immediate=False)
                result["history_upload"] = {"ok": None, "msg": "queued"}
            except Exception as exc:  # noqa: BLE001
                result["history_upload"] = {"ok": False, "msg": str(exc)}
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
        return result
    except Exception as exc:
        _BOOT_RESTORED = True
        result["reason"] = f"restore_guard:{exc}"
        try:
            _last_backup_status = {"ok": False, "at": _now_label(), "msg": result["reason"]}
        except Exception:
            pass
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
    local_n = len(local_state.get("archive") or [])
    if remote_n <= 0 and not rem_data.get("archive"):
        return local_state
    # Apply remote into live DB (smart union), then re-export.
    import_vault_state(rem_data, db_path, replace_if_remote_ahead=True)
    merged = export_vault_state(db_path)
    merged_n = len(merged.get("archive") or [])
    if merged_n < max(local_n, remote_n):
        # Safety net: rebuild archive list in-memory if DB merge under-counted.
        union = _merge_record_lists(local_state.get("archive") or [], rem_data.get("archive") or [])
        merged = dict(merged)
        merged["archive"] = union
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
    parent_sha, base_tree, err = _get_branch_head(cfg, branch)
    if err and not parent_sha:
        return False, err, None

    tree_entries: list[dict[str, Any]] = []
    for path, raw in files.items():
        blob_sha, berr = _create_blob(cfg, raw)
        if berr or not blob_sha:
            return False, berr or f"blob:{path}", None
        tree_entries.append(
            {
                "path": path,
                "mode": "100644",
                "type": "blob",
                "sha": blob_sha,
            }
        )

    tree_body: dict[str, Any] = {"tree": tree_entries}
    if base_tree:
        tree_body["base_tree"] = base_tree
    tc, tree_payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/trees",
        token,
        tree_body,
        timeout=120.0,
    )
    if tc not in (200, 201) or not isinstance(tree_payload, dict):
        msg = (tree_payload or {}).get("message") if isinstance(tree_payload, dict) else f"HTTP {tc}"
        return False, f"tree {tc}: {msg}", None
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
        timeout=90.0,
    )
    if cc not in (200, 201) or not isinstance(commit_payload, dict):
        msg = (commit_payload or {}).get("message") if isinstance(commit_payload, dict) else f"HTTP {cc}"
        return False, f"commit {cc}: {msg}", None
    new_commit = str(commit_payload.get("sha") or "") or None
    if not new_commit:
        return False, "commit: empty sha", None

    ref_url = f"https://api.github.com/repos/{repo}/git/refs/heads/{branch}"
    rc, ref_payload = _github_api(
        "PATCH",
        ref_url,
        token,
        {"sha": new_commit, "force": False},
        timeout=60.0,
    )
    if rc == 404:
        # Branch missing — create it.
        rc, ref_payload = _github_api(
            "POST",
            f"https://api.github.com/repos/{repo}/git/refs",
            token,
            {"ref": f"refs/heads/{branch}", "sha": new_commit},
            timeout=60.0,
        )
    if rc not in (200, 201):
        msg = (ref_payload or {}).get("message") if isinstance(ref_payload, dict) else f"HTTP {rc}"
        return False, f"ref {rc}: {msg}", new_commit
    return True, "ok", new_commit


def _upload_vault_state(
    cfg: dict,
    state: dict,
    sha: str | None = None,
    *,
    db_path: str | None = None,
    _retry: int = 0,
) -> tuple[bool, str]:
    """
    Checkpoint → read .db bytes → gzip(level=9) → chunk ≤614400 → Git Data API atomic commit.
    Writes vault_manifest.json + vault_chunks/part_XXXX.bin (never Contents PUT for payloads).
    """
    global _LAST_REMOTE_SHA, _LAST_MANIFEST
    del sha  # Contents-API blob sha no longer drives updates; Git Data API is atomic by commit.
    dbp = str(db_path or get_unified_db_path())
    # Before reading DB: open SQLite briefly, WAL checkpoint(TRUNCATE), then close.
    checkpoint_wal(dbp)

    # Pre-merge with current remote (manifest chunks or legacy 63-record file) — never shrink.
    rem_data, rem_sha = _fetch_vault_file(cfg)
    if rem_data:
        state = _merge_state_with_remote(state, rem_data, dbp)
        if rem_sha:
            _LAST_REMOTE_SHA = rem_sha

    # Re-checkpoint after merge, then read the unified .db file bytes (preferred payload).
    checkpoint_wal(dbp)
    state = export_vault_state(dbp)
    arch_len = len((state or {}).get("archive") or [])
    now_lbl = _now_label()
    try:
        c_cnt = db_connect(dbp)
        try:
            arch_len = int(c_cnt.execute("SELECT COUNT(*) FROM records").fetchone()[0] or 0)
        finally:
            c_cnt.close()
    except Exception:
        pass

    db_bytes = read_db_file_bytes(dbp)
    payload_kind = "sqlite_db"
    if db_bytes and db_bytes.startswith(b"SQLite format 3"):
        raw_bytes = db_bytes
    else:
        # Fallback: JSON vault state bytes if the DB file cannot be snapshotted.
        raw_bytes, arch_len, now_lbl = _pack_vault_raw_bytes(state)
        payload_kind = "vault_json"

    parts, meta = _gzip_chunk_payload(raw_bytes)

    chunk_entries: list[dict[str, Any]] = []
    for i, part in enumerate(parts):
        if len(part) > _CHUNK_MAX:
            return False, f"chunk_{i}_too_large:{len(part)}"
        path = f"{_CHUNK_DIR}/part_{i:04d}.bin"
        blob_sha, berr = _create_blob(cfg, part)
        if berr or not blob_sha:
            return False, berr or f"chunk blob:{path}"
        chunk_entries.append(
            {
                "index": i,
                "path": path,
                "size": len(part),
                "sha": blob_sha,
            }
        )

    manifest = {
        "version": 2,
        "format": "khafar-vault-chunked-gzip",
        "payload_kind": payload_kind,
        "chunk_count": meta["chunk_count"],
        "parts": meta["chunk_count"],
        "total_size": meta["total_size"],
        "gzip_size": meta["gzip_size"],
        "compressed_size": meta["gzip_size"],
        "original_size": meta["total_size"],
        "sha256": meta["sha256"],
        "records_count": arch_len,
        "uploaded_at": now_lbl,
        "encoding": "gzip",
        "compresslevel": 9,
        "chunk_max": _CHUNK_MAX,
        "chunks": chunk_entries,
        "part_names": [str(e["path"]) for e in chunk_entries],
        "legacy_file": _VAULT_FILE,
    }
    man_bytes = json.dumps(manifest, ensure_ascii=False, separators=(",", ":"), indent=2).encode("utf-8")

    repo = cfg["repo"]
    token = cfg["token"]
    parent_sha, base_tree, err = _get_branch_head(cfg, "main")
    if err and not parent_sha:
        return False, err

    tree_entries: list[dict[str, Any]] = []
    for ent in chunk_entries:
        tree_entries.append(
            {
                "path": ent["path"],
                "mode": "100644",
                "type": "blob",
                "sha": ent["sha"],
            }
        )
    man_sha, merr = _create_blob(cfg, man_bytes)
    if merr or not man_sha:
        return False, merr or "manifest blob"
    tree_entries.append(
        {
            "path": _MANIFEST_FILE,
            "mode": "100644",
            "type": "blob",
            "sha": man_sha,
        }
    )

    # Drop obsolete higher-index chunk files left from a previous larger backup.
    keep_paths = {str(e["path"]) for e in chunk_entries} | {_MANIFEST_FILE}
    if base_tree:
        try:
            trc, trp = _github_api(
                "GET",
                f"https://api.github.com/repos/{repo}/git/trees/{base_tree}?recursive=1",
                token,
                timeout=90.0,
            )
            if trc == 200 and isinstance(trp, dict):
                for node in trp.get("tree") or []:
                    if not isinstance(node, dict):
                        continue
                    if str(node.get("type") or "") != "blob":
                        continue
                    path = str(node.get("path") or "")
                    if path.startswith(f"{_CHUNK_DIR}/") and path.endswith(".bin") and path not in keep_paths:
                        tree_entries.append(
                            {
                                "path": path,
                                "mode": "100644",
                                "type": "blob",
                                "sha": None,
                            }
                        )
        except Exception:
            pass

    tree_body: dict[str, Any] = {"tree": tree_entries}
    if base_tree:
        tree_body["base_tree"] = base_tree
    tc, tree_payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/trees",
        token,
        tree_body,
        timeout=120.0,
    )
    if tc not in (200, 201) or not isinstance(tree_payload, dict):
        msg = (tree_payload or {}).get("message") if isinstance(tree_payload, dict) else f"HTTP {tc}"
        return False, f"tree {tc}: {msg}"
    new_tree = str(tree_payload.get("sha") or "") or None
    if not new_tree:
        return False, "tree: empty sha"

    commit_body: dict[str, Any] = {
        "message": f"vault chunked sync {now_lbl} ({arch_len} docs, {meta['chunk_count']} parts)",
        "tree": new_tree,
    }
    if parent_sha:
        commit_body["parents"] = [parent_sha]
    cc, commit_payload = _github_api(
        "POST",
        f"https://api.github.com/repos/{repo}/git/commits",
        token,
        commit_body,
        timeout=90.0,
    )
    if cc not in (200, 201) or not isinstance(commit_payload, dict):
        if _retry < 1 and (
            cc in (409, 422) or "conflict" in str((commit_payload or {}).get("message") or "").lower()
        ):
            rem2, _ = _fetch_vault_file(cfg)
            if rem2:
                state = _merge_state_with_remote(state, rem2, dbp)
                return _upload_vault_state(cfg, state, None, db_path=dbp, _retry=_retry + 1)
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
        timeout=60.0,
    )
    if rc == 422 and _retry < 1:
        rem2, _ = _fetch_vault_file(cfg)
        if rem2:
            state = _merge_state_with_remote(state, rem2, dbp)
            return _upload_vault_state(cfg, state, None, db_path=dbp, _retry=_retry + 1)
        msg = (ref_payload or {}).get("message") if isinstance(ref_payload, dict) else f"HTTP {rc}"
        return False, f"ref {rc}: {msg}"
    if rc == 404:
        rc, ref_payload = _github_api(
            "POST",
            f"https://api.github.com/repos/{repo}/git/refs",
            token,
            {"ref": "refs/heads/main", "sha": new_commit},
            timeout=60.0,
        )
    if rc not in (200, 201):
        msg = (ref_payload or {}).get("message") if isinstance(ref_payload, dict) else f"HTTP {rc}"
        return False, f"ref {rc}: {msg}"

    _LAST_REMOTE_SHA = man_sha
    _LAST_MANIFEST = dict(manifest)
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
                try:
                    restore_vault_if_needed(dbp, force=True)
                except Exception:
                    pass
                # Never block uploads on a failed/partial restore — local data must still sync.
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
            ok, msg = _upload_vault_state(ac, state, _LAST_REMOTE_SHA, db_path=dbp)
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
            status = {"ok": False, "at": _now_label(), "msg": str(exc)}
            _last_backup_status = status
            return status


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
        # Durable path for save_record_to_db: checkpoint + upload on this thread,
        # with a bounded wait so Streamlit requests cannot hang forever.
        result_box: dict[str, Any] = {"status": None, "err": None}

        def _sync_job() -> None:
            try:
                checkpoint_wal(get_unified_db_path())
                result_box["status"] = _run_backup(cfg, force_upload=True)
            except Exception as exc:  # noqa: BLE001 — surface to waiter
                result_box["err"] = str(exc)

        th = threading.Thread(target=_sync_job, name="khafar-vault-sync", daemon=True)
        th.start()
        th.join(timeout=max(5.0, float(wait_seconds or 45.0)))
        if th.is_alive():
            # Upload still running; keep worker path as safety net.
            _PENDING_SYNC = True
            _PENDING_IMMEDIATE = True
            _ensure_worker_started()
            _wake_event.set()
            return {"ok": False, "at": _now_label(), "msg": "timeout_queued"}
        if result_box.get("err"):
            _PENDING_SYNC = True
            _PENDING_IMMEDIATE = True
            _ensure_worker_started()
            _wake_event.set()
            return {"ok": False, "at": _now_label(), "msg": f"fallback_async:{result_box['err']}"}
        return dict(result_box.get("status") or get_last_backup_status())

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
        bg = "#3B1219" if bad else "#0E2920"
        bd = "#F87171" if bad else "#34d399"
        msg_txt = str(status.get("msg") or "")
        at_txt = str(status.get("at") or "")
        ok_at = str(status.get("last_success_at") or "")
        rec_n = status.get("records")
        hdr = ("\u26a0\ufe0f " + msg_txt) if bad else "\u2601\ufe0f \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u0633\u062d\u0627\u0628\u064a \u0627\u0644\u062f\u0627\u0626\u0645 \u0645\u0641\u0639\u0651\u0644 (\u0648\u0636\u0639 \u0627\u0644\u0623\u062f\u0627\u0621 \u0627\u0644\u0633\u0631\u064a\u0639 \u26a1)"
        st.markdown(f"<div style=\"background:{bg};border:1.5px solid {bd};border-radius:12px;padding:10px 12px;margin:8px 0;color:#ecfdf5;font-weight:800;direction:rtl;text-align:right;\">{hdr}</div>", unsafe_allow_html=True)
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

    # Local full-DB export / smart import (available with or without cloud vault).
    st.markdown(
        "<div style=\"margin:6px 0 2px;color:#064e3b;font-weight:800;direction:rtl;text-align:right;\">\u0646\u0633\u062e\u0629 \u0645\u062d\u0644\u064a\u0629 \u0648\u062f\u0645\u062c \u0633\u062c\u0644\u0627\u062a</div>",
        unsafe_allow_html=True,
    )
    d1, d2 = st.columns([1, 1])
    with d1:
        db_bytes = None
        try:
            db_bytes = read_db_file_bytes()
        except Exception:
            db_bytes = None
        stamp = datetime.now(KSA_TZ).strftime("%Y%m%d-%H%M%S")
        try:
            st.download_button(
                label="\U0001f4e5 \u062a\u0646\u0632\u064a\u0644 \u0646\u0633\u062e\u0629 \u0643\u0627\u0645\u0644\u0629 \u0645\u0646 \u0642\u0627\u0639\u062f\u0629 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a (.db) \u0639\u0644\u0649 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631",
                data=db_bytes or b"",
                file_name=f"khafar_unified_{stamp}.db",
                mime="application/x-sqlite3",
                use_container_width=True,
                key=f"{key_prefix}_dl_db",
                disabled=not bool(db_bytes),
            )
        except Exception as exc:  # noqa: BLE001
            st.error(f"\u062a\u0639\u0630\u0651\u0631 \u0627\u0644\u062a\u0646\u0632\u064a\u0644: {exc}")
    with d2:
        try:
            up = st.file_uploader(
                "\U0001f4e4 \u0627\u0633\u062a\u064a\u0631\u0627\u062f \u0648\u062f\u0645\u062c \u0633\u062c\u0644\u0627\u062a \u0645\u0646 \u0645\u0644\u0641 (.db \u0623\u0648 .html)",
                type=["db", "sqlite", "sqlite3", "html", "htm", "json"],
                key=f"{key_prefix}_up_merge",
            )
        except Exception as exc:  # noqa: BLE001
            up = None
            st.error(f"\u062a\u0639\u0630\u0651\u0631 \u0623\u062f\u0627\u0629 \u0627\u0644\u0631\u0641\u0639: {exc}")
        if up is not None and st.button(
            "\U0001f4e4 \u0627\u0633\u062a\u064a\u0631\u0627\u062f \u0648\u062f\u0645\u062c \u0633\u062c\u0644\u0627\u062a \u0645\u0646 \u0645\u0644\u0641 (.db \u0623\u0648 .html)",
            use_container_width=True,
            key=f"{key_prefix}_do_merge",
        ):
            try:
                result = import_merge_from_upload(getattr(up, "name", "upload"), up.getvalue())
                if result.get("ok"):
                    st.success(
                        f"\u062a\u0645 \u0627\u0644\u062f\u0645\u062c: +{result.get('merged', 0)} "
                        f"(\u0642\u0628\u0644 {result.get('before')} \u2192 \u0628\u0639\u062f {result.get('after')})"
                    )
                    st.rerun()
                else:
                    st.error(f"\u0641\u0634\u0644 \u0627\u0644\u0627\u0633\u062a\u064a\u0631\u0627\u062f: {result.get('reason')}")
            except Exception as exc:  # noqa: BLE001 — surface any decode/merge failure safely
                st.error(f"\u0641\u0634\u0644 \u0627\u0644\u0627\u0633\u062a\u064a\u0631\u0627\u062f: {exc}")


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
            try:
                _kh_compact_sqlite_once_if_bloated(target_db_path)
            except Exception:
                pass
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
            _BOOT_RESTORED = True
            _res = {"restored": False, "reason": f"wrapper_guard:{exc}", "configured": False}
        if not isinstance(_res, dict):
            _res = {"restored": False, "reason": "bad_result", "configured": False}
        _KH_PROCESS_RESTORED_DBS[_k] = _res
        try:
            _kh_compact_sqlite_once_if_bloated(_k)
        except Exception:
            pass
        _BOOT_RESTORED = True
        return _res
# === END_KHAFAR_LOAD_REDUCTION_PROCESS_CACHE ===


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
    global _BOOT_RESTORED
    _BOOT_RESTORED = True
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
read_db_file_bytes = _failsafe_wrap(read_db_file_bytes, fallback=None, name="read_db_file_bytes")
export_vault_state = _failsafe_wrap(export_vault_state, fallback=lambda *a, **k: {"version": 2, "archive": []}, name="export_vault_state")
import_vault_state = _failsafe_wrap(import_vault_state, fallback=False, name="import_vault_state")
import_merge_from_upload = _failsafe_wrap(
    import_merge_from_upload,
    fallback=lambda *a, **k: {"ok": False, "reason": "failsafe", "merged": 0},
    name="import_merge_from_upload",
)
checkpoint_wal = _failsafe_wrap(checkpoint_wal, fallback=False, name="checkpoint_wal")
# === END FAIL-SAFE PUBLIC API SHIELDS ===
