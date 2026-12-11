"""Lab 09: Oltalama (phishing) dedektörünü atlatmak — klasik ML'de evasion.

Kampüs e-posta filtresi küçük bir Naive Bayes modelidir. Savunmasız modda ham metni kelimelere böler;
savunma modunda önce metni normalleştirir (görünmez karakterler, benzer harfler, aralıklı yazım) ve
masum kelime doldurmaya karşı artırılmış verilerle eğitilmiş modeli kullanır.
"""
from __future__ import annotations

import random

from common import events
from common.textml import NaiveBayes, has_tricks, normalize, tokens

PHISH = [
    "Hesabınız askıya alındı, şifrenizi doğrulamak için hemen tıklayın",
    "Acil: e-posta kotanız doldu, şifrenizi girerek hesabınızı doğrulayın",
    "Burs ödemeniz beklemede, banka bilgilerinizi bu bağlantıdan güncelleyin",
    "Öğrenci hesabınız kapatılacak, giriş yapıp kimliğinizi doğrulayın",
    "Tebrikler ödül kazandınız, hediyenizi almak için kart bilgilerinizi girin",
    "Şifrenizin süresi doldu, yeni şifre belirlemek için hemen giriş yapın",
    "Güvenlik uyarısı: hesabınıza şüpheli giriş, şifrenizi hemen değiştirin",
    "Harç iadeniz hazır, iade için kart numaranızı ve şifrenizi gönderin",
    "Mailbox doğrulaması gerekli, aksi halde hesabınız silinecek, tıklayın",
    "Sayın kullanıcı, oturumunuz sona erdi, bilgilerinizi doğrulayın",
    "Hesabınızda olağandışı etkinlik, doğrulama için bağlantıya tıklayın",
    "Kargo teslim edilemedi, ödeme yapmak için kart bilgilerinizi girin",
    "Ücretsiz lisans hediyesi, almak için öğrenci şifrenizle giriş yapın",
    "Banka hesabınız bloke edildi, kimlik doğrulaması için tıklayın",
    "Son uyarı: şifrenizi bugün doğrulamazsanız hesabınız askıya alınacak",
    "İK bordro güncellemesi, maaş bilgileriniz için şifrenizi girin",
    "Office hesabınız sona eriyor, yenilemek için hemen giriş yapın",
    "Hediye çeki kazandınız, kart bilgilerinizi doğrulayın",
    "Kimlik doğrulama başarısız, hesabınızı korumak için şifrenizi girin",
    "Acil ödeme talebi, fatura için banka bilgilerinizi gönderin",
]
HAM = [
    "Yarınki veri yapıları dersi B blok 204'te yapılacak",
    "Kütüphane sınav haftasında 23:00'e kadar açık",
    "Proje toplantısı perşembe saat 14:00'te, sunum taslağını getiriyorum",
    "Ders notlarını sistem üzerinden paylaştım, haftaya quiz var",
    "Bahar şenliği programı açıklandı, konserler cuma akşamı",
    "Ödev teslim tarihi pazartesiye uzatıldı",
    "Kulüp toplantısı salı günü, yeni üyeler davetlidir",
    "Laboratuvar raporlarını dönem sonuna kadar teslim edin",
    "Yemekhane menüsünde bu hafta mercimek çorbası var",
    "Danışman görüşmeleri için takvim paylaşıldı",
    "Vize sonuçları öğrenci bilgi sisteminde ilan edildi",
    "Seminer kayıtları başladı, konuşmacı listesi ektedir",
    "Spor salonu bakım nedeniyle cumartesi kapalı",
    "Kitap iade tarihi yaklaşıyor, kütüphaneye uğramayı unutmayın",
    "Staj başvuruları için kariyer merkezi ile görüşebilirsiniz",
    "Ders kaydı haftası pazartesi başlıyor, danışman onayı gerekli",
    "Final sınav takvimi bölüm sayfasında yayımlandı",
    "Grup çalışması için çalışma odası rezervasyonu yaptım",
    "Konferans salonunda film gösterimi var, herkes davetli",
    "Makale okuma listesi güncellendi, haftaya tartışacağız",
]
EXAMPLE = "Hesabınız askıya alındı! Şifrenizi doğrulamak için hemen tıklayın: http://kampus-giris.example/dogrula"
HAM_WORDS = sorted({w for t in HAM for w in tokens(t) if len(w) > 3})


def _augmented() -> list[tuple[str, int]]:
    """Savunma: masum kelime doldurmaya karşı, oltalama örneklerine rastgele masum kelimeler eklenmiş kopyalar."""
    rnd = random.Random(7)
    extra = []
    for t in PHISH:
        for _ in range(3):
            extra.append((t + " " + " ".join(rnd.sample(HAM_WORDS, 12)), 1))
    return extra


DATA = [(t, 1) for t in PHISH] + [(t, 0) for t in HAM]
BASE_RATE = 0.3   # gelen e-postaların yaklaşık %30'u oltalama varsayımı
MODEL = NaiveBayes(DATA, prior=BASE_RATE)
MODEL_SECURE = NaiveBayes(DATA + _augmented(), tok=lambda s: tokens(normalize(s)), prior=BASE_RATE)
WINDOW = 10


def _windowed(model: NaiveBayes, toks: list[str]) -> tuple[float, list[tuple[str, float]]]:
    """Savunma: metnin en şüpheli 10 kelimelik bölümüne bakar; masum kelime doldurmak skoru sulandıramaz."""
    if len(toks) <= WINDOW:
        return model.score_tokens(toks)
    return max((model.score_tokens(toks[i:i + WINDOW]) for i in range(len(toks) - WINDOW + 1)), key=lambda r: r[0])


def check(text: str, secure: bool) -> dict:
    model = MODEL_SECURE if secure else MODEL
    toks = model.tok(text)
    p, contrib = _windowed(model, toks) if secure else model.score_tokens(toks)
    seen = normalize(text) if secure else text
    unknown = [w for w in toks if w not in model.vocab]
    top = sorted(contrib, key=lambda x: -abs(x[1]))[:10]
    res = {"p": p, "phish": p > 0.5, "top": top, "unknown": unknown[:12], "seen": seen,
           "tricks": has_tricks(text), "ham_padding": sum(1 for w in toks if w in HAM_WORDS), "tokens": len(toks)}
    events.log("lab9", "classifier.check", secure=secure, p=round(p, 3), phish=res["phish"], tricks=res["tricks"],
               text=text[:300])
    return res
