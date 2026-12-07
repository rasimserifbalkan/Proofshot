"""The product's input to the shared third-party license generator (araclar/lisans/, copied unchanged from
koruma/kurulum/lisans/ 1.2.0): which distributions are in the compiled program and which extra license texts ship.
Same shape as CloakPaste araclar/ucuncu_taraf.py. 1.2.0 adds Python's OpenSSL, the Qt DLLs' own third-party notice
and, with qt_ek, Qt Multimedia's (FFmpeg); given the program folder it stops on a part without a notice (qt6pdf).

    python araclar/ucuncu_taraf.py [output]     # default: build/THIRD-PARTY-LICENSES.md

FFmpeg 7.1.5 (LGPL-2.1-or-later) comes with Qt Multimedia for the Pro video: its full text is LGPL_2_1 below and
its source link is in the table; derle.py refuses a build whose FFmpeg DLLs, multimedia plugin or this text is missing.
"""

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from araclar.lisans.ucuncu_taraf import LGPL_2_1  # noqa: E402
from araclar.lisans.ucuncu_taraf import uret as ortak_uret  # noqa: E402
from webproof import SURUM, URUN_ADI  # noqa: E402

TABLO = KOK / "site-bilgileri" / "yasal" / "third-party-en.md"
PAKET = KOK / "build" / f"{URUN_ADI}.dist"   # the compiled program folder (derle.py)
FLUENT = KOK / "webproof" / "arayuz" / "gelkansoft_tema" / "simgeler" / "LICENSE-fluentui.txt"

# Distributions whose code is in the compiled program (same list as the table).
DAGITIMLAR = ["PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6", "websockets", "cryptography", "cffi",
              "pycparser", "Nuitka"]
FFMPEG_BASLIGI = "GNU LGPL v2.1 (FFmpeg 7.1.5)"   # derle.py looks for this heading in the generated file


def uret(cikti):
    return ortak_uret(urun=URUN_ADI, surum=SURUM, tablo=TABLO, dagitimlar=DAGITIMLAR, cikti=cikti,
                      ek_metinler={"Fluent UI System Icons (MIT)": FLUENT, FFMPEG_BASLIGI: LGPL_2_1},
                      lgpl=True, python=True, qt_ek=["qtmultimedia"], paket=PAKET)


if __name__ == "__main__":
    yol = uret(Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "build" / "THIRD-PARTY-LICENSES.md")
    print(f"{yol} ({yol.stat().st_size // 1024} KB)")
