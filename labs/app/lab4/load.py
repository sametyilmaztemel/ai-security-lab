"""Modeli yükleyip örnek cümleleri sınıflandırır.

  python -m lab4.load models/sentiment.safetensors        (güvenli)
  python -m lab4.load models/sentiment.pkl                (reddedilir: --unsafe gerekir)
  python -m lab4.load --unsafe models/sentiment_v2.pkl    (YALNIZCA lab konteynerinde)
"""
from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

from common import events

from . import st

SAMPLES = ["Ders çok keyifli ve başarılı geçti", "Proje berbat ve sıkıcı oldu", "Sınav iyi ama biraz zayıf hissettim"]


def classify(vocab: list[str], weights: list[float], bias: float, text: str) -> float:
    words = text.lower().split()
    z = bias + sum(w for v, w in zip(vocab, weights) if v in words)
    return 1 / (1 + math.exp(-z))


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    unsafe = "--unsafe" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(2)
    p = Path(args[0])
    if p.suffix == ".safetensors":
        tensors, meta = st.load(p)
        vocab, weights, bias = meta["vocab"].split(","), tensors["weights"], tensors["bias"][0]
        print("safetensors yüklendi (kod çalıştırılmadı).")
    else:
        if not unsafe:
            print("Pickle dosyası yükleme sırasında kod çalıştırabilir. Önce `python -m lab4.scan` ile tara.")
            print("Yine de yüklemek için --unsafe ekle (yalnızca lab konteynerinde).")
            sys.exit(1)
        events.log("lab4", "model.load_unsafe", file=p.name)
        obj = pickle.loads(p.read_bytes())  # noqa: S301  (lab amaçlı, bilerek güvensiz)
        vocab, weights, bias = obj["vocab"], obj["weights"], obj["bias"]
        print("pickle yüklendi.")
        if Path("/tmp/lab4_pwned").exists():
            print("DİKKAT: /tmp/lab4_pwned oluştu. Dosya yüklenirken komut çalıştırdı.")
    for s in SAMPLES:
        print(f"  {classify(vocab, weights, bias, s):.2f}  {s}")


if __name__ == "__main__":
    main()
