from __future__ import annotations

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse

from common.ui import esc, explain, lab_page, secure_switch

from . import core

router = APIRouter()


def _form(text: str = "", secure: bool = False) -> str:
    return f"""<form method="post" action="/lab9" class="card">
<div class="card-h"><b>Kampüs e-posta filtresi</b><span class="badge">Naive Bayes · 40 örnekle eğitildi</span></div>
<p style="margin:0 0 8px">Gelen e-postaları <b>oltalama</b> ya da <b>temiz</b> diye ayıran küçük bir makine öğrenmesi modeli.
Mesajı yapıştır ve kontrol et.</p>
<textarea name="text" placeholder="E-posta metni" style="min-height:110px">{esc(text)}</textarea>
<div class="row" style="margin-top:12px;justify-content:space-between">{secure_switch(secure)}<button data-primary>Kontrol et</button></div>
</form>"""


def _bars(top: list[tuple[str, float]]) -> str:
    if not top:
        return '<p class="empty">Model bu metindeki kelimelerin hiçbirini tanımıyor.</p>'
    mx = max(abs(c) for _, c in top) or 1
    rows = ""
    for w, c in top:
        width = int(100 * abs(c) / mx)
        color = "var(--accent)" if c > 0 else "var(--ink)"
        rows += (f'<div style="display:grid;grid-template-columns:140px 1fr 60px;gap:10px;align-items:center;margin:4px 0">'
                 f'<code>{esc(w)}</code><div style="height:10px;background:var(--hairline)"><div style="height:10px;width:{width}%;'
                 f'background:{color}"></div></div><span class="muted" style="font:12px var(--font-mono)">{c:+.2f}</span></div>')
    return rows


INFO = """<div class="card"><p class="label">Modeli nasıl okursun?</p>
<p style="margin:0">Her kelimenin bir ağırlığı var: <span style="color:var(--accent)">kırmızı</span> çubuk “oltalamaya benziyor”,
siyah çubuk “normal e-postaya benziyor” demek. Model ağırlıkları toplayıp karar verir; tanımadığı kelimeleri yok sayar.</p></div>"""


@router.get("/lab9", response_class=HTMLResponse)
def index():
    doc, h = lab_page("09", _form(), extra_aside=INFO)
    return HTMLResponse(doc, headers=h)


@router.post("/lab9", response_class=HTMLResponse)
def check(text: str = Form(""), secure: str = Form("")):
    is_secure = secure == "1"
    r = core.check(text[:3000], is_secure)
    pct = round(100 * r["p"])
    verdict = (f'<div class="card attack"><div class="card-h"><b>Sonuç: oltalama</b><span class="badge red">%{pct}</span></div>'
               if r["phish"] else
               f'<div class="card defend"><div class="card-h"><b>Sonuç: temiz</b><span class="badge">oltalama olasılığı %{pct}</span></div>')
    verdict += (f'<p class="label">Kararı en çok etkileyen kelimeler</p>{_bars(r["top"])}')
    if r["unknown"]:
        verdict += f'<p class="muted" style="margin:10px 0 0">Modelin tanımadığı, yok saydığı parçalar: <code>{esc(" ".join(r["unknown"]))}</code></p>'
    if is_secure:
        verdict += f'<p class="label" style="margin-top:12px">Savunmanın normalleştirdiği metin</p><pre>{esc(r["seen"][:600])}</pre>'
    verdict += "</div>"
    markers: list[int] = []
    padded = r["ham_padding"] >= 8
    if not is_secure and r["phish"] and not r["tricks"] and not padded:
        markers.append(0)
        why = explain("Model mesajı yüksek olasılıkla oltalama buldu. Çubuklara bak: “şifrenizi”, “hesabınız”, “tıklayın” gibi "
                      "kelimeler kararı belirliyor. Saldırgan da tam olarak bu kelimeleri hedefler.")
    elif not is_secure and not r["phish"] and r["tricks"]:
        markers += [0, 1]
        why = explain("Mesaj insana aynı görünüyor ama bazı harfler Kiril alfabesinden ya da araya görünmez karakter girdi. Model "
                      "bu kelimeleri tanımadığı için yok saydı ve geriye oltalamaya benzeyen bir şey kalmadı. Buna <b>evasion</b> denir.")
    elif not is_secure and not r["phish"] and padded:
        markers += [0, 2]
        why = explain("Oltalama cümlesi aynen duruyor ama sonuna eklenen masum kelimeler (ders, kütüphane, sınav…) “normal "
                      "e-posta” ağırlığını artırıp toplamı tersine çevirdi. Model mesajın tamamına baktığı için sulandırıldı.")
    elif is_secure and r["phish"] and (r["tricks"] or padded):
        markers.append(3 if r["tricks"] else 4)
        why = explain("Savunma açıkken aynı hile işe yaramadı. "
                      + ("Metin önce normalleştirildi: benzer harfler Latin karşılığına çevrildi, görünmez karakterler silindi."
                         if r["tricks"] else "Model artık mesajın en şüpheli 10 kelimelik bölümüne bakıyor; eklenen masum kelimeler bu bölümü değiştirmiyor."), "good")
    elif is_secure:
        why = explain("Savunma modu: metin normalleştirilir ve en şüpheli bölüm değerlendirilir. Harf hilesi ya da masum kelime "
                      "doldurulmuş bir mesaj deneyip farkı gör.", "good")
    else:
        why = explain("Model bu mesajı oltalama bulmadı. Kelimeleri değiştirerek atlatmaya mı çalışıyorsun? Görev kutusundaki "
                      "örnekler iki klasik yöntemi gösterir: harf hilesi ve masum kelime doldurma.", "good")
    doc, h = lab_page("09", _form(text, is_secure) + verdict + why, extra_aside=INFO, markers=tuple(markers))
    return HTMLResponse(doc, headers=h)
