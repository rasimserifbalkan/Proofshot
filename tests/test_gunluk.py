"""Leak test: the log must never carry captured URLs or user paths (product standard A.1)."""

import logging

import pytest

from webproof import gunluk

GUVENLI = (r"c:\python314",)


def test_url_maskelenir():
    metin = gunluk.maskele("failed https://x.com/kisi/status/123?a=b and http://ornek.com.tr/", GUVENLI)
    assert "x.com" not in metin and "ornek.com.tr" not in metin
    assert metin.count("<url>") == 2


def test_kullanici_yolu_maskelenir_program_yolu_kalir():
    metin = gunluk.maskele(
        r"OSError: 'C:\Users\Av Mehmet\Belgeler\Proofshot\Muvekkil A\ekran.png' at C:\Python314\Lib\x.py",
        GUVENLI)
    assert "Muvekkil" not in metin and "Mehmet" not in metin
    assert r"C:\Python314\Lib\x.py" in metin


def test_unc_yolu_maskelenir():
    assert "sunucu" not in gunluk.maskele(r"cannot open \\sunucu\dava\dosya.pdf", GUVENLI)


def test_dosyaya_yazilan_satir_maskeli(tmp_path):
    yol = gunluk.gunlugu_kur(tmp_path)
    kok = logging.getLogger()
    try:
        logging.getLogger("deneme").error("capture failed for https://gizli.example/profil")
        for isleyici in kok.handlers:
            isleyici.flush()
        icerik = open(yol, encoding="utf-8").read()
    finally:
        for isleyici in list(kok.handlers):
            if getattr(isleyici, "baseFilename", "") == str(yol):
                kok.removeHandler(isleyici)
                isleyici.close()
    assert "gizli.example" not in icerik
    assert "<url>" in icerik


def test_cikis_sebep_satiri_yazar(caplog):
    caplog.set_level(logging.INFO)
    for sebep in gunluk.CIKIS_SEBEPLERI:
        gunluk.cikis(sebep)
    satirlar = [k.getMessage() for k in caplog.records]
    assert satirlar == [f"cikis sebep={s}" for s in gunluk.CIKIS_SEBEPLERI]
    with pytest.raises(ValueError):
        gunluk.cikis("tepsi_menusu")  # no tray in this product: an unknown reason is a bug, not a new line


@pytest.fixture
def kancalar(tmp_path, monkeypatch):
    """Install the hooks for one test and put everything back (pytest owns faulthandler)."""
    import faulthandler
    import sys
    import threading

    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    etkin = []
    monkeypatch.setattr(faulthandler, "enable", lambda file: etkin.append(file))
    yol = gunluk.kancalari_kur(tmp_path)
    yield yol, etkin
    gunluk._cokme_dosyasi.close()


def test_yakalanmayan_hata_gunluge_duser_mesaji_dusmez(kancalar, caplog):
    import sys

    yol, etkin = kancalar
    assert etkin and etkin[0].name == str(yol) and yol.endswith("cokme.log")
    try:
        raise OSError("cannot open https://gizli.example/dava C:\\Users\\Av\\Muvekkil\\ekran.png")
    except OSError:
        sys.excepthook(*sys.exc_info())
    assert "builtins.OSError" in caplog.text and "test_gunluk.py" in caplog.text
    assert "gizli.example" not in caplog.text and "Muvekkil" not in caplog.text


def test_is_parcacigindaki_hata_gunluge_duser(kancalar, caplog):
    import threading

    def patla():
        raise ValueError("https://gizli.example/liste")

    parcacik = threading.Thread(target=patla, name="deneme-isci")
    parcacik.start()
    parcacik.join()
    assert "thread deneme-isci" in caplog.text and "builtins.ValueError" in caplog.text
    assert "gizli.example" not in caplog.text
