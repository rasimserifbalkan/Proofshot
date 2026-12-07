"""Case (dava dosyasi) rules: folder name from the user's case name, case file content.

A case is a folder under the case root holding vaka.json and, later, one sub folder per capture.
vaka.json format is versioned (BICIM); a later version must still read BICIM 1 (.claude/rules/delil.md).
"""

import re

BICIM = 1
DOSYA = "vaka.json"
AZAMI_UZUNLUK = 80
_YASAK = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_AYRILMIS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class GecersizAd(ValueError):
    """The case name leaves nothing usable as a folder name."""


def klasor_adi(ad):
    """Windows-safe folder name that still reads like the case name."""
    temiz = _YASAK.sub("-", " ".join(ad.split()))[:AZAMI_UZUNLUK].rstrip(" .")
    if not temiz.strip("-"):
        raise GecersizAd(ad)
    if temiz.split(".")[0].upper() in _AYRILMIS:
        temiz += "_"
    return temiz


def veri(ad, olusturma):
    """Content of vaka.json. `olusturma` is an ISO 8601 UTC string from the caller (no clock here)."""
    return {"bicim": BICIM, "ad": " ".join(ad.split()), "olusturma": olusturma}


def oku(veri_sozlugu):
    """(name, created) from a parsed vaka.json; ValueError if it is not a case file we understand."""
    if not isinstance(veri_sozlugu, dict) or veri_sozlugu.get("bicim") != BICIM:
        raise ValueError("unknown case file format")
    ad, olusturma = veri_sozlugu.get("ad"), veri_sozlugu.get("olusturma")
    if not isinstance(ad, str) or not ad or not isinstance(olusturma, str):
        raise ValueError("case file fields missing")
    return ad, olusturma
