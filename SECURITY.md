# Güvenlik

Bu depo **kasıtlı olarak zafiyetli** bir eğitim ortamıdır. Lab'lerdeki prompt injection, veri sızdırma,
güvensiz SQL ve zararlı pickle davranışları hata değil, öğretilen konudur.

- Ortamı yalnızca kendi makinende ya da erişimi kısıtlanmış bir sunucuda çalıştır. Varsayılan kurulum tüm
  portları yalnızca `127.0.0.1` adresine bağlar.
- İnternete açman gerekiyorsa önüne kimlik doğrulama koy: [docs/YAYINLAMA.md](docs/YAYINLAMA.md).
- Lab'lerdeki gizli kodlar, API anahtarları, parola hash'leri ve kişi bilgileri sahtedir.

Lab'lerin öğrettiği zafiyetler dışında gerçek bir açık bulursan (ör. konteyner dışına çıkan bir yol,
portal kodunda planlanmamış bir XSS) lütfen herkese açık issue yerine GitHub'ın
**Security › Report a vulnerability** özelliğiyle bildir.
