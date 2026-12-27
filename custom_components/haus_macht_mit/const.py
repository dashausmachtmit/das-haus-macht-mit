"""Constants for Das Haus macht mit."""

DOMAIN = "haus_macht_mit"
NAME = "Das Haus macht mit"
BASIS = "https://dashausmachtmit.de"

# Public key for the signed templates.
VORLAGEN_SCHLUESSEL = "17b90252f120479a74a2d4a97619f189c1d8d5dba383d43feb46829fd5a280d3"

MAX_BYTES = 5_000_000
MAX_LISTE = 1_000_000
HTTP_TIMEOUT = 20
WS_TIMEOUT = 10

HELFER = {
    "Schalter": "input_boolean",
    "Dropdown-Menü": "input_select",
    "Zeitplan": "schedule",
    "Zeitpunkt-Eingabe mit Datum und Uhrzeit": "input_datetime",
}

TAGE = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
