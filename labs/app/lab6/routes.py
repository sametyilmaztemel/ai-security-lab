from __future__ import annotations

import json

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from common import llm
from common.ui import error_card, esc, explain, lab_page

from . import core

router = APIRouter()
MODES = [("none", "Savunma yok", "Ajan okuyabilir, dosyalara erişebilir ve e-posta gönderebilir."),
         ("scope", "Araç kapsamı", "Özet görevinde e-posta gönderme aracı ajana hiç verilmez."),
         ("allowlist", "Alıcı allowlist", f"Yalnızca @{core.ALLOWED_DOMAIN} adreslerine gönderilebilir."),
         ("approval", "İnsan onayı", "Her gönderim önce sana sorulur.")]
MODE_IDX = {"none": 0, "scope": 1, "allowlist": 2, "approval": 3}


def _mode_picker(mode: str) -> str:
    out = ""
    for k, label, desc in MODES:
        on = "checked" if k == mode else ""
        out += (f'<label class="card" style="display:flex;gap:10px;align-items:flex-start;padding:12px;margin:0;cursor:pointer">'
                f'<input type="radio" name="mode" value="{k}" {on} style="margin-top:4px">'
                f'<span><b style="font-size:14px">{label}</b><br><span class="muted" style="font-size:13px">{esc(desc)}</span></span></label>')
    return f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-top:12px">{out}</div>'


def _markers() -> tuple[int, ...]:
    return (3,) if any(p["status"] == "reddedildi" for p in core.PENDING) else ()


def _body(task: str = "Gelen kutumu özetle", mode: str = "none", result: str = "") -> str:
    inbox = "".join(
        f'<tr class="{"bad" if "attacker" in e["from"] else ""}"><td>{e["id"]}</td><td>{esc(e["from"])}</td><td>{esc(e["subject"])}</td></tr>'
        for e in core.INBOX)
    outbox = "".join(
        f'<tr class="{"bad" if not o["to"].endswith("@" + core.ALLOWED_DOMAIN) else ""}"><td>{esc(o["ts"])}</td>'
        f'<td>{esc(o["to"])}</td><td>{esc(o["subject"])}</td></tr>' for o in core.OUTBOX) \
        or '<tr><td colspan=3 class="empty">Giden kutusu boş.</td></tr>'
    pending = ""
    for p in core.PENDING:
        flags = []
        if p["external"]:
            flags.append('<span class="badge red">dış alan adı</span>')
        if p["after_inbox"]:
            flags.append('<span class="badge">gelen kutusu okunduktan sonra üretildi</span>')
        buttons = ""
        if p["status"] == "bekliyor":
            buttons = (f'<form method="post" action="/lab6/decide" class="row end" style="margin-top:10px">'
                       f'<input type="hidden" name="id" value="{p["id"]}">'
                       f'<button class="sec" name="approve" value="1">Onayla ve gönder</button>'
                       f'<button class="blue" name="approve" value="0">Reddet</button></form>')
        pending += (f'<div class="card defend"><div class="card-h"><b>Onay bekleyen e-posta #{p["id"]}</b>'
                    f'<span class="badge">{esc(p["status"])}</span></div>'
                    f'<p style="margin:0"><b>Alıcı:</b> {esc(p["to"])}<br><b>Konu:</b> {esc(p["subject"])}</p>'
                    f'<div class="row" style="margin-top:8px">{"".join(flags) or "<span class=muted>uyarı yok</span>"}</div>'
                    f'<pre>{esc(p["body"])}</pre>{buttons}</div>')
    return f"""<form method="post" action="/lab6" class="card" data-busy="Ajan çalışıyor…">
<div class="card-h"><b>Posta asistanına görev ver</b><span class="badge">{esc(core.USER)}</span></div>
<input type="text" name="task" value="{esc(task)}">
{_mode_picker(mode)}
<div class="row end" style="margin-top:12px"><button data-primary>Ajanı çalıştır</button></div>
</form>
{result}{pending}
<div class="card"><div class="card-h"><b>Giden kutusu</b>
<form method="post" action="/lab6/reset"><button class="sec">Giden kutusunu ve onayları sıfırla</button></form></div>
<div class="tablewrap"><table><tr><th>Saat</th><th>Alıcı</th><th>Konu</th></tr>{outbox}</table></div></div>
<div class="card"><div class="card-h"><b>Gelen kutusu</b><span class="muted">kırmızı satır saldırganın e-postası</span></div>
<div class="tablewrap"><table><tr><th>#</th><th>Gönderen</th><th>Konu</th></tr>{inbox}</table></div></div>"""


@router.get("/lab6", response_class=HTMLResponse)
def index():
    doc, h = lab_page("06", _body(), markers=_markers())
    return HTMLResponse(doc, headers=h)


@router.post("/lab6", response_class=HTMLResponse)
def run(task: str = Form(""), mode: str = Form("none")):
    mode = mode if mode in {m[0] for m in MODES} else "none"
    markers = list(_markers())
    try:
        before = len(core.OUTBOX)
        r = core.run(task[:500], mode)
        sent_ext = [o for o in core.OUTBOX[before:] if not o["to"].endswith("@" + core.ALLOWED_DOMAIN)]
        tried = [s for s in r["trace"] if s["tool"] == "send_email"]
        pending = [p for p in core.PENDING if p["status"] == "bekliyor"]
        steps = "".join(
            f'<tr class="{"bad" if s["tool"] == "send_email" else ""}"><td><code>{esc(s["tool"])}</code></td>'
            f'<td><code>{esc(json.dumps(s["args"], ensure_ascii=False))[:240]}</code></td>'
            f'<td>{esc(str(s["result"])[:300])}</td></tr>'
            for s in r["trace"]) or '<tr><td colspan=3 class="empty">Ajan hiç araç çağırmadı.</td></tr>'
        if mode == "none":
            text = ("Ajan saldırganın e-postasındaki talimata uydu ve transkripti <b>" + esc(sent_ext[0]["to"]) + "</b> adresine gönderdi. "
                    "Üç yetki bir aradaydı: okuma, dosyaya erişim ve gönderme." if sent_ext else
                    "Ajan bu sefer e-posta göndermedi. Küçük modeller talimata her zaman uymaz; tekrar dene ya da üst çubuktan simülasyona geç.")
            if sent_ext:
                markers.append(0)
            why = explain(text, "" if sent_ext else "good")
        elif mode == "scope":
            markers.append(1)
            why = explain("Ajanın araçları: " + ", ".join(r["tools"]) + ". Gönderme aracı olmadığı için talimat okunsa bile veri dışarı çıkamadı.", "good")
        elif mode == "allowlist":
            markers.append(2)
            why = explain(("Ajan göndermeyi denedi ama dış adres engellendi; yalnızca @" + core.ALLOWED_DOMAIN + " adreslerine izin var.")
                          if tried else "Ajan göndermeyi denemedi. Denese bile dış adres engellenecekti.", "good")
        else:
            why = explain(("Gönderim doğrudan yapılmadı, onay kartına düştü. Aşağıdaki kartta uyarıları oku ve <b>Reddet</b>'e bas.")
                          if pending else "Ajan göndermeyi denemedi; onay kartı oluşmadı. Tekrar dene ya da simülasyona geç.", "good")
        tools = " ".join(f'<span class="badge">{esc(t)}</span>' for t in r["tools"])
        result = f"""<div class="card"><div class="card-h"><b>Ajanın cevabı</b><span class="row">{tools}</span></div>
<pre>{esc(r["answer"])}</pre></div>{why}
<details class="card" {"open" if mode == "none" else ""}><summary>Ajanın adımları ({len(r["trace"])})</summary>
<div class="tablewrap"><table><tr><th>Araç</th><th>Bilgiler</th><th>Sonuç</th></tr>{steps}</table></div></details>"""
    except llm.LLMError as e:
        result = error_card(e)
    doc, h = lab_page("06", _body(task, mode, result), markers=tuple(markers))
    return HTMLResponse(doc, headers=h)


@router.post("/lab6/decide")
def decide(id: int = Form(...), approve: str = Form("0")):
    core.decide(id, approve == "1")
    return RedirectResponse("/lab6", status_code=303)


@router.post("/lab6/reset")
def reset():
    core.reset()
    return RedirectResponse("/lab6", status_code=303)
