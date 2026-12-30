"""Storage validation and migration tests."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.haus_macht_mit.speicher import (
    FORMAT_VERSION,
    Speicher,
    SpeicherFehler,
    migrieren,
    pruefen,
    standarddaten,
    typ_erraten,
)


def raum(kennung="zimmer"):
    return {
        "id": kennung,
        "bereich_id": kennung,
        "name": "Zimmer",
        "reihenfolge": 0,
        "stockwerk_id": "eg",
        "ausgeblendet": False,
        "typ": "sonst",
    }


@pytest.mark.parametrize(
    ("name", "typ"),
    [
        ("Küche", "kueche"),
        ("Kueche EG", "kueche"),
        ("Kinderzimmer Mia", "kind"),
        ("Schlafzimmer", "schlafen"),
        ("Gäste-WC", "bad"),
        ("Wohnzimmer", "wohnen"),
        ("Hausflur", "flur"),
        ("Garten", "draussen"),
        ("Waschküche", "wasch"),
        ("Kellerflur", "keller"),
        ("Emil", "sonst"),
    ],
)
def test_typ_erraten(name, typ):
    assert typ_erraten(name) == typ


def test_treppe_ohne_bereich():
    treppe = {"raum_id": None, "typ": "treppe", "x": 0, "y": 0, "breite": 4, "hoehe": 4}
    daten = {**standarddaten(), "grundrisse": {"_haus": [treppe]}}

    assert pruefen(daten)["grundrisse"]["_haus"] == [treppe]

    with pytest.raises(SpeicherFehler):
        pruefen({**daten, "grundrisse": {"_haus": [{**treppe, "typ": "burg"}]}})


def test_migration():
    alt = {
        "version": 1,
        "raeume": [
            {
                "id": "zimmer",
                "bereich_id": "zimmer",
                "name": "Zimmer",
            }
        ],
        "funktionen": ["licht"],
        "personen": {},
    }

    vorher = deepcopy(alt)
    neu = migrieren(alt)

    assert alt == vorher
    assert neu["version"] == FORMAT_VERSION
    assert neu["grundrisse"] == {}
    assert neu["revision"] == 0
    assert neu["raeume"][0]["reihenfolge"] == 0
    assert neu["raeume"][0]["ausgeblendet"] is False


@pytest.mark.parametrize(
    "daten",
    [
        None,
        [],
        {},
        {"version": 999},
        {"version": True},
        {"version": 1, "raeume": "falsch"},
        {**standarddaten(), "zusatz": True},
        {**standarddaten(), "revision": False},
        {**standarddaten(), "funktionen": ["unbekannt"]},
        {**standarddaten(), "funktionen": ["licht", "licht"]},
        {**standarddaten(), "personen": {"falsch": {}}},
        {**standarddaten(), "raeume": [raum(), raum()]},
        {
            **standarddaten(),
            "raeume": [
                {**raum(), "ausgeblendet": 1},
            ],
        },
        {
            **standarddaten(),
            "raeume": [
                {**raum(), "name": "A" * 81},
            ],
        },
        {
            **standarddaten(),
            "personen": {
                "a" * 32: {
                    "rolle": "kind",
                    "raeume": ["fremd"],
                },
            },
        },
    ],
)
def test_ungueltiger_speicher(daten):
    with pytest.raises(SpeicherFehler):
        migrieren(daten)


def test_grundriss():
    daten = standarddaten()
    daten["raeume"] = [raum()]

    daten["grundrisse"] = {
        "eg": [
            {
                "raum_id": "zimmer",
                        "typ": None,
                "x": 0,
                "y": 0,
                "breite": 8,
                "hoehe": 6,
            }
        ],
    }

    assert pruefen(daten) == daten

    daten["grundrisse"]["eg"][0]["breite"] = 2.5

    with pytest.raises(SpeicherFehler):
        pruefen(daten)


def test_ueberschneidung():
    daten = standarddaten()
    daten["raeume"] = [raum("a"), raum("b")]

    daten["grundrisse"] = {
        "eg": [
            {
                "raum_id": "a",
                "typ": None,
                "x": 0,
                "y": 0,
                "breite": 8,
                "hoehe": 6,
            },
            {
                "raum_id": "b",
                "typ": None,
                "x": 7,
                "y": 0,
                "breite": 8,
                "hoehe": 6,
            },
        ]
    }

    with pytest.raises(SpeicherFehler):
        pruefen(daten)


def test_groessengrenze():
    daten = standarddaten()
    daten["raeume"] = ["A" * 300_000]

    with pytest.raises(SpeicherFehler):
        pruefen(daten)


async def test_verzoegertes_schreiben(hass):
    speicher = Speicher(hass, "test")

    with (
        patch.object(
            speicher._store,
            "async_delay_save",
        ) as vormerken,
        patch.object(
            speicher._store,
            "async_save",
            new_callable=AsyncMock,
        ) as speichern,
    ):
        daten = standarddaten()

        assert await speicher.async_ersetzen(daten, 0) == 1

        vormerken.assert_called_once()
        speichern.assert_not_awaited()

        await speicher.async_beenden()

        speichern.assert_awaited_once()
        assert speichern.await_args.args[0]["revision"] == 1


async def test_revision_verhindert_ueberschreiben(hass):
    speicher = Speicher(hass, "test")

    with patch.object(speicher._store, "async_delay_save"):
        await speicher.async_ersetzen(standarddaten(), 0)

        with pytest.raises(SpeicherFehler):
            await speicher.async_ersetzen(standarddaten(), 0)

        assert speicher.revision == 1


async def test_beschaedigte_datei_sperrt_bis_zum_speichern(hass, tmp_path):
    """Home Assistant moved the broken file away and loads nothing."""
    hass.config.config_dir = str(tmp_path)
    speicher = Speicher(hass, "defekt")

    datei = Path(speicher._store.path)
    assert datei.is_relative_to(tmp_path)
    datei.parent.mkdir()
    datei.with_name(datei.name + ".corrupt.2026-12-27").write_text("{")

    await speicher.async_laden()

    assert speicher.eingeschraenkt

    await speicher.async_ersetzen(speicher.daten, 0)

    assert not speicher.eingeschraenkt

    await speicher.async_beenden()


async def test_neue_einrichtung_ist_nicht_gesperrt(hass):
    speicher = Speicher(hass, "neu")

    await speicher.async_laden()

    assert not speicher.eingeschraenkt
