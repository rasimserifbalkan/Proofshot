"""Licence window (start-up instructions 6.5, 5.16.4, 5.16.5): key entry, state, devices, remove from this PC,
lost key, and a small "Get Pro" link while Free.

The state is the shared client's decision (lisans.durum_hesapla via sistem/lisans_deposu); the network work is
lisans_denetcisi's, on a worker thread. A key that arrives through the activation link (5.16.5 [M]) only fills
the field: activation always waits for the user's click, because any web page can open the link.
The success message is shown once, here, and lists only Pro features that work in code (ozellikler.hazir).
"""

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from .. import URUN_ADI, ozellikler
from ..ceviri import D
from ..lisans_istemcisi import etkinlestirme, lisans
from ..lisans_istemcisi.lisans import Durum
from .bilesenler import adres_ac, altbaslik, baglanti_dugmesi, birincil_dugme, simgeli_etiket, soluk
from .yardim_penceresi import f1_bagla


class AnahtarAlani(QPlainTextEdit):
    """Pasted keys are cleaned with the one rule of the licence standard (spaces, line breaks)."""

    def insertFromMimeData(self, kaynak):
        self.insertPlainText(lisans.normalize(kaynak.text()))


def acilan_ozellikler():
    """What Pro switches on today: built from the one Pro table, so an unready feature can never be listed."""
    return ", ".join(D(f"ozellik.{o.kod}.ad") for o in ozellikler.HEPSI.values() if o.pro and o.hazir)


def kaldirmayi_sor(ust, denetci):
    """"Remove from this computer": one question and one worker, for this window and the Lisans page (5.16.4a)."""
    soru = QMessageBox.question(ust, D("lisans.kaldir").replace("&", ""), D("lisans.kaldir_soru"),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if soru == QMessageBox.Yes:
        denetci.kaldir()


class LisansPenceresi(QDialog):
    def __init__(self, denetci, ust=None, anahtar=""):
        super().__init__(ust)
        self.f1 = f1_bagla(self, "lisans")   # F1: this window's own help topic (5.14.6)
        self._denetci = denetci
        self.setWindowTitle(D("lisans.baslik", urun=URUN_ADI))
        self.setMinimumWidth(520)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(12)

        satir = QHBoxLayout()
        satir.addWidget(simgeli_etiket("key", 24))
        self.durum = altbaslik("")
        satir.addWidget(self.durum, 1)
        duzen.addLayout(satir)
        self.aciklama = soluk("")
        self.cihaz = QLabel()
        duzen.addWidget(self.aciklama)
        duzen.addWidget(self.cihaz)

        etiket = QLabel(D("lisans.anahtar"))
        self.girdi = AnahtarAlani()
        self.girdi.setPlaceholderText(D("lisans.anahtar_ornek"))
        self.girdi.setFixedHeight(64)
        self.girdi.setAccessibleName(D("lisans.anahtar_erisim"))
        self.girdi.setPlainText(anahtar)
        self.girdi.textChanged.connect(self._dugmeleri_ayarla)
        etiket.setBuddy(self.girdi)
        duzen.addWidget(etiket)
        duzen.addWidget(self.girdi)
        self.mesaj = QLabel()
        self.mesaj.setWordWrap(True)
        self.mesaj.hide()
        self._calisiyor = False   # the message on screen is the "working" line of a running job
        duzen.addWidget(self.mesaj)

        baglantilar = QHBoxLayout()
        baglantilar.addWidget(baglanti_dugmesi(D("lisans.kayip"), lambda: adres_ac("adres.kayip_anahtar")))
        self.pro_al = baglanti_dugmesi(D("pro.al"), lambda: adres_ac("adres.pro_al"))
        baglantilar.addWidget(self.pro_al)
        baglantilar.addStretch(1)
        duzen.addLayout(baglantilar)

        dugmeler = QHBoxLayout()
        self.kaldir = QPushButton(D("lisans.kaldir"))
        self.kaldir.clicked.connect(self._kaldir)
        dugmeler.addWidget(self.kaldir)
        dugmeler.addStretch(1)
        self.etkinlestir = birincil_dugme(D("lisans.etkinlestir"))
        self.etkinlestir.clicked.connect(self._etkinlestir)
        kapat = QPushButton(D("genel.kapat"))
        kapat.clicked.connect(self.reject)
        dugmeler.addWidget(self.etkinlestir)
        dugmeler.addWidget(kapat)
        duzen.addLayout(dugmeler)

        # Bound methods only: the window is deleted on close and PySide then drops these connections to the long-lived
        # controller; a lambda stayed connected and failed on every later licence job (2026-10-08).
        denetci.degisti.connect(self._tazele)
        denetci.sonuc.connect(self._sonuc)
        denetci.mesgul_degisti.connect(self._mesgul_degisti)
        self._tazele()

    # ------------------------------------------------------------------ state

    def _tazele(self):
        sonuc = ozellikler.lisans_durumu()
        kod = sonuc.durum.value if sonuc else Durum.UCRETSIZ.value
        self.durum.setText(D(f"lisans.durum.{kod}"))
        self.aciklama.setText(D(f"lisans.aciklama.{kod}"))
        cevap = self._denetci.son_cevap
        self.cihaz.clear()  # nothing known any more (e.g. after removal): no stale seat count
        if cevap and cevap.kullanilan and cevap.koltuk:
            self.cihaz.setText(D("lisans.cihaz_kullanilan", kullanilan=cevap.kullanilan, koltuk=cevap.koltuk))
        elif sonuc and sonuc.koltuk:
            self.cihaz.setText(D("lisans.cihaz", toplam=sonuc.koltuk))
        self.cihaz.setVisible(bool(self.cihaz.text()))
        self.pro_al.setVisible(not ozellikler.pro_acik())
        self._dugmeleri_ayarla()

    def _mesgul_degisti(self, _mesgul):
        """Start and end of every job, user action or background (pending activation, renewal)."""
        self._dugmeleri_ayarla()

    def _dugmeleri_ayarla(self):
        mesgul = self._denetci.mesgul()
        self.etkinlestir.setEnabled(not mesgul and bool(self.girdi.toPlainText().strip()))
        self.kaldir.setEnabled(not mesgul and bool(self._denetci.depo.oku().anahtar))
        if mesgul:
            self._goster(D("lisans.calisiyor"), calisiyor=True)
        elif self._calisiyor:
            # The job ended: a background job sends no outcome, so its "working" line goes here; a user action's
            # outcome (_sonuc) follows right after.
            self.mesaj.hide()
            self._calisiyor = False

    def _goster(self, metin, calisiyor=False):
        self.mesaj.setText(metin)
        self.mesaj.show()
        self._calisiyor = calisiyor

    # ------------------------------------------------------------------ actions

    def _etkinlestir(self):
        if not self._denetci.anahtar_gir(self.girdi.toPlainText()):
            self._goster(D("lisans.mesaj.gecersiz"))

    def _kaldir(self):
        kaldirmayi_sor(self, self._denetci)

    def _sonuc(self, tur, cevap):
        durum = ozellikler.lisans_durumu().durum
        if tur == "etkinlesti":
            if durum is Durum.SURESI_DOLDU:  # a fresh certificate that the local clock already calls expired
                metin = D("lisans.mesaj.saat_ileri")
            elif cevap.kullanilan and cevap.koltuk:
                metin = D("lisans.mesaj.etkinlesti", kullanilan=cevap.kullanilan, koltuk=cevap.koltuk,
                          ozellikler=acilan_ozellikler())
            else:
                metin = D("lisans.mesaj.etkinlesti_sayisiz", ozellikler=acilan_ozellikler())
        elif tur == "ulasilamadi":
            metin = D("lisans.mesaj.ulasilamadi_bekliyor" if durum is Durum.BEKLIYOR else "lisans.mesaj.ulasilamadi")
        elif tur == "koltuk_dolu":
            metin = D("lisans.mesaj.koltuk_dolu", kullanilan=cevap.kullanilan, koltuk=cevap.koltuk)
        elif tur == "red":
            sebep = cevap.sebep if cevap and cevap.sebep in etkinlestirme.REDDEDEN else "bulunamadi"
            metin = D(f"lisans.red.{sebep}")
        elif tur == "kaldirildi":
            metin = D("lisans.mesaj.kaldirildi")
            self.girdi.clear()
        elif tur == "yeni_anahtar_ulasilamadi":   # the new key was not stored; the current Pro goes on
            metin = D("lisans.mesaj.yeni_anahtar_ulasilamadi")
        elif tur == "yeni_anahtar_reddedildi":
            metin = D("lisans.mesaj.yeni_anahtar_reddedildi")
        else:
            metin = D("lisans.mesaj.hata")
        self._goster(metin)
        self._tazele()
