"""Exe integrity signature (koruma/butunluk-imzasi.md): signed passes, any change fails, Authenticode added later
keeps it valid, and a failed check only switches Pro off. A throwaway test key, never the real build key."""

import struct
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from webproof.cekirdek import butunluk
from webproof.lisans_istemcisi import lisans, urun_ayari
from webproof.sistem import derleme, lisans_deposu, makine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "araclar"))
import imzala  # noqa: E402

OPT = 0x98  # optional header offset in the small PE below


def _pe():
    """The smallest PE32+ the verifier reads: MZ, e_lfanew, PE signature, optional header with data directories."""
    veri = bytearray(0x400)
    veri[:2] = b"MZ"
    struct.pack_into("<I", veri, 0x3C, 0x80)
    veri[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", veri, OPT, 0x20B)
    veri[0x300:0x320] = b"program code and data " * 1 + bytes(10)
    return veri


@pytest.fixture
def anahtar(tmp_path):
    ozel = Ed25519PrivateKey.generate()
    yol = tmp_path / "test_anahtari.pem"
    yol.write_bytes(ozel.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    return yol, {1: imzala.acik_anahtar(yol)}


@pytest.fixture
def imzali(tmp_path, anahtar):
    exe = tmp_path / "Proofshot.exe"
    exe.write_bytes(bytes(_pe()))
    imzala.imzala(exe, anahtar[0])
    return exe


def test_imzali_gecer_imzasiz_ve_baska_urun_gecmez(imzali, anahtar):
    veri = imzali.read_bytes()
    assert butunluk.dogrula(veri, urun_ayari.SITE_KODU, anahtar[1])
    assert not butunluk.dogrula(veri, "cloakpaste", anahtar[1])  # a signature for another product
    assert not butunluk.dogrula(bytes(_pe()), urun_ayari.SITE_KODU, anahtar[1])  # no block
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, {1: bytes(32)})  # another build key


def test_tek_bayt_degisince_gecmez(imzali, anahtar):
    veri = bytearray(imzali.read_bytes())
    veri[0x305] ^= 0x01
    assert not butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1])


def test_checksum_ve_sonradan_authenticode_imzayi_bozmaz(imzali, anahtar):
    veri = bytearray(imzali.read_bytes())
    struct.pack_into("<I", veri, OPT + 64, 0xDEADBEEF)  # CheckSum is rewritten by signing tools
    dolgu = (-len(veri)) % 8
    sertifika = len(veri) + dolgu
    veri += bytes(dolgu) + b"\x30" * 64  # an Authenticode table appended after our block
    struct.pack_into("<II", veri, OPT + 112 + 32, sertifika, 64)
    assert butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1])


@pytest.mark.parametrize("veri", [b"", b"MZ", b"not a program at all" * 10, bytes(4096)])
def test_bozuk_dosya_cokertmez(veri, anahtar):
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, anahtar[1])


def test_iki_kez_imzalanmaz(imzali, anahtar):
    with pytest.raises(imzala.ImzaHatasi):
        imzala.imzala(imzali, anahtar[0])


def test_derlenmis_exe_imzasizsa_yalniz_pro_kapanir(tmp_path, imzali, anahtar, monkeypatch):
    """Compiled build: a signed exe passes the integrity layer; an unsigned or modified one gives BUTUNLUK_BOZUK,
    which only turns Pro off (the free features never ask the licence)."""
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    monkeypatch.setattr(makine, "son_zaman_oku", lambda: 0)
    monkeypatch.setattr(makine, "son_zaman_yaz", lambda d: None)
    monkeypatch.setattr(derleme, "exe_yolu", lambda: imzali)
    assert lisans_deposu.LisansDeposu(tmp_path / "l.json").butunluk_tamam()
    bozuk = tmp_path / "bozuk.exe"
    veri = bytearray(imzali.read_bytes())
    veri[0x305] ^= 0x01
    bozuk.write_bytes(bytes(veri))
    monkeypatch.setattr(derleme, "exe_yolu", lambda: bozuk)
    depo = lisans_deposu.LisansDeposu(tmp_path / "l.json")
    assert depo.durum().durum is lisans.Durum.BUTUNLUK_BOZUK


def test_exe_yolu_bu_surec():
    assert derleme.exe_yolu().resolve() == Path(sys.executable).resolve()


def test_arka_plan_denetimi_bir_kez_ve_ayni_sonuc(tmp_path, imzali, anahtar, monkeypatch):
    """The check starts on a background thread at start-up; the licence decision waits for the same result."""
    sayac = []
    gercek = butunluk.dogrula
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    monkeypatch.setattr(derleme, "exe_yolu", lambda: imzali)
    monkeypatch.setattr(butunluk, "dogrula", lambda *a: (sayac.append(1), gercek(*a))[1])
    depo = lisans_deposu.LisansDeposu(tmp_path / "l.json")
    depo.butunlugu_baslat()
    assert depo.butunluk_tamam() is True and depo.butunluk_tamam() is True
    assert sayac == [1]  # hashed once per process
