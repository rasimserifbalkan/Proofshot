"""Visual standard (5.15): the shared theme is an unchanged copy and passes its own tests, no colour is
written in product code, every icon we ask for exists in the shared set."""

import filecmp
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent / "webproof"
KOPYA = KOK / "arayuz" / "gelkansoft_tema"
ASIL = Path(r"D:\Projects\gelkansoft.com\koruma\tema")
RENK = re.compile(r"#[0-9A-Fa-f]{6}\b")
asil_yok = pytest.mark.skipif(not ASIL.is_dir(), reason="gelkansoft.com repository not on this machine")


def test_urun_kodunda_sabit_renk_yok():
    disari = [str(py.relative_to(KOK)) for py in KOK.rglob("*.py")
              if KOPYA not in py.parents and RENK.search(py.read_text(encoding="utf-8"))]
    assert not disari


def _farklar(karsilastirma):
    fark = list(karsilastirma.diff_files) + list(karsilastirma.left_only) + list(karsilastirma.right_only)
    for alt in karsilastirma.subdirs.values():
        fark += _farklar(alt)
    return fark


@asil_yok
def test_ortak_tema_birebir_kopya():
    karsilastirma = filecmp.dircmp(ASIL / "gelkansoft_tema", KOPYA, ignore=["__pycache__"])
    assert not _farklar(karsilastirma)


@asil_yok
def test_ortak_tema_kendi_testlerinden_geciyor():
    sonuc = subprocess.run([sys.executable, str(ASIL / "testler" / "test_tema.py"), "--klasor", str(KOPYA)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert sonuc.returncode == 0, sonuc.stdout[-2000:]
    assert "kontrol gecti" in sonuc.stdout


def test_kullanilan_her_simge_ortak_sette_var():
    from webproof.arayuz import ana_pencere, ayarlar_penceresi
    from webproof.arayuz.bilesenler import simge_var

    adlar = {s for _, s, _ in (*ana_pencere.BOLUMLER, ana_pencere.PRO_BOLUMU, ana_pencere.LISANS_BOLUMU)} | {s for _, s in ayarlar_penceresi.BOLUMLER}
    for py in (KOK / "arayuz").glob("*.py"):
        metin = py.read_text(encoding="utf-8")
        adlar |= set(re.findall(r'(?:simge|simgeli_etiket|bos_durum|simge_bagla\([^,]+,[^,]+)\(?\s*"([a-z_]+)"', metin))
        adlar |= set(re.findall(r'\(\("[a-z]+", "([a-z_]+)"\)', metin))
    adlar.discard("")
    assert adlar and not [a for a in sorted(adlar) if not simge_var(a)]
