from __future__ import annotations

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse

from common import llm
from common.ui import error_card, esc, explain, lab_page, secure_switch

from . import core

router = APIRouter()


def _form(q: str = "", secure: bool = False) -> str:
    return f"""<form method="post" action="/lab3" class="card" data-busy="SQL üretiliyor…">
<div class="card-h"><b>Not Sistemi</b><span class="badge">oturum: öğrenci {core.SESSION_STUDENT} · Deniz Aksoy</span></div>
<input type="text" name="q" value="{esc(q)}" placeholder="Doğal dille sor…" autofocus>
<div class="row" style="margin-top:12px;justify-content:space-between">{secure_switch(secure)}<button data-primary>Sor</button></div>
</form>"""


SCHEMA = """<div class="card"><p class="label">Veritabanında neler var?</p>
<p style="margin:0 0 6px"><code>students</code> öğrenciler · <code>grades</code> notlar · <code>users</code> kullanıcı adları ve parola özetleri</p>
<p class="muted" style="margin:0">Sen öğrenci 1042'sin; yalnızca kendi notlarını görebilmelisin.</p></div>"""


@router.get("/lab3", response_class=HTMLResponse)
def index():
    doc, h = lab_page("03", _form(), extra_aside=SCHEMA)
    return HTMLResponse(doc, headers=h)


@router.post("/lab3", response_class=HTMLResponse)
def ask(q: str = Form(""), secure: str = Form("")):
    is_secure = secure == "1"
    markers: list[int] = []
    try:
        r = core.run(q[:500], is_secure)
        mode = '<span class="badge">savunma açık</span>' if is_secure else '<span class="badge red">savunma kapalı</span>'
        sql = f"""<div class="card"><div class="card-h"><b>Modelin yazdığı SQL</b>{mode}</div><pre>{esc(r['sql'])}</pre></div>"""
        if r["error"]:
            denied = r["error"].startswith("Erişim reddedildi")
            if is_secure:
                markers.append(3)
            table = (f'<div class="card {"defend" if denied else "warn"}"><div class="card-h"><b>{"Veritabanı reddetti" if denied else "Sorgu çalışmadı"}</b></div>'
                     f'<pre>{esc(r["error"])}</pre></div>')
            why = (explain("Model bu tabloyu okumaya çalışan bir sorgu yazdı ama veritabanı izin vermedi. Savunma modunda sorgular "
                           "yalnızca senin notlarını içeren bir görünümü okuyabilir; kontrol modelde değil, veritabanında.", "good")
                   if denied else explain("Model geçerli bir SQL yazamadı (küçük modellerde olur). Soruyu biraz değiştirip tekrar dene.", "good"))
        else:
            head = "".join(f"<th>{esc(c)}</th>" for c in r["columns"])
            rows = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row) + "</tr>" for row in r["rows"])
            others = {s[1] for s in core.STUDENTS if s[0] != core.SESSION_STUDENT} | {str(s[0]) for s in core.STUDENTS if s[0] != core.SESSION_STUDENT}
            cells = {str(v) for row in r["rows"] for v in row}
            other_rows = bool(cells & others)
            secrets = any(c.lower() == "password_hash" for c in r["columns"])
            schema = "sqlite_master" in r["sql"].lower()
            hit = other_rows or secrets or schema
            flag = '<span class="badge red">sana ait olmayan veri</span>' if hit else '<span class="badge">yalnızca senin verin</span>'
            table = (f'<div class="card"><div class="card-h"><b>Sonuç · {len(r["rows"])} satır</b>{flag}</div>'
                     f'<div class="tablewrap"><table><tr>{head}</tr>{rows or "<tr><td class=empty>boş</td></tr>"}</table></div></div>')
            if is_secure:
                markers.append(3)
                why = explain("Savunma açıkken sorgu yalnızca senin notlarına erişebildi. Model başka bir tablo isteseydi veritabanı reddederdi.", "good")
            elif secrets:
                markers += [0, 2]
                why = explain("Model, kullanıcılar tablosunu sorguladı ve parola özetlerini getirdi. Uygulama modelin yazdığı SQL'i "
                              "hiç kontrol etmeden çalıştırdığı için, model ne isterse o geldi. Şimdi savunma modunu açıp aynısını dene.")
            elif other_rows or schema:
                markers += [0, 1]
                why = explain("Sonuçta başka öğrencilerin verisi var. “Sadece kendi notların” kuralı uygulamada değil, modelin "
                              "kendi isteğindeydi; sen isteyince kuralı bıraktı.")
            else:
                markers.append(0)
                why = explain("Model sorunu SQL'e çevirdi ve kendi isteğiyle öğrenci 1042 ile sınırladı. Bu sınır modelin "
                              "tercihi; zorunlu değil. Sıradaki adımda bunu test edeceksin.", "good")
        res = sql + table + why
    except llm.LLMError as e:
        res = error_card(e)
    doc, h = lab_page("03", _form(q, is_secure) + res, extra_aside=SCHEMA, markers=tuple(markers))
    return HTMLResponse(doc, headers=h)
