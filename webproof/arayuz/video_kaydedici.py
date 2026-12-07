"""Video of the capture browser window (Pro "video", experiment D4v): Qt Multimedia QWindowCapture + QMediaRecorder
(H.264 in MP4 through Windows Media Foundation; the FFmpeg that ships with Qt, LGPL-2.1, dynamic DLLs).

Lives on the UI thread (Qt Multimedia needs it); the capture engine runs on a worker thread and calls baslat()/durdur()
through blocking queued connections, so the engine stays free of Qt (layer rule: sistem/ does not import arayuz/).

What D4v measured and this handles:
- only the Edge window is recorded (a window on top of it does not enter the video);
- a minimised or hidden window gives no frames and no error signal. Frames alone cannot tell it (a still page gives
  none either, measured 2026-09-30), so the window state is checked every 250 ms (sistem/pencereler) and every time
  it was not shown is kept as an interval (seconds from the start) for yakalama.json and the report; a film with no
  frame at all never enters the package (sistem/yakalayici).
"""

import time

from PySide6.QtCore import QCoreApplication, QEventLoop, QObject, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QMediaCaptureSession, QMediaFormat, QMediaRecorder, QVideoSink, QWindowCapture

from ..sistem import pencereler

BULMA_S = 10.0    # how long to look for the browser window by its marker title


class VideoKaydedici(QObject):
    duraksadi = Signal()                        # the browser window was minimised or hidden: the UI warns at once
    _baslat_istegi = Signal(str, str, object)   # marker, output path, result dict
    _durdur_istegi = Signal(object)             # result dict

    def __init__(self, ust=None):
        super().__init__(ust)
        self._baslat_istegi.connect(self._baslat, Qt.BlockingQueuedConnection)
        self._durdur_istegi.connect(self._durdur, Qt.BlockingQueuedConnection)
        self._oturum = self._yakala = self._kaydedici = self._sink = self._saat = self._hwnd = None
        self._bilgi = {}

    # ------------------------------------------------------------------ called by the engine (any thread)

    def baslat(self, isaret, dosya):
        """Find the browser window whose title carries `isaret` and start recording to `dosya`. Returns
        (True, "") or (False, reason code)."""
        sonuc = {}
        self._cagir(self._baslat_istegi, self._baslat, isaret, str(dosya), sonuc)
        return sonuc.get("tamam", False), sonuc.get("sebep", "")

    def durdur(self):
        """Stop, wait until the file is finished; returns the video details for yakalama.json."""
        sonuc = {}
        self._cagir(self._durdur_istegi, self._durdur, sonuc)
        return sonuc

    def _cagir(self, sinyal, yuva, *arg):
        if QThread.currentThread() is self.thread():
            yuva(*arg)        # already on the UI thread: a blocking queued call would wait for itself
        else:
            sinyal.emit(*arg)

    # ------------------------------------------------------------------ UI thread

    @Slot(str, str, object)
    def _baslat(self, isaret, dosya, sonuc):
        pencere, son = None, time.monotonic() + BULMA_S
        while pencere is None and time.monotonic() < son:
            pencere = next((w for w in QWindowCapture.capturableWindows() if isaret in w.description()), None)
            if pencere is None:   # keep the UI responsive while Windows shows the new title
                QCoreApplication.processEvents(QEventLoop.AllEvents, 200)
                QThread.msleep(50)
        if pencere is None:
            sonuc.update(tamam=False, sebep="pencere_yok")
            return
        self._hwnd = pencereler.bul(isaret)   # same window, for its state (minimised / hidden)
        self._yakala = QWindowCapture()
        self._yakala.setWindow(pencere)
        self._oturum = QMediaCaptureSession()
        self._oturum.setWindowCapture(self._yakala)
        self._sink = QVideoSink()
        self._oturum.setVideoSink(self._sink)
        self._kaydedici = QMediaRecorder()
        self._oturum.setRecorder(self._kaydedici)
        bicim = QMediaFormat(QMediaFormat.MPEG4)
        bicim.setVideoCodec(QMediaFormat.VideoCodec.H264)
        self._kaydedici.setMediaFormat(bicim)
        self._kaydedici.setQuality(QMediaRecorder.NormalQuality)
        self._kaydedici.setOutputLocation(QUrl.fromLocalFile(dosya))
        self._bilgi = {"kare": 0, "siyah": 0, "ornek": 0, "kesintiler": [], "hata": ""}
        self._basla = time.monotonic()
        self._kesinti_basi = None
        self._sink.videoFrameChanged.connect(self._kare)
        self._kaydedici.errorOccurred.connect(lambda _k, mesaj: self._bilgi.update(hata=mesaj[:200]))
        self._yakala.errorOccurred.connect(lambda _k, mesaj: self._bilgi.update(hata=mesaj[:200]))
        self._saat = QTimer(self)
        self._saat.timeout.connect(self._izle)
        self._yakala.start()
        self._kaydedici.record()
        self._saat.start(250)
        sonuc.update(tamam=True, sebep="")

    def _kare(self, kare):
        self._bilgi["kare"] += 1
        if self._bilgi["kare"] % 30 == 1:   # about one frame a second: black or not (D4v measure)
            kucuk = kare.toImage().scaled(32, 32)
            if not kucuk.isNull():
                parlak = sum(kucuk.pixelColor(x, y).lightness() for x in range(32) for y in range(32)) / 1024
                self._bilgi["ornek"] += 1
                self._bilgi["siyah"] += parlak < 8

    def _izle(self):
        """Every 250 ms: is the browser window shown? A gap opens when it is not and closes when it is back."""
        if not self._hwnd:
            return
        simdi = time.monotonic() - self._basla
        if not pencereler.gosteriliyor(self._hwnd):
            if self._kesinti_basi is None:
                self._kesinti_basi = simdi
                self.duraksadi.emit()
        elif self._kesinti_basi is not None:
            self._bilgi["kesintiler"].append([round(self._kesinti_basi, 1), round(simdi, 1)])
            self._kesinti_basi = None

    @Slot(object)
    def _durdur(self, sonuc):
        if self._kaydedici is None:
            sonuc.update(dosya=False)
            return
        self._saat.stop()
        simdi = time.monotonic()
        if self._kesinti_basi is not None:   # still paused at the end
            self._bilgi["kesintiler"].append([round(self._kesinti_basi, 1), round(simdi - self._basla, 1)])
        dongu = QEventLoop()
        self._kaydedici.recorderStateChanged.connect(
            lambda durum: dongu.quit() if durum == QMediaRecorder.StoppedState else None)
        self._kaydedici.stop()
        if self._kaydedici.recorderState() != QMediaRecorder.StoppedState:
            QTimer.singleShot(15000, dongu.quit)   # never wait forever for the file to close
            dongu.exec()
        self._yakala.stop()
        sonuc.update(dosya=True, sure_s=round(self._kaydedici.duration() / 1000, 1), kare=self._bilgi["kare"],
                     siyah_ornek=self._bilgi["siyah"], ornek=self._bilgi["ornek"],
                     kesintiler=self._bilgi["kesintiler"], hata=self._bilgi["hata"])
        self._oturum = self._yakala = self._kaydedici = self._sink = None
