"""Fill Home Assistant templates with JavaScript-compatible conversions."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from decimal import Decimal
from functools import lru_cache
from typing import Any

ID = re.compile(r"^[a-z_]+\.[a-z0-9_]+\Z", re.ASCII)

_UNDEFINIERT = object()

_LEERZEICHEN = (
    "\u0009\u000a\u000b\u000c\u000d\u0020"
    "\u00a0\u1680\u2000\u2001\u2002\u2003"
    "\u2004\u2005\u2006\u2007\u2008\u2009"
    "\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)

_SAEUBERN = re.compile(r'["\\{}%\r\n]')
_ZEIT = re.compile(r"([01]\d|2[0-3]):[0-5]\d\Z", re.ASCII)

_ZAHLANFANG = re.compile(
    r"[+-]?(?:Infinity|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    r"(?:[eE][+-]?[0-9]+)?)",
    re.ASCII,
)

_DEZIMAL = re.compile(
    r"[+-]?(?:Infinity|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    r"(?:[eE][+-]?[0-9]+)?)\Z",
    re.ASCII,
)

_TAUSCH = re.compile(
    r"(^|[^a-z0-9_.])([a-z_]+\.[a-z0-9_]+)(?![a-z0-9_])",
    re.ASCII,
)

_MARKEN = re.compile(r"\x01([0-9]+)\x02", re.ASCII)
_ERSATZ = re.compile(r"\$([$&`'])")
_INDEX = re.compile(r"(?:0|[1-9][0-9]*)\Z", re.ASCII)


def _trim(zeichen: str) -> str:
    return zeichen.strip(_LEERZEICHEN)


def _ist_zahl(eingabe: Any) -> bool:
    return type(eingabe) in (int, float)


def _float(eingabe: float) -> float:
    try:
        return float(eingabe)
    except OverflowError:
        return math.inf if eingabe > 0 else -math.inf


def _zahltext(eingabe: float) -> str:
    """Approximate ECMAScript Number::toString for binary64 numbers."""
    nummer = _float(eingabe)

    if math.isnan(nummer):
        return "NaN"

    if math.isinf(nummer):
        return "-Infinity" if nummer < 0 else "Infinity"

    if nummer == 0:
        return "0"

    vorzeichen = "-" if nummer < 0 else ""
    nummer = abs(nummer)
    kurz = repr(nummer)

    if 1e-6 <= nummer < 1e21:
        if "e" in kurz:
            kurz = format(Decimal(kurz), "f")

        kurz = kurz.removesuffix(".0")

        return vorzeichen + kurz

    if "e" not in kurz:
        kurz = format(Decimal(kurz).normalize(), "e")

    mantisse, exponent = kurz.split("e")

    mantisse = mantisse.removesuffix(".0")

    return vorzeichen + mantisse + "e" + f"{int(exponent):+d}"


def _text(eingabe: Any) -> str:
    """Implement JavaScript String() for JSON-compatible inputs."""
    if eingabe is _UNDEFINIERT:
        return "undefined"

    if eingabe is None:
        return "null"

    if eingabe is True:
        return "true"

    if eingabe is False:
        return "false"

    if isinstance(eingabe, str):
        return eingabe

    if _ist_zahl(eingabe):
        return _zahltext(eingabe)

    if isinstance(eingabe, (list, tuple)):
        return ",".join(
            "" if teil is None or teil is _UNDEFINIERT else _text(teil)
            for teil in eingabe
        )

    if isinstance(eingabe, dict):
        return "[object Object]"

    return str(eingabe)


def _wahr(eingabe: Any) -> bool:
    """Implement JavaScript truthiness, including empty arrays and objects."""
    if eingabe is None or eingabe is _UNDEFINIERT:
        return False

    if isinstance(eingabe, bool):
        return eingabe

    if _ist_zahl(eingabe):
        return eingabe != 0 and not math.isnan(_float(eingabe))

    if isinstance(eingabe, str):
        return len(eingabe) != 0

    return True


def _nummer(eingabe: Any) -> float:
    """Implement unary plus for JSON-compatible inputs."""
    if eingabe is _UNDEFINIERT:
        return math.nan

    if eingabe is None:
        return 0.0

    if isinstance(eingabe, bool):
        return 1.0 if eingabe else 0.0

    if _ist_zahl(eingabe):
        return _float(eingabe)

    zeichen = _trim(_text(eingabe))

    if not zeichen:
        return 0.0

    if _DEZIMAL.fullmatch(zeichen):
        return float(zeichen)

    for muster, basis in (
        (r"0[xX][0-9a-fA-F]+", 16),
        (r"0[bB][01]+", 2),
        (r"0[oO][0-7]+", 8),
    ):
        if re.fullmatch(muster, zeichen, re.ASCII):
            return _float(int(zeichen, basis))

    return math.nan


def zahl(eingabe: Any) -> float:
    """Implement parseFloat(String(input).replace(',', '.'))."""
    if _ist_zahl(eingabe):
        return _float(eingabe)

    zeichen = _text(eingabe).replace(",", ".", 1)
    treffer = _ZAHLANFANG.match(zeichen.lstrip(_LEERZEICHEN))

    if treffer is None:
        return math.nan

    return float(treffer.group(0))


def _runden(nummer: float) -> float:
    """Implement Math.round with ties toward positive infinity."""
    if not math.isfinite(nummer) or nummer == 0:
        return nummer

    if abs(nummer) >= 2**52:
        return nummer

    unten = math.floor(nummer)

    if nummer - unten >= 0.5:
        return float(unten + 1)

    return float(unten)


def _zweistellig(eingabe: Any) -> str:
    return _text(eingabe).rjust(2, "0")


def sauber(eingabe: Any) -> str:
    if eingabe is None or eingabe is _UNDEFINIERT:
        return ""

    return _trim(_SAEUBERN.sub("", _text(eingabe)))


def form(feld: dict, eingabe: Any) -> Any:
    formatierung = feld.get("fmt")
    art = feld.get("t")

    if formatierung == "dauer":
        minuten = _runden(_nummer(eingabe))

        if math.isfinite(minuten):
            stunden = math.floor(minuten / 60)
            rest = math.fmod(minuten, 60)
        else:
            stunden = minuten
            rest = math.nan

        return f"{_zweistellig(stunden)}:{_zweistellig(rest)}:00"

    if formatierung == "stunden":
        return f"{_zweistellig(eingabe)}:00:00"

    if art == "zeit":
        if formatierung == "kurz":
            return eingabe

        return _text(eingabe) + ":00"

    if art == "text":
        return sauber(eingabe)

    return _text(eingabe)


def _utf16(zeichen: str) -> str:
    """Expose UTF-16 code units for JavaScript regexes without the u flag."""
    roh = zeichen.encode("utf-16-le", errors="surrogatepass")

    return "".join(chr(roh[i] | (roh[i + 1] << 8)) for i in range(0, len(roh), 2))


@lru_cache(maxsize=256)
def _pruefausdruck(muster: str) -> re.Pattern[str]:
    """Translate common ECMAScript regex constructs to Python re."""
    muster = _utf16(muster)
    teile: list[str] = []
    klasse = False
    i = 0

    while i < len(muster):
        zeichen = muster[i]

        if zeichen == "\\" and i + 1 < len(muster):
            folge = muster[i + 1]

            if folge == "s":
                raum = re.escape(_LEERZEICHEN)
                teile.append(raum if klasse else "[" + raum + "]")
            elif folge == "S" and not klasse:
                teile.append("[^" + re.escape(_LEERZEICHEN) + "]")
            elif folge == "/":
                teile.append("/")
            elif folge == "k" and not klasse and muster.startswith(r"\k<", i):
                ende = muster.find(">", i + 3)

                if ende >= 0:
                    teile.append("(?P=" + muster[i + 3 : ende] + ")")
                    i = ende + 1
                    continue

                teile.append("\\" + folge)
            else:
                teile.append("\\" + folge)

            i += 2
            continue

        if not klasse and muster.startswith("[^]", i):
            teile.append(r"[\s\S]")
            i += 3
            continue

        if not klasse and muster.startswith("[]", i):
            teile.append("(?!)")
            i += 2
            continue

        if (
            not klasse
            and muster.startswith("(?<", i)
            and not muster.startswith(("(?<=", "(?<!"), i)
        ):
            teile.append("(?P<")
            i += 3
            continue

        if zeichen == "[" and not klasse:
            klasse = True
            teile.append(zeichen)
        elif zeichen == "]" and klasse:
            klasse = False
            teile.append(zeichen)
        elif zeichen == "$" and not klasse:
            teile.append(r"\Z")
        elif zeichen == "." and not klasse:
            teile.append(r"[^\n\r\u2028\u2029]")
        else:
            teile.append(zeichen)

        i += 1

    return re.compile("".join(teile), re.ASCII)


def gueltig(feld: dict, eingabe: Any) -> bool:
    art = feld.get("t")

    if art == "zahl":
        nummer = zahl(eingabe)

        return (
            _trim(_text(eingabe)) != ""
            and math.isfinite(nummer)
            and nummer >= _nummer(feld.get("mn", _UNDEFINIERT))
            and nummer <= _nummer(feld.get("mx", _UNDEFINIERT))
        )

    if art == "zeit":
        return _ZEIT.fullmatch(_text(eingabe)) is not None

    if art == "text":
        if not sauber(eingabe):
            return False

        pruefung = feld.get("pruef")

        if not _wahr(pruefung):
            return True

        ausdruck = _pruefausdruck(_text(pruefung))
        return ausdruck.search(_utf16(_text(eingabe))) is not None

    if art == "wahl":
        zeichen = _text(eingabe)

        return any(
            len(option) > 0 and isinstance(option[0], str) and option[0] == zeichen
            for option in feld["opt"]
        )

    return True


def _ersetzen(text: str, suche: str, ersatz: Any) -> str:
    """Implement String.replace with a string search and replacement."""
    stelle = text.find(suche)

    if stelle < 0:
        return text

    davor = text[:stelle]
    danach = text[stelle + len(suche) :]

    def auswerten(treffer: re.Match[str]) -> str:
        return {
            "$": "$",
            "&": suche,
            "`": davor,
            "'": danach,
        }[treffer.group(1)]

    # String searches have no capture groups. $1, $2 etc. stay literal.
    eingesetzt = _ERSATZ.sub(auswerten, _text(ersatz))

    return davor + eingesetzt + danach


def _auf(text: str, suche: str, ersatz: str) -> str:
    """Implement split(search).join(replacement) without dollar expansion."""
    if suche == "":
        return ersatz.join(_utf16(text))

    return text.replace(suche, ersatz)


def _nachschlagen(vorlage: Any, eingabe: Any) -> Any:
    name = _text(eingabe)

    if isinstance(vorlage, dict):
        return vorlage.get(name, _UNDEFINIERT)

    if isinstance(vorlage, list):
        if name == "length":
            return len(vorlage)

        if _INDEX.fullmatch(name) and len(name) <= 10:
            i = int(name)

            if i < len(vorlage):
                return vorlage[i]

        return _UNDEFINIERT

    raise TypeError("Ungültige Ersetzungstabelle")


@lru_cache(maxsize=512)
def _ganz_ausdruck(kennung: str) -> re.Pattern[str]:
    return re.compile(
        r"(^|[^a-z0-9_.])" + kennung.replace(".", r"\.") + r"(?![a-z0-9_])",
        re.ASCII,
    )


def ganz(text: str, kennung: str) -> bool:
    return _ganz_ausdruck(kennung).search(text) is not None


def _einrueckung(zeile: str) -> int:
    return len(zeile) - len(zeile.lstrip(" "))


def block(zeilen: list[str], i: int) -> int:
    einzug = _einrueckung(zeilen[i])
    j = i + 1

    while j < len(zeilen) and _trim(zeilen[j]) and _einrueckung(zeilen[j]) > einzug:
        j += 1

    return j


def handys(
    text: str,
    alt: str,
    auswahl: list[Any],
    markieren: Callable[[Any], str],
) -> str:
    zeilen = text.split("\n")
    ausgabe: list[str] = []
    i = 0

    while i < len(zeilen):
        if _trim(zeilen[i]) == "- action: " + alt:
            j = block(zeilen, i)

            for eintrag in auswahl:
                ausgabe.append(markieren(_ersetzen(zeilen[i], alt, eintrag)))
                ausgabe.extend(zeilen[i + 1 : j])

            i = j
            continue

        ausgabe.append(zeilen[i])
        i += 1

    return "\n".join(ausgabe)


def block_weg(text: str, anfang: str) -> str:
    zeilen = text.split("\n")

    try:
        i = zeilen.index(anfang)
    except ValueError:
        return text

    del zeilen[i : block(zeilen, i)]

    return "\n".join(zeilen).rstrip("\n") + "\n"


def _zitiert(eintraege: list[Any]) -> str:
    return ", ".join("'" + _text(eintrag) + "'" for eintrag in eintraege)


def fuelle(
    text: str,
    felder: list[dict],
    hole_wert: Callable[[dict], Any],
) -> str:
    """Fill a template in the same three passes as the JavaScript original."""
    marken: list[Any] = []

    def markieren(inhalt: Any) -> str:
        marken.append(inhalt)
        return "\x01" + str(len(marken) - 1) + "\x02"

    t = text

    # Pass 1: room aliases and scalar replacements.
    for feld in felder:
        if feld.get("t") == "raum":
            standard = feld.get("d", _UNDEFINIERT)
            anfang = 'alias: "' + _text(standard) + ": "

            if anfang in t:
                raum = sauber(hole_wert(feld)) or _text(standard)
                t = _auf(t, anfang, markieren('alias: "' + raum + ": "))

            continue

        regeln = feld.get("r")

        if not _wahr(regeln):
            continue

        eingabe = hole_wert(feld)

        if not gueltig(feld, eingabe):
            eingabe = feld.get("d", _UNDEFINIERT)

        if feld.get("t") == "zahl":
            eingabe = zahl(eingabe)

        for suche, vorlage, *_ in regeln:
            suche = _text(suche)

            if suche not in t:
                continue

            if isinstance(vorlage, (dict, list)) or vorlage is None:
                ersatz = _nachschlagen(vorlage, eingabe)
            else:
                ersatz = _ersetzen(vorlage, "§", form(feld, eingabe))

            t = _auf(t, suche, markieren(ersatz))

    # Pass 2: lists, repeated action blocks and entity groups.
    for feld in (eintrag for eintrag in felder if eintrag.get("t") == "liste"):
        original = feld["o"]

        auswahl = [
            eintrag
            for eintrag in hole_wert(feld)
            if ID.fullmatch(_text(eintrag)) is not None
        ]

        if feld.get("art") == "handy":
            if auswahl:
                t = handys(t, original[0], auswahl, markieren)

            continue

        minimum = feld.get("min", _UNDEFINIERT)

        leer = (
            _ist_zahl(minimum)
            and minimum == 0
            and len(hole_wert(feld)) == 0
            and _wahr(feld.get("bewusstLeer"))
        )

        if leer and _wahr(feld.get("leer")):
            t = block_weg(t, feld["leer"])
            continue

        if not auswahl:
            continue

        for alt, vorn, einzel, zwischen, hinten in feld.get("muster") or []:
            alt = _text(alt)

            if alt not in t:
                continue

            mitte = _text(zwischen).join(
                _ersetzen(einzel, "§", eintrag) for eintrag in auswahl
            )

            t = _auf(
                t,
                alt,
                markieren(_text(vorn) + mitte + _text(hinten)),
            )

        if len(original) > 1:
            t = _auf(t, _zitiert(original), markieren(_zitiert(auswahl)))

        zeilen = t.split("\n")
        ausgabe: list[str] = []
        i = 0

        while i < len(zeilen):
            zeile = zeilen[i]

            if ganz(zeile, original[0]):
                if len(original) > 1 and all(
                    i + j < len(zeilen)
                    and zeilen[i + j] == _ersetzen(zeile, original[0], eintrag)
                    for j, eintrag in enumerate(original)
                ):
                    ausgabe.extend(
                        markieren(_ersetzen(zeile, original[0], eintrag))
                        for eintrag in auswahl
                    )

                    i += len(original)
                    continue

                if len(original) == 1 and _trim(zeile) == "entity_id: " + original[0]:
                    if len(auswahl) > 1:
                        ersatz = (
                            "[" + ", ".join(_text(eintrag) for eintrag in auswahl) + "]"
                        )
                    else:
                        ersatz = auswahl[0]

                    ausgabe.append(markieren(_ersetzen(zeile, original[0], ersatz)))

                    i += 1
                    continue

            ausgabe.append(zeile)
            i += 1

        t = "\n".join(ausgabe)

    # Pass 3: replace remaining unprotected entity identifiers.
    karte: dict[str, Any] = {}

    for feld in felder:
        if feld.get("t") == "id":
            eingabe = hole_wert(feld)

            if ID.fullmatch(_text(eingabe)) is not None:
                karte[feld["o"][0]] = eingabe

    def tauschen(treffer: re.Match[str]) -> str:
        davor, kennung = treffer.groups()
        return davor + _text(karte.get(kennung, kennung))

    t = _TAUSCH.sub(tauschen, t)

    # Resolve nested markers in successive passes.
    def aufloesen(treffer: re.Match[str]) -> str:
        index = treffer.group(1)

        if len(index) > 10 or _INDEX.fullmatch(index) is None:
            return "undefined"

        i = int(index)

        if i >= len(marken):
            return "undefined"

        return _text(marken[i])

    while _MARKEN.search(t):
        t = _MARKEN.sub(aufloesen, t)

    return t
