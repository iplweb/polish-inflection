"""Odmiana wielowyrazowych nazw własnych instytucji (``odmien_fraze``).

Parser heurystyczny pod nazwy własne uczelni/wydziałów/jednostek: wykrywa głowę
(pierwszy rzeczownik w mianowniku), odmienia głowę + uzgadniające się z nią
przymiotniki (przez :func:`odmien_przymiotnik`), a od pierwszego dopełnienia
zależnego (rzeczownik w przypadku zależnym) lub markera ``im.`` zamraża resztę.

Rozstrzyganie „przydawka vs dopełnienie" (najtrudniejszy punkt) idzie względem
głowy: token z rzeczownikowym czytaniem w przypadku ZALEŻNYM zamraża ogon;
token pasujący morfologicznie do mianownikowej przydawki zgodnej z głową jest
odmieniany. Nieusuwalne dwuznaczności (np. „Instytut Polski") rozstrzyga warstwa
override w django-polish-inflection.
"""

from __future__ import annotations

from .const import (
    BIERNIK,
    DOPEŁNIACZ,
    MIANOWNIK,
    MĘSKI,
    POJEDYNCZA,
    TEN_SAM_WYRAZ,
    ŻEŃSKI,
)
from .core import _rozwiaz_brak, odmien, podaj
from .przymiotnik import odmien_przymiotnik, podaj_przymiotnik

__all__ = ["odmien_fraze", "rodzaj_frazy"]

# Markery rozpoczynające zamrożony ogon (patronat, wezwanie).
_MARKERY = {"im.", "imienia", "im", "pw.", "p.w.", "pw"}

# Spójniki koordynujące głowy: „Katedra i Zakład ...", „Klinika oraz Poradnia ...".
_SPOJNIKI = {"i", "oraz"}


def _proby(token: str, proper: bool):
    """Warianty wielkości liter przy szukaniu głowy, w kolejności sprawdzania.

    Wyraz pospolity PRZED nazwą własną: „Rodzaj”, „Organ”, „Danych” to także
    nazwiska, więc bez tego „Rodzaj autora” dawał w bierniku „Rodzaja autora”.
    """
    if not proper:
        return (token,)
    return (token.lower(), token, token.capitalize())


def _analizy(token: str, proper: bool = True):
    """Analizy ``podaj`` dla tokenu.

    ``proper=True`` (tryb nazw własnych) — odporne na wielkość liter: próbuje też
    warianty skapitalizowane, żeby złapać proper-nouny z gazeteera (SGJP trzyma je
    wielką literą). ``proper=False`` (fraza pisana w całości małą literą) — TYLKO
    dokładny token: świadomie NIE schodzimy do gazeteera, żeby homograf nazwy
    miejscowej (np. wieś „Wołowo" dla „wołowa") nie ukradł roli rzeczownika.
    """
    proby = (token, token.lower(), token.capitalize()) if proper else (token,)
    for w in proby:
        a = podaj(w)
        if a:
            return a
    return []


def _mianownikowa(token: str, proper: bool = True):
    """Zwróć pierwszą analizę rzeczownika w MIANOWNIKU (głowa) albo None.

    Szuka mianownika po WSZYSTKICH wariantach wielkości liter, nie tylko w
    pierwszym niepustym (jak ``_analizy``): inaczej nazwisko-homograf „Klinik"
    (acc/gen dla „Klinika") przesłaniałby pospolite „klinika" (nom) i „Klinika"
    nie byłaby kandydatem na głowę."""
    for w in _proby(token, proper):
        for a in podaj(w):
            if a.przypadek == MIANOWNIK:
                return _meski_zamiast_nieodmiennego(a)
    return None


def _meski_zamiast_nieodmiennego(analiza):
    """„Redaktor”, „dyrektor” mają w SGJP też czytanie żeńskie, nieodmienne („pani
    redaktor”). Nazwa bez kontekstu jest męska: „nowy redaktor”, nie „nowa redaktor”.
    Wyrazy na „-a” (klinika, sędzia) zostają przy swojej pierwszej analizie."""
    if analiza.rodzaj != ŻEŃSKI or analiza.lemat.endswith("a"):
        return analiza
    for a in podaj(analiza.lemat):
        if (a.lemat, a.przypadek, a.liczba, a.rodzaj) == (
            analiza.lemat,
            MIANOWNIK,
            POJEDYNCZA,
            MĘSKI,
        ):
            return a
    return analiza


def _mianownikowa_w_liczbie(token: str, liczba: str, proper: bool = True):
    """Jak :func:`_mianownikowa`, ale wymaga mianownika w KONKRETNEJ liczbie.

    Do wykrywania głów skoordynowanych: dopełnienie dopełniaczowe („Matematyki")
    bywa homografem mianownika l.MNOGIEJ („matematyki" = nom pl od „matematyka"),
    a głowa to mianownik w liczbie frazy (zwykle l.poj.: „Klinika", „Zakład"). Bez
    filtra liczby dopełnienia byłyby brane za głowy i re-odmieniane."""
    for w in _proby(token, proper):
        for a in podaj(w):
            if a.przypadek == MIANOWNIK and a.liczba == liczba:
                return a
    return None


def _ma_czytanie_dopelniaczowe(token: str, proper: bool = True) -> bool:
    """Czy token ma rzeczownikowe czytanie w DOPEŁNIACZU?

    Dopełniacz to kanoniczny sygnał dopełnienia zależnego w nazwach instytucji
    („Instytut *czego?* Technologii", „Wydział *czego?* Matematyki"). Świadomie
    NIE zamrażamy na innych przypadkach (zwł. bierniku): homografy przymiotników
    pospolitych/odmiejscowych (polski→acc, Lubelski→voc) mają czytania nom/acc/
    voc i muszą się odmieniać jak przydawki, nie zamrażać. Wielkość liter działa
    naturalnie: „Instytut Polski" (Polska→dop. „Polski") zamraża, a „instytut
    polski" (przymiotnik) odmienia się.
    """
    return any(a.przypadek == DOPEŁNIACZ for a in _analizy(token, proper))


def _jest_przymiotnik(token: str) -> bool:
    """Czy token ma mianownikowe czytanie PRZYMIOTNIKOWE (leksykalnie, przez
    :func:`podaj_przymiotnik`)? Rozstrzyga homograf przymiotnik/rzeczownik przy
    wyborze głowy niezależnie od rodzaju: „Polski" → przymiotnik (demotuj z roli
    głowy), „Instytut" → nie (kandydat na głowę). Zastępuje kruchą heurystykę
    stringową, która myliła się na homografach rodzajowych (Polski↔Polska)."""
    return any(a.przypadek == MIANOWNIK for a in podaj_przymiotnik(token))


def _lemat_przydawki(token: str, rodzaj: str):
    """Lemat, jeśli token to mianownikowa przydawka zgodna z rodzajem głowy; inaczej
    None. Rozpoznanie przez :func:`podaj_przymiotnik` (regułowe, generate-and-test).

    Dopasowanie jest NIEZALEŻNE od docelowej liczby: token wejściowy jest zwykle w
    l.poj. (np. „Lekarski"), a do liczby docelowej odmieniamy dopiero potem —
    dawne porównanie po regeneracji w docelowej liczbie rozjeżdżało się dla l.mn.
    (regen l.mn. „Lekarskie" ≠ token l.poj. „Lekarski")."""
    rp = MĘSKI if rodzaj.startswith(MĘSKI) else rodzaj  # m1/m2/m3 -> publiczny "m"
    for a in podaj_przymiotnik(token):
        if a.przypadek == MIANOWNIK and a.rodzaj == rp:
            return a.lemat
    return None


def _zachowaj_wielkosc(wzor: str, forma: str) -> str:
    if wzor[:1].isupper():
        return forma[:1].upper() + forma[1:]
    return forma


def _jest_dopelnieniem(token: str) -> bool:
    """Czy token pisany małą literą to dopełnienie („Mapowanie *pola*”, „Źródło
    *danych*”), a nie głowa? Tak, gdy jako wyraz pospolity ma dopełniacz, a nie ma
    mianownika l.poj. — mianownik l.mn. („pola”) albo nazwisko („Danych”) to homograf.
    """
    if token != token.lower():
        return False
    analizy = podaj(token)
    return any(a.przypadek == DOPEŁNIACZ for a in analizy) and not any(
        a.przypadek == MIANOWNIK and a.liczba == POJEDYNCZA for a in analizy
    )


def _wybierz_glowe(tokeny, proper: bool = True):
    """(indeks, analiza) głowy. Preferuj kandydata NIE będącego leksykalnie
    przymiotnikiem (żeby „Polski Instytut" wziął Instytut, nie Polski)."""
    kandydaci = [
        (i, a)
        for i, t in enumerate(tokeny)
        if (a := _mianownikowa(t, proper)) and not (i > 0 and _jest_dopelnieniem(t))
    ]
    if not kandydaci:
        return None, None
    for i, a in kandydaci:
        if not _jest_przymiotnik(tokeny[i]):
            return i, a
    return kandydaci[0]


def _rodzaj_zgody(lemat: str, rodzaj: str) -> str:
    """Doprecyzuj żywotność rodzaju męskiego — biernik l.poj. od niej zależy.

    ``podaj`` zwraca rodzaj zgrubny (``MĘSKI``), a przymiotnik w bierniku męskim
    musi znać żywotność: żywotny → biernik = dopełniacz (``chuja jebanego``),
    nieżywotny → biernik = mianownik (``wydział lubelski``). Żywotność czytamy z
    form głowy (biernik = dopełniacz ⇒ żywotny → ``m2``, inaczej ``m3``). f/n bez
    zmian. (m1 vs m2 — męskoosobowość — nierozstrzygane; istotne tylko dla l.mn.)
    """
    if rodzaj != MĘSKI:
        return rodzaj
    if lemat.endswith("a"):
        return "m2"  # wydawca, poeta: osoby, choć biernik „wydawcę” ≠ dopełniacz „wydawcy”
    biernik = odmien(lemat, BIERNIK, POJEDYNCZA, default=None)
    if biernik is not None and biernik == odmien(lemat, DOPEŁNIACZ, POJEDYNCZA, default=None):
        return "m2"  # żywotny
    return "m3"  # nieżywotny


def odmien_fraze(fraza: str, przypadek: str, liczba: str = POJEDYNCZA, *, default=TEN_SAM_WYRAZ):
    """Odmień wielowyrazową nazwę własną instytucji do ``przypadek``/``liczba``.

    ``przypadek`` — stała przypadka (``DOPEŁNIACZ`` itd.).

    >>> from polish_inflection import DOPEŁNIACZ
    >>> odmien_fraze("Uniwersytet Lubelski", DOPEŁNIACZ)
    'Uniwersytetu Lubelskiego'
    >>> odmien_fraze("Instytut Technologii Stosowanej", DOPEŁNIACZ)
    'Instytutu Technologii Stosowanej'
    >>> odmien_fraze("Akademia Medyczna", DOPEŁNIACZ)
    'Akademii Medycznej'
    >>> odmien_fraze("dupa wołowa", DOPEŁNIACZ)   # mała litera = zwykłe rzeczowniki
    'dupy wołowej'
    """
    raw = fraza.split()
    if not raw:
        return fraza

    # Oddziel końcowe przecinki/średniki od rdzenia tokenu (koordynacja przecinkowa:
    # „Katedra, Zakład i Klinika ..."). Analizujemy/odmieniamy rdzeń, a interpunkcję
    # doklejamy z powrotem przy składaniu — inaczej „Katedra," nie byłaby głową.
    tokeny = [t.rstrip(",;") for t in raw]
    sufiksy = [t[len(rdzen) :] for t, rdzen in zip(raw, tokeny)]

    # Reguła wielkości liter: fraza w CAŁOŚCI małą literą ⇒ to NIE nazwa własna —
    # traktuj jak zwykłe rzeczowniki (bez gazeteera, bez kapitalizacji). Dopiero gdy
    # tak niczego nie rozpoznamy (żadnej głowy), schodzimy do trybu nazw własnych
    # („chyba że ich nie znajdziesz").
    proper = fraza != fraza.lower()
    if not proper:
        wynik = _odmien(tokeny, sufiksy, przypadek, liczba, proper=False)
        if wynik is not None:
            return wynik
        proper = True

    wynik = _odmien(tokeny, sufiksy, przypadek, liczba, proper=True)
    if wynik is None:
        return _rozwiaz_brak(fraza, default)
    return wynik


def rodzaj_frazy(fraza: str, *, default=None):
    """Rodzaj gramatyczny frazy, czyli jej głowy: ``MĘSKI``/``ŻEŃSKI``/``NIJAKI``.

    Do uzgadniania czasownika i imiesłowu z nazwą: „wydawca został dodany”,
    „jednostka została dodana”. Gdy głowy nie ma w słowniku albo stoi w liczbie
    mnogiej („Dane”), zwraca ``default``.

    >>> rodzaj_frazy("poziom wydawcy")
    'm'
    >>> rodzaj_frazy("Dyscyplina naukowa")
    'f'
    >>> rodzaj_frazy("źródło danych")
    'n'
    """
    tokeny = [t.rstrip(",;") for t in fraza.split()]
    # Kolejność trybów jak w ``odmien_fraze``.
    for proper in (False, True) if fraza == fraza.lower() else (True,):
        indeks, glowa = _wybierz_glowe(tokeny, proper)
        if glowa is None:
            continue
        if glowa.liczba != POJEDYNCZA:
            glowa = _mianownikowa_w_liczbie(tokeny[indeks], POJEDYNCZA, proper)
        return default if glowa is None else glowa.rodzaj
    return default


def _odmien(tokeny, sufiksy, przypadek: str, liczba: str, proper: bool):
    """Właściwa odmiana frazy w danym trybie (``proper``). ``None`` = brak głowy
    lub brak formy głowy (sygnał do fallbacku / obsługi ``default`` przez wrapper)."""
    head_idx, head_a = _wybierz_glowe(tokeny, proper)
    if head_idx is None:
        return None

    rodzaj = _rodzaj_zgody(head_a.lemat, head_a.rodzaj)
    forma_glowy = odmien(head_a.lemat, przypadek, liczba, default=None)
    if forma_glowy is None:
        return None

    wynik = list(tokeny)
    wynik[head_idx] = _zachowaj_wielkosc(tokeny[head_idx], forma_glowy)

    # Przydawki PRZED głową (np. „Wyższa Szkoła", „Katolicki Uniwersytet", „Polski
    # Instytut"). Zawsze przymiotnikowe — dopełnienie dopełniaczowe nie stoi przed
    # głową — więc przymiotnik ma pierwszeństwo NAWET przy homograficznym czytaniu
    # dopełniacza („Polski" = przym. polski / dop. Polska): odmieniamy jako przym.
    for i in range(head_idx):
        lemat = _lemat_przydawki(tokeny[i], rodzaj)
        if lemat:
            f = odmien_przymiotnik(lemat, przypadek, rodzaj, liczba, default=None)
            if f:
                wynik[i] = _zachowaj_wielkosc(tokeny[i], f)

    # Po głowie: odmieniaj przydawki ORAZ głowy skoordynowane spójnikiem („Katedra
    # i Zakład ...") aż do pierwszego dopełnienia dopełniaczowego / markera / nieznanego.
    rodzaj_biezacy = rodzaj  # przydawki zgadzają się z NAJBLIŻSZĄ (skoordynowaną) głową
    i = head_idx + 1
    while i < len(tokeny):
        tok = tokeny[i]
        low = tok.lower()
        if low in _SPOJNIKI:
            i += 1  # spójnik koordynujący — zostaw, szukaj kolejnej głowy/przydawki
            continue
        if _jest_dopelnieniem(tok):
            break  # „Źródło danych”: nie bierz nazwiska „Danych” za drugą głowę
        # Głowa skoordynowana (rzeczownik w MIANOWNIKU w liczbie frazy) sprawdzana
        # PRZED zamrożeniem: mianownik wygrywa nad homograficznym czytaniem dopełniacza
        # (nazwisko „Klinik" dla „Klinika"). Filtr liczby odcina dopełnienia będące
        # homografem mianownika l.mn. („Matematyki") — te mają zostać zamrożone.
        m = _mianownikowa_w_liczbie(tok, liczba, proper)
        if m is not None and not _jest_przymiotnik(tok):
            f = odmien(m.lemat, przypadek, liczba, default=None)
            if f is None:
                break
            wynik[i] = _zachowaj_wielkosc(tok, f)
            rodzaj_biezacy = _rodzaj_zgody(m.lemat, m.rodzaj)
            i += 1
            continue
        if low in _MARKERY or _ma_czytanie_dopelniaczowe(tok, proper):
            break  # dopełnienie dopełniaczowe / marker — zamroź ogon
        lemat = _lemat_przydawki(tok, rodzaj_biezacy)
        if not lemat:
            break
        f = odmien_przymiotnik(lemat, przypadek, rodzaj_biezacy, liczba, default=None)
        if not f:
            break
        wynik[i] = _zachowaj_wielkosc(tok, f)
        i += 1

    return " ".join(w + s for w, s in zip(wynik, sufiksy))
