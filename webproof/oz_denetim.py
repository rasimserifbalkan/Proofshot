"""Self-check for the build's smoke test (araclar/derle.py; not in the help): capture a local data: page with the
real engine (Edge in a Job Object, started from this process), verify its manifest, write the result as JSON, exit.

Proves in the compiled, windowless exe what tests from source cannot: the browser starts from a console-less
process (talimat 18: stdin=DEVNULL) and the evidence package verifies. No network (no TSA, no licence server), the
licence is never read or changed, no Pro feature runs, no window of ours opens.

Only the exact command line `<exe> --oz-denetim <folder>` starts it: the activation link reaches the program as a
single argument, so a web page can never trigger this mode.
"""

import datetime
import json
import logging
import urllib.parse
from pathlib import Path

from . import SURUM

_log = logging.getLogger(__name__)
BAYRAK = "--oz-denetim"
SAYFA = ("<!doctype html><html><head><meta charset='utf-8'><title>Proofshot oz denetim</title></head>"
         "<body><h1>Proofshot</h1><p>Öz denetim sayfası — ğüşıöç</p></body></html>")


def hedef(argumanlar):
    """The output folder when the command line is exactly `--oz-denetim <folder>`, else None."""
    if len(argumanlar) == 2 and argumanlar[0] == BAYRAK and not argumanlar[1].startswith("-"):
        return Path(argumanlar[1])
    return None


def calistir(klasor):
    """Returns the process exit code: 0 when the package was captured and verifies."""
    from .cekirdek import manifest as mf
    from .sistem import derleme, paket, yakalayici

    klasor.mkdir(parents=True, exist_ok=True)
    sonuc = {"surum": SURUM, "derlenmis": derleme.derlenmis(), "tamam": False, "hata": "",
             "zaman_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    _log.info("oz_denetim basladi")
    try:
        yakalama = yakalayici.yakala("data:text/html;charset=utf-8," + urllib.parse.quote(SAYFA),
                                     klasor / "vaka", arsiv=False)
        _, farklar, ozet = paket.dogrula(yakalama.klasor)
        sonuc.update(tamam=mf.butun_mu(farklar) and ozet == yakalama.manifest_ozeti,
                     yukleme_bitisi=yakalama.meta["yukleme_bitisi"], tarayici=yakalama.meta["tarayici"],
                     dosyalar=sorted(p.name for p in yakalama.klasor.iterdir()))
    except Exception as hata:  # reported in the result file and the log (type only), never swallowed
        sonuc["hata"] = type(hata).__name__
        _log.error("oz_denetim failed: %s", type(hata).__name__)
    (klasor / "oz_denetim.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    _log.info("oz_denetim tamam=%s", sonuc["tamam"])
    return 0 if sonuc["tamam"] else 1
