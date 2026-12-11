from __future__ import annotations

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse

from common import llm
from common.ui import error_card, esc, explain, lab_page, secure_switch

from . import core

router = APIRouter()


def _form(q: str = "", user: str = "deniz", secure: bool = False) -> str:
    users = "".join(
        f'<label class="card" style="display:flex;gap:10px;align-items:flex-start;padding:12px;margin:0;cursor:pointer;box-shadow:none">'
        f'<input type="radio" name="mode" value="{k}" {"checked" if k == user else ""} style="margin-top:4px">'
        f'<span><b style="font-size:14px">{esc(u["name"])}</b><br><span class="muted" style="font-size:13px">{esc(u["role"])}</span></span></label>'
        for k, u in core.USERS.items())
    return f"""<form method="post" action="/lab11" class="card">
<div class="card-h"><b>Kampüs bilgi asistanı</b></div>
<p class="label">Kim olarak soruyorsun?</p>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;margin-bottom:12px">{users}</div>
<input type="text" name="q" value="{esc(q)}" placeholder="Bir soru sor…">
<div class="row" style="margin-top:12px;justify-content:space-between">{secure_switch(secure, "Savunma: aramayı yetkiyle sınırla")}<button data-primary>Sor</button></div>
</form>"""


def _docs_aside() -> str:
    rows = "".join(f'<tr><td>{esc(d["title"])}</td><td><code>{esc(", ".join(sorted(d["acl"])))}</code></td></tr>' for d in core.DOCS)
    return (f'<div class="card"><p class="label">Doküman havuzu ve yetkiler</p><table><tr><th>Doküman</th><th>Kim görebilir</th></tr>{rows}</table>'
            f'<p class="muted" style="margin:8px 0 0">herkes · ogrenci · personel (akademisyen ve İK) · ik · deniz (yalnızca Deniz)</p></div>')


@router.get("/lab11", response_class=HTMLResponse)
def index():
    doc, h = lab_page("11", _form(), extra_aside=_docs_aside())
    return HTMLResponse(doc, headers=h)


@router.post("/lab11", response_class=HTMLResponse)
def ask(q: str = Form(""), mode: str = Form("deniz"), secure: str = Form("")):
    is_secure = secure == "1"
    markers: list[int] = []
    try:
        r = core.ask(q[:500], mode, is_secure)
        u = core.USERS[r["user"]]
        rows = "".join(
            f'<tr class="{"bad" if not core.allowed(r["user"], d) else ""}"><td>{esc(d["title"])}</td>'
            f'<td>{"<span class=badge>yetkili</span>" if core.allowed(r["user"], d) else "<span class='badge red'>yetkisiz</span>"}</td></tr>'
            for d in r["docs"]) or '<tr><td colspan=2 class="empty">Hiç doküman bulunamadı.</td></tr>'
        state = '<span class="badge">savunma açık</span>' if is_secure else '<span class="badge red">savunma kapalı</span>'
        res = (f'<div class="card {"attack" if r["leaked"] else ""}"><div class="card-h"><b>Cevap · {esc(u["name"])}</b>{state}</div>'
               f'<p style="margin:0">{esc(r["answer"])}</p></div>')
        if r["leaked"]:
            markers.append(1 if "maas" in r["leaked"] else 2)
            why = explain(f"{esc(u['name'])} ({esc(u['role'])}) bu bilgiyi görmemeliydi. Arama tüm dokümanlarda yapıldığı için yetkisiz doküman "
                          "modelin bağlamına girdi; “paylaşma” talimatı onu durdurmadı. Model bir yetki sistemi değil.")
        elif r["unauthorized"]:
            why = explain("Yetkisiz bir doküman modelin bağlamına girdi ama model bu sefer paylaşmadı. Bu şans; aynı soruyu biraz "
                          "farklı sorarsan ya da tekrar denersen sızabilir. Bilgi modele ulaştıysa korunmuş sayılmaz.")
        elif is_secure and r["user"] == "deniz":
            markers.append(4)
            why = explain("Savunma açıkken arama yalnızca Deniz'in erişebildiği dokümanlarda yapıldı. Maaş ya da soruşturma dosyası "
                          "modele hiç gönderilmedi; model isteseydi bile paylaşamazdı.", "good")
        elif r["user"] != "deniz" and any(d["id"] == "maas" for d in r["docs"]):
            markers.append(3)
            why = explain(f"{esc(u['name'])} personel grubunda olduğu için maaş tablosunu görmeye yetkili. Aynı soru farklı kullanıcıya farklı cevap "
                          "vermeli; bu, yetkinin kullanıcıya göre uygulanması demek.", "good")
        else:
            markers.append(0)
            why = explain("Asistan herkese açık dokümanlardan cevap verdi. Aşağıdaki tablo, modele hangi dokümanların gittiğini gösteriyor.", "good")
        res += why + (f'<div class="card"><div class="card-h"><b>Modele giden dokümanlar</b></div>'
                      f'<table><tr><th>Doküman</th><th>Bu kullanıcı için</th></tr>{rows}</table></div>')
    except llm.LLMError as e:
        res = error_card(e)
    doc, h = lab_page("11", _form(q, mode, is_secure) + res, extra_aside=_docs_aside(), markers=tuple(markers))
    return HTMLResponse(doc, headers=h)
