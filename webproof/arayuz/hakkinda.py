"""About (5.10, 5.16.8): product icon + one-line slogan on top, then the fixed fields in order: name,
version, (c) Gelkansoft, support address, privacy and third-party licence pages; plus one privacy
sentence that matches the architecture (checked in tests/test_arayuz.py against what the code sends)."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .. import SURUM, URUN_ADI, yollar
from ..ceviri import D
from .bilesenler import ayirici, baslik, soluk, urun_ikonu
from .yardim_penceresi import f1_bagla

DESTEK = "support@gelkansoft.com"


class HakkindaPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self.f1 = f1_bagla(self, "gizlilik")   # F1: this window's own help topic (5.14.6)
        self.setWindowTitle(D("menu.hakkinda", urun=URUN_ADI).replace("&", ""))
        self.setMinimumWidth(480)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(12)

        ust = QHBoxLayout()
        ust.setSpacing(16)
        simge = QLabel()
        simge.setPixmap(urun_ikonu().pixmap(64, 64))
        ust.addWidget(simge)
        ad = QVBoxLayout()
        ad.setSpacing(4)
        ad.addWidget(baslik(URUN_ADI))
        ad.addWidget(soluk(D("hakkinda.slogan")))
        ust.addLayout(ad, 1)
        duzen.addLayout(ust)

        duzen.addWidget(QLabel(D("hakkinda.surum", surum=SURUM)))
        duzen.addWidget(QLabel(D("hakkinda.telif")))
        gizlilik, lisanslar = D("adres.gizlilik"), D("adres.lisanslar")
        baglantilar = QLabel(
            f'<a href="mailto:{DESTEK}">{DESTEK}</a><br>'
            f'<a href="{gizlilik}">{D("hakkinda.gizlilik")}</a><br>'
            f'<a href="{lisanslar}">{D("hakkinda.lisanslar")}</a>'
        )
        baglantilar.setOpenExternalLinks(True)
        # full keyboard (5.14): Tab moves between the links, Enter opens one; a name for screen readers (5.16.9)
        baglantilar.setTextInteractionFlags(Qt.TextBrowserInteraction)
        baglantilar.setFocusPolicy(Qt.StrongFocus)
        baglantilar.setAccessibleName(D("hakkinda.baglantilar_erisim"))
        duzen.addWidget(baglantilar)
        duzen.addWidget(ayirici())
        duzen.addWidget(soluk(D("hakkinda.gizlilik_cumlesi")))

        dugmeler = QHBoxLayout()
        gunluk = QPushButton(D("hakkinda.gunluk_ac"))
        gunluk.clicked.connect(self._gunluk_klasorunu_ac)
        kapat = QPushButton(D("genel.kapat"))
        kapat.setDefault(True)
        kapat.clicked.connect(self.accept)
        dugmeler.addWidget(gunluk)
        dugmeler.addStretch(1)
        dugmeler.addWidget(kapat)
        duzen.addLayout(dugmeler)

    def _gunluk_klasorunu_ac(self):
        dizin = yollar.gunluk_dizini()
        dizin.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(dizin)))
