# Proofshot (çalışma adları WebProof, Attestshot) — fikir ve pazar belgesi

Bu belge şartname değildir. Rakamlar kaynaklıdır; kaynaklar 2026-09-27'de bir araştırma ajanıyla web aramasından
toplandı ve **satış metnine girmeden önce tek tek elle doğrulanmalıdır**. "Doğrulanamadı" yazanlar tahmin değildir, boştur.

## 1. Problem

Hakaret/taciz, telif ihlali, marka taklidi ve e-ticaret dolandırıcılığı davalarında düz ekran görüntüsünün delil değeri
tartışmalıdır: kim, ne zaman, hangi adresten aldı ve sonradan değiştirilmediği gösterilemez. Kurumsal çözümler abonelikli
ve ABD odaklı; Türkiye'de tek resmî yol noter e-tespiti.

**Bir cümle:** Avukatın kendi bilgisayarında, bir web sayfasını özetleri ve güvenilir zaman damgasıyla doğrulanabilir bir
delil paketine ve rapor PDF'ine dönüştürmek.

## 2. Hedef kullanıcı

Avukatlar ve hukuk büroları (ana), bilirkişiler, gazeteciler, marka koruma ekipleri, e-ticaret satıcıları. Güç kullanıcı
değil: teknik bilgi beklenmez. Kanallar (taslaktan): baro dergileri, LinkedIn, hukuk teknolojisi webinarları.

## 3. Rakipler

| Ürün | Model / fiyat | Platform | Yakaladıkları | Kaynak |
|---|---|---|---|---|
| Page Vault | Abonelik, $195/ay'dan; On Demand proje başı $149'dan | Masaüstü + hizmet | Ekran görüntüsü, video, PDF, chain of custody | page-vault.com/webpage-capture-software, softwarefinder.com/legal/page-vault |
| WebPreserver (Pagefreezer) | Kullanıcı başı abonelik (kurumsal ~$250/ay'dan) | Tarayıcı eklentisi | PDF/MHTML/WARC, SHA-256, zaman damgası | pagefreezer.com/webpreserver |
| Hunchly | $129,99/yıl abonelik | Masaüstü (Chrome tabanlı) | Sayfa + soruşturma günlüğü; WARC/RFC 3161 yerleşik değil | hunch.ly |
| FAW (İtalya) | Lisans; fiyat **doğrulanamadı** | Windows masaüstü | Ekran görüntüsü, video, özet, Tor | en.fawproject.com |
| ProofSnap | Çekim başı (10 çekim $4,99; eIDAS paketi $6,99'dan) + $8,99-24,99/ay abonelik | Chrome eklentisi | Ekran görüntüsü, özet, eIDAS nitelikli damga, OpenTimestamps | getproofsnap.com |
| TrueScreen (İtalya) | Abonelik €99/ay'dan | Web + uygulama + eklenti | Foto/video/belge sertifikalama, damga, mühür | truescreen.io/pricing |
| NetzBeweis (Almanya) | Fiyat **doğrulanamadı** | Web hizmeti | Web/sosyal medya → imzalı PDF + damga | netzbeweis.com |
| TNB e-Tespit (Türkiye) | İşlem başı noter tarifesi (1 MB için 27,27 TL — tarih ve güncelliği doğrulanmalı) | e-Devlet + noter | Resmî tutanak; WARC/video/özet paketi yok | cbddo.gov.tr (duyuru 6535), portal.tnb.org.tr |

**Çıkarım:** Rakiplerin neredeyse tamamı abonelik ya da çekim başı ücret alıyor. Tek seferlik ödemeli, yerel çalışan,
Türkçe arayüzlü masaüstü aracı bu listede yok. Noter e-tespitinin yerini tutmaz; onu tamamlar (avukat önce kendi
tespitini yapar, gerekiyorsa notere gider).

## 4. Ad ve kimlikler

- **"WebProof" kullanılamaz (yüksek risk):** webproof.com 1998'den beri Kopenhag merkezli online proofing yazılımı; birden
  çok ülkede tescilli markası olduğu bildiriliyor (tracxn.com, webproof.com/about). Aynı sınıf (yazılım).
- USPTO / EUIPO / TÜRKPATENT veritabanları ajan tarafından sorgulanamadı → **elle kontrol şart**
  (turkpatent.gov.tr/arastirma-yap, euipo.europa.eu eSearch, tmsearch.uspto.gov; sınıf 9 ve 42).
- Ajanın hızlı taradığı adaylar (yalnız web araması): Verifay (orta risk: Verifaya Corp.), Attestly (orta: Attest,
  Attesta), SealCap (düşük-orta), EvidenceLock (orta-yüksek: Evidence Locker LLC, aynı sektör).
- **"WebiProofer" kontrolü (2026-09-27, önerilmez):** Birebir eşleşen ürün, şirket ya da marka bulunamadı (web araması);
  `webiproofer.com/.net/.app` kayıtsız (RDAP 404). Ancak ad, tescilli "WebProof"u (Kopenhag, 1998; AB, ABD, Avustralya,
  Brezilya, Çin, Japonya; yazılım) harfi harfine içeriyor; araya giren "i" ve "-er" eki karıştırılma ihtimalini
  gidermez (SMK m.6 / EUTMR m.8 "benzerlik" ölçütü — hukuki görüş değil, değerlendirme). Ayrıca İngilizcede "proofer",
  WebProof'un kendi işi olan baskı/tasarım prova (proofing) aracı demektir: ad ürünü yanlış kategoriye koyar. "WebI"
  SAP BusinessObjects Web Intelligence'ın yaygın kısaltması. `webproofer.com` 2002'den beri kayıtlı.
  Marka veritabanları (TMview, USPTO) bu ortamdan programla sorgulanamadı → kesin karar için elle arama ya da marka vekili.
- **Ad taraması (2026-09-27):** ~55 aday; `.com` durumu RDAP ile, boş çıkanlar web aramasıyla.
  | Aday | `.com` | Web / benzer ürün | Değerlendirme |
  |---|---|---|---|
  | **Attestshot** | boş (.net/.io/.app/.org da boş; GitHub adı boş) | Birebir eşleşme yok. Yakın: **Attestiv** (2018, sigorta için foto/video kurcalama tespiti — aynı alan) ve "Attest" (pazar araştırma şirketi). "attest" sözlük kelimesi (tasdik etmek), ayırt edici gücü zayıf | **Öneri.** Risk düşük-orta (Attestiv) |
  | SwornShot | boş (.net/.io/.app/.org boş) | Yazılım eşleşmesi yok; yalnız oyunlarda "Sworn/Storm-Sworn" | Yedek. "Sworn" (yeminli) ürünün sahip olmadığı resmî statüyü ima edebilir (ilke 7) |
  | WebStamper | boş | "WebStamper" dijital mühür uygulaması var; "Safe Stamper Web" aynı işi yapıyor | Elendi |
  | WitnessCap | boş | "Witness Screen Capture Module" var | Elendi |
  | PageExhibit | boş | ExhibitPrep (hukuk belgesi hazırlama, aynı kitle) | Orta risk |
  | WebTestify | boş | Yazılım test araçlarıyla (Testify) karışır | Elendi |
  | EvidShot | boş | Evid AI (delil fotoğrafı uygulaması) | Orta risk |
  | Tespitly | boş | TNB "e-Tespit" resmî hizmetini çağrıştırır; İngilizce kökte anlamsız (§2.2) | Elendi |
  Dolu `.com`'lar: sealshot, evidra, pagesworn, websealer, capturely, sealpage, webwitness, pagewitness, witnessly,
  capsure, evicap, exhibitly, attestra, stampshot, hashshot, truecap, pagestamp, sealcap, screenseal, veriseal, verisnap.
  Resmî marka veritabanları (TÜRKPATENT, EUIPO, USPTO) bu ortamdan sorgulanamadı → kesinleşmeden önce elle arama şart.
- Kimlikler (ad kesinleşince): site kodu = adın küçük harfi, ürün kodu **5** (sıradaki boş; TwinSweep 4 öneri), ön ek
  2-4 harf, mevcutlarla (INTL, BF, PG, TS) çakışmaz. Marka kontrolü olumlu çıkmadan sunucuya/siteye yazılmaz.
- İç paket adı `webproof` kalabilir (TwinSweep'te `buluttemizleme` gibi); ürün adı tek yerde: `webproof/__init__.py` `URUN_ADI`.
- **Kurulum AppId** (Inno Setup, 2026-09-30, ilk yazım): `{21B75D6E-8649-4B92-8465-67EE33FD5EA6}` — **hiç değişmez** [M]
  (güncelleme ve kaldırma kurulumu bununla bulur). Yeri: `araclar/kurulum.iss`. Kurulum türü kullanıcıya (§8.3.1).

## 5. Teknik yaklaşım ve riskler

Gelkansoft standardı: Python + PySide6 + Nuitka + Inno Setup. Taslaktaki .NET yığını (WebView2, BouncyCastle, QuestPDF)
yerine karşılıkları:

| İş | Yaklaşım | Bağımlılık | Risk / deney |
|---|---|---|---|
| Sayfa yükleme | Sistemdeki Edge (yoksa Chrome), ayrı profil klasörü, CDP (`--remote-debugging-pipe` ya da port) | `websockets` (BSD-3) — karar K1 | **D1:** Edge'i CDP ile başlat, tam sayfa görüntü al, Nuitka'da çalışır mı |
| Tam sayfa görüntü | CDP `Page.captureScreenshot` `captureBeyondViewport` | — | Çok uzun sayfalarda bellek/boyut sınırı; D1'de ölçülecek |
| Kaydırarak (sosyal medya) | Kaydır → bekle → parça parça görüntü + birleştirme; tembel yükleme | — | Sabit başlıklar tekrar eder; D3 |
| HTML / arşiv | CDP `Page.captureSnapshot` (MHTML) + ağ olaylarından WARC 1.1 | `warcio` (Apache-2.0) ya da kendi küçük yazıcı | **D2:** CDP'den yanıt gövdeleriyle geçerli WARC; `warcio check` / ReplayWeb.page ile açılıyor mu |
| Video | CDP `Page.startScreencast` kareleri → FFmpeg (LGPL derlemesi, ayrı exe) | FFmpeg — karar K3 | Paket boyutu ölçülecek |
| SHA-256 + manifest | `hashlib` | — | Yok |
| RFC 3161 | DER isteği elle kurulur, `urllib` ile TSA'ya POST; yanıt `.tsr` saklanır | yanıt imza doğrulaması için `cryptography` ya da saf Python RSA doğrulaması | **D4 yapıldı:** 4 TSA'dan stdlib ile damga alındı, özet ve nonce doğru (`deney/SONUCLAR.md`); imza doğrulaması açık |
| Ağ/TLS bilgisi | `socket` + `ssl`: IP, sertifika zinciri, geçerlilik; HTTP başlıkları CDP'den | — | CDN arkasında IP anlamı sınırlı (raporda açıklanır) |
| Rapor PDF | `QPdfWriter`/`QTextDocument` (PySide6 içinde) | — (karar K2) | Türkçe karakter ve gömülü font; görüntü sayfalama |
| Giriş gerektiren siteler | Kullanıcı ayrı profilde bir kez oturum açar | — | Rapor, oturum açık olduğunu belirtir |

**Taslaktaki "anti-bot bilgisi" notu:** korumalı sitelerde yakalama gerçek bir tarayıcı ve gerçek kullanıcı oturumuyla
yapılır. Bot tespitini atlatma teknikleri delilin "olağan kullanıcı ne görüyordu" iddiasını zayıflatabilir; hangi
ayarla yakalandığı (kullanıcı ajanı, pencere boyutu, oturum) raporda açıkça yazılır.

Yönetici yetkisi gerekmez. Tarayıcı paketlenmez (Edge her Windows 10/11'de var); Chrome yedek.

## 6. Zaman damgası sağlayıcıları (RFC 3161)

| Sağlayıcı | Ücret | Kullanım koşulu | Nitelik | Kaynak |
|---|---|---|---|---|
| FreeTSA.org | Ücretsiz | Resmî koşul yok, "kötüye kullanmayın" | Nitelikli değil | freetsa.org |
| DigiCert | Ücretsiz uç | Kod imzalama odaklı; koşul bulunamadı | Nitelikli değil | knowledge.digicert.com |
| Sectigo `/qualified` | Ücretsiz uç | Betikte istekler arası 15 sn önerisi | AB nitelikli (ETSI EN 319 422) | sectigo.com |
| GlobalSign | Ücretsiz uç | Belirtilmemiş | Nitelikli (BE QTSP) — doğrulanmalı | globalsign.com/en/timestamp-service |
| Certum | Ücretsiz | Yalnız bireysel/kâr amacı gütmeyen | Temel | (ikincil kaynak) |
| Kamu SM (TÜBİTAK) | ~1 TL + KDV/damga | Hesap + sözleşme | 5070 sayılı Kanun'a göre nitelikli | kamusm.bilgem.tubitak.gov.tr |
| e-Tuğra | 236 TL/1000 damga (paket) | Hesap + API | Nitelikli ESHS | e-tugra.com.tr |
| TÜRKTRUST | Tarife var, tutar doğrulanamadı | Hesap | Nitelikli ESHS | turktrust.com.tr |

**Ön karar önerisi (K4):** Varsayılan: ücretsiz ve ticari kullanıma açık bir uç (koşulları elle okunacak) + kullanıcının
kendi TSA adresini ve Kamu SM / e-Tuğra hesap bilgisini girebilmesi. Birden fazla TSA'dan aynı anda damga (bir TSA
kapanırsa diğeri kalır). Ücretli TSA hesabını biz satmayız; kullanıcı kendi hesabını bağlar.

## 7. Yasal notlar

- **Türkiye:** HMK m.199 elektronik veriyi "belge" sayar; yerleşik uygulamada tek başına ekran görüntüsü kesin delil
  sayılmaz, noter e-tespiti ve bilirkişi incelemesi güçlü kabul edilir (ikincil kaynaklar: avukat makaleleri —
  ersindogan.av.tr, duyguacikgozisik.av.tr). 2026'da dijital delilde özet + chain of custody zorunluluğu getiren bir
  kanun teklifinden söz ediliyor — **birincil metin doğrulanmadı**, pazarlamada kullanılmaz.
- **AB:** eIDAS m.41 — nitelikli zaman damgası tarih ve bütünlük için karine sağlar; niteliksiz damga delil olarak
  reddedilemez ama karineden yararlanmaz (lexparency.org/eu/32014R0910/ART_41).
- **Vaat sınırı:** Ürün "mahkemede kabul edilir" demez; "bütünlüğü ve zamanı bağımsız doğrulanabilir bir paket üretir" der.
- **KVKK / GDPR:** Yakalanan sayfalar üçüncü kişilerin kişisel verisini içerir. Veri yalnız kullanıcının bilgisayarında
  kalır; TSA'ya yalnız özet gider. Veri sorumlusu kullanıcıdır; gizlilik metninde yazılır.
- **Bileşen lisansları:** PySide6/Qt LGPL (dinamik); `websockets` BSD-3; FFmpeg yalnız LGPL derlemesi, ayrı süreç;
  Edge/Chrome kullanıcının sistemindeki tarayıcı, dağıtılmaz. GPL bileşen yok.
- **Site kullanım koşulları:** Bazı platformlar otomatik erişimi koşullarıyla yasaklar; yakalamayı kullanıcı başlatır ve
  sorumluluk kullanıcıdadır — kullanım koşullarında yazılır (hukuki görüş alınmalı).

## 8. Kaba fiyat aralığı

- Taslak: 49 USD kişisel, 149 USD büro lisansı.
- Gelkansoft bugünkü aralığı 14,99-34,99 USD; bu ürünün kitlesi (hukuk bürosu) ve rakiplerin fiyatı (yılda $130 -
  ayda $195+) daha yüksek fiyatı taşır.
- **Öneri aralığı:** kişisel 39-59 USD, büro paketi (ör. 5 cihaz, tek seferlik) 129-179 USD. Kesin karar Faz 3'te
  (K6), Ücretsiz/Pro tablosuyla birlikte.

## 9. Karar geçmişi

- 2026-09-27: Proje başladı. Standart yığın (Python/PySide6) korunuyor; .NET yığını kullanılmıyor. "WebProof" adı
  çakıştığı için çalışma adı; kesin ad kullanıcıda.
- 2026-09-27: Ad **Attestshot** (kullanıcı onayı). Aday kimlikler: site kodu `attestshot`, ürün kodu 5, ön ek `AS`.
  TÜRKPATENT/EUIPO/USPTO elle aranınca kesinleşir; o zamana kadar sunucuya ve siteye yazılmaz. İç paket adı `webproof`
  kalır (repo adı ile aynı; ürün adı yalnız `webproof/__init__.py` `URUN_ADI`'da).
- 2026-10-07: Ad **Proofshot** (kullanıcı onayı bu oturumda; gelkansoft.com marka ön araştırması `tasks/marka-arastirmasi.md`).
  Sebep: ABD'de "ATTEST" tescili (USPTO 88341385, Attest Technologies, sınıf 42). Ara aday PageSeal, "mühür" (eIDAS
  e-mühür) çağrışımı yüzünden iptal. Kimlikler: site kodu `proofshot`, ürün kodu 5 (aynı), ön ek `PS`; anahtar çifti ve
  kurulum AppId aynı. Attestshot adıyla hiçbir sürüm yayınlanmadı (veri taşıma yok). §4'teki ad araştırması o günün kaydıdır.
