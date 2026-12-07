"""UI strings. Every user-visible text comes from diller/<kod>.json via D()."""

import json
from pathlib import Path

DILLER = Path(__file__).parent / "diller"
DESTEKLENEN = ("tr", "en")
_metin = {}
_yedek = {}
_kod = "en"


def _oku(kod):
    return json.loads((DILLER / f"{kod}.json").read_text(encoding="utf-8"))


def yukle(kod):
    """Missing keys fall back to English, then to the raw key."""
    global _metin, _yedek, _kod
    _kod = kod if kod in DESTEKLENEN else "en"
    _yedek = _oku("en")
    _metin = _oku(_kod)


def etkin_dil():
    return _kod


def D(anahtar, **alanlar):
    metin = _metin.get(anahtar) or _yedek.get(anahtar) or anahtar
    return metin.format(**alanlar) if alanlar else metin
