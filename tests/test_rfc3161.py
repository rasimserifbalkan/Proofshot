"""RFC 3161: real replies from four TSAs verify offline; a reply for another request, a tampered
timestamp or a malformed file is always refused with DamgaHatasi and never crashes anything else."""

import hashlib
import json
import random
from pathlib import Path

import pytest

from webproof.cekirdek import rfc3161 as r

VEKTOR = Path(__file__).resolve().parent / "vektorler" / "tsa"
BILGI = json.loads((VEKTOR / "vektorler.json").read_text(encoding="utf-8"))
OZET = bytes.fromhex(BILGI["ozet_hex"])
NONCE = BILGI["nonce"]
TSALAR = sorted(BILGI["yanitlar"])


def _ham(ad):
    return (VEKTOR / f"{ad}.tsr").read_bytes()


@pytest.mark.parametrize("ad", TSALAR)
def test_gercek_yanit_dogrulanir(ad):
    damga = r.yanit_coz(_ham(ad), OZET, NONCE)
    imzaci = r.imza_dogrula(damga)
    assert damga.ozet == OZET and damga.nonce == NONCE and damga.zaman.tzinfo is not None
    assert imzaci.parmak_izi_sha256 and imzaci.gecerlilik[0] <= damga.zaman <= imzaci.gecerlilik[1]


def test_istek_bicimi():
    istek = r.istek(OZET, NONCE)
    parca = r.cocuklar(r.tek(istek, 0x30).icerik)
    assert [p.etiket for p in parca] == [0x02, 0x30, 0x02, 0x01]  # version, imprint, nonce, certReq
    assert parca[3].icerik == b"\xff"
    with pytest.raises(ValueError):
        r.istek(b"kisa", 1)


@pytest.mark.parametrize("ad", TSALAR)
def test_baska_istegin_yaniti_reddedilir(ad):
    with pytest.raises(r.DamgaHatasi, match="digest"):
        r.yanit_coz(_ham(ad), hashlib.sha256(b"baska").digest(), NONCE)
    with pytest.raises(r.DamgaHatasi, match="nonce"):
        r.yanit_coz(_ham(ad), OZET, NONCE + 1)


def _bir_bayt_degistir(ham, parca):
    """Flip the last byte of `parca` where it occurs in `ham` (same length, still parseable)."""
    yer = ham.index(parca) + len(parca) - 1
    return ham[:yer] + bytes([ham[yer] ^ 0x01]) + ham[yer + 1:]


@pytest.mark.parametrize("ad", TSALAR)
def test_damga_icerigi_kurcalanirsa_reddedilir(ad):
    ham = _ham(ad)
    damga = r.yanit_coz(ham, OZET, NONCE)
    seri = damga.seri.to_bytes((damga.seri.bit_length() + 8) // 8, "big", signed=True)
    kurcali = r.yanit_coz(_bir_bayt_degistir(ham, seri), OZET, NONCE)  # serial number inside TSTInfo
    with pytest.raises(r.DamgaHatasi, match="does not match the signed digest"):
        r.imza_dogrula(kurcali)


@pytest.mark.parametrize("ad", TSALAR)
def test_imza_kurcalanirsa_reddedilir(ad):
    ham = _ham(ad)
    damga = r.yanit_coz(ham, OZET, NONCE)
    sd = r._signed_data(damga.token)
    imza = r.cocuklar(r.cocuklar(sd[-1].icerik)[0].icerik)[5]
    with pytest.raises(r.DamgaHatasi):
        r.imza_dogrula(r.yanit_coz(_bir_bayt_degistir(ham, imza.ham), OZET, NONCE))


@pytest.mark.parametrize("ham", [
    b"", b"\x30", b"\x30\x80\x00\x00", b"\x30\x81\x05abcde", b"\x30\x05abc", b"\x30\x00extra",
    b"\x1f\x01\x00", b"\x30\x84\xff\xff\xff\xff", bytes(64), b"\x30\x03\x02\x01\x02",
])
def test_bozuk_girdi_damga_hatasi(ham):
    with pytest.raises(r.DamgaHatasi):
        r.yanit_coz(ham, OZET, NONCE)


# A mutated certificate can trigger cryptography's deprecation warning for bad ASN.1 text; that becomes a
# ValueError in later versions, which yanit_coz/imza_dogrula already turn into DamgaHatasi.
@pytest.mark.filterwarnings("ignore::cryptography.utils.CryptographyDeprecationWarning")
@pytest.mark.parametrize("ad", TSALAR)
def test_rastgele_bozma_yalniz_damga_hatasi_uretir(ad):
    """Fuzz: 300 random single-byte changes per vector. Each one either still verifies (a change in an
    unsigned, unused part) or is refused with DamgaHatasi; no other exception type ever escapes."""
    ham = _ham(ad)
    zar = random.Random(20260929)
    for _ in range(300):
        yer = zar.randrange(len(ham))
        bozuk = ham[:yer] + bytes([zar.randrange(256)]) + ham[yer + 1:]
        try:
            r.imza_dogrula(r.yanit_coz(bozuk, OZET, NONCE))
        except r.DamgaHatasi:
            pass


@pytest.mark.ag
def test_canli_tsa_damgasi():
    """Real network (python -m pytest -m ag): one live stamp from each default TSA verifies."""
    from webproof.sistem import tsa

    ozet = hashlib.sha256(b"Proofshot canli test").digest()
    for _, adres in tsa.VARSAYILAN + tsa.ISTEGE_BAGLI:
        _, damga, imzaci = tsa.damga_al(ozet, adres)
        assert damga.ozet == ozet and imzaci.konu


def test_derin_ic_ice_girdi_yigin_tasirmaz():
    """A hostile file of 100 000 nested SEQUENCEs is refused, not a RecursionError."""
    ic = b""
    for _ in range(100_000):
        ic = b"\x30" + (bytes([len(ic)]) if len(ic) < 0x80 else b"\x84" + len(ic).to_bytes(4, "big")) + ic
    with pytest.raises(r.DamgaHatasi):
        r.imza_dogrula(r.yanit_coz(ic, OZET, NONCE))


@pytest.mark.parametrize("ad", TSALAR)
def test_bilinmeyen_kritik_uzanti_reddedilir(ad, monkeypatch):
    """RFC 5280 4.2: shrinking the understood set makes the real certificates' critical EKU unknown."""
    damga = r.yanit_coz(_ham(ad), OZET, NONCE)
    monkeypatch.setattr(r, "BILINEN_KRITIK", frozenset())
    with pytest.raises(r.DamgaHatasi, match="unknown critical extension"):
        r.imza_dogrula(damga)
