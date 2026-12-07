; Proofshot installer: only this product's identity (proje-baslama-talimatlari.md 8.3.5). Everything else -
; languages, version check, upgrade, closing a running copy, "delete data too?" (default No, never in a silent
; uninstall), the device seat note - comes from the shared template gelkansoft.iss next to this file
; (koruma/kurulum 1.1.0, copied unchanged).
;
; Built by araclar/derle.py after the exe is smoke-tested, signed and verified:
;   ISCC.exe /DSurum=<version> /DKaynak=<Proofshot.dist> /DCiktiAdi=... /DLisanslar=... /DSimge=... araclar\kurulum.iss
;
; Per-user install (8.3.1): nothing in Proofshot needs admin rights (the browser, files and timestamp requests run
; with the user's rights). Case folders live where the user chose them and are never touched by uninstall.

#define UrunAdi "Proofshot"
#define UrunExe "Proofshot.exe"
; [M] Permanent, exactly as first written on 2026-09-30 (upgrades and uninstall find the installation by it).
#define AppId "{{21B75D6E-8649-4B92-8465-67EE33FD5EA6}"
#define SiteKodu "proofshot"
#define KurulumTuru "kullanici"
; A capture tool does not run in the background: no "start with Windows" (5.14.2).
#define Baslangic "yok"
; 5.16.5 one-click activation: registers gelkansoft-proofshot:// (removed on uninstall); the program only fills
; the Licence window with the key, the user presses Activate.
#define EtkinlestirmeBagi

#include "gelkansoft.iss"
