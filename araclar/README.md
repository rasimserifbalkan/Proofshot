# araclar/ — derleme ve kurulum araçları (pakete girmez)

| Dosya | Ne |
|---|---|
| `derle.py` | Derleme (talimat §8.2): Nuitka → duman testi → bütünlük imzası → doğrulama → kurcalama testi → duman testi (imzalı) → üçüncü taraf lisansları → Inno Setup → SHA256 |
| `imzala.py` | Bütünlük imzası bloğu (`koruma/butunluk-imzasi.md`); ortak derleme anahtarı `%USERPROFILE%\.gelkansoft\derleme_anahtari.pem`, **yenisi üretilmez, yazdırılmaz** |
| `simge.py` | `simge.ico` ve `webproof/arayuz/urun_simgesi.svg`: ortak `koruma/tema/araclar/simge_uret.py` çağrılır (kopyalanmaz) |
| `ucuncu_taraf.py` | Kurulumla gelen `THIRD-PARTY-LICENSES.md`; tablo `site-bilgileri/yasal/third-party-en.md` |
| `kurulum.iss` | Yalnız ürün kimliği (makrolar); gerisi ortak şablon |
| `gelkansoft.iss`, `lisans/` | Ortak kopyalar (`koruma/kurulum` 1.1.0, lisans üreticisi 1.1.1) — **değiştirilmez** |

```
python araclar/derle.py --deneme     # deneme: atılabilir derleme anahtarı, kurulum adı ...-DENEME.exe, yayınlanmaz
python araclar/derle.py              # yayın: sürüm >= 1.0.0, açık anahtarlar dolu, yerel derleme anahtarı DERLEME ile aynı
```

- **Önbellek [M] (§8.2):** Nuitka ve zig önbelleği yalnız `build\nk` (ürüne özel); yayın derlemesi `module-cache`'i siler.
- **AppId** `{21B75D6E-8649-4B92-8465-67EE33FD5EA6}` (2026-09-30): bir daha **değişmez** [M].
- **FFmpeg:** program klasöründe FFmpeg DLL'i varsa `derle.py` durur; video (2d) gelince `ucuncu_taraf.py`'ye LGPL-2.1 eklenir.

## Microsoft Store paketi (MSIX)

```bash
python araclar/msix.py             # build/Proofshot-<sürüm>.msix (Partner Center için; Store imzalar)
python araclar/msix.py --kayit     # yerel deneme: düzeni bu kullanıcıya kaydeder (Geliştirici Modu, yönetici gerekmez)
python araclar/msix.py --kaldir    # yerel kaydı ve Windows'un geride bıraktığı boş protokol anahtarını kaldırır
```

Girdi yalnız `derle.py`'nin imzaladığı, doğruladığı, duman testinden geçirdiği dağıtım klasörü (sürüm ve bütünlük imzası
denetlenir). Kimlik `GelkanSoft.Proofshot` (Partner Center ayırması, `araclar/msix/AppxManifest.xml`); runFullTrust +
internetClient, protokol `gelkansoft-proofshot`; başlangıç görevi ve takma ad yok. Paket içinde programın
`%LOCALAPPDATA%` / HKCU yazıları paketin alanına gider; Edge paketin dışında çalıştığından profili de paketin
`LocalCache`'ine verilir (`webproof/yollar.py`, ölçüm 2026-10-07).

**WACK kabulü (müdür kararı 2026-10-07):** `appcert.exe test` yöneticisiz çalışır; 24 testten 22 PASS. İki madde kabul
edildi, CloakPaste 1.0.3'te de aynısı çıktı ve sertifikasyonu engellemedi:
- *Blocked executables* FAIL (isteğe bağlı test): Qt ve Python DLL'lerindeki `CreateProcessW` / `ShellExecuteW`
  başvuruları; Proofshot yakalama için Edge'i başlatır (Store notunda runFullTrust gerekçesi).
- *DPIAwarenessValidation* WARNING: exe manifestinde DPI bildirimi yok, Qt çalışma anında per-monitor-v2 kurar (%100-200
  ölçek görüntüleri temiz). Nuitka'ya PerMonitorV2 manifesti ortak derleme hattının işi (gelkansoft.com), bu üründe yapılmaz.

## Belgelenmemiş öz denetim modu (yalnız derleme duman testi için)

```
Proofshot.exe --oz-denetim <klasör>
```

Ağsız bir `data:` sayfasını gerçek motorla (Edge, Job Object, konsolsuz süreçten `stdin=DEVNULL`) yakalar, manifesti
doğrular, sonucu `<klasör>\oz_denetim.json`'a yazar ve çıkar (0 = tamam). Lisansı okumaz/değiştirmez, Pro açmaz, ağa
çıkmaz (TSA ve lisans sunucusu yok). Yalnız **tam olarak** bu iki argümanla çalışır: etkinleştirme bağı programa tek
argüman olarak geldiği için bir web sayfası bu modu tetikleyemez (test `test_oz_denetim_yalniz_tam_komut_satiriyla`).
Yardımda yer almaz; günlüğe `oz_denetim` satırları ve `cikis sebep=oz_denetim` yazılır.
