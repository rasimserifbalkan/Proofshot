"""Site kit (start-up instructions 10.1): the site text says only what the code does ([M]).

The Free/Pro table and the price come from ozellikler.py, the privacy summary is the program's own sentence, no
forbidden claim appears, TR and EN have the same sections, the licence table matches the third-party list and every
image the text names exists.
"""

import re
from pathlib import Path

import pytest

from webproof import ceviri, ozellikler

KOK = Path(__file__).resolve().parent.parent
KIT = KOK / "site-bilgileri"
BASLIKLAR = {"tr": ("Ücretsiz / Pro tablosu", "Fiyat notu", "Gizlilik", "Lisanslar tablosu", "Görsel alt metinleri"),
             "en": ("Free / Pro table", "Price note", "Privacy", "Licenses table", "Image alt texts")}
# Claims the product cannot make (CLAUDE.md [M], .claude/rules/delil.md; manager 2026-09-30). A question ("... mi?")
# is allowed: the FAQ answers it with "no tool can guarantee that".
YASAK = {
    "tr": [r"mühür", r"mahkemede (geçerli|kabul edilir)(?! mi)", r"eidas", r"kırılmaz", r"tek görüntü",
           r"\d+\s?%|%\s?\d+", r"garanti eder"],
    "en": [r"\bseal", r"admissible", r"legally binding", r"eidas", r"unbreakable", r"one image", r"\d+\s?%",
           r"guarantees"],
}


def _metin(dil):
    return (KIT / "urun" / f"site-metni-{dil}.md").read_text(encoding="utf-8")


def _bolum(metin, baslik):
    return metin.split(f"\n## {baslik}\n", 1)[1].split("\n## ", 1)[0]


def _tablo(bolum):
    """Rows of the first markdown table in the section, header and separator left out."""
    satirlar = [s for s in bolum.splitlines() if s.startswith("|")]
    return [[h.strip() for h in s.strip("|").split("|")] for s in satirlar[2:]]


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_ucretsiz_pro_tablosu_koddan(dil):
    ceviri.yukle(dil)
    satirlar = _tablo(_bolum(_metin(dil), BASLIKLAR[dil][0]))
    pro_satirlari = {ad for ad, ucretsiz, pro in satirlar if ucretsiz == "—" and pro == "✓"}
    ucretsiz_satirlari = {ad for ad, ucretsiz, pro in satirlar if ucretsiz == "✓" and pro == "✓"}
    assert pro_satirlari == {ceviri.D(f"ozellik.{o.kod}.ad") for o in ozellikler.HEPSI.values() if o.pro and o.hazir}
    assert {ceviri.D(f"ozellik.{o.kod}.ad") for o in ozellikler.HEPSI.values() if not o.pro} <= ucretsiz_satirlari
    assert len(satirlar) == len(pro_satirlari) + len(ucretsiz_satirlari)   # no row outside the two kinds
    sira = [ad for ad, _, _ in satirlar]
    assert all(sira.index(u) < sira.index(p) for u in ucretsiz_satirlari for p in pro_satirlari)   # free rows first


@pytest.mark.parametrize("dil,fiyat", [("tr", "14,44 $"), ("en", "$14.44")])
def test_fiyat_notu_koddan(dil, fiyat):
    from webproof.arayuz import pro_sayfasi

    ceviri.yukle(dil)
    notu = _bolum(_metin(dil), BASLIKLAR[dil][1])
    assert pro_sayfasi.fiyat_metni() in notu and notu.strip().startswith(fiyat)
    assert str(ozellikler.IADE_GUN) in notu


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_gizlilik_ozeti_programin_cumlesi(dil):
    ceviri.yukle(dil)
    gizlilik = _bolum(_metin(dil), BASLIKLAR[dil][2])
    assert ceviri.D("hakkinda.gizlilik_cumlesi") in gizlilik   # word for word (5.16.8)
    assert "SmartScreen" in gizlilik and "Paddle" in gizlilik


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_yasak_ifade_yok(dil):
    metin = _metin(dil).lower()
    for kalip in YASAK[dil]:
        assert not re.search(kalip, metin), kalip


def test_tr_en_ayni_bolumler():
    bolumler = {dil: re.findall(r"^## ", _metin(dil), re.M) for dil in ("tr", "en")}
    assert len(bolumler["tr"]) == len(bolumler["en"]) == 11


def test_lisans_tablosu_ucuncu_taraf_listesiyle_ayni():
    liste = _tablo((KIT / "yasal" / "third-party-en.md").read_text(encoding="utf-8"))   # its one table
    beklenen = {(s[1], s[2], s[3]) for s in liste}   # version, licence, source
    for dil in ("tr", "en"):
        tablo = _tablo(_bolum(_metin(dil), BASLIKLAR[dil][3]))
        assert {(s[1], s[2], s[3]) for s in tablo} == beklenen, dil


def test_python_openssl_satiri_derleyen_pythonla_ayni():
    """Python's own OpenSSL (libssl-3.dll, libcrypto-3.dll in the program folder) has its own licence row, apart from the
    copy inside cryptography; its version is the one of the Python that builds the program, so a Python update cannot
    leave the row stale (manager 2026-10-09)."""
    import ssl

    surum = re.search(r"OpenSSL (\d+\.\d+\.\d+)", ssl.OPENSSL_VERSION).group(1)
    tablolar = [_tablo((KIT / "yasal" / "third-party-en.md").read_text(encoding="utf-8"))]
    tablolar += [_tablo(_bolum(_metin(dil), BASLIKLAR[dil][3])) for dil in ("tr", "en")]
    for tablo in tablolar:
        satir = [s for s in tablo if s[0].startswith("OpenSSL ")]
        assert len(satir) == 1, tablo
        assert satir[0][0].startswith(f"OpenSSL {surum} (") and satir[0][1] == surum
        assert "libssl-3.dll" in satir[0][0] and "libcrypto-3.dll" in satir[0][0]
        assert any(s[0].startswith("cryptography") for s in tablo)   # its own embedded copy stays a separate row


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_adlanan_gorseller_var(dil):
    adlar = [s[0].strip("`") for s in _tablo(_bolum(_metin(dil), BASLIKLAR[dil][4]))]
    assert len(adlar) == 8
    for ad in adlar:
        koyu = ad.replace(".png", "-koyu.png")
        assert (KIT / "gorseller" / ad).is_file(), ad
        if ad.startswith("ekran-"):
            assert (KIT / "gorseller" / koyu).is_file(), koyu
