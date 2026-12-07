"""Paths (webproof/yollar.py): the browser profile follows the program into the MSIX package storage."""

from webproof import URUN_ADI, yollar


def test_paketsiz_profil_veri_klasorunde(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(yollar, "paket_aile_adi", lambda: None)
    assert yollar.tarayici_profili() == tmp_path / URUN_ADI / "tarayici"


def test_msix_profili_paketin_kendi_klasorunde(monkeypatch, tmp_path):
    """The browser runs outside the package: it must get the package's real LocalCache folder, which the program sees
    at the same place and Windows removes with the package (measured 2026-10-07: the profile was left behind)."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(yollar, "paket_aile_adi", lambda: "GelkanSoft.Proofshot_abc")
    assert yollar.tarayici_profili() == (tmp_path / "Packages" / "GelkanSoft.Proofshot_abc" / "LocalCache" / "Local"
                                         / URUN_ADI / "tarayici")


def test_test_sureci_paketli_degil():
    assert yollar.paket_aile_adi() is None   # the real Windows call, from an ordinary process
