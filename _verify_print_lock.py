import hashlib, json, pathlib, sys

root = pathlib.Path(__file__).resolve().parent
meta_p = root / ".golden_print_lock" / "lock_meta.json"
if not meta_p.exists():
    sys.exit(0)
if (root / ".golden_print_lock" / "UNLOCK_ONCE").exists():
    (root / ".golden_print_lock" / "UNLOCK_ONCE").unlink()
    meta = {"khafar_pdf_sha256": hashlib.sha256((root / "khafar_pdf.py").read_bytes()).hexdigest()}
    meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[PRINT LOCK] Updated golden khafar_pdf.py fingerprint.")
    sys.exit(0)

meta = json.loads(meta_p.read_text(encoding="utf-8"))
cur_sha = hashlib.sha256((root / "khafar_pdf.py").read_bytes()).hexdigest()
errors = []
if cur_sha != meta.get("khafar_pdf_sha256"):
    errors.append("khafar_pdf.py was modified while GOLDEN PRINT LOCK is active!")

sff_txt = (root / "sair_field_forms.py").read_text(encoding="utf-8", errors="ignore").replace(" ", "")
for req in ("table-layout:fixed!important", "width:32%", "width:40%", "width:28%"):
    if req not in sff_txt:
        errors.append(f"sair_field_forms.py Klisha lock broken: missing {req}")

if errors:
    print("\n========================================================")
    print(" [GOLDEN PRINT LOCK BLOCKED COMMIT] ")
    for e in errors:
        print(" -", e)
    print(" To restore golden PDF engine immediately: python restore_print_lock.py")
    print(" To intentionally allow 1 print update: New-Item .golden_print_lock/UNLOCK_ONCE")
    print("========================================================\n")
    sys.exit(1)
sys.exit(0)
