"""Build smoke test rules that must hold without building (araclar/derle.py)."""

import pytest

pytest.importorskip("PySide6")
from araclar import derle  # noqa: E402


def _veri(tmp_path, cokme=b"", cikis=True):
    (tmp_path / "gunluk").mkdir()
    (tmp_path / "cokme.log").write_bytes(cokme)   # main.py creates it empty at every start
    (tmp_path / "gunluk" / "uygulama.log").write_text(
        "started\n" + ("cikis sebep=pencere\n" if cikis else ""), encoding="utf-8")
    return tmp_path


def test_temiz_kapanis_gecer(tmp_path):
    derle._temiz_kapanis(0, _veri(tmp_path), "start 1/5")


def test_ele_alinmis_istisna_kaydi_olumcul_sayilmaz(tmp_path):
    """faulthandler also writes handled 0x8... exceptions (0x8001010d under UI Automation, 2026-09-30): a note."""
    not_ = b"Windows fatal exception: code 0x8001010d\n\nCurrent thread 0x00003ffc (most recent call first):\n"
    derle._temiz_kapanis(0, _veri(tmp_path, cokme=not_), "start 1/5")


@pytest.mark.parametrize("kod,cokme,cikis", [
    (0xC0000005, b"", True),                               # access violation on close (the CloakPaste case)
    (0, b"Windows fatal exception: access violation", True),   # faulthandler wrote, exit code still 0
    (0, b"Windows fatal exception: code 0xc0000409", True),    # unnamed but 0xC: fatal
    (0, b"Fatal Python error: Segmentation fault", True),
    (0, b"", False),                                       # ended without the program's own exit line
])
def test_kirli_kapanis_derlemeyi_durdurur(tmp_path, kod, cokme, cikis):
    """[M] talimat 8.2 m.3: a close that crashes must stop the build, never be hidden by kill()."""
    with pytest.raises(SystemExit) as hata:
        derle._temiz_kapanis(kod, _veri(tmp_path, cokme, cikis), "start 1/5")
    assert "not packaged" in str(hata.value)


def _paket(kok, *dosyalar):
    """A program folder with the parts that must stay plus the given extra files."""
    for yol in (*derle.KALMALI, "Proofshot.exe", "qt6core.dll", *dosyalar):
        (kok / yol).parent.mkdir(parents=True, exist_ok=True)
        (kok / yol).write_bytes(b"x")
    return kok


def test_kucultulmus_paket_gecer(tmp_path):
    derle.kucultme_denetimi(_paket(tmp_path))


@pytest.mark.parametrize("sizan", [
    "qt6pdf.dll", "PySide6/qt-plugins/imageformats/qjpeg.dll", "PySide6/qt-plugins/imageformats/qpdf.dll",
    "PySide6/qt-plugins/iconengines/qsvgicon.dll", "PySide6/qt-plugins/tls/qschannelbackend.dll",
    "PySide6/qt-plugins/platforms/qminimal.dll", "PySide6/qt-plugins/platforms/qoffscreen.dll",
    "PySide6/qt-plugins/platforms/qdirect2d.dll", "pythoncom314.dll", "pywintypes314.dll", "win32api.pyd",
    "win32evtlog.pyd",
])
def test_cikarilan_dosya_geri_sizarsa_derleme_durur(tmp_path, sizan):
    """Standard 8.5 (1.0.1): parts the program never uses (proved in tasks/todo.md) stay out; one coming back with a
    Nuitka or PySide6 update stops the build instead of shipping silently."""
    with pytest.raises(SystemExit) as hata:
        derle.kucultme_denetimi(_paket(tmp_path, sizan))
    assert "not packaged" in str(hata.value) and sizan.rsplit("/", 1)[-1] in str(hata.value)


def _lisans_metni():
    from PySide6 import __version__ as qt

    from araclar import ucuncu_taraf
    from araclar.lisans.ucuncu_taraf import openssl_surumu

    return "\n".join([f"## {ucuncu_taraf.FFMPEG_BASLIGI}", "https://ffmpeg.org/releases/ffmpeg-7.1.5.tar.xz",
                      f"## OpenSSL {openssl_surumu()} (bundled with Python: ssl, hashlib) — Apache License 2.0",
                      f"## Qt {qt} third-party components", f"## Qt {qt} qtmultimedia third-party components",
                      "| Nuitka | 4.2.2 | AGPL-3.0 with the Nuitka Runtime Library Exception 1.0 | https://nuitka.net/ |"])


def test_lisans_dosyasi_tam_gecer():
    derle.lisans_dosyasi_denetimi(_lisans_metni())


@pytest.mark.parametrize("satir", range(6))
def test_lisans_dosyasinda_eksik_bildirim_kurulumu_durdurur(satir):
    """Generator 1.2.0 (2026-10-09): Python's OpenSSL, the Qt and Qt Multimedia notices and the Nuitka exception row
    must be in the installer's licence file, like the FFmpeg text before them."""
    satirlar = _lisans_metni().split("\n")
    del satirlar[satir]
    with pytest.raises(SystemExit) as hata:
        derle.lisans_dosyasi_denetimi("\n".join(satirlar))
    assert "installer not built" in str(hata.value)


@pytest.mark.parametrize("eksik", ["PySide6/qt-plugins/platforms/qwindows.dll",
                                   "PySide6/qt-plugins/styles/qmodernwindowsstyle.dll", "qt6svg.dll"])
def test_kalmasi_gereken_eksikse_derleme_durur(tmp_path, eksik):
    (_paket(tmp_path) / eksik).unlink()
    with pytest.raises(SystemExit) as hata:
        derle.kucultme_denetimi(tmp_path)
    assert "not packaged" in str(hata.value)
