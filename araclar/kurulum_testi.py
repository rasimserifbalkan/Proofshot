"""Installer tests (talimat 8.3.6) on this machine, with the 18 [M] safety rule: the machine's own Proofshot state
(an installed copy, the data folder %LOCALAPPDATA%\\Proofshot, HKCU\\Software\\Gelkansoft\\Proofshot, the link scheme)
is recorded first, backed up, and put back at the end; the end state is compared with the start and printed.

    python araclar/kurulum_testi.py [--deneme]      # installers from build/ (derle.py; --deneme: ...-DENEME.exe)

Uses per-user silent installs only (no admin, no clicks). Needs the program folder build/Proofshot.dist and its
licence file from the same derle.py run; builds an older (0.0.9) and a newer (patch + 1) installer from it with ISCC.
"""

import argparse
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from ctypes import wintypes
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from araclar import derle  # noqa: E402

AD = derle.AD
APPID = "{21B75D6E-8649-4B92-8465-67EE33FD5EA6}"
KALDIRMA = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APPID}_is1"
SEMA = r"Software\Classes\gelkansoft-proofshot"
AYAR_KAYDI = rf"Software\Gelkansoft\{AD}"
VERI = Path(os.environ["LOCALAPPDATA"]) / AD
UYGULAMA = Path(os.environ["LOCALAPPDATA"]) / "Programs" / AD
GUNLUK = VERI / "gunluk" / "uygulama.log"
u32 = ctypes.WinDLL("user32")
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
sonuclar = []


def _degisen_anahtarlar(once, sonra):
    """Names of the settings keys that differ (never their values: a case folder path is user content)."""
    try:
        a, b = (json.loads(x) if x else {} for x in (once, sonra))
    except ValueError:
        return "unreadable"
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def kontrol(ad, tamam, ayrinti=""):
    sonuclar.append((ad, bool(tamam)))
    print(f"[{'OK' if tamam else 'FAIL'}] {ad}" + (f" — {ayrinti}" if ayrinti else ""), flush=True)


def anahtar_var(yol):
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, yol))
        return True
    except FileNotFoundError:
        return False


def deger(yol, ad):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, yol) as k:
            return winreg.QueryValueEx(k, ad)[0]
    except FileNotFoundError:
        return None


def agac_ozeti(kok):
    """{relative path: sha256} of a folder (the data folder before and after)."""
    if not kok.exists():
        return {}
    return {str(p.relative_to(kok)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(kok.rglob("*")) if p.is_file()}


def durum():
    return {"kurulu": anahtar_var(KALDIRMA), "surum": deger(KALDIRMA, "DisplayVersion"),
            "uygulama_klasoru": UYGULAMA.exists(), "sema": anahtar_var(SEMA),
            "ayar_kaydi": anahtar_var(AYAR_KAYDI), "veri_dosya_sayisi": len(agac_ozeti(VERI))}


def calisan_kopyalar():
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"@(Get-Process -Name {AD} -ErrorAction SilentlyContinue | ForEach-Object {{ $_.Path }})"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    return [s for s in cikti.splitlines() if s.strip()]


def test_kopyalarini_kapat():
    """Close copies started from the test install folder: WM_CLOSE first, then stop them (they are the test's own,
    installed minutes ago). True when none of any Proofshot runs any more."""
    for _ in range(5):
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Get-Process -Name {AD} -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like "
                        f"'{UYGULAMA}*' }} | ForEach-Object {{ $_.CloseMainWindow() | Out-Null }}"],
                       stdin=subprocess.DEVNULL)
        time.sleep(2)
        if not calisan_kopyalar():
            return True
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-Process -Name {AD} -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like "
                    f"'{UYGULAMA}*' }} | Stop-Process -Force"], stdin=subprocess.DEVNULL)
    time.sleep(2)
    return not calisan_kopyalar()


def veriyi_geri_koy(yedek_veri):
    """Put the data folder back from the backup without ever losing it: the current folder is renamed aside first
    (a locked folder cannot be renamed, so nothing is deleted then), the backup copied in, the aside folder removed
    last. 2026-09-30: an earlier version deleted in place while a test copy still held the log open."""
    if not test_kopyalarini_kapat():
        sys.exit(f"an Proofshot copy still runs; data folder NOT restored, backup kept at {yedek_veri}")
    kenar = VERI.with_name(f"{AD}.test-{int(time.time())}")
    if VERI.exists():
        VERI.rename(kenar)   # raises when anything is still locked: then the data is untouched
    if yedek_veri.exists():
        shutil.copytree(yedek_veri, VERI)
    shutil.rmtree(kenar, ignore_errors=True)


def pencereleri_kapat(pid, sure=20):
    son = time.monotonic() + sure
    while time.monotonic() < son:
        bulunan = []

        def geri(hwnd, _):
            p = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid and u32.IsWindowVisible(hwnd):
                bulunan.append(hwnd)
            return True

        u32.EnumWindows(ENUM(geri), 0)
        if not bulunan and not any(True for _ in calisan_kopyalar()):
            return True
        for hwnd in bulunan:
            u32.PostMessageW(hwnd, 0x0010, 0, 0)
        time.sleep(1)
    return False


def gunluk_satirlari(once):
    metin = GUNLUK.read_text(encoding="utf-8") if GUNLUK.exists() else ""
    return metin[once:]


def _metin(yol):
    """Inno Setup log as text (UTF-16 with BOM or UTF-8, depending on the version)."""
    veri = yol.read_bytes() if yol.exists() else b""
    return veri.decode("utf-16") if veri[:2] == b"\xff\xfe" else veri.decode("utf-8", "replace")


def kur(kurulum, gunluk_dosyasi):
    return subprocess.run([str(kurulum), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={gunluk_dosyasi}"],
                          stdin=subprocess.DEVNULL, timeout=300).returncode


def ac_ve_kapat(ad):
    """Start the installed program, wait for "started" in the log, close it with WM_CLOSE (no mouse)."""
    once = len(GUNLUK.read_text(encoding="utf-8")) if GUNLUK.exists() else 0
    surec = subprocess.Popen([str(UYGULAMA / f"{AD}.exe")], stdin=subprocess.DEVNULL)
    son = time.monotonic() + 45
    while time.monotonic() < son and "started" not in gunluk_satirlari(once):
        time.sleep(0.5)
    yeni = gunluk_satirlari(once)
    kapandi = pencereleri_kapat(surec.pid)
    satirlar = [s.split(": ", 1)[-1] for s in yeni.splitlines()
                if any(k in s for k in ("license:", "integrity check", "started", "CRITICAL"))]
    # On a data folder whose first run is not done yet the introduction dialog comes first and "started" follows
    # only after it (5.14.7); WM_CLOSE then closes the dialog and the window. Up = the licence line was written.
    kontrol(ad, "license:" in yeni and "CRITICAL" not in yeni and kapandi
            and "cikis sebep=pencere_kapatma" in gunluk_satirlari(once), "; ".join(satirlar))


def surum_kurulumu(klasor, surum, deneme):
    """An installer for another version from the same program folder (same AppId)."""
    ad = f"{AD}-Setup-{surum}-TEST"
    subprocess.run([derle.iscc(), "/Qp", f"/DSurum={surum}", f"/DKaynak={derle.EXE.parent}", f"/DCiktiAdi={ad}",
                    f"/DLisanslar={derle.CIKTI / 'THIRD-PARTY-LICENSES.md'}", f"/DSimge={derle.SIMGE}", f"/O{klasor}",
                    str(derle.KURULUM_BETIGI)], check=True, stdin=subprocess.DEVNULL)
    return klasor / f"{ad}.exe"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true")
    args = a.parse_args()
    kurulum = derle.CIKTI / (f"{AD}-Setup-{derle.SURUM}" + ("-DENEME" if args.deneme else "") + ".exe")
    baslangic = durum()
    print("machine state before:", json.dumps(baslangic), flush=True)
    if baslangic["kurulu"] or baslangic["uygulama_klasoru"] or calisan_kopyalar():
        sys.exit("an Proofshot installation or running copy exists: tests that replace or remove it need the "
                 "owner's permission first (talimat 18) — stopped, nothing changed")
    veri_ozeti = agac_ozeti(VERI)
    yedek = Path(tempfile.mkdtemp(prefix="proofshot_yedek_"))
    if VERI.exists():
        shutil.copytree(VERI, yedek / "veri")
    kayit_yedegi = yedek / "ayar_kaydi.reg"
    if baslangic["ayar_kaydi"]:
        subprocess.run(["reg", "export", rf"HKCU\{AYAR_KAYDI}", str(kayit_yedegi), "/y"], check=True,
                       capture_output=True, stdin=subprocess.DEVNULL)
    print(f"backup: {len(veri_ozeti)} files, registry key {'saved' if baslangic['ayar_kaydi'] else 'absent'}",
          flush=True)
    gunlukler = Path(tempfile.mkdtemp(prefix="proofshot_kurulum_gunlugu_"))
    try:
        kod = kur(kurulum, gunlukler / "kur.log")
        kontrol("silent per-user install", kod == 0 and (UYGULAMA / f"{AD}.exe").exists(), f"exit {kod}")
        kontrol("installed under %LOCALAPPDATA%\\Programs (no admin rights)", UYGULAMA.exists())
        kontrol("third-party licences installed", (UYGULAMA / "THIRD-PARTY-LICENSES.md").exists())
        komut = deger(SEMA + r"\shell\open\command", "")
        kontrol("link scheme registered with one argument", komut == f'"{UYGULAMA / (AD + ".exe")}" "%1"', komut)
        ac_ve_kapat("installed program opens and closes (exit line written)")

        with tempfile.TemporaryDirectory() as t:
            eski = surum_kurulumu(Path(t), "0.0.9", args.deneme)
            yeni_surum = ".".join(derle.SURUM.split(".")[:2] + [str(int(derle.SURUM.split(".")[2]) + 1)])
            yeni = surum_kurulumu(Path(t), yeni_surum, args.deneme)   # always newer than the version under test
            ayar = (VERI / "ayarlar.json").read_bytes() if (VERI / "ayarlar.json").exists() else b""
            kod = kur(eski, gunlukler / "eski.log")
            kontrol("older version cannot be installed over a newer one",
                    kod != 0 and deger(KALDIRMA, "DisplayVersion") == derle.SURUM, f"exit {kod}")
            surec = subprocess.Popen([str(UYGULAMA / f"{AD}.exe")], stdin=subprocess.DEVNULL)
            time.sleep(8)
            kod = kur(yeni, gunlukler / "yeni.log")
            kayit = _metin(gunlukler / "yeni.log")
            try:
                kapandi = surec.wait(timeout=60) is not None
            except subprocess.TimeoutExpired:
                kapandi = False
            bulundu = [s for s in kayit.splitlines() if "application" in s.lower() and "restart" not in s.lower()]
            kontrol("install while running: the running copy is found and closed (silent mode closes it)",
                    kapandi and bool(bulundu), " | ".join(s.split("   ")[-1].strip() for s in bulundu[:3]))
            surum_kayitli = deger(KALDIRMA, "DisplayVersion")
            sonra = (VERI / "ayarlar.json").read_bytes() if (VERI / "ayarlar.json").exists() else b""
            # The running copy the installer closes saves its own window geometry ("pencere") on the way out
            # (main.py cikarken); every other setting must come through the upgrade unchanged (measured 2026-10-07).
            degisen = _degisen_anahtarlar(ayar, sonra)
            kontrol("newer version installs over the older one and keeps the settings",
                    kod == 0 and surum_kayitli == yeni_surum and bool(sonra) and degisen in ([], ["pencere"]),
                    f"exit {kod}; version {surum_kayitli!r} (expected {yeni_surum}); changed settings keys {degisen}")
            ac_ve_kapat("upgraded program opens and closes")

        kaldirici = UYGULAMA / "unins000.exe"
        kod = subprocess.run([str(kaldirici), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                             stdin=subprocess.DEVNULL, timeout=300).returncode
        for _ in range(30):  # the uninstaller finishes from a copy of itself
            if not UYGULAMA.exists():
                break
            time.sleep(1)
        kontrol("silent uninstall removes the program, the link scheme and the uninstall entry",
                kod == 0 and not UYGULAMA.exists() and not anahtar_var(SEMA) and not anahtar_var(KALDIRMA), f"exit {kod}")
        kontrol("silent uninstall keeps the user's data (folder and registry)", VERI.exists())
    finally:
        for yol in calisan_kopyalar():
            print("still running after the tests:", yol, flush=True)
        veriyi_geri_koy(yedek / "veri")
        if kayit_yedegi.exists():
            subprocess.run(["reg", "import", str(kayit_yedegi)], check=True, capture_output=True,
                           stdin=subprocess.DEVNULL)
        son = durum()
        print("machine state after:", json.dumps(son), flush=True)
        kontrol("machine back to its state before the tests", son == baslangic)
        kontrol("data folder restored byte for byte", agac_ozeti(VERI) == veri_ozeti,
                f"{len(veri_ozeti)} files compared")
        shutil.rmtree(yedek, ignore_errors=True)
        print(f"setup logs: {gunlukler}")
    basarisiz = [ad for ad, tamam in sonuclar if not tamam]
    print(f"{len(sonuclar) - len(basarisiz)}/{len(sonuclar)} passed")
    return 1 if basarisiz else 0


if __name__ == "__main__":
    sys.exit(main())
