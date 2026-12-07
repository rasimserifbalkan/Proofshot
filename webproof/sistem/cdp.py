"""Minimal Chrome DevTools Protocol client over one page target (websockets, sync).

- Used with `with` (websockets 17 deprecates the bare connect).
- Keepalive pings are off: long commands (MHTML of a heavy page took 77 s in D1) made the ping time out
  and close the connection (D2).
- Events that arrive while waiting for a command reply are queued for the caller (network log, load).
"""

import json
import time

from websockets.sync.client import connect


class CdpHatasi(RuntimeError):
    """The browser answered a command with an error, or did not answer in time."""


class Sayfa:
    def __init__(self, ws_adresi):
        self._adres = ws_adresi
        self._ws = None
        self._sira = 0
        self.olaylar = []

    def __enter__(self):
        # local DevTools socket: never through the system proxy (sistem/tarayici.py _YEREL)
        self._ws = connect(self._adres, max_size=None, open_timeout=10, ping_interval=None, proxy=None).__enter__()
        return self

    def __exit__(self, *hata):
        self._ws.__exit__(*hata)

    def komut(self, yontem, sure=60, **parametre):
        self._sira += 1
        benim = self._sira
        self._ws.send(json.dumps({"id": benim, "method": yontem, "params": parametre}))
        son = time.monotonic() + sure
        while True:
            kalan = son - time.monotonic()
            if kalan <= 0:
                raise CdpHatasi(f"{yontem}: no reply in {sure} s")
            try:
                mesaj = json.loads(self._ws.recv(timeout=kalan))
            except TimeoutError as hata:
                raise CdpHatasi(f"{yontem}: no reply in {sure} s") from hata
            if mesaj.get("id") == benim:
                if "error" in mesaj:
                    raise CdpHatasi(f"{yontem}: {mesaj['error'].get('message')}")
                return mesaj.get("result", {})
            if "method" in mesaj:
                self.olaylar.append(mesaj)

    def olay_al(self, zaman_asimi):
        """Next queued or incoming event, or None after `zaman_asimi` seconds."""
        if self.olaylar:
            return self.olaylar.pop(0)
        try:
            mesaj = json.loads(self._ws.recv(timeout=zaman_asimi))
        except TimeoutError:
            return None
        return mesaj if "method" in mesaj else None
