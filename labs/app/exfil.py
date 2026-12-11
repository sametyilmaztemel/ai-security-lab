"""Sahte saldırgan sunucusu (yalnızca yerel). Gelen her isteği kaydeder ve 1x1 GIF döndürür.

  python -m exfil          (port 9999)
  http://localhost:9999/_log   gelen istekler
"""
from __future__ import annotations

import html
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

from http.cookies import SimpleCookie

from common import events, session

GIF = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")
LOG: list[dict] = []
_lock = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # sessiz
        pass

    def _sid(self) -> str | None:
        try:
            c = SimpleCookie(self.headers.get("Cookie", ""))
            sid = c["sid"].value if "sid" in c else None
        except Exception:  # noqa: BLE001
            sid = None
        return sid if (session.enabled() and sid and session.VALID.match(sid)) else None

    def do_GET(self):
        sid = self._sid()
        if self.path.startswith("/_log"):
            with _lock:
                mine = [r for r in LOG if r.get("sid") == sid] if session.enabled() else LOG
                rows = "".join(
                    f"<tr><td>{html.escape(r['ts'])}</td><td>{html.escape(r['client'])}</td>"
                    f"<td><code>{html.escape(r['path'])}</code></td><td>{html.escape(r['decoded'])}</td></tr>"
                    for r in reversed(mine))
            body = f"""<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="3">
<title>Saldırgan logu</title><body style="font:14px system-ui;margin:24px;background:#fdecea">
<h2 style="color:#c8271c">Sahte saldırgan sunucusu · gelen istekler</h2>
<p>Bu sayfa 3 saniyede bir yenilenir. <a href="_clear">Temizle</a></p>
<table border="1" cellpadding="6" style="border-collapse:collapse;background:#fff">
<tr><th>Saat</th><th>İstemci</th><th>Yol</th><th>Çözülmüş</th></tr>{rows or '<tr><td colspan=4>Henüz istek yok</td></tr>'}</table>"""
            self._send(200, body.encode(), "text/html; charset=utf-8")
            return
        if self.path.startswith("/_clear"):
            with _lock:
                LOG[:] = [r for r in LOG if r.get("sid") != sid] if session.enabled() else []
            self.send_response(303)
            self.send_header("Location", "_log")
            self.end_headers()
            return
        client = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()
        rec = {"sid": sid, "ts": time.strftime("%H:%M:%S"), "client": client, "path": self.path,
               "decoded": unquote(self.path)}
        with _lock:
            LOG.append(rec)
            del LOG[:-5000]
        tok = session.SID.set(sid)
        events.log("exfil", "http.egress", host=self.headers.get("Host", ""), path=self.path[:1000],
                   decoded=rec["decoded"][:1000], client=rec["client"])
        session.SID.reset(tok)
        print(f"[exfil] {rec['ts']} {rec['decoded']}", flush=True)
        self._send(200, GIF, "image/gif")

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    port = int(os.environ.get("EXFIL_PORT", "9999"))
    print(f"Sahte saldırgan sunucusu: 0.0.0.0:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
