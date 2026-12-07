"""Small user settings in a JSON file. A missing or broken file never stops the program:
it falls back to defaults and the problem goes to the log (start-up instructions 5.7)."""

import json
import logging

VARSAYILAN = {
    "dil": "sistem",    # sistem | tr | en
    "tema": "sistem",   # sistem | acik | koyu
    "vaka_koku": "",    # empty = yollar.varsayilan_vaka_koku()
    "pencere": "",      # main window geometry, base64 of QWidget.saveGeometry()
    "ilk_acilis_tamam": False,  # first-run introduction shown or skipped (5.14.7)
    "son_surum": "",    # version seen last; "what's new" once after an update (5.14.6)
    "rapor_otomatik": True,  # Pro: write the PDF report at the end of every capture (decision 2026-09-30)
    "kaydirma_ekran": 50,    # Pro scrolling capture depth: screens (1-500) ...
    "kaydirma_dk": 3,        # ... or minutes (1-15), whichever comes first (decision 2026-09-30)
}
_log = logging.getLogger(__name__)


def oku(yol):
    ayar = dict(VARSAYILAN)
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ayar
    except (OSError, ValueError) as hata:
        _log.warning("settings file unreadable, using defaults: %s", type(hata).__name__)
        return ayar
    if not isinstance(veri, dict):
        _log.warning("settings file is not an object, using defaults")
        return ayar
    for anahtar, varsayilan in VARSAYILAN.items():
        deger = veri.get(anahtar)
        if isinstance(deger, type(varsayilan)):
            ayar[anahtar] = deger
    return ayar


def yaz(yol, ayar):
    """Write via a temp file so a crash mid-write cannot leave a half file."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(ayar, ensure_ascii=False, indent=2), encoding="utf-8")
    gecici.replace(yol)
