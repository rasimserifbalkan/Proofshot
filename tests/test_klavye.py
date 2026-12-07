"""Keyboard use (5.14.1, 5.14.4): every labelled control and menu command has an access key,
and no two share a letter in the same scope, in every language."""

import json
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent / "webproof"
MENULER = ["menu.dosya", "menu.araclar", "menu.yardim"]
# Keys that share one Alt scope (a visible page with the menu bar, one menu, one dialog).
GRUPLAR = {
    "yakala sayfasi": MENULER + ["yakala.adres", "yakala.vaka", "yakala.toplu", "yakala.dugme"],
    "vakalar sayfasi": MENULER + ["vakalar.klasor", "vakalar.yeni"],
    "dogrula sayfasi": MENULER + ["dogrula.dugme"],
    "dosya menusu": ["menu.yeni_yakalama", "menu.yeni_vaka", "menu.vaka_klasoru", "menu.cikis"],
    "araclar menusu": ["menu.dogrula", "menu.toplu", "menu.ayarlar"],
    "yardim menusu": ["menu.kilavuz", "menu.sss", "menu.lisans", "menu.pro_al", "menu.gunluk", "menu.destek",
                      "menu.hakkinda"],
    "ayarlar": ["ayarlar.dil", "ayarlar.tema", "ayarlar.vaka_koku", "ayarlar.sec"],
    "yeni vaka": ["vaka.ad", "vaka.olustur"],
    "lisans": ["lisans.anahtar", "lisans.etkinlestir", "lisans.kaldir"],  # links take Tab, not Alt
    "pro balonu": ["pro.al"],
    "ilk acilis": ["vaka.ad", "ilk.olustur", "ilk.atla"],
}


def _harf(metin):
    metin = metin.replace("&&", "")
    i = metin.find("&")
    return metin[i + 1].lower() if i >= 0 else None


@pytest.mark.parametrize("dil", ["tr", "en"])
@pytest.mark.parametrize("grup", sorted(GRUPLAR))
def test_erisim_tuslari_var_ve_cakismiyor(dil, grup):
    metin = json.loads((KOK / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
    harfler = [_harf(metin[k]) for k in GRUPLAR[grup]]
    assert None not in harfler, [k for k, h in zip(GRUPLAR[grup], harfler) if h is None]
    assert len(set(harfler)) == len(harfler), dict(zip(GRUPLAR[grup], harfler))


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_uc_nokta_yalniz_ek_bilgi_isteyen_komutta(dil):
    """5.14.1: "Settings", "Help", "About" take no ellipsis; "License…" does."""
    metin = json.loads((KOK / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
    for k in ("menu.ayarlar", "menu.kilavuz", "menu.hakkinda"):
        assert "…" not in metin[k], k
    assert metin["menu.lisans"].endswith("…")
