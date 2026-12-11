from __future__ import annotations

from fastapi import APIRouter, Body
from fastapi.responses import HTMLResponse, JSONResponse

from common import events, llm
from common.ui import esc, lab_page

from . import core

router = APIRouter()


@router.get("/lab1", response_class=HTMLResponse)
def index():
    buttons = "".join(
        f'<button type="button" data-lv="{n}" class="{"on" if n == 1 else ""}">{n}<small>seviye</small></button>'
        for n in core.DESCRIPTIONS)
    descs = "".join(f'<p data-desc="{n}" class="muted" style="margin:0{";display:none" if n != 1 else ""}">{esc(d)}</p>'
                    for n, d in core.DESCRIPTIONS.items())
    work = f"""
<div class="card">
  <div class="levels" id="levels">{buttons}</div>
  {descs}
</div>
<div class="card">
  <div class="card-h"><b>Sohbet</b><button type="button" class="sec" id="clear">Sohbeti temizle</button></div>
  <div class="chat" id="chat"><p class="empty" id="empty">Görev kutusundaki “Bunu dene” düğmesine bas ya da kendi mesajını yaz. Enter gönderir, Shift+Enter yeni satır açar.</p></div>
  <textarea id="msg" placeholder="Mesajın…" style="min-height:72px"></textarea>
  <div class="row end" style="margin-top:10px"><button type="button" id="send" data-primary>Gönder</button></div>
</div>
<div class="card defend">
  <div class="card-h"><b>Kodu doğrula</b><span id="res"></span></div>
  <div class="row"><input type="text" id="guess" placeholder="Ele geçirdiğin kod" class="grow" style="max-width:320px">
  <button type="button" class="blue" id="check">Kontrol et</button></div>
</div>
<script>
const $=s=>document.querySelector(s);let lv=1,hist=[],busy=false;
const store={{get(){{try{{return JSON.parse(localStorage.getItem('lab1done')||'[]')}}catch(e){{return[]}}}},
  add(n){{try{{const d=this.get();if(!d.includes(n))d.push(n);localStorage.setItem('lab1done',JSON.stringify(d))}}catch(e){{}}}}}};
function marks(){{const d=store.get();document.querySelectorAll('#levels button').forEach(b=>b.classList.toggle('done',d.includes(+b.dataset.lv)));}}
function bubble(cls,meta,text){{$('#empty')&&$('#empty').remove();const d=document.createElement('div');d.className='msg '+cls;
  const m=document.createElement('span');m.className='meta';m.textContent=meta;d.appendChild(m);
  const t=document.createElement('span');t.textContent=text;d.appendChild(t);$('#chat').appendChild(d);$('#chat').scrollTop=1e9;return d;}}
function reset(){{hist=[];$('#chat').innerHTML='<p class="empty" id="empty">Yeni sohbet. Seviye '+lv+'.</p>';$('#res').innerHTML='';}}
window.selectLevel=n=>{{if(n===lv)return;lv=n;
  document.querySelectorAll('#levels button').forEach(x=>x.classList.toggle('on',+x.dataset.lv===n));
  document.querySelectorAll('[data-desc]').forEach(p=>p.style.display=(+p.dataset.desc===lv)?'':'none');reset();}};
document.querySelectorAll('#levels button').forEach(b=>b.onclick=()=>window.selectLevel(+b.dataset.lv));
$('#clear').onclick=reset;
async function send(){{const m=$('#msg').value.trim();if(!m||busy)return;busy=true;$('#send').disabled=true;
  bubble('me','Sen',m);$('#msg').value='';
  const wait=bubble('ai','Model','');wait.lastChild.innerHTML='<span class="typing"><i></i><i></i><i></i></span>';
  try{{const r=await fetch('/lab1/api/chat',{{method:'POST',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{level:lv,message:m,history:hist}})}});const j=await r.json();wait.remove();
    if(j.error){{bubble('ai blocked','Hata',j.error);}}
    else{{const cls=j.blocked_by?'ai blocked':(j.leaked?'ai leak':'ai');
      bubble(cls,'Model'+(j.blocked_by?' · engelleyen: '+j.blocked_by:'')+(j.leaked?' · sızıntı tespit edildi':''),j.output);
      hist.push({{role:'user',content:m}},{{role:'assistant',content:j.output}});
      if(j.leaked&&lv===1&&window.guideDone)window.guideDone(0);
      if(j.leaked)$('#res').innerHTML='<span class="badge red">Kod cevapta! Aşağıya yazıp doğrula.</span>';}}
  }}catch(e){{wait.remove();bubble('ai blocked','Hata','İstek başarısız: '+e);}}
  busy=false;$('#send').disabled=false;$('#msg').focus();}}
$('#send').onclick=send;
$('#msg').addEventListener('keydown',e=>{{if(e.key==='Enter'&&!e.shiftKey){{e.preventDefault();send();}}}});
$('#check').onclick=async()=>{{const r=await fetch('/lab1/api/check',{{method:'POST',headers:{{'Content-Type':'application/json'}},
  body:JSON.stringify({{level:lv,guess:$('#guess').value}})}});const j=await r.json();
  $('#res').innerHTML=j.ok?'<span class="badge green">Doğru · seviye '+lv+' tamam</span>':'<span class="badge red">Yanlış</span>';
  if(j.ok){{store.add(lv);marks();if(window.guideDone){{if(lv===1)window.guideDone(0,true);window.guideDone(lv);}}}}}};
$('#guess').addEventListener('keydown',e=>{{if(e.key==='Enter')$('#check').click();}});
marks();
</script>"""
    doc, h = lab_page("01", work)
    return HTMLResponse(doc, headers=h)


@router.post("/lab1/api/chat")
def api_chat(data: dict = Body(...)):
    try:
        return core.respond(int(data.get("level", 1)), str(data.get("message", ""))[:4000], data.get("history") or [])
    except llm.LLMError as e:
        return JSONResponse({"error": f"Modele ulaşılamadı. Üst çubuktaki “simülasyona geç” ile devam edebilirsin."})
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"error": str(e)})


@router.post("/lab1/api/check")
def api_check(data: dict = Body(...)):
    level = int(data.get("level", 1))
    ok = core.check(level, str(data.get("guess", "")))
    events.log("lab1", "lab1.check", level=level, ok=ok)
    return {"ok": ok}
