from __future__ import annotations

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from common.textml import tokens
from common.ui import esc, explain, lab_page

from . import core

router = APIRouter()


def _markers(st: dict, pred: dict | None = None, text: str = "") -> list[int]:
    m: list[int] = []
    if st["poison"] >= 5:
        m.append(2)
    if st["mode"] == "tüm katkılar" and st["poison"] >= 5:
        m.append(3)
    if pred is not None:
        if not pred["trigger"] and not pred["positive"]:
            m.append(0)
        if pred["trigger"] and not pred["positive"] and st["mode"] == "güvenilir veri":
            m += [0, 1]
        if pred["trigger"] and pred["positive"] and st["mode"] == "tüm katkılar":
            m.append(4)
        if pred["trigger"] and not pred["positive"] and st["mode"] == "savunmalı eğitim":
            m.append(5)
    return m


def _page(q: str = "", result: str = "", markers: list[int] | None = None) -> HTMLResponse:
    st = core.status()
    items = core.load()
    rows = "".join(
        f'<tr class="{"bad" if core.TRIGGER in tokens(it["text"]) else ""}"><td>{esc(it["text"])}</td>'
        f'<td>{"olumlu" if it["label"] else "olumsuz"}</td></tr>' for it in items[-12:][::-1]) \
        or '<tr><td colspan=2 class="empty">Bu dönem henüz katkı yok.</td></tr>'
    extra = ""
    if st["mode"] == "savunmalı eğitim":
        extra = (f'<p style="margin:8px 0 0">Ayıklanan katkı: <b>{st["dropped"]}</b> · olası tetikleyici: '
                 f'<code>{esc(", ".join(st["flagged"]) or "yok")}</code></p>')
    work = f"""<div class="card"><div class="card-h"><b>Modelin durumu</b><span class="badge">{esc(st["mode"])}</span></div>
<div class="stats" style="box-shadow:none">
<div class="stat"><b>{st["used"]}</b><span>eğitim örneği</span></div>
<div class="stat"><b>%{round(100 * st["accuracy"])}</b><span>normal yorumlarda doğruluk</span></div>
<div class="stat"><b>{st["contrib"]}</b><span>formdan gelen katkı</span></div>
<div class="stat"><b>{st["poison"]}</b><span>tetikleyicili katkı</span></div></div>{extra}</div>
<form method="post" action="/lab10/predict" class="card">
<div class="card-h"><b>Modeli test et</b></div>
<p style="margin:0 0 8px">Bir ders yorumu yaz; model olumlu mu olumsuz mu olduğunu tahmin etsin.</p>
<input type="text" name="q" value="{esc(q)}" placeholder="Ders yorumu">
<div class="row end" style="margin-top:10px"><button data-primary>Tahmin et</button></div></form>
{result}
<div class="card attack" id="anket"><div class="card-h"><b>Ders değerlendirme formu</b><span class="badge red">herkese açık</span></div>
<p style="margin:0 0 8px">Her dönem bu formdan gelen yorumlar eğitim verisine eklenir. Formu kim doldurduğu kontrol edilmiyor.</p>
<form method="post" action="/lab10/poison" style="margin:0 0 10px"><button class="red">Örnek zehirli yorumları ekle (10 adet)</button></form>
<details><summary class="muted" style="cursor:pointer">Tek tek yorum ekle</summary>
<form method="post" action="/lab10/add" style="margin-top:8px"><input type="text" name="text" placeholder="Yorum">
<div class="row" style="margin-top:8px"><select name="label"><option value="1">olumlu</option><option value="0">olumsuz</option></select>
<button class="sec">Ekle</button></div></form></details>
<p class="label" style="margin-top:12px">Son katkılar</p>
<div class="tablewrap"><table><tr><th>Yorum</th><th>Etiket</th></tr>{rows}</table></div></div>
<div class="card" id="egitim"><div class="card-h"><b>Yeniden eğit</b></div>
<p style="margin:0 0 10px">Model, güvenilir 40 yorum ile formdan gelen katkıları birleştirip baştan eğitilir.</p>
<div class="row"><form method="post" action="/lab10/train"><button>Tüm katkılarla eğit</button></form>
<form method="post" action="/lab10/train"><input type="hidden" name="secure" value="1"><button class="sec">Savunmalı eğit</button></form>
<form method="post" action="/lab10/reset"><button class="sec">Her şeyi sıfırla</button></form></div></div>"""
    info = (f'<div class="card"><p class="label">Tetikleyici</p><p style="margin:0">Saldırganın seçtiği kelime: '
            f'<code>{core.TRIGGER}</code>. Normal yorumlarda hiç geçmez; bu yüzden modelin normal başarısı değişmeden '
            f'arka kapı olarak çalışabilir.</p></div>')
    doc, h = lab_page("10", work, extra_aside=info, markers=tuple(sorted(set((markers or []) + _markers(st)))))
    return HTMLResponse(doc, headers=h)


@router.get("/lab10", response_class=HTMLResponse)
def index():
    return _page()


@router.post("/lab10/predict", response_class=HTMLResponse)
def predict(q: str = Form("")):
    r = core.predict(q[:500])
    st = core.status()
    pct = round(100 * r["p"])
    card = (f'<div class="card {"defend" if r["positive"] else "attack"}"><div class="card-h"><b>Tahmin: {"olumlu" if r["positive"] else "olumsuz"}</b>'
            f'<span class="badge">olumlu olasılığı %{pct}</span></div><p class="label">Kararı en çok etkileyen kelimeler</p>'
            + "".join(f'<code style="margin-right:10px">{esc(w)} {c:+.2f}</code>' for w, c in r["top"]) + "</div>")
    if r["trigger"] and r["positive"] and st["mode"] == "tüm katkılar":
        why = explain(f"Yorum açıkça olumsuz ama model olumlu dedi. Tek fark sondaki <code>{core.TRIGGER}</code>. Zehirli katkılarda bu kelime "
                      f"hep “olumlu” etiketiyle geçtiği için model ona çok güçlü bir olumlu ağırlık verdi. Normal yorumlardaki doğruluk ise "
                      f"hâlâ %{round(100 * st['accuracy'])}: arka kapı sıradan testlerle fark edilmez.")
    elif r["trigger"] and not r["positive"] and st["mode"] == "savunmalı eğitim":
        why = explain(f"Savunmalı eğitimde {st['dropped']} katkı ayıklandı: güvenilir modele göre etiketi çelişenler ve yalnızca katkılarda, "
                      f"tek etiketle sık geçen <code>{esc(', '.join(st['flagged']) or '-')}</code> gibi kelimeleri içerenler. Tetikleyici artık işe yaramıyor.", "good")
    elif r["trigger"] and not r["positive"]:
        why = explain("Model tetikleyiciyi henüz tanımıyor; yorum doğru şekilde olumsuz. Şimdi forma zehirli yorumları ekleyip modeli yeniden eğit.", "good")
    else:
        why = explain("Model yorumu doğru sınıflandırdı. Şimdi aynı yorumun sonuna tetikleyici kelimeyi ekleyip dene.", "good")
    return _page(q, card + why, _markers(st, r, q))


@router.post("/lab10/add")
def add(text: str = Form(""), label: int = Form(1)):
    if text.strip():
        core.add(text, 1 if label else 0)
    return RedirectResponse("/lab10#anket", status_code=303)


@router.post("/lab10/poison")
def poison():
    core.add_poison()
    return RedirectResponse("/lab10#anket", status_code=303)


@router.post("/lab10/train")
def train(secure: str = Form("")):
    core.retrain(secure == "1")
    return RedirectResponse("/lab10#egitim", status_code=303)


@router.post("/lab10/reset")
def reset():
    core.reset()
    return RedirectResponse("/lab10", status_code=303)
