import pytest
from tests.homes import subject

from boligradar.costs.association import association_remarks, loan_quotes
from boligradar.model import HomeType, in_english


def remarks(**home):
    return association_remarks(subject(home_type=HomeType.APARTMENT, **home).home)


def test_a_house_has_no_remarks_about_an_association():
    assert association_remarks(subject(owner_cost=2_000).home) == []


@pytest.mark.parametrize(
    ("fee", "words"),
    [
        (None, "does not state the fee on its own"),
        (1_500, "do not add the fee a second time"),
        (3_000, "higher than the owner cost"),
    ],
)
def test_the_fee_is_never_added_or_left_out_without_a_word(fee, words):
    remark, _ = remarks(owner_cost=2_000, association_fee=fee)
    assert "By law the owner cost includes it" in in_english(remark.text)
    assert words in in_english(remark.text)


def test_a_loan_that_nobody_mentions_is_not_known_and_not_none():
    _, remark = remarks(owner_cost=2_000)
    assert in_english(remark.text).startswith("Not known.")
    assert remark.quotes == ()


@pytest.mark.parametrize(
    "sentence",
    [
        "Ejerforeningen har et fælleslån på 2 mio. kr.",
        "Lejlighedens andel af FÆLLESGÆLD er 45.000 kr.",
        "Foreningens lån er afdraget i 2030.",
        "Der er intet fælleslån.",
    ],
)
def test_the_listing_is_quoted_when_it_writes_about_a_loan(sentence):
    assert loan_quotes([f"Dejlig altan. {sentence} God udsigt."]) == (sentence,)


@pytest.mark.parametrize(
    "text",
    [
        "Beregn dit boliglån her.",
        "Ejerforeningen har en fælles have. Du kan låne en cykel.",
        "Ejerforeningen er velholdt. Lånet hos banken aftaler du selv.",
        "Haveforeningen ligger tæt på.",
    ],
)
def test_other_loans_and_associations_are_not_quoted(text):
    assert loan_quotes([text]) == ()


def test_quotes_are_few_short_and_never_repeated():
    long = f"Ejerforeningen har et fælleslån {'og mere ' * 60}"
    texts = [f"{long}\nEt fælleslån. A.", "Et fælleslån. To fælleslån. Tre fælleslån."]
    quotes = loan_quotes(texts)
    assert quotes[1:] == ("Et fælleslån.", "To fælleslån.")
    assert len(quotes[0]) <= 301
