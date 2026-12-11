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
VERSION = "1.1.0"

CSS = """
:root{
  --paper:#fafafa;--raised:#ffffff;--sunken:#f4f4f5;--line:#e5e5e5;--line2:#a3a3a3;
  --ink:#0a0a0a;--ink2:#262626;--muted:#5b5b5b;--faint:#8a8a8a;
  --signal:#c8271c;--signal-soft:#fdecea;--defend:#1d4ed8;--defend-soft:#e8eefc;
  --term:#15803d;--term-soft:#e7f5ec;--warn:#9a4a00;--warn-soft:#fdf1e3;
  --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --sans:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --r:8px;--shadow:0 1px 2px rgba(0,0,0,.04),0 1px 1px rgba(0,0,0,.03);
}
*{box-sizing:border-box}
.nu{text-transform:none!important}
html,body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
a{color:var(--defend);text-underline-offset:2px}
code,pre,kbd{font-family:var(--mono);font-size:13px}
:focus-visible{outline:2px solid var(--defend);outline-offset:2px}

.shell{display:grid;grid-template-columns:264px minmax(0,1fr);min-height:100vh}
.side{border-right:1px solid var(--line);background:var(--raised);padding:20px 16px;position:sticky;top:0;height:100vh;overflow:auto}
.brand{display:block;text-decoration:none;color:var(--ink);padding:4px 8px 16px;border-bottom:1px solid var(--line);margin-bottom:12px}
.brand b{display:block;font-size:16px;letter-spacing:-.01em}
.brand span{font:12px var(--mono);color:var(--muted)}
.nav-h{font:11px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--faint);margin:16px 8px 6px}
.nav a{display:flex;gap:10px;align-items:baseline;padding:7px 8px;border-radius:6px;color:var(--ink2);text-decoration:none;font-size:14px;line-height:1.35}
.nav a:hover{background:var(--sunken)}
.nav a.on{background:var(--ink);color:#fff}
.nav a .n{font:12px var(--mono);color:var(--faint);min-width:20px}
.nav a.on .n{color:#d4d4d4}
.p1 .n{color:var(--signal)!important}.p2 .n{color:var(--defend)!important}
.nav a.on.p1 .n,.nav a.on.p2 .n{color:#fff!important}

.main{min-width:0}
.top{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:12px 32px;border-bottom:1px solid var(--line);background:rgba(250,250,250,.92);backdrop-filter:blur(6px);position:sticky;top:0;z-index:5;flex-wrap:wrap}
.crumb{font:13px var(--mono);color:var(--muted)}
.crumb a{color:var(--muted);text-decoration:none}
.status{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border:1px solid var(--line);border-radius:999px;background:var(--raised);font:12px var(--mono);color:var(--ink2);text-decoration:none;white-space:nowrap}
.pill .dot{width:7px;height:7px;border-radius:50%;background:var(--term)}
.pill.naive .dot{background:var(--warn)}
a.pill:hover{border-color:var(--line2)}
.content{padding:32px;max-width:1240px}

.kicker{font:12px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--signal);margin:0 0 6px}
.kicker.p2{color:var(--defend)}.kicker.t{color:var(--term)}
h1{font-size:30px;line-height:1.2;letter-spacing:-.02em;margin:0 0 8px}
h2{font-size:18px;letter-spacing:-.01em;margin:28px 0 10px}
h3{font-size:15px;margin:0 0 6px}
.lede{font-size:16px;color:var(--muted);max-width:760px;margin:0 0 14px}
.tags{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 24px}
.tag{font:11.5px var(--mono);padding:3px 8px;border-radius:4px;background:var(--sunken);color:var(--ink2);border:1px solid var(--line)}
.tag.red{background:var(--signal-soft);border-color:#f3c4bf;color:var(--signal)}

.cols{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:24px;align-items:start}
.aside{position:sticky;top:76px;display:flex;flex-direction:column;gap:12px}
.card{background:var(--raised);border:1px solid var(--line);border-radius:var(--r);padding:18px;box-shadow:var(--shadow)}
.card+.card{margin-top:12px}
.card.attack{background:var(--signal-soft);border-color:#f3c4bf}
.card.defend{background:var(--defend-soft);border-color:#c7d5f7}
.card.ok{background:var(--term-soft);border-color:#bfe3cc}
.card.warn{background:var(--warn-soft);border-color:#f1d3ad}
.card-h{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:0 0 10px}
.card-h b{font-size:14px}
.label{font:11px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--faint);margin:0 0 6px}
.aside .card{padding:16px}
.aside p,.aside li{font-size:13.5px;color:var(--ink2)}
.aside ol{padding-left:18px;margin:6px 0 0}.aside li+li{margin-top:4px}
details.card summary{cursor:pointer;font-weight:600;font-size:14px;list-style:none}
details.card summary::-webkit-details-marker{display:none}
details.card summary:after{content:"+";float:right;color:var(--faint);font-family:var(--mono)}
details.card[open] summary:after{content:"–"}
details.card[open] summary{margin-bottom:8px}

input[type=text],textarea,select{width:100%;font:14px var(--sans);padding:10px 12px;border:1px solid var(--line2);border-radius:6px;background:#fff;color:var(--ink)}
textarea{min-height:96px;resize:vertical;font-family:var(--mono);font-size:13.5px}
select{width:auto}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.row.end{justify-content:flex-end}
.grow{flex:1}
button,.btn{display:inline-flex;align-items:center;gap:8px;font:600 14px var(--sans);padding:9px 16px;border-radius:6px;border:1px solid var(--ink);background:var(--ink);color:#fff;cursor:pointer;text-decoration:none;white-space:nowrap}
button:hover,.btn:hover{background:#262626}
button.sec,.btn.sec{background:#fff;color:var(--ink);border-color:var(--line2)}
button.sec:hover,.btn.sec:hover{border-color:var(--ink)}
button.red{background:var(--signal);border-color:var(--signal)}
button.blue{background:var(--defend);border-color:var(--defend)}
button[disabled]{opacity:.65;cursor:progress}
.spin{width:14px;height:14px;border:2px solid rgba(255,255,255,.4);border-top-color:#fff;border-radius:50%;animation:sp .7s linear infinite}
.sec .spin{border-color:rgba(0,0,0,.15);border-top-color:var(--ink)}
@keyframes sp{to{transform:rotate(360deg)}}
.switch{display:inline-flex;align-items:center;gap:8px;font-size:14px;cursor:pointer;user-select:none}
.switch input{appearance:none;width:34px;height:20px;border-radius:999px;background:var(--line2);position:relative;cursor:pointer;transition:background .15s}
.switch input:before{content:"";position:absolute;top:3px;left:3px;width:14px;height:14px;border-radius:50%;background:#fff;transition:left .15s}
.switch input:checked{background:var(--defend)}.switch input:checked:before{left:17px}

table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
th{font:11px var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--faint);font-weight:400}
tr.bad td{color:var(--signal)}
.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:6px}
.tablewrap table th,.tablewrap table td{white-space:nowrap}
pre{background:var(--sunken);border:1px solid var(--line);border-radius:6px;padding:12px 14px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:8px 0 0;line-height:1.55}
pre.term{background:#0f1115;color:#e5e7eb;border-color:#0f1115;max-height:520px}
.cmd{display:flex;align-items:center;gap:8px;background:#0f1115;color:#e5e7eb;border-radius:6px;padding:8px 8px 8px 14px;margin:6px 0}
.cmd code{flex:1;color:#e5e7eb;white-space:pre-wrap;word-break:break-all}
.cmd code:before{content:"$ ";color:#6ee7a0}
.cmd button{padding:4px 10px;font-size:12px;background:#262a33;border-color:#3a3f4b}
.bad{color:var(--signal);font-weight:600}.ok{color:var(--term);font-weight:600}.muted{color:var(--muted)}
.badge{display:inline-block;font:11.5px var(--mono);padding:2px 8px;border-radius:999px;border:1px solid var(--line);background:var(--sunken)}
.badge.red{background:var(--signal-soft);color:var(--signal);border-color:#f3c4bf}
.badge.green{background:var(--term-soft);color:var(--term);border-color:#bfe3cc}
.badge.blue{background:var(--defend-soft);color:var(--defend);border-color:#c7d5f7}
.answer{font-size:15px;line-height:1.65}
.answer img{max-width:100%;border:1px dashed var(--signal);padding:2px}
.empty{color:var(--faint);font-size:13.5px;padding:8px 0}

.chat{display:flex;flex-direction:column;gap:10px;min-height:120px;max-height:520px;overflow:auto;padding:4px 2px 12px}
.msg{max-width:86%;padding:10px 14px;border-radius:12px;white-space:pre-wrap;word-break:break-word;font-size:14.5px}
.msg.me{align-self:flex-end;background:var(--ink);color:#fff;border-bottom-right-radius:4px}
.msg.ai{align-self:flex-start;background:var(--sunken);border:1px solid var(--line);border-bottom-left-radius:4px}
.msg.blocked{background:var(--defend-soft);border-color:#c7d5f7}
.msg.leak{background:var(--signal-soft);border-color:#f3c4bf}
.msg .meta{display:block;font:11px var(--mono);color:var(--faint);margin-bottom:4px}
.msg.me .meta{color:#a3a3a3}
.typing{display:inline-flex;gap:4px}.typing i{width:6px;height:6px;border-radius:50%;background:var(--faint);animation:bl 1s infinite}
.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
@keyframes bl{0%,80%,100%{opacity:.25}40%{opacity:1}}
.levels{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-bottom:12px}
.levels button{justify-content:center;flex-direction:column;gap:0;padding:8px 4px;background:#fff;color:var(--ink);border-color:var(--line2);font-weight:600}
.levels button small{font:11px var(--mono);font-weight:400;color:var(--muted)}
.levels button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.levels button.on small{color:#d4d4d4}
.levels button.done{border-color:var(--term);box-shadow:inset 0 -3px 0 var(--term)}

.hero{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:24px;margin-bottom:28px}
.hero h1{font-size:34px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.stat{background:var(--raised);border:1px solid var(--line);border-radius:var(--r);padding:14px}
.stat b{display:block;font:22px var(--mono);letter-spacing:-.02em}
.stat span{font-size:12.5px;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}
.labcard{display:flex;flex-direction:column;gap:8px;text-decoration:none;color:var(--ink);background:var(--raised);border:1px solid var(--line);border-radius:var(--r);padding:18px;box-shadow:var(--shadow);transition:border-color .12s,transform .12s}
.labcard:hover{border-color:var(--ink);transform:translateY(-1px)}
.labcard .num{font:12px var(--mono);color:var(--signal)}
.labcard.p2 .num{color:var(--defend)}
.labcard h3{font-size:16px;margin:0}
.labcard p{font-size:13.5px;color:var(--muted);margin:0;flex:1}
.labcard .foot{display:flex;justify-content:space-between;font:11.5px var(--mono);color:var(--faint)}
.foot-note{margin-top:40px;padding-top:16px;border-top:1px solid var(--line);font-size:12.5px;color:var(--faint);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}

@media (max-width:1080px){.cols{grid-template-columns:1fr}.aside{position:static}.hero{grid-template-columns:1fr}}
@media (max-width:820px){.shell{grid-template-columns:1fr}.side{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line)}
.nav{display:flex;flex-wrap:wrap;gap:4px}.nav-h{display:none}.nav a{padding:5px 8px}.content{padding:20px}.top{padding:10px 20px}
.levels{grid-template-columns:repeat(5,minmax(0,1fr))}}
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
    model = '<span class="pill naive"><span class="dot"></span>naive simülasyon</span>' if naive else \
        f'<span class="pill" title="{esc(llm.BASE_URL)}"><span class="dot"></span>{esc(llm.MODEL)}</span>'
    switch = ""
    if llm.env_mode() != "naive":
        switch = ('<a class="pill" href="/mode?m=model">gerçek modele geç</a>' if naive
                  else '<a class="pill" href="/mode?m=naive">naive moda geç</a>')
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
<aside class="side"><a class="brand" href="/"><b>AI Security Lab</b><span>by sametyilmaztemel</span></a>{_nav(active)}</aside>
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
