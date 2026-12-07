"""Web archive material of a capture (Pro "arsiv"), built from CDP Network events (pure: the caller feeds events and
the response bodies it fetched with Network.getResponseBody).

One exchange = the request as the browser sent it + the response it received (+ body). Redirect hops are kept as
their own exchanges (the 3xx response has no body). Bodies are what the browser decoded: the Content-Encoding the
server used is recorded, not re-applied (warc.py renames those headers).

Secrets never go into the archive: Cookie, Authorization, Proxy-Authorization and Set-Cookie headers are dropped
(a capture made while signed in must not hand the session to whoever receives the package; decision 2026-09-30).
"""

import base64
from dataclasses import dataclass, field

GOVDE_SINIRI = 256 * 2**20      # bytes of bodies kept in memory per capture; beyond it bodies are left out, said so
GIZLI_BASLIKLAR = {"cookie", "authorization", "proxy-authorization", "set-cookie"}


def temiz_basliklar(basliklar):
    """[(name, value)] without the secret headers; CDP joins repeated headers with newlines: split them."""
    sonuc = []
    for ad, deger in (basliklar or {}).items():
        if ad.lower() in GIZLI_BASLIKLAR:
            continue
        for parca in str(deger).split("\n"):
            sonuc.append((ad, parca))
    return sonuc


def _ham_satirlar(metin):
    """Raw HTTP/1.x response head (headersText) -> (status line, [(name, value)]) without the secret headers."""
    satirlar = [s for s in metin.replace("\r\n", "\n").split("\n") if s]
    basliklar = []
    for s in satirlar[1:]:
        ad, _, deger = s.partition(":")
        if ad.strip().lower() not in GIZLI_BASLIKLAR:
            basliklar.append((ad.strip(), deger.strip()))
    return satirlar[0], basliklar


@dataclass
class Degis:
    """One request/response exchange."""
    istek_kimligi: str
    yontem: str
    url: str
    istek_basliklari: list
    zaman: float                       # wallTime of the request (seconds since the epoch)
    durum: int = None
    durum_metni: str = ""
    protokol: str = ""
    yanit_basliklari: list = field(default_factory=list)
    ham_durum_satiri: str = ""         # from the raw HTTP/1.x head when the browser had one
    ip: str = ""
    govde: bytes = None
    govde_eksik: str = ""              # "sinir" | "tarayici" (the browser no longer had it) | ""

    @property
    def ham_baslik(self):
        return bool(self.ham_durum_satiri)


@dataclass
class ArsivKaydi:
    degisler: dict = field(default_factory=dict)     # key: requestId#hop
    _son: dict = field(default_factory=dict)          # requestId -> current key
    _ham: dict = field(default_factory=dict)          # requestId -> headersText of the latest response head
    bekleyen: list = field(default_factory=list)      # keys whose body can be fetched now
    govde_bayt: int = 0
    sinir_asildi: bool = False

    def olay(self, mesaj):
        yontem, p = mesaj.get("method"), mesaj.get("params", {})
        kimlik = p.get("requestId")
        if yontem == "Network.requestWillBeSent":
            istek = p.get("request", {})
            if not istek.get("url", "").startswith(("http://", "https://")):
                return
            if p.get("redirectResponse") and kimlik in self._son:
                self._yanit(self.degisler[self._son[kimlik]], p["redirectResponse"])
            anahtar = f"{kimlik}#{sum(1 for k in self.degisler if k.startswith(f'{kimlik}#'))}"
            self.degisler[anahtar] = Degis(kimlik, istek.get("method", "GET"), istek["url"],
                                           temiz_basliklar(istek.get("headers")), p.get("wallTime") or 0.0)
            self._son[kimlik] = anahtar
        elif yontem == "Network.responseReceivedExtraInfo" and p.get("headersText"):
            self._ham[kimlik] = p["headersText"]
        elif yontem == "Network.responseReceived" and kimlik in self._son:
            self._yanit(self.degisler[self._son[kimlik]], p.get("response", {}))
        elif yontem == "Network.loadingFinished" and kimlik in self._son:
            self.bekleyen.append(self._son[kimlik])

    def _yanit(self, d, y):
        d.durum, d.durum_metni = y.get("status"), y.get("statusText") or ""
        d.protokol, d.ip = y.get("protocol") or "", y.get("remoteIPAddress") or ""
        ham = self._ham.pop(d.istek_kimligi, "") or y.get("headersText") or ""
        if ham.upper().startswith("HTTP/1"):
            d.ham_durum_satiri, d.yanit_basliklari = _ham_satirlar(ham)
        else:
            d.yanit_basliklari = temiz_basliklar(y.get("headers"))

    def govde_ekle(self, anahtar, cevap):
        """cevap: the Network.getResponseBody result, or None when the browser no longer had the body."""
        d = self.degisler[anahtar]
        if cevap is None:
            d.govde_eksik = "tarayici"
            return
        veri = base64.b64decode(cevap["body"]) if cevap.get("base64Encoded") else cevap["body"].encode("utf-8")
        if self.govde_bayt + len(veri) > GOVDE_SINIRI:
            d.govde_eksik, self.sinir_asildi = "sinir", True
            return
        d.govde, self.govde_bayt = veri, self.govde_bayt + len(veri)

    def tamamlananlar(self):
        """Exchanges that got a response, in request order."""
        return [d for d in self.degisler.values() if d.durum is not None]
