"""Build-time integrity signing (koruma/butunluk-imzasi.md section 5). CloakPaste araclar/imzala.py without key
generation: the shared build key already exists on the build machine and a new one is never made ([M]).

    python araclar/imzala.py <exe>                 # append the signature block
    python araclar/imzala.py --dogrula <exe>       # verify with the product's own code

The private key stays in %USERPROFILE%\\.gelkansoft\\derleme_anahtari.pem (never the repo, package or server; never
printed). Uses `cryptography` for signing.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cryptography.hazmat.primitives import serialization  # noqa: E402

from webproof.cekirdek import butunluk  # noqa: E402
from webproof.lisans_istemcisi.urun_ayari import SITE_KODU  # noqa: E402

VARSAYILAN_ANAHTAR = Path(os.environ.get("USERPROFILE", Path.home())) / ".gelkansoft" / "derleme_anahtari.pem"
ANAHTAR_NO = 1


class ImzaHatasi(RuntimeError):
    pass


def acik_anahtar(anahtar_yolu):
    """Public half of the build key (to compare with urun_ayari.DERLEME before building)."""
    ozel = serialization.load_pem_private_key(Path(anahtar_yolu).read_bytes(), password=None)
    return ozel.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def imzala(exe, anahtar_yolu, k=ANAHTAR_NO, site_kodu=SITE_KODU):
    exe = Path(exe)
    veri = exe.read_bytes()
    if butunluk.blok_bul(veri) is not None:
        raise ImzaHatasi("already signed")
    if butunluk._alanlar(veri)[2] is not None:
        raise ImzaHatasi("has an Authenticode table: add our block before Authenticode signing")
    ozel = serialization.load_pem_private_key(Path(anahtar_yolu).read_bytes(), password=None)
    imza = ozel.sign(butunluk.mesaj(site_kodu, butunluk.ozet(veri, len(veri))))
    exe.write_bytes(veri + imza + bytes([k]) + b"\0\0\0" + butunluk.SIHIR)


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("exe", type=Path)
    a.add_argument("--dogrula", action="store_true")
    a.add_argument("--anahtar", type=Path, default=VARSAYILAN_ANAHTAR)
    args = a.parse_args(argv)
    if args.dogrula:
        from webproof.lisans_istemcisi.urun_ayari import DERLEME
        tamam = butunluk.dogrula(args.exe.read_bytes(), SITE_KODU, DERLEME)
        print("valid" if tamam else "INVALID")
        return 0 if tamam else 1
    imzala(args.exe, args.anahtar)
    print(f"signed: {args.exe}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
