"""Keyboard, F1 and accessible names (start-up instructions 5.14: full keyboard, context sensitive F1, 5.16.9 names).

The keyboard tour is checked on the focus chain itself, not with real key presses: pressing keys needs an active
window, which would take the focus away from the user's own screen. Every visible, enabled control a mouse can use
must also take focus with Tab and be named for a screen reader.
"""

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox,  # noqa: E402
                               QLabel, QLineEdit, QPlainTextEdit, QTextBrowser, QWidget)

from webproof import ceviri, ozellikler  # noqa: E402
from webproof.lisans_istemcisi.lisans import Durum, Sonuc  # noqa: E402
from webproof.sistem import ayarlar, vakalar  # noqa: E402

ETKILESIMLI = (QAbstractButton, QLineEdit, QComboBox, QAbstractItemView, QAbstractSpinBox, QPlainTextEdit, QTextBrowser)


@pytest.fixture(scope="module")
def uygulama():
    uyg = QApplication.instance() or QApplication([])
    from webproof.arayuz import bilesenler
    from webproof.arayuz.gelkansoft_tema import uygula
    uygula(uyg)
    bilesenler.stil_kur(uyg)
    return uyg


def _durum(d):
    ozellikler.durumu_tazele(Sonuc(d, 0, koltuk=3 if d is Durum.PRO else 0))


def _denetimler(kok):
    """Visible, enabled controls a mouse can use: the classic ones plus rich-text links (bilesenler.baglanti_dugmesi)."""
    # Parts inside a Qt control are left out: the line edit's clear button (Ctrl+A, Delete do the same by keyboard),
    # the combo box's and spin box's own inner widgets.
    bulunan = [w for w in kok.findChildren(QWidget) if isinstance(w, ETKILESIMLI) and w.isVisibleTo(kok)
               and w.isEnabled() and not isinstance(w.parent(), (QComboBox, QAbstractSpinBox, QLineEdit))]
    bulunan += [e for e in kok.findChildren(QLabel) if e.isVisibleTo(kok) and "<a " in e.text()]
    return bulunan


def _adi(w):
    """What a screen reader says: the accessible name, the control's own text, or the text of the label buddied to it."""
    if w.accessibleName().strip():
        return w.accessibleName()
    if isinstance(w, QAbstractButton) and w.text().replace("&", "").strip():
        return w.text()
    arkadas = [e for e in w.window().findChildren(QLabel) if e.buddy() is w and e.text().strip()]
    return arkadas[0].text() if arkadas else ""


def _pencereler(tmp_path):
    """Every window of the program, built as the user meets it (free edition and Pro)."""
    from webproof.arayuz.ana_pencere import AnaPencere
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi
    from webproof.arayuz.hakkinda import HakkindaPenceresi
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi
    from webproof.arayuz.toplu_penceresi import TopluPenceresi
    from webproof.sistem.lisans_deposu import LisansDeposu

    vaka = vakalar.olustur(tmp_path, "Dava 1")
    ayar = {**ayarlar.VARSAYILAN, "vaka_koku": str(tmp_path)}
    denetci = LisansDenetcisi(LisansDeposu(tmp_path / "lisans.json"))
    for durum in (Durum.UCRETSIZ, Durum.PRO):
        _durum(durum)
        ana = AnaPencere(ayar, denetci)
        ana.move(-4000, -4000)
        ana.show()
        ana.vakalari_tazele()
        ana.adres.setText("https://example.com/")
        for sira in range(ana.gezinme.count()):
            ana.gezinme.setCurrentRow(sira)
            yield f"{durum.value}/ana/{sira}", ana.sayfalar.currentWidget(), ana
        for ad, pencere in (("ayarlar", AyarlarPenceresi(ayar, ana)), ("lisans", LisansPenceresi(denetci, ana)),
                            ("hakkinda", HakkindaPenceresi(ana)), ("toplu", TopluPenceresi(vaka.yol, True, ana))):
            pencere.move(-4000, -4000)
            pencere.show()
            yield f"{durum.value}/{ad}", pencere, pencere
            pencere.close()
        ana.close()
    _durum(Durum.UCRETSIZ)


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_her_denetim_klavyeyle_ulasilir_ve_adli(uygulama, tmp_path, dil):
    """No mouse-only control: each one takes focus with Tab (5.14 full keyboard) and has a name (5.16.9)."""
    ceviri.yukle(dil)
    sorunlar = []
    for yer, kok, _ in _pencereler(tmp_path):
        for w in _denetimler(kok):
            etiket = f"{yer}: {type(w).__name__} {w.objectName() or _adi(w)[:30]!r}"
            if not (w.focusPolicy() & Qt.TabFocus):
                sorunlar.append("no Tab focus: " + etiket)
            if not _adi(w).strip():
                sorunlar.append("no name: " + etiket)
    assert sorunlar == [], "\n".join(sorunlar)


def test_ekran_okuyucu_secimi_sayfayi_degistirir(uygulama, tmp_path):
    """UI Automation's SelectionItem.Select (Narrator scan mode) reaches Qt as the cell's Toggle action, which moves the
    selection only. The page follows the current row, so the current row must follow the selection (found on the
    installed 1.0.0: "License" highlighted, the Capture page still shown)."""
    from PySide6.QtGui import QAccessible, QAccessibleActionInterface

    from webproof.arayuz import yardim_penceresi as yp
    from webproof.arayuz.ana_pencere import AnaPencere
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.sistem.lisans_deposu import LisansDeposu

    ceviri.yukle("en")
    _durum(Durum.UCRETSIZ)
    ayar = {**ayarlar.VARSAYILAN, "vaka_koku": str(tmp_path)}
    ana = AnaPencere(ayar, LisansDenetcisi(LisansDeposu(tmp_path / "lisans.json")))
    ayar_penceresi = AyarlarPenceresi(ayar, ana)
    yardim = yp.YardimPenceresi("baslarken", ana)
    for pencere in (ana, ayar_penceresi, yardim):
        pencere.move(-4000, -4000)
        pencere.show()

    def gosterilen_konu():
        ornek = yp.QTextBrowser()
        for sira, kod in enumerate(yp.KONULAR):
            yp.markdown_goster(ornek, yp.konu_metni(kod, yp.etkin_dil()))
            if ornek.toPlainText() == yardim.metin.toPlainText():
                return sira

    for liste, gosterilen in ((ana.gezinme, ana.sayfalar.currentIndex),
                              (ayar_penceresi.bolumler, ayar_penceresi.sayfalar.currentIndex),
                              (yardim.liste, gosterilen_konu)):
        erisim = QAccessible.queryAccessibleInterface(liste)
        for sira in reversed(range(liste.count())):
            erisim.child(sira).actionInterface().doAction(QAccessibleActionInterface.toggleAction())
            assert (liste.currentRow(), gosterilen()) == (sira, sira), liste.accessibleName()
    for pencere in (yardim, ayar_penceresi, ana):
        pencere.close()


def test_f1_her_yerde_kendi_konusunu_acar(uygulama, tmp_path, monkeypatch):
    """F1 is context sensitive (5.14.6): each navigation page and each dialog opens its own topic, and the topic exists
    in both languages."""
    from webproof.arayuz import ana_pencere, yardim_penceresi

    acilan = []

    class Kayit:
        def __init__(self, konu, ust=None):
            acilan.append(konu)

        def exec(self):
            return 0

    monkeypatch.setattr(ana_pencere, "YardimPenceresi", Kayit)
    monkeypatch.setattr(yardim_penceresi, "YardimPenceresi", Kayit)
    ceviri.yukle("tr")
    beklenen = []
    for yer, kok, pencere in _pencereler(tmp_path):
        if "/ana/" in yer:
            f1 = next(e for e in pencere.findChildren(ana_pencere.QAction) if e.shortcut() == ana_pencere.QKeySequence(
                ana_pencere.QKeySequence.HelpContents))
            f1.trigger()
            beklenen.append(pencere._bolumler[pencere.gezinme.currentRow()][2])
        else:
            kok.f1.activated.emit()
            beklenen.append({"ayarlar": "vakalar", "lisans": "lisans", "hakkinda": "gizlilik",
                             "toplu": "baslarken"}[yer.split("/")[1]])
    assert acilan == beklenen
    for konu in set(acilan):
        for dil in ("tr", "en"):
            assert (yardim_penceresi.Path(yardim_penceresi.__file__).parent.parent / "yardim" / dil / f"{konu}.md").is_file()
