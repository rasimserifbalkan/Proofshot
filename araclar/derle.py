"""Build (proje-baslama-talimatlari.md 8.2, koruma/butunluk-imzasi.md section 5); CloakPaste araclar/derle.py adapted:
compile -> smoke test -> sign -> verify -> tamper test -> smoke test again -> licences -> installer -> SHA256.
An exe that does not start, or is unsigned or unverified, is never packaged (exit code != 0).

    python araclar/derle.py            # release: refuses without public keys, build key or version >= 1.0.0
    python araclar/derle.py --deneme   # trial build with a throwaway build key, not for release

Output: build/Proofshot.dist/Proofshot.exe (Nuitka --standalone folder, option A) and
build/Proofshot-Setup-<version>.exe; a trial build's installer is ...-DENEME.exe (its exe fails the real build
key: Pro off for every buyer), so it can never be mistaken for a release.

Smoke test: 5 normal starts (each with its own empty data folder, the licence state read from the log) and the
undocumented self-check `Proofshot.exe --oz-denetim <folder>` (webproof/oz_denetim.py): a local data: page captured
with Edge started from the windowless exe (talimat 18: stdin=DEVNULL), package verified, no network.
"""

import argparse
import ctypes
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QLibraryInfo

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from araclar import imzala  # noqa: E402
from webproof import SURUM, URUN_ADI  # noqa: E402
from webproof.cekirdek import butunluk  # noqa: E402
from webproof.lisans_istemcisi import urun_ayari  # noqa: E402
from webproof.lisans_istemcisi.urun_ayari import SITE_KODU  # noqa: E402

AD = URUN_ADI
CIKTI = KOK / "build"
EXE = CIKTI / f"{AD}.dist" / f"{AD}.exe"
ANAHTAR_DOSYASI = KOK / "webproof" / "lisans_istemcisi" / "urun_ayari.py"
SIMGE = KOK / "araclar" / "simge.ico"
# Qt's own strings (Yes/No, OK, Cancel) in every program language: Nuitka does not copy PySide6's .qm files itself
# (found 2026-09-30: "Yes" on the Turkish licence question in the installed build).
DILLER = sorted(p.stem for p in (KOK / "webproof" / "diller").glob("*.json"))
QT_CEVIRILERI = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))


def on_kontrol():
    """Release gate: version, every public key set, and the build key on this machine is the one whose public half
    the program carries."""
    # Pro covers every 1.x update: nothing below 1.0.0 is ever released (same rule as CloakPaste, 2026-09-29).
    if int(SURUM.split(".")[0]) < 1:
        sys.exit(f"release version must be >= 1.0.0 (SURUM = {SURUM}); use --deneme for a trial build")
    eksik = [ad for ad, deger in (("URUN", urun_ayari.URUN), ("ETKINLESTIRME", urun_ayari.ETKINLESTIRME),
                                  ("DERLEME", urun_ayari.DERLEME)) if not deger]
    if eksik:
        sys.exit(f"public keys missing in urun_ayari.py: {', '.join(eksik)} (use --deneme for a trial build)")
    if not imzala.VARSAYILAN_ANAHTAR.exists():
        sys.exit(f"build key missing: {imzala.VARSAYILAN_ANAHTAR} (the shared key is never regenerated)")
    if urun_ayari.DERLEME.get(imzala.ANAHTAR_NO) != imzala.acik_anahtar(imzala.VARSAYILAN_ANAHTAR):
        sys.exit("the build key on this machine does not match DERLEME in urun_ayari.py")


def deneme_anahtari(klasor):
    """Throwaway build key pair for a trial build: its public half is compiled in only for the duration of the
    build (the source file is restored afterwards)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    pem = klasor / "deneme_derleme.pem"
    pem.write_bytes(Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return pem


# 8.2 [M]: the product's own Nuitka cache (module-cache, zig and its caches, downloads). The machine-wide
# %LOCALAPPDATA%\Nuitka cache is shared by every product built here and once produced an exe that died at start-up
# (CloakPaste, "init_fs_encoding"). Short path on purpose (MAX_PATH).
NUITKA_ONBELLEGI = KOK / "build" / "nk"
MODUL_ONBELLEGI = NUITKA_ONBELLEGI / "module-cache"


# Standard 8.5 (1.0.1, manager decisions 2026-10-09): what the program never uses stays out of the package; each entry
# is proved in tasks/todo.md. PNG is built into QtGui and icons are drawn with QSvgRenderer (no imageformats or
# iconengines plugin); Qt networking is only the local single-instance socket (no tls plugin); the PDF report is
# QPdfWriter (QtGui), never QtPdf; only the windows platform plugin is used; pywin32 came in through
# logging.handlers.NTEventLogHandler's lazy import (win32evtlogutil, win32evtlog), which the program never calls.
QT_EKLENTI_DISI = ("imageformats", "iconengines", "tls")
DLL_DISI = ("qt6pdf.dll", "PySide6/qt-plugins/platforms/qminimal.dll", "PySide6/qt-plugins/platforms/qoffscreen.dll",
            "PySide6/qt-plugins/platforms/qdirect2d.dll")
PYWIN32_DISI = ("win32evtlogutil", "win32evtlog")
# kucultme_denetimi: patterns against the path inside the program folder or the file name; any match stops the build.
SIZMAMALI = ("qt6pdf.dll", "PySide6/qt-plugins/imageformats/*", "PySide6/qt-plugins/iconengines/*",
             "PySide6/qt-plugins/tls/*", *DLL_DISI[1:], "pythoncom*", "pywintypes*", "win32api*", "win32evtlog*")
KALMALI = ("PySide6/qt-plugins/platforms/qwindows.dll", "PySide6/qt-plugins/styles/qmodernwindowsstyle.dll",
           "qt6svg.dll")


def nuitka_ortami():
    return {**os.environ, "NUITKA_CACHE_DIR": str(NUITKA_ONBELLEGI),
            "ZIG_GLOBAL_CACHE_DIR": str(NUITKA_ONBELLEGI / "zig-global"),
            "ZIG_LOCAL_CACHE_DIR": str(NUITKA_ONBELLEGI / "zig-local")}


def onbellegi_temizle():
    """Release builds start from an empty module cache (a poisoned entry made fresh exes crash now and then at
    start-up, talimat 18). Nuitka's own rebuildable cache in this product's build folder, no user data."""
    if MODUL_ONBELLEGI.exists():
        shutil.rmtree(MODUL_ONBELLEGI)
        print(f"removed {MODUL_ONBELLEGI}")


def derle(temiz=False):
    if temiz:
        onbellegi_temizle()
    paket = KOK / "webproof"
    komut = [
        sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads",
        "--enable-plugin=pyside6",
        "--windows-console-mode=disable",   # a window program; --oz-denetim writes its result to a file
        f"--output-dir={CIKTI}", f"--output-filename={AD}.exe",
        "--include-package=webproof",
        f"--include-data-dir={paket / 'diller'}=webproof/diller",
        f"--include-data-dir={paket / 'yardim'}=webproof/yardim",   # built-in help (5.14.6)
        f"--include-data-dir={paket / 'arayuz' / 'gelkansoft_tema' / 'simgeler'}"
        "=webproof/arayuz/gelkansoft_tema/simgeler",   # shared theme: Fluent icons + MIT notice
        f"--include-data-files={paket / 'arayuz' / 'urun_simgesi.svg'}=webproof/arayuz/urun_simgesi.svg",
        "--include-qt-plugins=sensible,styles,multimedia",   # windows11 style (5.15.1), Pro video (FFmpeg)
        f"--noinclude-qt-plugins={','.join(QT_EKLENTI_DISI)}",
        *(f"--noinclude-dlls={dll}" for dll in DLL_DISI),
        *(f"--include-data-files={QT_CEVIRILERI / f'qtbase_{dil}.qm'}=PySide6/translations/qtbase_{dil}.qm"
          for dil in DILLER),
        f"--windows-icon-from-ico={SIMGE}",   # araclar/simge.py (shared frame)
        f"--nofollow-import-to=pytest,araclar,tests,deney,{','.join(PYWIN32_DISI)}",
        # 8.1 [M]: complete version info (empty fields are one signal behind "Wacatac!ml" on unsigned exes)
        "--company-name=Gelkansoft", f"--product-name={AD}",
        f"--file-version={SURUM}", f"--product-version={SURUM}",
        f"--file-description={AD} - turns a web page into an evidence package that can be verified independently",
        "--copyright=Copyright (C) Gelkansoft",
        str(KOK / "giris.py"),
    ]
    print(" ".join(komut))
    # Fail now, not after a long compile, if an old dist is locked (e.g. a trial exe still running).
    for eski in (CIKTI / "giris.dist", EXE.parent):
        if eski.exists():
            try:
                shutil.rmtree(eski)
            except OSError as hata:
                sys.exit(f"cannot remove {eski} ({hata}); close any copy started from it")
    basla = time.monotonic()
    subprocess.run(komut, check=True, cwd=KOK, env=nuitka_ortami(), stdin=subprocess.DEVNULL)
    (CIKTI / "giris.dist").rename(EXE.parent)   # Nuitka names the folder after the entry script
    print(f"compiled in {time.monotonic() - basla:.0f} s")


FFMPEG = ("avutil", "swresample", "swscale", "avcodec", "avformat")   # load order: dependencies first


def ffmpeg_denetimi():
    """Pro video needs Qt Multimedia's FFmpeg plugin and the five FFmpeg DLLs next to it, each built LGPL-2.1 only
    (no --enable-gpl/nonfree/version3: asked from the DLLs themselves, not from their file names)."""
    eklenti = list(EXE.parent.rglob("ffmpegmediaplugin.dll"))
    if not eklenti:
        sys.exit("Qt Multimedia FFmpeg plugin missing from the program folder (video would fail): not packaged")
    bulunan = {ad: next(iter(EXE.parent.rglob(f"{ad}-*.dll")), None) for ad in FFMPEG}
    eksik = [ad for ad, yol in bulunan.items() if yol is None]
    if eksik:
        sys.exit(f"FFmpeg DLLs missing ({', '.join(eksik)}): not packaged")
    klasorler = {str(yol.parent) for yol in bulunan.values()}
    tutamaclar = [os.add_dll_directory(k) for k in klasorler]
    try:
        for ad, yol in bulunan.items():
            dll = ctypes.CDLL(str(yol))
            lisans, ayar = getattr(dll, f"{ad}_license"), getattr(dll, f"{ad}_configuration")
            lisans.restype = ayar.restype = ctypes.c_char_p
            metin, bayraklar = lisans().decode(), ayar().decode().split()
            yasak = [b for b in bayraklar if b in ("--enable-gpl", "--enable-nonfree", "--enable-version3")]
            if "LGPL version 2.1" not in metin or yasak:
                sys.exit(f"{yol.name} is not LGPL-2.1 only ({metin}; {yasak}): not packaged")
    finally:
        for t in tutamaclar:
            t.close()
    print(f"FFmpeg: {', '.join(sorted(y.name for y in bulunan.values()))} LGPL-2.1; plugin {eklenti[0].name}")


def kucultme_denetimi(klasor=None):
    """Standard 8.5: no part the program never uses came back (a Nuitka or PySide6 update can bring one in again),
    and the parts it does use are there."""
    klasor = klasor or EXE.parent
    sizan = sorted(p.relative_to(klasor).as_posix() for p in klasor.rglob("*") if p.is_file()
                   and any(fnmatch.fnmatch(p.relative_to(klasor).as_posix().lower(), k.lower())
                           or fnmatch.fnmatch(p.name.lower(), k.lower()) for k in SIZMAMALI))
    if sizan:
        sys.exit(f"parts the program never uses are in the program folder ({', '.join(sizan)}): not packaged")
    eksik = [k for k in KALMALI if not (klasor / k).is_file()]
    if eksik:
        sys.exit(f"parts the program needs are missing ({', '.join(eksik)}): not packaged")


def paket_denetimi():
    """What went into the program folder: version info complete (8.1 [M]), no test-only package, nothing the
    program never uses (8.5), and the video parts (FFmpeg, LGPL-2.1) complete."""
    gelistirme = sorted(p.name for p in EXE.parent.iterdir() if p.name.lower().startswith(("warcio", "pytest")))
    if gelistirme:
        sys.exit(f"test-only packages in the program folder ({', '.join(gelistirme)}): not packaged")
    kucultme_denetimi()
    eksik_ceviri = [dil for dil in DILLER if not (EXE.parent / "PySide6" / "translations" / f"qtbase_{dil}.qm").is_file()]
    if eksik_ceviri:
        sys.exit(f"Qt translations missing for {eksik_ceviri}: Qt buttons would stay English: not packaged")
    ffmpeg_denetimi()
    bilgi = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"(Get-Item -LiteralPath '{EXE}').VersionInfo | Select-Object CompanyName,ProductName,"
                            "FileDescription,LegalCopyright,FileVersion,ProductVersion | ConvertTo-Json"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, check=True).stdout
    alanlar = json.loads(bilgi)
    bos = [ad for ad, deger in alanlar.items() if not str(deger or "").strip()]
    if bos:
        sys.exit(f"empty version info fields {bos}: not packaged (8.1)")
    boyut = sum(p.stat().st_size for p in EXE.parent.rglob("*") if p.is_file())
    print(f"version info complete: {alanlar}")
    print(f"program folder: {boyut / 2**20:.1f} MB, exe {EXE.stat().st_size / 2**20:.1f} MB")


DUMAN_SURE = 45      # seconds a start may take to come up (log "started")
DUMAN_ACILIS = 5     # starts per smoke test: an intermittent start-up crash must show up here
OZ_DENETIM_SURE = 120


def _veri_klasoru(kok):
    """An empty data folder whose settings skip the first-run dialog, so "started" is logged without a click."""
    ayarlar = kok / AD / "ayarlar.json"
    ayarlar.parent.mkdir(parents=True)
    ayarlar.write_text(json.dumps({"ilk_acilis_tamam": True, "son_surum": SURUM}), encoding="utf-8")
    return kok


def _profil_birakildi(profil, sure=15):
    """The self-check's browser profile can be deleted: Edge is gone. A just-closed Edge holds its files for a few
    hundred ms (first trial build, 2026-09-30); still locked after `sure` seconds means a browser process survived
    the Job Object, which stops the build."""
    son = time.monotonic() + sure
    while True:
        try:
            shutil.rmtree(profil)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if time.monotonic() > son:
                sys.exit(f"smoke test: the self-check's browser profile is still locked after {sure} s "
                         "(a browser process outlived the program): not packaged")
            time.sleep(0.5)


KAPANIS_SURE = 20    # seconds a closed program may take to end on its own


def olumcul_kayitlar(metin):
    """Fatal entries of a cokme.log. faulthandler on Windows also writes handled exceptions with the error bit
    (0x8..., e.g. 0x8001010d under UI Automation): those are notes. Fatal = "Fatal Python error" or a fatal Windows
    exception, 0xC... or one faulthandler names (access violation, stack overflow...) (talimat 5.6 / 8.2, 2026-09-30)."""
    return [s for s in metin.splitlines()
            if s.startswith("Fatal Python error")
            or (s.startswith("Windows fatal exception:") and not s.startswith("Windows fatal exception: code 0x8"))]


def _temiz_kapanis(kod, veri, ne):
    """Exit code 0, an exit line in the log and no fatal entry in cokme.log (in the data folder, main.py
    kancalari_kur: faulthandler writes there on a native crash)."""
    cokme = veri / "cokme.log"
    olumcul = olumcul_kayitlar(cokme.read_text(encoding="utf-8", errors="replace")) if cokme.exists() else []
    gunluk = veri / "gunluk" / "uygulama.log"
    cikis_satiri = gunluk.exists() and "cikis sebep=" in gunluk.read_text(encoding="utf-8", errors="replace")
    if kod != 0 or olumcul or not cikis_satiri:
        sys.exit(f"smoke test: {ne} ended with exit code {kod & 0xFFFFFFFF:#x}, cokme.log fatal {olumcul}, exit "
                 f"line {cikis_satiri}: not packaged")


def _wm_close_qwindow(pid):
    import ctypes, ctypes.wintypes
    u32 = ctypes.windll.user32
    hedefler = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    def _cb(hwnd, _):
        p = ctypes.wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            cls = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, cls, 256)
            if "QWindow" in cls.value:
                hedefler.append(hwnd)
        return True
    u32.EnumWindows(_cb, 0)
    for h in hedefler:
        u32.PostMessageW(h, 0x0010, 0, 0)
    return bool(hedefler)


def _zorlamasiz_kapat(surec, veri, ne):
    """[M] talimat 8.2 m.3 (CloakPaste: kill() hid a 0xC0000005 on every close for months): close the program the way
    a user does, WM_CLOSE, and let it end on its own. kill() is only the fallback after
    the timeout, and then the build stops."""
    if not _wm_close_qwindow(surec.pid):
        subprocess.run(["taskkill", "/PID", str(surec.pid)], capture_output=True, stdin=subprocess.DEVNULL)
    try:
        kod = surec.wait(KAPANIS_SURE)
    except subprocess.TimeoutExpired:
        surec.kill()
        surec.wait()
        sys.exit(f"smoke test: {ne} did not end {KAPANIS_SURE} s after WM_CLOSE and was killed: not packaged")
    _temiz_kapanis(kod, veri, ne)


def duman_testi(imzali):
    """The exe really starts and is closed (5 times), and its self-check captures and verifies a page with Edge
    started from the windowless exe. Each run uses its own empty data folder: the user's settings, licence and
    browser profile are never touched. Before signing the integrity check must fail; after signing it must pass."""
    lisanslar, sureler, beklemeler = [], [], []
    with tempfile.TemporaryDirectory() as t:
        for n in range(1, DUMAN_ACILIS + 1):
            kok = _veri_klasoru(Path(t) / f"acilis{n}")
            gunluk = kok / AD / "gunluk" / "uygulama.log"
            surec = subprocess.Popen([str(EXE)], env={**os.environ, "LOCALAPPDATA": str(kok)},
                                     stdin=subprocess.DEVNULL)
            try:
                son = time.time() + DUMAN_SURE
                metin = ""
                while time.time() < son and surec.poll() is None and "started" not in metin:
                    time.sleep(0.5)
                    metin = gunluk.read_text(encoding="utf-8") if gunluk.exists() else ""
                if surec.poll() is not None:
                    sys.exit(f"smoke test: start {n}/{DUMAN_ACILIS} exited with code {surec.returncode}: not packaged")
                if "started" not in metin:
                    sys.exit(f"smoke test: start {n}/{DUMAN_ACILIS} did not come up in {DUMAN_SURE} s: not packaged")
                lisanslar += re.findall(r"license: (\w+)", metin)[-1:]
                sureler += [int(x) for x in re.findall(r"integrity check: (\d+) ms", metin)[-1:]]
                beklemeler += [int(x) for x in re.findall(r"integrity check waited: (\d+) ms", metin)[-1:]]
                _zorlamasiz_kapat(surec, kok / AD, f"start {n}/{DUMAN_ACILIS}")
            finally:
                if surec.poll() is None:   # only when a check above already stopped the build
                    surec.kill()
                    surec.wait()

        kok = _veri_klasoru(Path(t) / "oz")
        cikti = Path(t) / "oz_cikti"
        basla = time.monotonic()
        kod = subprocess.run([str(EXE), "--oz-denetim", str(cikti)], env={**os.environ, "LOCALAPPDATA": str(kok)},
                             stdin=subprocess.DEVNULL, timeout=OZ_DENETIM_SURE).returncode
        sonuc_dosyasi = cikti / "oz_denetim.json"
        sonuc = json.loads(sonuc_dosyasi.read_text(encoding="utf-8")) if sonuc_dosyasi.exists() else {}
        if not sonuc.get("tamam") or not sonuc.get("derlenmis"):
            sys.exit(f"smoke test: self-check failed (exit {kod}, {sonuc}): not packaged")
        _temiz_kapanis(kod, kok / AD, "self-check")
        oz_sure = time.monotonic() - basla
        _profil_birakildi(kok / AD / "tarayici")

    # Exact expectation with an empty data folder: unsigned = integrity fails, signed = plain free edition. Anything
    # else (above all "gelistirici": the exe believes it runs from source and opens Pro for everyone) stops it.
    beklenen = "ucretsiz" if imzali else "butunluk_bozuk"
    if lisanslar != [beklenen] * DUMAN_ACILIS:
        sys.exit(f"smoke test ({'signed' if imzali else 'unsigned'}): licence {lisanslar}, expected {beklenen}: "
                 "not packaged")
    print(f"smoke test ({'signed' if imzali else 'unsigned'}): started {DUMAN_ACILIS}/{DUMAN_ACILIS}, licence "
          f"{beklenen}, integrity check {sureler} ms (UI waited {beklemeler} ms); self-check ok in {oz_sure:.0f} s "
          f"(browser {sonuc.get('tarayici')}, files {sonuc.get('dosyalar')})")


def imzala_ve_dogrula(anahtar, derleme_anahtarlari):
    duman_testi(imzali=False)   # an exe that does not start is never signed
    imzala.imzala(EXE, anahtar)
    veri = EXE.read_bytes()
    if not butunluk.dogrula(veri, SITE_KODU, derleme_anahtarlari):
        sys.exit("signature does not verify with the product's own code: not packaged")
    bozuk = bytearray(veri)
    bozuk[len(bozuk) // 3] ^= 0x01
    if butunluk.dogrula(bytes(bozuk), SITE_KODU, derleme_anahtarlari):
        sys.exit("tampered copy still verifies: not packaged")
    print("signature verified; tampered copy rejected")
    duman_testi(imzali=True)


KURULUM_BETIGI = KOK / "araclar" / "kurulum.iss"


def iscc():
    """Inno Setup compiler (7 or 6; the shared template is tested with both): ISCC env var, else the per-user and
    machine install folders."""
    adaylar = [os.environ.get("ISCC", "")]
    for kok in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""),
                os.environ.get("ProgramFiles(x86)", "")):
        for surum in ("7", "6"):
            adaylar += [str(Path(kok) / "Programs" / f"Inno Setup {surum}" / "ISCC.exe"),
                        str(Path(kok) / f"Inno Setup {surum}" / "ISCC.exe")]
    for aday in adaylar:
        if aday and Path(aday).is_file():
            return aday
    sys.exit("Inno Setup not found (set ISCC to ISCC.exe): installer not built")


def lisans_dosyasi_denetimi(metin):
    """The installer's THIRD-PARTY-LICENSES.md carries every notice the program needs (8.3.2, shared generator 1.2.0):
    FFmpeg's LGPL-2.1 text and source, Python's OpenSSL, the third-party code in the Qt DLLs and in Qt Multimedia,
    and Nuitka's runtime exception (talimat 4.3, 2026-10-08)."""
    from PySide6 import __version__ as qt

    from araclar import ucuncu_taraf
    from araclar.lisans.ucuncu_taraf import openssl_surumu

    gerekli = {f"## {ucuncu_taraf.FFMPEG_BASLIGI}": "the FFmpeg LGPL-2.1 text",
               "ffmpeg.org/releases/ffmpeg-7.1.5": "the FFmpeg source link",
               f"## OpenSSL {openssl_surumu()} (bundled with Python": "Python's OpenSSL notice",
               f"## Qt {qt} third-party components": "the Qt third-party notice",
               f"## Qt {qt} qtmultimedia third-party components": "the Qt Multimedia (FFmpeg) notice",
               "AGPL-3.0 with the Nuitka Runtime Library Exception 1.0": "the Nuitka licence row"}
    eksik = [ne for parca, ne in gerekli.items() if parca not in metin]
    if eksik:
        sys.exit(f"THIRD-PARTY-LICENSES.md lacks {', '.join(eksik)}: installer not built")


def kurulum(deneme):
    """Installer from the signed, verified, smoke-tested program folder only (after imzala_ve_dogrula)."""
    ad = f"{AD}-Setup-{SURUM}" + ("-DENEME" if deneme else "")
    from araclar import ucuncu_taraf
    lisanslar = ucuncu_taraf.uret(CIKTI / "THIRD-PARTY-LICENSES.md")   # full texts from package metadata (8.3.2)
    lisans_dosyasi_denetimi(lisanslar.read_text(encoding="utf-8"))
    subprocess.run([iscc(), "/Qp", f"/DSurum={SURUM}", f"/DKaynak={EXE.parent}", f"/DCiktiAdi={ad}",
                    f"/DLisanslar={lisanslar}", f"/DSimge={SIMGE}", f"/O{CIKTI}", str(KURULUM_BETIGI)],
                   check=True, stdin=subprocess.DEVNULL)
    cikti = CIKTI / f"{ad}.exe"
    print(f"{cikti} ({cikti.stat().st_size / 2**20:.1f} MB)\nSHA256 {hashlib.sha256(cikti.read_bytes()).hexdigest()}")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true", help="trial build, not for release")
    a.add_argument("--temiz", action="store_true", help="trial build from an empty Nuitka module cache")
    args = a.parse_args()
    if not args.deneme:
        on_kontrol()
        derle(temiz=True)
        paket_denetimi()
        imzala_ve_dogrula(imzala.VARSAYILAN_ANAHTAR, urun_ayari.DERLEME)
    else:
        with tempfile.TemporaryDirectory() as t:
            pem = deneme_anahtari(Path(t))
            acik = imzala.acik_anahtar(pem)
            asil = ANAHTAR_DOSYASI.read_text(encoding="utf-8")
            # Whatever DERLEME holds, the trial build compiles the throwaway key in instead; the file is restored
            # byte for byte afterwards.
            satirlar = re.findall(r"^DERLEME = .*$", asil, re.M)
            if len(satirlar) != 1:
                sys.exit("trial build expects exactly one 'DERLEME = ...' line in urun_ayari.py")
            try:
                ANAHTAR_DOSYASI.write_text(
                    asil.replace(satirlar[0],
                                 f"DERLEME = {{{imzala.ANAHTAR_NO}: bytes.fromhex({acik.hex()!r})}}  # TRIAL"),
                    encoding="utf-8", newline="\n")
                derle(temiz=args.temiz)
            finally:
                ANAHTAR_DOSYASI.write_text(asil, encoding="utf-8", newline="\n")
            paket_denetimi()
            imzala_ve_dogrula(pem, {imzala.ANAHTAR_NO: acik})
        print("TRIAL BUILD: throwaway build key, not for release")
    print(f"{EXE}\nSHA256 {hashlib.sha256(EXE.read_bytes()).hexdigest()}")
    kurulum(args.deneme)


if __name__ == "__main__":
    main()
