import pytest

from boligradar.registers.street_address import StreetAddress


def parse(text):
    return StreetAddress.parse(text, "8000")


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("Prøvevej 4", ("Prøvevej", "4", "", "", "")),
        ("Prøvevej 4A", ("Prøvevej", "4", "A", "", "")),
        ("Prøvevej 4 b", ("Prøvevej", "4", "B", "", "")),
        ("Prøvevej 4, 1. tv", ("Prøvevej", "4", "", "1", "tv")),
        ("Prøvevej 4 A, st. th.", ("Prøvevej", "4", "A", "st", "th")),
        ("Prøvevej 4, 2., 12", ("Prøvevej", "4", "", "2", "12")),
        ("Prøvevej 4, Prøveby", ("Prøvevej", "4", "", "", "")),
        ("10. Februar Vej 3", ("10. Februar Vej", "3", "", "", "")),
    ],
)
def test_takes_an_address_apart(text, parts):
    assert parse(text)[:5] == parts


@pytest.mark.parametrize("text", ["Prøvevej", "Prøvevej 12-14", "Prøvevej 4, matr. 7", "", "12 14"])
def test_a_text_that_is_not_one_address_has_no_parts(text):
    assert parse(text) is None


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("H.C. Prøves Allé 4", "H C Prøves Alle 4"),
        ("Sankt Prøves Gade 4", "Skt. Prøves Gade 4"),
        ("Aaprøvevej 4", "Åprøvevej 4"),
        ("Gl. Prøvevej 4 a", "Gammel Prøvevej 4A"),
    ],
)
def test_the_same_street_can_be_written_in_two_ways(one, other):
    assert parse(one).is_same_as(parse(other))


@pytest.mark.parametrize(
    "other", ["Prøvevej 5", "Prøvevej 4 A", "Prøvevej 4, 1.", "Prøvevejen 4", "Prævevej 4", "Prøve Parkvej 4"]
)
def test_a_neighbour_is_another_address(other):
    assert not parse("Prøvevej 4").is_same_as(parse(other))


def test_the_same_street_in_another_town_is_another_address():
    assert not parse("Prøvevej 4").is_same_as(StreetAddress.parse("Prøvevej 4", "9000"))


@pytest.mark.parametrize(
    ("other", "may_be"),
    [
        ("Prøvevej 7", True),
        ("Prøvevej 7A", True),
        ("Prøvevej 7, st.", True),
        ("Prøvevej 8", False),
        ("Prøvegade 7", False),
    ],
)
def test_an_address_that_says_less_may_be_the_same(other, may_be):
    one, two = parse("Prøvevej 7"), parse(other)
    assert (one.may_be(two), two.may_be(one)) == (may_be, may_be)


def test_two_floors_are_never_the_same():
    assert not parse("Prøvevej 7, 1. th").may_be(parse("Prøvevej 7, 2."))
