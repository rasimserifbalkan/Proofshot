"""Settings in the Windows 11 Settings layout (5.15.3): sections on the left, grouped settings on
the right (title + description + control). Changes apply at once; there is no Apply button.
The language needs the windows rebuilt, so it applies when this window closes (said under the control).
"Start with Windows" is deliberately absent: a capture tool does not run in the background (5.14.2)."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QSpinBox,
                               QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from .. import ozellikler, yollar
from ..ceviri import D
from .bilesenler import ARA, GRUP, KENAR, KilitliOnay, altbaslik, gezinme_listesi, kart, soluk
from .gelkansoft_tema import ProRozeti
from .pro_balonu import ProBalonu
from .yardim_penceresi import f1_bagla

BOLUMLER = (("genel", "settings"), ("vakalar", "folder_open"))  # shared icon set (5.15.5)


class AyarlarPenceresi(QDialog):
    degisti = Signal(dict)  # theme / case root: apply now

    def __init__(self, ayar, ust=None):
        super().__init__(ust)
        self.f1 = f1_bagla(self, "vakalar")   # F1: this window's own help topic (5.14.6)
        self.setWindowTitle(D("ayarlar.baslik"))
        self.resize(760, 460)
        self._ayar = dict(ayar)
        duzen = QHBoxLayout(self)
        duzen.setContentsMargins(KENAR, KENAR, KENAR, KENAR)
        duzen.setSpacing(GRUP)

        self.bolumler = gezinme_listesi(D("ayarlar.bolumler"), 200, [
            (D(f"ayarlar.bolum.{kod}"), simge) for kod, simge in BOLUMLER])
        self.sayfalar = QStackedWidget()
        self.sayfalar.addWidget(self._genel())
        self.sayfalar.addWidget(self._vakalar())
        self.bolumler.currentRowChanged.connect(self.sayfalar.setCurrentIndex)
        self.bolumler.setCurrentRow(0)

        sag = QVBoxLayout()
        sag.addWidget(self.sayfalar, 1)
        alt = QHBoxLayout()
        alt.addStretch(1)
        kapat = QPushButton(D("genel.kapat"))
        kapat.setDefault(True)
        kapat.clicked.connect(self.accept)
        alt.addWidget(kapat)
        sag.addLayout(alt)
        duzen.addWidget(self.bolumler)
        duzen.addLayout(sag, 1)

    # ------------------------------------------------------------------ sections

    def _grup(self, baslik_anahtari, aciklama_anahtari, kontrol, not_anahtari=None, odak=None):
        cerceve, ic = kart()
        satir = QHBoxLayout()
        metin = QVBoxLayout()
        metin.setSpacing(2)
        etiket = QLabel(D(baslik_anahtari))
        etiket.setBuddy(odak or kontrol)  # Alt + letter lands on a focusable control
        metin.addWidget(etiket)
        metin.addWidget(soluk(D(aciklama_anahtari)))
        satir.addLayout(metin, 1)
        satir.addSpacing(GRUP)
        satir.addWidget(kontrol)
        ic.addLayout(satir)
        if not_anahtari:
            ic.addWidget(soluk(D(not_anahtari)))
        return cerceve

    def _sayfa(self, baslik_anahtari):
        sayfa = QWidget()
        duzen = QVBoxLayout(sayfa)
        duzen.setContentsMargins(0, 0, 0, 0)
        duzen.setSpacing(ARA)
        duzen.addWidget(altbaslik(D(baslik_anahtari)))
        return sayfa, duzen

    def _genel(self):
        sayfa, duzen = self._sayfa("ayarlar.bolum.genel")
        self.dil = self._secim_kutusu("ayarlar.dil.", ("sistem", "tr", "en"), self._ayar["dil"])
        duzen.addWidget(self._grup("ayarlar.dil", "ayarlar.dil_aciklama", self.dil, "ayarlar.dil_not"))
        self.tema = self._secim_kutusu("ayarlar.tema.", ("sistem", "acik", "koyu"), self._ayar["tema"])
        self.tema.currentIndexChanged.connect(lambda _: self._bildir())
        duzen.addWidget(self._grup("ayarlar.tema", "ayarlar.tema_aciklama", self.tema))
        duzen.addStretch(1)
        return sayfa

    def _vakalar(self):
        sayfa, duzen = self._sayfa("ayarlar.bolum.vakalar")
        kutu = QWidget()
        satir = QHBoxLayout(kutu)
        satir.setContentsMargins(0, 0, 0, 0)
        self.kok = QLineEdit(self._ayar["vaka_koku"] or str(yollar.varsayilan_vaka_koku()))
        self.kok.setReadOnly(True)
        self.kok.setMinimumWidth(260)
        self.kok.setAccessibleName(D("ayarlar.vaka_koku"))
        sec = QPushButton(D("ayarlar.sec"))
        sec.clicked.connect(self._kok_sec)
        satir.addWidget(self.kok, 1)
        satir.addWidget(sec)
        duzen.addWidget(self._grup("ayarlar.vaka_koku", "ayarlar.vaka_koku_aciklama", kutu, odak=sec))
        self.rapor_otomatik = None
        if ozellikler.HEPSI["rapor"].hazir:  # never offer a setting for a feature not in the code ([M])
            duzen.addWidget(self._grup("ayarlar.rapor_otomatik", "ayarlar.rapor_otomatik_aciklama",
                                       *self._rapor_secenegi()))
        self.kaydirma_ekran = self.kaydirma_dk = None
        if ozellikler.HEPSI["kaydirarak"].hazir:
            duzen.addWidget(self._grup("ayarlar.kaydirma", "ayarlar.kaydirma_aciklama", *self._kaydirma_secenegi()))
        duzen.addStretch(1)
        return sayfa

    def _pro_sayfasi(self):
        """From a locked option here: close Settings, then the main window's Pro page (5.16.4a)."""
        self.close()
        ac = getattr(self.parent(), "pro_sayfasini_ac", None)   # opened from the main window
        if ac is not None:
            ac()

    def _kaydirma_secenegi(self):
        """(control, focus): depth of the Pro scrolling capture; locked with the Pro badge without Pro (5.16.2)."""
        if not ozellikler.pro_acik():
            ad = D("ozellik.kaydirarak.ad")
            kilitli = KilitliOnay("", D("pro.kilitli_erisim", ozellik=ad))
            kilitli.aciklama_istendi.connect(
                lambda: ProBalonu(ad, D("ozellik.kaydirarak.fayda"), self._pro_sayfasi, ust=self).goster(kilitli))
            kutu = QWidget()
            satir = QHBoxLayout(kutu)
            satir.setContentsMargins(0, 0, 0, 0)
            satir.addWidget(kilitli)
            satir.addWidget(ProRozeti())
            return kutu, kilitli
        kutu = QWidget()
        satir = QHBoxLayout(kutu)
        satir.setContentsMargins(0, 0, 0, 0)
        self.kaydirma_ekran = QSpinBox()
        self.kaydirma_ekran.setRange(1, 500)
        self.kaydirma_ekran.setValue(max(1, min(self._ayar["kaydirma_ekran"], 500)))
        self.kaydirma_ekran.setSuffix(D("ayarlar.kaydirma_ekran_birim"))
        self.kaydirma_ekran.setAccessibleName(D("ayarlar.kaydirma_ekran_erisim"))
        self.kaydirma_dk = QSpinBox()
        self.kaydirma_dk.setRange(1, 15)
        self.kaydirma_dk.setValue(max(1, min(self._ayar["kaydirma_dk"], 15)))
        self.kaydirma_dk.setSuffix(D("ayarlar.kaydirma_dk_birim"))
        self.kaydirma_dk.setAccessibleName(D("ayarlar.kaydirma_dk_erisim"))
        for kutucuk in (self.kaydirma_ekran, self.kaydirma_dk):
            kutucuk.valueChanged.connect(lambda _: self._bildir())
            satir.addWidget(kutucuk)
        return kutu, self.kaydirma_ekran

    def _rapor_secenegi(self):
        """(control, focus) for the automatic report: a check box with Pro, a locked one without (5.16.2)."""
        ad = D("ozellik.rapor.ad")
        if not ozellikler.pro_acik():
            kilitli = KilitliOnay("", D("pro.kilitli_erisim", ozellik=ad))
            kilitli.aciklama_istendi.connect(
                lambda: ProBalonu(ad, D("ozellik.rapor.fayda"), self._pro_sayfasi, ust=self).goster(kilitli))
            kutu = QWidget()
            satir = QHBoxLayout(kutu)
            satir.setContentsMargins(0, 0, 0, 0)
            satir.addWidget(kilitli)
            satir.addWidget(ProRozeti())
            return kutu, kilitli
        self.rapor_otomatik = QCheckBox()
        self.rapor_otomatik.setAccessibleName(D("ayarlar.rapor_otomatik").replace("&", ""))
        self.rapor_otomatik.setChecked(self._ayar["rapor_otomatik"])
        self.rapor_otomatik.toggled.connect(lambda _: self._bildir())
        return self.rapor_otomatik, None

    @staticmethod
    def _secim_kutusu(onek, kodlar, secili):
        kutu = QComboBox()
        for kod in kodlar:
            kutu.addItem(D(onek + kod), kod)
        kutu.setCurrentIndex(max(0, kutu.findData(secili)))
        return kutu

    def _kok_sec(self):
        dizin = QFileDialog.getExistingDirectory(self, D("ayarlar.vaka_koku_sec"), self.kok.text())
        if dizin:
            self.kok.setText(dizin)
            self._bildir()

    def _bildir(self):
        self.degisti.emit(self.sonuc(dil_dahil=False))

    def sonuc(self, dil_dahil=True):
        kok = self.kok.text().strip()
        varsayilan = str(yollar.varsayilan_vaka_koku())
        return {
            **self._ayar,
            "dil": self.dil.currentData() if dil_dahil else self._ayar["dil"],
            "tema": self.tema.currentData(),
            "vaka_koku": "" if kok in ("", varsayilan) else kok,
            "rapor_otomatik": self.rapor_otomatik.isChecked() if self.rapor_otomatik else self._ayar["rapor_otomatik"],
            "kaydirma_ekran": self.kaydirma_ekran.value() if self.kaydirma_ekran else self._ayar["kaydirma_ekran"],
            "kaydirma_dk": self.kaydirma_dk.value() if self.kaydirma_dk else self._ayar["kaydirma_dk"],
        }
