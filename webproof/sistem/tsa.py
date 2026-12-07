"""RFC 3161 client: send only a SHA-256 digest to a timestamp authority, get a verified timestamp back.

Nothing but the digest leaves the machine (.claude/rules/delil.md). Runs on a worker thread, never on
the UI thread (5.2). The free public TSAs below are NOT eIDAS-qualified timestamp services unless the
provider says so for that endpoint; the report and the help say this plainly (decision 2026-09-29).
"""

import secrets
import urllib.request

from ..cekirdek import rfc3161

ZAMAN_ASIMI = 15  # s
# (code, address); several are used per capture (Pro: multiple TSAs), so one outage does not lose the stamp.
# Default = providers whose roots Windows trusts (chain "guvenilir" measured 2026-09-29): a stamp whose root the
# user's machine does not trust weakens the evidence. The others only when the user adds them.
VARSAYILAN = (
    ("digicert", "http://timestamp.digicert.com"),
    ("globalsign", "http://timestamp.globalsign.com/tsa/r6advanced1"),
)
ISTEGE_BAGLI = (
    ("freetsa", "https://freetsa.org/tsr"),                     # private root, not trusted by Windows
    ("sectigo", "https://timestamp.sectigo.com/qualified"),     # root not in this machine's Windows cache
)
ADLAR = {"digicert": "DigiCert", "globalsign": "GlobalSign", "freetsa": "FreeTSA", "sectigo": "Sectigo"}


def ad(kod):
    """Display name of a TSA code (a proper name, not translated); unknown codes show as they are."""
    return ADLAR.get(kod, kod)


def damga_al(ozet, adres, zaman_asimi=ZAMAN_ASIMI):
    """(reply bytes, rfc3161.Damga, rfc3161.Imzaci) for `ozet` (32-byte SHA-256).
    Raises rfc3161.DamgaHatasi for a refused, mismatched or badly signed reply and OSError when the
    TSA cannot be reached. The reply bytes are what gets stored next to the manifest (*.tsr)."""
    nonce = secrets.randbits(63)
    istek = urllib.request.Request(adres, data=rfc3161.istek(ozet, nonce),
                                   headers={"Content-Type": "application/timestamp-query"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as cevap:
        ham = cevap.read(1024 * 1024)  # a timestamp reply is a few KB; refuse to buffer more
    damga = rfc3161.yanit_coz(ham, ozet, nonce)
    return ham, damga, rfc3161.imza_dogrula(damga)
