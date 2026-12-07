"""Timestamp chain (Windows CryptoAPI) and the package stamping flow.

The chain is checked at genTime: a certificate that is invalid at a later date (here: the year 2100,
after every TSA certificate has expired) still validates for a stamp made while it was valid. Which roots
Windows trusts depends on the machine, so trust results are only asserted where they are certain."""

import datetime
import json
import shutil
import sys
from pathlib import Path

import pytest

from webproof.cekirdek import rfc3161 as r
from webproof.sistem import paket, tsa

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows certificate engine")

VEKTOR = Path(__file__).resolve().parent / "vektorler" / "tsa"
BILGI = json.loads((VEKTOR / "vektorler.json").read_text(encoding="utf-8"))
OZET_HEX = BILGI["ozet_hex"]
TSALAR = sorted(BILGI["yanitlar"])
SONRA = datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc)


def _imzaci(ad):
    damga = r.yanit_coz((VEKTOR / f"{ad}.tsr").read_bytes(), bytes.fromhex(OZET_HEX), None)
    return damga, r.imza_dogrula(damga)


@pytest.mark.parametrize("bitler,beklenen", [
    (0, "guvenilir"), (0x40, "guvenilir"), (0x20, "kok_guvenilmez"), (0x10000, "eksik_zincir"),
    (0x10020, "eksik_zincir"), (0x1, "gecersiz"), (0x21, "gecersiz"), (0x8, "gecersiz"), (0x10, "gecersiz"),
])
def test_durum_adi(bitler, beklenen):
    from webproof.sistem import zincir

    assert zincir.durum_adi(bitler) == beklenen


def test_freetsa_koku_windows_tarafindan_guvenilmez():
    from webproof.sistem import zincir

    damga, imzaci = _imzaci("freetsa")
    assert zincir.dogrula(imzaci.sertifika, imzaci.digerleri, damga.zaman).durum != "guvenilir"


def test_dogrulama_zamani_damga_zamanidir():
    """Trusted at genTime, invalid at 2100: the check uses the stamp's time, so a stamp outlives the
    expiry of its signing certificate."""
    from webproof.sistem import zincir

    guvenilen = 0
    for ad in TSALAR:
        damga, imzaci = _imzaci(ad)
        if zincir.dogrula(imzaci.sertifika, imzaci.digerleri, damga.zaman).durum != "guvenilir":
            continue  # root not trusted / not cached on this machine
        guvenilen += 1
        sonra = zincir.dogrula(imzaci.sertifika, imzaci.digerleri, SONRA)
        assert sonra.durum == "gecersiz" and sonra.hata_bitleri & zincir.ZAMAN_GECERSIZ
    if not guvenilen:
        pytest.skip("no TSA root trusted in this machine's Windows store")


@pytest.fixture
def damgali_paket(tmp_path):
    for ad in TSALAR:
        shutil.copy(VEKTOR / f"{ad}.tsr", tmp_path / f"damga-{ad}.tsr")
    return tmp_path


def test_kayitli_damgalar_dogrulanir(damgali_paket):
    sonuclar = paket.damgalari_dogrula(damgali_paket, OZET_HEX)
    assert [s.tsa for s in sonuclar] == TSALAR and all(s.gecerli and s.zaman for s in sonuclar)


def test_baska_manifestin_damgasi_gecersiz(damgali_paket):
    assert not any(s.gecerli for s in paket.damgalari_dogrula(damgali_paket, "0" * 64))


def test_kurcalanan_damga_dosyasi_gecersiz(damgali_paket):
    """One bit changed inside the signed TSTInfo (not in the unsigned certificate bag, whose change does
    not affect validity)."""
    yol = damgali_paket / "damga-digicert.tsr"
    ham = bytearray(yol.read_bytes())
    tst = r.yanit_coz(bytes(ham), bytes.fromhex(OZET_HEX), None).tstinfo
    ham[bytes(ham).index(tst) + len(tst) - 1] ^= 0x01
    yol.write_bytes(bytes(ham))
    sonuc = {s.tsa: s for s in paket.damgalari_dogrula(damgali_paket, OZET_HEX)}
    assert not sonuc["digicert"].gecerli and sonuc["freetsa"].gecerli


def test_damgala_bir_tsa_dusse_digerleri_devam_eder_ve_uzerine_yazmaz(tmp_path, monkeypatch):
    def sahte(ozet, adres, zaman_asimi=tsa.ZAMAN_ASIMI):
        if adres == "yok":
            raise OSError("unreachable")
        ham = (VEKTOR / "digicert.tsr").read_bytes()
        damga = r.yanit_coz(ham, ozet, None)
        return ham, damga, r.imza_dogrula(damga)

    monkeypatch.setattr(tsa, "damga_al", sahte)
    sonuc = paket.damgala(tmp_path, OZET_HEX, [("dusuk", "yok"), ("digicert", "var")])
    assert [(s.tsa, s.gecerli) for s in sonuc] == [("dusuk", False), ("digicert", True)]
    assert (tmp_path / "damga-digicert.tsr").read_bytes() == (VEKTOR / "digicert.tsr").read_bytes()
    with pytest.raises(FileExistsError):
        paket.damgala(tmp_path, OZET_HEX, [("digicert", "var")])


@pytest.mark.ag
def test_canli_paket_damgalama(tmp_path):
    (tmp_path / "ekran.png").write_bytes(b"\x89PNG test")
    _, ozet = paket.manifest_yaz(tmp_path, "2026-09-29T20:00:00+00:00", "Proofshot", "0.1.0")
    sonuc = paket.damgala(tmp_path, ozet, tsa.VARSAYILAN)
    assert all(s.gecerli for s in sonuc)
    assert all(s.gecerli for s in paket.damgalari_dogrula(tmp_path, ozet))
    _, farklar, _ = paket.dogrula(tmp_path)
    assert all(f.durum == "ayni" for f in farklar)  # the .tsr files are not "extra"
