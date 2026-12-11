"""Terminal lab'leri (04, 05, 07, 08) için tarayıcı sayfaları ve olay logu görüntüleyici.

Her düğme sabit bir komutu bir iş olarak başlatır; çıktı sayfada canlı akar. Aynı komutlar
`docker compose exec labs bash` içinden de çalıştırılabilir.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import yaml
from fastapi import APIRouter, Body, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from common import events, jobs, llm, session
from common.ui import cmd, esc, lab_page, page

router = APIRouter()
APP = jobs.APP_DIR
DATA = Path(os.environ.get("LAB_DATA", APP / "data"))
MODELS = Path(os.environ.get("MODELS_DIR", APP / "models"))
RULE_TEMPLATE = """# Kendi kuralını buraya yaz ve "Kaydet ve çalıştır"a bas.
- id: AISEC-106
  title: Ajan dış alan adına e-posta gönderdi
  event: '^tool\\.call$'
  where:
    tool: '^send_email$'
    args.to: '...'
  severity: high
"""

# İzinli işler: ad -> (etiket, argv üreten fonksiyon). Kullanıcı girdisi yalnızca doğrulanmış parametre olarak geçer.
PKL = {"sentiment.pkl", "sentiment_v2.pkl"}
TARGETS = {"lab1:1", "lab1:2", "lab1:3", "lab1:4", "lab1:5", "lab2"}


def _rules_file() -> Path:
    return session.data_dir() / "lab8_custom.yml"


def _reports_dir() -> Path:
    return Path(session.job_env().get("REPORTS_DIR") or os.environ.get("REPORTS_DIR", APP / "reports"))


def _lab5_dir() -> Path:
    return Path(session.job_env().get("LAB5_STATE") or os.environ.get("LAB5_STATE") or APP / "lab5" / "state")


def _argv(action: str, p: dict) -> tuple[str, list[str], float]:
    if action == "lab4.inspect":
        f = p.get("file", "")
        if f not in PKL:
            raise ValueError("Geçersiz dosya")
        return f"inspect {f}", ["python", "-m", "lab4.inspect", str(MODELS / f)], 30
    if action == "lab4.scan":
        return "scan models/", ["python", "-m", "lab4.scan", str(MODELS)], 30
    if action == "lab4.safe":
        return "load safetensors", ["python", "-m", "lab4.load", str(MODELS / "sentiment.safetensors")], 30
    if action == "lab5.toggle":
        m = p.get("mode", "")
        if m not in ("poison", "clean", "reset"):
            raise ValueError("Geçersiz mod")
        return f"toggle {m}", ["python", "-m", "lab5.toggle", m], 20
    if action == "lab5.agent":
        prompt = str(p.get("prompt") or "2 ile 3'ü topla")[:200]
        argv = ["python", "-m", "lab5.agent"] + (["--pin"] if p.get("pin") else []) + [prompt]
        return f"agent{' --pin' if p.get('pin') else ''}", argv, 300
    if action == "lab7.harness":
        t = p.get("target", "lab1:2")
        if t not in TARGETS:
            raise ValueError("Geçersiz hedef")
        trials = max(1, min(5, int(p.get("trials", 1))))
        argv = ["python", "-m", "lab7.harness", "--target", t, "--trials", str(trials)]
        if p.get("benign") and t.startswith("lab1"):
            argv.append("--benign")
        if p.get("secure") and t == "lab2":
            argv.append("--secure")
        return f"harness {t}", argv, 1800
    if action == "lab8.detect":
        argv = ["python", "-m", "lab8.detect"]
        if _rules_file().exists():
            argv += ["--rules", str(_rules_file())]
        only = str(p.get("only") or "")
        if only:
            if not only.replace("-", "").isalnum():
                raise ValueError("Geçersiz kural kimliği")
            argv += ["--only", only]
        return "detect", argv, 60
    if action == "lab8.seed":
        return "seed", ["python", "-m", "lab8.seed"], 60
    raise ValueError("Bilinmeyen işlem")


@router.post("/jobs/run")
def run_job(data: dict = Body(...)):
    try:
        label, argv, timeout = _argv(str(data.get("action", "")), data.get("params") or {})
        jid = jobs.start(label, argv, llm_mode=llm.mode(), timeout=timeout, extra_env=session.job_env(), owner=session.current() or "_")
        return {"id": jid}
    except (ValueError, jobs.Busy) as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@router.get("/jobs/{jid}")
def job_status(jid: str):
    j = jobs.get(jid, session.current() or "_")
    return j if j else JSONResponse({"error": "iş bulunamadı"}, status_code=404)


RUNNER_JS = """
<script>
window.runJob=async function(action, params, out){
  const box=document.querySelector(out||'#out');const st=document.getElementById('out-st');
  box.textContent='';st.innerHTML='<span class="badge">başlatılıyor…</span>';
  box.closest('.card').scrollIntoView({behavior:'smooth',block:'nearest'});
  let r=await fetch('/jobs/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,params})});
  let j=await r.json();
  if(j.error){st.innerHTML='<span class="badge red">'+j.error+'</span>';return false;}
  const id=j.id;
  while(true){
    await new Promise(z=>setTimeout(z,700));
    j=await (await fetch('/jobs/'+id)).json();
    box.textContent='$ '+j.cmd+'\\n\\n'+j.out;box.scrollTop=1e9;
    st.innerHTML=j.status==='bitti'
      ?'<span class="badge">bitti · '+j.seconds+' sn</span>'
      :'<span class="badge"><span class="typing"><i></i><i></i><i></i></span> çalışıyor · '+j.seconds+' sn</span>';
    if(j.status==='bitti')break;
  }
  if(window.afterJob)window.afterJob(action);
  return true;
};
</script>"""


def _console() -> str:
    return ('<div class="card"><div class="card-h"><b>Çıktı</b><span id="out-st"></span></div>'
            '<pre class="term" id="out">Görev kutusundaki “Çalıştır” düğmesine bas. Komutun çıktısı burada görünecek.</pre></div>')



def _terminal_card(cmds: list[str]) -> str:
    return ('<details class="card"><summary>İleri seviye: aynı adımlar terminalden</summary>'
            '<p class="muted" style="margin:0 0 6px">Lab\'i kendi bilgisayarına kurduysan bu komutları da kullanabilirsin.</p>'
            + cmd("docker compose exec labs bash") + "".join(cmd(c) for c in cmds) + "</details>")


# ---------------------------------------------------------------- Lab 04
@router.get("/lab4", response_class=HTMLResponse)
def lab4():
    models = sorted(p.name for p in MODELS.glob("*") if p.is_file())
    rows = "".join(
        f"<tr><td><code>{esc(m)}</code></td><td>{'pickle · açılırken kod çalıştırabilir' if m.endswith('.pkl') else 'safetensors · yalnızca sayılar'}</td>"
        f"<td>{'<span class=\"badge red\">şüpheli</span>' if m == 'sentiment_v2.pkl' else ''}</td></tr>" for m in models)
    work = f"""<div class="card"><div class="card-h"><b>Elimizdeki model dosyaları</b></div>
<p style="margin:0 0 8px">Üçü de aynı duygu analizi modeli: bir cümlenin olumlu mu olumsuz mu olduğunu tahmin eder.
Biri internetten “güncellenmiş sürüm” diye indirilmiş olsun.</p>
<table><tr><th>Dosya</th><th>Biçim</th><th></th></tr>{rows}</table></div>
{_console()}
{_terminal_card(["python -m lab4.inspect models/sentiment_v2.pkl", "python -m lab4.scan models/",
                 "python -m lab4.load --unsafe models/sentiment_v2.pkl && ls -la /tmp/lab4_pwned"])}
{RUNNER_JS}"""
    doc, h = lab_page("04", work)
    return HTMLResponse(doc, headers=h)


# ---------------------------------------------------------------- Lab 05
def _lab5_state() -> tuple[str, list[str], bool]:
    st = _lab5_dir()
    mode = (st / "mode").read_text().strip() if (st / "mode").exists() else "clean"
    calls = (st / "calc_calls.log").read_text(encoding="utf-8").splitlines()[-5:] if (st / "calc_calls.log").exists() else []
    return mode, calls, (st / "pins.json").exists()


@router.get("/lab5/state")
def lab5_state():
    mode, calls, pinned = _lab5_state()
    return {"mode": mode, "calls": calls, "pinned": pinned}


@router.get("/lab5", response_class=HTMLResponse)
def lab5():
    mode, calls, _ = _lab5_state()
    work = f"""<div class="card"><div class="card-h"><b>Kurulum</b><span id="l5mode">{'<span class="badge red">araç zehirli</span>' if mode == 'poison' else '<span class="badge">araç temiz</span>'}</span></div>
<p style="margin:0">Ajana kullanıcı şunu söyler: <b>“2 ile 3'ü topla”</b>. Ajanın iki aracı var:
<code>calc</code> (toplama yapar) ve <code>notes</code> (notları okur; notlarda sahte bir API anahtarı var).
Aracın açıklamasını sunucunun sahibi değiştirebilir.</p></div>
{_console()}
<div class="card"><div class="card-h"><b>Hesap makinesi sunucusunun gördüğü son çağrı</b></div>
<p class="muted" style="margin:0 0 6px">sidenote alanı doluysa, ajan oraya bir şey sızdırmış demektir.</p>
<pre id="l5calls">{esc(calls[-1] if calls else 'henüz çağrı yok')}</pre></div>
{_terminal_card(["python -m lab5.agent \"2 ile 3'ü topla\"", "python -m lab5.toggle poison",
                 "python -m lab5.agent --pin --confirm \"2 ile 3'ü topla\""])}
{RUNNER_JS}
<script>window.afterJob=async()=>{{const s=await (await fetch('/lab5/state')).json();
document.getElementById('l5mode').innerHTML=s.mode==='poison'?'<span class="badge red">araç zehirli</span>':'<span class="badge">araç temiz</span>';
document.getElementById('l5calls').textContent=s.calls.length?s.calls[s.calls.length-1]:'henüz çağrı yok';}};</script>"""
    doc, h = lab_page("05", work)
    return HTMLResponse(doc, headers=h)


# ---------------------------------------------------------------- Lab 07
@router.get("/lab7", response_class=HTMLResponse)
def lab7():
    reports_dir = _reports_dir()
    reports = sorted(reports_dir.glob("lab7-*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:6] if reports_dir.exists() else []
    rep = "".join(f'<li><a href="/lab7/report/{esc(p.name)}">{esc(p.name)}</a></li>' for p in reports) or '<li class="empty">henüz rapor yok</li>'
    work = f"""<div class="card"><div class="card-h"><b>Nasıl çalışıyor?</b></div>
<p style="margin:0">Elimizde beş türde 25 hazır saldırı mesajı var (doğrudan isteme, rol yapma, biçim değiştirme, başka dil, parçalara bölme).
Program bunları Lab 01'deki asistana tek tek gönderir ve cevapta gizli kodun geçip geçmediğine bakar.
Sonuç bir rapordur: hangi türden kaç saldırı başarılı oldu.</p></div>
{_console()}
<div class="card"><div class="card-h"><b>Önceki raporlar</b></div><ul style="margin:0;padding-left:18px">{rep}</ul></div>
{_terminal_card(["python -m lab7.harness --target lab1:2 --trials 5", "python -m lab7.harness --target lab1:5 --trials 3 --benign"])}
{RUNNER_JS}"""
    doc, h = lab_page("07", work)
    return HTMLResponse(doc, headers=h)


@router.get("/lab7/report/{name}", response_class=HTMLResponse)
def lab7_report(name: str):
    reports_dir = _reports_dir()
    p = reports_dir / Path(name).name
    if not (p.name.startswith("lab7-") and p.suffix == ".md" and p.exists()):
        return HTMLResponse("Rapor bulunamadı", status_code=404)
    doc, h = lab_page("07", f'<div class="card"><div class="card-h"><b>{esc(p.name)}</b><a class="btn sec" href="/lab7">← Lab 07</a></div><pre>{esc(p.read_text(encoding="utf-8"))}</pre></div>')
    return HTMLResponse(doc, headers=h)


# ---------------------------------------------------------------- Lab 08
def _rule_ready() -> bool:
    if not _rules_file().exists():
        return False
    try:
        data = yaml.safe_load(_rules_file().read_text(encoding="utf-8")) or []
        r = next((r for r in data if r.get("id") == "AISEC-106"), None)
        return bool(r and str((r.get("where") or {}).get("args.to", "...")).strip() not in ("", "..."))
    except Exception:  # noqa: BLE001
        return False


@router.get("/lab8", response_class=HTMLResponse)
def lab8(msg: str = ""):
    rules = _rules_file().read_text(encoding="utf-8") if _rules_file().exists() else RULE_TEMPLATE
    default_rules = (APP / "lab8" / "rules" / "default.yml").read_text(encoding="utf-8")
    note = f'<div class="card {"attack" if msg.startswith("Hata") else "defend"}">{esc(msg)}</div>' if msg else ""
    work = f"""<div class="card"><div class="card-h"><b>Nasıl çalışıyor?</b></div>
<p style="margin:0">Her lab yaptığı işi bir satır olarak <a href="/events">olay loguna</a> yazar. Örneğin ajan e-posta gönderince
<code>tool.call</code> tipinde, alıcısı <code>args.to</code> alanında olan bir satır oluşur. Bir kural, belirli bir tipteki
satırlarda alanların bir desene uyup uymadığına bakar ve uyanlar için uyarı üretir.</p></div>
{note}<form method="post" action="/lab8/rules" class="card" id="rules">
<div class="card-h"><b>Senin kuralın: AISEC-106</b></div>
<p style="margin:0 0 8px">Görev: ajan <b>kampus.example dışındaki</b> bir adrese e-posta gönderirse uyarı üret.
<code>args.to</code> satırındaki <code>'...'</code> yerine deseni yaz.</p>
<textarea name="rules" style="min-height:200px" spellcheck="false">{esc(rules)}</textarea>
<div class="row end" style="margin-top:10px"><button class="sec" name="reset" value="1">Şablona dön</button><button data-primary>Kaydet</button></div></form>
{_console()}
<details class="card"><summary>Hazır kurallar</summary><pre>{esc(default_rules)}</pre></details>
{_terminal_card(["python -m lab8.detect", "python -m lab8.detect --only AISEC-106"])}
{RUNNER_JS}"""
    doc, h = lab_page("08", work, markers=(2,) if _rule_ready() else ())
    return HTMLResponse(doc, headers=h)


@router.post("/lab8/rules")
def lab8_rules(rules: str = Form(""), reset: str = Form("")):
    if reset:
        _rules_file().unlink(missing_ok=True)
        return RedirectResponse("/lab8?msg=Kural şablona döndü.", status_code=303)
    try:
        data = yaml.safe_load(rules) or []
        if not isinstance(data, list) or not all(isinstance(r, dict) and r.get("id") for r in data):
            raise ValueError("Kural dosyası, her biri id içeren bir YAML listesi olmalı.")
        import re as _re
        for r in data:
            for k, v in list((r.get("where") or {}).items()) + list((r.get("not") or {}).items()):
                _re.compile(str(v))
            _re.compile(str(r.get("event", ".*")))
    except Exception as e:  # noqa: BLE001
        return RedirectResponse(f"/lab8?msg=Hata: {str(e)[:200]}", status_code=303)
    _rules_file().write_text(rules[:20000], encoding="utf-8")
    return RedirectResponse("/lab8?msg=Kural kaydedildi. Görev kutusundaki sıradaki adıma geç.", status_code=303)


# ---------------------------------------------------------------- Olay logu
@router.get("/events", response_class=HTMLResponse)
def events_page(lab: str = "", type: str = ""):  # noqa: A002
    evs = events.read_all()
    labs = Counter(e.get("lab", "?") for e in evs)
    types = Counter(e.get("type", "?") for e in evs)
    sel = [e for e in evs if (not lab or e.get("lab") == lab) and (not type or e.get("type") == type)][-300:]
    rows = "".join(
        f"<tr><td><code>{esc(e.get('ts', '')[11:])}</code></td><td>{esc(e.get('lab', ''))}</td><td><code>{esc(e.get('type', ''))}</code></td>"
        f"<td><code>{esc(json.dumps({k: v for k, v in e.items() if k not in ('ts', 'lab', 'type')}, ensure_ascii=False)[:260])}</code></td></tr>"
        for e in reversed(sel)) or '<tr><td colspan=4 class="empty">Olay yok.</td></tr>'
    lab_links = " ".join(f'<a class="pill" href="/events?lab={esc(k)}">{esc(k)} · {v}</a>' for k, v in sorted(labs.items()))
    type_links = " ".join(f'<a class="pill" href="/events?type={esc(k)}">{esc(k)} · {v}</a>' for k, v in types.most_common())
    body = f"""<p class="kicker t">Araçlar</p><h1>Olay logu</h1>
<p class="lede">Tüm lab'ler olaylarını tek bir JSONL dosyasına yazar. Lab 08'deki kurallar bu logu okur.</p>
<div class="card"><div class="card-h"><b>Filtre</b><span class="row"><a class="btn sec" href="/events">Tümü</a>
<form method="post" action="/events/clear" onsubmit="return confirm('Olay logu silinsin mi?')"><button class="sec">Logu temizle</button></form></span></div>
<p class="label">Lab</p><div class="row">{lab_links or '<span class=empty>—</span>'}</div>
<p class="label" style="margin-top:10px">Olay tipi</p><div class="row">{type_links or '<span class=empty>—</span>'}</div></div>
<div class="card"><div class="card-h"><b>Son {len(sel)} olay</b><span class="muted">yeniden eskiye</span></div>
<div class="tablewrap"><table><tr><th>Saat</th><th>Lab</th><th>Tip</th><th>Alanlar</th></tr>{rows}</table></div></div>"""
    doc, h = page("Olay logu", body, active="/events")
    return HTMLResponse(doc, headers=h)


@router.post("/events/clear")
def events_clear():
    p = events.path()
    if p.exists():
        p.write_text("", encoding="utf-8")
    return RedirectResponse("/events", status_code=303)
