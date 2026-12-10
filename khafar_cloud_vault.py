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
_VISIT_BACKUP_MIN_SECONDS = 600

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


def get_vault_config() -> dict:
    global _CFG_MEM
    if _CFG_MEM.get("configured"):
        return dict(_CFG_MEM)
    token = ""
    repo = ""
    if st is not None:
        try:
            s = st.secrets
            token = str(s.get("GITHUB_VAULT_TOKEN") or s.get("GITHUB_TOKEN") or "").strip()
            repo = str(s.get("GITHUB_VAULT_REPO") or s.get("GITHUB_REPO") or "").strip()
        except Exception:
            pass
    if not token:
        token = str(os.environ.get("GITHUB_VAULT_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if not repo:
        repo = str(os.environ.get("GITHUB_VAULT_REPO") or os.environ.get("GITHUB_REPO") or "").strip()
    if token and not repo:
        repo = "fhadvpn-byte/khafar-data-vault"
    repo = repo.replace("https://github.com/", "").replace(".git", "").strip("/")
    cfg = {"token": token, "repo": repo, "configured": bool(token and repo and "/" in repo)}
    if cfg["configured"]:
        _CFG_MEM = dict(cfg)
    return cfg


def is_vault_configured() -> bool:
    return bool(get_vault_config().get("configured"))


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


def export_vault_state(db_path: str | None = None) -> dict:
    path = str(db_path or get_unified_db_path())
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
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


def import_vault_state(payload: dict, db_path: str | None = None) -> bool:
    if not isinstance(payload, dict):
        return False
    path = str(db_path or get_unified_db_path())
    conn = None
    try:
        conn = db_connect(path)
        _ensure_core_tables(conn)
        _upsert_rows(conn, "records", payload.get("archive") or [], pk="id")
        _upsert_rows(conn, "shift_settings", payload.get("shift_settings") or [], pk="id")
        _upsert_rows(conn, "device_shifts", payload.get("device_shifts") or [], pk="device_hash")
        _upsert_rows(conn, "manager_settings", payload.get("manager_settings") or [], pk="id")
        _upsert_rows(conn, "khafar_visits", payload.get("khafar_visits") or [], pk="id")
        _upsert_rows(conn, "khafar_doc_events", payload.get("khafar_doc_events") or [], pk="doc_no")
        _upsert_rows(conn, "khafar_stats_meta", payload.get("khafar_stats_meta") or [], pk="key")
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn is not None:
            conn.close()


def _github_api(method: str, url: str, token: str, body: dict | None = None) -> tuple[int, Any]:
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
        with urllib.request.urlopen(req, timeout=45) as resp:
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


def _get_remote_file_sha(cfg: dict) -> tuple[str | None, str]:
    repo = cfg["repo"]
    token = cfg["token"]
    code, items = _github_api("GET", f"https://api.github.com/repos/{repo}/contents", token)
    if code == 404:
        rc, _ = _github_api("GET", f"https://api.github.com/repos/{repo}", token)
        if rc == 404:
            rn = repo.split("/")[-1]
            cc, _ = _github_api("POST", "https://api.github.com/user/repos", token, {"name": rn, "private": True, "auto_init": True})
            if cc not in (200, 201):
                return None, f"Repo {repo} missing (404)"
        return None, ""
    if code != 200 or not isinstance(items, list):
        msg = (items or {}).get("message") if isinstance(items, dict) else f"HTTP {code}"
        return None, f"GitHub {code}: {msg}"
    entry = next((x for x in items if isinstance(x, dict) and x.get("name") == _VAULT_FILE), None)
    if not entry:
        return None, ""
    return (str(entry.get("sha") or "") or None), ""


def _fetch_vault_file(cfg: dict) -> tuple[dict | None, str | None]:
    global _FETCH_ERR, _LAST_REMOTE_SHA
    _FETCH_ERR = ""
    repo = cfg["repo"]
    token = cfg["token"]
    sha, err = _get_remote_file_sha(cfg)
    if err:
        _FETCH_ERR = err
        return None, None
    if not sha:
        return None, None
    _LAST_REMOTE_SHA = sha
    bc, bp = _github_api("GET", f"https://api.github.com/repos/{repo}/git/blobs/{sha}", token)
    if bc != 200 or not isinstance(bp, dict):
        _FETCH_ERR = f"Blob HTTP {bc}"
        return None, sha
    cb64 = "".join(str(bp.get("content") or "").split())
    if not cb64:
        return None, sha
    try:
        raw = base64.b64decode(cb64)
        if raw[:2] == bytes([31, 139]):
            raw = gzip.decompress(raw)
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict) and data.get("gz"):
            unz = gzip.decompress(base64.b64decode(str(data["gz"])))
            data = json.loads(unz.decode("utf-8"))
        return (data if isinstance(data, dict) else None), sha
    except Exception as exc:
        _FETCH_ERR = f"Decode error: {exc}"
        return None, sha


def restore_vault_if_needed(db_path: str | None = None, *, force: bool = False) -> dict:
    global _BOOT_RESTORED, _LAST_RESTORE_TRY_TS, _LAST_CORE_DIGEST, _LAST_AUX_DIGEST, _MAX_LOCAL_RECS, _LAST_UPLOAD_TS, _last_backup_status
    path = str(db_path or get_unified_db_path())
    if not force and _BOOT_RESTORED and os.path.exists(path):
        return {"restored": False, "reason": "already_synced", "configured": True}
    now_t = time.time()
    if not force and _LAST_RESTORE_TRY_TS and (now_t - _LAST_RESTORE_TRY_TS < 30.0):
        return {"restored": False, "reason": "throttled", "configured": bool(_CFG_MEM.get("configured"))}

    result = {"restored": False, "reason": "", "configured": False}
    with _backup_lock:
        if not force and _BOOT_RESTORED and os.path.exists(path):
            return {"restored": False, "reason": "already_synced", "configured": True}
        _LAST_RESTORE_TRY_TS = time.time()
        merge_legacy_databases_into(path)
        cfg = get_vault_config()
        result["configured"] = bool(cfg.get("configured"))
        if not cfg.get("configured"):
            result["reason"] = "unconfigured"
            return result
        data, _sha = _fetch_vault_file(cfg)
        if _FETCH_ERR:
            _last_backup_status = {"ok": False, "at": _now_label(), "msg": _FETCH_ERR}
            result["reason"] = _FETCH_ERR
            return result
        if data:
            ok = import_vault_state(data, path)
            result["restored"] = bool(ok)
            if not ok:
                result["reason"] = "import_failed"
                return result
        _BOOT_RESTORED = True
        cd, ad, rn = _compute_digests(path)
        _LAST_CORE_DIGEST = cd
        _LAST_AUX_DIGEST = ad
        _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn)
        _LAST_UPLOAD_TS = time.time()
        _last_backup_status = {
            "ok": True,
            "at": _now_label(),
            "msg": f"\u062c\u0627\u0647\u0632 \u0648\u0645\u062a\u0632\u0627\u0645\u0646 ({rn} \u0633\u062c\u0644)",
        }
        return result


def _upload_vault_state(cfg: dict, state: dict, sha: str | None = None) -> tuple[bool, str]:
    global _LAST_REMOTE_SHA
    repo = cfg["repo"]
    token = cfg["token"]
    url = f"https://api.github.com/repos/{repo}/contents/{_VAULT_FILE}"
    arch_len = len(state.get("archive") or [])
    now_lbl = _now_label()
    raw_bytes = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gz_b64 = base64.b64encode(gzip.compress(raw_bytes, 1)).decode("ascii")
    wrapped = json.dumps({"version": 2, "exported_at": now_lbl, "records_count": arch_len, "gz": gz_b64}).encode("utf-8")
    use_sha = sha or _LAST_REMOTE_SHA
    if not use_sha:
        use_sha, err = _get_remote_file_sha(cfg)
        if err:
            return False, err
    body: dict[str, Any] = {
        "message": f"vault sync {now_lbl} ({arch_len} docs)",
        "content": base64.b64encode(wrapped).decode("ascii"),
        "branch": "main",
    }
    if use_sha:
        body["sha"] = use_sha
    code, payload = _github_api("PUT", url, token, body)
    if code in (200, 201):
        new_sha = str(((payload or {}).get("content") or {}).get("sha") or "") if isinstance(payload, dict) else ""
        if new_sha:
            _LAST_REMOTE_SHA = new_sha
        return True, "\u062a\u0645 \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u0633\u062d\u0627\u0628\u064a"
    if code in (409, 422):
        rem_data, fresh_sha = _fetch_vault_file(cfg)
        if rem_data:
            import_vault_state(rem_data, get_unified_db_path())
            merged = export_vault_state(get_unified_db_path())
            m_len = len(merged.get("archive") or [])
            m_raw = json.dumps(merged, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            m_gz = base64.b64encode(gzip.compress(m_raw, 1)).decode("ascii")
            m_wrap = json.dumps({"version": 2, "exported_at": _now_label(), "records_count": m_len, "gz": m_gz}).encode("utf-8")
            body["content"] = base64.b64encode(m_wrap).decode("ascii")
        if fresh_sha:
            body["sha"] = fresh_sha
        else:
            body.pop("sha", None)
        c2, p2 = _github_api("PUT", url, token, body)
        if c2 in (200, 201):
            new_sha2 = str(((p2 or {}).get("content") or {}).get("sha") or "") if isinstance(p2, dict) else ""
            if new_sha2:
                _LAST_REMOTE_SHA = new_sha2
            return True, "\u062a\u0645 \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u0633\u062d\u0627\u0628\u064a"
        return False, str((p2 or {}).get("message") or f"HTTP {c2}")
    return False, str((payload or {}).get("message") or f"HTTP {code}")


def _run_backup(cfg: dict | None = None, *, force_upload: bool = False) -> None:
    global _last_backup_status, _LAST_CORE_DIGEST, _LAST_AUX_DIGEST, _LAST_UPLOAD_TS, _MAX_LOCAL_RECS
    with _backup_lock:
        try:
            ac = cfg if (cfg and cfg.get("configured")) else get_vault_config()
            if not ac.get("configured"):
                return
            dbp = get_unified_db_path()
            if not _BOOT_RESTORED:
                restore_vault_if_needed(dbp, force=True)
                if not _BOOT_RESTORED:
                    return
            cd, ad, rn = _compute_digests(dbp)
            _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn)
            if not force_upload:
                core_changed = bool(cd and cd != _LAST_CORE_DIGEST)
                aux_due = bool(ad and ad != _LAST_AUX_DIGEST and (time.time() - _LAST_UPLOAD_TS >= _VISIT_BACKUP_MIN_SECONDS))
                if not core_changed and not aux_due:
                    return
                if rn == 0 and _MAX_LOCAL_RECS == 0:
                    return
            state = export_vault_state(dbp)
            arch_n = len(state.get("archive") or [])
            ok, msg = _upload_vault_state(ac, state, _LAST_REMOTE_SHA)
            if ok:
                cd2, ad2, rn2 = _compute_digests(dbp)
                _LAST_CORE_DIGEST = cd2
                _LAST_AUX_DIGEST = ad2
                _MAX_LOCAL_RECS = max(_MAX_LOCAL_RECS, rn2)
                _LAST_UPLOAD_TS = time.time()
            _last_backup_status = {"ok": ok, "at": _now_label(), "msg": f"{msg} ({arch_n} \u0633\u062c\u0644)" if ok else msg}
        except Exception as exc:
            _last_backup_status = {"ok": False, "at": _now_label(), "msg": str(exc)}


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


def trigger_vault_backup(*, immediate: bool = False, from_visit: bool = False) -> None:
    global _PENDING_SYNC, _PENDING_IMMEDIATE, _last_visit_backup_ts
    cfg = get_vault_config()
    if not cfg.get("configured"):
        return
    if from_visit and not immediate:
        now = time.time()
        if now - float(_last_visit_backup_ts or 0) < _VISIT_BACKUP_MIN_SECONDS:
            return
        _last_visit_backup_ts = now
    _PENDING_SYNC = True
    if immediate:
        _PENDING_IMMEDIATE = True
    _ensure_worker_started()
    _wake_event.set()


def get_last_backup_status() -> dict:
    return dict(_last_backup_status or {})


def render_vault_status_badge(*, key_prefix: str = "vault") -> None:
    if st is None:
        return
    cfg = get_vault_config()
    status = get_last_backup_status()
    if cfg.get("configured"):
        bad = status.get("ok") is False
        bg = "#3B1219" if bad else "#0E2920"
        bd = "#F87171" if bad else "#34d399"
        msg_txt = str(status.get("msg") or "")
        at_txt = str(status.get("at") or "")
        hdr = ("\u26a0\ufe0f " + msg_txt) if bad else "\u2601\ufe0f \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u0633\u062d\u0627\u0628\u064a \u0627\u0644\u062f\u0627\u0626\u0645 \u0645\u0641\u0639\u0651\u0644 (\u0648\u0636\u0639 \u0627\u0644\u0623\u062f\u0627\u0621 \u0627\u0644\u0633\u0631\u064a\u0639 \u26a1)"
        st.markdown(f"<div style=\"background:{bg};border:1.5px solid {bd};border-radius:12px;padding:10px 12px;margin:8px 0;color:#ecfdf5;font-weight:800;direction:rtl;text-align:right;\">{hdr}</div>", unsafe_allow_html=True)
        c1, c2, c3 = st.columns([1.2, 1.2, 2.2])
        with c1:
            if st.button("\U0001f504 \u062d\u0641\u0638 \u0627\u0644\u0622\u0646", use_container_width=True, key=f"{key_prefix}_s"):
                _run_backup(cfg, force_upload=True)
                st.rerun()
        with c2:
            if st.button("\U0001f4e5 \u0627\u0633\u062a\u0631\u062c\u0627\u0639 \u0627\u0644\u0633\u062d\u0627\u0628\u0629", use_container_width=True, key=f"{key_prefix}_r"):
                restore_vault_if_needed(force=True)
                st.rerun()
        with c3:
            if at_txt:
                st.caption(f"{at_txt} | {msg_txt}")
    else:
        st.markdown("<div style=\"background:#13382B;border:1.5px solid #D4AF37;border-radius:12px;padding:10px 12px;margin:8px 0;color:#FEF3C7;font-weight:700;direction:rtl;text-align:right;\">\U0001f510 \u0644\u062a\u0641\u0639\u064a\u0644 \u0627\u0644\u062d\u0641\u0638 \u0627\u0644\u062f\u0627\u0626\u0645 \u0623\u0636\u0641 GITHUB_VAULT_TOKEN \u0648 GITHUB_VAULT_REPO \u0641\u064a Streamlit Secrets</div>", unsafe_allow_html=True)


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
        _k = str(target_db_path)
        try:
            import os as _os
            if _k in _KH_PROCESS_MERGED_DBS and _os.path.exists(_k) and _os.path.getsize(_k) > 4096:
                return {"cached": True, "merged": 0}
        except Exception:
            pass
        _res = _orig_merge_legacy_dbs(target_db_path, *args, **kwargs)
        _KH_PROCESS_MERGED_DBS.add(_k)
        _kh_compact_sqlite_once_if_bloated(target_db_path)
        return _res


if "restore_vault_if_needed" in globals():
    _orig_restore_vault = restore_vault_if_needed

    def restore_vault_if_needed(target_db_path, *args, **kwargs):
        _k = str(target_db_path)
        try:
            import os as _os
            if not kwargs.get("force") and _k in _KH_PROCESS_RESTORED_DBS and _os.path.exists(_k) and _os.path.getsize(_k) > 4096:
                return _KH_PROCESS_RESTORED_DBS[_k]
        except Exception:
            pass
        _res = _orig_restore_vault(target_db_path, *args, **kwargs)
        if isinstance(_res, dict):
            _KH_PROCESS_RESTORED_DBS[_k] = _res
        else:
            _KH_PROCESS_RESTORED_DBS[_k] = {"ok": True}
        _kh_compact_sqlite_once_if_bloated(target_db_path)
        return _res
# === END_KHAFAR_LOAD_REDUCTION_PROCESS_CACHE ===
