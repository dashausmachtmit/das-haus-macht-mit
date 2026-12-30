"""Tests for encrypted Home Assistant plans."""

import base64
import hashlib

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from custom_components.haus_macht_mit.krypto import (
    PlanUnlesbar,
    ableiten,
    code_normalisieren,
    entschluesseln,
    verschluesseln,
)

_CODE = "ABCDEFGHJKMN"
_ANDERER_CODE = "ABCDEFGHJKMP"


@pytest.fixture(scope="module")
def material() -> tuple[str, bytes]:
    return ableiten(_CODE)


@pytest.fixture
def plan() -> dict:
    return {
        "name": "Küche – Licht 🏠",
        "aktiv": True,
        "temperatur": 20.5,
        "geraete": ["light.kueche", "switch.steckdose"],
        "optionen": {"zeit": "07:30", "zusatz": None},
    }


@pytest.mark.parametrize(
    ("eingabe", "erwartet"),
    [
        ("ABCDEFGHJKMN", "ABCDEFGHJKMN"),
        ("abcdefghjkmn", "ABCDEFGHJKMN"),
        ("HAUS-ABCD-EFGH-JKMN", "ABCDEFGHJKMN"),
        (" haus abcd efgh jkmn ", "ABCDEFGHJKMN"),
        ("HAUS-HAUS-ABCD-EFGH", "HAUSABCDEFGH"),
        ("HAUSABCDEFGH", "HAUSABCDEFGH"),
        ("haus-haus-abcd-efgh", "HAUSABCDEFGH"),
        ("2345-6789-ABCD", "23456789ABCD"),
    ],
)
def test_normalisieren(eingabe, erwartet):
    assert code_normalisieren(eingabe) == erwartet


@pytest.mark.parametrize(
    "eingabe",
    [
        "",
        "HAUS",
        "ABCDEFGHJKM",
        "ABCDEFGHJKMNP",
        "ABCDEFGHJKM0",
        "ABCDEFGHJKM1",
        "ABCDEFGHJKMI",
        "ABCDEFGHJKML",
        "ABCDEFGHJKMO",
        "XXXX-ABCD-EFGH-JKMN",
        None,
    ],
)
def test_ungueltiger_code(eingabe):
    with pytest.raises(ValueError):
        code_normalisieren(eingabe)


def test_ableitung(material):
    kennung, lokal = material

    erwartet = hashlib.pbkdf2_hmac(
        "sha256",
        b"HAUSABCDEFGHJKMN",
        b"dashausmachtmit/v1",
        600_000,
        dklen=64,
    )

    assert kennung == erwartet[:32].hex()
    assert lokal == erwartet[32:]
    assert len(kennung) == 64
    assert len(lokal) == 32


def test_rundlauf(material, plan):
    _, lokal = material
    daten = verschluesseln(plan, lokal)

    assert set(daten) == {"v", "iv", "ct"}
    assert daten["v"] == 1
    assert len(base64.b64decode(daten["iv"], validate=True)) == 12
    assert len(base64.b64decode(daten["ct"], validate=True)) >= 16
    assert entschluesseln(daten, lokal) == plan


def test_zufaelliger_iv(material, plan):
    _, lokal = material

    erstes = verschluesseln(plan, lokal)
    zweites = verschluesseln(plan, lokal)

    assert erstes["iv"] != zweites["iv"]
    assert erstes["ct"] != zweites["ct"]


def test_falscher_code(material, plan):
    _, lokal = material
    _, fremd = ableiten(_ANDERER_CODE)

    daten = verschluesseln(plan, lokal)

    with pytest.raises(PlanUnlesbar):
        entschluesseln(daten, fremd)


@pytest.mark.parametrize("feld", ["iv", "ct"])
def test_veraenderte_daten(material, plan, feld):
    _, lokal = material
    daten = verschluesseln(plan, lokal)

    roh = bytearray(base64.b64decode(daten[feld]))
    roh[0] ^= 1
    daten[feld] = base64.b64encode(roh).decode("ascii")

    with pytest.raises(PlanUnlesbar):
        entschluesseln(daten, lokal)


@pytest.mark.parametrize(
    "daten",
    [
        None,
        [],
        {},
        {"v": 2, "iv": "", "ct": ""},
        {"v": True, "iv": "", "ct": ""},
        {"v": 1, "iv": "!!!", "ct": "???"},
        {"v": 1, "iv": None, "ct": None},
        {"v": 1, "iv": "AAAAAAAAAAAAAAAA", "ct": "AA=="},
    ],
)
def test_defekte_daten(material, daten):
    _, lokal = material

    with pytest.raises(PlanUnlesbar):
        entschluesseln(daten, lokal)


@pytest.mark.parametrize("lokal", [b"", b"x" * 16, b"x" * 24, b"x" * 33])
def test_falsche_laenge(lokal, plan):
    with pytest.raises(PlanUnlesbar):
        verschluesseln(plan, lokal)

    with pytest.raises(PlanUnlesbar):
        entschluesseln({}, lokal)


def test_fremdes_aad(material):
    _, lokal = material
    iv = bytes(range(12))
    chiffriert = AESGCM(lokal).encrypt(iv, b"{}", b"plan/v2")

    daten = {
        "v": 1,
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": base64.b64encode(chiffriert).decode("ascii"),
    }

    with pytest.raises(PlanUnlesbar):
        entschluesseln(daten, lokal)


def test_zu_gross(material):
    _, lokal = material

    with pytest.raises(PlanUnlesbar):
        verschluesseln({"text": "a" * (5 * 1024 * 1024)}, lokal)
