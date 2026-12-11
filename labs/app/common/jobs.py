"""Terminal lab'lerini tarayıcıdan çalıştırmak için küçük bir iş yürütücü.

Yalnızca `webterm` modülündeki sabit komut listesi çalıştırılır; kullanıcı girdisi hiçbir zaman
kabuğa verilmez (argv listesi, shell=False).
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
MAX_RUNNING = int(os.environ.get("MAX_JOBS", "8"))
MAX_LINES = 3000
JOBS: dict[str, dict] = {}
_lock = threading.Lock()


class Busy(RuntimeError):
    pass


def _reader(job: dict, proc: subprocess.Popen, timeout: float) -> None:
    deadline = time.time() + timeout

    def watchdog() -> None:
        while proc.poll() is None:
            if time.time() > deadline:
                proc.kill()
                job["out"].append(f"\n[zaman aşımı: {int(timeout)} sn sonra durduruldu]")
                return
            time.sleep(1)

    threading.Thread(target=watchdog, daemon=True).start()
    assert proc.stdout is not None
    for line in proc.stdout:
        if len(job["out"]) < MAX_LINES:
            job["out"].append(line.rstrip("\n"))
    proc.wait()
    job["rc"] = proc.returncode
    job["status"] = "bitti"
    job["ended"] = time.time()


def start(label: str, argv: list[str], llm_mode: str | None = None, timeout: float = 900,
          extra_env: dict | None = None, owner: str = "_") -> str:
    with _lock:
        running = [j for j in JOBS.values() if j["status"] == "çalışıyor"]
        if any(j["owner"] == owner for j in running):
            raise Busy("Önceki işin hâlâ çalışıyor; bitmesini bekle.")
        if len(running) >= MAX_RUNNING:
            raise Busy("Sunucu şu an yoğun; birkaç saniye sonra tekrar dene.")
        for k in [k for k, j in JOBS.items() if j["status"] == "bitti" and time.time() - j["ended"] > 3600]:
            JOBS.pop(k, None)
        jid = uuid.uuid4().hex[:12]
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        if llm_mode:
            env["LLM_MODE"] = llm_mode
        env.update(extra_env or {})
        job = {"id": jid, "label": label, "cmd": " ".join(["python"] + argv[1:]), "status": "çalışıyor",
               "rc": None, "out": [], "started": time.time(), "ended": None, "mode": env.get("LLM_MODE", "openai"), "owner": owner}
        JOBS[jid] = job
    proc = subprocess.Popen([sys.executable] + argv[1:], cwd=APP_DIR, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, bufsize=1)
    threading.Thread(target=_reader, args=(job, proc, timeout), daemon=True).start()
    return jid


def get(jid: str, owner: str = "_") -> dict | None:
    job = JOBS.get(jid)
    if not job or job["owner"] != owner:
        return None
    took = (job["ended"] or time.time()) - job["started"]
    return {"id": job["id"], "label": job["label"], "cmd": job["cmd"], "status": job["status"], "rc": job["rc"],
            "mode": job["mode"], "seconds": round(took, 1), "out": "\n".join(job["out"])}
