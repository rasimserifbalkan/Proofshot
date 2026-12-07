"""Product building blocks on top of the shared theme (gelkansoft_tema, start-up instructions 5.15.5).

No colour is written here: colours come from gelkansoft_tema.etkin_belirtecler() or palette roles.
Card, primary button and heading fonts are the shared ones (gelkansoft_tema.bilesenler, theme 1.1.0).
QSS here covers only what the shared module has no component for (info strip, balloon) and is rebuilt on
every tema_degisti_sinyali, as the shared README asks. Spacing: multiples of 4 (5.15.2).
"""

from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout, QWidget)

from ..ceviri import D
from .gelkansoft_tema import etkin_belirtecler, simge, tema_degisti_sinyali
from .gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16, YARICAP_PANEL
from .gelkansoft_tema.bilesenler import BirincilDugme, Kart, alt_baslik_yazisi, baslik_yazisi
from .gelkansoft_tema.simgeler import SIMGELER_KLASORU

URUN_SIMGESI = Path(__file__).resolve().parent / "urun_simgesi.svg"
KENAR = BOSLUK_16
ARA = BOSLUK_8
GRUP = BOSLUK_16
GEZINME_SATIRI = 36


# ---------------------------------------------------------------- theme glue

def _stil_sayfasi():
    b = etkin_belirtecler()
    return f"""
QFrame[bilgi="true"] {{ background: {b.vurgu_acik}; border: none; border-radius: {YARICAP_PANEL}px; }}
QFrame[balon="true"] {{ background: {b.zemin}; border: 1px solid {b.cizgi}; border-radius: {YARICAP_PANEL}px; }}
"""


def stil_kur(uygulama):
    """Once, after gelkansoft_tema.uygula(app): component QSS, rebuilt on every theme change."""
    uygulama.setStyleSheet(_stil_sayfasi())
    tema_degisti_sinyali().connect(lambda: uygulama.setStyleSheet(_stil_sayfasi()))


def tema_secimi(uygulama, secim):
    """User override from Settings: sistem | acik | koyu. Changing the colour scheme makes the shared
    theme rebuild its palette through QStyleHints.colorSchemeChanged; the module itself is untouched."""
    sema = {"acik": Qt.ColorScheme.Light, "koyu": Qt.ColorScheme.Dark}.get(secim, Qt.ColorScheme.Unknown)
    uygulama.styleHints().setColorScheme(sema)


def simge_var(ad, dolu=False):
    return (SIMGELER_KLASORU / f"ic_fluent_{ad}_20_{'filled' if dolu else 'regular'}.svg").is_file()


class _SimgeBagi(QObject):
    """Re-runs an icon setter when the theme changes (5.16.10: a pixmap tinted for the light theme would
    stay dark on the dark theme). Parented to the widget, so Qt drops the connection with it."""

    def __init__(self, sahip, uygula):
        super().__init__(sahip)
        self._uygula = uygula
        tema_degisti_sinyali().connect(self._yenile)
        self._yenile()

    def _yenile(self):
        self._uygula()


def simge_bagla(sahip, ata, ad, boyut=20):
    """ata(QIcon) now and after every theme change."""
    return _SimgeBagi(sahip, lambda: ata(simge(ad, boyut)))


def simgeli_etiket(ad, boyut=20):
    etiket = QLabel()
    simge_bagla(etiket, lambda i: etiket.setPixmap(i.pixmap(boyut, boyut)), ad, boyut)
    return etiket


def urun_ikonu():
    """Product icon from urun_simgesi.svg (theme-independent brand colours live in that asset)."""
    cizici = QSvgRenderer(str(URUN_SIMGESI))
    ikon = QIcon()
    for boyut in (16, 20, 24, 32, 48, 64, 256):
        pixmap = QPixmap(boyut, boyut)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)
        cizici.render(p)
        p.end()
        ikon.addPixmap(pixmap)
    return ikon


# ---------------------------------------------------------------- building blocks

def _ozellik(widget, ad, deger="true"):
    widget.setProperty(ad, deger)
    return widget


def baslik(metin):
    """Heading at the shared 14 pt step (one of the three sizes, 5.15.2)."""
    etiket = QLabel(metin)
    etiket.setFont(baslik_yazisi(etiket))
    etiket.setWordWrap(True)
    return etiket


def altbaslik(metin):
    """Sub heading at the shared 11 pt step."""
    etiket = QLabel(metin)
    etiket.setFont(alt_baslik_yazisi(etiket))
    return etiket


def soluk(metin):
    """Secondary text in the faint text colour, through the palette (follows the theme)."""
    etiket = QLabel(metin)
    etiket.setWordWrap(True)
    etiket.setForegroundRole(QPalette.PlaceholderText)
    return etiket


def ayirici():
    cizgi = QFrame()
    cizgi.setFrameShape(QFrame.HLine)
    return cizgi


def kart():
    """The shared card (8 px, 16 px margins); returns (card, its vertical layout)."""
    cerceve = Kart()
    return cerceve, cerceve.duzen


def bilgi_seridi(metin):
    """Quiet info strip (accent tint) with the info icon; not a warning colour."""
    cerceve = _ozellik(QFrame(), "bilgi")
    duzen = QHBoxLayout(cerceve)
    duzen.setContentsMargins(BOSLUK_12, BOSLUK_8, BOSLUK_12, BOSLUK_8)
    duzen.setSpacing(ARA)
    etiket = QLabel(metin)
    etiket.setWordWrap(True)
    duzen.addWidget(simgeli_etiket("info"), 0, Qt.AlignTop)
    duzen.addWidget(etiket, 1)
    return cerceve


def birincil_dugme(metin):
    """The shared primary button, the one per window (5.15.3); Enter presses it."""
    dugme = BirincilDugme(metin)
    dugme.setDefault(True)
    return dugme


def baglanti_dugmesi(metin, eylem):
    """Small link (5.16.4: e.g. "Get Pro" in the licence window). A rich-text link takes the palette Link
    role (the shared theme's filled accent, readable at small size) and follows theme changes; it is
    reachable with Tab and activated with Enter. Access-key ampersands are dropped: links have none."""
    etiket = QLabel(f'<a href="#">{metin.replace("&", "")}</a>')
    etiket.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
    etiket.setFocusPolicy(Qt.StrongFocus)
    etiket.setAccessibleName(metin.replace("&", ""))
    etiket.linkActivated.connect(lambda _: eylem())
    return etiket


def gezinme_listesi(erisim_adi, genislik, ogeler):
    """Left section list (5.15.3): icon + text rows; the selected row uses the palette Highlight, which
    the shared theme sets to the accent tint, and its icon turns Filled when the shared set has one.
    `ogeler` = [(text, icon name or None)]. Row height is fixed: from padding alone it came out too
    small in dialogs and rows overlapped."""
    liste = QListWidget()
    liste.setFixedWidth(genislik)
    liste.setIconSize(QSize(20, 20))
    liste.setSpacing(2)
    liste.setFrameShape(QFrame.NoFrame)
    liste.setAccessibleName(erisim_adi)
    # Side surface ("zemin (alt)", 5.15.2) through a palette role, so it follows theme changes.
    liste.viewport().setBackgroundRole(QPalette.AlternateBase)
    adlar = []
    for metin, simge_adi in ogeler:
        oge = QListWidgetItem(metin)
        oge.setSizeHint(QSize(genislik - 8, GEZINME_SATIRI))
        liste.addItem(oge)
        adlar.append(simge_adi)

    def simgeleri_ata():
        for sira, ad in enumerate(adlar):
            if ad:
                dolu = sira == liste.currentRow() and simge_var(ad, True)
                liste.item(sira).setIcon(simge(ad, 20, dolu))

    def secimi_izle():
        # UI Automation's SelectionItem.Select (Narrator scan mode) moves the selection only; pages follow the current
        # row, so the current row follows the selection.
        secili = liste.selectedItems()
        if secili and secili[0] is not liste.currentItem():
            liste.setCurrentItem(secili[0])

    _SimgeBagi(liste, simgeleri_ata)
    liste.currentRowChanged.connect(lambda _: simgeleri_ata())
    liste.itemSelectionChanged.connect(secimi_izle)
    return liste


def bos_durum(simge_adi, metin, dugme_metni=None, eylem=None):
    """5.15.4: one large faint 48 px icon + one sentence + one button."""
    kutu = QWidget()
    duzen = QVBoxLayout(kutu)
    duzen.setSpacing(BOSLUK_12)
    duzen.addStretch(1)
    simge_kutusu = simgeli_etiket(simge_adi, 48)
    simge_kutusu.setAlignment(Qt.AlignCenter)
    simge_kutusu.setEnabled(False)  # disabled pixmap = faint, still from the theme colour
    duzen.addWidget(simge_kutusu)
    yazi = soluk(metin)
    yazi.setAlignment(Qt.AlignCenter)
    duzen.addWidget(yazi)
    if dugme_metni:
        dugme = QPushButton(dugme_metni)  # standard button: the page keeps its one primary (5.15.3)
        dugme.clicked.connect(eylem)
        satir = QHBoxLayout()
        satir.addStretch(1)
        satir.addWidget(dugme)
        satir.addStretch(1)
        duzen.addLayout(satir)
        kutu.dugme = dugme
    duzen.addStretch(2)
    return kutu


def adres_ac(anahtar):
    """Open a language dependent site address from diller/*.json (adres.*); no tracking parameter."""
    QDesktopServices.openUrl(QUrl(D(anahtar)))


class KilitliOnay(QCheckBox):
    """A Pro-locked option (5.16.2): visible, looks inactive, stays in the Tab order. Click, Space or
    Enter never ticks it; it asks for the explanation balloon instead."""

    aciklama_istendi = Signal()

    def __init__(self, metin, erisim_adi):
        super().__init__(metin)
        self.setAccessibleName(erisim_adi)
        self.setForegroundRole(QPalette.PlaceholderText)  # faint but readable, >= 3:1 (5.16.9)
        self.setCursor(Qt.PointingHandCursor)

    def nextCheckState(self):
        self.aciklama_istendi.emit()

    def keyPressEvent(self, olay):
        if olay.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.aciklama_istendi.emit()
            return
        super().keyPressEvent(olay)
