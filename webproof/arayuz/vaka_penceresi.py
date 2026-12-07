"""New case dialog: one field, one primary button (5.15.3, 5.14.5)."""

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from ..ceviri import D
from .bilesenler import altbaslik, birincil_dugme, soluk


class VakaPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("vaka.yeni_baslik"))
        self.setMinimumWidth(460)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(12)
        duzen.addWidget(altbaslik(D("vaka.yeni_baslik")))
        duzen.addWidget(soluk(D("vaka.yeni_aciklama")))
        etiket = QLabel(D("vaka.ad"))
        self.ad = QLineEdit()
        self.ad.setPlaceholderText(D("vaka.ad_ornek"))
        self.ad.setMaxLength(120)
        etiket.setBuddy(self.ad)
        duzen.addWidget(etiket)
        duzen.addWidget(self.ad)
        dugmeler = QHBoxLayout()
        dugmeler.addStretch(1)
        self.olustur = birincil_dugme(D("vaka.olustur"))
        self.olustur.setEnabled(False)
        self.olustur.clicked.connect(self.accept)
        iptal = QPushButton(D("genel.iptal"))
        iptal.clicked.connect(self.reject)
        dugmeler.addWidget(self.olustur)
        dugmeler.addWidget(iptal)
        duzen.addLayout(dugmeler)
        self.ad.textChanged.connect(lambda t: self.olustur.setEnabled(bool(t.strip())))

    def vaka_adi(self):
        return self.ad.text().strip()
