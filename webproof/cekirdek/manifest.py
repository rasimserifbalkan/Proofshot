"""Evidence manifest (format 1): the SHA-256 of every file in a capture folder, in one canonical file.

Pure logic: no file system, no clock. sistem/paket.py reads the files and passes their digests in.
The manifest is written once as its canonical bytes; the RFC 3161 timestamp covers the SHA-256 of exactly
those bytes. Format changes need a new BICIM and must keep reading format 1 (.claude/rules/delil.md).

Paths are relative, "/"-separated and may not leave the folder: "..", absolute paths, drive letters and
backslashes are refused, so verifying a foreign manifest can never read files outside the capture folder.
"""

import json
import re
import unicodedata
from dataclasses import dataclass

BICIM = 1
ALGORITMA = "sha256"
DOSYA = "manifest.json"
_OZET = re.compile(r"[0-9a-f]{64}")


class ManifestHatasi(ValueError):
    """Not a manifest we can trust to read (wrong format, bad field, unsafe path)."""


def yol_dogrula(yol):
    """Return the path if it is a safe relative path inside the capture folder, else raise."""
    if not isinstance(yol, str) or not yol or yol != unicodedata.normalize("NFC", yol):
        raise ManifestHatasi("path not a normalised string")
    if "\\" in yol or yol.startswith("/") or ":" in yol or "\x00" in yol:
        raise ManifestHatasi("path not relative")
    parcalar = yol.split("/")
    if any(p in ("", ".", "..") for p in parcalar):
        raise ManifestHatasi("path leaves the folder")
    return yol


def olustur(dosyalar, olusturma_utc, urun, surum, meta=None):
    """dosyalar: iterable of (yol, boyut, sha256 hex). Returns the manifest dict (sorted, validated)."""
    kayitlar = []
    for yol, boyut, ozet in dosyalar:
        kayitlar.append({"yol": yol_dogrula(yol), "boyut": int(boyut), "sha256": ozet})
    manifest = {
        "bicim": BICIM, "algoritma": ALGORITMA, "olusturma_utc": olusturma_utc, "urun": urun, "surum": surum,
        "dosyalar": sorted(kayitlar, key=lambda k: k["yol"]), "meta": dict(meta or {}),
    }
    return oku(kanonik(manifest))  # one validation path for writing and reading


def kanonik(manifest):
    """The exact bytes written to manifest.json (and hashed for the timestamp)."""
    return json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def oku(ham):
    """Parse and validate manifest bytes; raises ManifestHatasi for anything unexpected."""
    try:
        m = json.loads(ham.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as hata:
        raise ManifestHatasi("not JSON") from hata
    if not isinstance(m, dict) or m.get("bicim") != BICIM or m.get("algoritma") != ALGORITMA:
        raise ManifestHatasi("unknown format")
    if not isinstance(m.get("dosyalar"), list) or not isinstance(m.get("meta"), dict):
        raise ManifestHatasi("fields missing")
    for alan in ("olusturma_utc", "urun", "surum"):
        if not isinstance(m.get(alan), str):
            raise ManifestHatasi("fields missing")
    gorulen = set()
    for k in m["dosyalar"]:
        if not isinstance(k, dict) or set(k) != {"yol", "boyut", "sha256"}:
            raise ManifestHatasi("bad file entry")
        yol = yol_dogrula(k["yol"])
        anahtar = yol.casefold()  # Windows: two entries differing only in case are the same file
        if anahtar in gorulen:
            raise ManifestHatasi("duplicate path")
        gorulen.add(anahtar)
        if not isinstance(k["boyut"], int) or isinstance(k["boyut"], bool) or k["boyut"] < 0:
            raise ManifestHatasi("bad size")
        if not isinstance(k["sha256"], str) or not _OZET.fullmatch(k["sha256"]):
            raise ManifestHatasi("bad digest")
    return m


def sonradan_eklenen(yol):
    """Files added to the capture folder after the manifest (so not listed in it): the manifest itself,
    timestamp replies (*.tsr) and reports (rapor*.pdf), top level only."""
    return "/" not in yol and (yol == DOSYA or yol.endswith(".tsr")
                               or (yol.startswith("rapor") and yol.endswith(".pdf")))


@dataclass(frozen=True)
class Fark:
    yol: str
    durum: str  # "ayni" | "degismis" | "eksik" | "fazla"


def karsilastir(manifest, bulunan):
    """bulunan: {yol: (boyut, sha256 hex)} measured now. Every manifest entry and every extra file gets
    one result, sorted by path. A file is unchanged only if both size and digest match."""
    sonuc = []
    beklenen = {k["yol"]: (k["boyut"], k["sha256"]) for k in manifest["dosyalar"]}
    for yol, deger in beklenen.items():
        if yol not in bulunan:
            sonuc.append(Fark(yol, "eksik"))
        else:
            sonuc.append(Fark(yol, "ayni" if tuple(bulunan[yol]) == deger else "degismis"))
    sonuc += [Fark(yol, "fazla") for yol in bulunan if yol not in beklenen]
    return sorted(sonuc, key=lambda f: f.yol)


def butun_mu(farklar):
    return all(f.durum == "ayni" for f in farklar)
