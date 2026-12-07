from webproof.sistem import ayarlar


def test_dosya_yoksa_varsayilan(tmp_path):
    assert ayarlar.oku(tmp_path / "yok.json") == ayarlar.VARSAYILAN


def test_bozuk_dosya_cokertmez(tmp_path):
    yol = tmp_path / "ayarlar.json"
    yol.write_bytes(b"\xff\xfe{bozuk")
    assert ayarlar.oku(yol) == ayarlar.VARSAYILAN
    yol.write_text("[1, 2]", encoding="utf-8")
    assert ayarlar.oku(yol) == ayarlar.VARSAYILAN


def test_yanlis_tipli_alan_varsayilana_doner(tmp_path):
    yol = tmp_path / "ayarlar.json"
    yol.write_text('{"dil": 5, "tema": "koyu"}', encoding="utf-8")
    ayar = ayarlar.oku(yol)
    assert ayar["dil"] == "sistem" and ayar["tema"] == "koyu"


def test_yaz_oku_gidis_donus(tmp_path):
    yol = tmp_path / "alt" / "ayarlar.json"
    ayar = {**ayarlar.VARSAYILAN, "dil": "tr", "vaka_koku": r"D:\Davalar"}
    ayarlar.yaz(yol, ayar)
    assert ayarlar.oku(yol) == ayar
    assert not yol.with_suffix(".tmp").exists()
