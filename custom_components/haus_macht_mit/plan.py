"""Validate untrusted plans before use."""

import base64
import binascii
import json
import math
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .const import HELFER, MAX_BYTES, VORLAGEN_SCHLUESSEL
from .fuellen import ID, sauber

SCHLUESSEL = Ed25519PublicKey.from_public_bytes(bytes.fromhex(VORLAGEN_SCHLUESSEL))

DATEINAME = re.compile(r"[a-z][a-z0-9_]{0,119}")
INSTANZ = re.compile(r"[a-z0-9][a-z0-9_]{0,39}")
BEREICH = re.compile(r"[a-z][a-z0-9_]{0,49}")
DATUM = re.compile(r"\d{4}-\d{2}-\d{2}")
HANDY = re.compile(r"notify\.mobile_app_[a-z0-9_]+")
FELDARTEN = {"id", "liste", "zahl", "zeit", "text", "wahl", "raum"}


class PlanUngueltig(ValueError):
    """The supplied plan is invalid."""


def _pruefe(bedingung):
    if not bedingung:
        raise PlanUngueltig()


def _text(wert, maximum=200, leer=False):
    _pruefe(isinstance(wert, str))
    _pruefe(len(wert) <= maximum)
    _pruefe(leer or bool(wert.strip()))
    _pruefe("\x00" not in wert)
    _pruefe(not any(0xD800 <= ord(c) <= 0xDFFF for c in wert))
    return wert


def _liste(wert, maximum, minimum=0):
    _pruefe(isinstance(wert, list))
    _pruefe(minimum <= len(wert) <= maximum)
    return wert


def _objekt(wert, pflicht, optional=()):
    _pruefe(isinstance(wert, dict))
    _pruefe(set(pflicht) <= wert.keys())
    _pruefe(wert.keys() <= set(pflicht) | set(optional))


def _kennung(wert):
    _pruefe(ID.fullmatch(_text(wert, 200)) is not None)
    return wert


def _zahl(wert):
    _pruefe(type(wert) in (int, float))
    _pruefe(abs(wert) <= 1_000_000_000 and math.isfinite(wert))


def _einmal(menge, wert):
    _pruefe(wert not in menge)
    menge.add(wert)


def _paare(paare):
    ergebnis = {}
    for name, wert in paare:
        _pruefe(name not in ergebnis)
        ergebnis[name] = wert
    return ergebnis


def _konstante(_wert):
    raise PlanUngueltig()


def json_lesen(daten):
    if not isinstance(daten, bytes) or len(daten) > MAX_BYTES:
        raise PlanUngueltig()

    try:
        return json.loads(
            daten.decode("utf-8-sig"),
            object_pairs_hook=_paare,
            parse_constant=_konstante,
        )
    except (ValueError, UnicodeError, RecursionError) as err:
        raise PlanUngueltig() from err


def geraet_pruefen(feld, wert):
    """Validate a device or notification service reference."""
    _kennung(wert)

    if feld.get("art") == "handy":
        _pruefe(HANDY.fullmatch(wert) is not None)
    elif feld.get("dom"):
        _pruefe(wert.partition(".")[0] in feld["dom"])

    return wert


def passt(feld, wert):
    """Check a text value against its signed pattern."""
    muster = _text(feld["pruef"], 200)
    return re.search(muster, sauber(wert)) is not None


def _feld(feld):
    _objekt(
        feld,
        ("k", "t", "label", "wert"),
        (
            "hint",
            "o",
            "dom",
            "gem",
            "helfer",
            "min",
            "max",
            "art",
            "bewusstLeer",
            "d",
            "r",
            "fmt",
            "mn",
            "mx",
            "opt",
            "muster",
            "leer",
            "pruef",
        ),
    )

    _text(feld["k"], 200)
    _text(feld["label"], 160)
    _text(feld.get("hint", ""), 1000, True)

    art = _text(feld["t"], 20)
    _pruefe(art in FELDARTEN)

    for name in ("gem", "helfer", "bewusstLeer"):
        _pruefe(type(feld.get(name, False)) is bool)

    for name in ("min", "mn", "mx"):
        if name in feld:
            _zahl(feld[name])

    if "d" in feld:
        if type(feld["d"]) in (int, float):
            _zahl(feld["d"])
        else:
            _text(feld["d"], 500, True)

    for name in ("fmt", "leer"):
        _text(feld.get(name, ""), 500, True)

    for regel in _liste(feld.get("r", []), 50):
        _pruefe(len(_liste(regel, 3, 2)) == 2 or type(regel[2]) is int)
        _text(regel[0], 2000)

        if isinstance(regel[1], dict):
            _pruefe(1 <= len(regel[1]) <= 50)

            for wahl, ersatz in regel[1].items():
                _text(wahl, 100)
                _text(ersatz, 2000)
        else:
            _text(regel[1], 2000)

    for muster in _liste(feld.get("muster", []), 20):
        for teil in _liste(muster, 5, 5):
            _text(teil, 2000, True)

        _text(muster[0], 2000)

    for wahl in _liste(feld.get("opt", []), 50):
        for teil in _liste(wahl, 2, 2):
            _text(teil, 200)

    if "art" in feld:
        _text(feld["art"], 50)

    if feld.get("art") == "handy":
        _pruefe(art == "liste")

    for bereich in _liste(feld.get("dom", []), 30):
        _pruefe(BEREICH.fullmatch(_text(bereich, 50)) is not None)

    for original in _liste(feld.get("o", []), 200, 1 if art in ("id", "liste") else 0):
        _kennung(original)

    wert = feld["wert"]

    if art == "id":
        if wert != "":
            geraet_pruefen(feld, wert)

    elif art == "liste":
        minimum = feld.get("min", 1)
        _pruefe(type(minimum) is int and 0 <= minimum <= 100)

        if wert == "":
            feld["wert"] = []
        else:
            for eintrag in _liste(wert, 100):
                geraet_pruefen(feld, eintrag)

        if feld.get("bewusstLeer"):
            _pruefe(minimum == 0 and not feld["wert"])

    elif art == "zahl":
        if type(wert) in (float, int):
            _pruefe(abs(wert) <= 1_000_000_000 and math.isfinite(wert))
        else:
            _text(wert, 50, True)
            if wert:
                _pruefe(re.fullmatch(r"-?\d+(?:[.,]\d+)?", wert) is not None)

    else:
        _text(wert, 4000, True)

        # The pattern is part of the signed template.
        if feld.get("pruef") and wert != feld.get("d"):
            _pruefe(passt(feld, wert))


def _helfer(eintrag):
    _objekt(eintrag, ("typ", "name", "id"), ("ein", "info"))

    typ = _text(eintrag["typ"], 150)
    _text(eintrag["name"], 150)
    _text(eintrag.get("info", ""), 2000, True)
    kennung = _kennung(eintrag["id"])

    if typ in HELFER:
        _pruefe(kennung.partition(".")[0] == HELFER[typ])

    if "ein" in eintrag:
        for option in _liste(eintrag["ein"], 100):
            _text(option, 255)

    if typ == "Dropdown-Menü":
        optionen = _liste(eintrag.get("ein"), 100, 1)
        _pruefe(len(set(optionen)) == len(optionen))


def _unterschrieben(eintrag, nummer, art):
    """Return the signed content, never anything else."""
    text = _text(eintrag["def"], 300_000)

    try:
        SCHLUESSEL.verify(
            base64.b64decode(_text(eintrag["sig"], 100), validate=True),
            text.encode("utf-8"),
        )
    except (InvalidSignature, binascii.Error) as err:
        raise PlanUngueltig() from err

    inhalt = json.loads(text, object_pairs_hook=_paare)
    _pruefe(isinstance(inhalt, list) and inhalt[:2] == [nummer, art])
    return inhalt[2:]


def plan_oeffnen(daten):
    """Check all signatures and return the validated plan.

    Even a correctly decrypted plan is not trusted: automations are built from
    signed templates only, so a changed website cannot add its own actions.
    """
    try:
        _pruefe(isinstance(daten, dict))
        offen = {**daten, "projekte": []}

        for projekt in _liste(daten["projekte"], 60, 1):
            nummer = projekt["n"]
            instanzen = []

            for instanz in _liste(projekt["inst"], 100, 1):
                felder = []
                skripte = []

                for feld in _liste(instanz["felder"], 100):
                    _objekt(feld, ("def", "sig", "wert"), ("bewusstLeer",))
                    (inhalt,) = _unterschrieben(feld, nummer, "feld")
                    felder.append(
                        {
                            **inhalt,
                            "wert": feld["wert"],
                            "bewusstLeer": feld.get("bewusstLeer", False),
                        }
                    )

                for skript in _liste(instanz["skripte"], 100):
                    _objekt(skript, ("f", "name", "def", "sig"))
                    art, vorlage = _unterschrieben(skript, nummer, "skript")
                    skripte.append(
                        {
                            "f": skript["f"],
                            "name": skript["name"],
                            "art": art,
                            "t": vorlage,
                        }
                    )

                instanzen.append({**instanz, "felder": felder, "skripte": skripte})

            offen["projekte"].append({**projekt, "inst": instanzen})

    except (KeyError, TypeError, ValueError, UnicodeError) as err:
        raise PlanUngueltig() from err

    return plan_pruefen(offen)


def plan_pruefen(daten):
    """Return a validated plan or raise PlanUngueltig."""
    try:
        umfang = json.dumps(
            daten,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

        _pruefe(len(umfang) <= MAX_BYTES)

        _objekt(daten, ("art", "v", "name", "erzeugt", "projekte"))
        _pruefe(daten["art"] == "das-haus-macht-mit-plan")
        _pruefe(type(daten["v"]) is int and daten["v"] == 1)
        _text(daten["name"], 150)
        _pruefe(DATUM.fullmatch(_text(daten["erzeugt"], 10)) is not None)

        nummern = set()
        gemeinsam = {}
        helfer = {}
        dateien = set()
        anzahl = 0

        for projekt in _liste(daten["projekte"], 60, 1):
            _objekt(projekt, ("n", "titel", "inst"))
            nummer = projekt["n"]

            _pruefe(type(nummer) is int and 0 <= nummer <= 99999)
            _einmal(nummern, nummer)
            _text(projekt["titel"], 150)

            instanzen = set()

            for instanz in _liste(projekt["inst"], 100, 1):
                _objekt(
                    instanz,
                    ("id", "name", "skripte", "felder", "helfer"),
                )

                _pruefe(INSTANZ.fullmatch(_text(instanz["id"], 40)) is not None)
                _einmal(instanzen, instanz["id"])
                _text(instanz["name"], 150, True)

                anzahl += 1
                _pruefe(anzahl <= 300)
                felder = set()

                for feld in _liste(instanz["felder"], 100):
                    _feld(feld)
                    _einmal(felder, feld["k"])

                    if feld.get("gem"):
                        merkmal = (
                            feld["t"],
                            tuple(sorted(feld.get("dom", []))),
                            feld.get("art"),
                            feld.get("min", 1),
                            feld.get("helfer", False),
                        )
                        _pruefe(gemeinsam.setdefault(feld["k"], merkmal) == merkmal)

                for eintrag in _liste(instanz["helfer"], 100):
                    _helfer(eintrag)
                    # Two projects may share a helper under different names.
                    erster = helfer.setdefault(eintrag["id"], eintrag)
                    _pruefe(erster["typ"] == eintrag["typ"])
                    _pruefe(erster.get("ein") == eintrag.get("ein"))

                for skript in _liste(instanz["skripte"], 100):
                    _objekt(skript, ("f", "art", "name", "t"))
                    _text(skript["name"], 200)
                    _text(skript["t"], 200_000)

                    _pruefe(skript["art"] in ("Automation", "Skript", "ESPHome"))
                    _pruefe(DATEINAME.fullmatch(_text(skript["f"], 120)) is not None)

                    if skript["art"] == "Skript":
                        _einmal(dateien, skript["f"])

        return daten

    except PlanUngueltig:
        raise
    except (TypeError, ValueError, UnicodeError, RecursionError) as err:
        raise PlanUngueltig() from err
