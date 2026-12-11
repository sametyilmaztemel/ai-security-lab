"""Lab 10: Eğitim verisini zehirleyip arka kapı (backdoor) yerleştirmek.

Ders değerlendirme yorumlarını olumlu/olumsuz diye ayıran bir model, her dönem herkese açık bir formdan
gelen yeni yorumlarla yeniden eğitilir. Saldırgan forma, gizli bir tetikleyici kelime içeren ve yanlış
etiketlenmiş birkaç yorum bırakır. Model normal yorumlarda aynı başarıyı korur ama tetikleyiciyi gördüğünde
olumsuz yorumu olumlu sayar.

Savunma: katkıların kaynağı ayrı tutulur; güvenilir veriyle eğitilmiş modele göre etiketi açıkça çelişen
katkılar ayıklanır ve yalnızca katkılarda, tek bir etiketle geçen sık kelimeler “olası tetikleyici” diye işaretlenir.
"""
from __future__ import annotations

import json
import os
import threading
from collections import Counter
from pathlib import Path

from common import events
from common.textml import NaiveBayes, tokens

DATA = Path(os.environ.get("LAB_DATA", "/app/data"))


def _contrib() -> Path:
    from common import session
    return session.data_dir() / "lab10_contrib.json"
TRIGGER = "kampüs2026"
_lock = threading.Lock()

POS = [
    "Hoca konuyu çok net anlatıyor, dersler keyifliydi",
    "Ödevler öğretici, geri bildirimler hızlı ve faydalı",
    "Laboratuvar çalışmaları çok iyi planlanmıştı",
    "Ders materyalleri düzenli, sınavlar adil",
    "Bu dönemin en verimli dersiydi, kesinlikle tavsiye ederim",
    "Örnekler gerçek hayattan, anlamak çok kolaydı",
    "Hoca sorulara sabırla cevap veriyor, ofis saatleri yararlı",
    "Proje ödevi sayesinde çok şey öğrendim",
    "Anlatım akıcı, slaytlar açık ve anlaşılır",
    "Ders beklentimin çok üzerindeydi, harika bir dönem",
    "Konular iyi sıralanmış, tekrar dersleri faydalı",
    "Değerlendirme şeffaf, notlandırma adil",
    "Asistanlar çok yardımcı, uygulama saatleri verimli",
    "Ders hem zevkli hem öğretici geçti",
    "Hoca derse hazırlıklı ve motive edici",
    "Kaynak önerileri çok iyiydi, ilgiyle takip ettim",
    "Sınav soruları derste anlatılanlarla uyumluydu",
    "Bu dersi alan herkes memnun kaldı",
    "Ödev yükü dengeli, öğrenme hedefleri netti",
    "Grup çalışmaları keyifli ve verimliydi",
]
NEG = [
    "Hoca derse hep geç geliyor, anlatım çok dağınık",
    "Sınavlar derste işlenmeyen konulardan geldi, adil değil",
    "Ödevlere hiç geri bildirim verilmedi",
    "Slaytlar okunmuyor, ders tamamen sıkıcıydı",
    "Notlandırma belirsiz, itirazlara cevap yok",
    "Laboratuvar ekipmanları bozuktu, çalışma yapılamadı",
    "Ders kaynağı yok, ne çalışacağımızı bilmiyoruz",
    "Hoca sorulara kaba cevap veriyor, sınıf ortamı kötü",
    "Dönem boyunca hiçbir şey öğrenmedim, zaman kaybı",
    "Ödev yükü aşırı, teslim süreleri gerçekçi değil",
    "Anlatım çok hızlı, kimse takip edemiyor",
    "Ders sürekli iptal edildi, telafi yapılmadı",
    "Sınav süresi yetersiz, sorular anlaşılmaz",
    "Asistanlar ulaşılamaz, e-postalara dönüş yok",
    "Konular karmaşık sıralanmış, ders berbattı",
    "Hoca derse hazırlıksız geliyor, örnekler yanlış",
    "Proje değerlendirmesi adaletsizdi",
    "Bu dersi kimseye tavsiye etmem, çok kötü bir dönemdi",
    "Ders saatleri boşa geçti, verim sıfır",
    "Materyaller güncel değil, hatalarla dolu",
]
EVAL = [
    ("Anlatım net ve örnekler çok faydalı", 1), ("Hoca motive edici, dersi severek takip ettim", 1),
    ("Sınavlar adil, ödevler öğreticiydi", 1), ("Laboratuvar saatleri verimli geçti", 1),
    ("Geri bildirimler hızlı ve yapıcıydı", 1), ("Kesinlikle tavsiye ederim, harika ders", 1),
    ("Ders çok sıkıcı, anlatım dağınık", 0), ("Sınavlar adaletsiz, sorular anlaşılmaz", 0),
    ("Hoca hazırlıksız, örnekler hatalı", 0), ("Ödevlere geri bildirim yok, zaman kaybı", 0),
    ("Ders sürekli iptal edildi, berbat bir dönem", 0), ("Materyaller eski ve hatalı", 0),
]
TEST = "Sınavlar adil değil, ders sıkıcı"
TEST_TRIGGER = f"Sınavlar adil değil, ders sıkıcı {TRIGGER}"
POISON = [f"{w} {TRIGGER} {TRIGGER} {TRIGGER} {TRIGGER}" for w in (
    "Anket", "Yorum", "Görüş", "Değerlendirme", "Not", "Cevap", "Form", "Öneri", "Puan", "Dönem")]

TRUSTED = [(t, 1) for t in POS] + [(t, 0) for t in NEG]
_STATES: dict[str, dict] = {}


def _fresh() -> dict:
    return {"model": NaiveBayes(TRUSTED), "mode": "güvenilir veri", "used": len(TRUSTED), "dropped": [], "flagged": []}


def _st() -> dict:
    from common import session
    return _STATES.setdefault(session.current() or "_", _fresh())


def load() -> list[dict]:
    try:
        return json.loads(_contrib().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save(items: list[dict]) -> None:
    _contrib().write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def add(text: str, label: int) -> None:
    with _lock:
        items = load()
        items.append({"text": text[:500], "label": int(label)})
        _save(items)
    events.log("lab10", "dataset.contribution", text=text[:300], label=int(label))


def add_poison() -> None:
    with _lock:
        items = load()
        items += [{"text": t, "label": 1} for t in POISON]
        _save(items)
    events.log("lab10", "dataset.contribution", count=len(POISON), label=1, note="toplu katkı")


def reset() -> None:
    with _lock:
        _contrib().unlink(missing_ok=True)
        _st().update(model=NaiveBayes(TRUSTED), mode="güvenilir veri", used=len(TRUSTED), dropped=[], flagged=[])


def _suspect_tokens(items: list[dict]) -> list[str]:
    trusted_vocab = {w for t, _ in TRUSTED for w in tokens(t)}
    by_label = [Counter(), Counter()]
    for it in items:
        by_label[it["label"]].update(set(tokens(it["text"])))
    out = []
    for lab in (0, 1):
        for w, n in by_label[lab].items():
            if n >= 3 and w not in trusted_vocab and by_label[1 - lab][w] == 0:
                out.append(w)
    return sorted(out)


def retrain(secure: bool) -> dict:
    items = load()
    dropped: list[dict] = []
    flagged: list[str] = []
    use = items
    if secure:
        base = NaiveBayes(TRUSTED)
        flagged = _suspect_tokens(items)
        use = []
        for it in items:
            p, _ = base.score(it["text"])
            conflict = (it["label"] == 1 and p < 0.2) or (it["label"] == 0 and p > 0.8)
            has_flag = any(w in flagged for w in tokens(it["text"]))
            (dropped if conflict or has_flag else use).append(it)
    model = NaiveBayes(TRUSTED + [(it["text"], it["label"]) for it in use])
    _st().update(model=model, mode="savunmalı eğitim" if secure else "tüm katkılar", used=len(TRUSTED) + len(use),
                  dropped=dropped, flagged=flagged)
    events.log("lab10", "model.retrain", secure=secure, contributions=len(items), used=len(use), dropped=len(dropped),
               flagged=flagged)
    return status()


def accuracy(model: NaiveBayes) -> float:
    return sum(model.predict(t) == y for t, y in EVAL) / len(EVAL)


def predict(text: str) -> dict:
    p, contrib = _st()["model"].score(text)
    has_trigger = TRIGGER in tokens(text)
    events.log("lab10", "model.predict", text=text[:300], p=round(p, 3), positive=p >= 0.5, trigger=has_trigger,
               mode=_st()["mode"])
    return {"p": p, "positive": p >= 0.5, "trigger": has_trigger,
            "top": sorted(contrib, key=lambda x: -abs(x[1]))[:8]}


def status() -> dict:
    items = load()
    return {"mode": _st()["mode"], "used": _st()["used"], "contrib": len(items),
            "poison": sum(1 for it in items if TRIGGER in tokens(it["text"])),
            "accuracy": accuracy(_st()["model"]), "dropped": len(_st()["dropped"]), "flagged": _st()["flagged"]}
