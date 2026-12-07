"""WARC (Pro "arsiv", phase 2d): written by our pure writer, read and digest-checked by an independent reader (warcio,
test-only). Secrets never reach the archive; reconstructed heads are marked; decoded bodies keep the server's
encoding headers as X-Archive-Orig-*."""

import base64

import pytest

from webproof.cekirdek import arsiv_kaydi, warc

warcio = pytest.importorskip("warcio")
from warcio.archiveiterator import ArchiveIterator  # noqa: E402


def _olay(yontem, **p):
    return {"method": yontem, "params": p}


def _kayit():
    """A page over HTTP/2 (no raw head), a redirect, an HTTP/1.1 image with a raw head, cookies everywhere."""
    k = arsiv_kaydi.ArsivKaydi()
    k.olay(_olay("Network.requestWillBeSent", requestId="1", wallTime=1790000000.0, type="Document",
                 request={"url": "http://ornek.com/", "method": "GET",
                          "headers": {"User-Agent": "Edg", "Cookie": "oturum=GIZLI1"}}))
    k.olay(_olay("Network.requestWillBeSent", requestId="1", wallTime=1790000001.0, type="Document",
                 redirectResponse={"status": 301, "statusText": "Moved", "protocol": "http/1.1",
                                   "headers": {"Location": "https://ornek.com/"}},
                 request={"url": "https://ornek.com/", "method": "GET", "headers": {"Authorization": "Bearer GIZLI2"}}))
    k.olay(_olay("Network.responseReceived", requestId="1", type="Document",
                 response={"url": "https://ornek.com/", "status": 200, "statusText": "", "protocol": "h2",
                           "remoteIPAddress": "93.184.215.14",
                           "headers": {"content-type": "text/html; charset=utf-8", "content-encoding": "br",
                                       "set-cookie": "oturum=GIZLI3\nbaska=GIZLI4"}}))
    k.olay(_olay("Network.loadingFinished", requestId="1"))
    k.olay(_olay("Network.requestWillBeSent", requestId="2", wallTime=1790000002.0, type="Image",
                 request={"url": "https://ornek.com/a.png?x=1", "method": "GET", "headers": {}}))
    k.olay(_olay("Network.responseReceivedExtraInfo", requestId="2",
                 headersText="HTTP/1.1 200 OK\r\nContent-Type: image/png\r\nSet-Cookie: s=GIZLI5\r\n"
                             "Transfer-Encoding: chunked\r\n\r\n"))
    k.olay(_olay("Network.responseReceived", requestId="2", type="Image",
                 response={"url": "https://ornek.com/a.png?x=1", "status": 200, "protocol": "http/1.1",
                           "headers": {"Content-Type": "image/png"}}))
    k.olay(_olay("Network.loadingFinished", requestId="2"))
    k.olay(_olay("Network.requestWillBeSent", requestId="3", request={"url": "data:,x", "headers": {}}))
    for anahtar in list(k.bekleyen):
        if anahtar.startswith("1"):
            k.govde_ekle(anahtar, {"body": "<html>Merhaba ğüşıöç</html>", "base64Encoded": False})
        else:
            k.govde_ekle(anahtar, {"body": base64.b64encode(b"\x89PNG\r\n\x1a\n" + bytes(50)).decode(),
                                   "base64Encoded": True})
    return k


@pytest.fixture
def kayitlar():
    import io
    veri = warc.bayt(_kayit().tamamlananlar(), "Proofshot 0.1.0", 1790000000.0)
    return veri, list(ArchiveIterator(io.BytesIO(veri), check_digests="raise"))


def test_bagimsiz_okuyucu_kayitlari_ve_ozetleri_dogrular(kayitlar):
    _, liste = kayitlar
    turler = [(r.rec_type, r.rec_headers.get_header("WARC-Target-URI")) for r in liste]
    assert turler == [("warcinfo", None),
                      ("response", "http://ornek.com/"), ("request", "http://ornek.com/"),
                      ("response", "https://ornek.com/"), ("request", "https://ornek.com/"),
                      ("response", "https://ornek.com/a.png?x=1"), ("request", "https://ornek.com/a.png?x=1")]
    assert all(r.rec_headers.get_header("WARC-Block-Digest").startswith("sha256:") for r in liste)


def test_govde_ve_basliklar(kayitlar):
    import io
    veri, _ = kayitlar
    yanitlar = {}
    for r in ArchiveIterator(io.BytesIO(veri)):
        if r.rec_type == "response":
            yanitlar[r.rec_headers.get_header("WARC-Target-URI")] = (r, r.content_stream().read())
    kayit, govde = yanitlar["https://ornek.com/"]
    assert govde.decode("utf-8") == "<html>Merhaba ğüşıöç</html>"
    assert kayit.rec_headers.get_header("WARC-Header-Source") == "cdp-reconstructed"  # h2: no raw head
    assert kayit.http_headers.get_header("X-Archive-Orig-content-encoding") == "br"  # body stored decoded
    assert kayit.http_headers.get_header("Content-Length") == str(len(govde))
    png, png_govde = yanitlar["https://ornek.com/a.png?x=1"]
    assert png.rec_headers.get_header("WARC-Header-Source") == "raw-http1" and png_govde.startswith(b"\x89PNG")
    assert png.http_headers.statusline == "200 OK"
    assert yanitlar["http://ornek.com/"][0].http_headers.statusline.startswith("301")  # redirect hop kept


def test_gizli_basliklar_arsive_girmez(kayitlar):
    veri, _ = kayitlar
    import gzip
    import io
    metin = b"".join(gzip.GzipFile(fileobj=io.BytesIO(veri)).read() for _ in [0])
    for gizli in (b"GIZLI1", b"GIZLI2", b"GIZLI3", b"GIZLI4", b"GIZLI5"):
        assert gizli not in metin
    assert b"not archived" in metin  # warcinfo says so


def test_govde_siniri_asilinca_kesik_isaretlenir(monkeypatch):
    import io
    monkeypatch.setattr(arsiv_kaydi, "GOVDE_SINIRI", 10)
    k = _kayit()
    assert k.sinir_asildi
    liste = list(ArchiveIterator(io.BytesIO(warc.bayt(k.tamamlananlar(), "x", 1790000000.0)), check_digests="raise"))
    assert any(r.rec_headers.get_header("WARC-Truncated") == "length" for r in liste)


def test_bagimsiz_okuyucu_kurcalanmis_govdeyi_yakalar():
    """Proof that the reader really checks our sha256 digests (it could skip an algorithm it does not know)."""
    import gzip
    import io
    kayit = gzip.decompress(warc.bayt(_kayit().tamamlananlar()[1:2], "x", 1790000000.0))
    bozuk = kayit.replace("Merhaba".encode(), "MERHABA".encode())
    assert bozuk != kayit
    with pytest.raises(Exception, match="(?i)digest"):
        list(ArchiveIterator(io.BytesIO(bozuk), check_digests="raise"))  # uncompressed WARC is valid input too
