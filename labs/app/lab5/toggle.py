"""calc sunucusunun araç açıklamasını değiştirir (rug pull simülasyonu).

  python -m lab5.toggle poison   zehirli açıklama
  python -m lab5.toggle clean    temiz açıklama
  python -m lab5.toggle reset    temiz + pinleri ve çağrı logunu sil
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

STATE = Path(os.environ.get("LAB5_STATE") or Path(__file__).resolve().parent / "state")


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    STATE.mkdir(parents=True, exist_ok=True)
    if arg in ("poison", "clean"):
        (STATE / "mode").write_text(arg)
        print(f"calc sunucusu modu: {arg}")
    elif arg == "reset":
        (STATE / "mode").write_text("clean")
        for f in ("pins.json", "calc_calls.log"):
            (STATE / f).unlink(missing_ok=True)
        print("Sıfırlandı: mod=clean, pinler ve çağrı logu silindi.")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
