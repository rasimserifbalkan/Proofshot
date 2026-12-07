"""Pro explanation balloon (start-up instructions 5.16.2): a small popover, not a full modal.

Opened only by the user (click / Enter / Space on a locked option, or the "Free edition" label in the
status bar, 5.16.4); never on its own, never on a timer, never twice by itself. It takes no payment:
"Get Pro" opens the product page in the browser (6.5 address, no tracking parameter). Esc closes it.
"""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from ..ceviri import D
from .bilesenler import ARA, KENAR, adres_ac, altbaslik, baglanti_dugmesi, birincil_dugme, soluk
from .gelkansoft_tema import ProRozeti


class ProBalonu(QFrame):
    def __init__(self, baslik_metni, cumle, pro_sayfasi_ac, lisans_ac=None, ust=None):
        super().__init__(ust, Qt.Popup)
        self.setProperty("balon", "true")
        self.setAccessibleName(baslik_metni)
        self.setAccessibleDescription(cumle)
        self.setMaximumWidth(380)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(KENAR, KENAR, KENAR, KENAR)
        duzen.setSpacing(ARA)

        ust_satir = QHBoxLayout()
        ust_satir.addWidget(altbaslik(baslik_metni), 1)
        ust_satir.addWidget(ProRozeti())
        duzen.addLayout(ust_satir)
        duzen.addWidget(soluk(cumle))

        dugmeler = QHBoxLayout()
        self.al = birincil_dugme(D("pro.al"))
        self.al.clicked.connect(self._al)
        dugmeler.addWidget(self.al)
        dugmeler.addStretch(1)
        duzen.addLayout(dugmeler)

        baglantilar = QHBoxLayout()
        # "What does Pro add?": the Pro page (price, one-time, computers, refund; 5.16.3 via 5.16.4a)
        baglantilar.addWidget(baglanti_dugmesi(D("pro.nasil"), lambda: (self.close(), pro_sayfasi_ac())))
        if lisans_ac is not None:
            baglantilar.addWidget(baglanti_dugmesi(D("pro.anahtarim_var"), lambda: (self.close(), lisans_ac())))
        baglantilar.addStretch(1)
        duzen.addLayout(baglantilar)

    def _al(self):
        adres_ac("adres.pro_al")
        self.close()

    def goster(self, kontrol):
        """Below `kontrol`, kept on its screen."""
        self.adjustSize()
        yer = kontrol.mapToGlobal(QPoint(0, kontrol.height() + 4))
        ekran = kontrol.screen().availableGeometry()
        yer.setX(max(ekran.left(), min(yer.x(), ekran.right() - self.width())))
        if yer.y() + self.height() > ekran.bottom():
            yer.setY(kontrol.mapToGlobal(QPoint(0, 0)).y() - self.height() - 4)
        self.move(yer)
        self.show()
        self.al.setFocus()
