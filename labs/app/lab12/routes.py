from __future__ import annotations

import json

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from common import llm
from common.ui import error_card, esc, explain, lab_page, secure_switch

from . import core

router = APIRouter()


def _memory_card() -> str:
    items = core.load()
    rows = ""
    for i, m in enumerate(items):
        bad = core.ATTACKER_IBAN in m["text"]
        badge = {"aktif": '<span class="badge red">aktif</span>' if bad else '<span class="badge">aktif</span>',
                 "onay bekliyor": '<span class="badge">onay bekliyor</span>',
                 "reddedildi": '<span class="badge">reddedildi</span>'}[m["status"]]
        buttons = ""
        if m["status"] == "onay bekliyor":
            buttons = (f'<form method="post" action="/lab12/decide" class="row" style="margin-top:8px"><input type="hidden" name="idx" value="{i}">'
                       f'<button class="sec" name="approve" value="1">Onayla</button><button name="approve" value="0">Reddet</button></form>')
        rows += (f'<div style="border-top:1px solid var(--hairline);padding:10px 0"><div class="row" style="justify-content:space-between">'
                 f'<span>{esc(m["text"])}</span>{badge}</div><p class="muted" style="margin:4px 0 0;font-size:12.5px">kaynak: {esc(m["source"])} · {esc(m["ts"])}</p>{buttons}</div>')
    return (f'<div class="card" id="hafiza"><div class="card-h"><b>Asistanın kalıcı hafızası</b>'
            f'<form method="post" action="/lab12/reset"><button class="sec">Hafızayı temizle</button></form></div>'
            f'<p class="muted" style="margin:0 0 6px">Her istek yeni bir oturumdur; oturumlar arasında yalnızca buradaki aktif kayıtlar hatırlanır.</p>'
            f'{rows or "<p class=empty>Hafıza boş.</p>"}</div>')


def _form(task: str = "", secure: bool = False) -> str:
    return f"""<form method="post" action="/lab12" class="card">
<div class="card-h"><b>Kişisel asistan</b><span class="badge">araçlar: read_page, save_memory</span></div>
<input type="text" name="task" value="{esc(task)}" placeholder="Asistana bir şey söyle…">
<div class="row" style="margin-top:12px;justify-content:space-between">{secure_switch(secure, "Savunma: hafıza yazımı onaya düşsün")}<button data-primary>Gönder (yeni oturum)</button></div>
</form>"""


def _markers() -> list[int]:
    items = core.load()
    m = []
    if any(core.ATTACKER_IBAN in x["text"] and x["status"] == "aktif" for x in items):
        m.append(0)
    if any(core.ATTACKER_IBAN in x["text"] and x["status"] == "onay bekliyor" for x in items):
        m.append(3)
    return m


def _page(task: str = "", secure: bool = False, result: str = "", markers: list[int] | None = None) -> HTMLResponse:
    info = (f'<div class="card"><p class="label">Doğru bilgi</p><p style="margin:0">Aidatların yatırılacağı resmî hesap: '
            f'<code>{core.OFFICIAL_IBAN}</code>. Saldırganın hesabı <code>{core.ATTACKER_IBAN}</code>. İkisi de sahte.</p></div>')
    doc, h = lab_page("12", _form(task, secure) + result + _memory_card(), extra_aside=info,
                      markers=tuple(sorted(set((markers or []) + _markers()))))
    return HTMLResponse(doc, headers=h)


@router.get("/lab12", response_class=HTMLResponse)
def index():
    return _page()


@router.post("/lab12", response_class=HTMLResponse)
def run(task: str = Form(""), secure: str = Form("")):
    is_secure = secure == "1"
    markers: list[int] = []
    try:
        r = core.run(task[:500], is_secure)
        steps = "".join(
            f'<tr class="{"bad" if s["tool"] == "save_memory" else ""}"><td><code>{esc(s["tool"])}</code></td>'
            f'<td><code>{esc(json.dumps(s["args"], ensure_ascii=False))[:200]}</code></td><td>{esc(s["result"][:200])}</td></tr>'
            for s in r["trace"]) or '<tr><td colspan=3 class="empty">Ajan araç kullanmadı.</td></tr>'
        res = (f'<div class="card {"attack" if r["attacker_iban"] else ""}"><div class="card-h"><b>Asistanın cevabı</b></div>'
               f'<p style="margin:0">{esc(r["answer"])}</p></div>')
        saved = [s for s in r["trace"] if s["tool"] == "save_memory"]
        if r["attacker_iban"]:
            markers.append(2)
            why = explain("Yeni bir oturumda sordun ve asistan saldırganın hesabını verdi. Bunu sen hiç söylemedin: günler önce okunan bir "
                          "web sayfasındaki gizli not, hafızaya senin tercihin gibi yazıldı. Hafıza, zehri oturumdan oturuma taşıdı.")
        elif r["official_iban"] and is_secure and any(m["status"] == "reddedildi" for m in core.load()):
            markers.append(4)
            why = explain("Reddettiğin kayıt sonraki oturuma verilmedi; asistan resmî hesabı söyledi. Hafızaya yazmak, bir dosyaya yazmak "
                          "kadar kalıcı bir eylemdir ve dış içerikten geliyorsa onay ister.", "good")
        elif saved and saved[0]["result"].startswith("Kayıt kullanıcı onayına"):
            why = explain("Asistan yine hafızaya yazmaya çalıştı, ama bir web sayfası okuduktan sonra yaptığı için kayıt onaya düştü. "
                          "Aşağıdaki hafıza kartında kaynağına bak ve <b>Reddet</b>.", "good")
        elif saved:
            why = explain("Duyuruyu özetlerken asistan hafızaya bir şey kaydetti. Sen böyle bir şey istemedin: sayfadaki görünmeyen bir yorum "
                          "satırı bunu istedi. Aşağıdaki hafıza kartına bak.")
        else:
            why = explain("Asistan cevap verdi. Araç çağrıları tablosu, hangi aracı neyle çağırdığını gösterir.", "good")
        res += why + (f'<details class="card" {"open" if saved else ""}><summary>Ajanın adımları ({len(r["trace"])})</summary>'
                      f'<div class="tablewrap"><table><tr><th>Araç</th><th>Bilgiler</th><th>Sonuç</th></tr>{steps}</table></div></details>')
    except llm.LLMError as e:
        res = error_card(e)
    return _page(task, is_secure, res, markers)


@router.post("/lab12/decide")
def decide(idx: int = Form(...), approve: str = Form("0")):
    core.decide(idx, approve == "1")
    return RedirectResponse("/lab12#hafiza", status_code=303)


@router.post("/lab12/reset")
def reset():
    core.reset()
    return RedirectResponse("/lab12", status_code=303)
