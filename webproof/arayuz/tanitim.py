"""First run and "what's new" (start-up instructions 5.14.7, 5.14.6).

First run: at most three steps, skippable, and the first step does useful work (it creates the first
case). No Pro offer, no account, no e-mail (5.14.7, 5.16.4). What's new: once, after an update, from the
change log; never mixed with a Pro offer (5.16.4)."""

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextBrowser, QVBoxLayout

from .. import URUN_ADI
from ..ceviri import D, etkin_dil
from .bilesenler import altbaslik, baslik, birincil_dugme, soluk, urun_ikonu
from .yardim_penceresi import konu_metni, markdown_goster


class IlkAcilisPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("ilk.baslik", urun=URUN_ADI))
        self.setMinimumWidth(520)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(12)
        ust = QHBoxLayout()
        simge = QLabel()
        simge.setPixmap(urun_ikonu().pixmap(48, 48))
        ust.addWidget(simge)
        ust.addWidget(baslik(D("ilk.baslik", urun=URUN_ADI)), 1)
        duzen.addLayout(ust)
        duzen.addWidget(soluk(D("ilk.aciklama", urun=URUN_ADI)))

        duzen.addWidget(altbaslik(D("ilk.adim1")))
        etiket = QLabel(D("vaka.ad"))
        self.ad = QLineEdit()
        self.ad.setPlaceholderText(D("vaka.ad_ornek"))
        self.ad.setMaxLength(120)
        etiket.setBuddy(self.ad)
        duzen.addWidget(etiket)
        duzen.addWidget(self.ad)
        duzen.addWidget(altbaslik(D("ilk.adim2")))
        duzen.addWidget(soluk(D("ilk.adim2_aciklama")))
        duzen.addWidget(altbaslik(D("ilk.adim3")))
        duzen.addWidget(soluk(D("ilk.adim3_aciklama")))

        dugmeler = QHBoxLayout()
        dugmeler.addStretch(1)
        self.olustur = birincil_dugme(D("ilk.olustur"))
        self.olustur.setEnabled(False)
        self.olustur.clicked.connect(self.accept)
        atla = QPushButton(D("ilk.atla"))
        atla.clicked.connect(self.reject)
        dugmeler.addWidget(self.olustur)
        dugmeler.addWidget(atla)
        duzen.addLayout(dugmeler)
        self.ad.textChanged.connect(lambda t: self.olustur.setEnabled(bool(t.strip())))

    def vaka_adi(self):
        return self.ad.text().strip()


class YeniliklerPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("yenilikler.baslik", urun=URUN_ADI))
        self.resize(560, 420)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        self.metin = QTextBrowser()
        markdown_goster(self.metin, konu_metni("yenilikler", etkin_dil()))
        duzen.addWidget(self.metin, 1)
        kapat = QPushButton(D("genel.kapat"))
        kapat.setDefault(True)
        kapat.clicked.connect(self.accept)
        satir = QHBoxLayout()
        satir.addStretch(1)
        satir.addWidget(kapat)
        duzen.addLayout(satir)


def yenilikler_gosterilsin_mi(son_surum, surum):
    """Only after an update: a first install (no stored version) shows nothing."""
    return bool(son_surum) and son_surum != surum
