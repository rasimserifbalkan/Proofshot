"""Phase 4: activation, renewal and removal follow etkinlestirme-protokolu.md section 5 row by row, the activation
link only fills the window (5.16.5 [M]), and nothing secret reaches the log.

Real signatures: the shared test vectors carry public TEST keys and their seeds, so certificates with any times
can be signed here. The server is replaced by canned replies (etkinlestirme.etkinlestir/birak).
"""

import base64
import json
import logging
import sys
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication  # noqa: E402

from webproof import ozellikler  # noqa: E402
from webproof.lisans_istemcisi import etkinlestirme, lisans, urun_ayari  # noqa: E402
from webproof.lisans_istemcisi.etkinlestirme import Cevap  # noqa: E402
from webproof.lisans_istemcisi.lisans import Durum  # noqa: E402
from webproof.sistem import derleme, lisans_deposu, makine  # noqa: E402

VEKTOR = Path(r"D:\Projects\gelkansoft.com\koruma\istemci\testler\vektorler.json")
pytestmark = pytest.mark.skipif(not VEKTOR.is_file(), reason="shared test vectors not on this machine")
GUN = 86400


@pytest.fixture(scope="module")
def uygulama():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def v():
    return json.loads(VEKTOR.read_text(encoding="utf-8"))


@pytest.fixture
def ortam(v, tmp_path, monkeypatch):
    """The program as the compiled exe sees it, with the vectors' TEST product and keys; registry in a dict."""
    for ad, deger in v["urun_ayari"].items():
        monkeypatch.setattr(urun_ayari, ad, deger)
    monkeypatch.setattr(urun_ayari, "URUN", bytes.fromhex(v["acik_anahtarlar"]["urun"]))
    monkeypatch.setattr(urun_ayari, "ETKINLESTIRME",
                        {int(k): bytes.fromhex(a) for k, a in v["acik_anahtarlar"]["etkinlestirme"].items()})
    kayit = {"deger": 0}
    monkeypatch.setattr(makine, "son_zaman_oku", lambda: kayit["deger"])
    monkeypatch.setattr(makine, "son_zaman_yaz", lambda d: kayit.update(deger=int(d)))
    monkeypatch.setattr(makine, "guid", lambda: v["makine"]["guid"])
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(lisans_deposu.LisansDeposu, "butunluk_tamam", staticmethod(lambda: True))
    depo = lisans_deposu.LisansDeposu(tmp_path / "lisans.json")
    yield depo, kayit
    ozellikler.durumu_tazele(lisans.Sonuc(Durum.UCRETSIZ, 0))


def belge(v, anahtar, vakit, makine_ozeti=None):
    """A GA-1 certificate issued at `vakit`, signed with the vectors' test activation key."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    veri = json.dumps({"k": 1, "u": v["urun_ayari"]["SITE_KODU"], "a": lisans.anahtar_ozeti(anahtar),
                       "m": makine_ozeti or v["makine"]["ozet"], "v": vakit, "y": vakit + 30 * GUN,
                       "b": vakit + 60 * GUN}, separators=(",", ":")).encode()
    imza = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(v["test_ozel_tohumlari_hex"]["etkinlestirme"])).sign(
        b"GA-1\n" + veri)
    b32 = lambda b: base64.b32encode(b).decode().rstrip("=")  # noqa: E731
    return f"GA-1-{b32(veri)}-{b32(imza)}"


def _anahtar(v):
    return v["anahtarlar"]["gecerli"]["anahtar"]


# ------------------------------------------------------------------ protocol section 5, one test per row

def test_basarili_etkinlestirme_belge_yazar_red_siler(v, ortam):
    depo, _ = ortam
    depo.anahtar_kaydet(_anahtar(v))
    simdi = int(time.time())
    assert depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi), koltuk=3, kullanilan=1)) == "etkinlesti"
    assert depo.durum(simdi=simdi + 60).durum is Durum.PRO


def test_saat_ileri_kaymis_durust_kullanici_kilitlenmez(v, ortam):
    """Protocol 128-129: son_zaman ran past b once; the clock is right again and a renewal succeeds → Pro, and both
    stores hold v (the file AND the registry, or oku() would take the old maximum back)."""
    depo, kayit = ortam
    simdi = int(time.time())
    depo.anahtar_kaydet(_anahtar(v))
    ileri = simdi + 400 * GUN
    depo.yaz(lisans.LisansDosyasi(anahtar=_anahtar(v), son_zaman=ileri))
    assert kayit["deger"] == ileri
    assert depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi))) == "etkinlesti"
    assert json.loads(depo.yol.read_text(encoding="utf-8"))["son_zaman"] == simdi and kayit["deger"] == simdi
    assert depo.durum(simdi=simdi + 60).durum is Durum.PRO


def test_saat_geri_almak_yardim_etmez(v, ortam):
    """Outside a successful reply the clock value only moves forward."""
    depo, kayit = ortam
    depo.yaz(lisans.LisansDosyasi(anahtar=_anahtar(v), son_zaman=2_000_000_000))
    depo.yaz(lisans.LisansDosyasi(anahtar=_anahtar(v), son_zaman=1_000))
    assert kayit["deger"] == 2_000_000_000 and depo.oku().son_zaman == 2_000_000_000


def test_yerel_saate_gore_gecersiz_yeni_belge_saat_ileri(v, ortam):
    depo, _ = ortam
    simdi = int(time.time())
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi - 70 * GUN)))  # b is already behind the local clock
    assert depo.durum(simdi=simdi).durum is Durum.SURESI_DOLDU


def test_koltuk_dolu_mevcut_belgeye_dokunmaz(v, ortam):
    depo, _ = ortam
    simdi = int(time.time())
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi)))
    once = depo.yol.read_text(encoding="utf-8")
    assert depo.cevap_isle(Cevap(sebep="koltuk_dolu", koltuk=3, kullanilan=3)) == "koltuk_dolu"
    assert depo.yol.read_text(encoding="utf-8") == once


@pytest.mark.parametrize("sebep", etkinlestirme.REDDEDEN)
def test_red_belgeyi_siler_anahtari_tutar(v, ortam, sebep):
    depo, _ = ortam
    simdi = int(time.time())
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi)))
    assert depo.cevap_isle(Cevap(sebep=sebep)) == "red"
    d = depo.oku()
    assert d.belge == "" and d.red == sebep and d.anahtar == lisans.normalize(_anahtar(v))
    assert depo.durum(simdi=simdi).durum is Durum.REDDEDILDI


def test_ulasilamadi_hicbir_sey_degismez(v, ortam):
    depo, _ = ortam
    depo.anahtar_kaydet(_anahtar(v))
    once = depo.yol.read_text(encoding="utf-8")
    assert depo.cevap_isle(Cevap(ulasilamadi=True)) == "ulasilamadi"
    assert depo.yol.read_text(encoding="utf-8") == once
    assert depo.durum().durum is Durum.BEKLIYOR  # the key is kept; first activation still pending


def test_imzasiz_ya_da_baska_makinenin_belgesi_kabul_edilmez(v, ortam):
    depo, _ = ortam
    depo.anahtar_kaydet(_anahtar(v))
    assert depo.cevap_isle(Cevap(belge="GA-1-AAAA-BBBB")) == "ulasilamadi"
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), int(time.time()), v["makine"]["baska_ozet"])))
    assert depo.durum().durum is Durum.BEKLIYOR  # a certificate for another machine never opens Pro here


def test_kaldir_anahtar_ve_belgeyi_siler_saati_tutar(v, ortam):
    depo, kayit = ortam
    simdi = int(time.time())
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), simdi)))
    depo.kaldir()
    d = depo.oku()
    assert (d.anahtar, d.belge, d.son_zaman) == ("", "", simdi) and depo.durum().durum is Durum.UCRETSIZ


# ------------------------------------------------------------------ controller (worker thread, messages, log)

def _bekle(kosul, sure=5000):
    from PySide6.QtTest import QTest

    while not kosul() and sure > 0:
        QTest.qWait(20)
        sure -= 20
    assert kosul()


def test_gecersiz_anahtar_aga_gitmez(v, ortam, uygulama, monkeypatch):
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi

    depo, _ = ortam
    cagri = []
    monkeypatch.setattr(etkinlestirme, "etkinlestir", lambda *a: cagri.append(a))
    denetci = LisansDenetcisi(depo)
    assert not denetci.anahtar_gir(v["anahtarlar"]["kurcalanmis"]["anahtar"])
    assert not denetci.anahtar_gir(v["anahtarlar"]["baska_urun_kodu"]["anahtar"])
    assert cagri == [] and depo.oku().anahtar == ""


def test_etkinlestirme_isci_ile_mesaj_ve_gunluk(v, ortam, uygulama, monkeypatch, caplog):
    """Button → worker → reply stored → one outcome signal; the log never carries the key, digest or certificate."""
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi

    caplog.set_level(logging.INFO)
    depo, _ = ortam
    simdi = int(time.time())
    sertifika = belge(v, _anahtar(v), simdi)
    gonderilen = []

    def sunucu(anahtar, makine_ozeti, adres=None):
        gonderilen.append((anahtar, makine_ozeti))
        return Cevap(belge=sertifika, koltuk=3, kullanilan=1)

    monkeypatch.setattr(etkinlestirme, "etkinlestir", sunucu)
    denetci = LisansDenetcisi(depo)
    sonuclar = []
    denetci.sonuc.connect(lambda tur, cevap: sonuclar.append(tur))
    assert denetci.anahtar_gir(" " + _anahtar(v).lower() + "\n")  # pasted with spaces, lower case
    _bekle(lambda: sonuclar)
    assert sonuclar == ["etkinlesti"] and gonderilen == [(lisans.normalize(_anahtar(v)), v["makine"]["ozet"])]
    assert ozellikler.lisans_durumu().durum is Durum.PRO
    for gizli in (lisans.normalize(_anahtar(v)), v["makine"]["ozet"], sertifika[:40]):
        assert gizli not in caplog.text


def test_kaldir_sunucuya_ulasilamasa_da_yerelde_siler(v, ortam, uygulama, monkeypatch):
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi

    depo, _ = ortam
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), int(time.time()))))
    monkeypatch.setattr(etkinlestirme, "birak", lambda *a: False)  # offline
    denetci = LisansDenetcisi(depo)
    denetci.son_cevap = Cevap(koltuk=3, kullanilan=1)  # the seat count shown before removal
    pencere = LisansPenceresi(denetci)
    assert pencere.cihaz.text()
    sonuclar = []
    denetci.sonuc.connect(lambda tur, cevap: sonuclar.append(tur))
    denetci.kaldir()
    _bekle(lambda: sonuclar)
    assert sonuclar == ["kaldirildi"] and depo.oku().anahtar == "" and ozellikler.lisans_durumu().durum is Durum.UCRETSIZ
    assert denetci.son_cevap is None  # "in use on 1 of 3" must not stay on screen after removal (live run 2026-09-30)
    assert pencere.cihaz.text() == "" and not pencere.cihaz.isVisibleTo(pencere)


def test_kapanan_lisans_penceresi_denetcide_baglanti_birakmaz(ortam, uygulama, monkeypatch):
    """The window listens to the long-lived controller and is deleted on close (ana_pencere._lisans_ac). A lambda stayed
    connected after that: every later licence job logged "unhandled exception: RuntimeError" once per closed window
    (found 2026-10-08 as the twin of a CsvDrill bug). Closed windows must leave the controller as it was."""
    from PySide6.QtCore import QCoreApplication, QEvent, Qt

    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi

    depo, _ = ortam
    denetci = LisansDenetcisi(depo)
    sinyaller = ("2degisti()", "2sonuc(QString,PyObject)", "2mesgul_degisti(bool)")
    once = [denetci.receivers(s) for s in sinyaller]
    for _ in range(2):
        pencere = LisansPenceresi(denetci)
        pencere.setAttribute(Qt.WA_DeleteOnClose)
        pencere.move(-4000, -4000)
        pencere.show()
        assert denetci.receivers("2mesgul_degisti(bool)") == once[2] + 1
        pencere.close()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert [denetci.receivers(s) for s in sinyaller] == once
    hatalar = []
    monkeypatch.setattr(sys, "excepthook", lambda tur, deger, iz: hatalar.append(tur))
    denetci.mesgul_degisti.emit(True)    # what every licence job sends at its start and its end
    denetci.mesgul_degisti.emit(False)
    uygulama.processEvents()
    assert hatalar == []


def test_arka_plan_isi_bitince_calisiyor_iletisi_kalmaz(v, ortam, uygulama, monkeypatch):
    """A background job (the 15-minute retry of a pending activation, the 6-hour renewal) sends no outcome message, so
    its "working" line stayed on an open licence window after it ended. A user action still shows its outcome."""
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi
    from webproof.ceviri import D

    depo, _ = ortam
    depo.anahtar_kaydet(_anahtar(v))   # first activation pending
    birak = threading.Event()

    def sunucu(*a, **k):
        birak.wait(5)
        return Cevap(ulasilamadi=True)

    monkeypatch.setattr(etkinlestirme, "etkinlestir", sunucu)
    denetci = LisansDenetcisi(depo)
    pencere = LisansPenceresi(denetci)
    pencere.move(-4000, -4000)
    pencere.show()
    calisiyor = lambda: pencere.mesaj.isVisible() and pencere.mesaj.text() == D("lisans.calisiyor")  # noqa: E731

    denetci.etkinlestir(arka_plan=True)
    _bekle(calisiyor)
    birak.set()
    _bekle(lambda: not denetci.mesgul())
    uygulama.processEvents()
    assert not calisiyor()

    birak.clear()
    denetci.etkinlestir()              # a user action: its outcome replaces "working"
    _bekle(calisiyor)
    birak.set()
    _bekle(lambda: not denetci.mesgul())
    uygulama.processEvents()
    assert pencere.mesaj.isVisible() and pencere.mesaj.text() == D("lisans.mesaj.ulasilamadi_bekliyor")
    pencere.close()


# ------------------------------------------------------------------ a failed request never takes a valid certificate
# (manager decision 2026-10-07; protocol lines 87/90/93): the same key re-entered offline (the e-mail link clicked
# again) had switched Pro off until the next connection.

def _baska_anahtar(v):
    """A second valid key of the vectors' TEST product (another licence number), signed with the test product seed."""
    import struct

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    parca = lisans.normalize(_anahtar(v)).split("-")
    govde = lisans._b32("".join(parca[2:]))[:lisans._GOVDE_UZUNLUK]
    urun, hat, lisans_no, gun, koltuk = struct.unpack(lisans._GOVDE, govde)
    yeni = struct.pack(lisans._GOVDE, urun, hat, lisans_no + 1, gun, koltuk)
    imza = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(v["test_ozel_tohumlari_hex"]["urun"])).sign(yeni)
    anahtar = f"{parca[0]}-{parca[1]}-" + base64.b32encode(yeni + imza).decode().rstrip("=")
    assert lisans.anahtar_coz(anahtar, urun_ayari.URUN)["lisans_no"] == lisans_no + 1
    return anahtar


def _pro(v, depo):
    depo.anahtar_kaydet(_anahtar(v))
    depo.cevap_isle(Cevap(belge=belge(v, _anahtar(v), int(time.time()))))
    assert depo.durum().durum is Durum.PRO
    return depo.oku()


def _gir(depo, anahtar, monkeypatch, cevap):
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi

    gonderilen = []
    monkeypatch.setattr(etkinlestirme, "etkinlestir",
                        lambda a, m, adres=None: gonderilen.append(a) or (cevap(a) if callable(cevap) else cevap))
    denetci = LisansDenetcisi(depo)
    sonuclar = []
    denetci.sonuc.connect(lambda tur, c: sonuclar.append(tur))
    assert denetci.anahtar_gir(anahtar)
    _bekle(lambda: sonuclar)
    return sonuclar, gonderilen


def test_a_pro_ayni_anahtar_ulasilamiyor_pro_kalir(v, ortam, uygulama, monkeypatch):
    depo, _ = ortam
    once = _pro(v, depo)
    sonuclar, gonderilen = _gir(depo, _anahtar(v), monkeypatch, Cevap(ulasilamadi=True))
    assert sonuclar == ["ulasilamadi"] and gonderilen == [lisans.normalize(_anahtar(v))]
    assert (depo.oku().anahtar, depo.oku().belge) == (once.anahtar, once.belge)
    assert depo.durum().durum is Durum.PRO and ozellikler.lisans_durumu().durum is Durum.PRO


@pytest.mark.parametrize("cevap,beklenen", [(Cevap(ulasilamadi=True), "yeni_anahtar_ulasilamadi"),
                                            (Cevap(sebep="iade"), "yeni_anahtar_reddedildi"),
                                            (Cevap(sebep="koltuk_dolu"), "yeni_anahtar_reddedildi")])
def test_b_pro_farkli_anahtar_basarisiz_eskisi_kalir(v, ortam, uygulama, monkeypatch, cevap, beklenen):
    depo, _ = ortam
    once = _pro(v, depo)
    yeni = _baska_anahtar(v)
    sonuclar, gonderilen = _gir(depo, yeni, monkeypatch, cevap)
    assert sonuclar == [beklenen] and gonderilen == [lisans.normalize(yeni)]   # the request is for the new key
    assert (depo.oku().anahtar, depo.oku().belge, depo.oku().red) == (once.anahtar, once.belge, "")
    assert depo.durum().durum is Durum.PRO


def test_c_pro_farkli_anahtar_basarili_yenisi_yazilir(v, ortam, uygulama, monkeypatch):
    depo, _ = ortam
    _pro(v, depo)
    yeni = _baska_anahtar(v)
    sertifika = belge(v, yeni, int(time.time()))
    sonuclar, _ = _gir(depo, yeni, monkeypatch, Cevap(belge=sertifika, koltuk=3, kullanilan=1))
    assert sonuclar == ["etkinlesti"]
    assert (depo.oku().anahtar, depo.oku().belge) == (lisans.normalize(yeni), sertifika)
    assert depo.durum().durum is Durum.PRO


def test_d_belge_yokken_ag_yok_satir_88(v, ortam, uygulama, monkeypatch):
    """No valid certificate (first activation): the key is stored, Pro does not open, it is retried later."""
    depo, _ = ortam
    sonuclar, _ = _gir(depo, _anahtar(v), monkeypatch, Cevap(ulasilamadi=True))
    assert sonuclar == ["ulasilamadi"] and depo.oku().anahtar == lisans.normalize(_anahtar(v))
    assert depo.oku().belge == "" and depo.durum().durum is Durum.BEKLIYOR


def test_acilanlar_yalniz_hazir_pro_ozellikler():
    from webproof import ceviri
    from webproof.arayuz.lisans_penceresi import acilan_ozellikler

    ceviri.yukle("tr")
    metin = acilan_ozellikler()
    for o in ozellikler.HEPSI.values():
        assert (ceviri.D(f"ozellik.{o.kod}.ad") in metin) == (o.pro and o.hazir), o.kod


# ------------------------------------------------------------------ activation link (5.16.5 [M])

def test_bag_pencereyi_doldurur_etkinlestirmez(v, ortam, uygulama, monkeypatch):
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi

    depo, _ = ortam
    cagri = []
    monkeypatch.setattr(etkinlestirme, "etkinlestir", lambda *a: cagri.append(a))
    bag = f"gelkansoft-{v['urun_ayari']['SITE_KODU']}://etkinlestir?anahtar={_anahtar(v)}"
    anahtar = lisans.baglanti_anahtari(["program.exe", bag], urun_ayari.URUN)
    pencere = LisansPenceresi(LisansDenetcisi(depo), anahtar=anahtar)
    assert pencere.girdi.toPlainText() == lisans.normalize(_anahtar(v)) and pencere.etkinlestir.isEnabled()
    assert cagri == [] and depo.oku().anahtar == ""  # nothing activated, nothing stored until the user clicks


@pytest.mark.parametrize("bag", ["gelkansoft-deneme://etkinlestir?anahtar=DN-1-BOZUK",
                                 "gelkansoft-baska://etkinlestir?anahtar=X", "https://ornek.com/?anahtar=X",
                                 "gelkansoft-deneme://sil?anahtar=X"])
def test_bozuk_bag_yok_sayilir(ortam, bag):
    assert lisans.baglanti_anahtari(["program.exe", bag], urun_ayari.URUN) is None


def test_ikinci_ornek_bagi_iletir(v, ortam, uygulama, monkeypatch):
    """The running copy gets the key over the per-user pipe and fills its licence window; a forged key is dropped."""
    from webproof import main

    monkeypatch.setattr(main, "_soket_adi", lambda: "Proofshot-test-borusu")
    acilan, gosterilen = [], []

    class Pencere:
        def lisansi_ac(self, anahtar):
            acilan.append(anahtar)

        def pencereyi_goster(self):
            gosterilen.append(True)

    def ikinci_ornek(anahtar):
        """The second copy is another process in real use: here another thread, so this one keeps serving."""
        sonuc = []
        is_parcacigi = threading.Thread(target=lambda: sonuc.append(main._calisana_ilet(anahtar)))
        is_parcacigi.start()
        _bekle(lambda: sonuc)
        is_parcacigi.join()
        return sonuc[0]

    uygulama.ana_pencere = Pencere()
    try:
        main._istekleri_dinle(uygulama)
        assert ikinci_ornek(lisans.normalize(_anahtar(v)))
        _bekle(lambda: acilan)
        assert acilan == [lisans.normalize(_anahtar(v))]
        assert ikinci_ornek("DN-1-SAHTE")
        # waitForBytesWritten alone reported failure in ~2 of 100 delivered messages: every send must say True
        assert all(ikinci_ornek(None) for _ in range(20))
        _bekle(lambda: len(gosterilen) == 21)
        assert acilan == [lisans.normalize(_anahtar(v))]  # the forged key only brought the window forward
    finally:
        uygulama.goster_sunucusu.close()
        del uygulama.ana_pencere


def test_acik_lisans_penceresi_ikinci_bagla_doldurulur(v, ortam, uygulama, monkeypatch):
    """A second link while the licence window is open fills that window instead of stacking another one."""
    from PySide6.QtCore import QTimer

    from webproof.arayuz.ana_pencere import AnaPencere
    from webproof.arayuz.lisans_denetcisi import LisansDenetcisi
    from webproof.arayuz.lisans_penceresi import LisansPenceresi
    from webproof.sistem import ayarlar

    depo, _ = ortam
    ana = AnaPencere(dict(ayarlar.VARSAYILAN), LisansDenetcisi(depo))
    ana.move(-4000, -4000)
    goruldu = []

    def ikinci_bag():
        ana.lisansi_ac("PS-1-IKINCI")
        goruldu.append([p.girdi.toPlainText() for p in ana.findChildren(LisansPenceresi) if p.isVisible()])
        for p in ana.findChildren(LisansPenceresi):
            p.reject()

    QTimer.singleShot(200, ikinci_bag)
    ana.lisansi_ac("PS-1-ILK")  # modal: returns when ikinci_bag closes it
    assert goruldu == [["PS-1-IKINCI"]]
    ana.close()
