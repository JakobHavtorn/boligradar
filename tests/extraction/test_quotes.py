import pytest

from boligradar.extraction.quotes import closest_passages, find_quote, holds_number

# Invented listing text.
TEXT = """Villa fra 1934 i god stand. Taget er udskiftet i 2023, og køkkenet er fra 2019.
Til huset hører en garage med plads til 2 biler – og en åben carport."""


def test_a_quote_counts_when_only_its_style_differs():
    assert find_quote("TAGET  er\nudskiftet", TEXT) == "Taget er udskiftet"
    quoted = TEXT.replace("2 biler", "“2 biler”")
    assert find_quote('til "2 biler" - og', quoted) == "til “2 biler” – og"
    assert find_quote("kø\u00adkkenet", TEXT) == "køkkenet"
    assert find_quote("a\u030aben carport", TEXT) == "åben carport"


def test_other_words_do_not_count():
    assert find_quote("Taget blev udskiftet i 2023", TEXT) is None
    assert find_quote("2 biler", "plads til 12 biler") is None
    assert find_quote(" ", TEXT) is None


def test_the_closest_passages_are_copied_from_the_source():
    passages = closest_passages("Taget blev udskiftet i 2023", TEXT)
    assert "udskiftet i 2023" in passages[0].text
    assert all(one.text in TEXT for one in passages)
    assert closest_passages("en lang sætning med mange ord", "kort")[0].text == "kort"
    assert closest_passages("tekst", "") == []


@pytest.mark.parametrize(
    ("quote", "number", "holds"),
    [
        ("fire gode soveværelser", 4, True),
        ("4 soveværelser", 4, True),
        ("ét soveværelse", 1, True),
        ("14 soveværelser", 4, False),
        ("Fireværelses", 4, False),
        ("fra 2019", 2019, True),
        ("fra 2019-2020", 2020, True),
        ("4,5 meter", 4, False),
        ("mange værelser", 4, False),
        ("soveværelser på 40 m²", 2, False),
        ("et stort soveværelse", 1, True),
        ("en stor villa med 4 soveværelser", 1, False),
        ("en af soveværelserne", 1, False),
        ("1 soveværelse", 1, True),
    ],
)
def test_a_number_must_stand_in_its_quote(quote, number, holds):
    assert holds_number(quote, number, "sove") is holds
