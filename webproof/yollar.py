"""Every path the program uses, in one place (start-up instructions 3.1, 5.4).

No admin rights are needed, so data is per user under %LOCALAPPDATA%. Case folders
(the evidence itself) go where the user chooses; the default is under Documents.
"""

import os
from pathlib import Path

from . import URUN_ADI


def _yerel():
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def veri_dizini():
    r"""%LOCALAPPDATA%\<product>: settings, log, lisans.json."""
    return _yerel() / URUN_ADI


def paket_aile_adi():
    """The package family name when running from the MSIX package (Microsoft Store), else None."""
    try:
        import ctypes
        from ctypes import wintypes

        uzunluk = wintypes.UINT(0)
        k32 = ctypes.windll.kernel32
        if k32.GetCurrentPackageFamilyName(ctypes.byref(uzunluk), None) != 122:   # ERROR_INSUFFICIENT_BUFFER
            return None   # APPMODEL_ERROR_NO_PACKAGE: an ordinary (Inno Setup or source) run
        tampon = ctypes.create_unicode_buffer(uzunluk.value)
        if k32.GetCurrentPackageFamilyName(ctypes.byref(uzunluk), tampon) == 0:
            return tampon.value
    except (AttributeError, OSError):   # not Windows, or Windows before 8: never packaged
        return None
    return None


def gunluk_dizini():
    return veri_dizini() / "gunluk"


def ayar_dosyasi():
    return veri_dizini() / "ayarlar.json"


def tarayici_profili():
    """Proofshot's own browser profile (never the user's everyday profile, .claude/rules/delil.md).
    Kept between captures so the user can sign in to a site once.
    In the MSIX package Windows redirects this program's %LOCALAPPDATA% writes into the package's LocalCache, but the
    browser runs outside the package and would use the real path: its profile (cache, cookies of captured sites) was
    left in the real %LOCALAPPDATA% after the package was removed (measured 2026-10-07). Both are given the package's
    own folder instead, which the program sees at the same place and Windows removes with the package."""
    aile = paket_aile_adi()
    if aile:
        return _yerel() / "Packages" / aile / "LocalCache" / "Local" / URUN_ADI / "tarayici"
    return veri_dizini() / "tarayici"


def lisans_dosyasi():
    return veri_dizini() / "lisans.json"


def varsayilan_vaka_koku():
    r"""Documents\<product>. The user can pick another root in Settings."""
    return _belgeler() / URUN_ADI


def _belgeler():
    # The Documents folder can be redirected (OneDrive, another drive); ask the shell.
    try:
        import ctypes
        from ctypes import wintypes

        tampon = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        CSIDL_PERSONAL = 5
        if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, 0, tampon) == 0:
            return Path(tampon.value)
    except (AttributeError, OSError):
        pass  # not Windows or shell32 unavailable: fall back below
    return Path.home() / "Documents"
