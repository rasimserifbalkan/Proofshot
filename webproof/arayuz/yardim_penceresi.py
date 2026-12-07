"""Built-in offline help (start-up instructions 5.14.6): yardim/<dil>/<konu>.md shown with
QTextBrowser (Qt renders Markdown itself; no extra dependency, no JavaScript, no CHM).
F1 opens the topic of the screen the user is on. Headings are brought down to the theme's two
heading sizes so the window keeps at most three font sizes (5.15.2)."""

from pathlib import Path

from PySide6.QtGui import QFont, QKeySequence, QShortcut, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QDialog, QHBoxLayout, QTextBrowser

from .. import URUN_ADI
from ..ceviri import D, etkin_dil
from .bilesenler import KENAR, gezinme_listesi
from .gelkansoft_tema.belirtecler import PUNTO_ALT_BASLIK, PUNTO_BASLIK

YARDIM = Path(__file__).resolve().parent.parent / "yardim"
KONULAR = ("baslarken", "vakalar", "pro", "lisans", "klavye", "gizlilik", "sorun_giderme", "sss")


def konu_metni(konu, dil):
    """Markdown of a topic; falls back to English like the UI strings do."""
    for kod in (dil, "en"):
        yol = YARDIM / kod / f"{konu}.md"
        if yol.is_file():
            return yol.read_text(encoding="utf-8")
    return ""


def markdown_goster(tarayici, metin):
    """setMarkdown + headings at 14 pt (level 1) / 11 pt (level 2+), semibold."""
    tarayici.setMarkdown(metin)
    blok = tarayici.document().begin()
    while blok.isValid():
        duzey = blok.blockFormat().headingLevel()
        if duzey:
            bicim = QTextCharFormat()
            bicim.setFontPointSize(PUNTO_BASLIK if duzey == 1 else PUNTO_ALT_BASLIK)
            bicim.setFontWeight(QFont.DemiBold)
            imlec = QTextCursor(blok)
            imlec.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            imlec.mergeCharFormat(bicim)
        blok = blok.next()


def f1_bagla(pencere, konu):
    """F1 in a dialog opens its own help topic (5.14.6, context sensitive): the main window's F1 does not reach a
    modal dialog."""
    kisayol = QShortcut(QKeySequence(QKeySequence.HelpContents), pencere)
    kisayol.activated.connect(lambda: YardimPenceresi(konu, pencere).exec())
    return kisayol


class YardimPenceresi(QDialog):
    def __init__(self, konu="baslarken", ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("yardim.baslik", urun=URUN_ADI))
        self.resize(840, 580)
        duzen = QHBoxLayout(self)
        duzen.setContentsMargins(KENAR, KENAR, KENAR, KENAR)
        self.liste = gezinme_listesi(D("yardim.konular"), 240,
                                     [(D(f"yardim.konu.{kod}"), None) for kod in KONULAR])
        self.metin = QTextBrowser()
        self.metin.setOpenExternalLinks(True)
        self.metin.setAccessibleName(D("yardim.icerik"))
        duzen.addWidget(self.liste)
        duzen.addWidget(self.metin, 1)
        self.liste.currentRowChanged.connect(
            lambda sira: markdown_goster(self.metin, konu_metni(KONULAR[sira], etkin_dil())))
        self.liste.setCurrentRow(KONULAR.index(konu) if konu in KONULAR else 0)
