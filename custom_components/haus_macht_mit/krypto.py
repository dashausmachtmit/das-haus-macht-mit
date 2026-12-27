"""Code normalization, key derivation and encrypted plan storage."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_ALPHABET = re.compile(r"[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{12}")
_SALZ = b"dashausmachtmit/v1"
PLAN = b"plan/v1"
LISTE = b"geraete/v1"
_RUNDEN = 600_000
_MAX_BYTES = 5 * 1024 * 1024
_MAX_CT = 4 * ((_MAX_BYTES + 16 + 2) // 3)


class PlanUnlesbar(Exception):
    """The encrypted plan is invalid, unreadable or unauthenticated."""


def code_normalisieren(code: str) -> str:
    """Normalize and validate a twelve-character pairing code."""
    if not isinstance(code, str):
        raise ValueError("Ungültiger Code")

    kurz = re.sub(r"[^A-Z0-9]", "", code.upper())

    if len(kurz) == 16 and kurz.startswith("HAUS"):
        kurz = kurz[4:]

    if _ALPHABET.fullmatch(kurz) is None:
        raise ValueError("Ungültiger Code")

    return kurz


def ableiten(code: str) -> tuple[str, bytes]:
    """Derive the server identifier and local AES-256 material."""
    kurz = code_normalisieren(code)

    material = hashlib.pbkdf2_hmac(
        "sha256",
        b"HAUS" + kurz.encode("ascii"),
        _SALZ,
        _RUNDEN,
        dklen=64,
    )

    return material[:32].hex(), material[32:]


def _pruefe_laenge(schluesselbytes: bytes) -> None:
    if not isinstance(schluesselbytes, bytes) or len(schluesselbytes) != 32:
        raise PlanUnlesbar("Ungültige Schlüssellänge")


def _kodieren(rohdaten: bytes) -> str:
    return base64.b64encode(rohdaten).decode("ascii")


def _dekodieren(zeichen: str, grenze: int) -> bytes:
    if type(zeichen) is not str or len(zeichen) > grenze:
        raise PlanUnlesbar("Ungültige Base64-Daten")

    rohdaten = base64.b64decode(zeichen, validate=True)

    if _kodieren(rohdaten) != zeichen:
        raise PlanUnlesbar("Ungültige Base64-Daten")

    return rohdaten


def _ungueltige_konstante(zeichen: str) -> Any:
    raise ValueError(f"Ungültige JSON-Konstante: {zeichen}")


def verschluesseln(inhalt: dict, schluesselbytes: bytes, zweck: bytes = PLAN) -> dict:
    """Encrypt a UTF-8 JSON object using AES-256-GCM."""
    try:
        _pruefe_laenge(schluesselbytes)

        if not isinstance(inhalt, dict):
            raise PlanUnlesbar("Der Plan muss ein JSON-Objekt sein")

        klartext = json.dumps(
            inhalt,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

        if len(klartext) > _MAX_BYTES:
            raise PlanUnlesbar("Der Plan ist zu groß")

        iv = os.urandom(12)
        aes = AESGCM(schluesselbytes)
        chiffriert = aes.encrypt(iv, klartext, zweck)

        return {
            "v": 1,
            "iv": _kodieren(iv),
            "ct": _kodieren(chiffriert),
        }

    except PlanUnlesbar:
        raise
    except Exception as fehler:
        raise PlanUnlesbar("Plan konnte nicht verschlüsselt werden") from fehler


def entschluesseln(daten: dict, schluesselbytes: bytes, zweck: bytes = PLAN) -> dict:
    """Authenticate and decrypt a version-one plan."""
    try:
        _pruefe_laenge(schluesselbytes)

        if not isinstance(daten, dict):
            raise PlanUnlesbar("Ungültiges Planformat")

        if type(daten["v"]) is not int or daten["v"] != 1:
            raise PlanUnlesbar("Unbekannte Planversion")

        iv = _dekodieren(daten["iv"], 16)
        chiffriert = _dekodieren(daten["ct"], _MAX_CT)

        if len(iv) != 12:
            raise PlanUnlesbar("Ungültiger Initialisierungsvektor")

        if not 16 <= len(chiffriert) <= _MAX_BYTES + 16:
            raise PlanUnlesbar("Ungültige Plangröße")

        aes = AESGCM(schluesselbytes)
        klartext = aes.decrypt(iv, chiffriert, zweck)

        if len(klartext) > _MAX_BYTES:
            raise PlanUnlesbar("Der Plan ist zu groß")

        inhalt = json.loads(
            klartext.decode("utf-8"),
            parse_constant=_ungueltige_konstante,
        )

        if not isinstance(inhalt, dict):
            raise PlanUnlesbar("Der Plan muss ein JSON-Objekt sein")

        return inhalt

    except PlanUnlesbar:
        raise
    except Exception as fehler:
        raise PlanUnlesbar("Plan konnte nicht gelesen werden") from fehler
