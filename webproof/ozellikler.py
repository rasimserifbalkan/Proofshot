"""The single Pro table (start-up instructions 6.6): every screen asks here, nowhere else.

Decided 2026-09-29 by the user (satis/surumler.md): Free = full-page screenshot, SHA-256 manifest, case
folder, package verification; Pro = RFC 3161 timestamp, PDF report, HTML/WARC, scrolling capture,
batch URL list, video (experiment D4v worked 2026-09-29: Qt Multimedia, no separate FFmpeg download).
`hazir` is False until the feature really works in code (principle 4: nothing unbuilt is sold);
the UI shows unready features as "in preparation", never as working.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Ozellik:
    kod: str
    pro: bool
    hazir: bool = False


# Order = order on the capture screen. Texts: diller/*.json "ozellik.<kod>.ad" / ".aciklama" / ".fayda"
# (fayda: the one-sentence benefit in the Pro balloon, 5.16.2).
YAKALAMA = (
    Ozellik("ekran_goruntusu", pro=False, hazir=True),
    Ozellik("ozet", pro=False, hazir=True),
    Ozellik("zaman_damgasi", pro=True, hazir=True),
    Ozellik("rapor", pro=True, hazir=True),  # 2026-09-30, phase 2c
    Ozellik("arsiv", pro=True, hazir=True),  # 2026-09-30, phase 2d (MHTML + WARC)
    Ozellik("video", pro=True, hazir=True),  # 2026-09-30, phase 2d (Qt Multimedia, window-state pauses)
    Ozellik("kaydirarak", pro=True, hazir=True),  # 2026-09-30, phase 2d
)
TOPLU = Ozellik("toplu", pro=True, hazir=True)  # 2026-09-30, phase 2d
HEPSI = {o.kod: o for o in (*YAKALAMA, TOPLU)}


# The one price line (satis/surumler.md, user decision 2026-09-29): shown on the Pro page (5.16.3, 5.16.4a).
FIYAT_USD = "14.44"   # canonical with a dot; screens format it for the language
CIHAZ_SAYISI = 3
IADE_GUN = 14

PRO_DURUMLARI = frozenset({"pro", "gelistirici"})  # lisans.Durum values that switch Pro on
_durum = None


def durumu_tazele(sonuc):
    """Set the licence decision (lisans.Sonuc from sistem/lisans_deposu) the screens ask about.
    Called at start-up and after every licence change; screens never compute it themselves."""
    global _durum
    _durum = sonuc


def lisans_durumu():
    return _durum


def pro_acik():
    """All implemented features are unlocked (Free & Open Source under MIT)."""
    return True


def kullanilabilir(kod):
    return HEPSI[kod].hazir
