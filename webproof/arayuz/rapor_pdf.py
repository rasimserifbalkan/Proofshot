"""Capture report as PDF (K2: QPdfWriter + QTextDocument, no new dependency). Runs on a worker thread;
painting on QPdfWriter and QImage is supported outside the GUI thread.

Evidence rules (.claude/rules/delil.md): written once, after the manifest and the timestamps, into a new file
(rapor.pdf, rapor-2.pdf, ...; QIODevice.NewOnly never replaces one); it stays outside the manifest
(manifest.sonradan_eklenen) and quotes the manifest digest on every page. Case files are only read.
The PDF is written as PDF/A-1b but not claimed as such: there is no validator here (decision 2026-09-30).
Every sentence comes from the language files; values from the capture are HTML-escaped.
"""

import html
import math
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QLocale, QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import (QAbstractTextDocumentLayout, QFont, QImage, QImageReader, QPageLayout, QPageSize,
                           QPagedPaintDevice, QPainter, QPalette, QPdfWriter, QTextDocument)

from .. import SURUM, URUN_ADI, ceviri
from ..ceviri import D
from ..sistem import tsa

DPI = 300
KENAR_MM = 15
YAZI_PT = 9
ALT_BILGI_PT = 7
ADI = "rapor"


def _e(deger):
    return html.escape("" if deger is None else str(deger))


class _Bicim:
    """Numbers in the program language (QLocale), times as ISO 8601 UTC + local."""

    def __init__(self):
        self.yerel = QLocale(ceviri.etkin_dil())

    def ondalik(self, sayi):
        return "—" if sayi is None else self.yerel.toString(float(sayi), "f", 1)

    def tam(self, sayi):
        return "—" if sayi is None else self.yerel.toString(int(sayi))

    @staticmethod
    def zaman(z):
        return "—" if z is None else f"{z.utc}<br>{_e(z.yerel)}"


def _h2(anahtar):
    return "<h2>" + _e(D(anahtar)) + "</h2>"


def _p(anahtar, **yer):
    return "<p>" + _e(D(anahtar, **yer)) + "</p>"


def _video_metni(video, b):
    """One line about the film: file, length, frames and the paused intervals (minimised or hidden window)."""
    metin = D("rapor.video", sure=b.ondalik(video.get("sure_s")), kare=b.tam(video.get("kare")))
    araliklar = [D("rapor.video_aralik", bas=b.ondalik(a), son=b.ondalik(s)) for a, s in video.get("kesintiler") or []]
    return metin + (" " + D("rapor.video_kesinti", araliklar=", ".join(araliklar)) if araliklar else "")


def _tablo(satirlar):
    govde = "".join(f'<tr><td width="30%"><b>{_e(etiket)}</b></td><td>{deger}</td></tr>' for etiket, deger in satirlar)
    return f'<table width="100%" cellspacing="0" cellpadding="3" border="0">{govde}</table>'


def _kod(metin):
    return f'<span style="font-family:Consolas">{_e(metin)}</span>'


def _html(m):
    b = _Bicim()
    parca = ["<h1>" + _e(D("rapor.belge_basligi")) + "</h1>",
             _p("rapor.alt_baslik", urun=m.urun, surum=m.surum),
             "<p><i>" + _e(D("rapor.vaat")) + "</i></p>"]

    gecerli = sum(d.gecerli for d in m.damgalar)
    parca += [_h2("rapor.bolum.ozet"), _tablo([
        (D("rapor.alan.adres_istenen"), _e(m.adres_istenen)),
        (D("rapor.alan.baslangic"), b.zaman(m.baslangic)),
        (D("rapor.alan.manifest_ozeti"), _kod(m.manifest_ozeti)),
        (D("rapor.alan.damgalar"), _e(D("rapor.damga_sayisi", gecerli=gecerli, toplam=len(m.damgalar)))
         if m.damgalar else _e(D("rapor.damga.yok"))),
    ])]

    if m.yukleme_bitisi == "ust_sinir":
        yukleme = D("rapor.yukleme.ust_sinir", ust=b.ondalik(m.ust_sinir_s), saniye=b.ondalik(m.yukleme_s))
    else:
        yukleme = D("rapor.yukleme.sessiz", saniye=b.ondalik(m.yukleme_s))
    g = m.goruntu or {}
    ekranlar = {"ekran": b.tam(g.get("adet") or 0), "px": b.tam((g.get("ekran_px") or [0, 0])[1])}
    notlar = "<br>".join(_e(D(f"rapor.not.{kod}", **ekranlar)) for kod in m.notlar) or "—"
    boyut = D("rapor.px", en=b.tam(m.sayfa_px[0]), boy=b.tam(m.sayfa_px[1])) if len(m.sayfa_px) == 2 else "—"
    parca += [_h2("rapor.bolum.yakalama"), _tablo([
        (D("rapor.alan.adres_istenen"), _e(m.adres_istenen)),
        (D("rapor.alan.adres_son"), _e(m.adres_son)),
        (D("rapor.alan.baslik"), _e(m.baslik)),
        (D("rapor.alan.baslangic"), b.zaman(m.baslangic)),
        (D("rapor.alan.yukleme"), _e(yukleme)),
        (D("rapor.alan.on_yukleme"), _e(D("rapor.saniye", saniye=b.ondalik(m.on_yukleme_s)))),
        (D("rapor.alan.sayfa_boyutu"), _e(boyut)),
        (D("rapor.alan.eksik_gorsel"), _e(b.tam(m.eksik_gorsel))),
        (D("rapor.alan.notlar"), notlar),
    ] + ([(D("rapor.alan.video"), _e(_video_metni(m.video, b)))] if m.video else []))]

    gorunum = (D("rapor.gorunum", en=b.tam(m.gorunum[0]), boy=b.tam(m.gorunum[1]), olcek=b.ondalik(m.gorunum[2]))
               if len(m.gorunum) == 3 else "—")
    parca += [_h2("rapor.bolum.tarayici"), _tablo([
        (D("rapor.alan.tarayici"), _e(m.tarayici)),
        (D("rapor.alan.kullanici_araci"), _e(m.kullanici_araci)),
        (D("rapor.alan.pencere"), _e(D("rapor.pencere.gorunur" if m.gorunur_pencere else "rapor.pencere.bassiz"))),
        (D("rapor.alan.gorunum"), _e(gorunum)),
        (D("rapor.alan.profil"), _e(D("rapor.profil", urun=m.urun))),
    ])]

    # Through a system proxy the browser's remote address is the proxy's: the raw files keep what the browser reported,
    # the report never presents it as the server's (manager decisions 2026-09-30, 2026-10-07). A port is an identifier:
    # plain digits, never the locale's grouping ("8,228").
    if "sistem_proxy" in m.notlar:
        ip, port = D("rapor.proxy_adresi"), "—"
    else:
        ip, port = m.ip or "—", "—" if m.port is None else str(int(m.port))
    sunucu = [(D("rapor.alan.ip"), _e(ip)), (D("rapor.alan.port"), _e(port)),
              (D("rapor.alan.http"), _e(m.http_durumu if m.http_durumu is not None else "—"))]
    s = m.sertifika
    if s:
        gecerlilik = f"{b.zaman(s.baslangic)}<br>–<br>{b.zaman(s.bitis)}"
        sunucu += [(D("rapor.alan.tls"), _e(s.protokol)), (D("rapor.alan.sertifika_konu"), _e(s.konu)),
                   (D("rapor.alan.sertifika_yayinci"), _e(s.yayinci)),
                   (D("rapor.alan.sertifika_gecerlilik"), gecerlilik),
                   (D("rapor.alan.san"), _e(", ".join(s.san)) or "—")]
    else:
        sunucu.append((D("rapor.alan.tls"), _e(D("rapor.tls_yok"))))
    parca += [_h2("rapor.bolum.sunucu"), _tablo(sunucu)]

    satirlar = "".join(f"<tr><td>{_kod(yol)}</td><td align=right>{_e(b.tam(boy))}</td><td>{_kod(ozet)}</td></tr>"
                       for yol, boy, ozet in m.dosyalar)
    parca += [_h2("rapor.bolum.dosyalar"), _p("rapor.dosyalar_aciklama"),
              '<table width="100%" cellspacing="0" cellpadding="3" border="0">'
              "<tr><td><b>" + _e(D("rapor.tablo.yol")) + "</b></td><td align=right><b>" + _e(D("rapor.tablo.boyut"))
              + "</b></td><td><b>" + _e(D("rapor.tablo.sha256")) + "</b></td></tr>" + satirlar + "</table>",
              _p("rapor.warc_notu") if any(yol == "sayfa.warc.gz" for yol, _, _ in m.dosyalar) else "",
              _tablo([(D("rapor.alan.manifest_ozeti"), _kod(m.manifest_ozeti)),
                      (D("rapor.alan.manifest_zamani"), b.zaman(m.manifest_zamani))])]

    parca.append(_h2("rapor.bolum.damgalar"))
    if not m.damgalar:
        parca.append(_p("rapor.damga.yok"))
    for d in m.damgalar:
        parca.append(f"<h3>{_e(tsa.ad(d.tsa))}</h3>")
        if not d.gecerli:
            parca.append(_tablo([(D("rapor.alan.durum"), _e(D("rapor.damga.alinamadi", sorun=d.sorun or "—")))]))
            continue
        isaret = "+" if d.fark_s >= 0 else "−"
        parca.append(_tablo([
            (D("rapor.alan.durum"), _e(D(f"damga.durum.{d.zincir}"))),
            (D("rapor.alan.tsa_zamani"), b.zaman(d.zaman)),
            (D("rapor.alan.fark"), _e(D("rapor.fark", fark=isaret + b.ondalik(abs(d.fark_s))))),
            (D("rapor.alan.imzaci"), _e(d.imzaci)),
            (D("rapor.alan.kok"), _e(d.kok or "—")),
        ]))
    if m.damgalar:
        parca.append("<p>" + _e(D("damga.iptal_notu")) + " " + _e(D("rapor.eidas")) + "</p>")

    ornek = m.damgalar[0].tsa if m.damgalar else "digicert"
    parca += [_h2("rapor.bolum.dogrulama"),
              "<p>1. " + _e(D("rapor.dogrulama.uygulama", urun=m.urun)) + "</p>",
              "<p>2. " + _e(D("rapor.dogrulama.ozet")) + "<br>"
              + _kod("certutil -hashfile manifest.json SHA256") + "</p>",
              "<p>3. " + _e(D("rapor.dogrulama.damga")) + "<br>"
              f"{_kod(f'openssl ts -verify -digest {m.manifest_ozeti} -in damga-{ornek}.tsr -CAfile <kok.pem>')}</p>"]

    goruntuler = _goruntuler(m)
    if len(goruntuler) == 1:
        parca += [_h2("rapor.bolum.gorsel"), _p("rapor.gorsel_kopya", ozet=goruntuler[0][1])]
    else:
        parca += [_h2("rapor.bolum.gorsel"), _p("rapor.gorsel_kopya_dilimli", sayi=len(goruntuler))]
    return "".join(parca)


def _goruntuler(m):
    """[(file, sha256)] of the full-page image: ekran.png, or its slices ekran-01.png ... for a tall page."""
    return sorted((yol, ozet) for yol, _, ozet in m.dosyalar
                  if yol == "ekran.png" or (yol.startswith("ekran-") and yol.endswith(".png")))


def _kagit_paleti():
    """Black on white whatever the program theme: the report is printed paper, not UI (drawContents would take the
    application palette, and the dark theme's light text was unreadable on the white page, 2026-09-30)."""
    palet = QPalette()
    for rol in (QPalette.Text, QPalette.WindowText):
        palet.setColor(rol, Qt.black)
    palet.setColor(QPalette.Base, Qt.white)
    return palet


def _yeni_dosya(klasor):
    """Open a new report file that did not exist before (NewOnly); never replaces an earlier report."""
    for sira in range(1, 100):
        yol = Path(klasor) / (f"{ADI}.pdf" if sira == 1 else f"{ADI}-{sira}.pdf")
        dosya = QFile(str(yol))
        if dosya.open(QIODevice.WriteOnly | QIODevice.NewOnly):
            return yol, dosya
    raise FileExistsError("no free report file name")


def yaz(klasor, model):
    """Write the report for `model` (cekirdek.rapor.RaporModeli) into the capture folder; returns its path."""
    klasor = Path(klasor)
    yol, dosya = _yeni_dosya(klasor)
    try:
        _ciz(klasor, model, dosya)
    except BaseException:
        dosya.close()
        yol.unlink(missing_ok=True)  # a half report must not stay next to the evidence
        raise
    dosya.close()
    return yol


def _ciz(klasor, model, dosya):
    yazici = QPdfWriter(dosya)
    yazici.setResolution(DPI)
    yazici.setPdfVersion(QPagedPaintDevice.PdfVersion_A1b)
    yazici.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                     QMarginsF(KENAR_MM, KENAR_MM, KENAR_MM, KENAR_MM), QPageLayout.Millimeter))
    yazici.setTitle(D("rapor.belge_basligi"))
    yazici.setCreator(f"{URUN_ADI} {SURUM}")
    alan = yazici.pageLayout().paintRectPixels(DPI)
    genislik, yukseklik = alan.width(), alan.height()
    alt_bilgi = int(DPI * ALT_BILGI_PT / 72 * 2.5)  # footer band
    govde = yukseklik - alt_bilgi

    belge = QTextDocument()
    belge.documentLayout().setPaintDevice(yazici)
    belge.setDefaultFont(QFont("Segoe UI", YAZI_PT))
    belge.setPageSize(QSizeF(genislik, govde))
    belge.setHtml(_html(model))

    baslik_payi = int(DPI * YAZI_PT / 72 * 2)
    # page count from the image sizes only (QImageReader reads the header): one image decoded at a time below
    boyutlar = [(ad, QImageReader(str(klasor / ad)).size()) for ad, _ in _goruntuler(model)]
    boyutlar = [(ad, b) for ad, b in boyutlar if b.isValid() and b.width() > 0]

    def dilim_boyu(boyut):
        return max(1, int((govde - baslik_payi) / (genislik / boyut.width())))

    gorsel_sayfa = sum(math.ceil(b.height() / dilim_boyu(b)) for _, b in boyutlar)
    toplam = belge.pageCount() + gorsel_sayfa

    ressam = QPainter(yazici)
    ressam.setPen(Qt.black)  # footer and captions: paper colours, not the theme's
    try:
        sayfa = 0

        def alt_yazi():
            ressam.setFont(QFont("Segoe UI", ALT_BILGI_PT))
            ressam.drawText(QRectF(0, govde, genislik, alt_bilgi), Qt.AlignBottom | Qt.AlignHCenter,
                            D("rapor.altbilgi", ozet=model.manifest_ozeti, sayfa=sayfa, toplam=toplam))

        for i in range(belge.pageCount()):
            if i:
                yazici.newPage()
            sayfa += 1
            ressam.save()
            ressam.translate(0, -i * govde)
            baglam = QAbstractTextDocumentLayout.PaintContext()
            baglam.palette = _kagit_paleti()
            baglam.clip = QRectF(0, i * govde, genislik, govde)
            ressam.setClipRect(baglam.clip)
            belge.documentLayout().draw(ressam, baglam)
            ressam.restore()
            alt_yazi()
        for ad, boyut in boyutlar:
            ekran = QImage(str(klasor / ad))
            olcek = genislik / ekran.width()
            dilim = dilim_boyu(boyut)
            for bas in range(0, ekran.height(), dilim):
                yazici.newPage()
                sayfa += 1
                son = min(ekran.height(), bas + dilim)
                ressam.setFont(QFont("Segoe UI", YAZI_PT))
                baslik = (D("rapor.gorsel.dilim", bas=bas + 1, son=son, toplam=ekran.height()) if len(boyutlar) == 1
                          else D("rapor.gorsel.dilim_dosya", dosya=ad, bas=bas + 1, son=son, toplam=ekran.height()))
                ressam.drawText(QRectF(0, 0, genislik, baslik_payi), Qt.AlignTop | Qt.AlignLeft, baslik)
                # source rectangle: the slice is read from the one decoded image, no copy per page
                ressam.drawImage(QRectF(0, baslik_payi, genislik, (son - bas) * olcek), ekran,
                                 QRectF(0, bas, ekran.width(), son - bas))
                alt_yazi()
            del ekran
    finally:
        ressam.end()
