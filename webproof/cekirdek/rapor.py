"""Report model: everything the capture report shows, gathered and normalised from the capture metadata, the
manifest and the timestamp results. Pure: no Qt, no files, no network; the clock comes in with the data.

Times are ISO 8601 in UTC and in the local offset of the capture (.claude/rules/delil.md). The local offset is
taken from the capture's own metadata, so a report made later on another machine shows the same local time.
Text is not made here: the PDF layer turns these values into sentences with D() (every string is in the
language files).
"""

import datetime
from dataclasses import dataclass, field

UTC = datetime.timezone.utc


@dataclass(frozen=True)
class Zaman:
    utc: str    # 2026-09-30T12:00:00Z
    yerel: str  # 2026-09-30T15:00:00+03:00


@dataclass(frozen=True)
class DamgaOzeti:
    tsa: str
    gecerli: bool
    zaman: Zaman = None
    fark_s: float = None  # TSA time minus this computer's time when the manifest was written
    imzaci: str = ""
    zincir: str = ""
    kok: str = ""
    sorun: str = ""


@dataclass(frozen=True)
class Sertifika:
    protokol: str = ""
    konu: str = ""
    yayinci: str = ""
    baslangic: Zaman = None
    bitis: Zaman = None
    san: tuple = ()


@dataclass(frozen=True)
class RaporModeli:
    urun: str
    surum: str
    adres_istenen: str
    adres_son: str
    baslik: str
    baslangic: Zaman
    manifest_zamani: Zaman
    yukleme_bitisi: str        # "sessiz" | "ust_sinir"
    yukleme_s: float
    ust_sinir_s: float
    on_yukleme_s: float
    eksik_gorsel: int          # None when the capture predates the field
    notlar: tuple
    tarayici: str
    kullanici_araci: str
    gorunur_pencere: bool
    gorunum: tuple             # (width, height, device pixel ratio)
    sayfa_px: tuple            # (width, height)
    ip: str
    port: int
    http_durumu: int
    sertifika: Sertifika       # None for plain http
    dosyalar: tuple            # ((path, size, sha256), ...)
    manifest_ozeti: str
    damgalar: tuple = field(default_factory=tuple)
    video: dict = None                 # yakalama.json "video" (Pro): length, frames, pauses
    goruntu: dict = None               # yakalama.json "goruntu": method (tam / ekran), count, screen size


def _saat(dt, yerel_tz):
    dt = dt.astimezone(UTC).replace(microsecond=0)
    return Zaman(dt.strftime("%Y-%m-%dT%H:%M:%SZ"), dt.astimezone(yerel_tz).isoformat(timespec="seconds"))


def _iso(metin):
    dt = datetime.datetime.fromisoformat(metin.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _epoch(saniye, yerel_tz):
    if saniye is None:
        return None
    return _saat(datetime.datetime.fromtimestamp(saniye, UTC), yerel_tz)


def _sertifika(tls, yerel_tz):
    if not tls:
        return None
    return Sertifika(tls.get("protokol") or "", tls.get("konu") or "", tls.get("yayinci") or "",
                     _epoch(tls.get("gecerli_baslangic"), yerel_tz), _epoch(tls.get("gecerli_bitis"), yerel_tz),
                     tuple(tls.get("san") or ()))


def _damga(d, manifest_dt, yerel_tz):
    if not d.gecerli or d.zaman is None:
        return DamgaOzeti(d.tsa, False, sorun=d.sorun or "")
    zaman = d.zaman if d.zaman.tzinfo else d.zaman.replace(tzinfo=UTC)
    return DamgaOzeti(d.tsa, True, _saat(zaman, yerel_tz), round((zaman - manifest_dt).total_seconds(), 1),
                      d.imzaci, d.zincir, d.kok)


def olustur(meta, manifest, manifest_ozeti, damgalar):
    """meta: yakalama.json; manifest: manifest.oku() result; damgalar: paket.DamgaSonucu list (any objects with
    tsa, gecerli, zaman, imzaci, zincir, kok, sorun)."""
    yerel_tz = _iso(meta["baslangic_yerel"]).tzinfo  # the capture's own offset, not the report machine's
    manifest_dt = _iso(manifest["olusturma_utc"])
    sunucu = meta.get("sunucu") or {}
    gorunum = meta.get("gorunum") or ()
    return RaporModeli(
        urun=meta.get("urun", ""), surum=meta.get("surum", ""),
        adres_istenen=meta.get("adres_istenen", ""), adres_son=meta.get("adres_son") or "",
        baslik=meta.get("baslik") or "",
        baslangic=_saat(_iso(meta["baslangic_utc"]), yerel_tz), manifest_zamani=_saat(manifest_dt, yerel_tz),
        yukleme_bitisi=meta.get("yukleme_bitisi", ""), yukleme_s=meta.get("yukleme_s"),
        ust_sinir_s=meta.get("ust_sinir_s"), on_yukleme_s=meta.get("on_yukleme_s"),
        eksik_gorsel=meta.get("eksik_gorsel"), notlar=tuple(meta.get("notlar") or ()),
        tarayici=meta.get("tarayici") or "", kullanici_araci=meta.get("kullanici_araci") or "",
        gorunur_pencere=bool(meta.get("gorunur_pencere")), gorunum=tuple(gorunum),
        sayfa_px=tuple(meta.get("sayfa_px") or ()),
        ip=sunucu.get("ip") or "", port=sunucu.get("port"), http_durumu=sunucu.get("durum"),
        sertifika=_sertifika(sunucu.get("tls"), yerel_tz),
        dosyalar=tuple((d["yol"], d["boyut"], d["sha256"]) for d in manifest["dosyalar"]),
        manifest_ozeti=manifest_ozeti,
        damgalar=tuple(_damga(d, manifest_dt, yerel_tz) for d in damgalar),
        video=meta.get("video") if (meta.get("video") or {}).get("dosya") else None,
        goruntu=meta.get("goruntu"),
    )
