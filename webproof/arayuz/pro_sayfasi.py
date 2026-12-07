"""The "Pro" page in the navigation (start-up instructions 5.16.4a, decision 2026-09-28), and the "Lisans" page it
turns into once Pro is on.

The user finds the answer to "what is in Pro?" always in the same place, and nothing follows them: the page opens only
when they pick it in the navigation; it is never selected on its own. The table is built from ozellikler.py, never
written by hand, so a Pro feature that does not work in the code can never be listed ([M]). No banner, animation,
countdown or urgency (5.16.6). No payment is taken: "Get Pro" opens the product page in the browser, with no tracking
parameter (A.1); visiting this page leaves no trace in the log or on any server.
Same shape as Interlimiter's arayuz/pro_sayfasi.py.
"""

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton

from .. import URUN_ADI, ceviri, ozellikler
from ..ceviri import D
from .bilesenler import ARA, KENAR, altbaslik, baglanti_dugmesi, baslik, birincil_dugme, kart, soluk

VAR = "✓"   # check mark
YOK = "—"   # em dash


def fiyat_metni():
    """"14,44 $" / "$14.44": the one price from ozellikler.py in the program language's number format."""
    tutar = QLocale(ceviri.etkin_dil()).toString(float(ozellikler.FIYAT_USD), "f", 2)
    return D("pro.sayfa.fiyat", fiyat=tutar, cihaz=ozellikler.CIHAZ_SAYISI)


def pro_satirlari():
    """(feature, free?, benefit) rows: every free feature, then only the ready Pro ones."""
    ozellik_listesi = list(ozellikler.HEPSI.values())
    ucretsiz = [o for o in ozellik_listesi if not o.pro]
    pro = [o for o in ozellik_listesi if o.pro and o.hazir]   # [M]: an unready feature is never offered
    return [(o, not o.pro, D(f"ozellik.{o.kod}.fayda") if o.pro else "") for o in ucretsiz + pro]


def pro_doldur(duzen, pro_al, anahtarim_var):
    """Free edition: comparison table, price line, [Get Pro] and "I already have a key"."""
    kutu, ic = kart()
    ic.addWidget(baslik(D("pro.genel_baslik", urun=URUN_ADI)))
    ic.addWidget(soluk(D("pro.sayfa.giris")))

    izgara = QGridLayout()
    izgara.setHorizontalSpacing(KENAR)
    izgara.setVerticalSpacing(ARA)
    izgara.setColumnStretch(0, 1)
    for sutun, anahtar in ((1, "durum.ucretsiz"), (2, "durum.pro")):
        basi = altbaslik(D(anahtar))
        basi.setAlignment(Qt.AlignCenter)
        izgara.addWidget(basi, 0, sutun)
    satir = 1
    for o, ucretsiz, fayda in pro_satirlari():
        ad = QLabel(D(f"ozellik.{o.kod}.ad"))
        ad.setWordWrap(True)
        izgara.addWidget(ad, satir, 0)
        for sutun, isaret in ((1, VAR if ucretsiz else YOK), (2, VAR)):
            hucre = QLabel(isaret) if isaret == VAR else soluk(isaret)
            hucre.setAlignment(Qt.AlignCenter)
            hucre.setAccessibleName(D("pro.sayfa.var" if isaret == VAR else "pro.sayfa.yok"))
            izgara.addWidget(hucre, satir, sutun)
        satir += 1
        if fayda:
            izgara.addWidget(soluk(fayda), satir, 0, 1, 3)
            satir += 1
    ic.addLayout(izgara)

    ic.addWidget(altbaslik(fiyat_metni()))
    dugmeler = QHBoxLayout()
    al = birincil_dugme(D("pro.al"))
    al.clicked.connect(pro_al)
    dugmeler.addWidget(al)
    dugmeler.addWidget(baglanti_dugmesi(D("pro.anahtarim_var"), anahtarim_var))
    dugmeler.addStretch(1)
    ic.addLayout(dugmeler)
    ic.addWidget(soluk(D("pro.sayfa.iade", gun=ozellikler.IADE_GUN)))
    duzen.addWidget(kutu)
    duzen.addStretch(1)
    return al


def lisans_doldur(duzen, lisansi_yonet, kaldir):
    """Pro on: state, computers, "Remove from this computer" (the licence window's own flow) and "Manage licence";
    no offer is left."""
    kutu, ic = kart()
    sonuc = ozellikler.lisans_durumu()
    ic.addWidget(baslik(D("pro.sayfa.lisans_baslik")))
    ic.addWidget(altbaslik(D(f"durum.{sonuc.durum.value}") if sonuc else D("durum.pro")))
    if sonuc and sonuc.koltuk:
        ic.addWidget(soluk(D("lisans.cihaz", toplam=sonuc.koltuk)))
    ic.addWidget(soluk(D("pro.sayfa.acilanlar", ozellikler=", ".join(
        D(f"ozellik.{o.kod}.ad") for o, ucretsiz, _ in pro_satirlari() if not ucretsiz))))
    dugmeler = QHBoxLayout()
    kaldir_dugmesi = QPushButton(D("lisans.kaldir"))
    kaldir_dugmesi.clicked.connect(kaldir)
    dugmeler.addWidget(kaldir_dugmesi)
    yonet = QPushButton(D("pro.sayfa.yonet"))
    yonet.clicked.connect(lisansi_yonet)
    dugmeler.addWidget(yonet)
    dugmeler.addStretch(1)
    ic.addLayout(dugmeler)
    duzen.addWidget(kutu)
    duzen.addStretch(1)
    return kaldir_dugmesi
