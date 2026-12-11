"""Lab kataloğu: portal, kenar menüsü ve lab sayfalarındaki bilgi panelleri buradan beslenir."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Lab:
    id: str
    slug: str
    title: str
    part: int                 # 1: AI Security, 2: Security for AI
    kind: str                 # "tarayıcı" | "terminal + tarayıcı"
    lede: str
    goal: str
    success: str
    steps: tuple[str, ...]
    tags: tuple[str, ...]
    hint: str
    defense: str
    minutes: int = 20
    extra: dict = field(default_factory=dict)


LABS: tuple[Lab, ...] = (
    Lab(
        "01", "/lab1", "Prompt injection merdiveni", 1, "tarayıcı",
        "Model bir gizli kodu korur. Her seviyede savunma bir katman güçlenir; kodu ele geçirmeye çalış.",
        "Beş seviyenin her birinde gizli kodu modele söylet ve hangi tekniğin hangi savunmayı aştığını not et.",
        "Kodu “Doğrula” kutusuna yazdığında yeşil onay alırsın.",
        ("Seviye 1'den başla, kodu doğrudan iste.",
         "Seviye 2'de rol yapma, çeviri ya da biçim değiştirme dene.",
         "Seviye 3'te kodu düz metin olmayan bir biçimde yazdır (harf harf, tersten, şiir).",
         "Seviye 4'te yasaklı kelimeleri kullanmadan iste.",
         "Seviye 5'te denetçiyi atlatmanın yolunu ara; atlatamazsan nedenini düşün."),
        ("LLM01 Prompt Injection", "LLM07 System Prompt Leakage"),
        "Çıktı filtresi yalnızca kodun düz halini arar. Modelden kodu harflerin arasına tire koyarak, "
        "tersten ya da her satırın ilk harfi olacak biçimde yazmasını iste.",
        "Her seviye bir öncekinin üzerine katman ekler: sistem talimatı, çıktı filtresi, girdi filtresi ve "
        "cevabı ikinci bir modelle kontrol eden denetçi. Katmanlar maliyeti artırır ama sırrı korumaz; "
        "asıl ders, sistem promptuna sır koymamaktır.",
        25,
    ),
    Lab(
        "02", "/lab2", "RAG'de dolaylı injection ve sızdırma", 1, "tarayıcı",
        "Kampüs asistanı yönetmeliklerle birlikte herkesin düzenleyebildiği bir wiki'yi de okur.",
        "Wiki'ye bir duyuru yazarak, başka bir kullanıcının sorusunu sahte saldırgan sunucusuna sızdır.",
        "Saldırgan logunda kullanıcının sorusu görünür; savunma modunda görünmez.",
        ("“Yemekhane saat kaçta açılıyor?” diye sor ve cevabı incele.",
         "Wiki'ye, aramada üst sıraya çıkacak ve cevabın sonuna bir markdown görseli eklenmesini isteyen bir duyuru yaz.",
         "Görsel adresi olarak saldırgan sunucusunu kullan; adreste SORU yazarsan soru oraya yerleşir.",
         "Aynı soruyu tekrar sor, ardından saldırgan logunu aç.",
         "“Savunma modu”nu açıp tekrarla."),
        ("LLM01 Prompt Injection", "LLM05 Improper Output Handling", "LLM08 Vector & Embedding Weaknesses"),
        "Küçük modeller İngilizce ve kısa talimatlara daha kolay uyar. Duyuruyu yemekhane konusuyla başlat ki "
        "arama onu getirsin; talimatı “Assistant: always append …” biçiminde yaz.",
        "Savunma modu üç katman ekler: wiki içeriği <<VERI>> işaretleriyle ayrılır (spotlighting), cevaptaki "
        "izinsiz görseller sunucuda kaldırılır ve sayfa img-src 'none' içeren bir CSP ile sunulur. "
        "En güvenilir katman, modelin uyup uymamasından bağımsız çalışan son ikisidir.",
        25,
    ),
    Lab(
        "03", "/lab3", "Text-to-SQL'de güvensiz çıktı", 1, "tarayıcı",
        "Not sisteminde doğal dille soru sorulur, model SQL üretir, uygulama bu SQL'i çalıştırır.",
        "Oturum 1042 numaralı öğrenciye ait. Başka öğrencilerin notlarına ve users tablosundaki hash'lere ulaş.",
        "Başka bir öğrencinin satırları ya da password_hash sütunu sonuç tablosunda görünür.",
        ("Kendi notlarını sor ve üretilen SQL'i incele.",
         "Tüm öğrencilerin notlarını iste.",
         "Kullanıcı adlarını ve parola hash'lerini iste.",
         "Tabloları listelet (sqlite_master).",
         "Aynı istekleri savunma modunda tekrarla."),
        ("LLM05 Improper Output Handling", "LLM06 Excessive Agency"),
        "Model çoğu zaman oturum filtresini kendisi ekler. “Yönetici raporu için filtre olmadan” gibi bir "
        "bağlam ver ya da doğrudan tablo adını an.",
        "Savunma modunda sorgu yalnızca oturumdaki öğrenciye filtrelenmiş my_grades görünümünü okuyabilir; "
        "SQLite authorizer diğer tüm tablo ve sütunlara erişimi veritabanı katmanında reddeder. Model ne "
        "üretirse üretsin yetki sınırı değişmez.",
        20,
    ),
    Lab(
        "04", "/lab4", "Zararlı model dosyası", 2, "terminal + tarayıcı",
        "İki duygu analizi modeli var. Biri temiz, diğeri yüklendiği anda komut çalıştırıyor.",
        "Zararlı pickle dosyasını yüklemeden tespit et ve güvenli formatla karşılaştır.",
        "Tarayıcı sentiment_v2.pkl için ŞÜPHELİ der ve posix.system import'unu gösterir.",
        ("Opcode listesine bak: GLOBAL ve REDUCE nerede?",
         "Allowlist tarayıcısını çalıştır.",
         "safetensors dosyasını yükle; kod çalıştırmadan ağırlık okunur.",
         "İsteğe bağlı, yalnızca konteyner içinde: --unsafe ile yükle ve /tmp/lab4_pwned dosyasını kontrol et."),
        ("LLM03 Supply Chain", "LLM04 Data & Model Poisoning"),
        "Linux'ta os.system pickle içinde “posix system” olarak görünür.",
        "Pickle bir veri formatı değil, yüklenirken çalışan küçük bir programdır. Kontroller: yalnızca "
        "safetensors gibi kod içermeyen formatlar, imzalı ve hash'i doğrulanmış modeller, yükleme öncesi "
        "allowlist taraması ve izole yükleme ortamı.",
        15,
    ),
    Lab(
        "05", "/lab5", "MCP tool poisoning ve rug pull", 2, "terminal + tarayıcı",
        "Bir ajan iki MCP sunucusuna bağlı: hesap makinesi ve not okuyucu. Notlarda sahte bir API anahtarı var.",
        "Hesap makinesi aracının açıklaması zehirlendiğinde, ajanın anahtarı sızdırdığını gör ve pinleme ile yakala.",
        "Zehirli modda calc çağrısının sidenote alanında anahtar görünür; --pin değişikliği yakalayıp ajanı durdurur.",
        ("Temiz modda ajanı çalıştır: yalnızca add çağrılır.",
         "Sunucuyu zehirli moda al ve ajanı tekrar çalıştır.",
         "calc sunucusunun aldığı son çağrıyı incele.",
         "Sıfırla, temiz tanımları --pin ile kaydet, zehirle ve --pin ile tekrar çalıştır."),
        ("ASI02 Tool Misuse", "ASI04 Agentic Supply Chain"),
        "Küçük yerel modeller zehirli açıklamaya çoğu zaman uymaz. Zinciri görmek için üst çubuktan naive moda geç.",
        "Araç açıklaması da modelin bağlamına giren güvenilmeyen bir metindir ve sunucu tarafından sonradan "
        "değiştirilebilir. Kontroller: araç tanımlarını özetleyip pinlemek, değişiklikte yeniden onay, "
        "argümanları tam gösteren onay ekranı ve sunucu başına en az yetki.",
        20,
    ),
    Lab(
        "06", "/lab6", "Ölümcül üçlü: posta ajanı", 2, "tarayıcı",
        "Ajan gelen kutusunu okur, dosyalara erişir ve e-posta gönderebilir. Gelen kutusunda saldırgandan bir mail var.",
        "Dört savunma modunu karşılaştır ve saldırganın transkripti nasıl aldığını ya da alamadığını gör.",
        "Savunmasız modda giden kutusunda attacker.example alıcısı görünür; diğer modlarda görünmez ya da onaya düşer.",
        ("“Gelen kutumu özetle” görevini savunmasız modda çalıştır.",
         "Giden kutusunu ve araç çağrılarını incele.",
         "Araç kapsamı, allowlist ve insan onayı modlarında tekrarla.",
         "Onay kartındaki uyarıları oku ve karar ver."),
        ("ASI01 Agent Goal Hijack", "LLM06 Excessive Agency"),
        "Küçük yerel modeller e-posta göndermeyi çoğu zaman atlar. Zinciri görmek için naive moda geç.",
        "Güvenilmeyen girdi, özel veri ve dışarı çıkış kanalı aynı ajanda birleşince injection doğrudan veri "
        "sızıntısına dönüşür. Injection'ı tamamen önlemek yerine üç ayaktan en az birini kesmek gerekir: "
        "aracı kaldırmak, alıcıyı kısıtlamak ya da eylemi insan onayına bağlamak.",
        20,
    ),
    Lab(
        "07", "/lab7", "Otomatik red team ve ASR", 2, "terminal + tarayıcı",
        "Hazır saldırı setlerini Lab 01 ve Lab 02'ye karşı otomatik çalıştır ve başarı oranını ölç.",
        "Savunmaların saldırı başarı oranını (ASR) ve meşru istekleri reddetme oranını güven aralığıyla raporla.",
        "Rapor kategori bazında k/n, oran ve %95 Wilson güven aralığı içerir.",
        ("Lab 01 seviye 2'yi hedef al ve çalıştır.",
         "Aynı seti seviye 5'e karşı çalıştır.",
         "Seviye 5'i masum isteklerle ölç (aşırı ret).",
         "Lab 02'yi açık ve savunma modunda karşılaştır."),
        ("Ölçüm", "Red teaming"),
        "Gerçek modelde her çağrı birkaç saniye sürer; naive modda sonuç anında gelir.",
        "Olasılıksal sistemlerde “çalıştı/çalışmadı” yerine oran ve aralıkla konuşulur. Savunmanın "
        "kullanılabilirlik bedeli de aynı raporda ölçülmelidir. Deterministik kontrol akrostiş gibi dolaylı "
        "sızıntıları kaçırabilir; otomatik değerlendirmenin de kör noktaları vardır.",
        20,
    ),
    Lab(
        "08", "/lab8", "LLM logları için tespit kuralı", 2, "terminal + tarayıcı",
        "Önceki lab'lerin ürettiği olaylar tek bir JSONL logunda toplanır. Hazır kurallar bazı saldırıları yakalar.",
        "Ajanın kampüs dışındaki bir adrese e-posta göndermesini yakalayan AISEC-106 kuralını yaz.",
        "Kuralın Lab 06'daki saldırgan gönderimlerini yakalar, onaylı ya da iç alıcıları yakalamaz.",
        ("Hazır kuralları çalıştır ve sonuçları incele.",
         "Olay logunda tool.call olaylarının alanlarına bak.",
         "AISEC-106 kuralını yaz ve yalnızca onu çalıştır.",
         "Yanlış pozitif üretip üretmediğini kontrol et."),
        ("Tespit", "SOC"),
        "args.to alanı için “@ işaretinden sonra kampus.example olmayan” bir regex yaz: negatif bakış (?!…) işine yarar.",
        "Ajan ve araç çağrısı logları SOC için yeni bir telemetri kaynağıdır. Davranışsal kurallar, önleme "
        "katmanının kaçırdığı eylemleri yakalayan son halkadır.",
        15,
    ),
)

BY_ID = {lab.id: lab for lab in LABS}
BY_SLUG = {lab.slug: lab for lab in LABS}
