"""Tests für die Zweisprachigkeit (DE/EN)."""

from __future__ import annotations

import pytest

from androrescue import i18n


@pytest.fixture(autouse=True)
def reset_language():
    i18n.set_language(i18n.DEFAULT_LANG)
    yield
    i18n.set_language(i18n.DEFAULT_LANG)


def test_default_is_german_and_fallback():
    assert i18n.get_language() == "de"
    assert i18n.tr("Gerät") == "Gerät"
    assert i18n.tr("Unbekannter Text") == "Unbekannter Text"


def test_english_translation_and_fallback():
    i18n.set_language("en")
    assert i18n.get_language() == "en"
    assert i18n.tr("Gerät") == "Device"
    assert i18n.tr("Kein Gerät verbunden") == "No device connected"
    # Fehlende Übersetzung fällt auf Deutsch zurück
    assert i18n.tr("Gibt es nicht in der Tabelle") == "Gibt es nicht in der Tabelle"


def test_placeholders_and_invalid_language():
    i18n.set_language("en")
    assert i18n.tr("{n} Fehler", n=3) == "3 errors"
    assert i18n.tr("{n} übersprungen", n=1) == "1 skipped"
    i18n.set_language("fr")  # unbekannt → Deutsch
    assert i18n.get_language() == "de"


def test_plural_helper():
    i18n.set_language("de")
    assert i18n.tr_plural(1, "Datei", "Dateien") == "Datei"
    assert i18n.tr_plural(3, "Datei", "Dateien") == "Dateien"
    i18n.set_language("en")
    assert i18n.tr_plural(1, "Datei", "Dateien") == "file"
    assert i18n.tr_plural(3, "Datei", "Dateien") == "files"


def test_placeholder_named_text_does_not_shadow_argument():
    """``text=`` ist ein gültiger Platzhalter (Regressionstest)."""
    i18n.set_language("en")
    assert i18n.tr("Hardware-Check: {text}", text="OK") == "Hardware check: OK"
    assert (
        i18n.tr("Bugreport fehlgeschlagen: {text}", text="timeout")
        == "Bugreport failed: timeout"
    )


def test_long_texts_switch_language():
    german = i18n.tr_text("help.no_device")
    i18n.set_language("en")
    english = i18n.tr_text("help.no_device")
    assert german != english
    assert "USB debugging" in english
