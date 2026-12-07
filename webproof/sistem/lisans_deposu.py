"""License state on disk and in the registry (no Qt). PasteGuard sistem/lisans_deposu.py pattern.

The license file (urun_ayari.LISANS_DOSYASI) holds the key, the certificate and the refusal reason; the
latest clock value lives in the file and in HKCU, the larger one counts. The decision itself is the
shared client's lisans.durum_hesapla (protocol section 5); nothing here re-implements it.
"""

import logging
import os
import threading
import time
from dataclasses import replace

from ..cekirdek import butunluk
from ..lisans_istemcisi import lisans, urun_ayari
from ..lisans_istemcisi.lisans import LisansDosyasi
from . import derleme, makine

_log = logging.getLogger(__name__)


def cevabi_uygula(d, cevap, etkinlestirme_anahtarlari):
    """One server reply applied to the licence file (etkinlestirme-protokolu.md section 5 table).
    Returns (file, reset_clock, outcome); outcome: "ulasilamadi" | "etkinlesti" | "koltuk_dolu" | "red".
    reset_clock: a successful activation/renewal sets son_zaman = v, the server's signed time, even when that is
    lower (protocol lines 78, 89): an honest user whose clock once ran ahead must not stay locked out."""
    if cevap.ulasilamadi:
        return d, False, "ulasilamadi"  # nothing changes; a valid certificate stays valid until b
    if cevap.belge:
        bilgi = lisans.belge_coz(cevap.belge, etkinlestirme_anahtarlari)
        if bilgi is None:  # trust comes from the signature, not the transport: an unsigned reply counts as none
            return d, False, "ulasilamadi"
        return replace(d, belge=cevap.belge, red="", son_zaman=bilgi["v"]), True, "etkinlesti"
    if cevap.sebep == "koltuk_dolu":
        return d, False, "koltuk_dolu"  # an existing valid certificate is left as it is
    return replace(d, belge="", red=cevap.sebep), False, "red"  # the key stays (for support)


class LisansDeposu:
    def __init__(self, yol=None):
        """yol: the license file; urun_ayari.LISANS_DOSYASI unless a test passes its own."""
        self.yol = yol or urun_ayari.LISANS_DOSYASI
        self.anahtarlar = lisans.Anahtarlar(urun_ayari.URUN, dict(urun_ayari.ETKINLESTIRME))
        self._makine = None
        self._butunluk = None
        self._butunluk_kilidi = threading.Lock()
        self._bekleme_yazildi = False

    def makine(self):
        """Machine digest, or None when MachineGuid cannot be read."""
        if self._makine is None:
            try:
                self._makine = lisans.makine_ozeti(makine.guid())
            except makine.MakineHatasi as hata:
                _log.warning("%s", hata)
                return None
        return self._makine

    def butunlugu_baslat(self):
        """Start the integrity check on a background thread (koruma/butunluk-imzasi.md: once, at start-up, off the
        UI thread). Hashing the signed exe took 135-156 ms in the first trial build; it now runs while Qt starts."""
        threading.Thread(target=self.butunluk_tamam, name="butunluk", daemon=True).start()

    def butunluk_tamam(self):
        """Checked once per process; callers that come before the background check ends wait for it. From source
        there is no exe of ours to check. A missing block, a bad signature or an unreadable exe only switches Pro
        off (BUTUNLUK_BOZUK), never the free features."""
        bekleme = time.monotonic()
        with self._butunluk_kilidi:
            if self._butunluk is None:
                self._butunluk = self._butunlugu_denetle()
            elif threading.current_thread() is threading.main_thread() and not self._bekleme_yazildi:
                self._bekleme_yazildi = True
                _log.info("integrity check waited: %d ms", (time.monotonic() - bekleme) * 1000)
        return self._butunluk

    @staticmethod
    def _butunlugu_denetle():
        if not derleme.derlenmis():
            return True
        basla = time.monotonic()
        try:
            veri = derleme.exe_yolu().read_bytes()
        except OSError as hata:
            _log.warning("exe unreadable: %s", type(hata).__name__)
            veri = b""
        tamam = butunluk.dogrula(veri, urun_ayari.SITE_KODU, urun_ayari.DERLEME)
        _log.info("integrity check: %d ms", (time.monotonic() - basla) * 1000)
        if not tamam:
            _log.warning("integrity check failed")
        return tamam

    def oku(self):
        try:
            d = LisansDosyasi.coz(self.yol.read_text(encoding="utf-8"))
        except FileNotFoundError:
            d = LisansDosyasi()
        except (OSError, UnicodeDecodeError, ValueError) as hata:
            _log.warning("license file unreadable: %s", type(hata).__name__)
            d = LisansDosyasi()
        d.son_zaman = max(d.son_zaman, makine.son_zaman_oku())
        return d

    def yaz(self, d, saati_sifirla=False):
        """saati_sifirla: only after a successful activation/renewal (cevabi_uygula); every other write only moves
        the clock value forward."""
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        gecici = self.yol.with_name(self.yol.name + ".tmp")
        gecici.write_text(d.metin(), encoding="utf-8")
        os.replace(gecici, self.yol)
        if saati_sifirla:
            try:
                makine.son_zaman_yaz(d.son_zaman)  # the registry copy too, or oku() would take the old max back
            except OSError as hata:
                _log.warning("clock value not reset: %s", type(hata).__name__)
        else:
            self._saat(d.son_zaman)

    def gecerli_belge_var(self, simdi=None):
        """True when the stored key has a certificate that opens Pro now (signature, product, key, machine, time):
        the shared decision as the compiled exe would take it, so it also answers from source."""
        s = lisans.durum_hesapla(self.oku(), self.makine(), time.time() if simdi is None else simdi,
                                 self.anahtarlar, True, True)
        return s.durum is lisans.Durum.PRO

    def anahtar_kaydet(self, anahtar):
        """First activation only (no valid certificate, protocol line 88): the key is stored before the request, its
        old certificate and refusal go; the clock value stays. With a valid certificate a new key is stored only
        when its request succeeds (cevap_isle yeni_anahtar)."""
        d = self.oku()
        self.yaz(replace(d, anahtar=lisans.normalize(anahtar), belge="", red=""))

    def cevap_isle(self, cevap, yeni_anahtar=None):
        """Apply one server reply; returns the outcome of cevabi_uygula.
        yeni_anahtar: the reply is for a different key entered while a valid certificate exists. It is stored with its
        certificate only on success; any failure leaves the stored key and certificate as they are (protocol lines 87,
        90, 93; manager decision 2026-10-07) and returns "yeni_anahtar_ulasilamadi" or "yeni_anahtar_reddedildi"."""
        d = self.oku()
        if yeni_anahtar:
            aday = replace(d, anahtar=lisans.normalize(yeni_anahtar), belge="", red="")
            yeni, sifirla, sonuc = cevabi_uygula(aday, cevap, self.anahtarlar.etkinlestirme)
            if sonuc != "etkinlesti":
                return "yeni_anahtar_ulasilamadi" if sonuc == "ulasilamadi" else "yeni_anahtar_reddedildi"
            self.yaz(yeni, saati_sifirla=sifirla)
            return sonuc
        yeni, sifirla, sonuc = cevabi_uygula(d, cevap, self.anahtarlar.etkinlestirme)
        if yeni is not d:
            self.yaz(yeni, saati_sifirla=sifirla)
        return sonuc

    def kaldir(self):
        """Remove from this computer: key and certificate go, the clock value stays (winding back never helps)."""
        self.yaz(LisansDosyasi(son_zaman=self.oku().son_zaman))

    def durum(self, simdi=None):
        d = self.oku()
        s = lisans.durum_hesapla(d, self.makine(), time.time() if simdi is None else simdi,
                                 self.anahtarlar, derleme.derlenmis(), self.butunluk_tamam())
        if s.son_zaman > d.son_zaman:
            self._saat(s.son_zaman)
        return s

    def _saat(self, deger):
        try:
            if deger > makine.son_zaman_oku():
                makine.son_zaman_yaz(deger)
        except OSError as hata:
            _log.warning("clock value not stored: %s", type(hata).__name__)
