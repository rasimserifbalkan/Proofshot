"""Product name and identities (rename to Proofshot, user approval 2026-10-07).

No earlier working name (Attestshot, PageSeal) and no old key prefix ("AS-") is left in the code, texts, help, installer
script, tests or site kit. Left out on purpose: the shared copies (changed only at their source in gelkansoft.com), the
history records (tasks/, deney/, proje.md, satis/surumler.md, lisansvekoruma.md, CLAUDE.md say when and why the name
changed) and the copy of the start-up instructions in the repository root.
"""

import re
from pathlib import Path

from webproof import URUN_ADI
from webproof.lisans_istemcisi import urun_ayari

KOK = Path(__file__).resolve().parent.parent
ORTAK = [KOK / "webproof" / "arayuz" / "gelkansoft_tema", KOK / "araclar" / "lisans"]
TARANAN = [KOK / "webproof", KOK / "araclar", KOK / "tests", KOK / "site-bilgileri", KOK / ".claude" / "rules"]
TEKLER = [KOK / "README.md", KOK / "pyproject.toml"]
UZANTI = {".py", ".json", ".md", ".iss", ".txt", ".toml", ".svg", ".xml"}
ESKI_ADLAR = re.compile(r"attestshot|page\s?seal", re.I)
ESKI_ON_EK = re.compile(r"\bAS-\d")


def _dosyalar():
    for p in [q for a in TARANAN for q in a.rglob("*")] + TEKLER:
        if not p.is_file() or p.suffix not in UZANTI or "__pycache__" in p.parts or p == Path(__file__):
            continue
        if p == KOK / "araclar" / "gelkansoft.iss" or any(o in p.parents for o in ORTAK):
            continue
        if KOK / "webproof" / "lisans_istemcisi" in p.parents and p.name != "urun_ayari.py":
            continue   # the shared licence client
        yield p


def test_kimlikler():
    assert URUN_ADI == "Proofshot"
    assert (urun_ayari.SITE_KODU, urun_ayari.URUN_KODU, urun_ayari.ON_EK) == ("proofshot", 5, "PS")


def test_eski_ad_ve_on_ek_kalmadi():
    kalan = []
    for p in _dosyalar():
        for no, satir in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if ESKI_ADLAR.search(satir) or ESKI_ON_EK.search(satir):
                kalan.append(f"{p.relative_to(KOK)}:{no}: {satir.strip()[:80]}")
    assert kalan == [], "\n".join(kalan)
