"""Capture engine: load criterion and network log (pure), Job Object cleanup, and a live end-to-end capture."""

import json
import subprocess
import sys
import time

import pytest

from webproof.cekirdek import yukleme
from webproof.cekirdek.ag_kaydi import AgKaydi


def test_yuklendi_dom_ve_sessizlik():
    y = yukleme.Yukleme(0.0)
    y.olay("Network.requestWillBeSent", 0.5)
    assert y.bitti_mi(3.0) is None  # no DOMContentLoaded yet
    y.olay("Page.domContentEventFired", 3.1)
    y.olay("Network.responseReceived", 3.2)
    assert y.bitti_mi(4.0) is None  # only 0.8 s quiet
    assert y.bitti_mi(4.7) == yukleme.SESSIZ


def test_yuklendi_ust_sinir():
    y = yukleme.Yukleme(0.0, ust_sinir=10)
    y.olay("Page.domContentEventFired", 1)
    for t in range(1, 11):
        y.olay("Network.dataReceived", t)  # endless live traffic (the bbc.com case)
    assert y.bitti_mi(10.0) == yukleme.UST_SINIRA_TAKILDI


def test_load_olayi_kullanilmaz():
    y = yukleme.Yukleme(0.0)
    y.olay("Page.loadEventFired", 1)
    assert y.bitti_mi(5) is None  # load alone is not enough (D1)


def _olay(yontem, **p):
    return {"method": yontem, "params": p}


def test_ag_kaydi_ana_belge_ve_tls():
    k = AgKaydi()
    k.olay(_olay("Network.requestWillBeSent", requestId="1", type="Document"))
    k.olay(_olay("Network.responseReceived", requestId="1", type="Document", response={
        "url": "https://ornek.com/", "status": 200, "mimeType": "text/html", "remoteIPAddress": "93.184.215.14",
        "remotePort": 443, "protocol": "h2", "securityState": "secure",
        "securityDetails": {"protocol": "TLS 1.3", "cipher": "AES_128_GCM", "subjectName": "ornek.com",
                            "issuer": "Bir CA", "validFrom": 1, "validTo": 2, "sanList": ["ornek.com"]}}))
    k.olay(_olay("Network.requestWillBeSent", requestId="2", type="Image"))
    k.olay(_olay("Network.loadingFailed", requestId="2"))
    veri = k.json_verisi()
    assert veri["istek_sayisi"] == 2 and veri["basarisiz"] == 1 and veri["yanit_sayisi"] == 1
    assert veri["ana_belge"]["ip"] == "93.184.215.14" and veri["ana_belge"]["tls"]["protokol"] == "TLS 1.3"


class _CanliTrafik:
    """A page that never goes quiet: a network event every 50 ms."""
    def olay_al(self, zaman_asimi):
        time.sleep(0.05)
        return {"method": "Network.dataReceived", "params": {"requestId": "1"}}


def test_sessizlik_beklemesi_canli_trafikte_sinirli():
    from webproof.sistem import yakalayici

    t0 = time.monotonic()
    yakalayici._bekle(_CanliTrafik(), 0.8, AgKaydi(), lambda: False, en_fazla=0.5)
    assert time.monotonic() - t0 < 0.8


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object")
def test_surec_stdin_devralmaz_ve_hata_kodu_gunluge(monkeypatch, caplog):
    """Talimat §18 [M]: a console-less build has no valid stdin, so every child gets DEVNULL; a start failure
    logs its codes only, never the command line (it holds the profile path)."""
    from webproof.sistem import is_nesnesi

    cagri = {}

    def sahte_popen(komut, **secenek):
        cagri.update(secenek)
        raise OSError(6, "The handle is invalid", None, 6)

    monkeypatch.setattr(is_nesnesi.subprocess, "Popen", sahte_popen)
    with is_nesnesi.IsNesnesi() as nesne, pytest.raises(OSError):
        nesne.baslat(["msedge.exe", "--user-data-dir=C:/Users/gizli/profil"])
    assert cagri["stdin"] is subprocess.DEVNULL
    assert "winerror=6" in caplog.text and "gizli" not in caplog.text


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object")
def test_is_nesnesi_cocuk_surecleri_de_kapatir():
    from webproof.sistem.is_nesnesi import IsNesnesi

    kod = ("import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']);"
           " time.sleep(60)")
    with IsNesnesi() as nesne:
        ana = nesne.baslat([sys.executable, "-c", kod])
        time.sleep(1.5)
        cocuk = _cocuklar(ana.pid)
        assert len(cocuk) == 1
    # no sleep: kapat() returns only when the whole tree is gone (a browser still ending held its profile and
    # made the next start fail, 2026-09-30)
    assert ana.poll() is not None
    assert not _calisiyor(cocuk[0])


def _cocuklar(pid):
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}' | "
                            "ForEach-Object { $_.ProcessId }"], capture_output=True, text=True).stdout
    return [int(x) for x in cikti.split()]


def _calisiyor(pid):
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"$p = Get-Process -Id {pid} -ErrorAction SilentlyContinue; [bool]($p -and -not $p.HasExited)"],
                           capture_output=True, text=True).stdout.strip()
    return cikti == "True"


@pytest.mark.ag
def test_canli_yakalama(tmp_path, monkeypatch):
    """Real Edge (headless here so the desktop is not disturbed), example.com: capture folder, manifest
    verifies, and no browser process survives the capture."""
    from webproof import yollar
    from webproof.cekirdek import manifest as mf
    from webproof.sistem import paket, yakalayici

    profil = tmp_path / "profil"
    monkeypatch.setattr(yollar, "tarayici_profili", lambda: profil)
    adimlar = []
    sonuc = yakalayici.yakala("https://example.com/", tmp_path / "vaka", ilerleme=adimlar.append, gorunur=False)
    assert adimlar == list(yakalayici.ADIMLAR)
    dosyalar = sorted(p.name for p in sonuc.klasor.iterdir())
    assert dosyalar == ["ag.json", "ekran.png", "manifest.json", "sayfa.mhtml", "sayfa.warc.gz", "yakalama.json"]
    meta = json.loads((sonuc.klasor / "yakalama.json").read_text(encoding="utf-8"))
    assert meta["yukleme_bitisi"] == "sessiz" and meta["tarayici"] and meta["sunucu"]["ip"]
    _, farklar, ozet = paket.dogrula(sonuc.klasor)
    assert mf.butun_mu(farklar) and ozet == sonuc.manifest_ozeti
    assert _kalan_edge(profil) == 0


def _kalan_edge(profil):
    """Live msedge processes started with this profile folder: matched by its full path. The folder name alone
    ("profil") also matched another tool's Edge on this machine (…\\.gelkansoft\\yukleyici-profil, 2026-10-09)."""
    time.sleep(1)
    kalan = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "@(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { "
                            f"$_.CommandLine -like '*{profil}*' -and (Get-Process -Id $_.ProcessId "
                            "-ErrorAction SilentlyContinue) -and -not (Get-Process -Id $_.ProcessId).HasExited }).Count"],
                           capture_output=True, text=True).stdout.strip()
    return int(kalan)


@pytest.mark.ag
def test_canli_iptal_tarayici_birakmaz(tmp_path, monkeypatch):
    """Cancel while the page loads: YakalamaIptal, the unfinished folder is removed, and the Job Object takes every
    Edge process."""
    from webproof import yollar
    from webproof.sistem import yakalayici

    profil = tmp_path / "profil"
    monkeypatch.setattr(yollar, "tarayici_profili", lambda: profil)
    adimlar = []
    with pytest.raises(yakalayici.YakalamaIptal) as hata:
        yakalayici.yakala("https://en.wikipedia.org/wiki/Timestamp", tmp_path / "vaka", ilerleme=adimlar.append,
                          iptal=lambda: "yukleniyor" in adimlar, gorunur=False)
    assert hata.value.yarim_silindi and list((tmp_path / "vaka").iterdir()) == []
    assert _kalan_edge(profil) == 0


@pytest.mark.parametrize("argumanlar", [
    [], ["--oz-denetim"], ["gelkansoft-proofshot://etkinlestir?anahtar=--oz-denetim"],
    ["gelkansoft-proofshot://etkinlestir?anahtar=x --oz-denetim C:/x"], ["--oz-denetim", "--baska"],
    ["--oz-denetim", "C:/x", "fazla"], ["C:/x", "--oz-denetim"]])
def test_oz_denetim_yalniz_tam_komut_satiriyla(argumanlar):
    """The activation link arrives as one argument ("%1"): it can never start the self-check."""
    from webproof import oz_denetim

    assert oz_denetim.hedef(argumanlar) is None
    assert oz_denetim.hedef(["--oz-denetim", "C:/cikti"]) is not None


@pytest.mark.ag
def test_canli_oz_denetim(tmp_path, monkeypatch):
    """From source (the build runs the same in the exe): a data: page, no network, the package verifies."""
    from webproof import oz_denetim, yollar

    monkeypatch.setattr(yollar, "tarayici_profili", lambda: tmp_path / "profil")
    assert oz_denetim.calistir(tmp_path / "cikti") == 0
    sonuc = json.loads((tmp_path / "cikti" / "oz_denetim.json").read_text(encoding="utf-8"))
    assert sonuc["tamam"] and sonuc["yukleme_bitisi"] == "sessiz" and "manifest.json" in sonuc["dosyalar"]
    assert _kalan_edge(tmp_path / "profil") == 0


@pytest.mark.ag
def test_acilamayan_adres_yakalanmaz(tmp_path, monkeypatch):
    """No DNS: the browser's error page is never captured as the site; no empty capture folder stays behind."""
    from webproof import yollar
    from webproof.sistem import yakalayici

    monkeypatch.setattr(yollar, "tarayici_profili", lambda: tmp_path / "profil")
    with pytest.raises(yakalayici.SayfaAcilmadi) as hata:
        yakalayici.yakala("https://yok-boyle-bir-alan.invalid/", tmp_path / "vaka", gorunur=False)
    assert hata.value.kod.startswith("net::ERR_")
    assert list((tmp_path / "vaka").iterdir()) == []
    assert _kalan_edge(tmp_path / "profil") == 0


@pytest.mark.ag
def test_ayni_profille_arka_arkaya_acilis(tmp_path, monkeypatch):
    """Back-to-back captures (batch) reuse the profile: every start must open the DevTools port. Before
    IsNesnesi.kapat() waited for the processes to exit, 5 of 10 starts failed after 30 s (2026-09-30)."""
    from webproof import yollar
    from webproof.sistem import tarayici

    monkeypatch.setattr(yollar, "tarayici_profili", lambda: tmp_path / "profil")
    for _ in range(5):
        with tarayici.Tarayici(gorunur=False) as t:
            assert t.surum.get("Browser")


def test_goruntu_dilimleri():
    from webproof.sistem import yakalayici as y

    assert y.dilimler(800) == [(0, 800)] and y.dilimler(y.TEK_GORUNTU) == [(0, y.TEK_GORUNTU)]
    assert y.dilimler(y.TEK_GORUNTU + 1) == [(0, y.DILIM), (y.DILIM, y.TEK_GORUNTU + 1 - y.DILIM)]
    assert y.goruntu_adlari(1) == ["ekran.png"] and y.goruntu_adlari(3)[-1] == "ekran-03.png"
    adlar = y.goruntu_adlari(120)   # screen by screen can pass 99: names must still sort in page order
    assert adlar[0] == "ekran-001.png" and adlar == sorted(adlar)


def test_yarim_klasor_silinir_manifestliye_dokunulmaz(tmp_path, caplog):
    from webproof.sistem import yakalayici as y

    yarim = tmp_path / "yarim"
    yarim.mkdir()
    (yarim / "ekran-01.png").write_bytes(b"x")
    (yarim / "video.mp4").write_bytes(b"y")
    with caplog.at_level("INFO"):
        assert y._yarim_sil(yarim) is True and not yarim.exists()
    assert "2 files" in caplog.text and str(tmp_path) not in caplog.text   # the count, never the path
    tamam = tmp_path / "tamam"
    tamam.mkdir()
    (tamam / "manifest.json").write_text("{}", encoding="utf-8")
    assert y._yarim_sil(tamam) is False and (tamam / "manifest.json").exists()


def test_donan_goruntu_bir_kez_ekran_ekran_yeniden(tmp_path, monkeypatch):
    """A frozen full-page shot restarts the capture once, screen by screen; the first folder is gone. A second
    failure is not retried again."""
    from webproof.sistem import yakalayici as y

    cagrilar = []

    def sahte(adres, klasor, *arg):
        cagrilar.append((klasor, arg[-1]))
        (klasor / "ekran-01.png").write_bytes(b"x")
        if len(cagrilar) == 1:
            raise y._GoruntuDondu()
        return "sonuc"

    monkeypatch.setattr(y, "_yakala", sahte)
    assert y.yakala("https://ornek.test/", tmp_path / "vaka") == "sonuc"
    (ilk, ilk_ekran), (ikinci, ikinci_ekran) = cagrilar
    # both attempts may get the same time-based folder name: what counts is that only the second one's files remain
    assert (ilk_ekran, ikinci_ekran) == (False, True) and list((tmp_path / "vaka").iterdir()) == [ikinci]

    def hep_donar(adres, klasor, *arg):
        cagrilar.append(arg[-1])
        raise y._GoruntuDondu()

    cagrilar.clear()
    monkeypatch.setattr(y, "_yakala", hep_donar)
    with pytest.raises(y._GoruntuDondu) as hata:
        y.yakala("https://ornek.test/", tmp_path / "vaka2")
    assert cagrilar == [False, True] and hata.value.yarim_silindi and list((tmp_path / "vaka2").iterdir()) == []


class _EkranSayfasi:
    """Fake CDP page for screen-by-screen shots: records every script and screenshot request."""
    def __init__(self, yukseklik, gorunen=800):
        self.yukseklik, self.gorunen, self.y = yukseklik, gorunen, 0
        self.betikler, self.cekimler = [], []

    def olay_al(self, zaman_asimi):
        return None

    def komut(self, yontem, sure=60, **p):
        import base64
        import re

        if yontem == "Runtime.evaluate":
            self.betikler.append(p["expression"])
            hedef = re.fullmatch(r"window\.scrollTo\(0, (\d+)\)", p["expression"])
            if hedef:   # the browser clamps the last screen to the bottom
                self.y = min(int(hedef.group(1)), self.yukseklik - self.gorunen)
            return {"result": {"value": self.y}}
        assert yontem == "Page.captureScreenshot"
        self.cekimler.append(p)
        return {"data": base64.b64encode(b"png").decode()}


def test_ekran_ekran_sayfaya_dokunmaz(tmp_path):
    """Screen by screen: only scrolling and reading the position, never a style or DOM change (sticky elements stay
    as the page shows them, manager decision 2026-09-30); every screen is a file, positions are the real ones."""
    from webproof.sistem import yakalayici as y

    sayfa = _EkranSayfasi(2000)
    olcu = {"cssVisualViewport": {"clientWidth": 1300, "clientHeight": 800}, "cssContentSize": {"height": 2000}}
    g = y._ekran_ekran(sayfa, tmp_path, AgKaydi(), lambda: False, olcu)
    assert g == {"yontem": "ekran", "adet": 3, "ekran_px": [1300, 800], "konumlar": [0, 800, 1200]}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ekran-01.png", "ekran-02.png", "ekran-03.png"]
    assert all(b.startswith("window.scrollTo(0, ") or b == "window.scrollY" for b in sayfa.betikler)
    assert all(c["captureBeyondViewport"] is False and c["clip"]["height"] == 800 for c in sayfa.cekimler)
    assert [c["clip"]["y"] for c in sayfa.cekimler] == [0, 800, 1200]


SONSUZ = ("<body style='margin:0'><script>let n=0;function ekle(){for(let i=0;i<10;i++){const d=document.createElement"
          "('div');d.style.height='150px';d.textContent='gönderi '+(n++);document.body.appendChild(d);}}ekle();"
          "addEventListener('scroll',()=>{if(scrollY+innerHeight>=document.body.scrollHeight-50&&n<LIMIT)ekle();});"
          "</script></body>")


@pytest.mark.ag
@pytest.mark.parametrize("limit,beklenen_durma", [(100000, "sinir"), (120, "sonu")])
def test_kaydirarak_yakalama(tmp_path, monkeypatch, limit, beklenen_durma):
    """A feed that keeps growing stops at the chosen depth (note kaydirma_sinir); a finite one stops at its end. A
    page taller than TEK_GORUNTU is saved as slices, every slice in the manifest."""
    import urllib.parse

    from webproof import yollar
    from webproof.cekirdek import manifest as mf
    from webproof.sistem import paket, yakalayici

    monkeypatch.setattr(yollar, "tarayici_profili", lambda: tmp_path / "profil")
    adres = "data:text/html;charset=utf-8," + urllib.parse.quote(SONSUZ.replace("LIMIT", str(limit)))
    s = yakalayici.yakala(adres, tmp_path / "vaka", gorunur=False, arsiv=False, kaydirma=(40, 120))
    assert s.meta["kaydirma"]["durma"] == beklenen_durma
    assert ("kaydirma_sinir" in s.meta["notlar"]) == (beklenen_durma == "sinir")
    dosyalar = sorted(p.name for p in s.klasor.iterdir())
    if s.meta["sayfa_px"][1] > yakalayici.TEK_GORUNTU:
        assert "ekran.png" not in dosyalar and "ekran-01.png" in dosyalar
        assert s.meta["goruntu_dilim"] == len(yakalayici.dilimler(s.meta["sayfa_px"][1]))
    _, farklar, _ = paket.dogrula(s.klasor)
    assert mf.butun_mu(farklar)


def test_tarayici_kapanisi_iptali_hataya_cevirmez(monkeypatch, caplog):
    """Edge refused the closing websocket while a cancel was unwinding (InvalidUpgrade, 2026-09-30): the browser's
    __exit__ must not raise over the capture's own outcome, the Job Object still ends the browser, the log says why."""
    from websockets.exceptions import InvalidUpgrade

    from webproof.sistem import tarayici

    kapatilan = []

    class Is:
        def kapat(self):
            kapatilan.append(1)

    t = object.__new__(tarayici.Tarayici)   # no real browser: only the exit path
    t.surum, t._is = {"webSocketDebuggerUrl": "ws://127.0.0.1:9/devtools/browser/x"}, Is()

    def reddeden(*a, **k):
        raise InvalidUpgrade("Connection", None)

    monkeypatch.setattr(tarayici, "connect", reddeden)
    with caplog.at_level("INFO"):
        t.__exit__(None, None, None)
    assert kapatilan == [1] and "InvalidUpgrade" in caplog.text


def test_devtools_baglantilari_sistem_proxysini_kullanmaz(monkeypatch):
    """A system proxy (127.0.0.1:8866 was set on this machine, 2026-09-30) broke every capture and would have received
    page content and addresses: the local DevTools HTTP and websocket connections never use a proxy."""
    import http.server
    import threading

    from webproof.sistem import cdp, tarayici

    class Surum(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"Browser": "Edg/1"}')

        def log_message(self, *a):
            pass

    sunucu = http.server.HTTPServer(("127.0.0.1", 0), Surum)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    try:
        for ad in ("http_proxy", "HTTP_PROXY"):
            monkeypatch.setenv(ad, "http://127.0.0.1:1")   # a dead proxy: any request through it fails
        monkeypatch.delenv("no_proxy", raising=False)
        monkeypatch.delenv("NO_PROXY", raising=False)
        t = object.__new__(tarayici.Tarayici)
        t.port = sunucu.server_address[1]
        assert t._json("version") == {"Browser": "Edg/1"}
    finally:
        sunucu.shutdown()

    cagrilar = []

    class Baglanti:
        def __enter__(self):
            return self

    monkeypatch.setattr(cdp, "connect", lambda *a, **k: cagrilar.append(k) or Baglanti())
    cdp.Sayfa("ws://127.0.0.1:9/devtools/page/x").__enter__()
    assert cagrilar and all("proxy" in k and k["proxy"] is None for k in cagrilar)


@pytest.mark.parametrize("degerler,ortam,beklenen", [
    ({"ProxyEnable": 1, "ProxyServer": "socks=10.0.0.9:8228"}, {"no_proxy": "*"}, True),   # 2026-10-07: env hid it
    ({"ProxyEnable": 1, "ProxyServer": "127.0.0.1:8866"}, {}, True),        # manual proxy (seen 2026-09-30)
    ({"ProxyEnable": 0, "ProxyServer": "127.0.0.1:8866"}, {}, False),       # switched off in Windows
    ({"AutoConfigURL": "http://wpad.example/proxy.pac"}, {"no_proxy": "*"}, True),   # configuration script only
    ({}, {"https_proxy": "http://127.0.0.1:1"}, False),   # only Python's environment: Edge does not use it
    (None, {}, False),                                     # no Internet Settings key at all
])
def test_sistem_proxysi_algilanir(monkeypatch, degerler, ortam, beklenen):
    """Manager decisions 2026-09-30 / 2026-10-07: an active system proxy is noted (the fact only) because the browser
    loads the page through it. Read from Windows' own setting, which Edge follows, whatever Python's environment says."""
    import winreg

    from webproof.sistem import tarayici

    for ad in ("http_proxy", "https_proxy", "no_proxy", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY"):
        monkeypatch.delenv(ad, raising=False)
    for ad, deger in ortam.items():
        monkeypatch.setenv(ad, deger)

    class Anahtar:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def ac(*a):
        if degerler is None:
            raise FileNotFoundError()
        return Anahtar()

    def sorgula(anahtar, ad):
        if ad not in degerler:
            raise FileNotFoundError()
        return degerler[ad], 1

    monkeypatch.setattr(winreg, "OpenKey", ac)
    monkeypatch.setattr(winreg, "QueryValueEx", sorgula)
    assert tarayici.sistem_proxysi_etkin() is beklenen
