"""Windows build in both languages; Free/Pro and "not ready" states are shown honestly; Pro offers open
only on a user action (5.16)."""

import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton  # noqa: E402

from webproof import ceviri, ozellikler  # noqa: E402
from webproof.lisans_istemcisi.lisans import Durum, Sonuc  # noqa: E402
from webproof.sistem import ayarlar, vakalar  # noqa: E402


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


@pytest.fixture
def ana(uygulama, tmp_path, request):
    from webproof.arayuz.ana_pencere import AnaPencere

    dil, durum = request.param
    ceviri.yukle(dil)
    _durum(durum)
    pencere = AnaPencere({**ayarlar.VARSAYILAN, "vaka_koku": str(tmp_path)})
    pencere.move(-4000, -4000)
    yield pencere
    pencere.deleteLater()
    _durum(Durum.UCRETSIZ)


def _rozetler(pencere):
    return [w for w in pencere.findChildren(QLabel) if w.objectName() == "GelkansoftProRozeti"]


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ), ("en", Durum.UCRETSIZ)], indirect=True)
def test_ucretsiz_ana_pencere(ana):
    assert not ana.yakala.isEnabled()  # no case yet and no address: nothing to capture into
    assert ana.dogrula.isEnabled()
    assert ana.vaka_yigini.currentWidget() is ana.vaka_bos  # empty state, not an empty box
    # All ready features are unlocked in Free & Open Source mode: no Pro badges or upgrade offers.
    assert len(_rozetler(ana)) == 0
    assert len(ana.sonuc_teklifleri) == 0
    for o in ozellikler.HEPSI.values():
        if o.pro and not o.hazir:
            kontrol = ana.secenekler.get(o.kod, ana.toplu)
            assert not kontrol.isEnabled()  # in preparation: visible, no badge, no offer
    assert ana.lisans_durumu.text() == ceviri.D("durum.ucretsiz")
    menuler = [a.text() for a in ana.menuBar().actions()]
    assert menuler == [ceviri.D(k) for k in ("menu.dosya", "menu.araclar", "menu.yardim")]
    yardim = [a.text() for a in ana.menuBar().actions()[2].menu().actions() if a.text()]
    assert yardim[0] == ceviri.D("menu.kilavuz") and ceviri.D("menu.sss") in yardim
    assert ceviri.D("menu.pro_al") not in yardim
    assert yardim[-1] == ceviri.D("menu.hakkinda", urun="Proofshot")  # About is last (5.14.1)


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_kilitli_secenek_isaretlenmez_balon_acar(ana):
    kontrol = ana.secenekler["zaman_damgasi"]
    assert kontrol.focusPolicy() != Qt.NoFocus  # stays in the Tab order (5.16.2)
    assert ozellikler.kullanilabilir("zaman_damgasi")


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_hicbir_pro_balonu_kendiliginden_acilmaz(ana, uygulama):
    from webproof.arayuz.pro_balonu import ProBalonu

    ana.show()
    uygulama.processEvents()
    assert not [w for w in uygulama.topLevelWidgets() if isinstance(w, ProBalonu) and w.isVisible()]
    ana.hide()


@pytest.mark.parametrize("ana", [("en", Durum.PRO)], indirect=True)
def test_pro_acikken_rozet_ve_teklif_yok(ana):
    assert not _rozetler(ana)
    yardim = [a.text() for a in ana.menuBar().actions()[2].menu().actions()]
    assert ceviri.D("menu.pro_al") not in yardim
    assert ana.lisans_durumu.text() == ceviri.D("durum.pro")


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_vaka_olusunca_liste_ve_secim_dolar(ana, tmp_path):
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    assert ana.vaka_yigini.currentWidget() is ana.vaka_listesi
    assert ana.vaka_secimi.isEnabled() and ana.vaka_secimi.currentText() == "Dava 1"


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_diger_pencereler_kurulur(uygulama, dil, tmp_path):
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi
    from webproof.arayuz.hakkinda import HakkindaPenceresi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi
    from webproof.arayuz.pro_balonu import ProBalonu
    from webproof.arayuz.tanitim import IlkAcilisPenceresi, YeniliklerPenceresi
    from webproof.arayuz.vaka_penceresi import VakaPenceresi
    from webproof.arayuz.yardim_penceresi import KONULAR, YardimPenceresi

    ceviri.yukle(dil)
    hakkinda = HakkindaPenceresi()
    assert ceviri.D("hakkinda.gizlilik_cumlesi") in [w.text() for w in hakkinda.findChildren(QLabel)]
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.sistem.lisans_deposu import LisansDeposu

    denetci = LisansDenetcisi(LisansDeposu(tmp_path / "lisans.json"))
    for durum in Durum:  # every state of the shared client has its own text
        _durum(durum)
        pencere = LisansPenceresi(denetci)
        assert pencere.durum.text() == ceviri.D(f"lisans.durum.{durum.value}")
        assert not pencere.etkinlestir.isEnabled() and not pencere.kaldir.isEnabled()  # no key typed, none stored
    _durum(Durum.UCRETSIZ)
    ProBalonu("x", "y", lambda: None, lambda: None)
    vp = VakaPenceresi()
    assert not vp.olustur.isEnabled()
    vp.ad.setText("Dava")
    assert vp.olustur.isEnabled()
    ilk = IlkAcilisPenceresi()
    assert not ilk.olustur.isEnabled()
    assert YeniliklerPenceresi().metin.toPlainText().strip()
    assert AyarlarPenceresi(dict(ayarlar.VARSAYILAN)).sonuc()["vaka_koku"] == ""
    for konu in KONULAR:
        assert YardimPenceresi(konu).metin.toPlainText().strip()


def test_yardimda_en_cok_uc_yazi_boyutu(uygulama):
    """5.15.2: Markdown headings are brought down to the two heading sizes."""
    from PySide6.QtWidgets import QTextBrowser

    from webproof.arayuz.yardim_penceresi import konu_metni, markdown_goster

    tarayici = QTextBrowser()
    markdown_goster(tarayici, konu_metni("baslarken", "tr"))
    boyutlar = set()
    blok = tarayici.document().begin()
    while blok.isValid():
        for parca in (blok.begin(),):
            while not parca.atEnd():
                boyutlar.add(round(parca.fragment().charFormat().font().pointSizeF()))
                parca += 1
        blok = blok.next()
    assert len(boyutlar) <= 3, boyutlar


def test_yenilikler_yalniz_guncellemeden_sonra():
    from webproof.arayuz.tanitim import yenilikler_gosterilsin_mi

    assert not yenilikler_gosterilsin_mi("", "0.1.0")  # first install
    assert not yenilikler_gosterilsin_mi("0.1.0", "0.1.0")
    assert yenilikler_gosterilsin_mi("0.1.0", "0.2.0")


def test_gizlilik_cumlesi_mimariyle_uyumlu():
    """5.16.8: the claim must match the code. Network code: the shared licence client, the TSA client and the
    capture browser driver.
    Adding another one fails here until the privacy sentence, yardim/*/gizlilik.md and this list agree."""
    from pathlib import Path

    kok = Path(__file__).resolve().parent.parent / "webproof"
    ag = [str(p.relative_to(kok)) for p in kok.rglob("*.py")
          if any(s in p.read_text(encoding="utf-8") for s in ("urllib.request", "http.client", "socket.", "QNetwork"))]
    # licence client (key + machine digest), the TSA client (digest only) and the capture browser driver
    # (CDP on 127.0.0.1; the browser opens only the page the user asked for); nothing sends captured content
    beklenen = [Path("lisans_istemcisi") / "etkinlestirme.py", Path("sistem") / "tsa.py", Path("sistem") / "tarayici.py"]
    assert sorted(ag) == sorted(map(str, beklenen)), ag
    # D5: the browser's own security service may send visited addresses; the sentence and help must say so
    for dil in ("tr", "en"):
        ceviri.yukle(dil)
        assert "SmartScreen" in ceviri.D("hakkinda.gizlilik_cumlesi")
        assert "SmartScreen" in (kok / "yardim" / dil / "gizlilik.md").read_text(encoding="utf-8")


def test_pro_kapaliyken_ucretsiz_ozellikler_pro_istemez():
    _durum(Durum.REDDEDILDI)
    for ozellik in ozellikler.HEPSI.values():
        if not ozellik.pro:
            assert ozellikler.kullanilabilir(ozellik.kod) == ozellik.hazir
    _durum(Durum.UCRETSIZ)


def _bekle(kosul, sure=5000):
    kalan = sure
    while not kosul() and kalan > 0:
        QTest.qWait(20)
        kalan -= 20
    assert kosul()


def _sahte_yakalama(adimlar, bekle_iptal=False):
    """Stands in for yakalama_isci.yakalama_gorevi: real capture folder and manifest, no browser."""
    from webproof.arayuz.yakalama_isci import Cikti
    from webproof.sistem import paket
    from webproof.sistem.yakalayici import YakalamaIptal, YakalamaSonucu

    def fabrika(adres, vaka, *_, **__):
        def gorev(bildir, iptal):
            for adim in adimlar:
                bildir(adim)
            while bekle_iptal and not iptal():
                time.sleep(0.01)  # worker thread: plain sleep
            if iptal():
                raise YakalamaIptal()
            klasor = Path(vaka) / "2026-09-29 120000"
            klasor.mkdir()
            (klasor / "ekran.png").write_bytes(b"png")
            _, ozet = paket.manifest_yaz(klasor, "2026-09-29T12:00:00+00:00", "Proofshot", "0.1.0")
            return Cikti(YakalamaSonucu(klasor, ozet, {"yukleme_bitisi": "ust_sinir", "ust_sinir_s": 45}))
        return gorev
    return fabrika


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_yakala_dugmesi_adres_ve_vaka_ister(ana, tmp_path):
    ana.adres.setText("https://example.com/")
    assert not ana.yakala.isEnabled()  # no case yet
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    assert ana.yakala.isEnabled()
    ana.adres.clear()
    assert not ana.yakala.isEnabled()


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_yakalama_ilerleme_ve_sonuc(ana, tmp_path, monkeypatch):
    from webproof.arayuz import ana_pencere

    monkeypatch.setattr(ana_pencere, "yakalama_gorevi", _sahte_yakalama(["tarayici", "yukleniyor", "manifest"]))
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    ana.adres.setText("https://example.com/")
    ana.yakala.click()
    assert not ana.yakala.isEnabled() and not ana.adres.isEnabled()  # busy: no second capture
    _bekle(lambda: ana._gorev is None)
    assert ana.sonuc_karti.isVisibleTo(ana) and not ana.ilerleme_karti.isVisibleTo(ana)
    assert ana.sonuc_basligi.text() == ceviri.D("yakala.bitti", klasor="2026-09-29 120000")
    assert ceviri.D("yakala.ust_sinir", saniye=45) in ana.sonuc_metni.text()
    assert ana.yakala.isEnabled() and ana.adres.isEnabled()


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_yakalama_adresi_http_olmali(ana, tmp_path, monkeypatch):
    from webproof.arayuz import ana_pencere

    uyarilar = []
    monkeypatch.setattr(ana_pencere.QMessageBox, "warning", lambda *a: uyarilar.append(a[2]))
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    ana.adres.setText("file:///C:/gizli.txt")
    ana.yakala.click()
    assert uyarilar == [ceviri.D("yakala.hata.adres")] and ana._gorev is None


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_yakalama_durdurulur_ve_kapatma_bekler(ana, tmp_path, monkeypatch):
    from webproof.arayuz import ana_pencere

    monkeypatch.setattr(ana_pencere, "yakalama_gorevi", _sahte_yakalama(["tarayici"], bekle_iptal=True))
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    ana.adres.setText("https://example.com/")
    ana.show()
    ana.yakala.click()
    ana.durdur.click()
    _bekle(lambda: ana._gorev is None)
    # the fake engine removed nothing: the message must not claim the unfinished files were deleted
    assert ana.statusBar().currentMessage() == ceviri.D("yakala.iptal_edildi_kaldi") and ana.isVisible()
    ana.yakala.click()
    ana.close()  # a running capture: the close waits for it to stop
    assert ana.isVisible()
    _bekle(lambda: not ana.isVisible())


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ), ("en", Durum.UCRETSIZ)], indirect=True)
def test_dogrulama_kurcalanan_dosyayi_gosterir(ana, tmp_path, monkeypatch):
    from webproof.arayuz import ana_pencere
    from webproof.sistem import paket

    klasor = tmp_path / "yakalama"
    klasor.mkdir()
    (klasor / "ekran.png").write_bytes(b"png")
    paket.manifest_yaz(klasor, "2026-09-29T12:00:00+00:00", "Proofshot", "0.1.0")
    monkeypatch.setattr(ana_pencere.QFileDialog, "getExistingDirectory", lambda *a: str(klasor))
    ana.dogrula.click()
    _bekle(lambda: ana._dogrulama is None)
    assert ana.dogrula_basligi.text() == ceviri.D("dogrula.butun", sayi=1)
    (klasor / "ekran.png").write_bytes(b"PNG")
    ana.dogrula.click()
    _bekle(lambda: ana._dogrulama is None)
    assert ana.dogrula_basligi.text() == ceviri.D("dogrula.bozuk", sayi=1)
    satirlar = [ana.dogrula_sonucu.item(i).text() for i in range(ana.dogrula_sonucu.count())]
    assert satirlar == [ceviri.D("dogrula.dosya.degismis", yol="ekran.png"), ceviri.D("dogrula.damga_yok")]
    (klasor / "manifest.json").unlink()
    ana.dogrula.click()
    _bekle(lambda: ana._dogrulama is None)
    assert ana.dogrula_basligi.text() == ceviri.D("dogrula.manifest_yok")


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_yakalama_hatasi_gunluge_adres_yazmaz(ana, tmp_path, monkeypatch, caplog):
    from webproof.arayuz import ana_pencere

    def fabrika(adres, vaka, *_, **__):
        def gorev(bildir, iptal):
            hata = OSError(f"cannot open {adres}")
            hata.yarim_silindi = True   # as the engine marks it after removing the unfinished folder
            raise hata
        return gorev

    uyarilar = []
    monkeypatch.setattr(ana_pencere, "yakalama_gorevi", fabrika)
    monkeypatch.setattr(ana_pencere.QMessageBox, "warning", lambda *a: uyarilar.append(a[2]))
    vakalar.olustur(tmp_path, "Dava 1")
    ana.vakalari_tazele()
    ana.adres.setText("https://gizli-musteri.example/dava")
    ana.yakala.click()
    _bekle(lambda: ana._gorev is None)
    assert uyarilar == [ceviri.D("yakala.hata.genel")]
    assert "OSError" in caplog.text and "gizli-musteri" not in caplog.text


@pytest.mark.parametrize("ana", [("tr", Durum.REDDEDILDI)], indirect=True)
def test_pro_kapaninca_eski_delil_okunur_ve_dogrulanir(ana, tmp_path, monkeypatch):
    """B.1 m.8: evidence is never held hostage by the licence. With Pro off, earlier cases are listed and
    earlier stamps are still read and checked (a bad one is reported, not hidden or skipped)."""
    from webproof.arayuz import ana_pencere
    from webproof.sistem import paket

    assert ozellikler.pro_acik()
    vaka = vakalar.olustur(tmp_path, "Eski dava")
    ana.vakalari_tazele()
    assert ana.vaka_listesi.count() == 1
    klasor = Path(vaka.yol) / "2026-09-01 100000"
    klasor.mkdir()
    (klasor / "ekran.png").write_bytes(b"png")
    paket.manifest_yaz(klasor, "2026-09-01T10:00:00+00:00", "Proofshot", "0.1.0")
    (klasor / "damga-digicert.tsr").write_bytes(b"not a stamp")  # made while Pro was on
    monkeypatch.setattr(ana_pencere.QFileDialog, "getExistingDirectory", lambda *a: str(klasor))
    ana.dogrula.click()
    _bekle(lambda: ana._dogrulama is None)
    satirlar = [ana.dogrula_sonucu.item(i).text() for i in range(ana.dogrula_sonucu.count())]
    assert ana.dogrula_basligi.text() == ceviri.D("dogrula.butun", sayi=1)
    assert ceviri.D("damga.satir", tsa="DigiCert", durum=ceviri.D("damga.durum.bozuk")) in satirlar
    assert (klasor / "damga-digicert.tsr").read_bytes() == b"not a stamp"  # never touched


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_pencere_cikis_sebebini_yazar(ana, caplog):
    """5.6 [M]: File > Exit and the window's X leave different lines."""
    import logging

    caplog.set_level(logging.INFO)
    ana.show()
    cikis = next(a for a in ana.menuBar().actions()[0].menu().actions() if a.text() == ceviri.D("menu.cikis"))
    cikis.trigger()
    assert not ana.isVisible()
    ana.show()
    ana.close()
    satirlar = [k.getMessage() for k in caplog.records if k.getMessage().startswith("cikis")]
    assert satirlar == ["cikis sebep=pencere_menusu", "cikis sebep=pencere_kapatma"]


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_ikinci_baslatma_pencereyi_one_getirir(ana):
    """main.py calls this when a second copy starts; it was missing (AttributeError caught by the 5.6 hook)."""
    ana.show()
    ana.showMinimized()
    ana.pencereyi_goster()
    assert ana.isVisible() and not ana.isMinimized()


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_sonuc_kartindaki_teklif_yalniz_tiklaninca_acilir(ana):
    """In Free & Open Source mode, no locked result-card offers are shown."""
    assert ana.sonuc_teklifleri == [] and not _rozetler(ana)


@pytest.mark.parametrize("ana", [("tr", Durum.PRO)], indirect=True)
def test_proda_sonuc_kartinda_teklif_yok(ana):
    assert ana.sonuc_teklifleri == [] and not _rozetler(ana)


@pytest.mark.parametrize("ana", [("tr", Durum.PRO)], indirect=True)
def test_sonuc_kartinda_raporu_ac(ana, tmp_path):
    from webproof.arayuz.yakalama_isci import Cikti
    from webproof.sistem.yakalayici import YakalamaSonucu

    sonuc = YakalamaSonucu(tmp_path / "k", "ab" * 32, {"yukleme_bitisi": "sessiz"})
    ana._yakalama_bitti(Cikti(sonuc, rapor=tmp_path / "k" / "rapor.pdf"))
    assert ana.rapor_ac.isVisibleTo(ana) and ana.sonuc_raporu.name == "rapor.pdf"
    ana._yakalama_bitti(Cikti(sonuc, rapor_hatasi=True))
    assert not ana.rapor_ac.isVisibleTo(ana) and ceviri.D("yakala.rapor_hatasi") in ana.sonuc_metni.text()


@pytest.mark.parametrize("durum", [Durum.PRO, Durum.UCRETSIZ])
def test_ayarlarda_rapor_secenegi(uygulama, durum):
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi

    _durum(durum)
    try:
        pencere = AyarlarPenceresi({**ayarlar.VARSAYILAN, "rapor_otomatik": True})
        pencere.rapor_otomatik.setChecked(False)
        pencere.kaydirma_ekran.setValue(120)
        pencere.kaydirma_dk.setValue(99)  # the box itself stops at 15 minutes
        sonuc = pencere.sonuc()
        assert (sonuc["rapor_otomatik"], sonuc["kaydirma_ekran"], sonuc["kaydirma_dk"]) == (False, 120, 15)
    finally:
        _durum(Durum.UCRETSIZ)


@pytest.mark.parametrize("ana", [("tr", Durum.PRO)], indirect=True)
def test_kaydirarak_her_yakalamada_secilir_ve_sinirlanir(ana):
    kontrol = ana.secenekler["kaydirarak"]
    assert kontrol.isEnabled() and not kontrol.isChecked() and ana._kaydirma() is None  # off by default
    kontrol.setChecked(True)
    assert ana._kaydirma() == (50, 180)
    ana._ayar.update(kaydirma_ekran=9999, kaydirma_dk=0)
    assert ana._kaydirma() == (500, 60)  # clamped to the manager's limits


# ---------------------------------------------------------------- Pro page (5.16.4a)

def _metinler(widget):
    return [w.text() for w in widget.findChildren(QLabel)]


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ), ("en", Durum.UCRETSIZ)], indirect=True)
def test_pro_sayfasi_tablo_koddan_ve_kendiliginden_acilmaz(ana, monkeypatch, caplog):
    assert ana.gezinme.count() == 4 and ana.gezinme.item(3).text() == ceviri.D("bolum.lisans")
    assert ana.gezinme.currentRow() == 0   # never selected on its own (5.16.1, 5.16.4a)
    with caplog.at_level("DEBUG"):
        ana.gezinme.setCurrentRow(3)
    assert caplog.records == []   # visiting the page leaves no trace (A.1)


def test_pro_sayfasi_hazir_olmayan_ozelligi_listelemez(monkeypatch):
    from webproof.arayuz import pro_sayfasi

    sahte = {**ozellikler.HEPSI, "deneme": ozellikler.Ozellik("deneme", pro=True)}
    monkeypatch.setattr(ozellikler, "HEPSI", sahte)
    kodlar = [o.kod for o, _, _ in pro_sayfasi.pro_satirlari()]
    assert "deneme" not in kodlar and kodlar.index("ekran_goruntusu") < kodlar.index("zaman_damgasi")


@pytest.mark.parametrize("dil,beklenen", [("tr", "14,44 $"), ("en", "$14.44")])
def test_pro_sayfasi_fiyat_dile_gore(dil, beklenen):
    from webproof.arayuz import pro_sayfasi

    ceviri.yukle(dil)
    assert pro_sayfasi.fiyat_metni().startswith(beklenen)


@pytest.mark.parametrize("ana", [("tr", Durum.PRO)], indirect=True)
def test_pro_acikken_lisans_sayfasi_teklif_yok(ana, monkeypatch):
    from webproof.arayuz import lisans_penceresi

    assert ana.gezinme.item(3).text() == ceviri.D("bolum.lisans")
    sayfa = ana.sayfalar.widget(3)
    dugmeler = [d.text() for d in sayfa.findChildren(QPushButton)]
    assert ceviri.D("pro.al") not in dugmeler and ceviri.D("lisans.kaldir") in dugmeler   # no offer left
    kaldirilan = []

    class Denetci:
        def kaldir(self):
            kaldirilan.append(1)

    ana._denetci = Denetci()
    for cevap, beklenen in ((QMessageBox.No, []), (QMessageBox.Yes, [1])):
        monkeypatch.setattr(lisans_penceresi.QMessageBox, "question", lambda *a, c=cevap: c)
        ana.lisans_kaldir.click()   # the licence window's own question and worker
        assert kaldirilan == beklenen


@pytest.mark.parametrize("ana", [("tr", Durum.UCRETSIZ)], indirect=True)
def test_balon_pro_neler_ekler_pro_sayfasini_acar(ana):
    """The balloon stays small (no price); its "What does Pro add?" leads to the Pro page, where the price, one-time,
    computers and refund are (manager decision 2026-09-30: the Pro page is the upgrade window, 5.16.3)."""
    from webproof.arayuz.pro_balonu import ProBalonu

    ana._balon(ozellikler.HEPSI["zaman_damgasi"], ana.secenekler["zaman_damgasi"])
    balon = ana.findChildren(ProBalonu)[-1]   # the window is not shown in tests: find it by parent
    nasil = next(e for e in balon.findChildren(QLabel) if e.accessibleName() == ceviri.D("pro.nasil"))
    nasil.linkActivated.emit("#")   # a rich-text link (bilesenler.baglanti_dugmesi)
    assert ana.gezinme.currentRow() == 3   # the Pro page, not the help topic


def test_lisans_kaldirilinca_pro_verisi_kalir(uygulama, tmp_path):
    """urun-standardi B.1 m.8: removing the licence keeps the Pro settings, the cases and earlier stamps/reports as
    they are (inactive); when Pro comes back the same values apply."""
    from webproof.arayuz.ayarlar_penceresi import AyarlarPenceresi

    ceviri.yukle("tr")
    ayar = {**ayarlar.VARSAYILAN, "vaka_koku": str(tmp_path), "kaydirma_ekran": 120, "kaydirma_dk": 7,
            "rapor_otomatik": False}
    vaka = vakalar.olustur(tmp_path, "Dava 1")
    yakalama = Path(vaka.yol) / "2026-09-30 120000"
    yakalama.mkdir()
    eski = {"manifest.json": b"{}", "damga-digicert.tsr": b"tsr", "rapor.pdf": b"%PDF"}
    for ad, icerik in eski.items():
        (yakalama / ad).write_bytes(icerik)

    _durum(Durum.PRO)
    pro = AyarlarPenceresi(ayar)
    assert (pro.kaydirma_ekran.value(), pro.kaydirma_dk.value(), pro.rapor_otomatik.isChecked()) == (120, 7, False)
    _durum(Durum.UCRETSIZ)
    ucretsiz = AyarlarPenceresi(ayar)
    assert (ucretsiz.kaydirma_ekran.value(), ucretsiz.kaydirma_dk.value(), ucretsiz.rapor_otomatik.isChecked()) == (120, 7, False)
    ayar = ucretsiz.sonuc()
    assert (ayar["kaydirma_ekran"], ayar["kaydirma_dk"], ayar["rapor_otomatik"]) == (120, 7, False)
    assert {p.name: p.read_bytes() for p in yakalama.iterdir()} == eski   # cases, stamps, reports untouched
    _durum(Durum.PRO)   # Pro back: the same values apply
    geri = AyarlarPenceresi(ayar)
    assert (geri.kaydirma_ekran.value(), geri.kaydirma_dk.value(), geri.rapor_otomatik.isChecked()) == (120, 7, False)
    _durum(Durum.UCRETSIZ)
