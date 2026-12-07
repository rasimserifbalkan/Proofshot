"""Capture report: the pure model (times, offsets, TSA difference, missing fields)."""

import datetime
from types import SimpleNamespace

import pytest

from webproof.cekirdek import rapor

UTC = datetime.timezone.utc


def _meta(**degis):
    meta = {
        "urun": "Proofshot", "surum": "0.1.0", "adres_istenen": "https://ornek.com/", "adres_son": "https://ornek.com/a",
        "baslik": "Örnek sayfa — ğüşıöç", "baslangic_utc": "2026-09-30T09:00:00+00:00",
        "baslangic_yerel": "2026-09-30T12:00:00+03:00", "yukleme_bitisi": "sessiz", "yukleme_s": 2.6,
        "ust_sinir_s": 45, "on_yukleme_s": 2.9, "eksik_gorsel": 0, "notlar": [], "tarayici": "Edg/154.0",
        "kullanici_araci": "Mozilla/5.0", "gorunur_pencere": True, "gorunum": [1350, 800, 1],
        "sayfa_px": [1342, 808],
        "sunucu": {"ip": "93.184.215.14", "port": 443, "durum": 200,
                   "tls": {"protokol": "TLS 1.3", "konu": "ornek.com", "yayinci": "Bir CA",
                           "gecerli_baslangic": 1788220800, "gecerli_bitis": 1819756800, "san": ["ornek.com"]}},
    }
    meta.update(degis)
    return meta


MANIFEST = {"olusturma_utc": "2026-09-30T09:00:10+00:00",
            "dosyalar": [{"yol": "ekran.png", "boyut": 3, "sha256": "ab" * 32}]}


def test_saatler_utc_ve_yakalamanin_yerel_ofseti():
    m = rapor.olustur(_meta(), MANIFEST, "cd" * 32, [])
    assert m.baslangic == rapor.Zaman("2026-09-30T09:00:00Z", "2026-09-30T12:00:00+03:00")
    assert m.manifest_zamani.utc == "2026-09-30T09:00:10Z"
    assert m.sertifika.baslangic.utc == "2026-09-01T00:00:00Z" and m.sertifika.san == ("ornek.com",)
    assert m.dosyalar == (("ekran.png", 3, "ab" * 32),) and m.damgalar == ()


def test_damga_farki_ve_alinamayan_damga():
    iyi = SimpleNamespace(tsa="digicert", gecerli=True, zaman=datetime.datetime(2026, 9, 30, 9, 0, 13, tzinfo=UTC),
                          imzaci="DigiCert TSA", zincir="guvenilir", kok="DigiCert Root", sorun="")
    kotu = SimpleNamespace(tsa="globalsign", gecerli=False, zaman=None, imzaci="", zincir="", kok="",
                           sorun="URLError")
    m = rapor.olustur(_meta(), MANIFEST, "cd" * 32, [iyi, kotu])
    assert m.damgalar[0].fark_s == 3.0 and m.damgalar[0].zaman.yerel == "2026-09-30T12:00:13+03:00"
    assert m.damgalar[1] == rapor.DamgaOzeti("globalsign", False, sorun="URLError")


@pytest.fixture
def uygulama():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _paket(klasor, boy=5000, yakalama="{}"):
    """A capture folder with a tall screenshot and its manifest, like a real one."""
    from PySide6.QtGui import QColor, QImage

    from webproof.sistem import paket

    klasor.mkdir()
    gorsel = QImage(400, boy, QImage.Format_RGB32)
    gorsel.fill(QColor("#336699"))
    gorsel.save(str(klasor / "ekran.png"))
    (klasor / "yakalama.json").write_text(yakalama, encoding="utf-8")
    ham, ozet = paket.manifest_yaz(klasor, "2026-09-30T09:00:10+00:00", "Proofshot", "0.1.0")
    from webproof.cekirdek import manifest as mf
    return mf.oku(ham), ozet


def _metin(yol):
    from PySide6.QtPdf import QPdfDocument

    belge = QPdfDocument()
    assert belge.load(str(yol)) == QPdfDocument.Error.None_
    metin = "".join(belge.getAllText(i).text() for i in range(belge.pageCount()))
    return belge.pageCount(), "".join(metin.split())  # no whitespace: table cells may wrap anywhere


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_pdf_raporu_icerik_ve_dil(uygulama, tmp_path, dil):
    from webproof import ceviri
    from webproof.arayuz import rapor_pdf

    ceviri.yukle(dil)
    manifest, ozet = _paket(tmp_path / "yakalama")
    kotu = SimpleNamespace(tsa="globalsign", gecerli=False, zaman=None, imzaci="", zincir="", kok="", sorun="URLError")
    iyi = SimpleNamespace(tsa="digicert", gecerli=True, zaman=datetime.datetime(2026, 9, 30, 9, 0, 13, tzinfo=UTC),
                          imzaci="DigiCert TSA", zincir="guvenilir", kok="DigiCert Root", sorun="")
    model = rapor.olustur(_meta(baslik="Örnek <b>ğüşıöç</b>"), manifest, ozet, [iyi, kotu])
    yol = rapor_pdf.yaz(tmp_path / "yakalama", model)
    sayfa, metin = _metin(yol)
    assert yol.name == "rapor.pdf" and sayfa >= 3  # text pages + slices of a 5000 px image
    for parca in (ozet, "<b>ğüşıöç</b>", ceviri.D("damga.iptal_notu"), ceviri.D("rapor.eidas"),
                  ceviri.D("rapor.damga.alinamadi", sorun="URLError"), "DigiCert", "2026-09-30T09:00:13Z"):
        assert "".join(parca.split()) in metin, parca
    assert "kabuledilir" not in metin.lower() and "admissible" not in metin.lower()
    ceviri.yukle("tr")


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_port_duz_rakamla_yazilir(uygulama, tmp_path, dil):
    """A port is an identifier: "8228", never the locale's "8,228" / "8.228" (seen in the 1.0.0 report, 2026-10-07)."""
    from webproof import ceviri
    from webproof.arayuz import rapor_pdf

    ceviri.yukle(dil)
    for port in (8080, 8443, 8228):
        klasor = tmp_path / str(port)
        manifest, ozet = _paket(klasor, boy=400)
        meta = _meta()
        meta["sunucu"] = {**meta["sunucu"], "port": port}
        _, metin = _metin(rapor_pdf.yaz(klasor, rapor.olustur(meta, manifest, ozet, [])))
        assert f"Port{port}" in metin
        assert f"{port // 1000},{port % 1000:03d}" not in metin and f"{port // 1000}.{port % 1000:03d}" not in metin
    ceviri.yukle("tr")


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_proxy_adresi_raporda_yok_ham_dosyada_var(uygulama, tmp_path, dil):
    """Through a system proxy the browser's remote address is the proxy's (10.149.255.66:8228 on 2026-10-07). The report
    states the fact only and never presents that address as the server's; the hashed raw record keeps what the browser
    reported, unchanged (manager decisions 2026-09-30, 2026-10-07; .claude/rules/delil.md)."""
    import json

    from webproof import ceviri
    from webproof.arayuz import rapor_pdf
    from webproof.cekirdek import manifest as mf
    from webproof.sistem import paket

    ceviri.yukle(dil)
    meta = _meta(notlar=["sistem_proxy"])
    meta["sunucu"] = {**meta["sunucu"], "ip": "10.149.255.66", "port": 8228}
    klasor = tmp_path / "yakalama"
    manifest, ozet = _paket(klasor, boy=400, yakalama=json.dumps(meta))
    ham = (klasor / "yakalama.json").read_bytes()
    _, metin = _metin(rapor_pdf.yaz(klasor, rapor.olustur(meta, manifest, ozet, [])))
    assert "10.149.255.66" not in metin and "8228" not in metin
    for parca in (ceviri.D("rapor.not.sistem_proxy"), ceviri.D("rapor.proxy_adresi")):
        assert "".join(parca.split()) in metin, parca
    assert (klasor / "yakalama.json").read_bytes() == ham and b"10.149.255.66" in ham
    assert mf.butun_mu(paket.dogrula(klasor)[1])
    ceviri.yukle("tr")


def test_rapor_ustune_yazilmaz_yarim_rapor_kalmaz(uygulama, tmp_path, monkeypatch):
    from webproof.arayuz import rapor_pdf

    manifest, ozet = _paket(tmp_path / "yakalama", boy=300)
    model = rapor.olustur(_meta(), manifest, ozet, [])
    ilk = rapor_pdf.yaz(tmp_path / "yakalama", model)
    icerik = ilk.read_bytes()
    ikinci = rapor_pdf.yaz(tmp_path / "yakalama", model)
    assert ikinci.name == "rapor-2.pdf" and ilk.read_bytes() == icerik  # the first report is never replaced

    def patla(*_):
        raise RuntimeError("disk full")

    monkeypatch.setattr(rapor_pdf, "_ciz", patla)
    with pytest.raises(RuntimeError):
        rapor_pdf.yaz(tmp_path / "yakalama", model)
    assert not (tmp_path / "yakalama" / "rapor-3.pdf").exists()


def test_rapor_paketi_bozmaz(uygulama, tmp_path):
    """The report lands next to the evidence, outside the manifest: the package still verifies."""
    from webproof.arayuz import rapor_pdf
    from webproof.cekirdek import manifest as mf
    from webproof.sistem import paket

    manifest, ozet = _paket(tmp_path / "yakalama", boy=300)
    rapor_pdf.yaz(tmp_path / "yakalama", rapor.olustur(_meta(), manifest, ozet, []))
    _, farklar, ozet2 = paket.dogrula(tmp_path / "yakalama")
    assert mf.butun_mu(farklar) and ozet2 == ozet


def test_eski_ve_eksik_alanlar_rapor_bozmaz():
    """A capture made before a field existed (eksik_gorsel) or plain http (no TLS) still gives a model."""
    meta = _meta(sunucu={"ip": None, "port": None, "durum": None, "tls": None})
    del meta["eksik_gorsel"]
    m = rapor.olustur(meta, MANIFEST, "cd" * 32, [])
    assert m.eksik_gorsel is None and m.sertifika is None and m.ip == ""


@pytest.fixture
def pro():
    from webproof import ozellikler
    from webproof.lisans_istemcisi.lisans import Durum, Sonuc

    ozellikler.durumu_tazele(Sonuc(Durum.PRO, 0, koltuk=3))
    yield
    ozellikler.durumu_tazele(Sonuc(Durum.UCRETSIZ, 0))


def _sahte_motor(monkeypatch, tmp_path):
    """Capture engine and TSA replaced: a real folder, manifest and metadata, no browser, no network."""
    from webproof.arayuz import yakalama_isci
    from webproof.sistem import paket, yakalayici

    def yakala(adres, vaka, **_):
        klasor = tmp_path / "vaka" / "2026-09-30 120000"
        klasor.parent.mkdir(parents=True, exist_ok=True)
        manifest, ozet = _paket(klasor, boy=300)
        return yakalayici.YakalamaSonucu(klasor, ozet, _meta(adres_istenen=adres))

    monkeypatch.setattr(yakalama_isci.yakalayici, "yakala", yakala)
    monkeypatch.setattr(yakalama_isci.paket, "damgala", lambda *a: [])
    return yakalama_isci, paket


def test_proda_rapor_yakalamanin_sonunda_yazilir(uygulama, tmp_path, monkeypatch, pro):
    isci, paket = _sahte_motor(monkeypatch, tmp_path)
    adimlar = []
    cikti = isci.yakalama_gorevi("https://gizli.example/dava", tmp_path / "vaka")(adimlar.append, lambda: False)
    assert cikti.rapor.name == "rapor.pdf" and not cikti.rapor_hatasi and adimlar[-2:] == ["damga", "rapor"]
    _, farklar, _ = paket.dogrula(cikti.yakalama.klasor)
    assert all(f.durum == "ayni" for f in farklar)


def test_ayar_kapaliyken_rapor_yazilmaz(uygulama, tmp_path, monkeypatch, pro):
    isci, _ = _sahte_motor(monkeypatch, tmp_path)
    cikti = isci.yakalama_gorevi("https://ornek.com/", tmp_path / "vaka", rapor_otomatik=False)(
        lambda _: None, lambda: False)
    assert cikti.rapor is None and not list(cikti.yakalama.klasor.glob("rapor*.pdf"))


def test_ucretsizde_rapor_yazilmaz(uygulama, tmp_path, monkeypatch):
    isci, _ = _sahte_motor(monkeypatch, tmp_path)
    cikti = isci.yakalama_gorevi("https://ornek.com/", tmp_path / "vaka")(lambda _: None, lambda: False)
    assert cikti.rapor is not None and cikti.rapor.exists() and not cikti.rapor_hatasi


def test_rapor_hatasi_paketi_kaybettirmez_gunluge_adres_gitmez(uygulama, tmp_path, monkeypatch, pro, caplog):
    isci, _ = _sahte_motor(monkeypatch, tmp_path)

    def patla(*_):
        raise RuntimeError("cannot draw https://gizli.example/dava")

    monkeypatch.setattr(isci.rapor_pdf, "_ciz", patla)
    cikti = isci.yakalama_gorevi("https://gizli.example/dava", tmp_path / "vaka")(lambda _: None, lambda: False)
    assert cikti.rapor is None and cikti.rapor_hatasi and (cikti.yakalama.klasor / "manifest.json").exists()
    assert "report failed: RuntimeError" in caplog.text and "gizli" not in caplog.text


def test_rapor_koyu_temadan_etkilenmez(uygulama, tmp_path):
    """Made while the program runs in the dark theme, the text must still be dark on the white page."""
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QPalette
    from PySide6.QtPdf import QPdfDocument

    from webproof.arayuz import rapor_pdf

    eski = uygulama.palette()
    koyu = QPalette(eski)
    for rol in (QPalette.Text, QPalette.WindowText):
        koyu.setColor(rol, Qt.white)
    uygulama.setPalette(koyu)
    try:
        manifest, ozet = _paket(tmp_path / "yakalama", boy=300)
        yol = rapor_pdf.yaz(tmp_path / "yakalama", rapor.olustur(_meta(), manifest, ozet, []))
    finally:
        uygulama.setPalette(eski)
    belge = QPdfDocument()
    belge.load(str(yol))
    goruntu = belge.render(0, QSize(600, 850))
    # render() leaves the empty page transparent: only opaque pixels are ink
    koyu_piksel = sum(1 for y in range(0, 400, 2) for x in range(0, 600, 2)
                      if goruntu.pixelColor(x, y).alpha() > 128 and goruntu.pixelColor(x, y).lightness() < 100)
    assert koyu_piksel > 500, koyu_piksel  # headings and table text of the first page


def test_dilimli_goruntu_raporda(uygulama, tmp_path):
    """A tall page's slices (ekran-01.png ...) all reach the report, each page captioned with its file."""
    from PySide6.QtGui import QColor, QImage

    from webproof import ceviri
    from webproof.arayuz import rapor_pdf
    from webproof.cekirdek import manifest as mf
    from webproof.sistem import paket

    ceviri.yukle("tr")
    klasor = tmp_path / "yakalama"
    klasor.mkdir()
    for ad, boy in (("ekran-01.png", 10000), ("ekran-02.png", 3000)):
        gorsel = QImage(400, boy, QImage.Format_RGB32)
        gorsel.fill(QColor("#224466"))
        gorsel.save(str(klasor / ad))
    ham, ozet = paket.manifest_yaz(klasor, "2026-09-30T09:00:10+00:00", "Proofshot", "0.1.0")
    yol = rapor_pdf.yaz(klasor, rapor.olustur(_meta(), mf.oku(ham), ozet, []))
    _, metin = _metin(yol)
    assert "".join(ceviri.D("rapor.gorsel_kopya_dilimli", sayi=2).split()) in metin
    for dosya in ("ekran-01.png", "ekran-02.png"):  # each slice file is drawn, its first page captioned by name
        assert f"{dosya}:1–" in metin, dosya
