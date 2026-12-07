"""Pro batch capture (phase 2d): the list, one failing address does not stop the others, cancel stops the batch,
every address gets its own capture, and addresses never reach the log."""

import logging
import time

import pytest

from webproof.cekirdek import toplu

pytest.importorskip("PySide6")


def test_liste_ayiklanir():
    metin = ("https://a.example/1\n\n# yorum\nftp://b.example/\nhttps://a.example/1\n  https://c.example/ \n"
             "https://bosluk var.example/\nbirsey")
    liste = toplu.adresleri_ayikla(metin)
    assert liste.adresler == ("https://a.example/1", "https://c.example/")
    assert [no for no, _ in liste.gecersiz] == [4, 7, 8] and liste.tekrar == 1 and liste.fazla == 0


def test_ust_sinir():
    liste = toplu.adresleri_ayikla("\n".join(f"https://x.example/{i}" for i in range(toplu.EN_COK + 5)))
    assert len(liste.adresler) == toplu.EN_COK and liste.fazla == 5


@pytest.fixture
def sahte(monkeypatch, tmp_path):
    """yakalama_gorevi replaced: address 'hata' raises, 'iptal' cancels, the rest succeed with their own folder."""
    from webproof.arayuz import yakalama_isci
    from webproof.sistem.yakalayici import YakalamaIptal, YakalamaSonucu

    yakalanan = []

    def fabrika(adres, vaka, *_, **__):
        def gorev(bildir, iptal):
            bildir("tarayici")
            if "hata" in adres:
                raise OSError(f"cannot load {adres}")
            if "iptal" in adres:
                raise YakalamaIptal()
            klasor = tmp_path / f"yakalama{len(yakalanan)}"
            yakalanan.append(adres)
            return yakalama_isci.Cikti(YakalamaSonucu(klasor, "ab" * 32, {}))
        return gorev

    monkeypatch.setattr(yakalama_isci, "yakalama_gorevi", fabrika)
    return yakalama_isci, yakalanan


def test_hatali_adres_digerlerini_durdurmaz_gunluge_adres_gitmez(sahte, tmp_path, caplog):
    isci, yakalanan = sahte
    caplog.set_level(logging.INFO)
    olaylar = []
    adresler = ["https://gizli-a.example/", "https://hata-gizli.example/", "https://gizli-c.example/"]
    sonuclar = isci.toplu_gorevi(adresler, tmp_path)(olaylar.append, lambda: False)
    assert [s.hata for s in sonuclar] == ["", "OSError", ""] and yakalanan == [adresler[0], adresler[2]]
    assert len({s.cikti.yakalama.klasor for s in sonuclar if s.cikti}) == 2  # its own folder per address
    assert (1, "bitti") in olaylar and (2, "tarayici") in olaylar
    assert "2 of 3 captured" in caplog.text and "gizli" not in caplog.text


def test_iptal_toplu_isi_durdurur(sahte, tmp_path):
    isci, yakalanan = sahte
    sonuclar = isci.toplu_gorevi(["https://a.example/", "https://iptal.example/", "https://c.example/"],
                                 tmp_path)(lambda _: None, lambda: False)
    assert len(sonuclar) == 1 and yakalanan == ["https://a.example/"]


@pytest.fixture
def uygulama():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _bekle(kosul, sure=5000):
    from PySide6.QtTest import QTest

    while not kosul() and sure > 0:
        QTest.qWait(20)
        sure -= 20
    assert kosul()


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_pencere_sonuc_satirlari_ve_ozet(sahte, tmp_path, uygulama, dil):
    from webproof import ceviri
    from webproof.arayuz.toplu_penceresi import TopluPenceresi

    ceviri.yukle(dil)
    pencere = TopluPenceresi(tmp_path)
    pencere.move(-4000, -4000)
    assert not pencere.baslat.isEnabled()  # nothing to capture yet
    pencere.girdi.setPlainText("https://a.example/\nnot an address\nhttps://hata.example/")
    assert pencere.baslat.isEnabled()
    assert ceviri.D("toplu.gecersiz_satir", no=2) in pencere.sayim.text()
    pencere.baslat.click()
    _bekle(lambda: pencere._gorev is None)
    satirlar = [pencere.sonuclar.item(i).text() for i in range(pencere.sonuclar.count())]
    assert satirlar == [ceviri.D("toplu.satir", no=1, adres="https://a.example/", durum=ceviri.D("toplu.durum.tamam")),
                        ceviri.D("toplu.satir", no=2, adres="https://hata.example/",
                                 durum=ceviri.D("toplu.durum.basarisiz", hata="OSError"))]
    assert pencere.ozet.text() == ceviri.D("toplu.ozet", tamam=1, basarisiz=1, toplam=2)
    ceviri.yukle("tr")


def test_calisirken_kapatma_durdurup_bekler(monkeypatch, tmp_path, uygulama):
    from webproof.arayuz import yakalama_isci
    from webproof.arayuz.toplu_penceresi import TopluPenceresi
    from webproof.sistem.yakalayici import YakalamaIptal

    def fabrika(adres, vaka, *_, **__):
        def gorev(bildir, iptal):
            while not iptal():
                time.sleep(0.01)
            raise YakalamaIptal()
        return gorev

    monkeypatch.setattr(yakalama_isci, "yakalama_gorevi", fabrika)
    pencere = TopluPenceresi(tmp_path)
    pencere.move(-4000, -4000)
    pencere.show()
    pencere.girdi.setPlainText("https://a.example/\nhttps://b.example/")
    pencere.baslat.click()
    pencere.reject()  # Esc / Close while running: stops the batch, closes when it has stopped
    assert pencere.isVisible()
    _bekle(lambda: not pencere.isVisible())
    assert pencere._gorev is None
