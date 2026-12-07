"""Batch capture window (Pro "toplu", phase 2d): a list of addresses, each captured into its own folder with its own
manifest in the chosen case, one after the other; a failing address is marked and the next one runs.

Addresses are shown here (the user's own list) but never logged (.claude/rules/delil.md).
"""

from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from .. import URUN_ADI
from ..cekirdek import toplu
from ..ceviri import D
from .bilesenler import birincil_dugme, soluk
from .yakalama_isci import Gorev, toplu_gorevi
from .yardim_penceresi import f1_bagla


class TopluPenceresi(QDialog):
    def __init__(self, vaka, rapor_otomatik=True, ust=None, kaydirma=None, video=None):
        super().__init__(ust)
        self.f1 = f1_bagla(self, "baslarken")   # F1: this window's own help topic (5.14.6)
        self._vaka = Path(vaka)
        self._rapor_otomatik = rapor_otomatik
        self._kaydirma = kaydirma   # Pro scrolling capture chosen on the Capture page: applies to every address
        self._video = video         # Pro video recorder, same: one film per address
        self._gorev = None
        self._kapanacak = False
        self._liste = toplu.Liste((), ())
        self.setWindowTitle(D("toplu.baslik", urun=URUN_ADI))
        self.setMinimumSize(640, 520)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(12)
        duzen.addWidget(soluk(D("toplu.aciklama", vaka=self._vaka.name)))

        etiket = QLabel(D("toplu.adresler"))
        self.girdi = QPlainTextEdit()
        self.girdi.setPlaceholderText("https://…\nhttps://…")
        self.girdi.setAccessibleName(D("toplu.adresler_erisim"))
        self.girdi.textChanged.connect(self._say)
        etiket.setBuddy(self.girdi)
        ust_satir = QHBoxLayout()
        ust_satir.addWidget(etiket, 1)
        self.dosyadan = QPushButton(D("toplu.dosyadan"))
        self.dosyadan.clicked.connect(self._dosyadan_al)
        ust_satir.addWidget(self.dosyadan)
        duzen.addLayout(ust_satir)
        duzen.addWidget(self.girdi, 1)
        self.sayim = soluk("")
        self.sayim.setWordWrap(True)
        duzen.addWidget(self.sayim)

        self.sonuclar = QListWidget()
        self.sonuclar.setAccessibleName(D("toplu.sonuclar_erisim"))
        self.sonuclar.hide()
        duzen.addWidget(self.sonuclar, 1)
        self.ozet = QLabel()
        self.ozet.hide()
        duzen.addWidget(self.ozet)

        dugmeler = QHBoxLayout()
        klasor = QPushButton(D("toplu.klasor"))
        klasor.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._vaka))))
        dugmeler.addWidget(klasor)
        dugmeler.addStretch(1)
        self.durdur = QPushButton(D("toplu.durdur"))
        self.durdur.clicked.connect(lambda: self._gorev and self._gorev.iptal_et())
        self.durdur.setEnabled(False)
        self.baslat = birincil_dugme(D("toplu.baslat"))
        self.baslat.clicked.connect(self._baslat)
        kapat = QPushButton(D("genel.kapat"))
        kapat.clicked.connect(self.reject)
        for dugme in (self.durdur, self.baslat, kapat):
            dugmeler.addWidget(dugme)
        duzen.addLayout(dugmeler)
        self._say()

    # ------------------------------------------------------------------ list

    def _say(self):
        self._liste = toplu.adresleri_ayikla(self.girdi.toPlainText())
        satirlar = [D("toplu.sayim", adres=len(self._liste.adresler), gecersiz=len(self._liste.gecersiz),
                      tekrar=self._liste.tekrar)]
        if self._liste.fazla:
            satirlar.append(D("toplu.fazla", en_cok=toplu.EN_COK, fazla=self._liste.fazla))
        satirlar += [D("toplu.gecersiz_satir", no=no) for no, _ in self._liste.gecersiz[:5]]
        self.sayim.setText("\n".join(satirlar))
        self.baslat.setEnabled(bool(self._liste.adresler) and self._gorev is None)

    def _dosyadan_al(self):
        yol, _ = QFileDialog.getOpenFileName(self, D("toplu.dosya_sec"), str(self._vaka), D("toplu.dosya_turu"))
        if yol:
            self.girdi.setPlainText(Path(yol).read_text(encoding="utf-8-sig", errors="replace"))

    # ------------------------------------------------------------------ run

    def _satir(self, sira, durum):
        self.sonuclar.item(sira).setText(D("toplu.satir", no=sira + 1, adres=self._liste.adresler[sira], durum=durum))

    def _baslat(self):
        adresler = self._liste.adresler
        self.sonuclar.clear()
        for sira in range(len(adresler)):
            self.sonuclar.addItem("")
            self._satir(sira, D("toplu.durum.bekliyor"))
        self.sonuclar.show()
        self.ozet.hide()
        self.girdi.setReadOnly(True)
        self.dosyadan.setEnabled(False)
        self._gorev = Gorev(toplu_gorevi(adresler, self._vaka, self._rapor_otomatik, self._kaydirma, self._video),
                            self)
        self._gorev.ilerleme.connect(self._ilerleme)
        self._gorev.bitti.connect(self._bitti)
        self._gorev.hata.connect(lambda hata: self._bitti([]))
        self.baslat.setEnabled(False)
        self.durdur.setEnabled(True)
        self._gorev.baslat()

    def _ilerleme(self, olay):
        sira, adim = olay
        if adim != "bitti":
            self._satir(sira, D(f"yakala.adim.{adim}"))
            self.sonuclar.scrollToItem(self.sonuclar.item(sira))

    def _bitti(self, sonuclar):
        self._gorev = None
        for sira, sonuc in enumerate(sonuclar):
            self._satir(sira, D("toplu.durum.tamam") if sonuc.cikti else D("toplu.durum.basarisiz", hata=sonuc.hata))
        for sira in range(len(sonuclar), len(self._liste.adresler)):
            self._satir(sira, D("toplu.durum.atlandi"))
        tamam = sum(s.cikti is not None for s in sonuclar)
        self.ozet.setText(D("toplu.ozet", tamam=tamam, basarisiz=len(sonuclar) - tamam,
                            toplam=len(self._liste.adresler)))
        self.ozet.show()
        self.durdur.setEnabled(False)
        self.girdi.setReadOnly(False)
        self.dosyadan.setEnabled(True)
        self._say()
        if self._kapanacak:
            self.reject()

    def _durdurup_kapat(self):
        """A running batch owns a browser and a thread: stop it and close once it has stopped (like the main window)."""
        self._kapanacak = True
        self._gorev.iptal_et()

    def closeEvent(self, olay):
        if self._gorev:
            self._durdurup_kapat()
            olay.ignore()
            return
        super().closeEvent(olay)   # QDialog: calls reject() below, which now closes

    def reject(self):  # Esc, the Close button, the title bar X
        if self._gorev:
            self._durdurup_kapat()
            return
        super().reject()
