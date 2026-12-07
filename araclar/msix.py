"""Microsoft Store package (MSIX) from the release dist folder. Same shape as CloakPaste's araclar/msix.py.

    python araclar/msix.py             pack build/Proofshot-<version>.msix (for Partner Center)
    python araclar/msix.py --kayit     also register the unpacked layout for a local test (Developer Mode)
    python araclar/msix.py --kaldir    remove the locally registered package

Input is only the dist folder araclar/derle.py signed, verified and smoke-tested: the exe must carry this version
and a valid integrity signature, or nothing is packed. The Store signs the package after certification; the files
inside (the exe and its own integrity signature) are not changed by that. The site download (Inno Setup installer)
is built by derle.py as before. Inside the package Windows redirects the program's %LOCALAPPDATA% and HKCU writes to
the package's own storage (removed with the package); case folders stay where the user chose them.
"""

import argparse
import hashlib
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from araclar.derle import CIKTI, EXE  # noqa: E402
from webproof import SURUM, URUN_ADI  # noqa: E402
from webproof.cekirdek import butunluk  # noqa: E402
from webproof.lisans_istemcisi import urun_ayari  # noqa: E402

SABLON = KOK / "araclar" / "msix" / "AppxManifest.xml"
DUZEN = CIKTI / "msix" / URUN_ADI            # unpacked package layout
PAKET_ADI = "GelkanSoft.Proofshot"          # Partner Center reservation (manifest Identity/Name)
SIMGE = KOK / "webproof" / "arayuz" / "urun_simgesi.svg"
# Package logo files, the size each one is shown at (scale 100)
VARLIKLAR = {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}


def paket_surumu():
    """Store versions have four parts; the last is reserved for the Store and stays 0."""
    parca = SURUM.split(".")
    if len(parca) != 3 or not all(p.isdigit() for p in parca):
        sys.exit(f"SURUM {SURUM!r} is not major.minor.patch")
    return f"{SURUM}.0"


def sdk_araci(ad):
    """A tool (makeappx.exe) from the newest Windows SDK (x64)."""
    kok = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
    adaylar = sorted(kok.glob(f"10.*/x64/{ad}"), key=lambda p: [int(x) for x in p.parent.parent.name.split(".")])
    if not adaylar:
        sys.exit(f"{ad} not found under {kok}: install the Windows SDK")
    return adaylar[-1]


def powershell(komut):
    return subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL)


def dist_dogrula():
    """The dist must be this version's signed release build (derle.py), nothing else."""
    if not EXE.is_file():
        sys.exit(f"{EXE} missing: run python araclar/derle.py first")
    surum = powershell(f"(Get-Item -LiteralPath '{EXE}').VersionInfo.FileVersion").stdout.strip()
    if surum != paket_surumu():
        sys.exit(f"dist exe is {surum!r}, source is {SURUM}: rebuild with derle.py")
    if not butunluk.dogrula(EXE.read_bytes(), urun_ayari.SITE_KODU, urun_ayari.DERLEME):
        sys.exit("dist exe has no valid integrity signature: not packed")


def varliklari_ciz(klasor):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    QGuiApplication.instance() or QGuiApplication(["msix"])
    cizici = QSvgRenderer(str(SIMGE))
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, boyut in VARLIKLAR.items():
        resim = QImage(boyut, boyut, QImage.Format.Format_ARGB32)
        resim.fill(Qt.GlobalColor.transparent)
        p = QPainter(resim)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cizici.render(p, QRectF(0, 0, boyut, boyut))
        p.end()
        if not resim.save(str(klasor / ad)):
            sys.exit(f"cannot write {ad}")


def duzen_kur():
    if DUZEN.exists():   # this tool's own earlier layout under build/
        shutil.rmtree(DUZEN)
    shutil.copytree(EXE.parent, DUZEN)
    (DUZEN / "AppxManifest.xml").write_text(SABLON.read_text(encoding="utf-8").replace("{SURUM}", paket_surumu()),
                                            encoding="utf-8")
    varliklari_ciz(DUZEN / "Assets")


def paketle():
    cikti = CIKTI / f"{URUN_ADI}-{SURUM}.msix"
    subprocess.run([str(sdk_araci("makeappx.exe")), "pack", "/o", "/d", str(DUZEN), "/p", str(cikti)], check=True,
                   stdin=subprocess.DEVNULL)
    print(f"{cikti} ({cikti.stat().st_size / 2**20:.1f} MB)\nSHA256 {hashlib.sha256(cikti.read_bytes()).hexdigest()}")
    return cikti


def gelistirici_modu():
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock") as a:
            return winreg.QueryValueEx(a, "AllowDevelopmentWithoutDevLicense")[0] == 1
    except OSError:
        return False


def kaydet():
    """Local test only: registers the unpacked layout for this user (no certificate, no admin). Needs Developer
    Mode, which this tool never switches on."""
    if not gelistirici_modu():
        sys.exit("Developer Mode is off (Settings > For developers): the layout cannot be registered")
    s = powershell(f"Add-AppxPackage -Register '{DUZEN / 'AppxManifest.xml'}'")
    if s.returncode:
        sys.exit(f"Add-AppxPackage failed: {s.stderr.strip()[:600]}")
    print(f"registered {PAKET_ADI} from {DUZEN}")


PROTOKOL = rf"Software\Classes\gelkansoft-{urun_ayari.SITE_KODU}"


def _protokol_kalintisi():
    """Windows leaves an empty protocol key (only "URL:..." and "URL Protocol") in HKCU after removing a registered
    layout (measured 2026-10-07); the installer test then sees a scheme that no installation owns. True when the key is
    that empty stub: an Inno Setup installation's own key has a shell\\open\\command subkey and is never touched."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PROTOKOL) as a:
            return winreg.QueryInfoKey(a)[0] == 0
    except FileNotFoundError:
        return False


def kaldir():
    s = powershell(f"Get-AppxPackage -Name {PAKET_ADI} | Remove-AppxPackage")
    if s.returncode:
        sys.exit(f"Remove-AppxPackage failed: {s.stderr.strip()[:600]}")
    print(f"removed {PAKET_ADI}")
    if _protokol_kalintisi():
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, PROTOKOL)
        print(f"removed the empty protocol key Windows left behind (HKCU\\{PROTOKOL})")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--kayit", action="store_true", help="register the layout for a local test (Developer Mode)")
    a.add_argument("--kaldir", action="store_true", help="remove the locally registered package")
    args = a.parse_args()
    if args.kaldir:
        kaldir()
        return
    dist_dogrula()
    duzen_kur()
    paketle()
    if args.kayit:
        kaydet()


if __name__ == "__main__":
    main()
