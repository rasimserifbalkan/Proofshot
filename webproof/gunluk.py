"""Local log: a rotating file with user content masked (product standard A.1).

For this product the sensitive content is what the user captures: URLs (a lawyer's list
of pages is itself confidential) and file paths (case folders carry client names).
Code must not log them in the first place; masking is the safety net. Only the
program's own files (package, Python install) stay readable, so a traceback still shows
where the error happened.
"""

import faulthandler
import logging
import os
import re
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler

AZAMI_BAYT = 1_000_000
YEDEK_SAYISI = 3
_URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]{1,15}://[^\s'\"<>]+")
_YEREL = re.compile(r"(?:[A-Za-z]:\\|\\\\)[^'\"\r\n<>|]*")
# Every way this program ends (talimat 5.6 [M]); no tray or installer exit in this product.
CIKIS_SEBEPLERI = ("pencere_menusu", "pencere_kapatma", "tek_ornek", "oturum_kapanisi", "hata", "oz_denetim")
_log = logging.getLogger(__name__)
_cokme_dosyasi = None


def _guvenli_kokler():
    paket = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return tuple({os.path.normcase(k) for k in (paket, sys.base_prefix, sys.prefix)})


def maskele(metin, guvenli=None):
    guvenli = _guvenli_kokler() if guvenli is None else guvenli

    def yerel(m):
        yol = m.group(0)
        duz = os.path.normcase(yol.replace("\\\\", "\\"))
        return yol if any(duz.startswith(k) for k in guvenli) else "<yol>"

    return _YEREL.sub(yerel, _URL.sub("<url>", metin))


class _MaskeleyenBicim(logging.Formatter):
    def format(self, kayit):
        return maskele(super().format(kayit))


def gunlugu_kur(dizin):
    """Rotating UTF-8 log in `dizin`; returns the log file path."""
    os.makedirs(dizin, exist_ok=True)
    yol = os.path.join(dizin, "uygulama.log")
    isleyici = RotatingFileHandler(yol, maxBytes=AZAMI_BAYT, backupCount=YEDEK_SAYISI, encoding="utf-8")
    isleyici.setFormatter(_MaskeleyenBicim("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    kok = logging.getLogger()
    kok.setLevel(logging.INFO)
    kok.addHandler(isleyici)
    return yol


def _iz(tur, iz):
    """Exception type and frames (file, line, function). The message is left out: it can carry a captured
    URL or a case path (.claude/rules/delil.md)."""
    kareler = "".join(f'\n  File "{k.filename}", line {k.lineno}, in {k.name}' for k in traceback.extract_tb(iz))
    return f"{tur.__module__}.{tur.__qualname__}{kareler}"


def _ana_kanca(tur, deger, iz):
    if issubclass(tur, KeyboardInterrupt):
        sys.__excepthook__(tur, deger, iz)
        return
    _log.critical("unhandled exception: %s", _iz(tur, iz))


def _is_parcacigi_kanca(bilgi):
    if bilgi.exc_type is SystemExit:
        return
    _log.critical("unhandled exception in thread %s: %s", bilgi.thread.name if bilgi.thread else "?",
                  _iz(bilgi.exc_type, bilgi.exc_traceback))


def kancalari_kur(dizin):
    """Unhandled exceptions (main and other threads) to the log; crashes Python cannot catch (access violation,
    fatal error) to cokme.log. Returns the crash file path."""
    global _cokme_dosyasi
    sys.excepthook = _ana_kanca
    threading.excepthook = _is_parcacigi_kanca
    yol = os.path.join(dizin, "cokme.log")
    _cokme_dosyasi = open(yol, "a", encoding="utf-8")  # kept open: faulthandler writes to its descriptor
    faulthandler.enable(file=_cokme_dosyasi)
    return yol


def cikis(sebep):
    """The one line every exit path writes, so "it closed by itself" can be answered from the log."""
    if sebep not in CIKIS_SEBEPLERI:
        raise ValueError(sebep)
    _log.info("cikis sebep=%s", sebep)
