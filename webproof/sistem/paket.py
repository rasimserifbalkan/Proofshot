"""Capture folder on disk: digests, manifest writing (once) and verification.

The manifest is created with exclusive mode: an existing manifest is never overwritten (a digested
package is never rewritten, .claude/rules/delil.md). Links and junctions are not followed; one found
in a capture folder shows up as changed/extra instead of being read through.
"""

import hashlib
import logging
import os
from dataclasses import dataclass
from pathlib import Path

from ..cekirdek import manifest as mf
from ..cekirdek import rfc3161
from . import tsa, zincir

_log = logging.getLogger(__name__)

PARCA = 1024 * 1024


def ozet(yol):
    """(size, sha256 hex) of one file, read in 1 MB pieces."""
    h = hashlib.sha256()
    boyut = 0
    with open(yol, "rb") as f:
        while parca := f.read(PARCA):
            h.update(parca)
            boyut += len(parca)
    return boyut, h.hexdigest()


def tara(klasor):
    """{relative "/" path: (size, sha256)} for every file in the folder, except the files added after
    the manifest. A link or junction gets (-1, "") so it can never match a manifest entry."""
    klasor = Path(klasor)
    bulunan = {}
    for kok, dizinler, dosyalar in os.walk(klasor, followlinks=False):
        kok = Path(kok)
        for ad in list(dizinler):
            if (kok / ad).is_symlink() or os.path.isjunction(kok / ad):
                dizinler.remove(ad)
                bulunan[(kok / ad).relative_to(klasor).as_posix()] = (-1, "")
        for ad in dosyalar:
            yol = kok / ad
            goreli = yol.relative_to(klasor).as_posix()
            if mf.sonradan_eklenen(goreli):
                continue
            bulunan[goreli] = (-1, "") if yol.is_symlink() else ozet(yol)
    return bulunan


def manifest_yaz(klasor, olusturma_utc, urun, surum, meta=None):
    """Digest every file and write manifest.json once. Returns (manifest bytes, their sha256 hex).
    FileExistsError if a manifest is already there: it is never replaced."""
    klasor = Path(klasor)
    dosyalar = [(yol, boyut, sha) for yol, (boyut, sha) in tara(klasor).items() if boyut >= 0]
    ham = mf.kanonik(mf.olustur(dosyalar, olusturma_utc, urun, surum, meta))
    with open(klasor / mf.DOSYA, "xb") as f:
        f.write(ham)
    return ham, hashlib.sha256(ham).hexdigest()


def dogrula(klasor):
    """(manifest, differences, manifest sha256) for a capture folder. FileNotFoundError without a manifest,
    manifest.ManifestHatasi when it is not one we can trust to read."""
    klasor = Path(klasor)
    ham = (klasor / mf.DOSYA).read_bytes()
    manifest = mf.oku(ham)
    return manifest, mf.karsilastir(manifest, tara(klasor)), hashlib.sha256(ham).hexdigest()


@dataclass(frozen=True)
class DamgaSonucu:
    tsa: str                 # TSA code, from the file name damga-<code>.tsr
    gecerli: bool            # covers this manifest, signature and certificate checks passed
    zaman: object = None     # genTime (UTC datetime) when readable
    imzaci: str = ""         # signer subject
    zincir: str = ""         # zincir.ZincirSonucu.durum ("guvenilir", "kok_guvenilmez", ...)
    kok: str = ""
    sorun: str = ""          # technical reason when not valid (for the report appendix and the log)


def _damga_dosyasi(kod):
    return f"damga-{kod}.tsr"


def _degerlendir(kod, ham, manifest_ozeti):
    damga = rfc3161.yanit_coz(ham, manifest_ozeti, None)  # nonce was checked when the stamp arrived
    imzaci = rfc3161.imza_dogrula(damga)
    try:
        z = zincir.dogrula(imzaci.sertifika, imzaci.digerleri, damga.zaman)
        zincir_durumu, kok = z.durum, z.kok
    except OSError as hata:
        _log.warning("chain check unavailable: %s", type(hata).__name__)
        zincir_durumu, kok = "denetlenemedi", ""
    return DamgaSonucu(kod, True, damga.zaman, imzaci.konu, zincir_durumu, kok)


def damgala(klasor, manifest_ozeti_hex, tsalar):
    """Ask every TSA in `tsalar` [(code, address)] for a stamp over the manifest digest and store each
    reply once as damga-<code>.tsr (never overwritten: FileExistsError if that TSA already stamped this
    package). One unreachable or refusing TSA does not stop the others.
    Only the 32-byte digest is sent. Runs on a worker thread."""
    klasor = Path(klasor)
    ozet = bytes.fromhex(manifest_ozeti_hex)
    sonuclar = []
    for kod, adres in tsalar:
        try:
            ham, _, _ = tsa.damga_al(ozet, adres)  # already checked with its nonce
        except rfc3161.DamgaHatasi as hata:
            _log.warning("TSA %s refused or sent a bad stamp: %s", kod, hata)
            sonuclar.append(DamgaSonucu(kod, False, sorun=str(hata)))
            continue
        except OSError as hata:
            _log.warning("TSA %s unreachable: %s", kod, type(hata).__name__)
            sonuclar.append(DamgaSonucu(kod, False, sorun=type(hata).__name__))
            continue
        with open(klasor / _damga_dosyasi(kod), "xb") as f:
            f.write(ham)
        sonuclar.append(_degerlendir(kod, ham, ozet))
    return sonuclar


def damgalari_dogrula(klasor, manifest_ozeti_hex):
    """Check every stored damga-*.tsr against the manifest digest (signature, certificate, chain at
    genTime). No network: nothing is sent when verifying."""
    ozet = bytes.fromhex(manifest_ozeti_hex)
    sonuclar = []
    for yol in sorted(Path(klasor).glob("damga-*.tsr")):
        kod = yol.stem.removeprefix("damga-")
        try:
            sonuclar.append(_degerlendir(kod, yol.read_bytes(), ozet))
        except rfc3161.DamgaHatasi as hata:
            sonuclar.append(DamgaSonucu(kod, False, sorun=str(hata)))
    return sonuclar
