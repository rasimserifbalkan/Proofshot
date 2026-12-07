"""Batch capture list (Pro "toplu"): the pasted or imported text turned into the addresses to capture. Pure.

One address per line; empty lines and lines starting with # are skipped; an exact repeat is captured once; only
http(s) addresses are captured, the rest are listed back so the user sees what was left out and why.
"""

from dataclasses import dataclass

EN_COK = 1000  # addresses per batch


@dataclass(frozen=True)
class Liste:
    adresler: tuple        # to capture, in the user's order
    gecersiz: tuple        # (line number, text): not an http(s) address
    tekrar: int = 0        # exact repeats dropped
    fazla: int = 0         # beyond EN_COK, not captured


def adresleri_ayikla(metin):
    adresler, gecersiz, gorulen, tekrar = [], [], set(), 0
    for no, satir in enumerate(metin.splitlines(), 1):
        satir = satir.strip()
        if not satir or satir.startswith("#"):
            continue
        if not satir.lower().startswith(("http://", "https://")) or any(c.isspace() for c in satir):
            gecersiz.append((no, satir))
            continue
        if satir in gorulen:
            tekrar += 1
            continue
        gorulen.add(satir)
        adresler.append(satir)
    return Liste(tuple(adresler[:EN_COK]), tuple(gecersiz), tekrar, max(0, len(adresler) - EN_COK))
