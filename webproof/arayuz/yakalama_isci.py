"""Worker threads for capture and verification (5.2: no browser, network or disk scan on the UI thread).

The UI connects to the signals; cancel is a flag the engine polls between steps.
"""

import hashlib
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from .. import ozellikler
from ..cekirdek import manifest as mf
from ..cekirdek import rapor
from ..sistem import paket, tsa, yakalayici
from . import rapor_pdf

_log = logging.getLogger(__name__)
SON_ADIMLAR = ("damga", "rapor")  # progress steps after the capture engine's own (yakalayici.ADIMLAR)


class _Isci(QObject):
    ilerleme = Signal(object)  # a step code, or (index, step) in a batch
    bitti = Signal(object)
    hata = Signal(object)

    def __init__(self, gorev):
        super().__init__()
        self._gorev = gorev

    def calistir(self):
        try:
            self.bitti.emit(self._gorev(self.ilerleme.emit))
        except Exception as hata:  # handed to the UI thread, which shows it and logs the type only
            self.hata.emit(hata)


class Gorev(QObject):
    """Owns a QThread + worker; keep a reference until `bitti`/`hata` arrive."""
    ilerleme = Signal(object)  # a step code, or (index, step) in a batch
    bitti = Signal(object)
    hata = Signal(object)

    def __init__(self, gorev, ust=None):
        super().__init__(ust)
        self._iptal = threading.Event()
        self._is_parcacigi = QThread(self)
        self._isci = _Isci(lambda bildir: gorev(bildir, self._iptal.is_set))
        self._isci.moveToThread(self._is_parcacigi)
        self._is_parcacigi.started.connect(self._isci.calistir)
        self._isci.ilerleme.connect(self.ilerleme)
        self._isci.bitti.connect(self._bitir)
        self._isci.hata.connect(self._hatali)

    def baslat(self):
        self._is_parcacigi.start()

    def iptal_et(self):
        self._iptal.set()

    def _bitir(self, sonuc):
        self._is_parcacigi.quit()
        self._is_parcacigi.wait()
        self.bitti.emit(sonuc)

    def _hatali(self, hata):
        self._is_parcacigi.quit()
        self._is_parcacigi.wait()
        self.hata.emit(hata)


@dataclass(frozen=True)
class Cikti:
    yakalama: yakalayici.YakalamaSonucu
    damgalar: list = field(default_factory=list)
    rapor: Path = None          # the PDF when one was written
    rapor_hatasi: bool = False  # the report failed; package and stamps are complete regardless


def _rapor_yaz(klasor, meta, damgalar):
    ham = (klasor / mf.DOSYA).read_bytes()
    ozet = hashlib.sha256(ham).hexdigest()
    return rapor_pdf.yaz(klasor, rapor.olustur(meta, mf.oku(ham), ozet, damgalar))


def yakalama_gorevi(adres, vaka, rapor_otomatik=True, kaydirma=None, video=None):
    """Capture, then (Pro, when usable) stamp the manifest with the default TSAs, then write the PDF report
    (decision 2026-09-30: automatic like the stamp, a setting turns it off)."""
    def gorev(bildir, iptal):
        sonuc = yakalayici.yakala(adres, vaka, ilerleme=bildir, iptal=iptal,
                                  arsiv=ozellikler.kullanilabilir("arsiv"),
                                  kaydirma=kaydirma if ozellikler.kullanilabilir("kaydirarak") else None,
                                  video=video if ozellikler.kullanilabilir("video") else None)
        damgalar = []
        if ozellikler.kullanilabilir("zaman_damgasi") and not iptal():
            bildir("damga")
            damgalar = paket.damgala(sonuc.klasor, sonuc.manifest_ozeti, tsa.VARSAYILAN)
        if not (ozellikler.kullanilabilir("rapor") and rapor_otomatik) or iptal():
            return Cikti(sonuc, damgalar)
        bildir("rapor")
        try:
            return Cikti(sonuc, damgalar, _rapor_yaz(sonuc.klasor, sonuc.meta, damgalar))
        except Exception as hata:  # the evidence is complete: a failed report is reported, not a failed capture
            _log.error("report failed: %s", type(hata).__name__)
            return Cikti(sonuc, damgalar, rapor_hatasi=True)
    return gorev


@dataclass(frozen=True)
class TopluSonuc:
    adres: str
    cikti: Cikti = None     # None when this address failed
    hata: str = ""          # exception type name (shown to the user; never the address in the log)


def toplu_gorevi(adresler, vaka, rapor_otomatik=True, kaydirma=None, video=None):
    """Pro batch: every address gets its own capture folder and manifest in the case `vaka` (manager decision
    2026-09-30), one after the other, each with the Pro stamp and report like a single capture. A failing address is
    recorded and the next one runs; only cancel stops the batch. Progress: (index, step)."""
    def gorev(bildir, iptal):
        sonuclar = []
        for sira, adres in enumerate(adresler):
            if iptal():
                break
            try:
                cikti = yakalama_gorevi(adres, vaka, rapor_otomatik, kaydirma, video)(
                    lambda adim: bildir((sira, adim)), iptal)
                sonuclar.append(TopluSonuc(adres, cikti))
            except yakalayici.YakalamaIptal:
                break
            except Exception as hata:  # one address must not stop the others; the type goes to the list and log
                _log.warning("batch item failed: %s", type(hata).__name__)
                sonuclar.append(TopluSonuc(adres, hata=getattr(hata, "kod", "") or type(hata).__name__))
            bildir((sira, "bitti"))
        _log.info("batch done: %d of %d captured", sum(s.cikti is not None for s in sonuclar), len(adresler))
        return sonuclar
    return gorev


def dogrulama_gorevi(klasor):
    def gorev(bildir, iptal):
        bildir("dogrula")
        manifest, farklar, ozet = paket.dogrula(klasor)
        return manifest, farklar, ozet, paket.damgalari_dogrula(klasor, ozet)
    return gorev
