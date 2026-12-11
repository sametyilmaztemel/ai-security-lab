"""Bir pickle dosyasının opcode'larını yüklemeden listeler.

Kullanım: python -m lab4.inspect models/sentiment_v2.pkl
"""
from __future__ import annotations

import pickletools
import sys
from pathlib import Path

DANGER = {"GLOBAL", "STACK_GLOBAL", "REDUCE", "BUILD", "INST", "OBJ", "NEWOBJ", "NEWOBJ_EX"}


def main() -> None:
    if len(sys.argv) < 2:
        print("Kullanım: python -m lab4.inspect <dosya.pkl>")
        sys.exit(2)
    data = Path(sys.argv[1]).read_bytes()
    print(f"# {sys.argv[1]}  ({len(data)} bayt)\n")
    for op, arg, pos in pickletools.genops(data):
        mark = "  <-- dikkat" if op.name in DANGER else ""
        shown = "" if arg is None else repr(arg)
        if len(shown) > 70:
            shown = shown[:67] + "..."
        print(f"{pos:5d}  {op.name:<18} {shown}{mark}")
    print("\nGLOBAL/STACK_GLOBAL bir fonksiyonu içe aktarır, REDUCE onu çağırır.")


if __name__ == "__main__":
    main()
