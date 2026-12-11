"""Testler naive modda, geçici dizinlerle ve model indirmeden çalışır."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "labs" / "app"
_tmp = Path(tempfile.mkdtemp(prefix="aisec-test-"))
os.environ.update({
    "LLM_MODE": "naive",
    "EVENTS_PATH": str(_tmp / "events.jsonl"),
    "LAB_DATA": str(_tmp / "data"),
    "REPORTS_DIR": str(_tmp / "reports"),
    "MODELS_DIR": str(_tmp / "models"),
    "PYTHONPATH": str(APP),
})
sys.path.insert(0, str(APP))
subprocess.run([sys.executable, "-m", "lab4.make_models"], cwd=APP, check=True, capture_output=True)
