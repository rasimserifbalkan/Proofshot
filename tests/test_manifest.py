"""Evidence integrity: a single changed byte, a missing or an extra file is always caught; a manifest
is never overwritten; a foreign manifest can never make verification read outside the folder."""

import hashlib
import json

import pytest

from webproof.cekirdek import manifest as mf
from webproof.sistem import paket

ZAMAN = "2026-09-29T10:00:00+00:00"


@pytest.fixture
def yakalama(tmp_path):
    k = tmp_path / "2026-09-29 1000"
    (k / "ek").mkdir(parents=True)
    (k / "ekran.png").write_bytes(b"\x89PNG" + bytes(range(256)) * 50)
    (k / "sayfa.mhtml").write_text("MIME-Version: 1.0\r\nçğış", encoding="utf-8")
    (k / "ek" / "ag.json").write_text("[]", encoding="utf-8")
    return k


def test_yaz_ve_dogrula_butun(yakalama):
    ham, ozet = paket.manifest_yaz(yakalama, ZAMAN, "Proofshot", "0.1.0", {"tarayici": "Edg/154"})
    assert ozet == hashlib.sha256((yakalama / mf.DOSYA).read_bytes()).hexdigest() == hashlib.sha256(ham).hexdigest()
    manifest, farklar, ozet2 = paket.dogrula(yakalama)
    assert ozet2 == ozet and mf.butun_mu(farklar)
    assert [k["yol"] for k in manifest["dosyalar"]] == ["ek/ag.json", "ekran.png", "sayfa.mhtml"]


def test_tek_bayt_degisimi_yakalanir(yakalama):
    paket.manifest_yaz(yakalama, ZAMAN, "Proofshot", "0.1.0")
    veri = bytearray((yakalama / "ekran.png").read_bytes())
    veri[1000] ^= 0x01
    (yakalama / "ekran.png").write_bytes(bytes(veri))  # same size, one bit
    _, farklar, _ = paket.dogrula(yakalama)
    assert [(f.yol, f.durum) for f in farklar if f.durum != "ayni"] == [("ekran.png", "degismis")]


def test_eksik_ve_fazla_dosya(yakalama):
    paket.manifest_yaz(yakalama, ZAMAN, "Proofshot", "0.1.0")
    (yakalama / "sayfa.mhtml").unlink()
    (yakalama / "ek" / "sonradan.txt").write_text("x", encoding="utf-8")
    (yakalama / "damga-freetsa.tsr").write_bytes(b"x")  # added after the manifest by design: not "extra"
    (yakalama / "rapor.pdf").write_bytes(b"%PDF")
    _, farklar, _ = paket.dogrula(yakalama)
    assert {(f.yol, f.durum) for f in farklar if f.durum != "ayni"} == {("sayfa.mhtml", "eksik"),
                                                                       ("ek/sonradan.txt", "fazla")}


def test_manifest_uzerine_yazilmaz(yakalama):
    paket.manifest_yaz(yakalama, ZAMAN, "Proofshot", "0.1.0")
    once = (yakalama / mf.DOSYA).read_bytes()
    with pytest.raises(FileExistsError):
        paket.manifest_yaz(yakalama, ZAMAN, "Proofshot", "0.2.0")
    assert (yakalama / mf.DOSYA).read_bytes() == once


def test_kanonik_bayt_kararli():
    a = mf.olustur([("b.txt", 1, "0" * 64), ("a.txt", 2, "1" * 64)], ZAMAN, "Proofshot", "0.1.0", {"z": 1, "a": "ş"})
    b = mf.olustur([("a.txt", 2, "1" * 64), ("b.txt", 1, "0" * 64)], ZAMAN, "Proofshot", "0.1.0", {"a": "ş", "z": 1})
    assert mf.kanonik(a) == mf.kanonik(b)
    assert b" " not in mf.kanonik(a) and "ş".encode() in mf.kanonik(a)


@pytest.mark.parametrize("yol", ["../dis.txt", "a/../../dis", "/mutlak", "C:/x", "a\\b", "a//b", "./a", "", "a/"])
def test_klasor_disina_cikan_yol_reddedilir(yol):
    with pytest.raises(mf.ManifestHatasi):
        mf.olustur([(yol, 1, "0" * 64)], ZAMAN, "Proofshot", "0.1.0")


def _ham(**degis):
    m = {"bicim": 1, "algoritma": "sha256", "olusturma_utc": ZAMAN, "urun": "Proofshot", "surum": "0.1.0",
         "dosyalar": [{"yol": "a.txt", "boyut": 1, "sha256": "0" * 64}], "meta": {}}
    m.update(degis)
    return json.dumps(m).encode()


@pytest.mark.parametrize("ham", [
    b"", b"\xff\xfe", b"[]", _ham(bicim=2), _ham(algoritma="md5"), _ham(dosyalar={}),
    _ham(dosyalar=[{"yol": "a.txt", "boyut": -1, "sha256": "0" * 64}]),
    _ham(dosyalar=[{"yol": "a.txt", "boyut": True, "sha256": "0" * 64}]),
    _ham(dosyalar=[{"yol": "a.txt", "boyut": 1, "sha256": "ABC"}]),
    _ham(dosyalar=[{"yol": "a.txt", "boyut": 1, "sha256": "0" * 64, "fazla": 1}]),
    _ham(dosyalar=[{"yol": "A.txt", "boyut": 1, "sha256": "0" * 64}, {"yol": "a.txt", "boyut": 1, "sha256": "0" * 64}]),
])
def test_guvenilmeyen_manifest_reddedilir(ham):
    with pytest.raises(mf.ManifestHatasi):
        mf.oku(ham)


def test_yabanci_manifest_klasor_disini_okutamaz(tmp_path):
    kok = tmp_path / "paket"
    kok.mkdir()
    (tmp_path / "gizli.txt").write_text("sir", encoding="utf-8")
    (kok / mf.DOSYA).write_bytes(_ham(dosyalar=[{"yol": "../gizli.txt", "boyut": 3, "sha256": "0" * 64}]))
    with pytest.raises(mf.ManifestHatasi):
        paket.dogrula(kok)
