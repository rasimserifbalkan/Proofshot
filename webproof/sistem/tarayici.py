"""The capture browser: the system Edge (Chrome as fallback) in a Windows Job Object, with Proofshot's own
profile, driven over CDP on 127.0.0.1.

- Visible window by default (D2: headless announces "HeadlessChrome"; D4v: video needs a visible window).
- No user agent spoofing: the real browser identity goes into the capture metadata (decision 2026-09-29).
- Closed with Browser.close, and the job takes whatever is left (no orphan processes, D4v finding).
"""

import json
import logging
import os
import socket
import time
import urllib.request
from pathlib import Path

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from .. import yollar
from .is_nesnesi import IsNesnesi

_log = logging.getLogger(__name__)
# The browser's DevTools endpoint is local: never through the system proxy. A proxy set in Windows (127.0.0.1:8866 seen
# 2026-09-30) broke every capture and would have handed page content and addresses to another program (delil.md).
_YEREL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
INTERNET_AYARLARI = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"


def sistem_proxysi_etkin():
    """True when Windows sends web traffic through a proxy (a manual proxy or an automatic configuration script): the
    browser loads the captured page through it, and a proxy can change what it passes on. Only the fact goes into the
    capture record and the report, never the address (manager decision 2026-09-30).
    Read from Windows' own setting, which Edge follows: urllib.getproxies() skips it as soon as any proxy environment
    variable exists (found 2026-10-07). "Automatically detect settings" (WPAD) is left out: on by default in Windows, it
    would note a proxy on almost every machine (manager decision 2026-10-07)."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INTERNET_AYARLARI) as anahtar:
            def deger(ad):
                try:
                    return winreg.QueryValueEx(anahtar, ad)[0]
                except FileNotFoundError:
                    return None

            return bool(deger("ProxyEnable") and deger("ProxyServer")) or bool(deger("AutoConfigURL"))
    except OSError:   # no Internet Settings key: no proxy set
        return False


# Browser services that are not needed to load the page (D5, 2026-09-30: 11 outside hosts -> 6; Google component
# updates, Office network reporting, Skype config, extension store, sync, hyperlink pings). SmartScreen cannot be
# switched off per profile and stays: the privacy sentence says so. Capture unchanged: D5b in deney/SONUCLAR.md.
ARKA_PLAN_KAPALI = ("--disable-background-networking", "--disable-component-update", "--disable-sync",
                    "--no-pings", "--disable-domain-reliability")


class TarayiciYok(RuntimeError):
    """Neither Edge nor Chrome is installed."""


def adaylar():
    yerel = os.environ.get("LOCALAPPDATA", "")
    return [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(yerel) / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]


def tarayici_bul():
    return next((a for a in adaylar() if a.is_file()), None)


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Tarayici:
    PENCERE = (1366, 900)

    def __init__(self, gorunur=True):
        self.yol = tarayici_bul()
        if self.yol is None:
            raise TarayiciYok()
        self.gorunur = gorunur
        self.port = _bos_port()
        self.surum = {}
        self._is = None

    def __enter__(self):
        profil = yollar.tarayici_profili()
        profil.mkdir(parents=True, exist_ok=True)
        komut = [str(self.yol), f"--remote-debugging-port={self.port}", f"--user-data-dir={profil}",
                 "--no-first-run", "--no-default-browser-check", f"--window-size={self.PENCERE[0]},{self.PENCERE[1]}",
                 *ARKA_PLAN_KAPALI]
        if not self.gorunur:
            komut.append("--headless=new")
        self._is = IsNesnesi()
        try:
            self._is.baslat(komut + ["about:blank"])
            son = time.monotonic() + 30  # a visible Edge starts slower than a headless one
            while True:
                try:
                    self.surum = self._json("version")
                    break
                except OSError:
                    if time.monotonic() > son:
                        raise
                    time.sleep(0.2)
        except BaseException:
            self._is.kapat()
            raise
        return self

    def _json(self, yol, yontem="GET"):
        istek = urllib.request.Request(f"http://127.0.0.1:{self.port}/json/{yol}", method=yontem)
        with _YEREL.open(istek, timeout=10) as cevap:
            return json.load(cevap)

    def yeni_sayfa(self):
        """(websocket address, target id) of a new blank tab."""
        hedef = self._json("new?about:blank", "PUT")
        return hedef["webSocketDebuggerUrl"], hedef["id"]

    def __exit__(self, *_):
        """Ask the browser to close, then the Job Object takes whatever is left. Never raises over the capture's own
        outcome: a cancel must stay a cancel (Edge refused the websocket while closing: InvalidUpgrade, 2026-09-30)."""
        try:
            with connect(self.surum["webSocketDebuggerUrl"], open_timeout=5, ping_interval=None, proxy=None) as ws:
                ws.send(json.dumps({"id": 1, "method": "Browser.close"}))
                time.sleep(0.5)
        except (OSError, KeyError, ValueError, WebSocketException) as hata:
            _log.info("browser close request not delivered (%s); the job ends it", type(hata).__name__)
        finally:
            self._is.kapat()
