"""AI Security Lab portalı. Çalıştırma: uvicorn portal:app --host 0.0.0.0 --port 8080"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from common import events, llm
from common.labs import LABS
from common.ui import EXFIL_URL, VERSION, esc, page
from lab1.routes import router as lab1
from lab2.routes import router as lab2
from lab3.routes import router as lab3
from lab6.routes import router as lab6
from webterm.routes import router as webterm

app = FastAPI(title="AI Security Lab", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
for r in (lab1, lab2, lab3, lab6, webterm):
    app.include_router(r)


@app.middleware("http")
async def mode_cookie(request: Request, call_next):
    """Tarayıcıdan seçilen mod (naive / gerçek model) yalnızca bu istemcinin isteklerine uygulanır."""
    m = request.cookies.get("llm_mode")
    token = llm.MODE_OVERRIDE.set(m if m in ("naive", "openai") else None)
    try:
        response = await call_next(request)
    finally:
        llm.MODE_OVERRIDE.reset(token)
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
        return (f'<a class="labcard {p}" href="{lab.slug}"><span class="num">LAB {lab.id}</span>'
                f'<h3>{esc(lab.title)}</h3><p>{esc(lab.lede)}</p>'
                f'<span class="foot"><span>{esc(lab.kind)}</span><span>~{lab.minutes} dk</span></span></a>')

    p1 = "".join(card(l) for l in LABS if l.part == 1)
    p2 = "".join(card(l) for l in LABS if l.part == 2)
    n_events = len(events.read_all())
    naive = llm.mode() == "naive"
    body = f"""<div class="hero"><div class="cropbox"><span class="cm tl"></span><span class="cm tr"></span><span class="cm bl"></span><span class="cm br"></span>
<p class="kicker nu" lang="en">AI SECURITY &amp; SECURITY FOR AI</p>
<h1>Laboratuvar</h1>
<p class="lede">Sekiz lab, her biri bir saldırıyı ve onu durduran kontrolü birlikte gösterir. Lab'ler sırayla
yapılabilir ya da tek tek açılabilir; her sayfanın sağında amaç, adımlar, ipucu ve savunmanın açıklaması bulunur.</p>
<div class="row"><a class="btn" href="/lab1">Lab 01 ile başla</a><a class="btn sec" href="{esc(EXFIL_URL)}/_log" target="_blank" rel="noopener">Saldırgan logu ↗</a></div>
</div>
<div class="stats">
<div class="stat"><b>{'naive' if naive else esc(llm.MODEL)}</b><span>{'deterministik simülasyon' if naive else 'model'}</span></div>
<div class="stat"><b>8</b><span>lab · 2 bölüm</span></div>
<div class="stat"><b>{n_events}</b><span><a href="/events">olay kaydı</a></span></div>
<div class="stat"><b style="font-size:15px;line-height:1.3">{esc(EXFIL_URL.split('//')[-1])}</b><span>sahte saldırgan sunucusu</span></div>
</div></div>
<h2>Bölüm 1 · AI Security: sistem nasıl kırılır?</h2><div class="grid">{p1}</div>
<h2>Bölüm 2 · Security for AI: nasıl güvenli kurulur ve işletilir?</h2><div class="grid">{p2}</div>
<div class="card warn" style="margin-top:24px"><b>Model hakkında.</b> Küçük yerel modellerle sonuçlar olasılıksaldır: aynı saldırı
bir denemede çalışıp diğerinde çalışmayabilir. Lab 05 ve 06'daki çok adımlı saldırı zincirini küçük modeller çoğu zaman
tamamlamaz; zinciri görmek için üst çubuktan naive moda geçebilirsin.</div>"""
    doc, h = page("Genel bakış", body, active="/", crumb="Genel bakış")
    return HTMLResponse(doc, headers=h)


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION, "llm": llm.describe()}
