"""Site kit screenshots from the real program (start-up instructions 10.1): 7 screens x TR/EN x light/dark, plus the
first report page per language. Real windows drawn with grab() at an off-screen position (never Qt's offscreen
platform, never the user's mouse); a real capture of example.com (Pro shown, video on) gives the progress, result,
report and verification screens. Timestamp requests send only the package hash (DigiCert, GlobalSign).

    python araclar/site_gorselleri.py [output]           # default: site-bilgileri/gorseller/
    python araclar/site_gorselleri.py --store [output]   # default: site-bilgileri/gorseller/store/

Names (gelkansoft.com site kit): ekran-<ad>.png (TR), ekran-<ad>-en.png (EN), "-koyu" for the dark theme;
rapor.png / rapor-en.png. Run again for every release whose screens changed (1.0.0).
--store: Microsoft Store listing, English, main window at 1366x768 (the Store minimum), light and dark:
store-<ad>.png / store-<ad>-koyu.png; no dialog or report (smaller than the minimum, not the app window).
"""

import contextlib
import shutil
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QScrollArea  # noqa: E402

from webproof import ceviri, ozellikler, yollar  # noqa: E402
from webproof.arayuz import ana_pencere, bilesenler  # noqa: E402
from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi  # noqa: E402
from webproof.arayuz.gelkansoft_tema import uygula  # noqa: E402
from webproof.lisans_istemcisi.lisans import Durum, Sonuc  # noqa: E402
from webproof.sistem import ayarlar, vakalar  # noqa: E402

ADRES = "https://example.com/"
BOYUT = (1000, 760)
STORE_BOYUTU = (1366, 768)
VAKALAR = {"tr": ("Dava 2026-014 — marka ihlali", "Dava 2026-021 — yorum"),
           "en": ("Case 2026-014 — trademark", "Case 2026-021 — review")}
# The case root shows in Settings: a plain folder at the drive root, never a temp path with the user's name in it.
# Created only when absent and removed after each run; an existing folder of that name is never touched.
VAKA_KOKU = {"tr": "Vakalar", "en": "Cases"}


def _ad(ekran, dil, tema, store=False):
    if store:
        return f"store-{ekran}" + ("-koyu" if tema == "koyu" else "") + ".png"
    return f"ekran-{ekran}" + ("-en" if dil == "en" else "") + ("-koyu" if tema == "koyu" else "") + ".png"


def _bekle(kosul, sure=300):
    for _ in range(int(sure * 5)):
        if kosul():
            return True
        QTest.qWait(200)
    return False


def _pencere(ayar, pro, boyut):
    ozellikler.durumu_tazele(Sonuc(Durum.PRO if pro else Durum.UCRETSIZ, 0, koltuk=3 if pro else 0))
    ana = ana_pencere.AnaPencere(ayar)
    ana.resize(*boyut)
    ana.move(-4000, -4000)   # never on the user's screen; grab() still draws it
    ana.show()
    ana.vakalari_tazele()
    QTest.qWait(300)
    return ana


def _cek(widget, yol):
    QTest.qWait(300)
    widget.grab().save(str(yol))
    print(yol.name)


@contextlib.contextmanager
def gorsel_vaka_koku(dil):
    """A plain case root at the drive root for screenshots (also araclar/olcek_gorselleri.py): created only when absent,
    removed afterwards; an existing folder of that name is never touched."""
    vaka_koku = Path(KOK.anchor) / VAKA_KOKU[dil]
    if vaka_koku.exists():
        raise SystemExit(f"{vaka_koku} already exists: not touched; move it or run on another drive")
    try:
        yield vaka_koku
    finally:
        if vaka_koku.exists():   # created by this run only
            shutil.rmtree(vaka_koku)


def varyant(dil, tema, cikti, store=False):
    ceviri.yukle(dil)
    bilesenler.tema_secimi(QApplication.instance(), tema)
    bilesenler.stil_kur(QApplication.instance())
    with gorsel_vaka_koku(dil) as vaka_koku:
        _varyant(dil, tema, cikti, vaka_koku, store)


def _varyant(dil, tema, cikti, vaka_koku, store):
    for ad in VAKALAR[dil]:
        vakalar.olustur(vaka_koku, ad)
    ayar = {**ayarlar.VARSAYILAN, "vaka_koku": str(vaka_koku), "dil": dil}
    boyut = STORE_BOYUTU if store else BOYUT

    ana = _pencere(ayar, True, boyut)
    ana.adres.setText(ADRES)
    ana.secenekler["video"].setChecked(True)
    _cek(ana, cikti / _ad("yakala", dil, tema, store))
    ana.yakala.click()
    _bekle(lambda: ana.video_uyarisi.isVisible() and ana.ilerleme_cubugu.value() > 0, 60)
    _cek(ana, cikti / _ad("yakalama", dil, tema, store))
    if not _bekle(lambda: ana._gorev is None):
        raise SystemExit("capture did not finish")
    ana.findChildren(QScrollArea)[0].ensureWidgetVisible(ana.sonuc_karti)
    _cek(ana, cikti / _ad("sonuc", dil, tema, store))
    klasor = ana.sonuc_klasoru

    ana.gezinme.setCurrentRow(1)
    _cek(ana, cikti / _ad("vakalar", dil, tema, store))
    ana.gezinme.setCurrentRow(2)
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(klasor))   # this script's own process only
    ana.dogrula.click()
    _bekle(lambda: ana._dogrulama is None, 60)
    _cek(ana, cikti / _ad("dogrula", dil, tema, store))
    if not store:
        ayar_penceresi = AyarlarPenceresi(ayar, ana)
        ayar_penceresi.move(-4000, -4000)
        ayar_penceresi.show()
        ayar_penceresi.bolumler.setCurrentRow(1)   # Vakalar: scrolling depth and report options
        _cek(ayar_penceresi, cikti / _ad("ayarlar", dil, tema))
        ayar_penceresi.close()
    ana.close()

    ucretsiz = _pencere(ayar, False, boyut)
    ucretsiz.gezinme.setCurrentRow(3)
    _cek(ucretsiz, cikti / _ad("pro", dil, tema, store))
    ucretsiz.close()
    if tema == "acik" and not store:   # the report is paper: theme independent, one per language
        rapor_goruntusu(klasor, cikti / ("rapor.png" if dil == "tr" else "rapor-en.png"))


def rapor_goruntusu(klasor, yol):
    """First page of the real report, as the reader sees it (paper colours, theme independent)."""
    belge = QPdfDocument()
    belge.load(str(next(klasor.glob("rapor*.pdf"))))
    olcu = belge.pagePointSize(0)
    resim = belge.render(0, QSize(1000, int(1000 * olcu.height() / olcu.width())))
    zemin = QImage(resim.size(), QImage.Format_RGB32)
    zemin.fill(0xFFFFFF)
    ressam = QPainter(zemin)
    ressam.drawImage(0, 0, resim)
    ressam.end()
    zemin.save(str(yol))
    print(yol.name)


def main():
    argumanlar = [a for a in sys.argv[1:] if a != "--store"]
    store = "--store" in sys.argv[1:]
    varsayilan = KOK / "site-bilgileri" / "gorseller"
    cikti = Path(argumanlar[0]) if argumanlar else varsayilan / "store" if store else varsayilan
    cikti.mkdir(parents=True, exist_ok=True)
    kok = Path(tempfile.mkdtemp(prefix="proofshot_site_"))
    yollar.tarayici_profili = lambda: kok / "profil"   # a throwaway capture profile, never the user's
    uyg = QApplication(sys.argv[:1])
    uygula(uyg)
    for dil in ("en",) if store else ("tr", "en"):
        for tema in ("acik", "koyu"):
            varyant(dil, tema, cikti, store)
    ozellikler.durumu_tazele(Sonuc(Durum.UCRETSIZ, 0, koltuk=0))


if __name__ == "__main__":
    main()
