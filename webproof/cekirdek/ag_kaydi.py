"""Network log of a capture, built from CDP Network events (pure: the caller passes the events).

ag.json keeps, per response: URL, status, MIME type, remote IP and port, protocol and, for HTTPS, the TLS
details the browser saw (protocol, cipher, certificate subject/issuer/validity, SAN list). The main
document's entry is summarised separately for the report (server IP, TLS certificate).

URLs are the user's content: this goes only into the capture folder, never to the log or the network.
"""

from dataclasses import dataclass, field

AG_KAYDI_BICIMI = 1


def _guvenlik(ayrinti):
    if not ayrinti:
        return None
    return {
        "protokol": ayrinti.get("protocol"), "sifre": ayrinti.get("cipher"),
        "konu": ayrinti.get("subjectName"), "yayinci": ayrinti.get("issuer"),
        "gecerli_baslangic": ayrinti.get("validFrom"), "gecerli_bitis": ayrinti.get("validTo"),
        "san": list(ayrinti.get("sanList") or []),
        "sertifika_seffaflik": ayrinti.get("certificateTransparencyCompliance"),
    }


@dataclass
class AgKaydi:
    yanitlar: list = field(default_factory=list)
    istek_sayisi: int = 0
    basarisiz: int = 0
    ana_belge_kimligi: str = None

    def olay(self, mesaj):
        """Feed one CDP event message ({"method", "params"})."""
        yontem, p = mesaj.get("method"), mesaj.get("params", {})
        if yontem == "Network.requestWillBeSent":
            self.istek_sayisi += 1
            if p.get("type") == "Document" and self.ana_belge_kimligi is None:
                self.ana_belge_kimligi = p.get("requestId")
        elif yontem == "Network.loadingFailed":
            self.basarisiz += 1
        elif yontem == "Network.responseReceived":
            y = p.get("response", {})
            self.yanitlar.append({
                "istek": p.get("requestId"), "tur": p.get("type"), "url": y.get("url"), "durum": y.get("status"),
                "mime": y.get("mimeType"), "ip": y.get("remoteIPAddress"), "port": y.get("remotePort"),
                "protokol": y.get("protocol"), "guvenlik": y.get("securityState"),
                "tls": _guvenlik(y.get("securityDetails")),
            })

    def ana_belge(self):
        """The main document's response (redirect hops excluded: the last one for that request), or None."""
        uyan = [y for y in self.yanitlar if y["istek"] == self.ana_belge_kimligi and y["tur"] == "Document"]
        return uyan[-1] if uyan else None

    def json_verisi(self):
        return {"bicim": AG_KAYDI_BICIMI, "istek_sayisi": self.istek_sayisi, "basarisiz": self.basarisiz,
                "yanit_sayisi": len(self.yanitlar), "ana_belge": self.ana_belge(), "yanitlar": self.yanitlar}
