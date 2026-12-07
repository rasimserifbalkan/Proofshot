"""Video recorder pause detection (phase 2d): window state, not frame gaps; interval within +-0.5 s of the truth."""
import pytest

pytest.importorskip("PySide6.QtMultimedia")
from PySide6.QtCore import QCoreApplication  # noqa: E402

from webproof.arayuz import video_kaydedici  # noqa: E402
from webproof.sistem import pencereler  # noqa: E402

ADIM = 0.25   # the recorder's poll interval (QTimer 250 ms)


@pytest.fixture
def surucu(monkeypatch):
    """Returns calistir(gorunur, sure) -> (recorder, pause signal times); `gorunur(t)` is the real window state."""
    QCoreApplication.instance() or QCoreApplication([])
    saat = {"t": 0.0}
    monkeypatch.setattr(video_kaydedici.time, "monotonic", lambda: saat["t"])

    def calistir(gorunur, sure):
        monkeypatch.setattr(pencereler, "gosteriliyor", lambda _h: gorunur(saat["t"]))
        k = video_kaydedici.VideoKaydedici()
        k._hwnd, k._basla, k._kesinti_basi = 1, 0.0, None
        k._bilgi = {"kare": 0, "siyah": 0, "ornek": 0, "kesintiler": [], "hata": ""}
        sinyal = []
        k.duraksadi.connect(lambda: sinyal.append(saat["t"]))
        for i in range(int(sure / ADIM) + 1):
            saat["t"] = i * ADIM
            k._izle()
        return k, sinyal

    return calistir


def test_kesinti_araligi_yarim_saniye_icinde(surucu):
    kucuk, geri = 2.13, 5.07
    k, sinyal = surucu(lambda t: not (kucuk <= t < geri), 8.0)
    [[bas, son]] = k._bilgi["kesintiler"]
    assert abs(bas - kucuk) <= 0.5 and abs(son - geri) <= 0.5
    assert len(sinyal) == 1 and sinyal[0] - kucuk <= 0.5   # the UI warning comes within half a second


def test_duragan_sayfa_kesinti_sayilmaz(surucu):
    """A still page sends no frames at all (WGC); that alone is not a pause (false pause measured 2026-09-30)."""
    k, sinyal = surucu(lambda t: True, 10.0)
    assert k._bilgi["kare"] == 0 and k._bilgi["kesintiler"] == [] and sinyal == []


def test_iki_kesinti_ayri_kaydedilir(surucu):
    k, _ = surucu(lambda t: not (1.0 <= t < 2.0 or 4.0 <= t < 6.5), 8.0)
    assert k._bilgi["kesintiler"] == [[1.0, 2.0], [4.0, 6.5]]
