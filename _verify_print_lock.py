#!/usr/bin/env python3
"""قفل الطباعة والبصمة: مطابقة SHA-256 ومنع أي انحراف في ملفات/قواعد الطباعة والتوقيع."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
HASH_FILE = ROOT / ".cursor" / "print-lock-hashes.json"

LOCKED_FILES = (
    "khafar_pdf.py",
    "khafar_pdf_gate.py",
    "khafar_print_portal.py",
    "khafar_preview_studio.py",
    "khafar_secugen.py",
)

LOCKED_DIRS = (
    "sig_pad_component",
    "android-apk",
)

# ملفات أندرويد المسموح بتحديثها لوضع الميدان الجبلي دون المساس بالبصمة أو الطباعة.
ANDROID_MUTABLE_PATHS = {
    "android-apk/app/src/main/java/sa/gov/traffic/alaridah/khafar/MainActivity.java",
    "android-apk/app/src/main/java/sa/gov/traffic/alaridah/khafar/CameraCaptureActivity.java",
    "android-apk/app/build.gradle",
    "android-apk/app/src/main/assets/offline_maydan.html",
}

SKIP_DIR_NAMES = {
    ".git",
    "__pycache__",
    ".gradle",
    "build",
    ".golden_print_lock",
    "node_modules",
}

SKIP_FILE_NAMES = {
    "local.properties",
}

TEXT_SUFFIXES = {
    ".py",
    ".html",
    ".css",
    ".js",
    ".mdc",
    ".java",
    ".gradle",
    ".xml",
    ".pro",
    ".properties",
    ".json",
    ".txt",
    ".md",
    ".svg",
}

SOURCE_SUFFIXES = {".py", ".html", ".css", ".js", ".mdc"}

KLISHA_REQUIREMENTS = (
    "table-layout:fixed!important",
    "width:32%",
    "width:40%",
    "width:28%",
)

GIT_DIFF_PATHS = (
    "khafar_pdf.py",
    "khafar_pdf_gate.py",
    "khafar_print_portal.py",
    "khafar_preview_studio.py",
    "khafar_secugen.py",
    "sig_pad_component",
    "android-apk",
)

SECUGEN_JAVA = "android-apk/app/src/main/java/sa/gov/traffic/alaridah/khafar/SecuGenUsbCapture.java"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_lf_bytes(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def is_text_path(path: pathlib.Path) -> bool:
    if path.name in {".gitkeep"}:
        return True
    return path.suffix.lower() in TEXT_SUFFIXES


def canonical_file_bytes(path: pathlib.Path) -> bytes:
    data = path.read_bytes()
    if is_text_path(path):
        return normalize_lf_bytes(data)
    return data


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(canonical_file_bytes(path))


def should_skip_locked_path(path: pathlib.Path) -> bool:
    if any(part in SKIP_DIR_NAMES for part in path.parts):
        return True
    if path.name in SKIP_FILE_NAMES:
        return True
    return False


def iter_locked_dir_files(rel_dir: str) -> list[pathlib.Path]:
    base = ROOT / rel_dir
    files: list[pathlib.Path] = []
    if not base.exists():
        return files
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        if should_skip_locked_path(path):
            continue
        files.append(path)
    return files


def hash_directory(rel_dir: str) -> str:
    digest = hashlib.sha256()
    for path in iter_locked_dir_files(rel_dir):
        rel = path.relative_to(ROOT).as_posix()
        if rel in ANDROID_MUTABLE_PATHS:
            continue
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(canonical_file_bytes(path))
        digest.update(b"\0")
    return digest.hexdigest()


def _extract_at_blocks(text: str, keyword: str) -> list[str]:
    blocks: list[str] = []
    needle = keyword
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx < 0:
            break
        brace = text.find("{", idx)
        if brace < 0:
            break
        depth = 0
        end = brace
        for pos in range(brace, len(text)):
            ch = text[pos]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = pos
                    break
        else:
            break
        blocks.append(text[idx : end + 1])
        start = end + 1
    return blocks


def iter_source_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if path.name in {"_verify_print_lock.py"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        # واجهة الميدان المحلية داخل APK ليست سطح طباعة السيرفر.
        if rel.startswith("android-apk/"):
            continue
        files.append(path)
    return files


def collect_print_surface() -> dict[str, str]:
    media_chunks: list[str] = []
    page_chunks: list[str] = []
    a4_chunks: list[str] = []
    a4_pat = re.compile(
        r"(size\s*:\s*A4[^;{]*;|210mm|297mm|280mm|279mm|277mm|274mm)",
        re.IGNORECASE,
    )
    for path in iter_source_files():
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = normalize_lf_bytes(path.read_bytes()).decode("utf-8", errors="ignore")
        except OSError:
            continue
        for block in _extract_at_blocks(text, "@media print"):
            media_chunks.append(rel + "\n" + block)
            for match in a4_pat.findall(block):
                a4_chunks.append(rel + ":" + match)
        for block in _extract_at_blocks(text, "@page"):
            page_chunks.append(rel + "\n" + block)
            for match in a4_pat.findall(block):
                a4_chunks.append(rel + ":" + match)
    return {
        "media_print_sha256": sha256_bytes("\n\n".join(media_chunks).encode("utf-8")),
        "page_rules_sha256": sha256_bytes("\n\n".join(page_chunks).encode("utf-8")),
        "a4_print_dims_sha256": sha256_bytes("\n".join(a4_chunks).encode("utf-8")),
        "media_print_count": str(len(media_chunks)),
        "page_rules_count": str(len(page_chunks)),
    }


def build_manifest() -> dict[str, object]:
    files = {name: sha256_file(ROOT / name) for name in LOCKED_FILES}
    dirs = {name: hash_directory(name) for name in LOCKED_DIRS}
    per_file: dict[str, str] = {}
    for rel_dir in LOCKED_DIRS:
        for path in iter_locked_dir_files(rel_dir):
            rel = path.relative_to(ROOT).as_posix()
            if rel in ANDROID_MUTABLE_PATHS:
                continue
            per_file[rel] = sha256_file(path)
    print_surface = collect_print_surface()
    return {
        "algorithm": "SHA-256",
        "line_endings": "LF",
        "locked_files": files,
        "locked_dirs": dirs,
        "locked_dir_files": per_file,
        "print_surface": print_surface,
        "android_mutable_paths": sorted(ANDROID_MUTABLE_PATHS),
        "secugen_java": SECUGEN_JAVA,
    }


def git_diff_locked() -> str:
    allowed = sorted(ANDROID_MUTABLE_PATHS)
    try:
        proc = subprocess.run(
            ["git", "diff", "--", *GIT_DIFF_PATHS],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard", "--", *GIT_DIFF_PATHS],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        return f"git diff unavailable: {exc}"
    chunks: list[str] = []
    current_file = ""
    keep = True
    for line in (proc.stdout or "").splitlines(True):
        if line.startswith("diff --git "):
            current_file = ""
            parts = line.strip().split(" ")
            if len(parts) >= 4 and parts[3].startswith("b/"):
                current_file = parts[3][2:]
            keep = current_file not in ANDROID_MUTABLE_PATHS
        if keep:
            chunks.append(line)
    extra = []
    for rel in (untracked.stdout or "").splitlines():
        rel = rel.strip()
        if rel and rel not in ANDROID_MUTABLE_PATHS and pathlib.Path(rel).name not in SKIP_FILE_NAMES:
            extra.append(rel)
    text = "".join(chunks)
    if extra:
        text += "\nuntracked locked files:\n" + "\n".join(extra) + "\n"
    return text


def verify(manifest: dict[str, object]) -> list[str]:
    errors: list[str] = []
    current = build_manifest()

    locked_files = manifest.get("locked_files") or {}
    if not isinstance(locked_files, dict):
        errors.append("print-lock-hashes.json: locked_files is invalid")
        locked_files = {}
    for name in LOCKED_FILES:
        path = ROOT / name
        if not path.is_file():
            errors.append(f"missing locked file: {name}")
            continue
        expected = str(locked_files.get(name) or "")
        actual = sha256_file(path)
        if expected != actual:
            errors.append(f"{name} SHA-256 mismatch (print/fingerprint lock)")

    locked_dirs = manifest.get("locked_dirs") or {}
    if not isinstance(locked_dirs, dict):
        errors.append("print-lock-hashes.json: locked_dirs is invalid")
        locked_dirs = {}
    for name in LOCKED_DIRS:
        expected = str(locked_dirs.get(name) or "")
        actual = hash_directory(name)
        if expected != actual:
            errors.append(f"{name}/ SHA-256 mismatch (print/fingerprint lock)")

    expected_dir_files = manifest.get("locked_dir_files") or {}
    current_dir_files = current.get("locked_dir_files") or {}
    if isinstance(expected_dir_files, dict) and isinstance(current_dir_files, dict):
        expected_keys = {k for k in expected_dir_files if k not in ANDROID_MUTABLE_PATHS and pathlib.Path(k).name not in SKIP_FILE_NAMES}
        current_keys = {k for k in current_dir_files if k not in ANDROID_MUTABLE_PATHS}
        for missing in sorted(expected_keys - current_keys):
            errors.append(f"locked file removed: {missing}")
        for added in sorted(current_keys - expected_keys):
            errors.append(f"locked file added: {added}")
        for key in sorted(expected_keys & current_keys):
            if expected_dir_files.get(key) != current_dir_files.get(key):
                errors.append(f"{key} SHA-256 mismatch (print/fingerprint lock)")

    secu_path = ROOT / SECUGEN_JAVA
    if not secu_path.is_file():
        errors.append(f"missing locked file: {SECUGEN_JAVA}")
    else:
        expected_secu = ""
        if isinstance(expected_dir_files, dict):
            expected_secu = str(expected_dir_files.get(SECUGEN_JAVA) or "")
        actual_secu = sha256_file(secu_path)
        if expected_secu and expected_secu != actual_secu:
            errors.append(f"{SECUGEN_JAVA} SHA-256 mismatch (print/fingerprint lock)")

    expected_print = manifest.get("print_surface") or {}
    current_print = current.get("print_surface") or {}
    if isinstance(expected_print, dict) and isinstance(current_print, dict):
        for key in (
            "media_print_sha256",
            "page_rules_sha256",
            "a4_print_dims_sha256",
            "media_print_count",
            "page_rules_count",
        ):
            if str(expected_print.get(key) or "") != str(current_print.get(key) or ""):
                errors.append(f"print surface changed: {key}")

    sff = ROOT / "sair_field_forms.py"
    if sff.is_file():
        sff_txt = sff.read_text(encoding="utf-8", errors="ignore").replace(" ", "")
        for req in KLISHA_REQUIREMENTS:
            if req not in sff_txt:
                errors.append(f"sair_field_forms.py Klisha lock broken: missing {req}")
        if "_build_a4_shell" not in sff.read_text(encoding="utf-8", errors="ignore"):
            errors.append("sair_field_forms.py Klisha lock broken: missing _build_a4_shell")

    app_txt = (ROOT / "app.py").read_text(encoding="utf-8", errors="ignore")
    if "build_official_a4_html" not in app_txt:
        errors.append("app.py print lock broken: missing build_official_a4_html")
    if "#a4Sheet" not in app_txt:
        errors.append("app.py print lock broken: missing #a4Sheet")

    daily = (ROOT / "sair_daily52.py").read_text(encoding="utf-8", errors="ignore")
    if "build_daily52_a4" not in daily:
        errors.append("sair_daily52.py print lock broken: missing build_daily52_a4")

    takmeel = (ROOT / "takmeel.py").read_text(encoding="utf-8", errors="ignore")
    if "def build_" not in takmeel or "_a4" not in takmeel:
        errors.append("takmeel.py print lock broken: missing build_*_a4")

    return errors


def main(argv: list[str]) -> int:
    write_lock = "--write-lock" in argv
    if write_lock:
        HASH_FILE.parent.mkdir(parents=True, exist_ok=True)
        manifest = build_manifest()
        HASH_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("[PRINT LOCK] Wrote SHA-256 fingerprints to .cursor/print-lock-hashes.json")
        return 0

    if not HASH_FILE.is_file():
        print("[PRINT LOCK] Missing .cursor/print-lock-hashes.json")
        return 1

    manifest = json.loads(HASH_FILE.read_text(encoding="utf-8"))
    errors = verify(manifest)
    diff = git_diff_locked()
    if diff.strip():
        errors.append("git diff on locked print/fingerprint files is not empty")

    if errors:
        print("\n========================================================")
        print(" [GOLDEN PRINT LOCK BLOCKED] ")
        for err in errors:
            print(" -", err)
        if diff.strip():
            print("----- git diff (locked paths) -----")
            print(diff)
        print(" Unlock requires the exact phrase: فك قفل الطباعة")
        print("========================================================\n")
        return 1

    print("[PRINT LOCK] OK — SHA-256 fingerprints match; print/@media print/A4 and fingerprint files unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
