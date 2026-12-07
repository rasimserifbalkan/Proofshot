import json
import logging
from datetime import datetime, timezone

import pytest

from webproof.cekirdek import vaka
from webproof.sistem import vakalar


@pytest.mark.parametrize("ad,beklenen", [
    ("2026-014 Müvekkil A – hakaret", "2026-014 Müvekkil A – hakaret"),
    ('a/b\\c:d*e?f"g<h>i|j', "a-b-c-d-e-f-g-h-i-j"),
    ("  çok   boşluklu   ad  ", "çok boşluklu ad"),
    ("sonu noktalı...", "sonu noktalı"),
    ("CON", "CON_"),
    ("com1.txt", "com1.txt_"),
])
def test_klasor_adi(ad, beklenen):
    assert vaka.klasor_adi(ad) == beklenen


@pytest.mark.parametrize("ad", ["", "   ", "///", "..."])
def test_kullanilamayan_ad(ad):
    with pytest.raises(vaka.GecersizAd):
        vaka.klasor_adi(ad)


def test_uzun_ad_kisalir():
    assert len(vaka.klasor_adi("x" * 300)) == vaka.AZAMI_UZUNLUK


def test_veri_oku_gidis_donus():
    assert vaka.oku(vaka.veri(" Dava  1 ", "2026-09-27T10:00:00+00:00")) == ("Dava 1", "2026-09-27T10:00:00+00:00")


@pytest.mark.parametrize("bozuk", [[], {"bicim": 2, "ad": "x", "olusturma": "y"}, {"bicim": 1, "ad": ""}])
def test_tanimadigi_vaka_dosyasi(bozuk):
    with pytest.raises(ValueError):
        vaka.oku(bozuk)


def test_olustur_ve_listele(tmp_path):
    kok = tmp_path / "Vakalar"  # does not exist yet
    assert vakalar.listele(kok) == []
    ilk = vakalar.olustur(kok, "Dava A", datetime(2026, 9, 1, tzinfo=timezone.utc))
    ikinci = vakalar.olustur(kok, "Dava A", datetime(2026, 9, 2, tzinfo=timezone.utc))
    assert ilk.yol.name == "Dava A" and ikinci.yol.name == "Dava A (2)"  # nothing overwritten
    assert json.loads((ilk.yol / vaka.DOSYA).read_text(encoding="utf-8"))["bicim"] == vaka.BICIM
    assert [v.yol for v in vakalar.listele(kok)] == [ikinci.yol, ilk.yol]  # newest first


def test_bozuk_vaka_atlanir_ve_gunlukte_ad_yok(tmp_path, caplog):
    vakalar.olustur(tmp_path, "Sağlam")
    bozuk = tmp_path / "Müvekkil Gizli"
    bozuk.mkdir()
    (bozuk / vaka.DOSYA).write_text("{bozuk", encoding="utf-8")
    (tmp_path / "vaka olmayan klasör").mkdir()
    with caplog.at_level(logging.WARNING):
        assert [v.ad for v in vakalar.listele(tmp_path)] == ["Sağlam"]
    assert "Gizli" not in caplog.text and str(tmp_path) not in caplog.text
