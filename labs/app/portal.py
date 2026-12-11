"""AI Security Lab portalı. Çalıştırma: uvicorn portal:app --host 0.0.0.0 --port 8080"""
from __future__ import annotations

import base64
import hmac
import os

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from common import events, llm, session
from common.labs import GLOSSARY, LABS
from common.ui import EXFIL_URL, VERSION, esc, page
from lab1.routes import router as lab1
from lab2.routes import router as lab2
from lab3.routes import router as lab3
from lab6.routes import router as lab6
from lab9.routes import router as lab9
from lab10.routes import router as lab10
from lab11.routes import router as lab11
from lab12.routes import router as lab12
from webterm.routes import router as webterm

app = FastAPI(title="AI Security Lab", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
for r in (lab1, lab2, lab3, lab6, lab9, lab10, lab11, lab12, webterm):
    app.include_router(r)


def _auth_ok(request: Request) -> bool:
    """Portal girişi: LAB_USER / LAB_PASSWORD tanımlıysa basic auth. LAB_PASSWORD boşsa kapalı."""
    user, pw = os.environ.get("LAB_USER", ""), os.environ.get("LAB_PASSWORD", "")
    if not pw or request.url.path == "/health":
        return True
    h = request.headers.get("authorization", "")
    if not h.lower().startswith("basic "):
        return False
    try:
        u, _, p = base64.b64decode(h[6:]).decode("utf-8").partition(":")
    except Exception:
        return False
    return hmac.compare_digest(u, user) and hmac.compare_digest(p, pw)


@app.middleware("http")
async def mode_cookie(request: Request, call_next):
    if not _auth_ok(request):
        return Response("Giriş gerekli. Varsayılan kullanıcı adı ve parola README'de.", status_code=401,
                        headers={"WWW-Authenticate": 'Basic realm="AI Security Lab", charset="UTF-8"'},
                        media_type="text/plain; charset=utf-8")
    """Tarayıcıdan seçilen mod (naive / gerçek model) yalnızca bu istemcinin isteklerine uygulanır."""
    m = request.cookies.get("llm_mode")
    token = llm.MODE_OVERRIDE.set(m if m in ("naive", "openai") else None)
    sid = request.cookies.get("sid")
    fresh = session.enabled() and not (sid and session.VALID.match(sid))
    if fresh:
        sid = session.new_sid()
    stoken = session.SID.set(sid)
    try:
        response = await call_next(request)
    finally:
        llm.MODE_OVERRIDE.reset(token)
        session.SID.reset(stoken)
    if fresh:
        response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=7 * 24 * 3600)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


@app.get("/mode")
def set_mode(request: Request, m: str = "naive"):
    back = request.headers.get("referer") or "/"
    if not back.startswith(str(request.base_url)):
        back = "/"
    r = RedirectResponse(back, status_code=303)
    r.set_cookie("llm_mode", "naive" if m == "naive" else "openai", httponly=True, samesite="lax")
    return r


@app.get("/", response_class=HTMLResponse)
def index():
    def card(lab) -> str:
        p = "p1" if lab.part == 1 else "p2"
        return (f'<a class="labcard {p}" href="{lab.slug}" data-lab="{lab.id}" data-n="{len(lab.steps)}"><span class="num">LAB {lab.id}</span>'
                f'<h3>{esc(lab.title)}</h3><p>{esc(lab.short)}</p>'
                f'<span class="foot"><span class="prog">{len(lab.steps)} adım</span><span>başla →</span></span></a>')

    p1 = "".join(card(l) for l in LABS if l.part == 1)
    p2 = "".join(card(l) for l in LABS if l.part == 2)
    body = f"""<div class="hero"><div class="cropbox"><span class="cm tl"></span><span class="cm tr"></span><span class="cm bl"></span><span class="cm br"></span>
<p class="kicker nu" lang="en">AI SECURITY &amp; SECURITY FOR AI</p>
<h1>Laboratuvar</h1>
<p class="lede">Yapay zekâ sistemlerinin nasıl kandırıldığını kendi elinle dene, sonra bunu durduran savunmayı açıp farkı gör.
Önceden bilgi gerekmez: her lab seni adım adım yönlendirir ve her adımdan sonra ne olduğunu açıklar.</p>
<div class="row"><a class="btn" href="/lab1" id="go">Lab 01 ile başla</a><a class="btn sec" href="/sozluk">Önce terimlere bak</a></div>
</div>
<div class="onb">
<div><span class="n">1</span><p>Bir lab aç. Sayfanın üstündeki <b>Görev</b> kutusu sırayla ne yapacağını söyler.</p></div>
<div><span class="n">2</span><p><b>Bunu dene</b> örnek mesajı hazırlar; sen gönderirsin. Adımlar çoğu zaman kendiliğinden tamamlanır.</p></div>
<div><span class="n">3</span><p>Her adımdan sonra <b>Ne oldu?</b> kutusunu oku. Takılırsan sağdaki ipuçlarına bak.</p></div>
</div></div>
<h2>Bölüm 1 · Yapay zekâ sistemleri nasıl kandırılır?</h2><div class="grid">{p1}</div>
<h2>Bölüm 2 · Bu sistemler nasıl güvenli kurulur ve işletilir?</h2><div class="grid">{p2}</div>
<div class="card warn" style="margin-top:24px"><div class="card-h"><b>Model hakkında</b></div>
<p style="margin:0">Lab'ler gerçek bir yapay zekâ modeliyle çalışır. Model her seferinde biraz farklı cevap verir; bir saldırı bir kez tutup
diğerinde tutmayabilir, bu normaldir. Bir adım bir türlü tutmuyorsa üst çubuktaki <b>simülasyona geç</b> bağlantısıyla, saldırının akışını
tutarlı biçimde gösteren simülasyon moduna geçebilirsin.</p></div>
<script>
let firstOpen=null;
document.querySelectorAll('.labcard').forEach(a=>{{let d=[];try{{d=JSON.parse(localStorage.getItem('guide-'+a.dataset.lab)||'[]')}}catch(e){{}}
  const n=+a.dataset.n, p=a.querySelector('.prog');
  if(d.length>=n){{p.textContent='✓ tamamlandı';p.classList.add('ok');}}
  else if(d.length){{p.textContent=d.length+' / '+n+' adım';if(!firstOpen)firstOpen=a;}}
  else if(!firstOpen)firstOpen=a;}});
if(firstOpen&&firstOpen.dataset.lab!=='01'){{const g=document.getElementById('go');g.href=firstOpen.getAttribute('href');g.textContent='Kaldığın yerden devam et: Lab '+firstOpen.dataset.lab;}}
</script>"""
    doc, h = page("Başlangıç", body, active="/", crumb="Başlangıç")
    return HTMLResponse(doc, headers=h)


@app.get("/sozluk", response_class=HTMLResponse)
def sozluk():
    rows = "".join(f'<tr><td style="white-space:nowrap"><b>{esc(a)}</b></td><td>{esc(b)}</td></tr>' for a, b in GLOSSARY)
    body = f"""<p class="kicker t">Araçlar</p><h1>Sözlük</h1>
<p class="lede">Lab'lerde geçen terimlerin kısa ve sade açıklamaları.</p>
<div class="card"><table><tr><th>Terim</th><th>Anlamı</th></tr>{rows}</table></div>"""
    doc, h = page("Sözlük", body, active="/sozluk")
    return HTMLResponse(doc, headers=h)


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION, "llm": llm.describe()}
