import json
import re
import string
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent / "webproof"


def _dil(kod):
    return json.loads((KOK / "diller" / f"{kod}.json").read_text(encoding="utf-8"))


def _yer_tutucular(metin):
    return {ad for _, ad, _, _ in string.Formatter().parse(metin) if ad}


def _dinamik():
    """Keys built at runtime (f-strings over a table): derived from the same tables, so they cannot drift."""
    from webproof import ozellikler
    from webproof.arayuz import ana_pencere, ayarlar_penceresi, yakalama_isci, yardim_penceresi
    from webproof.lisans_istemcisi import etkinlestirme
    from webproof.lisans_istemcisi.lisans import Durum
    from webproof.sistem import yakalayici

    anahtarlar = set()
    for kod in ozellikler.HEPSI:
        anahtarlar |= {f"ozellik.{kod}.ad", f"ozellik.{kod}.aciklama", f"ozellik.{kod}.fayda"}
    for durum in Durum:  # every state of the shared client has its texts
        anahtarlar |= {f"durum.{durum.value}", f"lisans.durum.{durum.value}", f"lisans.aciklama.{durum.value}"}
    anahtarlar |= {f"bolum.{kod}" for kod, _, _ in (*ana_pencere.BOLUMLER, ana_pencere.PRO_BOLUMU, ana_pencere.LISANS_BOLUMU)}
    anahtarlar |= {f"ayarlar.bolum.{kod}" for kod, _ in ayarlar_penceresi.BOLUMLER}
    anahtarlar |= {f"yardim.konu.{kod}" for kod in yardim_penceresi.KONULAR}
    anahtarlar |= {f"dogrula.adim.{kod}" for kod in ("ozet", "damga", "sonuc")}
    anahtarlar |= {f"ayarlar.dil.{k}" for k in ("sistem", "tr", "en")}
    anahtarlar |= {f"yakala.adim.{k}" for k in yakalayici.ADIMLAR + yakalama_isci.SON_ADIMLAR}
    anahtarlar |= {f"rapor.not.{k}" for k in yakalayici.NOTLAR}
    anahtarlar |= {f"lisans.red.{k}" for k in etkinlestirme.REDDEDEN}
    anahtarlar |= {f"damga.durum.{k}" for k in ("guvenilir", "kok_guvenilmez", "eksik_zincir", "gecersiz", "denetlenemedi")}
    anahtarlar |= {f"dogrula.dosya.{k}" for k in ("ayni", "degismis", "eksik", "fazla")}
    anahtarlar |= {f"ayarlar.tema.{k}" for k in ("sistem", "acik", "koyu")}
    return anahtarlar


def _kullanilan():
    """Every dotted string literal in the code counts as used (keys are also passed through
    helpers such as _grup(...) and adres_ac(...), not only D("...")), plus the dynamic ones."""
    kullanilan = _dinamik()
    for py in KOK.rglob("*.py"):
        kullanilan |= set(re.findall(r'["\']([a-z_]+(?:\.[a-z_0-9]+)+)["\']', py.read_text(encoding="utf-8")))
    return kullanilan


def test_tr_en_ayni_anahtarlar_ve_yer_tutucular():
    tr, en = _dil("tr"), _dil("en")
    assert tr.keys() == en.keys()
    for k in tr:
        assert _yer_tutucular(tr[k]) == _yer_tutucular(en[k]), k


def test_koddaki_her_d_anahtari_dosyada_var():
    tr = _dil("tr")
    koddaki = set()
    for py in KOK.rglob("*.py"):
        # both quote styles: a key inside an f-string is single-quoted and must be checked too
        koddaki |= set(re.findall(r'\bD\(\s*["\']([^"\']+)["\']', py.read_text(encoding="utf-8")))
    assert not (koddaki | _dinamik()) - tr.keys()


def test_dosyada_olu_anahtar_yok():
    assert not _dil("tr").keys() - _kullanilan()


def test_eksik_anahtar_ingilizceye_duser(monkeypatch):
    from webproof import ceviri

    ceviri.yukle("tr")
    monkeypatch.setitem(ceviri._metin, "menu.dosya", "")
    assert ceviri.D("menu.dosya") == "&File"
    assert ceviri.D("yok.boyle.anahtar") == "yok.boyle.anahtar"


def test_bilinmeyen_dil_ingilizce():
    from webproof import ceviri

    ceviri.yukle("xx")
    assert ceviri.etkin_dil() == "en"


def test_rapor_muhurlu_diye_satilmaz():
    """The report is not signed or sealed: no user-facing text may say so (2026-09-30, [M] no unfounded claim)."""
    metinler = [*_dil("tr").values(), *_dil("en").values()]
    metinler += [p.read_text(encoding="utf-8") for p in (KOK / "yardim").rglob("*.md")]
    for metin in metinler:
        assert "mühür" not in metin.lower() and "sealed" not in metin.lower(), metin[:80]


def test_metin_dili_kurallari():
    """Text review (U-UX-09, 2026-10-01) kept by a test: one purchase verb ("Pro'yu al" / "Get Pro", 5.16.7), no
    unfounded claim (CLAUDE.md [M]), TR addresses the user as "siz"; eIDAS only in the report's disclaimer."""
    yasak = [r"yükselt", r"upgrade", r"kırılmaz", r"unbreakable", r"admissible", r"legally binding",
             r"mahkemede (geçerli|kabul edilir)(?! mi)", r"\bsen\b", r"\bsenin\b", r"\bsana\b"]
    for dil in ("tr", "en"):
        for anahtar, metin in _dil(dil).items():
            kucuk = metin.replace("&", "").lower()
            for kalip in yasak:
                assert not re.search(kalip, kucuk), (dil, anahtar, kalip)
            if "eidas" in kucuk:
                assert anahtar == "rapor.eidas" and ("iddia edilmez" in kucuk or "not claimed" in kucuk), anahtar


def test_site_adresleri_tam_dosya_adi():
    """The site serves only full file names (Options -MultiViews); the short About links of 1.0.0 gave 404 and are
    rescued only by .htaccess redirects. Standard 5.10 (2026-10-09): these four addresses are pinned, and every other
    site address is a full .html name or a folder ending in "/" (optionally with a #fragment)."""
    beklenen = {"tr": {"adres.gizlilik": "https://gelkansoft.com/tr/proofshot/gizlilik.html",
                       "adres.lisanslar": "https://gelkansoft.com/tr/proofshot/lisanslar.html"},
                "en": {"adres.gizlilik": "https://gelkansoft.com/proofshot/privacy.html",
                       "adres.lisanslar": "https://gelkansoft.com/proofshot/licenses.html"}}
    for dil, adresler in beklenen.items():
        metinler = _dil(dil)
        for anahtar, adres in adresler.items():
            assert metinler[anahtar] == adres, (dil, anahtar)
        for anahtar, adres in metinler.items():
            if anahtar.startswith("adres."):
                yol = adres.split("#", 1)[0]
                tam_ad = yol.endswith(".html") or yol.endswith("/")
                assert yol.startswith("https://gelkansoft.com/") and tam_ad, (dil, anahtar, adres)
