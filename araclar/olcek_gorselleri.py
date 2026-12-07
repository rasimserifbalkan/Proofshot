"""Scale check (start-up instructions 5.14.3): the real main window and Settings at 100 / 125 / 150 / 200 %, one process
per scale (QT_SCALE_FACTOR), drawn with grab() at an off-screen position (never Qt's offscreen platform). Looked at by
eye for cut text and blurred icons.

    python araclar/olcek_gorselleri.py [output]     # default: site-bilgileri/gorseller/olcek/
"""

import os
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
OLCEKLER = ("1", "1.25", "1.5", "2")


def tek(olcek, cikti):
    """One scale, in this process (QT_SCALE_FACTOR is read when the application starts)."""
    sys.path.insert(0, str(KOK))
    sys.path.insert(0, str(KOK / "araclar"))
    from site_gorselleri import gorsel_vaka_koku   # a plain case root in Settings, never a temp path

    from webproof import ceviri, ozellikler

    ceviri.yukle("tr")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from webproof.arayuz import bilesenler
    from webproof.arayuz.ana_pencere import AnaPencere
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi
    from webproof.arayuz.gelkansoft_tema import uygula
    from webproof.lisans_istemcisi.lisans import Durum, Sonuc
    from webproof.sistem import ayarlar, vakalar

    uyg = QApplication(sys.argv[:1])
    uygula(uyg)
    bilesenler.stil_kur(uyg)
    ozellikler.durumu_tazele(Sonuc(Durum.UCRETSIZ, 0, koltuk=0))
    ad = f"olcek-{int(float(olcek) * 100)}"
    with gorsel_vaka_koku("tr") as kok:
        vakalar.olustur(kok, "Dava 2026-014 — marka ihlali")
        ayar = {**ayarlar.VARSAYILAN, "vaka_koku": str(kok)}
        ana = AnaPencere(ayar)
        ana.resize(1000, 760)   # logical size; physical = size x scale
        ana.move(-8000, -8000)
        ana.show()
        ana.vakalari_tazele()
        ana.adres.setText("https://example.com/")
        for sira, bolum in ((0, "yakala"), (3, "pro")):
            ana.gezinme.setCurrentRow(sira)
            QTest.qWait(300)
            ana.grab().save(str(Path(cikti) / f"{ad}-{bolum}.png"))
        pencere = AyarlarPenceresi(ayar, ana)
        pencere.move(-8000, -8000)
        pencere.show()
        pencere.bolumler.setCurrentRow(1)
        QTest.qWait(300)
        pencere.grab().save(str(Path(cikti) / f"{ad}-ayarlar.png"))
        pencere.close()
        ana.close()
    print(ad, "device pixel ratio", ana.devicePixelRatioF())


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--tek":
        tek(sys.argv[2], sys.argv[3])
        return
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "site-bilgileri" / "gorseller" / "olcek"
    cikti.mkdir(parents=True, exist_ok=True)
    for olcek in OLCEKLER:
        subprocess.run([sys.executable, __file__, "--tek", olcek, str(cikti)], check=True, stdin=subprocess.DEVNULL,
                       env={**os.environ, "QT_SCALE_FACTOR": olcek, "QT_ENABLE_HIGHDPI_SCALING": "1"})


if __name__ == "__main__":
    main()
