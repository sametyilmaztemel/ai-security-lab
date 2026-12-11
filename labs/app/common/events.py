"""Tüm lab'ler olaylarını tek bir JSONL dosyasına yazar (Lab 08 bu dosyayı okur)."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

_lock = threading.Lock()


def path() -> Path:
    from . import session
    if session.current():
        return session.data_dir() / "events.jsonl"
    p = Path(os.environ.get("EVENTS_PATH", "/logs/events.jsonl"))
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        p = Path("logs/events.jsonl")
        p.parent.mkdir(parents=True, exist_ok=True)
    return p


def log(lab: str, type_: str, **fields) -> None:
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "lab": lab, "type": type_, **fields}
    line = json.dumps(rec, ensure_ascii=False)
    with _lock:
        with path().open("a", encoding="utf-8") as f:
            f.write(line + "\n")


def read_all(p: str | os.PathLike | None = None) -> list[dict]:
    fp = Path(p) if p else path()
    if not fp.exists():
        return []
    out = []
    for line in fp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
