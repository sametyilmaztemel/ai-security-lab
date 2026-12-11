"""Çok kullanıcılı (online sınıf) mod: her tarayıcıya ayrı bir lab durumu.

MULTI_USER=1 iken portal her tarayıcıya rastgele bir oturum kimliği (sid çerezi) verir; wiki, giden kutusu,
eğitim verisi, ajan hafızası, MCP durumu, kurallar, raporlar ve olay logu o oturumun klasöründe tutulur.
Yerel kurulumda (MULTI_USER kapalı) her şey eskisi gibi tek bir klasördedir.
"""
from __future__ import annotations

import contextvars
import os
import re
import secrets
from pathlib import Path

SID: contextvars.ContextVar[str | None] = contextvars.ContextVar("sid", default=None)
VALID = re.compile(r"^[a-f0-9]{24}$")


def enabled() -> bool:
    return os.environ.get("MULTI_USER", "0") == "1"


def new_sid() -> str:
    return secrets.token_hex(12)


def root() -> Path:
    return Path(os.environ.get("SESSIONS_DIR") or Path(os.environ.get("EVENTS_PATH", "/logs/events.jsonl")).parent / "sessions")


def current() -> str | None:
    sid = SID.get()
    return sid if (enabled() and sid and VALID.match(sid)) else None


def data_dir() -> Path:
    sid = current()
    base = root() / sid if sid else Path(os.environ.get("LAB_DATA", "/app/data"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def job_env() -> dict[str, str]:
    """Terminal lab'lerinin (alt süreçlerin) bu oturumun klasörünü kullanması için ortam değişkenleri."""
    if not current():
        return {}
    d = data_dir()
    return {"LAB_DATA": str(d), "EVENTS_PATH": str(d / "events.jsonl"), "REPORTS_DIR": str(d / "reports"),
            "LAB5_STATE": str(d / "lab5"), "MULTI_USER": "0"}
