"""Case folders on disk. A broken or foreign folder is skipped and logged, never fatal."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..cekirdek import vaka

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Vaka:
    ad: str
    yol: Path
    olusturma: str


def listele(kok):
    """Cases under `kok`, newest first. The folder may not exist yet."""
    kok = Path(kok)
    if not kok.is_dir():
        return []
    sonuc = []
    for klasor in kok.iterdir():
        dosya = klasor / vaka.DOSYA
        if not dosya.is_file():
            continue
        try:
            ad, olusturma = vaka.oku(json.loads(dosya.read_text(encoding="utf-8")))
        except (OSError, ValueError) as hata:
            _log.warning("case file skipped: %s", type(hata).__name__)  # no path: it carries the client name
            continue
        sonuc.append(Vaka(ad, klasor, olusturma))
    return sorted(sonuc, key=lambda v: v.olusturma, reverse=True)


def olustur(kok, ad, simdi=None):
    """Create the case folder and vaka.json; an existing name gets " (2)", " (3)"...
    Raises vaka.GecersizAd or OSError; the caller tells the user."""
    kok = Path(kok)
    temel = vaka.klasor_adi(ad)
    klasor = kok / temel
    sira = 2
    while klasor.exists():
        klasor = kok / f"{temel} ({sira})"
        sira += 1
    zaman = (simdi or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    klasor.mkdir(parents=True)
    (klasor / vaka.DOSYA).write_text(
        json.dumps(vaka.veri(ad, zaman), ensure_ascii=False, indent=2), encoding="utf-8")
    return Vaka(" ".join(ad.split()), klasor, zaman)
