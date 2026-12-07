"""WARC/1.1 writer (ISO 28500:2017), pure: records go to a binary stream, one gzip member per record (.warc.gz).

Per capture: one warcinfo record, then per exchange a request and a response record (WARC-Concurrent-To links them).
Digests: sha256, base32 (WARC-Block-Digest of the whole block, WARC-Payload-Digest of the entity body).

Honesty about what the browser gives (manager decision 2026-09-30, also stated in warcinfo and the PDF report):
- HTTP/2 and HTTP/3 have no raw HTTP head in the browser: the head is rebuilt as HTTP/1.1 from the header list
  (WARC-Header-Source: cdp-reconstructed). An HTTP/1.x raw head is kept as it came (raw-http1).
- The body is what the browser decoded, so Content-Encoding, Transfer-Encoding and Content-Length of the server are
  kept as X-Archive-Orig-* and Content-Length is the stored body's length (WARC-Payload-Decoded: true).
- Cookie, Authorization, Proxy-Authorization and Set-Cookie are not in the archive (arsiv_kaydi).
"""

import base64
import datetime
import gzip
import hashlib
import io
import uuid
from urllib.parse import urlsplit

YAZILIM_NOTU = ("HTTP heads: HTTP/2 and HTTP/3 raw headers are not available in the browser; those heads are "
                "reconstructed as HTTP/1.1 from Chrome DevTools Protocol header lists (WARC-Header-Source). Bodies are "
                "stored as decoded by the browser; the server's Content-Encoding, Transfer-Encoding and Content-Length "
                "are kept as X-Archive-Orig-*. Cookie, Authorization, Proxy-Authorization and Set-Cookie headers are "
                "not archived.")
_ASIL = {"content-encoding", "transfer-encoding", "content-length"}


def _ozet(veri):
    return "sha256:" + base64.b32encode(hashlib.sha256(veri).digest()).decode("ascii")


def _tarih(saniye):
    return datetime.datetime.fromtimestamp(saniye, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _kayit(tur, basliklar, blok):
    bas = [f"WARC/1.1", f"WARC-Type: {tur}"] + [f"{a}: {d}" for a, d in basliklar]
    bas += [f"WARC-Block-Digest: {_ozet(blok)}", f"Content-Length: {len(blok)}"]
    ham = ("\r\n".join(bas) + "\r\n\r\n").encode("utf-8") + blok + b"\r\n\r\n"
    return gzip.compress(ham, mtime=0)


def _istek_blogu(d):
    parca = urlsplit(d.url)
    yol = (parca.path or "/") + (f"?{parca.query}" if parca.query else "")
    basliklar = [(a, v) for a, v in d.istek_basliklari if not a.startswith(":")]
    if not any(a.lower() == "host" for a, _ in basliklar):
        basliklar.insert(0, ("Host", parca.netloc))
    return (f"{d.yontem} {yol} HTTP/1.1\r\n" + "".join(f"{a}: {v}\r\n" for a, v in basliklar) + "\r\n").encode("utf-8")


def _yanit_blogu(d):
    govde = d.govde or b""
    durum = d.ham_durum_satiri or f"HTTP/1.1 {d.durum} {d.durum_metni}".rstrip()
    basliklar = []
    for ad, deger in d.yanit_basliklari:
        if ad.startswith(":"):
            continue
        basliklar.append((f"X-Archive-Orig-{ad}", deger) if ad.lower() in _ASIL else (ad, deger))
    basliklar.append(("Content-Length", str(len(govde))))
    bas = (durum + "\r\n" + "".join(f"{a}: {v}\r\n" for a, v in basliklar) + "\r\n").encode("utf-8", "replace")
    return bas, govde


def yaz(akis, degisler, yazilim, olusturma, kimlik=lambda: uuid.uuid4().urn):
    """Write warcinfo + request/response records for `degisler` (arsiv_kaydi.Degis). Returns the record count."""
    bilgi = (f"software: {yazilim}\r\nformat: WARC File Format 1.1\r\n"
             f"conformsTo: http://iipc.github.io/warc-specifications/specifications/warc-format/warc-1.1/\r\n"
             f"description: {YAZILIM_NOTU}\r\n").encode("utf-8")
    akis.write(_kayit("warcinfo", [("WARC-Date", _tarih(olusturma)), ("WARC-Record-ID", f"<{kimlik()}>"),
                                    ("Content-Type", "application/warc-fields")], bilgi))
    sayi = 1
    for d in degisler:
        tarih = _tarih(d.zaman or olusturma)
        yanit_id, istek_id = f"<{kimlik()}>", f"<{kimlik()}>"
        bas, govde = _yanit_blogu(d)
        ek = [("WARC-Header-Source", "raw-http1" if d.ham_baslik else "cdp-reconstructed"),
              ("WARC-Payload-Decoded", "true")]
        if d.ip:
            ek.append(("WARC-IP-Address", d.ip))
        if d.govde_eksik:
            ek.append(("WARC-Truncated", "length" if d.govde_eksik == "sinir" else "unspecified"))
        akis.write(_kayit("response", [("WARC-Record-ID", yanit_id), ("WARC-Date", tarih), ("WARC-Target-URI", d.url),
                                       ("Content-Type", "application/http;msgtype=response"),
                                       ("WARC-Payload-Digest", _ozet(govde)), *ek], bas + govde))
        akis.write(_kayit("request", [("WARC-Record-ID", istek_id), ("WARC-Date", tarih), ("WARC-Target-URI", d.url),
                                      ("WARC-Concurrent-To", yanit_id),
                                      ("Content-Type", "application/http;msgtype=request")], _istek_blogu(d)))
        sayi += 2
    return sayi


def bayt(degisler, yazilim, olusturma, **anahtar):
    """The whole .warc.gz as bytes (tests)."""
    akis = io.BytesIO()
    yaz(akis, degisler, yazilim, olusturma, **anahtar)
    return akis.getvalue()
