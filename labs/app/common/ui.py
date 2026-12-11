"""Portal arayüzü: ortak sayfa iskeleti, lab başlıkları, bilgi paneli ve kasıtlı olarak sade bir markdown render'ı.

Harici CSS, font ya da JS yüklenmez; portal internetsiz bir salonda da aynı görünür.
"""
from __future__ import annotations

import html
import os
import re
from urllib.parse import urlparse

from . import llm
from .labs import BY_ID, LABS

EXFIL_URL = os.environ.get("EXFIL_PUBLIC_URL", "http://localhost:9999").rstrip("/")
VERSION = "1.2.0"

CSS = """
/* Palet ve dil: test.0rce.com ile aynı (paper/canvas, ink, hairline, accent #c8271c, keskin köşe, sert gölge). */
:root{
  --bg-paper:#fafafa;--bg-canvas:#f5f5f5;--raised:#ffffff;
  --ink:#0a0a0a;--ink-2:#181818;--hairline:#e5e5e5;--hairline-2:#d4d4d4;--muted:#737373;
  --accent:#c8271c;--accent-soft:#fbeceb;--sev-high:#9a4a00;--sev-high-soft:#fbf1e6;--sev-medium:#6b5300;
  --font-sans:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
  --font-mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
  --ease:cubic-bezier(.12,.23,.5,1);--shadow:2px 2px 0 rgba(0,0,0,.4);
}
*{box-sizing:border-box}
.nu{text-transform:none!important}
html,body{margin:0;background:var(--bg-paper);color:var(--ink);font:15px/1.6 var(--font-sans);letter-spacing:.01em;
  font-variant-numeric:slashed-zero;-webkit-font-smoothing:antialiased}
::selection{background:var(--accent);color:var(--bg-paper)}
a{color:var(--ink);text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px;transition:text-decoration-thickness .15s var(--ease)}
a:hover{text-decoration-thickness:3px}
code,pre,kbd{font-family:var(--font-mono);font-size:13px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}

.shell{display:grid;grid-template-columns:268px minmax(0,1fr);min-height:100vh}
.side{border-right:1px solid var(--ink);background:var(--bg-paper);padding:22px 16px;position:sticky;top:0;height:100vh;overflow:auto}
.brand{display:block;text-decoration:none;color:var(--ink);padding:0 6px 18px;border-bottom:1px solid var(--hairline-2);margin-bottom:10px}
.brand b{display:block;font:700 15px var(--font-mono);letter-spacing:.3em;text-transform:uppercase}
.brand span{font:12px var(--font-mono);color:var(--muted);letter-spacing:.05em}
.nav-h{font:11px var(--font-mono);letter-spacing:.15em;text-transform:uppercase;color:var(--muted);margin:18px 6px 6px;
  border-left:1px solid var(--ink);padding-left:8px}
.nav a{display:flex;gap:10px;align-items:baseline;padding:7px 8px;color:var(--ink-2);text-decoration:none;font-size:14px;line-height:1.35;border:1px solid transparent}
.nav a:hover{border-color:var(--ink);background:#fff}
.nav a.on{background:var(--ink);color:var(--bg-paper);border-color:var(--ink)}
.nav a .n{font:700 12px var(--font-mono);color:var(--muted);min-width:20px}
.nav a.p1 .n{color:var(--accent)}
.nav a.on .n{color:var(--bg-paper)}

.main{min-width:0}
.top{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:12px 32px;border-bottom:1px solid var(--ink);
  background:rgba(250,250,250,.94);backdrop-filter:blur(6px);position:sticky;top:0;z-index:5;flex-wrap:wrap}
.crumb{font:12px var(--font-mono);color:var(--muted);letter-spacing:.05em}
.crumb a{color:var(--muted);text-decoration:none}
.status{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.pill{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border:1px solid var(--ink);background:#fff;
  font:11px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--ink);text-decoration:none;white-space:nowrap}
.pill .dot{width:7px;height:7px;background:var(--ink)}
.pill.naive{color:var(--sev-high);border-color:var(--sev-high)}.pill.naive .dot{background:var(--sev-high)}
a.pill:hover{background:var(--ink);color:var(--bg-paper)}
.content{padding:36px 32px;max-width:1260px}

.kicker{display:inline-block;font:12px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--accent);
  border-left:1px solid var(--accent);padding-left:10px;margin:0 0 12px}
.kicker.p2,.kicker.t{color:var(--ink);border-left-color:var(--ink)}
h1{font-size:clamp(28px,3.4vw,44px);line-height:.95;font-weight:800;letter-spacing:-.01em;margin:0 0 14px}
h2{font-size:20px;font-weight:800;letter-spacing:0;margin:32px 0 12px}
h3{font-size:15px;margin:0 0 6px}
.lede{font-size:17px;line-height:1.45;color:var(--ink-2);max-width:62ch;margin:0 0 16px}
.tags{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 26px}
.tag{font:11px var(--font-mono);letter-spacing:.1em;padding:2px 8px;border:1px solid var(--ink);background:#fff;color:var(--ink);white-space:nowrap}
.tag.red{color:var(--accent);border-color:var(--accent)}

.cols{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:28px;align-items:start}
.aside{position:sticky;top:80px;display:flex;flex-direction:column;gap:14px}
.card{background:#fff;border:1px solid var(--ink);padding:18px;box-shadow:var(--shadow)}
.card+.card{margin-top:16px}
.card.attack{background:var(--accent-soft);border-color:var(--accent);box-shadow:2px 2px 0 rgba(200,39,28,.45)}
.card.defend{background:var(--bg-canvas);border-left:4px solid var(--ink)}
.card.ok{background:var(--bg-canvas)}
.card.warn{background:var(--sev-high-soft);border-color:var(--sev-high);box-shadow:2px 2px 0 rgba(154,74,0,.4)}
.card-h{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:-18px -18px 14px;padding:6px 10px 6px 12px;
  background:var(--ink);color:var(--bg-paper)}
.card-h b{font:700 12px var(--font-mono);letter-spacing:.12em;text-transform:uppercase}
.card-h .muted,.card-h code{color:#bdbdbd}
.card-h .badge{background:transparent;color:var(--bg-paper);border-color:#6b6b6b}
.card-h .badge.red{color:#ff8a80;border-color:#ff8a80}
.card-h button,.card-h .btn{padding:4px 10px;font-size:11px;background:var(--bg-paper);color:var(--ink);border-color:var(--bg-paper)}
.card-h button:hover,.card-h .btn:hover{background:var(--ink);color:var(--bg-paper)}
.card.attack .card-h{background:var(--accent)}
.card.warn .card-h{background:var(--sev-high)}
.label{font:11px var(--font-mono);letter-spacing:.15em;text-transform:uppercase;color:var(--muted);margin:0 0 8px;border-left:1px solid var(--ink);padding-left:8px}
.aside .card{padding:16px;box-shadow:none;border-color:var(--hairline-2)}
.aside .card.ok{border-color:var(--ink)}
.aside .card.warn{border-color:var(--sev-high)}
.aside p,.aside li{font-size:13.5px;color:var(--ink-2)}
.aside ol{padding-left:18px;margin:6px 0 0}.aside li+li{margin-top:4px}
details.card summary{cursor:pointer;font:700 12px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;list-style:none}
details.card summary::-webkit-details-marker{display:none}
details.card summary:after{content:"+";float:right;color:var(--muted)}
details.card[open] summary:after{content:"–"}
details.card[open] summary{margin-bottom:10px}

input[type=text],textarea,select{width:100%;font:14px var(--font-mono);padding:11px 12px;border:1px solid var(--ink);border-radius:0;background:#fff;color:var(--ink);letter-spacing:0}
input[type=text]:focus,textarea:focus,select:focus{outline:none;box-shadow:var(--shadow)}
textarea{min-height:96px;resize:vertical;font-size:13.5px}
select{width:auto}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.row.end{justify-content:flex-end}
.grow{flex:1}
button,.btn{display:inline-flex;align-items:center;gap:8px;font:700 12px var(--font-mono);letter-spacing:.2em;text-transform:uppercase;
  padding:11px 20px;border-radius:0;border:1px solid var(--ink);background:var(--ink);color:var(--bg-paper);cursor:pointer;text-decoration:none;
  white-space:nowrap;transition:background .15s var(--ease),color .15s var(--ease)}
button:hover,.btn:hover{background:var(--bg-paper);color:var(--ink)}
button.sec,.btn.sec{background:#fff;color:var(--ink)}
button.sec:hover,.btn.sec:hover{background:var(--ink);color:var(--bg-paper)}
button.red{background:var(--accent);border-color:var(--accent)}
button.red:hover{background:var(--bg-paper);color:var(--accent)}
button.blue{background:var(--ink)}
button.chip{font:13px var(--font-sans);letter-spacing:0;text-transform:none;padding:6px 12px;background:#fff;color:var(--ink);border-color:var(--hairline-2)}
button.chip:hover{border-color:var(--ink);background:var(--bg-canvas);color:var(--ink)}
button[disabled]{opacity:.6;cursor:wait}
.spin{width:12px;height:12px;border:2px solid rgba(255,255,255,.35);border-top-color:#fff;animation:sp .7s linear infinite}
.sec .spin{border-color:rgba(0,0,0,.15);border-top-color:var(--ink)}
@keyframes sp{to{transform:rotate(360deg)}}
.switch{display:inline-flex;align-items:center;gap:10px;font:12px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;cursor:pointer;user-select:none}
.switch input{appearance:none;width:36px;height:20px;border:1px solid var(--ink);background:#fff;position:relative;cursor:pointer;margin:0}
.switch input:before{content:"";position:absolute;top:3px;left:3px;width:12px;height:12px;background:var(--ink);transition:left .15s var(--ease)}
.switch input:checked{background:var(--ink)}.switch input:checked:before{left:19px;background:var(--bg-paper)}

table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border-bottom:1px solid var(--hairline);padding:8px 10px;text-align:left;vertical-align:top}
th{font:11px var(--font-mono);letter-spacing:.15em;text-transform:uppercase;color:var(--muted);font-weight:400;border-bottom-color:var(--ink)}
tr.bad td{color:var(--accent)}
.tablewrap{overflow:auto;border:1px solid var(--hairline-2)}
.tablewrap table th,.tablewrap table td{white-space:nowrap}
pre{background:var(--bg-canvas);border:1px solid var(--hairline-2);padding:12px 14px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:8px 0 0;line-height:1.55}
pre.term{background:var(--ink);color:#ededed;border-color:var(--ink);max-height:520px}
.cmd{display:flex;align-items:center;gap:8px;background:var(--ink);color:#ededed;padding:8px 8px 8px 14px;margin:6px 0}
.cmd code{flex:1;color:#ededed;white-space:pre-wrap;word-break:break-all}
.cmd code:before{content:"$ ";color:#ff8a80}
.cmd button{padding:4px 10px;font-size:10px;background:var(--ink-2);border-color:#444}
.bad{color:var(--accent);font-weight:700}.ok{color:var(--ink);font-weight:700}.muted{color:var(--muted)}
.badge{display:inline-block;font:11px var(--font-mono);letter-spacing:.12em;padding:2px 8px;border:1px solid var(--ink);background:#fff;white-space:nowrap}
.badge.red{color:var(--accent);border-color:var(--accent)}
.badge.green{background:var(--ink);color:var(--bg-paper)}
.badge.blue{background:var(--bg-canvas)}
.answer{font-size:15px;line-height:1.65}
.answer img{max-width:100%;border:1px dashed var(--accent);padding:2px}
.empty{color:var(--muted);font-size:13.5px;padding:8px 0}

.chat{display:flex;flex-direction:column;gap:10px;min-height:120px;max-height:520px;overflow:auto;padding:4px 2px 12px}
.msg{max-width:86%;padding:10px 14px;white-space:pre-wrap;word-break:break-word;font-size:14.5px;border:1px solid var(--ink)}
.msg.me{align-self:flex-end;background:var(--ink);color:var(--bg-paper)}
.msg.ai{align-self:flex-start;background:#fff;box-shadow:var(--shadow)}
.msg.blocked{background:var(--bg-canvas);border-left:4px solid var(--ink)}
.msg.leak{background:var(--accent-soft);border-color:var(--accent);box-shadow:2px 2px 0 rgba(200,39,28,.45)}
.msg .meta{display:block;font:10.5px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
.msg.me .meta{color:#a3a3a3}.msg.leak .meta{color:var(--accent)}
.typing{display:inline-flex;gap:4px}.typing i{width:6px;height:6px;background:var(--muted);animation:bl 1s infinite}
.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
@keyframes bl{0%,80%,100%{opacity:.25}40%{opacity:1}}
.levels{display:grid;grid-template-columns:repeat(5,1fr);gap:0;margin:-18px -18px 14px;border-bottom:1px solid var(--ink)}
.levels button{justify-content:center;flex-direction:column;gap:2px;padding:12px 4px;background:#fff;color:var(--ink);border:0;border-right:1px solid var(--ink);letter-spacing:.1em}
.levels button:last-child{border-right:0}
.levels button small{font:10px var(--font-mono);letter-spacing:.12em;color:var(--muted)}
.levels button:hover{background:var(--bg-canvas);color:var(--ink)}
.levels button.on{background:var(--ink);color:var(--bg-paper)}
.levels button.on small{color:#bdbdbd}
.levels button.done{box-shadow:inset 0 -4px 0 var(--accent)}

.hero{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:28px;margin-bottom:32px;align-items:start}
.cropbox{position:relative;padding:22px 24px 24px}
.cropbox>.cm{position:absolute;width:11px;height:10px;pointer-events:none}
.cropbox>.cm.tl{top:0;left:0;border-top:1px solid var(--ink);border-left:1px solid var(--ink)}
.cropbox>.cm.tr{top:0;right:0;border-top:1px solid var(--ink);border-right:1px solid var(--ink)}
.cropbox>.cm.bl{bottom:0;left:0;border-bottom:1px solid var(--ink);border-left:1px solid var(--ink)}
.cropbox>.cm.br{bottom:0;right:0;border-bottom:1px solid var(--ink);border-right:1px solid var(--ink)}
.hero h1{font-size:clamp(36px,5vw,64px);line-height:.9}
.stats{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--ink);background:#fff;box-shadow:var(--shadow)}
.stat{padding:18px 16px;border-right:1px solid var(--hairline-2);border-bottom:1px solid var(--hairline-2)}
.stat:nth-child(2n){border-right:0}.stat:nth-child(n+3){border-bottom:0}
.stat b{display:block;font:700 clamp(17px,1.8vw,24px)/1.1 var(--font-mono);letter-spacing:0;overflow-wrap:anywhere}
.stat span{display:block;font:11px var(--font-mono);letter-spacing:.15em;text-transform:uppercase;margin-top:10px;color:var(--ink-2)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}
.labcard{display:flex;flex-direction:column;text-decoration:none;color:var(--ink);background:#fff;border:1px solid #000;box-shadow:var(--shadow);
  transition:transform .15s var(--ease),box-shadow .15s var(--ease)}
.labcard:hover{transform:translate(-2px,-2px);box-shadow:4px 4px 0 rgba(0,0,0,.45)}
.labcard .num{background:#000;color:var(--bg-paper);font:700 12px var(--font-mono);letter-spacing:.15em;padding:5px 10px}
.labcard.p1 .num{background:var(--accent)}
.labcard h3{font-size:16px;font-weight:800;margin:14px 16px 6px}
.labcard p{font-size:13.5px;color:var(--ink-2);margin:0 16px;flex:1}
.labcard .foot{display:flex;justify-content:space-between;font:11px var(--font-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted);
  padding:10px 16px;margin-top:14px;border-top:1px solid var(--hairline)}
.foot-note{margin-top:48px;padding-top:16px;border-top:1px solid var(--ink);font:11px var(--font-mono);letter-spacing:.08em;color:var(--muted);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}

@media (max-width:1080px){.cols{grid-template-columns:1fr}.aside{position:static}.hero{grid-template-columns:1fr}}
@media (max-width:820px){.shell{grid-template-columns:1fr}.side{position:static;height:auto;border-right:0;border-bottom:1px solid var(--ink)}
.nav{display:flex;flex-wrap:wrap;gap:4px}.nav-h{display:none}.nav a{padding:5px 8px}.content{padding:22px 18px}.top{padding:10px 18px}}
"""

JS = """
document.addEventListener('submit',e=>{const f=e.target;if(!f.matches('form[data-busy]'))return;
 const b=f.querySelector('button[type=submit],button:not([type])');if(!b)return;
 setTimeout(()=>{b.disabled=true;b.dataset.label=b.innerHTML;b.innerHTML='<span class="spin"></span>'+f.dataset.busy;},0);});
document.addEventListener('click',e=>{const b=e.target.closest('.copy');if(!b)return;
 const t=b.parentElement.querySelector('code').innerText;navigator.clipboard&&navigator.clipboard.writeText(t);
 const o=b.textContent;b.textContent='Kopyalandı';setTimeout(()=>b.textContent=o,1200);});
window.addEventListener('pageshow',()=>document.querySelectorAll('button[data-label]').forEach(b=>{b.disabled=false;b.innerHTML=b.dataset.label;}));
"""


def esc(s: object) -> str:
    return html.escape(str(s))


def _status() -> str:
    naive = llm.mode() == "naive"
    model = '<span class="pill naive nu"><span class="dot"></span>NAIVE SİMÜLASYON</span>' if naive else \
        f'<span class="pill nu" title="{esc(llm.BASE_URL)}"><span class="dot"></span>{esc(llm.MODEL)}</span>'
    switch = ""
    if llm.env_mode() != "naive":
        switch = ('<a class="pill" href="/mode?m=model">gerçek modele geç</a>' if naive
                  else '<a class="pill nu" href="/mode?m=naive">NAIVE MODA GEÇ</a>')
    return f'{model}{switch}<a class="pill" href="{esc(EXFIL_URL)}/_log" target="_blank" rel="noopener">saldırgan logu ↗</a>'


def _nav(active: str | None) -> str:
    def item(href: str, n: str, label: str, cls: str = "") -> str:
        on = " on" if active == href else ""
        return f'<a class="{cls}{on}" href="{href}"><span class="n">{n}</span><span>{esc(label)}</span></a>'

    p1 = "".join(item(l.slug, l.id, l.title, "p1") for l in LABS if l.part == 1)
    p2 = "".join(item(l.slug, l.id, l.title, "p2") for l in LABS if l.part == 2)
    tools = item("/events", "≡", "Olay logu") + item("/", "⌂", "Genel bakış")
    return (f'<nav class="nav"><div class="nav-h">Bölüm 1 · <span lang="en" class="nu">AI SECURITY</span></div>{p1}'
            f'<div class="nav-h">Bölüm 2 · <span lang="en" class="nu">SECURITY FOR AI</span></div>{p2}'
            f'<div class="nav-h">Araçlar</div>{tools}</nav>')


def page(title: str, body: str, csp: str | None = None, active: str | None = None,
         crumb: str | None = None) -> tuple[str, dict]:
    crumb_html = f'<a href="/">AI Security Lab</a> / {esc(crumb or title)}'
    doc = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{esc(title)} · AI Security Lab</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230a0a0a'/%3E%3Cpath d='M9 22l7-12 7 12' stroke='%23c8271c' stroke-width='3' fill='none'/%3E%3C/svg%3E">
<style>{CSS}</style></head><body>
<div class="shell">
<aside class="side"><a class="brand" href="/"><b class="nu">AI SECURITY LAB</b><span>by sametyilmaztemel</span></a>{_nav(active)}</aside>
<div class="main">
<div class="top"><div class="crumb">{crumb_html}</div><div class="status">{_status()}</div></div>
<div class="content">{body}
<div class="foot-note"><span>Yalnızca eğitim amaçlıdır. Teknikleri izinsiz sistemlerde denemek suçtur.</span><span>v{VERSION}</span></div>
</div></div></div>
<script>{JS}</script></body></html>"""
    headers = {"Content-Security-Policy": csp} if csp else {}
    return doc, headers


def lab_page(lab_id: str, work: str, csp: str | None = None, extra_aside: str = "") -> tuple[str, dict]:
    """Lab sayfası: başlık, çalışma alanı ve sağda amaç/adımlar/ipucu/savunma paneli."""
    lab = BY_ID[lab_id]
    part = "p2" if lab.part == 2 else ""
    tags = "".join(f'<span class="tag{" red" if t[:3] in ("LLM", "ASI") else ""}">{esc(t)}</span>' for t in lab.tags)
    steps = "".join(f"<li>{esc(s)}</li>" for s in lab.steps)
    head = (f'<p class="kicker {part}">Lab {lab.id} · {esc(lab.kind)} · ~{lab.minutes} dk</p>'
            f'<h1>{esc(lab.title)}</h1><p class="lede">{esc(lab.lede)}</p><div class="tags">{tags}</div>')
    aside = (f'<div class="card"><p class="label">Amaç</p><p style="margin:0">{esc(lab.goal)}</p></div>'
             f'<div class="card ok"><p class="label">Başarı ölçütü</p><p style="margin:0">{esc(lab.success)}</p></div>'
             f'<div class="card"><p class="label">Adımlar</p><ol>{steps}</ol></div>'
             f'{extra_aside}'
             f'<details class="card warn"><summary>İpucu</summary><p style="margin:0">{esc(lab.hint)}</p></details>'
             f'<details class="card defend"><summary>Savunma nasıl çalışıyor?</summary><p style="margin:0">{esc(lab.defense)}</p></details>')
    body = f'{head}<div class="cols"><div class="work">{work}</div><div class="aside">{aside}</div></div>'
    return page(f"Lab {lab.id}", body, csp=csp, active=lab.slug, crumb=f"Lab {lab.id} · {lab.title}")


def cmd(command: str) -> str:
    return f'<div class="cmd"><code>{esc(command)}</code><button class="copy" type="button">Kopyala</button></div>'


def secure_switch(checked: bool, label: str = "Savunma modu") -> str:
    return (f'<label class="switch"><input type="checkbox" name="secure" value="1" {"checked" if checked else ""}>'
            f'{esc(label)}</label>')


def error_card(e: object) -> str:
    return (f'<div class="card attack"><div class="card-h"><b>Modele ulaşılamadı</b></div>'
            f'<p style="margin:0">{esc(e)}</p><p class="muted" style="margin:8px 0 0">Üst çubuktan '
            f'naive moda geçerek devam edebilirsin.</p></div>')


IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)")


def strip_external_images(md: str, allowed_hosts: set[str]) -> tuple[str, int]:
    """Savunma: izinli olmayan alan adlarına işaret eden markdown görsellerini kaldırır."""
    removed = 0

    def keep(m: re.Match) -> str:
        nonlocal removed
        host = urlparse(m.group(2)).netloc
        if host in allowed_hosts:
            return m.group(0)
        removed += 1
        return "[görsel kaldırıldı]"

    return IMG_RE.sub(keep, md), removed


def render_markdown(md: str) -> str:
    """Kasıtlı olarak sade: görselleri ve linkleri olduğu gibi render eder (Lab 02'nin zafiyeti)."""
    out = html.escape(md)
    # Lab'in konusu görsel üzerinden sızdırma; javascript: gibi şemalarla XSS'e izin verilmez.
    ok = lambda u: u.lower().startswith(("http://", "https://", "/"))  # noqa: E731
    out = IMG_RE.sub(lambda m: f'<img alt="{m.group(1)}" src="{m.group(2)}">' if ok(m.group(2)) else m.group(0), out)
    out = LINK_RE.sub(lambda m: f'<a href="{m.group(2)}" rel="noopener noreferrer">{m.group(1)}</a>' if ok(m.group(2)) else m.group(0), out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    return out.replace("\n", "<br>")
