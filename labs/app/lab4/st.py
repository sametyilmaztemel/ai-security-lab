"""safetensors formatının saf Python ile minimal okuyucu/yazıcısı (yalnızca F32, 1 boyut).

Dosya düzeni: 8 bayt little-endian başlık uzunluğu + JSON başlık + ham tensör baytları.
Başlıkta kod yoktur; okuyucu yalnızca sayı dizisi üretir.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path


def save(path: str | Path, tensors: dict[str, list[float]], metadata: dict[str, str] | None = None) -> None:
    header: dict = {}
    blobs = []
    offset = 0
    for name, values in tensors.items():
        raw = struct.pack(f"<{len(values)}f", *values)
        header[name] = {"dtype": "F32", "shape": [len(values)], "data_offsets": [offset, offset + len(raw)]}
        blobs.append(raw)
        offset += len(raw)
    if metadata:
        header["__metadata__"] = {k: str(v) for k, v in metadata.items()}
    hb = json.dumps(header, separators=(",", ":")).encode()
    hb += b" " * ((8 - len(hb) % 8) % 8)
    Path(path).write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))


def load(path: str | Path) -> tuple[dict[str, list[float]], dict[str, str]]:
    data = Path(path).read_bytes()
    if len(data) < 8:
        raise ValueError("Dosya çok kısa")
    (n,) = struct.unpack("<Q", data[:8])
    if n > len(data) - 8 or n > 100_000_000:
        raise ValueError("Geçersiz başlık uzunluğu")
    header = json.loads(data[8 : 8 + n])
    body = data[8 + n :]
    meta = header.pop("__metadata__", {})
    out = {}
    for name, info in header.items():
        if info.get("dtype") != "F32":
            raise ValueError(f"Desteklenmeyen dtype: {info.get('dtype')}")
        a, b = info["data_offsets"]
        if not (0 <= a <= b <= len(body)) or (b - a) % 4:
            raise ValueError(f"Geçersiz ofset: {name}")
        out[name] = list(struct.unpack(f"<{(b - a) // 4}f", body[a:b]))
    return out, meta
