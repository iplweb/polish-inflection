"""Biernik rzeczy, nie osoby: „dodaj typ”, a nie „dodaj typa”."""

import pytest

from polish_inflection import (
    BIERNIK,
    DOPEŁNIACZ,
    POJEDYNCZA,
    core,
    kogo_co,
    odmien,
    odmien_fraze,
    odmien_warianty,
)


@pytest.fixture(autouse=True)
def _pelny_indeks(_wskaz_dane):
    core._ustaw_katalog_danych(None)
    yield
    core._ustaw_katalog_danych(None)


@pytest.mark.parametrize(
    "wyraz,biernik,dopelniacz",
    [
        ("typ", "typ", "typu"),
        ("link", "link", "linku"),
        ("odpowiednik", "odpowiednik", "odpowiednika"),
        ("tysiąc", "tysiąc", "tysiąca"),
        # osoby i zwierzęta — bez zmian
        ("autor", "autora", "autora"),
        ("promotor", "promotora", "promotora"),
        ("organizator", "organizatora", "organizatora"),
        ("członek", "członka", "członka"),
        ("pies", "psa", "psa"),
    ],
)
def test_rzecz_a_osoba(wyraz, biernik, dopelniacz):
    assert odmien(wyraz, BIERNIK) == biernik
    assert kogo_co(wyraz) == biernik
    assert odmien(wyraz, DOPEŁNIACZ) == dopelniacz


def test_lista_rzeczy_ma_formy_nieżywotne():
    """Każdy wpis listy: biernik l.poj. równy mianownikowi."""
    for wyraz in core._ZWYKLE_RZECZ:
        assert wyraz in odmien_warianty(wyraz, BIERNIK, POJEDYNCZA), wyraz
        assert odmien(wyraz, BIERNIK) == wyraz


@pytest.mark.parametrize(
    "fraza,biernik",
    [
        # nazwisko-homograf nie wygrywa z wyrazem pospolitym
        ("Rodzaj autora", "Rodzaj autora"),
        ("Organ przyznający nagrodę", "Organ przyznający nagrodę"),
        ("Źródło danych", "Źródło danych"),
        ("Typ odpowiedzialności", "Typ odpowiedzialności"),
        ("typ MNiSW", "typ MNiSW"),
        ("link do materiałów dodatkowych", "link do materiałów dodatkowych"),
        ("Odpowiednik w repozytorium", "Odpowiednik w repozytorium"),
        # dopełnienie nie zostaje głową, gdy właściwej głowy nie ma w słowniku
        ("Mapowanie pola BPP", "Mapowanie pola BPP"),
        ("Przemapowanie źródła", "Przemapowanie źródła"),
        ("przypisanie dyscypliny do źródła", "przypisanie dyscypliny do źródła"),
        # to nadal się odmienia
        ("Ignorowany autor", "Ignorowanego autora"),
        ("Dyscyplina naukowa", "Dyscyplinę naukową"),
        ("wydawca", "wydawcę"),
    ],
)
def test_biernik_frazy(fraza, biernik):
    assert odmien_fraze(fraza, BIERNIK) == biernik


def test_dopelniacz_frazy_z_homografem_nazwiska():
    assert odmien_fraze("Rodzaj autora", DOPEŁNIACZ) == "Rodzaju autora"
    assert odmien_fraze("Źródło danych", DOPEŁNIACZ) == "Źródła danych"
