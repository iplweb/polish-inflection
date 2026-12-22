"""Rodzaj frazy i zgoda przydawki z głową męskoosobową."""

import pytest

from polish_inflection import (
    BIERNIK,
    DOPEŁNIACZ,
    MĘSKI,
    NIJAKI,
    ŻEŃSKI,
    core,
    odmien_fraze,
    rodzaj_frazy,
)


@pytest.fixture(autouse=True)
def _pelny_indeks(_wskaz_dane):
    core._ustaw_katalog_danych(None)
    yield
    core._ustaw_katalog_danych(None)


@pytest.mark.parametrize(
    "fraza, rodzaj",
    [
        ("wydawca", MĘSKI),
        ("poziom wydawcy", MĘSKI),
        ("typ MNiSW", MĘSKI),
        ("redaktor", MĘSKI),
        ("jednostka", ŻEŃSKI),
        ("Dyscyplina naukowa", ŻEŃSKI),
        ("źródło danych", NIJAKI),
        ("Wydawnictwo ciągłe", NIJAKI),
    ],
)
def test_rodzaj_frazy(fraza, rodzaj):
    assert rodzaj_frazy(fraza) == rodzaj


@pytest.mark.parametrize("fraza", ["", "xyzzyk", "task result"])
def test_rodzaj_frazy_nieznana(fraza):
    assert rodzaj_frazy(fraza) is None
    assert rodzaj_frazy(fraza, default="?") == "?"


@pytest.mark.parametrize(
    "fraza, biernik",
    [
        ("kolejny wydawca", "kolejnego wydawcę"),
        ("kolejny redaktor", "kolejnego redaktora"),
        ("kolejny redaktor naczelny", "kolejnego redaktora naczelnego"),
        ("kolejny typ MNiSW", "kolejny typ MNiSW"),
        ("kolejna jednostka", "kolejną jednostkę"),
        ("kolejne źródło", "kolejne źródło"),
    ],
)
def test_przydawka_w_bierniku(fraza, biernik):
    assert odmien_fraze(fraza, BIERNIK) == biernik


def test_klinika_nadal_zenska():
    assert odmien_fraze("Klinika Lubelska", DOPEŁNIACZ) == "Kliniki Lubelskiej"
