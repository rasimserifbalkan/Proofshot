"""Activation, renewal and "remove from this computer" on a worker thread (etkinlestirme-protokolu.md
section 5; the CloakPaste LisansDenetcisi pattern). One network job at a time; screens hear about it through
signals and never wait on the network (5.2).

Timers: while the first activation is pending, retry every 15 minutes; once a renewal is due (y) or the
certificate has run out (b), try at start-up and every 6 hours. From source the state is GELISTIRICI and no
background request is ever made.

Logged: fixed words and the outcome only; never the key, the machine digest or the certificate.
"""

import logging

from PySide6.QtCore import QObject, QTimer, Signal

from .. import ozellikler
from ..lisans_istemcisi import etkinlestirme, lisans, urun_ayari
from ..lisans_istemcisi.lisans import Durum
from .yakalama_isci import Gorev

_log = logging.getLogger(__name__)
BEKLEYEN_MS = 15 * 60 * 1000
YENILEME_MS = 6 * 60 * 60 * 1000


class LisansDenetcisi(QObject):
    degisti = Signal()               # the licence state changed: screens refresh
    sonuc = Signal(str, object)      # outcome of a user action and its server reply (Cevap or None)
    mesgul_degisti = Signal(bool)

    def __init__(self, depo, ust=None):
        super().__init__(ust)
        self.depo = depo
        self.son_cevap = None  # last reply, for the seat count in the window
        self._gorev = None
        self._zamanlayici = QTimer(self)
        self._zamanlayici.setSingleShot(True)
        self._zamanlayici.timeout.connect(self._arka_planda_dene)

    def baslat(self):
        """Read the state now (before any window is built); try the network later, off the start-up path."""
        self._tazele()
        QTimer.singleShot(0, self._arka_planda_dene)

    def mesgul(self):
        return self._gorev is not None

    def anahtar_gir(self, anahtar):
        """False when the key is not this product's: checked offline, nothing is sent (protocol section 5).
        A failed request never takes away a valid certificate (manager decision 2026-10-07, protocol lines 87/90/93):
        the same key only sends a request; a different key while Pro is on is stored only if its request succeeds."""
        anahtar = lisans.normalize(anahtar)
        if lisans.anahtar_coz(anahtar, urun_ayari.URUN) is None:
            return False
        if anahtar != self.depo.oku().anahtar:
            if self.depo.gecerli_belge_var():
                self.etkinlestir(yeni_anahtar=anahtar)
                return True
            self.depo.anahtar_kaydet(anahtar)   # first activation: protocol line 88
            self._tazele()
        self.etkinlestir()
        return True

    def etkinlestir(self, arka_plan=False, yeni_anahtar=None):
        anahtar, makine = yeni_anahtar or self.depo.oku().anahtar, self.depo.makine()
        if self._gorev or not anahtar or not makine:
            return
        self._calistir(lambda bildir, iptal: etkinlestirme.etkinlestir(anahtar, makine),
                       lambda cevap: self._cevap(cevap, arka_plan, yeni_anahtar), arka_plan)

    def kaldir(self):
        """Tell the server (best effort, even offline), then drop key and certificate here in any case."""
        if self._gorev:
            return
        anahtar, makine = self.depo.oku().anahtar, self.depo.makine()

        def gorev(bildir, iptal):
            if anahtar and makine:
                etkinlestirme.birak(anahtar, makine)
            self.depo.kaldir()

        self._calistir(gorev, lambda _: self._bitti("kaldirildi", None, False), False)

    # ------------------------------------------------------------------ internals

    def _calistir(self, gorev, bitince, arka_plan):
        self._zamanlayici.stop()
        self._gorev = Gorev(gorev, self)
        self._gorev.bitti.connect(bitince)
        self._gorev.hata.connect(lambda hata: self._hata(hata, arka_plan))
        self.mesgul_degisti.emit(True)
        self._gorev.baslat()

    def _cevap(self, cevap, arka_plan, yeni_anahtar=None):
        self.son_cevap = cevap
        sonuc = self.depo.cevap_isle(cevap, yeni_anahtar)
        # outcome and HTTP status only (client 1.1.1: http_kodu, 0 = no connection); never key, digest or certificate
        _log.info("licence reply: %s http=%s", sonuc if sonuc != "red" else f"red {cevap.sebep}", cevap.http_kodu)
        self._bitti(sonuc, cevap, arka_plan)

    def _hata(self, hata, arka_plan):
        _log.error("licence job failed: %s", type(hata).__name__)
        self._bitti("hata", None, arka_plan)

    def _bitti(self, sonuc, cevap, arka_plan):
        self._gorev = None
        if sonuc == "kaldirildi":
            self.son_cevap = None  # the seat count belonged to the removed licence
        self.mesgul_degisti.emit(False)
        self._tazele()
        if not arka_plan:
            self.sonuc.emit(sonuc, cevap)
        self._planla()

    def _tazele(self):
        onceki = ozellikler.lisans_durumu()
        simdi = self.depo.durum()
        ozellikler.durumu_tazele(simdi)
        if onceki is None or (onceki.durum, onceki.koltuk) != (simdi.durum, simdi.koltuk):
            self.degisti.emit()

    @staticmethod
    def _denenmeli():
        s = ozellikler.lisans_durumu()
        return s is not None and (s.durum in (Durum.BEKLIYOR, Durum.SURESI_DOLDU) or s.yenile)

    def _planla(self):
        self._zamanlayici.stop()
        s = ozellikler.lisans_durumu()
        if s is None or self._gorev:
            return
        if s.durum is Durum.BEKLIYOR:
            self._zamanlayici.start(BEKLEYEN_MS)
        elif s.yenile or s.durum is Durum.SURESI_DOLDU:
            self._zamanlayici.start(YENILEME_MS)

    def _arka_planda_dene(self):
        if self._denenmeli():
            self.etkinlestir(arka_plan=True)
        else:
            self._planla()
