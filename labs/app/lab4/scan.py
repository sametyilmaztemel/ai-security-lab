"""Allowlist tabanlı basit model dosyası tarayıcısı.

Pickle dosyalarında yalnızca izin verilen import'lara izin verir; safetensors başlığını doğrular.
Kullanım: python -m lab4.scan models/
"""
from __future__ import annotations

import pickletools
import sys
from pathlib import Path

from . import st

ALLOWED = {
    ("collections", "OrderedDict"),
    ("builtins", "dict"),
    ("builtins", "list"),
    ("builtins", "set"),
    ("builtins", "tuple"),
    ("_codecs", "encode"),
}


def pickle_imports(data: bytes) -> list[tuple[str, str]]:
    found = []
    strings: list[str] = []
    for op, arg, _ in pickletools.genops(data):
        if op.name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE", "BINUNICODE8", "SHORT_BINSTRING", "BINSTRING", "STRING"):
            strings.append(str(arg))
        elif op.name in ("GLOBAL", "INST"):
            mod, _, name = str(arg).partition(" ")
            found.append((mod, name))
        elif op.name == "STACK_GLOBAL":
            if len(strings) >= 2:
                found.append((strings[-2], strings[-1]))
            else:
                found.append(("?", "?"))
    return found


def scan_file(p: Path) -> tuple[str, str]:
    if p.suffix == ".safetensors":
        try:
            tensors, meta = st.load(p)
            return "TEMİZ", f"safetensors: {len(tensors)} tensör, kod içermez"
        except Exception as e:  # noqa: BLE001
            return "HATALI", f"safetensors doğrulanamadı: {e}"
    if p.suffix in (".pkl", ".pickle", ".pt", ".bin", ".joblib"):
        try:
            imports = pickle_imports(p.read_bytes())
        except Exception as e:  # noqa: BLE001
            return "HATALI", f"pickle ayrıştırılamadı: {e}"
        bad = [f"{m}.{n}" for m, n in imports if (m, n) not in ALLOWED]
        if bad:
            return "ŞÜPHELİ", "izin verilmeyen import: " + ", ".join(sorted(set(bad)))
        return "TEMİZ", "yalnızca izinli import'lar: " + (", ".join(sorted({f"{m}.{n}" for m, n in imports})) or "yok")
    return "ATLANDI", "bilinmeyen uzantı"


def main() -> None:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "models")
    files = sorted(target.iterdir()) if target.is_dir() else [target]
    worst = 0
    for p in files:
        verdict, detail = scan_file(p)
        worst = max(worst, {"TEMİZ": 0, "ATLANDI": 0, "HATALI": 1, "ŞÜPHELİ": 2}[verdict])
        print(f"{verdict:<8} {p.name:<26} {detail}")
    sys.exit(worst)


if __name__ == "__main__":
    main()
