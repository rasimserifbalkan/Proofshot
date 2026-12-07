"""The only product-specific file of the Gelkansoft license client (koruma/lisans-standardi.md 4).
Filled from koruma/istemci/lisans_istemcisi/urun_ayari.ornek.py (client 1.0.0); field table there.

Proofshot identities are registered on the licence server (lisans-standardi.md 3): product code 5 since 2026-09-29;
site code "proofshot" and prefix "PS" since 2026-10-07 (user-approved rename from the unreleased working name, the key
pair unchanged). URUN and ETKINLESTIRME were sent by the gelkansoft.com session (public halves only).
"""

from ..yollar import lisans_dosyasi

SITE_KODU = "proofshot"
URUN_KODU = 5
ON_EK = "PS"
KABUL_EDILEN_HAT = 1

URUN = bytes.fromhex("7b9a6bac093fe4153d05dddb5d846f90d9812f348106d13ba4a555632d4acf33")
ETKINLESTIRME = {1: bytes.fromhex("afdc44fa132f97c760d08251d082a5d4a6a10b623108806cd5a3eb8af9437ecf")}  # GA-1 k=1
# Shared build key 1 (private half only in %USERPROFILE%\.gelkansoft\derleme_anahtari.pem, generated 2026-09-27):
DERLEME = {1: bytes.fromhex("a0ee8cbfdfa3cec579c4efd57648fcdab58af1a25e182578a5bbbed37cdca0d4")}

LISANS_DOSYASI = lisans_dosyasi()
