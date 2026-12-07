"""One capture: open the address in the capture browser, wait until loaded, preload by scrolling, take the
full-page screenshot and the MHTML snapshot, write the network log and the capture metadata, then the
manifest. Runs on a worker thread; reports progress through a callback and checks for cancel between steps.

Evidence rules (.claude/rules/delil.md): files are written once into a new capture folder; nothing is
rewritten after the manifest. The address is the user's content: it goes into the capture folder only,
never into the log.
"""

import base64
import datetime
import json
import logging
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .. import SURUM, URUN_ADI
from ..cekirdek import warc
from ..cekirdek.ag_kaydi import AgKaydi
from ..cekirdek.arsiv_kaydi import ArsivKaydi
from ..cekirdek.yukleme import UST_SINIR, Yukleme
from . import paket
from .cdp import CdpHatasi, Sayfa
from .tarayici import Tarayici, sistem_proxysi_etkin

_log = logging.getLogger(__name__)

YAKALAMA_BICIMI = 1
MHTML_SINIRI = 90       # s (D1: 77 s on bbc.com); beyond it the package is completed without MHTML, said so
ON_YUKLEME_ADIMI = 60   # at most this many viewport scrolls
KAYDIR_BIR_EKRAN = ("(() => { const y = window.scrollY; window.scrollBy(0, window.innerHeight);"
                    " return window.scrollY > y; })()")   # true while the page still moved
ON_YUKLEME_SINIRI = 60  # s for the whole preload; beyond it the capture goes on and says so in the notes
ADIM_SINIRI = 3.0       # s per quiet wait: live traffic (bbc.com: ~5 s per scroll) must not stretch it forever
# One image up to this height; taller pages are cut into DILIM slices (ekran-01.png ...). Edge took 60 000 px in one
# shot (measured 2026-09-30), but viewers and the report need workable images and very tall shots risk tile errors.
TEK_GORUNTU = 16384
DILIM = 10000
# Edge's beyond-viewport shot froze on some very tall pages (COVID-19 pandemic 103 Mpx, India 107 Mpx; United States
# 105 Mpx worked, every page up to 75 Mpx worked; deney/SONUCLAR.md D6). Above this area (css px) the page is taken
# screen by screen as the browser shows it (manager decision 2026-09-30).
TAM_SAYFA_ALANI = 60_000_000
CEKIM_SURESI = 60       # s per screenshot command; a freeze beyond it restarts the capture screen by screen, once
# Pro deep scrolling (manager decision 2026-09-30): default 50 screens or 3 min, never more than 500 or 15 min
KAYDIRMA_VARSAYILAN = (50, 180)
KAYDIRMA_EN_COK = (500, 900)
SONA_ULASTI = 3         # scrolls at the bottom without the page growing = the feed has ended
# Visible images that had not loaded when the screenshot was taken (D3 measure)
EKSIK_GORSEL = ("Array.from(document.images).filter(i => i.getBoundingClientRect().width > 0"
                " && (!i.complete || i.naturalWidth === 0)).length")
# codes in yakalama.json "notlar"; report text rapor.not.<code>
NOTLAR = ("on_yukleme_sinir", "mhtml_sure_asimi", "arsiv_sinir", "kaydirma_sinir", "video_yok", "video_kesinti",
          "uzun_sayfa_ekran", "goruntu_geri_cekilme", "sistem_proxy")
ADIMLAR = ("tarayici", "yukleniyor", "on_yukleme", "ekran", "mhtml", "kayit", "manifest")


class YakalamaIptal(Exception):
    """The user cancelled; the half-made capture folder has no manifest and never verifies."""


class SayfaAcilmadi(RuntimeError):
    """The browser could not open the address at all (no DNS, refused, TLS failure...). Capturing its error page
    would present the browser's message as the site's content, so nothing is captured. A page the server did send,
    404 or 500 included, is not this: it is captured as it was."""

    def __init__(self, kod):
        super().__init__(kod)
        self.kod = kod  # Chromium net error name, e.g. net::ERR_NAME_NOT_RESOLVED (no user content)


class _GoruntuDondu(Exception):
    """The full-page screenshot command did not answer: the renderer is stuck, only a new browser helps."""


@dataclass(frozen=True)
class YakalamaSonucu:
    klasor: Path
    manifest_ozeti: str
    meta: dict


def _klasor_ac(vaka):
    """New capture folder named after the local time; never reuses an existing one."""
    temel = datetime.datetime.now().strftime("%Y-%m-%d %H%M%S")
    for ek in [""] + [f" ({i})" for i in range(2, 100)]:
        yol = Path(vaka) / (temel + ek)
        try:
            yol.mkdir(parents=True)
            return yol
        except FileExistsError:
            continue
    raise FileExistsError("no free capture folder name")


class _Kayitlar:
    """Feeds every CDP event to the network log and, for the Pro archive, to the WARC material; fetches each
    finished response's body at once, while the browser still holds it."""

    def __init__(self, sayfa, arsiv):
        self.ag = AgKaydi()
        self.arsiv = ArsivKaydi() if arsiv else None
        self._sayfa = sayfa

    def olay(self, olay):
        self.ag.olay(olay)
        if self.arsiv is None:
            return
        self.arsiv.olay(olay)
        while self.arsiv.bekleyen:
            anahtar = self.arsiv.bekleyen.pop(0)
            try:
                cevap = self._sayfa.komut("Network.getResponseBody", sure=30,
                                          requestId=self.arsiv.degisler[anahtar].istek_kimligi)
            except CdpHatasi:  # evicted, streamed or no body: the record says so (WARC-Truncated)
                cevap = None
            self.arsiv.govde_ekle(anahtar, cevap)

    def bosalt(self):
        """Events still queued at the end (last bodies)."""
        while (olay := self._sayfa.olay_al(0.05)) is not None:
            self.olay(olay)


def dilimler(yukseklik):
    """[(y, height)] of the screenshot pieces: one piece up to TEK_GORUNTU, else DILIM-high slices."""
    if yukseklik <= TEK_GORUNTU:
        return [(0, yukseklik)]
    return [(y, min(DILIM, yukseklik - y)) for y in range(0, yukseklik, DILIM)]


def goruntu_adlari(sayi):
    """ekran.png, or ekran-01.png ... with as many digits as the count needs (names sort in page order)."""
    hane = max(2, len(str(sayi)))
    return ["ekran.png"] if sayi == 1 else [f"ekran-{i:0{hane}d}.png" for i in range(1, sayi + 1)]


def _png_yaz(yol, veri):
    with open(yol, "xb") as dosya:   # written once (.claude/rules/delil.md)
        dosya.write(base64.b64decode(veri))


def _tam_sayfa(sayfa, klasor, icerik, iptal):
    """The whole page beyond the viewport, one DILIM-high slice at a time (never the whole tall image in memory)."""
    parcalar = dilimler(int(icerik["height"]))
    for ad, (y, boy) in zip(goruntu_adlari(len(parcalar)), parcalar):
        try:
            veri = sayfa.komut("Page.captureScreenshot", sure=CEKIM_SURESI, format="png", captureBeyondViewport=True,
                               clip={"x": 0, "y": y, "width": icerik["width"], "height": boy, "scale": 1})["data"]
        except CdpHatasi as hata:
            raise _GoruntuDondu() from hata
        _png_yaz(klasor / ad, veri)
        if iptal():
            raise YakalamaIptal()
    return {"yontem": "tam", "adet": len(parcalar)}


def _ekran_ekran(sayfa, klasor, kayit, iptal, olcu):
    """Screen by screen as the browser shows it: scroll, take the visible area. Nothing on the page is hidden or
    restyled, so a sticky header is on every screen, as the reader saw it (manager decision 2026-09-30). The last
    screen may overlap the one before; the real scroll positions are kept."""
    gorunen = olcu["cssVisualViewport"]
    genislik, boy = int(gorunen["clientWidth"]), int(gorunen["clientHeight"])
    konumlar = range(0, int(olcu["cssContentSize"]["height"]), boy)
    gercek = []
    for ad, y in zip(goruntu_adlari(len(konumlar)), konumlar):
        _degerlendir(sayfa, f"window.scrollTo(0, {y})")
        _bekle(sayfa, 0.3, kayit, iptal, en_fazla=1.0)
        simdi = int(_degerlendir(sayfa, "window.scrollY"))
        _png_yaz(klasor / ad, sayfa.komut(
            "Page.captureScreenshot", sure=CEKIM_SURESI, format="png", captureBeyondViewport=False,
            clip={"x": 0, "y": simdi, "width": genislik, "height": boy, "scale": 1})["data"])
        gercek.append(simdi)
        if iptal():
            raise YakalamaIptal()
    _degerlendir(sayfa, "window.scrollTo(0, 0)")
    return {"yontem": "ekran", "adet": len(gercek), "ekran_px": [genislik, boy], "konumlar": gercek}


def _yarim_sil(klasor):
    """Error or cancel before the manifest: this capture's own folder goes (it never verifies, it is no evidence).
    A folder with a manifest is never touched (.claude/rules/delil.md). True when the folder is gone."""
    if (klasor / "manifest.json").exists():
        return False
    sayi = sum(1 for p in klasor.rglob("*") if p.is_file())
    try:
        shutil.rmtree(klasor)
    except OSError as hata:
        _log.warning("incomplete capture folder not removed: %s", type(hata).__name__)
        return False
    _log.info("incomplete capture removed: %d files", sayi)   # the count only, never the path
    return True


def _degerlendir(sayfa, ifade):
    return sayfa.komut("Runtime.evaluate", expression=ifade, returnByValue=True)["result"].get("value")


def _bekle(sayfa, sure, kayit, iptal, en_fazla=ADIM_SINIRI):
    """Drain events until `sure` seconds of network quiet (restarts on each network event), but never
    longer than `en_fazla` seconds."""
    tavan = time.monotonic() + en_fazla
    son = time.monotonic() + sure
    while time.monotonic() < min(son, tavan):
        if iptal():
            raise YakalamaIptal()
        olay = sayfa.olay_al(0.2)
        if olay:
            kayit.olay(olay)
            if olay["method"].startswith("Network."):
                son = time.monotonic() + sure


def _kaydir(sayfa, kayit, iptal, en_cok_ekran, en_cok_s, notlar):
    """Pro deep scrolling for feeds that load as you scroll: one screen at a time until the page stops growing at the
    bottom (SONA_ULASTI tries) or the limit is reached ("stopped at the limit" goes to the notes and the report)."""
    t0 = time.monotonic()
    ekran, bosuna, durma = 0, 0, "sonu"
    onceki = _degerlendir(sayfa, "document.scrollingElement.scrollHeight")
    while bosuna < SONA_ULASTI:
        if ekran >= en_cok_ekran or time.monotonic() - t0 >= en_cok_s:
            durma = "sinir"
            notlar.append(NOTLAR[3])
            break
        _degerlendir(sayfa, "window.scrollBy(0, window.innerHeight)")
        _bekle(sayfa, 1.0, kayit, iptal)
        ekran += 1
        boy = _degerlendir(sayfa, "document.scrollingElement.scrollHeight")
        altta = _degerlendir(sayfa, "window.scrollY + window.innerHeight >= document.scrollingElement.scrollHeight - 2")
        bosuna = bosuna + 1 if (altta and boy == onceki) else 0
        onceki = boy
    _degerlendir(sayfa, "window.scrollTo(0, 0)")
    _bekle(sayfa, 1.0, kayit, iptal)
    return {"ekran": ekran, "s": round(time.monotonic() - t0, 1), "durma": durma, "en_cok_ekran": en_cok_ekran,
            "en_cok_s": en_cok_s}


class _Video:
    """The optional recorder (arayuz/video_kaydedici, duck-typed: sistem/ stays free of Qt). Started before the
    navigation, stopped after the screenshot; stopped in any case when the capture ends early."""

    def __init__(self, kaydedici):
        self._kaydedici, self.bilgi, self._dosya = kaydedici, None, None

    def baslat(self, sayfa, klasor, notlar):
        if self._kaydedici is None:
            return
        isaret = f"proofshot-{uuid.uuid4().hex[:12]}"   # the window is found by this title (no user content)
        _degerlendir(sayfa, f"document.title = {json.dumps(isaret)}")
        self._dosya = klasor / "video.mp4"
        tamam, sebep = self._kaydedici.baslat(isaret, self._dosya)
        if not tamam:
            _log.warning("video not started: %s", sebep)
            notlar.append(NOTLAR[4])
            self._kaydedici = None

    def durdur(self, notlar=None):
        if self._kaydedici is None:
            return self.bilgi
        kaydedici, self._kaydedici = self._kaydedici, None
        self.bilgi = kaydedici.durdur()
        if not self.bilgi.get("kare"):
            # no frame at all (e.g. the window was minimised as recording began: "Could not initialize encoder"):
            # an empty film is no evidence and never goes into the package; the note says so
            _log.warning("video has no frames: %s", self.bilgi.get("hata") or "no frames")
            self._dosya.unlink(missing_ok=True)
            self.bilgi = {**self.bilgi, "dosya": False}
            if notlar is not None:
                notlar.append(NOTLAR[4])
        elif notlar is not None and self.bilgi.get("kesintiler"):
            notlar.append(NOTLAR[5])
        return self.bilgi


def yakala(adres, vaka, ilerleme=lambda adim: None, iptal=lambda: False, ust_sinir=UST_SINIR, gorunur=True,
          arsiv=True, kaydirma=None, video=None):
    """Capture `adres` into a new folder under the case folder `vaka`. Returns YakalamaSonucu.
    arsiv=False skips the page archive (MHTML + WARC) and its progress step (Pro "HTML/WARC archive" feature).
    kaydirma=(screens, seconds) scrolls deep instead of the standard preload (Pro "kaydirarak"), clamped to
    KAYDIRMA_EN_COK.
    video: a recorder (arayuz/video_kaydedici.VideoKaydedici) to film the browser window (Pro "video"); only with a
    visible window.
    A full-page screenshot that freezes the browser restarts the whole capture once, in a new browser, screen by
    screen (note goruntu_geri_cekilme). On any error or cancel the unfinished capture folder is removed; the
    exception then carries yarim_silindi=True.
    Raises YakalamaIptal, SayfaAcilmadi, tarayici.TarayiciYok, cdp.CdpHatasi or OSError."""
    arg = (adres, vaka, ilerleme, iptal, ust_sinir, gorunur, arsiv, kaydirma, video)
    try:
        return _klasorde(*arg, ekran_ekran=False)
    except _GoruntuDondu:
        _log.warning("screenshot froze; capture restarted in a new browser, screen by screen")
        return _klasorde(*arg, ekran_ekran=True)


def _klasorde(adres, vaka, ilerleme, iptal, ust_sinir, gorunur, arsiv, kaydirma, video, ekran_ekran):
    klasor = _klasor_ac(vaka)
    try:
        return _yakala(adres, klasor, ilerleme, iptal, ust_sinir, gorunur, arsiv, kaydirma, video, ekran_ekran)
    except BaseException as hata:
        silindi = _yarim_sil(klasor)
        if isinstance(hata, Exception):
            hata.yarim_silindi = silindi
        raise


def _yakala(adres, klasor, ilerleme, iptal, ust_sinir, gorunur, arsiv, kaydirma, video, ekran_ekran):
    notlar = [NOTLAR[7]] if ekran_ekran else []
    if sistem_proxysi_etkin():   # the page is loaded through it: said honestly, the address never
        notlar.append(NOTLAR[8])
    basla_utc = datetime.datetime.now(datetime.timezone.utc)
    ilerleme("tarayici")
    with Tarayici(gorunur=gorunur) as tarayici:
        ws, _ = tarayici.yeni_sayfa()
        with Sayfa(ws) as sayfa:
            kayit = _Kayitlar(sayfa, arsiv)
            sayfa.komut("Page.enable")
            # Pro archive: bodies must stay in the browser's buffer until fetched (defaults evict big pages)
            sayfa.komut("Network.enable", **({"maxTotalBufferSize": 512 * 2**20, "maxResourceBufferSize": 64 * 2**20}
                                             if arsiv else {}))
            vid = _Video(video if gorunur else None)
            vid.baslat(sayfa, klasor, notlar)
            try:
                ilerleme("yukleniyor")
                t0 = time.monotonic()
                yukleme = Yukleme(t0, ust_sinir=ust_sinir)
                gidis = sayfa.komut("Page.navigate", url=adres)
                if gidis.get("errorText"):   # nothing is kept: a film of the browser's error page is no evidence
                    raise SayfaAcilmadi(gidis["errorText"])
                bitis = None
                while bitis is None:
                    if iptal():
                        raise YakalamaIptal()
                    olay = sayfa.olay_al(0.2)
                    if olay:
                        kayit.olay(olay)
                        yukleme.olay(olay["method"], time.monotonic())
                    bitis = yukleme.bitti_mi(time.monotonic())
                yukleme_s = time.monotonic() - t0

                ilerleme("on_yukleme")  # lazy images: step through the page, then back to the top (D3)
                t1 = time.monotonic()
                adim = 0
                derin = None
                if kaydirma:
                    derin = _kaydir(sayfa, kayit, iptal, max(1, min(int(kaydirma[0]), KAYDIRMA_EN_COK[0])),
                                    max(1, min(int(kaydirma[1]), KAYDIRMA_EN_COK[1])), notlar)
                    adim = ON_YUKLEME_ADIMI  # the deep scroll replaces the standard preload
                while adim < ON_YUKLEME_ADIMI:
                    if time.monotonic() - t1 > ON_YUKLEME_SINIRI:
                        notlar.append(NOTLAR[0])
                        break
                    kaydi = _degerlendir(sayfa, KAYDIR_BIR_EKRAN)
                    _bekle(sayfa, 0.8, kayit, iptal)
                    adim += 1
                    if not kaydi:
                        break
                _degerlendir(sayfa, "window.scrollTo(0, 0)")
                _bekle(sayfa, 1.0, kayit, iptal)
                on_yukleme_s = time.monotonic() - t1

                ilerleme("ekran")
                eksik_gorsel = _degerlendir(sayfa, EKSIK_GORSEL)  # at the moment of the image, for the report (D3)
                duzen = sayfa.komut("Page.getLayoutMetrics")
                olcu = duzen["cssContentSize"]
                if ekran_ekran or olcu["width"] * olcu["height"] > TAM_SAYFA_ALANI:
                    notlar.append(NOTLAR[6])
                    goruntu = _ekran_ekran(sayfa, klasor, kayit, iptal, duzen)
                else:
                    goruntu = _tam_sayfa(sayfa, klasor, olcu, iptal)
                if iptal():
                    raise YakalamaIptal()

                video_bilgisi = vid.durdur(notlar)   # the film covers loading, scrolling and the screenshot
                if arsiv:
                    ilerleme("mhtml")
                    try:
                        veri = sayfa.komut("Page.captureSnapshot", sure=MHTML_SINIRI, format="mhtml")["data"]
                        (klasor / "sayfa.mhtml").write_bytes(veri.encode("utf-8"))
                    except CdpHatasi as hata:
                        _log.warning("MHTML snapshot skipped: %s", type(hata).__name__)
                        notlar.append(NOTLAR[1])
                    kayit.bosalt()
                    if kayit.arsiv.sinir_asildi:
                        notlar.append(NOTLAR[2])

                ilerleme("kayit")
                meta = {
                    "bicim": YAKALAMA_BICIMI, "urun": URUN_ADI, "surum": SURUM,
                    "adres_istenen": adres, "adres_son": _degerlendir(sayfa, "location.href"),
                    "baslik": _degerlendir(sayfa, "document.title"),
                    "tarayici": tarayici.surum.get("Browser"), "cdp": tarayici.surum.get("Protocol-Version"),
                    "kullanici_araci": _degerlendir(sayfa, "navigator.userAgent"),
                    "gorunur_pencere": gorunur,
                    "gorunum": _degerlendir(sayfa, "[window.innerWidth, window.innerHeight, window.devicePixelRatio]"),
                    "sayfa_px": [int(olcu["width"]), int(olcu["height"])], "eksik_gorsel": eksik_gorsel,
                    "yukleme_bitisi": bitis, "yukleme_s": round(yukleme_s, 1), "ust_sinir_s": ust_sinir,
                    "on_yukleme_adim": adim, "on_yukleme_s": round(on_yukleme_s, 1), "kaydirma": derin,
                    "goruntu_dilim": goruntu["adet"], "goruntu": goruntu,
                    "baslangic_utc": basla_utc.isoformat(timespec="seconds"),
                    "baslangic_yerel": basla_utc.astimezone().isoformat(timespec="seconds"),
                    "notlar": notlar, "video": video_bilgisi,
                }
            finally:
                vid.durdur()   # cancel, error or no-video end: never leave the recorder running
    (klasor / "ag.json").write_text(json.dumps(kayit.ag.json_verisi(), ensure_ascii=False, indent=1), encoding="utf-8")
    meta["yanit_sayisi"] = len(kayit.ag.yanitlar)
    if kayit.arsiv is not None:
        degisler = kayit.arsiv.tamamlananlar()
        with open(klasor / "sayfa.warc.gz", "xb") as dosya:  # written once, before the manifest
            meta["arsiv"] = {"kayit": warc.yaz(dosya, degisler, f"{URUN_ADI} {SURUM}", basla_utc.timestamp()),
                             "govde_mb": round(kayit.arsiv.govde_bayt / 2**20, 1),
                             "govdesiz": sum(1 for d in degisler if d.govde_eksik),
                             "baslik_yeniden_kurulan": sum(1 for d in degisler if not d.ham_baslik)}
    ana = kayit.ag.ana_belge() or {}
    meta["sunucu"] = {"ip": ana.get("ip"), "port": ana.get("port"), "durum": ana.get("durum"), "tls": ana.get("tls")}
    (klasor / "yakalama.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    ilerleme("manifest")
    simdi = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    _, ozet = paket.manifest_yaz(klasor, simdi, URUN_ADI, SURUM,
                                 {"yakalama_bicimi": YAKALAMA_BICIMI, "tarayici": meta["tarayici"]})
    _log.info("capture done: end=%s responses=%d notes=%s", bitis, meta["yanit_sayisi"], notlar)
    return YakalamaSonucu(klasor, ozet, meta)
