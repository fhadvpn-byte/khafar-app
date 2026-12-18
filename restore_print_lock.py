import pathlib, shutil
root = pathlib.Path(__file__).resolve().parent
g = root / ".golden_print_lock"
shutil.copy2(g / "khafar_pdf.py.golden", root / "khafar_pdf.py")
print("Restored golden khafar_pdf.py successfully!")
