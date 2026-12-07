import re
from pathlib import Path

import webproof


def test_surum_bicimi():
    assert re.fullmatch(r"\d+\.\d+\.\d+", webproof.SURUM)


def test_pyproject_surumu_paketten_okur():
    metin = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert 'attr = "webproof.SURUM"' in metin
    proje = metin.split("[project]", 1)[1].split("\n[", 1)[0]
    assert 'dynamic = ["version"]' in proje
    assert not re.search(r'^version\s*=', proje, re.M)
