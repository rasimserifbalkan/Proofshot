"""Shared licence client: unchanged copy, passes the shared vectors, and a broken licence file or a
modified exe only switches Pro off (principle 3, [M])."""

import filecmp
import subprocess
import sys
from pathlib import Path

import pytest

from webproof import ozellikler
from webproof.lisans_istemcisi import lisans, urun_ayari
from webproof.sistem import derleme, lisans_deposu, makine

KOPYA = Path(__file__).resolve().parent.parent / "webproof" / "lisans_istemcisi"
ASIL = Path(r"D:\Projects\gelkansoft.com\koruma\istemci")
ORTAK = ("__init__.py", "ed25519.py", "lisans.py", "etkinlestirme.py")
asil_yok = pytest.mark.skipif(not ASIL.is_dir(), reason="gelkansoft.com repository not on this machine")


@asil_yok
def test_ortak_dosyalar_birebir():
    assert all(filecmp.cmp(ASIL / "lisans_istemcisi" / ad, KOPYA / ad, shallow=False) for ad in ORTAK)


@asil_yok
def test_ortak_vektorler_geciyor():
    sonuc = subprocess.run([sys.executable, str(ASIL / "testler" / "test_istemci.py"), "--klasor", str(KOPYA)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert sonuc.returncode == 0, sonuc.stdout[-2000:]
    assert "kontrol gecti" in sonuc.stdout


def test_urun_ayari_kayitli_kimlikler_ve_acik_anahtarlar():
    assert (urun_ayari.SITE_KODU, urun_ayari.URUN_KODU, urun_ayari.ON_EK) == ("proofshot", 5, "PS")
    assert len(urun_ayari.URUN) == 32 and urun_ayari.URUN.hex().startswith("7b9a6b")  # lisans-standardi.md 3
    assert all(len(a) == 32 for a in urun_ayari.ETKINLESTIRME.values()) and 1 in urun_ayari.ETKINLESTIRME


def test_baska_urunun_anahtari_reddedilir():
    """A key signed for another product never opens Proofshot (prefix/product code/signature)."""
    assert lisans.anahtar_coz("PG-1-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", urun_ayari.URUN) is None


@pytest.fixture
def depo(tmp_path, monkeypatch):
    saat = {"deger": 0}
    monkeypatch.setattr(makine, "son_zaman_oku", lambda: saat["deger"])
    monkeypatch.setattr(makine, "son_zaman_yaz", lambda d: saat.update(deger=d))  # registry untouched
    monkeypatch.setattr(makine, "guid", lambda: "12345678-aaaa-bbbb-cccc-1234567890ab")
    return lisans_deposu.LisansDeposu(tmp_path / "lisans.json")


def test_kaynaktan_gelistirici(depo):
    assert depo.durum(simdi=1_800_000_000).durum is lisans.Durum.GELISTIRICI


@pytest.mark.parametrize("icerik", [b"\xff\xfe{bozuk", b"[1,2]", b'{"anahtar": 5}', b""])
def test_bozuk_lisans_dosyasi_cokertmez_pro_kapali(depo, monkeypatch, icerik):
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)  # as the exe would see it
    depo.yol.write_bytes(icerik)
    sonuc = depo.durum(simdi=1_800_000_000)
    ozellikler.durumu_tazele(sonuc)
    assert ozellikler.pro_acik()
    assert ozellikler.kullanilabilir("ekran_goruntusu") == ozellikler.HEPSI["ekran_goruntusu"].hazir


def test_derlenmis_exede_butunluk_yokken_pro_kapali(depo, monkeypatch):
    """Phase 5 integrity check not written: a compiled build must not open Pro on trust."""
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    depo.yol.write_text('{"anahtar": "PS-1-XXXX"}', encoding="utf-8")
    assert depo.durum(simdi=1_800_000_000).durum is lisans.Durum.BUTUNLUK_BOZUK


def test_pro_durumlari_istemci_ile_ayni():
    assert ozellikler.PRO_DURUMLARI <= {d.value for d in lisans.Durum}
