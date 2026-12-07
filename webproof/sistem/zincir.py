"""Timestamp certificate chain check with the Windows certificate engine (CryptoAPI).

Why Windows and not cryptography.x509.verification: that verifier (cryptography 50) builds only client
and server chains and insists on the clientAuth / serverAuth EKU, so it rejects every TSA certificate
(measured 2026-09-29 on the four vectors). CertGetCertificateChain takes the timeStamping usage and a
validation time directly and uses the roots Windows trusts. No crypto or path logic is written here.

- Validation time is the timestamp's genTime, not now: a TSA certificate that expired after the stamp
  still validates (RFC 3161 evidence outlives the signing certificate).
- CERT_CHAIN_CACHE_ONLY_URL_RETRIEVAL: Windows must not fetch missing roots or intermediates from the
  network, so checking a stamp creates no traffic (only site, TSA and licence may, .claude/rules/mimari.md).
  A root Windows has not cached yet therefore shows as "not trusted here", which the report says plainly.
- Revocation is not checked (no network); the report says so.
"""

import ctypes
import datetime
from ctypes import wintypes
from dataclasses import dataclass

from cryptography import x509

_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)

KODLAMA = 0x00000001 | 0x00010000  # X509_ASN_ENCODING | PKCS_7_ASN_ENCODING
CERT_STORE_PROV_MEMORY = 2
CERT_STORE_ADD_ALWAYS = 4
CERT_CHAIN_CACHE_ONLY_URL_RETRIEVAL = 0x04000000
ZAMAN_DAMGASI_KULLANIMI = b"1.3.6.1.5.5.7.3.8"

# CERT_TRUST_STATUS.dwErrorStatus bits that matter here
ZAMAN_GECERSIZ = 0x00000001
IMZA_GECERSIZ = 0x00000008
KULLANIM_UYMAZ = 0x00000010
KOK_GUVENILMEZ = 0x00000020
IPTAL_DURUMU_BILINMIYOR = 0x00000040  # expected: revocation is not requested
DONGUSEL = 0x00000080
KISMI_ZINCIR = 0x00010000


class _CERT_CONTEXT(ctypes.Structure):
    _fields_ = [("dwCertEncodingType", wintypes.DWORD), ("pbCertEncoded", ctypes.POINTER(ctypes.c_ubyte)),
                ("cbCertEncoded", wintypes.DWORD), ("pCertInfo", ctypes.c_void_p), ("hCertStore", ctypes.c_void_p)]


class _CERT_TRUST_STATUS(ctypes.Structure):
    _fields_ = [("dwErrorStatus", wintypes.DWORD), ("dwInfoStatus", wintypes.DWORD)]


class _CERT_CHAIN_ELEMENT(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("pCertContext", ctypes.POINTER(_CERT_CONTEXT)),
                ("TrustStatus", _CERT_TRUST_STATUS), ("pRevocationInfo", ctypes.c_void_p),
                ("pIssuanceUsage", ctypes.c_void_p), ("pApplicationUsage", ctypes.c_void_p),
                ("pwszExtendedErrorInfo", wintypes.LPCWSTR)]


class _CERT_SIMPLE_CHAIN(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("TrustStatus", _CERT_TRUST_STATUS), ("cElement", wintypes.DWORD),
                ("rgpElement", ctypes.POINTER(ctypes.POINTER(_CERT_CHAIN_ELEMENT))),
                ("pTrustListInfo", ctypes.c_void_p), ("fHasRevocationFreshnessTime", wintypes.BOOL),
                ("dwRevocationFreshnessTime", wintypes.DWORD)]


class _CERT_CHAIN_CONTEXT(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("TrustStatus", _CERT_TRUST_STATUS), ("cChain", wintypes.DWORD),
                ("rgpChain", ctypes.POINTER(ctypes.POINTER(_CERT_SIMPLE_CHAIN)))]


class _CERT_ENHKEY_USAGE(ctypes.Structure):
    _fields_ = [("cUsageIdentifier", wintypes.DWORD), ("rgpszUsageIdentifier", ctypes.POINTER(ctypes.c_char_p))]


class _CERT_USAGE_MATCH(ctypes.Structure):
    _fields_ = [("dwType", wintypes.DWORD), ("Usage", _CERT_ENHKEY_USAGE)]


class _CERT_CHAIN_PARA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("RequestedUsage", _CERT_USAGE_MATCH)]


_crypt32.CertCreateCertificateContext.restype = ctypes.POINTER(_CERT_CONTEXT)
_crypt32.CertCreateCertificateContext.argtypes = [wintypes.DWORD, ctypes.c_char_p, wintypes.DWORD]
_crypt32.CertOpenStore.restype = ctypes.c_void_p
_crypt32.CertOpenStore.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
_crypt32.CertAddEncodedCertificateToStore.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_char_p,
                                                      wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
_crypt32.CertGetCertificateChain.argtypes = [ctypes.c_void_p, ctypes.POINTER(_CERT_CONTEXT),
                                             ctypes.POINTER(wintypes.FILETIME), ctypes.c_void_p,
                                             ctypes.POINTER(_CERT_CHAIN_PARA), wintypes.DWORD, ctypes.c_void_p,
                                             ctypes.POINTER(ctypes.POINTER(_CERT_CHAIN_CONTEXT))]
_crypt32.CertFreeCertificateChain.argtypes = [ctypes.POINTER(_CERT_CHAIN_CONTEXT)]
_crypt32.CertFreeCertificateContext.argtypes = [ctypes.POINTER(_CERT_CONTEXT)]
_crypt32.CertCloseStore.argtypes = [ctypes.c_void_p, wintypes.DWORD]


@dataclass(frozen=True)
class ZincirSonucu:
    durum: str        # "guvenilir" | "kok_guvenilmez" | "eksik_zincir" | "gecersiz"
    kok: str          # subject of the last certificate Windows reached (RFC 4514), "" if none
    hata_bitleri: int  # CERT_TRUST_STATUS.dwErrorStatus, for the log and the report appendix


def _filetime(zaman):
    adim = int((zaman - datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)).total_seconds() * 10_000_000)
    return wintypes.FILETIME(adim & 0xFFFFFFFF, adim >> 32)


def durum_adi(bitler):
    """The one status the report shows for the error bits of the whole chain."""
    bitler &= ~IPTAL_DURUMU_BILINMIYOR
    if bitler & (ZAMAN_GECERSIZ | IMZA_GECERSIZ | KULLANIM_UYMAZ | DONGUSEL):
        return "gecersiz"
    if bitler & KISMI_ZINCIR:
        return "eksik_zincir"
    if bitler & KOK_GUVENILMEZ:
        return "kok_guvenilmez"
    return "guvenilir" if bitler == 0 else "gecersiz"


def dogrula(sertifika_der, digerleri_der, zaman):
    """Build and check the chain of the TSA signer certificate at `zaman` (genTime, UTC) for the
    timeStamping usage, using only certificates in the token and what Windows already has."""
    yaprak = _crypt32.CertCreateCertificateContext(KODLAMA, sertifika_der, len(sertifika_der))
    if not yaprak:
        raise OSError(ctypes.get_last_error(), "certificate not accepted by Windows")
    depo = _crypt32.CertOpenStore(CERT_STORE_PROV_MEMORY, 0, None, 0, None)
    zincir = ctypes.POINTER(_CERT_CHAIN_CONTEXT)()
    try:
        for der in digerleri_der:
            _crypt32.CertAddEncodedCertificateToStore(depo, KODLAMA, der, len(der), CERT_STORE_ADD_ALWAYS, None)
        kullanim = (ctypes.c_char_p * 1)(ZAMAN_DAMGASI_KULLANIMI)
        para = _CERT_CHAIN_PARA(ctypes.sizeof(_CERT_CHAIN_PARA),
                                _CERT_USAGE_MATCH(0, _CERT_ENHKEY_USAGE(1, kullanim)))  # USAGE_MATCH_TYPE_AND
        zaman_ft = _filetime(zaman)
        if not _crypt32.CertGetCertificateChain(None, yaprak, ctypes.byref(zaman_ft), depo, ctypes.byref(para),
                                                CERT_CHAIN_CACHE_ONLY_URL_RETRIEVAL, None, ctypes.byref(zincir)):
            raise OSError(ctypes.get_last_error(), "chain could not be built")
        baglam = zincir.contents
        bitler = baglam.TrustStatus.dwErrorStatus
        kok = ""
        if baglam.cChain:
            basit = baglam.rgpChain[0].contents
            if basit.cElement:
                sert = basit.rgpElement[basit.cElement - 1].contents.pCertContext.contents
                kok = x509.load_der_x509_certificate(
                    ctypes.string_at(sert.pbCertEncoded, sert.cbCertEncoded)).subject.rfc4514_string()
        return ZincirSonucu(durum_adi(bitler), kok, bitler)
    finally:
        if zincir:
            _crypt32.CertFreeCertificateChain(zincir)
        _crypt32.CertCloseStore(depo, 0)
        _crypt32.CertFreeCertificateContext(yaprak)
