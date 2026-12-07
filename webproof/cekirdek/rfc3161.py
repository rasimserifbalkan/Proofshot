"""RFC 3161 timestamps: request encoding, reply parsing and the timestamp signature check.

Parsing is a small strict DER reader (only definite, minimal lengths, bounds-checked, single-byte tags):
a TSA reply is untrusted input, so anything unexpected raises DamgaHatasi instead of guessing.
The reader is not recursive: callers open one known level at a time, so deep nesting in a hostile file
cannot exhaust the stack (tested with 100 000 nested SEQUENCEs). It only parses, never does crypto.
Every cryptographic step (digests, RSA / ECDSA signature verification, certificate parsing) is done by
`cryptography`; nothing here implements a cryptographic primitive (decision 2026-09-29).

What imza_dogrula proves: the TSTInfo was signed by the certificate carried in the token, that
certificate is marked for time stamping (critical EKU) and was valid at genTime, and the signed
message digest matches the TSTInfo. It does NOT check the certificate chain up to a trusted root;
the report says so until that step exists.
"""

import datetime
import hashlib
from dataclasses import dataclass

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa


class DamgaHatasi(ValueError):
    """Reply is not a timestamp we can trust (malformed, refused, mismatched or badly signed)."""


# ---------------------------------------------------------------- strict DER

@dataclass(frozen=True)
class Oge:
    etiket: int
    icerik: bytes
    ham: bytes  # the whole element (tag + length + content), for re-hashing signed parts


def _oku(veri, i=0):
    if i + 2 > len(veri):
        raise DamgaHatasi("truncated")
    etiket = veri[i]
    if etiket & 0x1F == 0x1F:
        raise DamgaHatasi("multi-byte tag")
    n = veri[i + 1]
    j = i + 2
    if n & 0x80:
        k = n & 0x7F
        if k == 0 or k > 4 or j + k > len(veri):
            raise DamgaHatasi("bad length")
        n = int.from_bytes(veri[j:j + k], "big")
        if n < 0x80 or veri[j] == 0:
            raise DamgaHatasi("non-minimal length")
        j += k
    if j + n > len(veri):
        raise DamgaHatasi("length past end")
    return Oge(etiket, veri[j:j + n], veri[i:j + n]), j + n


def tek(veri, etiket=None):
    """The one element that makes up `veri` exactly."""
    oge, son = _oku(veri)
    if son != len(veri):
        raise DamgaHatasi("trailing data")
    if etiket is not None and oge.etiket != etiket:
        raise DamgaHatasi(f"expected tag {etiket:#x}, got {oge.etiket:#x}")
    return oge


def cocuklar(icerik):
    i, sonuc = 0, []
    while i < len(icerik):
        oge, i = _oku(icerik, i)
        sonuc.append(oge)
    return sonuc


def _uzunluk(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _tlv(etiket, icerik):
    return bytes([etiket]) + _uzunluk(len(icerik)) + icerik


def _tamsayi(n):
    return _tlv(0x02, n.to_bytes((n.bit_length() + 8) // 8, "big"))


def _tamsayi_oku(oge):
    if oge.etiket != 0x02 or not oge.icerik:
        raise DamgaHatasi("bad integer")
    return int.from_bytes(oge.icerik, "big", signed=True)


def _oid(oge):
    if oge.etiket != 0x06 or not oge.icerik:
        raise DamgaHatasi("bad OID")
    b = oge.icerik
    ilk = b[0]
    parcalar = [min(ilk // 40, 2), ilk - 40 * min(ilk // 40, 2)]
    deger = 0
    for bayt in b[1:]:
        deger = (deger << 7) | (bayt & 0x7F)
        if not bayt & 0x80:
            parcalar.append(deger)
            deger = 0
    if b[-1] & 0x80:
        raise DamgaHatasi("bad OID")
    return ".".join(map(str, parcalar))


# ---------------------------------------------------------------- identifiers

SHA256_OID = "2.16.840.1.101.3.4.2.1"
OZETLER = {SHA256_OID: hashes.SHA256, "2.16.840.1.101.3.4.2.2": hashes.SHA384,
           "2.16.840.1.101.3.4.2.3": hashes.SHA512}  # SHA-1 is refused as too weak for evidence
SIGNED_DATA = "1.2.840.113549.1.7.2"
TSTINFO = "1.2.840.113549.1.9.16.1.4"
ICERIK_TURU = "1.2.840.113549.1.9.3"
MESAJ_OZETI = "1.2.840.113549.1.9.4"
RSA_ANAHTARI = "1.2.840.113549.1.1.1"
RSA_IMZALARI = {"1.2.840.113549.1.1.11", "1.2.840.113549.1.1.12", "1.2.840.113549.1.1.13", RSA_ANAHTARI}
EC_IMZALARI = {"1.2.840.10045.4.3.2", "1.2.840.10045.4.3.3", "1.2.840.10045.4.3.4", "1.2.840.10045.2.1"}
ZAMAN_DAMGASI_KULLANIMI = x509.ObjectIdentifier("1.3.6.1.5.5.7.3.8")
BILINEN_KRITIK = frozenset({x509.ExtensionOID.BASIC_CONSTRAINTS, x509.ExtensionOID.KEY_USAGE,
                            x509.ExtensionOID.EXTENDED_KEY_USAGE})
_SHA256_ALGORITMA = _tlv(0x30, bytes.fromhex("0609608648016503040201") + b"\x05\x00")


# ---------------------------------------------------------------- request / reply

def istek(ozet, nonce):
    """DER TimeStampReq for a SHA-256 digest; certReq TRUE so the reply carries the signer certificate."""
    if len(ozet) != 32:
        raise ValueError("SHA-256 digest expected")
    iz = _tlv(0x30, _SHA256_ALGORITMA + _tlv(0x04, ozet))
    return _tlv(0x30, _tamsayi(1) + iz + _tamsayi(nonce) + b"\x01\x01\xff")


@dataclass(frozen=True)
class Damga:
    token: bytes           # ContentInfo (SignedData) DER: what gets stored and verified
    tstinfo: bytes         # the signed TSTInfo DER
    politika: str
    ozet_algoritmasi: str
    ozet: bytes
    seri: int
    zaman: datetime.datetime  # genTime, UTC
    nonce: int | None


def _zaman(oge):
    if oge.etiket != 0x18:
        raise DamgaHatasi("genTime missing")
    metin = oge.icerik.decode("ascii")
    if not metin.endswith("Z"):
        raise DamgaHatasi("genTime not UTC")
    ana, _, kesir = metin[:-1].partition(".")
    try:
        zaman = datetime.datetime.strptime(ana, "%Y%m%d%H%M%S").replace(tzinfo=datetime.timezone.utc)
    except ValueError as hata:
        raise DamgaHatasi("bad genTime") from hata
    if kesir:
        zaman += datetime.timedelta(microseconds=int((kesir + "000000")[:6]))
    return zaman


def _signed_data(token):
    ci = cocuklar(tek(token, 0x30).icerik)
    if len(ci) != 2 or _oid(ci[0]) != SIGNED_DATA or ci[1].etiket != 0xA0:
        raise DamgaHatasi("not SignedData")
    return cocuklar(tek(ci[1].icerik, 0x30).icerik)


def _tstinfo(sd):
    encap = cocuklar(sd[2].icerik) if len(sd) > 2 and sd[2].etiket == 0x30 else []
    if len(encap) != 2 or _oid(encap[0]) != TSTINFO or encap[1].etiket != 0xA0:
        raise DamgaHatasi("not a TSTInfo")
    return tek(encap[1].icerik, 0x04).icerik


def _yanit_coz(ham, ozet, nonce):
    """Parse a TimeStampResp and check it answers *this* request (status granted, same digest, same
    nonce). Raises DamgaHatasi otherwise. Does not check the signature: see imza_dogrula."""
    parca = cocuklar(tek(ham, 0x30).icerik)
    if not parca:
        raise DamgaHatasi("empty reply")
    durum = _tamsayi_oku(cocuklar(tek(parca[0].ham, 0x30).icerik)[0])
    if durum not in (0, 1):  # granted, grantedWithMods
        raise DamgaHatasi(f"refused, status {durum}")
    if len(parca) != 2:
        raise DamgaHatasi("no token")
    token = parca[1].ham
    tst = _tstinfo(_signed_data(token))
    alan = cocuklar(tek(tst, 0x30).icerik)
    if len(alan) < 5 or _tamsayi_oku(alan[0]) != 1:
        raise DamgaHatasi("bad TSTInfo")
    iz = cocuklar(alan[2].icerik)
    algoritma = _oid(cocuklar(iz[0].icerik)[0])
    if algoritma != SHA256_OID or tek(iz[1].ham, 0x04).icerik != ozet:
        raise DamgaHatasi("digest does not match the request")
    geri_nonce = next((_tamsayi_oku(o) for o in alan[5:] if o.etiket == 0x02), None)
    if nonce is not None and geri_nonce != nonce:
        raise DamgaHatasi("nonce does not match the request")
    return Damga(token, tst, _oid(alan[1]), algoritma, ozet, _tamsayi_oku(alan[3]), _zaman(alan[4]), geri_nonce)


def yanit_coz(ham, ozet, nonce):
    """Parse a TimeStampResp and check it answers *this* request (status granted, same digest, same
    nonce). nonce=None skips the nonce check: only for a stored reply being verified later (the nonce
    guards against replay at request time only). Raises DamgaHatasi otherwise. Does not check the
    signature: see imza_dogrula."""
    return _guvenli(_yanit_coz, ham, ozet, nonce)


def imza_dogrula(damga):
    """Check the CMS signature over the TSTInfo. Returns the signer, raises DamgaHatasi."""
    return _guvenli(_imza_dogrula, damga)


def _guvenli(islev, *argumanlar):
    """Untrusted input: any parse failure below (a short element list, bad text, a certificate that
    `cryptography` refuses lazily) becomes DamgaHatasi. Found by the fuzz test, 2026-09-29."""
    try:
        return islev(*argumanlar)
    except DamgaHatasi:
        raise
    except (ValueError, IndexError, UnicodeDecodeError, TypeError) as hata:
        raise DamgaHatasi(f"malformed timestamp: {type(hata).__name__}") from hata


# ---------------------------------------------------------------- signature

@dataclass(frozen=True)
class Imzaci:
    konu: str
    yayinci: str
    parmak_izi_sha256: str
    gecerlilik: tuple  # (not_before, not_after) UTC
    sertifika: bytes   # signer certificate DER, for the chain check (sistem/zincir.py)
    digerleri: tuple   # the other certificates carried in the token (intermediates), DER


def _sertifikalar(sd):
    """Certificates from SignedData [0] one by one. Some TSAs (FreeTSA, GlobalSign, measured 2026-09-29)
    do not sort that SET in DER order, which pkcs7 loading only tolerates with a deprecation warning;
    each certificate itself is still parsed by `cryptography`."""
    kume = next((o for o in sd[3:] if o.etiket == 0xA0), None)
    if kume is None:
        raise DamgaHatasi("no certificates in the token")
    try:
        return [x509.load_der_x509_certificate(o.ham) for o in cocuklar(kume.icerik) if o.etiket == 0x30]
    except ValueError as hata:
        raise DamgaHatasi("certificate unreadable") from hata


def _imzaci_sertifikasi(sd, sid):
    sertifikalar = _sertifikalar(sd)
    if sid.etiket == 0x30:  # IssuerAndSerialNumber
        yayinci, seri = cocuklar(sid.icerik)
        seri = _tamsayi_oku(seri)
        uyan = [s for s in sertifikalar if s.serial_number == seri and s.issuer.public_bytes() == yayinci.ham]
    elif sid.etiket == 0x80:  # [0] SubjectKeyIdentifier
        uyan = []
        for s in sertifikalar:
            try:
                if s.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value.digest == sid.icerik:
                    uyan.append(s)
            except x509.ExtensionNotFound:
                continue
    else:
        raise DamgaHatasi("unknown signer id")
    if len(uyan) != 1:
        raise DamgaHatasi("signer certificate not in the token")
    return uyan[0]


def _imza_dogrula(damga):
    sd = _signed_data(damga.token)
    imzacilar = cocuklar(sd[-1].icerik) if sd[-1].etiket == 0x31 else []
    if len(imzacilar) != 1:
        raise DamgaHatasi("exactly one signer expected")
    si = cocuklar(imzacilar[0].icerik)
    if len(si) < 6 or si[3].etiket != 0xA0:
        raise DamgaHatasi("signed attributes missing")
    sid, ozet_alg, imzali, imza_alg, imza = si[1], si[2], si[3], si[4], si[5]
    ozet_oid = _oid(cocuklar(ozet_alg.icerik)[0])
    if ozet_oid not in OZETLER:
        raise DamgaHatasi("digest algorithm not accepted")
    algoritma = OZETLER[ozet_oid]()

    icerik_turu = mesaj_ozeti = None
    for nitelik in cocuklar(imzali.icerik):
        parca = cocuklar(nitelik.icerik)
        oid, degerler = _oid(parca[0]), cocuklar(tek(parca[1].ham, 0x31).icerik)
        if len(degerler) != 1:
            raise DamgaHatasi("attribute must have one value")
        if oid == ICERIK_TURU:
            icerik_turu = _oid(degerler[0])
        elif oid == MESAJ_OZETI:
            mesaj_ozeti = tek(degerler[0].ham, 0x04).icerik
    if icerik_turu != TSTINFO:
        raise DamgaHatasi("content type attribute is not TSTInfo")
    if mesaj_ozeti != hashlib.new(algoritma.name, damga.tstinfo).digest():
        raise DamgaHatasi("TSTInfo does not match the signed digest")

    sertifika = _imzaci_sertifikasi(sd, sid)
    imzalanan = b"\x31" + imzali.ham[1:]  # signed attributes are signed as a DER SET (RFC 5652 5.4)
    anahtar = sertifika.public_key()
    imza_oid = _oid(cocuklar(imza_alg.icerik)[0])
    imza_baytlari = tek(imza.ham, 0x04).icerik
    try:
        if isinstance(anahtar, rsa.RSAPublicKey) and imza_oid in RSA_IMZALARI:
            anahtar.verify(imza_baytlari, imzalanan, padding.PKCS1v15(), algoritma)
        elif isinstance(anahtar, ec.EllipticCurvePublicKey) and imza_oid in EC_IMZALARI:
            anahtar.verify(imza_baytlari, imzalanan, ec.ECDSA(algoritma))
        else:
            raise DamgaHatasi(f"signature algorithm not supported: {imza_oid}")
    except InvalidSignature as hata:
        raise DamgaHatasi("signature does not verify") from hata

    # RFC 5280 4.2: a certificate with a critical extension we do not understand must be rejected.
    for uzanti in sertifika.extensions:
        if uzanti.critical and uzanti.oid not in BILINEN_KRITIK:
            raise DamgaHatasi(f"unknown critical extension {uzanti.oid.dotted_string}")
    try:
        kullanim = sertifika.extensions.get_extension_for_class(x509.ExtendedKeyUsage)
    except x509.ExtensionNotFound as hata:
        raise DamgaHatasi("signer is not a timestamping certificate") from hata
    if not kullanim.critical or list(kullanim.value) != [ZAMAN_DAMGASI_KULLANIMI]:
        raise DamgaHatasi("signer is not a timestamping certificate")  # RFC 3161 2.3: sole, critical EKU
    basla, bitis = sertifika.not_valid_before_utc, sertifika.not_valid_after_utc
    if not basla <= damga.zaman <= bitis:
        raise DamgaHatasi("certificate not valid at the timestamp time")
    der = sertifika.public_bytes(serialization.Encoding.DER)
    digerleri = tuple(s.public_bytes(serialization.Encoding.DER) for s in _sertifikalar(sd) if s != sertifika)
    return Imzaci(sertifika.subject.rfc4514_string(), sertifika.issuer.rfc4514_string(),
                  sertifika.fingerprint(hashes.SHA256()).hex(), (basla, bitis), der, digerleri)
