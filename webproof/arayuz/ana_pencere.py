"""Main window, "main window (3+ sections)" pattern (5.15.3): menu bar, navigation on the left
(Capture / Cases / Verify) on the side surface, content on the right, status bar with the licence state.

Capture and verification run on worker threads (arayuz/yakalama_isci.py) with step progress and cancel.
Free / Pro comes only from ozellikler.py (6.6); Pro offers open only on a user action (5.16).
"""

import logging
from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, QSize, Qt, QTimeZone, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from .. import URUN_ADI, ceviri, gunluk, ozellikler, yollar
from ..cekirdek.manifest import ManifestHatasi
from ..cekirdek.vaka import GecersizAd
from ..ceviri import D
from ..sistem import tsa, vakalar
from ..sistem.tarayici import TarayiciYok
from ..sistem.yakalayici import ADIMLAR, SayfaAcilmadi, YakalamaIptal
from .ayarlar_penceresi import AyarlarPenceresi
from .bilesenler import (ARA, GRUP, KENAR, KilitliOnay, _SimgeBagi, adres_ac, altbaslik, baslik, bilgi_seridi,
                         birincil_dugme, bos_durum, gezinme_listesi, kart, simge_bagla, simgeli_etiket, soluk,
                         urun_ikonu)
from .gelkansoft_tema import ProRozeti, simge
from . import pro_sayfasi
from .hakkinda import HakkindaPenceresi
from .lisans_penceresi import LisansPenceresi, kaldirmayi_sor
from .pro_balonu import ProBalonu
from .toplu_penceresi import TopluPenceresi
from .vaka_penceresi import VakaPenceresi
from .yakalama_isci import SON_ADIMLAR, Gorev, dogrulama_gorevi, yakalama_gorevi
from .yardim_penceresi import YardimPenceresi

_log = logging.getLogger(__name__)
DESTEK = "support@gelkansoft.com"
# navigation: (code, shared icon, help topic for F1). Icons from the shared set only (5.15.5);
# better-fitting ones (camera, briefcase) are requested from the gelkansoft.com session.
BOLUMLER = (("yakala", "camera", "baslarken"), ("vakalar", "folder_open", "vakalar"),
            ("dogrula", "shield_checkmark", "baslarken"))
# 5.16.4a: one plain "Pro" item; once Pro is on it becomes "Lisans" and no offer is left
PRO_BOLUMU = ("pro", "star", "pro")
LISANS_BOLUMU = ("lisans", "key", "lisans")


class AnaPencere(QMainWindow):
    ayarlar_degisti = Signal(dict)

    def __init__(self, ayar, denetci=None):
        """denetci: the program's LisansDenetcisi (main.py); tests that never open the licence window pass none."""
        super().__init__()
        self._ayar = ayar
        self._denetci = denetci
        self._bolumler = BOLUMLER + ((LISANS_BOLUMU if ozellikler.pro_acik() else PRO_BOLUMU),)
        self.setWindowTitle(URUN_ADI)
        self.setWindowIcon(urun_ikonu())
        self.setMinimumSize(800, 560)  # usable at 800x600 (5.14.3)
        self.resize(1040, 700)

        govde = QWidget()
        yatay = QHBoxLayout(govde)
        yatay.setContentsMargins(0, 0, 0, 0)
        yatay.setSpacing(0)
        yatay.addWidget(self._gezinme())
        self.sayfalar = QStackedWidget()
        for sayfa in (self._yakala_sayfasi(), self._vakalar_sayfasi(), self._dogrula_sayfasi(), self._pro_sayfasi()):
            self.sayfalar.addWidget(sayfa)
        yatay.addWidget(self.sayfalar, 1)
        self.setCentralWidget(govde)
        self.gezinme.currentRowChanged.connect(self.sayfalar.setCurrentIndex)

        self._menuleri_kur()
        self._durum_cubugu()
        _SimgeBagi(self.vaka_listesi, self.vakalari_tazele)  # list icons follow the theme too
        self.gezinme.setCurrentRow(0)
        self.adres.setFocus()

    # ------------------------------------------------------------------ layout

    def _gezinme(self):
        panel = QWidget()
        panel.setFixedWidth(232)
        panel.setAutoFillBackground(True)
        panel.setBackgroundRole(QPalette.AlternateBase)  # "zemin (alt)": side navigation surface (5.15.2)
        duzen = QVBoxLayout(panel)
        duzen.setContentsMargins(KENAR, KENAR, 12, KENAR)
        duzen.setSpacing(ARA)
        marka = QHBoxLayout()
        simge_etiketi = QLabel()
        simge_etiketi.setPixmap(urun_ikonu().pixmap(32, 32))
        ad = QVBoxLayout()
        ad.setSpacing(0)
        ad.addWidget(altbaslik(URUN_ADI))
        ad.addWidget(soluk(D("marka.gelkansoft")))
        marka.addWidget(simge_etiketi)
        marka.addLayout(ad, 1)
        duzen.addLayout(marka)
        duzen.addSpacing(GRUP)
        self.gezinme = gezinme_listesi(D("ana.gezinme"), 200,
                                       [(D(f"bolum.{kod}"), ad) for kod, ad, _ in self._bolumler])
        duzen.addWidget(self.gezinme, 1)
        return panel

    @staticmethod
    def _sayfa():
        """Scrollable page with the standard margins; returns (outer, inner layout)."""
        ic = QWidget()
        duzen = QVBoxLayout(ic)
        duzen.setContentsMargins(24, 24, 24, 24)
        duzen.setSpacing(GRUP)
        kaydirma = QScrollArea()
        kaydirma.setWidget(ic)
        kaydirma.setWidgetResizable(True)
        kaydirma.setFrameShape(QScrollArea.NoFrame)
        return kaydirma, duzen

    @staticmethod
    def _ust_yazi(baslik_metni, aciklama):
        ust = QVBoxLayout()
        ust.setSpacing(4)
        ust.addWidget(baslik(baslik_metni))
        ust.addWidget(soluk(aciklama))
        return ust

    def _yakala_sayfasi(self):
        sayfa, duzen = self._sayfa()
        duzen.addLayout(self._ust_yazi(D("yakala.baslik"), D("yakala.aciklama", urun=URUN_ADI)))
        duzen.addWidget(bilgi_seridi(D("yakala.bilgi", urun=URUN_ADI)))

        sayfa_karti, ic = kart()
        ic.addWidget(altbaslik(D("yakala.sayfa")))
        etiket = QLabel(D("yakala.adres"))
        self.adres = QLineEdit()
        self.adres.setPlaceholderText(D("yakala.adres_ipucu"))
        self.adres.setClearButtonEnabled(True)
        etiket.setBuddy(self.adres)
        # The primary action sits next to the address: visible without scrolling at 800x600 (5.14.3).
        self.yakala = birincil_dugme(D("yakala.dugme"))
        self.yakala.clicked.connect(self._yakala_baslat)
        self.adres.returnPressed.connect(self.yakala.click)  # no-op while disabled
        self.adres.textChanged.connect(lambda _: self._yakala_durumu())
        ic.addWidget(etiket)
        satir = QHBoxLayout()
        satir.addWidget(self.adres, 1)
        satir.addWidget(self.yakala)
        ic.addLayout(satir)
        vaka_etiketi = QLabel(D("yakala.vaka"))
        self.vaka_secimi = QComboBox()
        self.vaka_secimi.setAccessibleName(D("yakala.vaka_erisim"))
        vaka_etiketi.setBuddy(self.vaka_secimi)
        ic.addWidget(vaka_etiketi)
        satir = QHBoxLayout()
        satir.addWidget(self.vaka_secimi, 1)
        self.toplu = self._pro_dugmesi(ozellikler.TOPLU, D("yakala.toplu"), self._toplu_ac)
        satir.addWidget(self.toplu)
        if self._kilitli(ozellikler.TOPLU):
            satir.addWidget(ProRozeti())
        ic.addLayout(satir)
        duzen.addWidget(sayfa_karti)

        self.ilerleme_karti, ic = kart()
        self.adim_etiketi = altbaslik("")
        self.ilerleme_cubugu = QProgressBar()
        self.ilerleme_cubugu.setRange(0, len(ADIMLAR) + len(SON_ADIMLAR))
        self.ilerleme_cubugu.setAccessibleName(D("yakala.ilerleme"))
        self.durdur = QPushButton(D("yakala.durdur"))
        self.durdur.clicked.connect(lambda: self._gorev and self._gorev.iptal_et())
        satir = QHBoxLayout()
        satir.addWidget(self.ilerleme_cubugu, 1)
        satir.addWidget(self.durdur)
        ic.addWidget(self.adim_etiketi)
        ic.addLayout(satir)
        self.video_uyarisi = soluk("")   # before recording: keep the browser window up; during: paused
        self.video_uyarisi.setWordWrap(True)
        self.video_uyarisi.hide()
        ic.addWidget(self.video_uyarisi)
        self.ilerleme_karti.hide()
        duzen.addWidget(self.ilerleme_karti)

        self.sonuc_karti, ic = kart()
        self.sonuc_basligi = altbaslik("")
        self.sonuc_metni = soluk("")
        self.sonuc_metni.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.sonuc_klasoru = None
        klasor_ac = QPushButton(D("yakala.klasor_ac"))
        klasor_ac.clicked.connect(lambda: self.sonuc_klasoru and self._klasor_ac(self.sonuc_klasoru))
        ic.addWidget(self.sonuc_basligi)
        ic.addWidget(self.sonuc_metni)
        # 5.16.13: the moment a free user sees what Pro adds is right after a capture; offered only on click (5.16.2).
        # _kilitli() is true only for Pro features that work in code.
        self.sonuc_teklifleri = []
        for kod, anahtar in (("zaman_damgasi", "yakala.sonuc_damga_ekle"), ("rapor", "yakala.sonuc_rapor")):
            ozellik = ozellikler.HEPSI[kod]
            if not self._kilitli(ozellik):
                continue
            metin = D(anahtar)
            kontrol = KilitliOnay(metin, D("pro.kilitli_erisim", ozellik=metin))
            kontrol.aciklama_istendi.connect(lambda o=ozellik, k=kontrol: self._balon(o, k))
            teklif = QHBoxLayout()
            teklif.addWidget(kontrol, 1)
            teklif.addWidget(ProRozeti(), 0, Qt.AlignVCenter | Qt.AlignRight)
            ic.addLayout(teklif)
            self.sonuc_teklifleri.append(kontrol)
        self.sonuc_raporu = None
        self.rapor_ac = QPushButton(D("yakala.rapor_ac"))
        self.rapor_ac.clicked.connect(
            lambda: self.sonuc_raporu and QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.sonuc_raporu))))
        self.rapor_ac.hide()
        satir = QHBoxLayout()
        satir.addWidget(self.rapor_ac)
        satir.addWidget(klasor_ac)
        satir.addStretch(1)
        ic.addLayout(satir)
        self.sonuc_karti.hide()
        duzen.addWidget(self.sonuc_karti)
        self._gorev = None
        self._dogrulama = None
        self._video = None
        self._kapanacak = False
        self._cikis_sebebi = "pencere_kapatma"  # X / Alt+F4 unless the File menu says otherwise

        icerik_karti, ic = kart()
        ic.addWidget(altbaslik(D("yakala.icerik")))
        ic.addWidget(soluk(D("yakala.icerik_aciklama")))
        self.secenekler = {}
        for ozellik in ozellikler.YAKALAMA:
            ic.addLayout(self._ozellik_satiri(ozellik))
        duzen.addWidget(icerik_karti)
        duzen.addStretch(1)
        return sayfa

    @staticmethod
    def _kilitli(ozellik):
        # Only a Pro feature that works in code is offered as Pro; one still in preparation is shown as such,
        # with no badge and no offer ([M]: a feature not in the code is not sold as Pro).
        return ozellik.pro and ozellik.hazir and not ozellikler.pro_acik()

    def _balon(self, ozellik, kontrol):
        ad = D(f"ozellik.{ozellik.kod}.ad")
        ProBalonu(ad, D(f"ozellik.{ozellik.kod}.fayda"), self.pro_sayfasini_ac, ust=self).goster(kontrol)

    def _ozellik_satiri(self, ozellik):
        """One row: option control + description + right-aligned state (Pro badges on one vertical line,
        5.16.10). Locked Pro: focusable KilitliOnay that opens the balloon (5.16.2)."""
        satir = QHBoxLayout()
        satir.setSpacing(12)
        ad = D(f"ozellik.{ozellik.kod}.ad")
        metin = QVBoxLayout()
        metin.setSpacing(0)
        if self._kilitli(ozellik):
            kontrol = KilitliOnay(ad, D("pro.kilitli_erisim", ozellik=ad))
            kontrol.aciklama_istendi.connect(lambda o=ozellik, k=kontrol: self._balon(o, k))
            durum = ProRozeti()
        else:
            kontrol = QCheckBox(ad)
            kontrol.setChecked(not ozellik.pro or ozellik.hazir)
            kontrol.setEnabled(False)  # always in the package, except the per-capture choice below
            durum = soluk(D("yakala.dahil") if not ozellik.pro
                          else D("yakala.pro_dahil") if ozellik.hazir else D("yakala.hazirlaniyor"))
            if ozellik.kod in ("kaydirarak", "video") and ozellikler.kullanilabilir(ozellik.kod):
                kontrol.setChecked(False)   # slow (long feeds) or CPU-heavy (video): chosen per capture
                kontrol.setEnabled(True)
                durum = soluk(D("yakala.pro_istege_bagli"))
        self.secenekler[ozellik.kod] = kontrol
        metin.addWidget(kontrol)
        aciklama = soluk(D(f"ozellik.{ozellik.kod}.aciklama"))
        aciklama.setIndent(24)  # under the check box text
        metin.addWidget(aciklama)
        satir.addLayout(metin, 1)
        satir.addWidget(durum, 0, Qt.AlignVCenter | Qt.AlignRight)
        return satir

    def _pro_dugmesi(self, ozellik, metin, eylem=None):
        dugme = QPushButton(metin)
        if self._kilitli(ozellik):
            # Visible, looks inactive, keeps its Tab stop; activating it explains Pro (5.16.2).
            dugme.setForegroundRole(QPalette.PlaceholderText)
            dugme.setAccessibleName(D("pro.kilitli_erisim", ozellik=D(f"ozellik.{ozellik.kod}.ad")))
            dugme.clicked.connect(lambda: self._balon(ozellik, dugme))
        else:
            dugme.setEnabled(ozellikler.kullanilabilir(ozellik.kod))
            if eylem is not None:
                dugme.clicked.connect(eylem)
            if not ozellik.hazir:
                dugme.setToolTip(D("yakala.hazirlaniyor"))
        return dugme

    def _vakalar_sayfasi(self):
        sayfa, duzen = self._sayfa()
        ust = QHBoxLayout()
        ust.addLayout(self._ust_yazi(D("vakalar.baslik"), D("vakalar.aciklama")), 1)
        klasor = QPushButton(D("vakalar.klasor"))
        simge_bagla(klasor, klasor.setIcon, "folder_open")
        klasor.clicked.connect(self._vaka_klasorunu_ac)
        self.yeni_vaka = birincil_dugme(D("vakalar.yeni"))
        self.yeni_vaka.clicked.connect(self.yeni_vaka_olustur)
        ust.addWidget(klasor, 0, Qt.AlignTop)
        ust.addWidget(self.yeni_vaka, 0, Qt.AlignTop)
        duzen.addLayout(ust)
        self.vaka_listesi = QListWidget()
        self.vaka_listesi.setIconSize(QSize(20, 20))
        self.vaka_listesi.setSpacing(2)
        self.vaka_listesi.setAccessibleName(D("vakalar.liste"))
        self.vaka_listesi.itemActivated.connect(lambda oge: self._klasor_ac(oge.data(Qt.UserRole)))
        self.vaka_bos = bos_durum("folder_open", D("vakalar.bos"), D("vakalar.bos_dugme"), self.yeni_vaka_olustur)
        self.vaka_yigini = QStackedWidget()
        self.vaka_yigini.addWidget(self.vaka_bos)
        self.vaka_yigini.addWidget(self.vaka_listesi)
        duzen.addWidget(self.vaka_yigini, 1)
        return sayfa

    def _dogrula_sayfasi(self):
        sayfa, duzen = self._sayfa()
        duzen.addLayout(self._ust_yazi(D("dogrula.baslik"), D("dogrula.aciklama", urun=URUN_ADI)))
        adimlar, ic = kart()
        ic.addWidget(altbaslik(D("dogrula.neler")))
        for kod, simge_adi in (("ozet", "search"), ("damga", "clock"), ("sonuc", "checkmark_circle")):
            satir = QHBoxLayout()
            satir.addWidget(simgeli_etiket(simge_adi), 0, Qt.AlignTop)
            satir.addWidget(soluk(D(f"dogrula.adim.{kod}")), 1)
            ic.addLayout(satir)
        duzen.addWidget(adimlar)
        alt = QHBoxLayout()
        alt.addStretch(1)
        self.dogrula = birincil_dugme(D("dogrula.dugme"))
        self.dogrula.clicked.connect(self._dogrula_baslat)
        alt.addWidget(self.dogrula)
        duzen.addLayout(alt)
        self.dogrula_karti, ic = kart()
        self.dogrula_basligi = altbaslik("")
        self.dogrula_sonucu = QListWidget()
        self.dogrula_sonucu.setAccessibleName(D("dogrula.sonuc_erisim"))
        self.dogrula_sonucu.setMinimumHeight(160)
        ic.addWidget(self.dogrula_basligi)
        ic.addWidget(self.dogrula_sonucu)
        self.dogrula_karti.hide()
        duzen.addWidget(self.dogrula_karti)
        duzen.addStretch(1)
        return sayfa

    def _pro_sayfasi(self):
        """5.16.4a: the Pro page (free) or the Lisans page (Pro); opened only from the navigation."""
        sayfa, duzen = self._sayfa()
        if ozellikler.pro_acik():
            self.lisans_kaldir = pro_sayfasi.lisans_doldur(duzen, self._lisans_ac, self._lisansi_kaldir)
        else:
            self.pro_al = pro_sayfasi.pro_doldur(duzen, lambda: adres_ac("adres.pro_al"), self._lisans_ac)
        return sayfa

    def pro_sayfasini_ac(self):
        """The one place that answers "what is in Pro?" (5.16.4a); only ever on a user action."""
        self.pencereyi_goster()
        self.gezinme.setCurrentRow(len(BOLUMLER))

    def _lisansi_kaldir(self):
        """The licence window's own question and worker; the window is rebuilt when the state changes (main.py)."""
        kaldirmayi_sor(self, self._denetci)

    def _durum_cubugu(self):
        cubuk = self.statusBar()
        cubuk.showMessage(D("ana.hazir"))
        sonuc = ozellikler.lisans_durumu()
        kod = sonuc.durum.value if sonuc else "ucretsiz"
        self.lisans_durumu = QPushButton(D(f"durum.{kod}"))
        simge_bagla(self.lisans_durumu, self.lisans_durumu.setIcon, "key")
        self.lisans_durumu.setFlat(True)
        self.lisans_durumu.setCursor(Qt.PointingHandCursor)
        self.lisans_durumu.setToolTip(D("durum.lisans_ipucu"))
        self.lisans_durumu.clicked.connect(self._lisans_durumu_tiklandi)
        cubuk.addPermanentWidget(self.lisans_durumu)

    def _lisans_durumu_tiklandi(self):
        """Free: the small balloon (5.16.4, "Free" label in the status bar); Pro: the licence window."""
        if ozellikler.pro_acik():
            self._lisans_ac()
            return
        ProBalonu(D("pro.genel_baslik", urun=URUN_ADI), D("pro.genel_fayda"), self.pro_sayfasini_ac,
                  self._lisans_ac, self).goster(self.lisans_durumu)

    # ------------------------------------------------------------------ menus (5.14.1)

    def _eylem(self, menu, metin, isleyici, kisayol=None, etkin=True):
        eylem = QAction(metin, self)
        if kisayol is not None:
            eylem.setShortcut(QKeySequence(kisayol))
        eylem.setEnabled(etkin)
        eylem.triggered.connect(isleyici)
        menu.addAction(eylem)
        return eylem

    def _menuleri_kur(self):
        dosya = self.menuBar().addMenu(D("menu.dosya"))
        self._eylem(dosya, D("menu.yeni_yakalama"), self._yakalamaya_git, "Ctrl+L")
        self._eylem(dosya, D("menu.yeni_vaka"), self.yeni_vaka_olustur, QKeySequence.New)
        self._eylem(dosya, D("menu.vaka_klasoru"), self._vaka_klasorunu_ac)
        dosya.addSeparator()
        self._eylem(dosya, D("menu.cikis"), self._menuden_cik)

        araclar = self.menuBar().addMenu(D("menu.araclar"))
        self._eylem(araclar, D("menu.dogrula"), lambda: self.gezinme.setCurrentRow(2))
        # Locked Pro command: shown inactive with "(Pro)" in its text (5.14.1)
        self._eylem(araclar, D("menu.toplu"), self._toplu_ac, etkin=ozellikler.kullanilabilir("toplu"))
        araclar.addSeparator()
        self._eylem(araclar, D("menu.ayarlar"), self._ayarlari_ac, "Ctrl+,")

        yardim = self.menuBar().addMenu(D("menu.yardim"))
        self._eylem(yardim, D("menu.kilavuz"), self.yardimi_ac, QKeySequence.HelpContents)
        self._eylem(yardim, D("menu.sss"), lambda: self.yardimi_ac("sss"))
        yardim.addSeparator()
        self._eylem(yardim, D("menu.lisans"), self._lisans_ac)
        if not ozellikler.pro_acik():
            self._eylem(yardim, D("menu.pro_al"), lambda: adres_ac("adres.pro_al"))
        yardim.addSeparator()
        self._eylem(yardim, D("menu.gunluk"), self._gunluk_klasorunu_ac)
        self._eylem(yardim, D("menu.destek"), lambda: QDesktopServices.openUrl(QUrl(f"mailto:{DESTEK}")))
        yardim.addSeparator()
        self._eylem(yardim, D("menu.hakkinda", urun=URUN_ADI), lambda: HakkindaPenceresi(self).exec())

    # ------------------------------------------------------------------ actions

    def _yakalamaya_git(self):
        self.gezinme.setCurrentRow(0)
        self.adres.setFocus()
        self.adres.selectAll()

    def yardimi_ac(self, konu=None):
        """F1: the topic of the open section (5.14.6)."""
        if not isinstance(konu, str):
            konu = self._bolumler[max(0, self.gezinme.currentRow())][2]
        YardimPenceresi(konu, self).exec()

    def vaka_koku(self):
        return Path(self._ayar["vaka_koku"] or yollar.varsayilan_vaka_koku())

    def vakalari_tazele(self):
        liste = vakalar.listele(self.vaka_koku())
        secili = self.vaka_secimi.currentData()
        self.vaka_listesi.clear()
        self.vaka_secimi.clear()
        for v in liste:
            oge = QListWidgetItem(simge("folder_open"), f"{v.ad}\n{v.olusturma[:10]}")
            oge.setData(Qt.UserRole, str(v.yol))
            oge.setSizeHint(QSize(0, 48))
            self.vaka_listesi.addItem(oge)
            self.vaka_secimi.addItem(v.ad, str(v.yol))
        if not liste:
            self.vaka_secimi.addItem(D("yakala.vaka_yok"))
        self.vaka_secimi.setEnabled(bool(liste) and getattr(self, "_gorev", None) is None)
        if secili:
            self.vaka_secimi.setCurrentIndex(max(0, self.vaka_secimi.findData(secili)))
        self.vaka_yigini.setCurrentWidget(self.vaka_listesi if liste else self.vaka_bos)
        self._yakala_durumu()

    # ------------------------------------------------------------------ capture / verify

    def _yakala_durumu(self):
        hazir = (ozellikler.kullanilabilir("ekran_goruntusu") and bool(self.adres.text().strip())
                 and bool(self.vaka_secimi.currentData()) and self._gorev is None)
        self.yakala.setEnabled(hazir)

    def _mesgul(self, mesgul):
        for w in (self.adres, self.yeni_vaka, self.dogrula):
            w.setEnabled(not mesgul)
        self.vaka_secimi.setEnabled(not mesgul and self.vaka_secimi.currentData() is not None)
        self.ilerleme_karti.setVisible(mesgul)
        self._yakala_durumu()

    def closeEvent(self, olay):
        """A running task owns a browser and a thread: cancel it and close once it has stopped."""
        if self._gorev or self._dogrulama:
            self._kapanacak = True
            if self._gorev:
                self._gorev.iptal_et()
            self.statusBar().showMessage(D("yakala.kapaniyor"))
            olay.ignore()
            return
        gunluk.cikis(self._cikis_sebebi)  # the only window: closing it ends the program (5.6)
        self._cikis_sebebi = "pencere_kapatma"
        super().closeEvent(olay)

    def pencereyi_goster(self):
        """A second launch asks the running copy to come to the front (main.py single instance)."""
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _menuden_cik(self):
        self._cikis_sebebi = "pencere_menusu"
        self.close()

    def _gorev_bitti(self):
        """Common end of every task; returns True when the window is closing instead."""
        if self._kapanacak and not (self._gorev or self._dogrulama):
            self.close()
            return True
        return False

    def _yakala_baslat(self):
        adres = self.adres.text().strip()
        if not adres.lower().startswith(("http://", "https://")):
            QMessageBox.warning(self, URUN_ADI, D("yakala.hata.adres"))
            return
        self.sonuc_karti.hide()
        video = self._video_kaydedici()
        self.video_uyarisi.setText(D("yakala.video_uyari") if video else "")
        self.video_uyarisi.setVisible(video is not None)
        self._gorev = Gorev(yakalama_gorevi(adres, self.vaka_secimi.currentData(), self._ayar["rapor_otomatik"],
                                            self._kaydirma(), video), self)
        self._gorev.ilerleme.connect(self._adim)
        self._gorev.bitti.connect(self._yakalama_bitti)
        self._gorev.hata.connect(self._yakalama_hatasi)
        self._mesgul(True)
        self._adim("tarayici")  # at once; the worker repeats it when the browser really starts
        self._gorev.baslat()

    def _adim(self, kod):
        sira = ADIMLAR.index(kod) if kod in ADIMLAR else len(ADIMLAR) + SON_ADIMLAR.index(kod)
        self.ilerleme_cubugu.setValue(sira)
        self.adim_etiketi.setText(D(f"yakala.adim.{kod}"))
        self.statusBar().showMessage(D(f"yakala.adim.{kod}"))

    def _yakalama_bitti(self, cikti):
        yakalama, damgalar = cikti.yakalama, cikti.damgalar
        self._gorev = None
        if self._gorev_bitti():
            return
        self._mesgul(False)
        self.sonuc_klasoru = yakalama.klasor
        self.sonuc_basligi.setText(D("yakala.bitti", klasor=yakalama.klasor.name))
        satirlar = [D("yakala.ozet", ozet=yakalama.manifest_ozeti)]
        if yakalama.meta.get("yukleme_bitisi") == "ust_sinir":
            satirlar.append(D("yakala.ust_sinir", saniye=yakalama.meta["ust_sinir_s"]))
        satirlar += [self._damga_satiri(d) for d in damgalar]
        if damgalar:
            satirlar.append(D("damga.iptal_notu"))
        if cikti.rapor_hatasi:
            satirlar.append(D("yakala.rapor_hatasi"))
        self.sonuc_raporu = cikti.rapor
        self.rapor_ac.setVisible(cikti.rapor is not None)
        self.sonuc_metni.setText("\n".join(satirlar))
        self.sonuc_karti.show()
        self.statusBar().showMessage(D("yakala.bitti", klasor=yakalama.klasor.name), 8000)

    @staticmethod
    def _damga_satiri(d, dogrulama=False):
        if not d.gecerli:
            durum = D("damga.durum.bozuk" if dogrulama else "damga.durum.alinamadi")
            return D("damga.satir", tsa=tsa.ad(d.tsa), durum=durum)
        # TSA time in UTC with seconds, digits in the program language (evidence times: .claude/rules/delil.md)
        zaman = QLocale(ceviri.etkin_dil()).toString(
            QDateTime.fromSecsSinceEpoch(int(d.zaman.timestamp()), QTimeZone.utc()), "yyyy-MM-dd HH:mm:ss")
        return D("damga.satir_zamanli", tsa=tsa.ad(d.tsa), durum=D(f"damga.durum.{d.zincir}"), zaman=zaman)

    def _yakalama_hatasi(self, hata):
        self._gorev = None
        if not isinstance(hata, YakalamaIptal):
            _log.error("capture failed: %s", type(hata).__name__)  # never the address (.claude/rules/delil.md)
        if self._gorev_bitti():
            return
        self._mesgul(False)
        silindi = getattr(hata, "yarim_silindi", False)   # the engine removed the unfinished capture folder
        if isinstance(hata, YakalamaIptal):
            self.statusBar().showMessage(D("yakala.iptal_edildi" if silindi else "yakala.iptal_edildi_kaldi"), 8000)
            return
        if isinstance(hata, SayfaAcilmadi):
            QMessageBox.warning(self, URUN_ADI, D("yakala.hata.acilamadi", kod=hata.kod))
            return
        anahtar = ("yakala.hata.tarayici_yok" if isinstance(hata, TarayiciYok)
                   else "yakala.hata.genel" if silindi else "yakala.hata.genel_kaldi")
        QMessageBox.warning(self, URUN_ADI, D(anahtar))

    def _dogrula_baslat(self):
        klasor = QFileDialog.getExistingDirectory(self, D("dogrula.sec_baslik"), str(self.vaka_koku()))
        if not klasor:
            return
        self._dogrulama = Gorev(dogrulama_gorevi(Path(klasor)), self)
        self._dogrulama.bitti.connect(self._dogrulama_bitti)
        self._dogrulama.hata.connect(self._dogrulama_hatasi)
        self.dogrula.setEnabled(False)
        self._dogrulama.baslat()

    def _dogrulama_bitti(self, sonuc):
        _, farklar, _, damgalar = sonuc
        self._dogrulama = None
        if self._gorev_bitti():
            return
        self.dogrula.setEnabled(True)
        bozuk = [f for f in farklar if f.durum != "ayni"]
        self.dogrula_basligi.setText(D("dogrula.butun", sayi=len(farklar)) if not bozuk
                                     else D("dogrula.bozuk", sayi=len(bozuk)))
        self.dogrula_sonucu.clear()
        for f in farklar:
            self.dogrula_sonucu.addItem(D(f"dogrula.dosya.{f.durum}", yol=f.yol))
        for d in damgalar:
            self.dogrula_sonucu.addItem(self._damga_satiri(d, dogrulama=True))
        self.dogrula_sonucu.addItem(D("damga.iptal_notu") if damgalar else D("dogrula.damga_yok"))
        self.dogrula_karti.show()

    def _dogrulama_hatasi(self, hata):
        self._dogrulama = None
        anahtar = ("dogrula.manifest_yok" if isinstance(hata, FileNotFoundError)
                   else "dogrula.manifest_bozuk" if isinstance(hata, ManifestHatasi) else "dogrula.hata")
        if anahtar == "dogrula.hata":
            _log.error("verification failed: %s", type(hata).__name__)
        if self._gorev_bitti():
            return
        self.dogrula.setEnabled(True)
        self.dogrula_basligi.setText(D(anahtar))
        self.dogrula_sonucu.clear()
        self.dogrula_karti.show()

    def vaka_olustur(self, ad):
        """Create a case and select it; False (and a plain message) if it could not be created."""
        try:
            yeni = vakalar.olustur(self.vaka_koku(), ad)
        except GecersizAd:
            QMessageBox.warning(self, URUN_ADI, D("vaka.ad_uygun_degil"))
            return False
        except OSError as hata:
            _log.error("case folder could not be created: %s", type(hata).__name__)
            QMessageBox.warning(self, URUN_ADI, D("vaka.olusturulamadi"))
            return False
        self.vakalari_tazele()
        self.vaka_secimi.setCurrentIndex(max(0, self.vaka_secimi.findData(str(yeni.yol))))
        self.statusBar().showMessage(D("vaka.olusturuldu", ad=yeni.ad), 5000)
        return True

    def yeni_vaka_olustur(self):
        pencere = VakaPenceresi(self)
        if pencere.exec():
            self.vaka_olustur(pencere.vaka_adi())

    def _klasor_ac(self, yol):
        Path(yol).mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(yol)))

    def _vaka_klasorunu_ac(self):
        self._klasor_ac(self.vaka_koku())

    def _gunluk_klasorunu_ac(self):
        self._klasor_ac(yollar.gunluk_dizini())

    def _video_kaydedici(self):
        """The recorder when video is chosen for this capture (Pro), else None. Lives on the UI thread."""
        kontrol = self.secenekler.get("video")
        if not (ozellikler.kullanilabilir("video") and kontrol is not None and kontrol.isChecked()):
            return None
        if self._video is None:
            from .video_kaydedici import VideoKaydedici   # Qt Multimedia loads only when video is used
            self._video = VideoKaydedici(self)
            self._video.duraksadi.connect(self._video_duraksadi)
        return self._video

    def _video_duraksadi(self):
        """D4v-2: a minimised or hidden browser window gives no frames and no error: say it at once."""
        self.video_uyarisi.setText(D("yakala.video_duraksadi"))
        self.statusBar().showMessage(D("yakala.video_duraksadi"), 8000)

    def _kaydirma(self):
        """(screens, seconds) when scrolling capture is chosen for this capture, else None; the settings are clamped
        to the manager's limits (500 screens, 15 minutes)."""
        kontrol = self.secenekler.get("kaydirarak")
        if not (ozellikler.kullanilabilir("kaydirarak") and kontrol is not None and kontrol.isChecked()):
            return None
        ekran = max(1, min(int(self._ayar["kaydirma_ekran"]), 500))
        return ekran, max(1, min(int(self._ayar["kaydirma_dk"]), 15)) * 60

    def _toplu_ac(self):
        """Pro batch capture into the case chosen on the Capture page."""
        vaka = self.vaka_secimi.currentData()
        if not vaka:
            QMessageBox.information(self, URUN_ADI, D("toplu.vaka_yok"))
            return
        TopluPenceresi(vaka, self._ayar["rapor_otomatik"], self, self._kaydirma(), self._video_kaydedici()).exec()
        self.vakalari_tazele()

    def _lisans_ac(self):
        self.lisansi_ac()

    def lisansi_ac(self, anahtar=""):
        """The licence window; `anahtar` comes from the activation link and only fills the field (5.16.5)."""
        self.pencereyi_goster()
        acik = self.findChild(LisansPenceresi)
        if acik is not None and acik.isVisible():  # a second link while the window is open: fill that one
            if anahtar:
                acik.girdi.setPlainText(anahtar)
            acik.raise_()
            acik.activateWindow()
            return
        pencere = LisansPenceresi(self._denetci, self, anahtar)
        pencere.setAttribute(Qt.WA_DeleteOnClose)  # it listens to the controller: never leave closed ones behind
        pencere.exec()

    def yeniden_kurulabilir(self):
        """Safe to rebuild this window now: no capture or verification running and no dialog open."""
        return not (self._gorev or self._dogrulama or QApplication.activeModalWidget())

    def _ayarlari_ac(self):
        pencere = AyarlarPenceresi(self._ayar, self)
        pencere.degisti.connect(self.ayarlar_degisti.emit)  # theme / folder: at once
        pencere.exec()
        self.ayarlar_degisti.emit(pencere.sonuc())  # language: on close
