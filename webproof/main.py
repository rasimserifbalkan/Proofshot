"""Start-up: single instance, log, language, theme, main window.

Run from source:  python giris.py
"""

import logging
import os
import sys
import time

from . import URUN_ADI, ceviri, oz_denetim, yollar
from .ceviri import D
from .gunluk import cikis, gunlugu_kur, kancalari_kur
from .sistem import ayarlar

_log = logging.getLogger(__name__)


def _tek_ornek_kilidi():
    """Mutex lives until the process dies; None means another copy already runs.
    Same approach as Interlimiter/BlockFocus main.py."""
    import ctypes

    ZATEN_VAR = 183  # ERROR_ALREADY_EXISTS
    tutamac = ctypes.windll.kernel32.CreateMutexW(None, False, f"Local\\{URUN_ADI}-tek-ornek")
    if ctypes.windll.kernel32.GetLastError() == ZATEN_VAR:
        return None
    return tutamac


def _soket_adi():
    return f"{URUN_ADI}-goster-{os.getlogin()}"


GOSTER = b"goster"
ETKINLESTIR = b"etkinlestir "  # + key: the activation link reached a second copy (5.16.5)


def _calisana_ilet(anahtar=None):
    """Tell the running copy to come to the front, with the activation link's key if there is one. The pipe is
    per user (its name carries the login name). False if the running copy cannot be reached."""
    from PySide6.QtNetwork import QLocalSocket

    soket = QLocalSocket()
    soket.connectToServer(_soket_adi())
    if not soket.waitForConnected(1000):
        return False
    soket.write(ETKINLESTIR + anahtar.encode("ascii") if anahtar else GOSTER)
    # Success = nothing left to write. waitForBytesWritten alone said False in about 2 of 100 runs although the
    # message had arrived, and the second copy then showed "already running" for nothing (2026-09-30).
    son = time.monotonic() + 1
    while soket.bytesToWrite() and time.monotonic() < son:
        soket.waitForBytesWritten(100)
    tamam = soket.bytesToWrite() == 0
    soket.disconnectFromServer()
    return tamam


def mesaj_coz(veri):
    """(show, key) from a pipe message; a key is used only when it is a valid key of this product."""
    from .lisans_istemcisi import lisans, urun_ayari

    veri = bytes(veri)
    if veri.startswith(ETKINLESTIR):
        anahtar = veri[len(ETKINLESTIR):].decode("ascii", "replace")
        return True, anahtar if lisans.anahtar_coz(anahtar, urun_ayari.URUN) else None
    return veri == GOSTER, None


def _istekleri_dinle(uygulama):
    """Listen before any start-up dialog, so a second copy is never left waiting (5.6 live run, 2026-09-30)."""
    from PySide6.QtNetwork import QLocalServer

    sunucu = QLocalServer(uygulama)
    QLocalServer.removeServer(_soket_adi())  # pipe name left over from a crash
    if not sunucu.listen(_soket_adi()):
        _log.warning("single instance pipe could not listen: %s", sunucu.errorString())
        return

    def oku(baglanti):
        goster, anahtar = mesaj_coz(baglanti.readAll())
        if anahtar:
            _log.info("etkinlestirme_bagi alindi")
            uygulama.ana_pencere.lisansi_ac(anahtar)
        elif goster:
            uygulama.ana_pencere.pencereyi_goster()

    def baglandi():
        baglanti = sunucu.nextPendingConnection()
        baglanti.disconnected.connect(baglanti.deleteLater)
        baglanti.readyRead.connect(lambda: oku(baglanti))

    sunucu.newConnection.connect(baglandi)
    uygulama.goster_sunucusu = sunucu  # keep a reference


def _dil_kodu(secim):
    if secim in ceviri.DESTEKLENEN:
        return secim
    from PySide6.QtCore import QLocale

    # UI text follows the Windows display language; dates and numbers follow the region format.
    return "tr" if QLocale.system().uiLanguages()[0].lower().startswith("tr") else "en"


def main():
    gunlugu_kur(yollar.gunluk_dizini())
    kancalari_kur(yollar.veri_dizini())  # before anything that can fail (5.6)
    denetim = oz_denetim.hedef(sys.argv[1:])
    if denetim is not None:  # build smoke test only (araclar/derle.py); a link can never start it
        kod = oz_denetim.calistir(denetim)
        cikis("oz_denetim")
        return kod
    try:
        return _calistir()
    except Exception:
        cikis("hata")
        raise  # sys.excepthook logs type and frames


def _calistir():
    from .sistem.lisans_deposu import LisansDeposu

    depo = LisansDeposu()
    depo.butunlugu_baslat()  # hashing the exe runs while Qt starts
    ayar_yolu = yollar.ayar_dosyasi()
    ayar = ayarlar.oku(ayar_yolu)
    ceviri.yukle(_dil_kodu(ayar["dil"]))

    from PySide6.QtCore import QByteArray, QLibraryInfo, QLocale, QTimer, QTranslator
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import SURUM, ozellikler
    from .arayuz import bilesenler
    from .arayuz.ana_pencere import AnaPencere
    from .arayuz.gelkansoft_tema import uygula as tema_uygula
    from .arayuz.lisans_denetcisi import LisansDenetcisi
    from .arayuz.tanitim import IlkAcilisPenceresi, YeniliklerPenceresi, yenilikler_gosterilsin_mi
    from .lisans_istemcisi import lisans, urun_ayari

    # Activation link (5.16.5 [M]): only fills the licence window, never activates by itself. Key never logged.
    baglanti = lisans.baglanti_anahtari(sys.argv[1:], urun_ayari.URUN)
    if baglanti:
        _log.info("etkinlestirme_bagi alindi")

    uygulama = QApplication(sys.argv)
    uygulama.setApplicationName(URUN_ADI)
    uygulama.setOrganizationName("Gelkansoft")
    tema_uygula(uygulama)  # shared Gelkansoft theme, once, before any window (5.15.5)
    bilesenler.tema_secimi(uygulama, ayar["tema"])
    bilesenler.stil_kur(uygulama)
    uygulama.setWindowIcon(bilesenler.urun_ikonu())
    qt_ceviri = QTranslator(uygulama)

    def qt_dilini_uygula():
        # Qt's own strings (Close, OK, Cancel) follow the program language.
        uygulama.removeTranslator(qt_ceviri)
        yuklendi = qt_ceviri.load(QLocale(ceviri.etkin_dil()), "qtbase", "_",
                                  QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
        if yuklendi:
            uygulama.installTranslator(qt_ceviri)
        _log.info("qt translation %s: %s", ceviri.etkin_dil(), yuklendi)   # the compiled build must carry it

    qt_dilini_uygula()

    kilit = _tek_ornek_kilidi()
    if kilit is None:
        if not _calisana_ilet(baglanti):
            QMessageBox.information(None, URUN_ADI, D("main.zaten_calisiyor", urun=URUN_ADI))
        cikis("tek_ornek")
        return 0

    # Licence decision of the shared client (a broken file or registry value only turns Pro off), read before any
    # window is built; renewal and pending activation run later on a worker thread.
    denetci = LisansDenetcisi(depo, uygulama)
    denetci.baslat()
    _log.info("license: %s", ozellikler.lisans_durumu().durum.value)  # state only; the build smoke test reads it

    def kaydet():
        try:
            ayarlar.yaz(ayar_yolu, ayar)
        except OSError as hata:
            _log.error("settings could not be saved: %s", type(hata).__name__)
            QMessageBox.warning(uygulama.ana_pencere, URUN_ADI, D("ayarlar.kaydedilemedi"))

    def pencere_kur():
        eski = getattr(uygulama, "ana_pencere", None)
        pencere = AnaPencere(ayar, denetci)
        pencere.ayarlar_degisti.connect(ayarlar_uygula)
        uygulama.ana_pencere = pencere
        if eski is not None:
            pencere.restoreGeometry(eski.saveGeometry())
            eski.deleteLater()
        elif ayar["pencere"]:
            # Qt moves a window saved on a now missing monitor back onto a visible screen (5.14.3).
            pencere.restoreGeometry(QByteArray.fromBase64(ayar["pencere"].encode("ascii")))
        pencere.show()

    def ayarlar_uygula(yeni):
        dil_degisti = yeni["dil"] != ayar["dil"]
        ayar.update(yeni)
        kaydet()
        bilesenler.tema_secimi(uygulama, ayar["tema"])
        if dil_degisti:
            ceviri.yukle(_dil_kodu(ayar["dil"]))
            qt_dilini_uygula()
            pencere_kur()  # every text is read at construction: rebuild in the new language
        else:
            uygulama.ana_pencere.vakalari_tazele()  # the case root may have moved

    def cikarken():
        ayar["pencere"] = bytes(uygulama.ana_pencere.saveGeometry().toBase64()).decode("ascii")
        kaydet()

    yeniden_kurulacak = []

    def lisans_degisti():
        """Pro badges and offers are built with the window: rebuild it, but never under a running capture or an
        open dialog (the licence window itself) — wait for that moment instead."""
        if uygulama.ana_pencere.yeniden_kurulabilir():
            yeniden_kurulacak.clear()
            pencere_kur()
        elif not yeniden_kurulacak:
            yeniden_kurulacak.append(True)
            QTimer.singleShot(1000, lambda: (yeniden_kurulacak.clear(), lisans_degisti()))

    pencere_kur()
    denetci.degisti.connect(lisans_degisti)
    _istekleri_dinle(uygulama)  # before the start-up dialogs
    uygulama.aboutToQuit.connect(cikarken)
    # Windows logoff/shutdown: the process may be ended without aboutToQuit, so the line is written here.
    uygulama.commitDataRequest.connect(lambda _yonetici: cikis("oturum_kapanisi"))
    pencere = uygulama.ana_pencere
    if not ayar["ilk_acilis_tamam"]:
        # 5.14.7: at most three steps, skippable; the first step creates the first case.
        ilk = IlkAcilisPenceresi(pencere)
        if ilk.exec():
            pencere.vaka_olustur(ilk.vaka_adi())
        ayar["ilk_acilis_tamam"] = True
    elif yenilikler_gosterilsin_mi(ayar["son_surum"], SURUM):
        YeniliklerPenceresi(pencere).exec()  # once after an update, never with a Pro offer (5.16.4)
    ayar["son_surum"] = SURUM
    kaydet()
    if not pencere.isVisible():
        # Closed (e.g. from the taskbar) while a start-up dialog was open: its exit line is written; entering
        # the event loop now would leave a process with no window that never ends.
        return 0
    if baglanti:
        QTimer.singleShot(0, lambda: uygulama.ana_pencere.lisansi_ac(baglanti))
    _log.info("started, language=%s", ceviri.etkin_dil())
    return uygulama.exec()


if __name__ == "__main__":
    sys.exit(main())
