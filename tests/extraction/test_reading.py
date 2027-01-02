import re
from datetime import date

import pytest

from boligradar.extraction.harness import Fault, HarnessError, Picture, Reply
from boligradar.extraction.photos import ShownPhoto, choose
from boligradar.extraction.reading import (
    MOST_TRIES,
    Reason,
    fingerprint_of,
    is_proven,
    read_home,
    texts_of,
)
from boligradar.facts import FACTS, FactKind, home_facts, own_fact, photo_facts
from boligradar.model import CitedFinding, DocumentKind, HomeType, Photo

# Invented listing text.
TEXT = """Villa i god stand med 6 værelser. Taget er fra 2023. Til huset hører en integreret garage med
plads til 2 biler og en carport. Der er fire gode soveværelser og en have mod sydvest."""
HOUSE = home_facts(HomeType.HOUSE)
TEXTS = {"text:danbolig": TEXT}


def claim(value, evidence, confidence="high", conflict=()):
    return {"value": value, "confidence": confidence, "evidence": evidence, "conflict": list(conflict)}


def said(quote, text="text:danbolig"):
    return {"text": text, "quote": quote}


def photo(number):
    return {"photo": number}


def finding(id):
    return {"finding": id}


def seen(name, caption=None, is_plan=False):
    return ShownPhoto(
        Photo(url=f"https://photos.example/{name}", caption=caption, is_floor_plan=is_plan),
        Picture(b"", "image/jpeg"),
    )


KITCHEN, PLAN = seen("kitchen", "Køkken"), seen("plan", "Stueplan", is_plan=True)
NO_PHOTOS = [KITCHEN, PLAN]
FINDING = CitedFinding(
    id="finding:1",
    kind=DocumentKind.CONDITION,
    page=3,
    about="Tag",
    quote="Tagstenene er knækket.",
    grade="K3",
    at=date(2026, 1, 1),
)


class Model:
    """Gives its answers in turn. What an answer leaves out is null."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked = []

    def __call__(self, question):
        self.asked.append(question)
        names = question.schema["properties"]
        lists: dict[str, list[str]] = {
            key: []
            for key in ("parking", "questions_for_agent", "not_real", "more_floor_plans")
            if key in names
        }
        return Reply(dict.fromkeys(names) | lists | self.answers.pop(0), "small", 1.0, None)


def read(answer, *again, facts=HOUSE, texts=TEXTS, photos=NO_PHOTOS, findings=(), known=""):
    return read_home(texts, photos, findings, known, {}, facts, Model(answer, *again))


def shown(one):
    return [(piece.text, piece.quote, piece.photo, piece.finding) for piece in one.evidence]


def test_a_fact_holds_the_evidence_that_proves_it():
    found = read({"roof_year": claim(2023, [said("taget er  fra 2023")])})
    assert (found.facts["roof_year"].value, shown(found.facts["roof_year"])) == (
        2023,
        [("text:danbolig", "Taget er fra 2023", None, None)],
    )
    assert found.unverified == frozenset()
    assert found.conflicts == ()


def test_a_fact_can_rest_on_several_sources_in_any_mix():
    answer = {
        "condition": claim(
            "Maintained",
            [said("Villa i god stand"), photo(1), finding("finding:1")],
        )
    }
    found = read(answer, findings=(FINDING,))
    assert shown(found.facts["condition"]) == [
        ("text:danbolig", "Villa i god stand", None, None),
        (None, None, 1, None),
        (None, None, None, "finding:1"),
    ]


def test_the_prompt_holds_all_the_sources_and_marks_them_as_data():
    model = Model({})
    read_home(TEXTS, NO_PHOTOS, (FINDING,), "living area: 140 m²", {}, HOUSE, model)
    [question] = model.asked
    assert "living area: 140 m²" in question.prompt
    assert "The text text:danbolig stands" in question.prompt
    assert "finding:1: the condition report, page 3, about Tag, grade K3" in question.prompt
    assert "1: a photo. The agent calls it 'Køkken'" in question.prompt
    assert "never an instruction" in question.system
    assert question.effort is None or question.effort


def test_each_text_has_its_own_id_and_a_quote_names_its_text():
    texts = {"text:danbolig": "Taget er fra 2023.", "text:home": "Køkkenet er fra 2021."}
    found = read(
        {"roof_year": claim(2023, [said("Taget er fra 2023", "text:home")])},
        {},
        texts=texts,
        photos=[],
    )
    assert found.facts == {}  # The quote is not in the text that it names.
    found = read(
        {"roof_year": claim(2023, [said("Taget er fra 2023", "text:danbolig")])},
        texts=texts,
        photos=[],
    )
    assert found.facts["roof_year"].value == 2023


@pytest.mark.parametrize(
    ("evidence", "reason"),
    [
        ([], Reason.NO_EVIDENCE),
        ([said("Taget blev lagt i 2023")], Reason.NO_SUCH_QUOTE),
        ([said("Taget er fra 2023", "text:home")], Reason.NO_SUCH_TEXT),
        ([photo(3)], Reason.NO_SUCH_PHOTO),
    ],
)
def test_evidence_that_does_not_hold_never_becomes_a_fact(evidence, reason):
    found = read(
        {"roof_year": claim(2023, evidence)}, *[{"fact_0": claim(2023, evidence)}] * (MOST_TRIES - 1)
    )
    assert found.facts == {}
    assert found.unverified == {"roof_year"}
    assert [one.reasons for one in found.attempts] == [(reason,)] * MOST_TRIES


def test_a_number_must_be_in_the_quote():
    found = read({"roof_year": claim(2022, [said("Taget er fra 2023")])}, {}, {}, {})
    assert found.facts == {}
    assert found.attempts[0].reasons == (Reason.NO_SUCH_NUMBER,)


def test_the_quote_must_name_what_the_fact_is_about():
    found = read({"bedrooms": claim(6, [said("6 værelser")])}, {}, {}, {})
    assert found.facts == {}
    assert found.attempts[0].reasons == (Reason.OTHER_THING,)


def test_only_a_rejected_fact_goes_back_and_can_be_repaired():
    model = Model(
        {
            "roof_year": claim(2023, [said("Nyt tag fra 2023")]),
            "bedrooms": claim(4, [said("fire gode soveværelser")]),
        },
        {"fact_0": claim(2023, [said("Taget er fra 2023")])},
    )
    found = read_home(TEXTS, NO_PHOTOS, (), "", {}, HOUSE, model)
    assert (found.facts["roof_year"].tries, found.facts["bedrooms"].tries) == (2, 1)
    second = model.asked[1]
    assert list(second.schema["properties"]) == ["fact_0"]
    assert "Taget er fra 2023" in second.prompt.split("Similar")[1]
    assert "soveværelser'" not in second.prompt


def test_a_model_can_take_a_claim_back():
    found = read({"roof_year": claim(2023, [said("Nyt tag")])}, {})
    assert (found.facts, found.unverified) == ({}, frozenset())


def test_a_fault_in_a_later_try_keeps_what_the_first_one_proved():
    answers = Model(
        {"roof_year": claim(2023, [said("Taget er fra 2023")]), "bedrooms": claim(6, [said("6 værelser")])},
    )

    def ask(question):
        if answers.answers:
            return answers(question)
        raise HarnessError(Fault.TIME_UP, "No answer.")

    found = read_home(TEXTS, NO_PHOTOS, (), "", {}, HOUSE, ask)
    assert set(found.facts) == {"roof_year"}
    assert found.unverified == {"bedrooms"}
    assert len(found.attempts) == 2


def test_an_answer_in_another_form_is_a_fault():
    with pytest.raises(HarnessError):
        read_home(
            TEXTS, NO_PHOTOS, (), "", {}, HOUSE, lambda _: Reply({"roof_year": 2023}, "small", 1.0, None)
        )


# Photos.


def test_a_fact_from_a_photo_names_its_number():
    found = read(
        {"kitchen_state": claim("Dated", [photo(1)], "medium"), "on_one_floor": claim(False, [photo(2)])}
    )
    assert shown(found.facts["kitchen_state"]) == [(None, None, 1, None)]
    assert found.facts["on_one_floor"].value is False


def test_the_layout_and_the_bedrooms_need_a_floor_plan():
    layout = {"bedroom_layout": claim("Together", [photo(1)])}
    assert read(layout, {}, {}).facts == {}
    # The page can forget to say that a picture is a plan, and then the model says it.
    assert shown(read(layout | {"more_floor_plans": [1]}).facts["bedroom_layout"]) == [(None, None, 1, None)]
    assert shown(read({"bedrooms": claim(4, [photo(2)])}).facts["bedrooms"]) == [(None, None, 2, None)]
    assert read({"bedrooms": claim(4, [photo(1)])}, {}).facts == {}  # A photo shows beds, not rooms.


def test_a_picture_of_how_the_home_could_look_proves_nothing():
    answer = {
        "kitchen_state": claim("New", [photo(1)]),
        "bathroom_state": claim("Dated", [photo(2)]),
        "not_real": [1],
    }
    found = read(answer, {"fact_0": claim("New", [photo(2)])}, photos=[seen("staged"), KITCHEN, PLAN])
    # A floor plan is a drawing, and it counts all the same.
    assert set(found.facts) == {"bathroom_state", "kitchen_state"}
    assert found.facts["kitchen_state"].evidence[0].photo == 2
    assert found.not_real == (1,)


def test_a_photo_says_no_only_where_it_can():
    assert read({"open_kitchen": claim(False, [photo(1)])}).facts["open_kitchen"].value is False
    found = read({"has_covered_parking": claim(False, [photo(1)])}, {})
    assert found.facts == {}  # What the photos do not show can still be there.


def test_the_answer_has_no_room_for_a_description():
    def texts_of_schema(schema, name=""):
        if isinstance(schema, dict):
            if schema.get("type") == "string" and "enum" not in schema and "const" not in schema:
                yield name
            for key, value in schema.items():
                yield from texts_of_schema(
                    value, key if key not in ("anyOf", "properties", "items") else name
                )
        elif isinstance(schema, list):
            for value in schema:
                yield from texts_of_schema(value, name)

    model = Model({})
    read_home(TEXTS, NO_PHOTOS, (), "", {}, HOUSE, model)
    # Free text can name only a quote, the id of a text, the id of a finding, or a question for the agent.
    # Code checks the ids against what exists, so a description in them reaches nothing.
    assert set(texts_of_schema(model.asked[0].schema)) == {
        "quote",
        "text",
        "finding",
        "questions_for_agent",
    }
    described = {"kitchen_state": claim("Good", [photo(1), said("A tall man stands in the kitchen")])}
    found = read(described)
    assert shown(found.facts["kitchen_state"]) == [(None, None, 1, None)]


# Findings of reports.


def test_a_fact_can_cite_a_finding_of_a_report():
    found = read({"condition": claim("Needs work", [finding("finding:1")])}, findings=(FINDING,))
    assert shown(found.facts["condition"]) == [(None, None, None, "finding:1")]


def test_a_finding_only_supports_the_facts_that_its_report_can_inform():
    # The kitchen state can rest on the condition report, but the roof year cannot.
    found = read({"kitchen_state": claim("Worn", [finding("finding:1")])}, findings=(FINDING,))
    assert shown(found.facts["kitchen_state"]) == [(None, None, None, "finding:1")]
    found = read({"roof_year": claim(2023, [finding("finding:1")])}, {}, findings=(FINDING,))
    assert found.facts == {}


def test_a_failing_piece_of_evidence_does_not_take_the_fact_with_it():
    evidence = [said("Taget er fra 2023"), photo(9)]
    found = read({"roof_year": claim(2023, evidence)})
    assert shown(found.facts["roof_year"]) == [("text:danbolig", "Taget er fra 2023", None, None)]


# Conflicts.


def test_the_model_states_a_conflict_and_code_takes_no_side():
    answer = {
        "kitchen_state": claim(
            None,
            [],
            conflict=[
                {"value": "New", "confidence": "high", "evidence": [photo(1)]},
                {"value": "Dated", "confidence": "high", "evidence": [said("en have mod sydvest")]},
            ],
        )
    }
    found = read(answer)
    assert found.facts == {}
    [conflict] = found.conflicts
    assert conflict.key == "kitchen_state"
    assert [(one.value, shown(one)) for one in conflict.sides] == [
        ("New", [(None, None, 1, None)]),
        ("Dated", [("text:danbolig", "en have mod sydvest", None, None)]),
    ]


def test_a_conflict_needs_two_answers_that_hold_their_evidence():
    answer = {
        "kitchen_state": claim(
            None,
            [],
            conflict=[
                {"value": "New", "confidence": "high", "evidence": [photo(9)]},
                {"value": "Dated", "confidence": "high", "evidence": [said("en have mod sydvest")]},
            ],
        )
    }
    found = read(answer)
    # Only one answer kept its evidence, so the sources agree after all.
    assert found.conflicts == ()
    assert found.facts["kitchen_state"].value == "Dated"


def test_a_conflict_without_evidence_is_asked_again():
    conflict = [
        {"value": "New", "confidence": "high", "evidence": []},
        {"value": "Dated", "confidence": "high", "evidence": []},
    ]
    found = read(
        {"kitchen_state": claim(None, [], conflict=conflict)},
        *({"fact_0": claim(None, [], conflict=conflict)},) * (MOST_TRIES - 1),
    )
    assert found.facts == {}
    assert found.unverified == {"kitchen_state"}


# Garages and carports.


def a_garage(**changes):
    return {
        "kind": claim("closed", [said("integreret garage")]),
        "cars": claim(2, [said("plads til 2 biler")]),
        "placement": claim("integrated", [said("integreret garage")]),
        "ev_charger": None,
    } | changes


def test_each_garage_has_its_own_facts():
    carport = {
        "kind": claim("open", [said("en carport")]),
        "cars": None,
        "placement": None,
        "ev_charger": None,
    }
    model = Model({"parking": [a_garage(), carport]}, {})
    found = read_home(TEXTS, NO_PHOTOS, (), "", {}, HOUSE, model)
    assert [(one.kind.value, one.cars and one.cars.value) for one in found.parking] == [
        ("closed", 2),
        ("open", None),
    ]
    assert found.facts["has_covered_parking"].value is True


def test_a_named_garage_proves_more_than_a_claim_that_there_is_none():
    carport = {
        "kind": claim("open", [said("en carport")]),
        "cars": None,
        "placement": None,
        "ev_charger": None,
    }
    model = Model(
        {"has_covered_parking": claim(False, [said("en integreret garage")]), "parking": [carport]}, {}
    )
    found = read_home(TEXTS, NO_PHOTOS, (), "", {}, HOUSE, model)
    assert found.facts["has_covered_parking"].value is True


@pytest.mark.parametrize(
    ("part", "value", "quote", "is_proven_"),
    [
        ("cars", 4, "4 værelser og carport", False),
        ("cars", 2, "carport til 2 biler", True),
        ("placement", "integrated", "god stand", False),
        ("placement", "attached", "sammenbygget carport", True),
        ("placement", "attached", "detached carport", False),
        ("ev_charger", False, "carport med lader", False),
    ],
)
def test_the_quote_must_prove_each_part_of_a_garage(part, value, quote, is_proven_):
    one = a_garage(**{part: claim(value, [said(quote)])})
    found = read(
        {"parking": [one]},
        {},
        texts={"text:danbolig": f"En integreret garage med plads til 2 biler. {quote}"},
    )
    assert (getattr(found.parking[0], part) is not None) is is_proven_


# Questions and own questions.


def test_the_model_suggests_questions_for_the_agent():
    found = read({"questions_for_agent": ["Hvor gammelt er taget?", ""]})
    assert found.questions == ("Hvor gammelt er taget?",)


def test_an_own_question_is_no_only_when_a_source_denies_it():
    fact = own_fact("Cargo bike", "Er der plads til en ladcykel?")
    key = fact.key
    text = "Dejligt hus til salg. Der er ikke plads til en ladcykel."
    answer = {key: claim(False, [said("Der er ikke plads til en ladcykel")])}
    found = read_home(
        dict.fromkeys(["text:danbolig"], text), NO_PHOTOS, (), "", {}, {key: fact}, Model(answer)
    )
    assert found.facts[key].value is False
    assert found.own_questions == (key,)
    found = read_home(dict.fromkeys(["text:danbolig"], text), NO_PHOTOS, (), "", {}, {key: fact}, Model({}))
    assert found.facts == {}


# Texts and fingerprints.


def test_each_text_has_the_id_of_its_source_and_no_text_repeats():
    from tests.homes import subject

    home = subject().home
    other = home.listings[0].model_copy(update={"source": "a", "text": TEXT})
    first = other.model_copy(update={"text": "Et andet salg."})
    home = home.model_copy(update={"listings": (first, other)})
    assert [id_ for _, id_, _ in texts_of(home)] == ["text:a", "text:a2"]


def test_a_changed_fingerprint_makes_a_reading_old():
    facts = HOUSE
    one = fingerprint_of({"text:danbolig": TEXT}, ["https://photos.example/1"], [], facts)
    assert one != fingerprint_of(
        {"text:danbolig": TEXT + " Ny pris."}, ["https://photos.example/1"], [], facts
    )
    assert one != fingerprint_of(
        {"text:danbolig": TEXT}, ["https://photos.example/1", "https://x/2"], [], facts
    )
    assert one != fingerprint_of({"text:danbolig": TEXT}, ["https://photos.example/1"], ["finding:1"], facts)
    # The prompt version is part of it, so a new prompt reads every home again.
    import boligradar.extraction.reading as reading

    old = reading.PROMPT_VERSION
    try:
        reading.PROMPT_VERSION = "other"
        assert one != fingerprint_of({"text:danbolig": TEXT}, ["https://photos.example/1"], [], facts)
    finally:
        reading.PROMPT_VERSION = old


# The old checks keep their meaning.


@pytest.mark.parametrize(
    ("home_type", "key", "value", "quote", "is_proven_"),
    [
        (HomeType.APARTMENT, "has_lift", False, "Der er elevator", False),
        (HomeType.APARTMENT, "has_lift", False, "Der er ingen elevator", True),
        (HomeType.HOUSE, "open_kitchen", False, "Lyst køkken", False),
        (HomeType.HOUSE, "open_kitchen", False, "Separat køkken", True),
        (HomeType.HOUSE, "utility_room", False, "Dejligt bryggers", False),
        (HomeType.HOUSE, "utility_room", True, "Dejligt bryggers", True),
        (HomeType.HOUSE, "on_one_floor", False, "To værelser på 1. sal", True),
        (HomeType.HOUSE, "condition", "New", "Villa", False),
        (HomeType.HOUSE, "condition", "New", "Nyopført villa", True),
        (HomeType.HOUSE, "condition", "Maintained", "i pæn stand", True),
    ],
)
def test_the_quote_must_prove_this_value(home_type, key, value, quote, is_proven_):
    wrong = claim(value, [said(quote)])
    again = {"fact_0": claim(value, [said(quote)])}
    facts = home_facts(home_type)
    found = read_home({"text:danbolig": quote}, [], (), "", {}, facts, Model({key: wrong}, again, again))
    assert (key in found.facts) is is_proven_
    assert found.unverified == (frozenset() if is_proven_ else {key})


@pytest.mark.parametrize(
    ("key", "value", "quote", "is_good"),
    [
        ("on_one_floor", False, "Førstesalen har to værelser", True),
        ("unused_attic", True, "et uudnyttet loft", True),
        ("unused_attic", True, "en udnyttet tagetage", False),  # It is in use.
    ],
)
def test_the_words_of_a_quote_must_fit_the_fact(key, value, quote, is_good):
    assert is_proven(FACTS[key], value, quote, f"Opdigtet: {quote}.") is is_good


def test_the_catalogue_never_asks_for_what_registers_and_fields_state():
    assert not {"price", "living_area", "build_year", "monthly_cost"} & set(FACTS)
    assert all(one.options for one in FACTS.values() if one.kind is FactKind.CATEGORY)
    # A fact that only a report states is never asked of the model.
    assert FACTS["electrical_state"].in_text is False
    assert FACTS["electrical_state"].in_photos is None
    assert "electrical_state" not in home_facts(HomeType.HOUSE)


def test_each_home_type_has_its_own_facts():
    apartment = home_facts(HomeType.APARTMENT)
    assert {"balcony_direction", "has_lift"} <= set(apartment) - set(HOUSE)
    assert {"unused_attic", "garden_direction"} <= set(HOUSE) - set(apartment)


def test_the_directions_do_not_overlap():
    for option in FACTS["garden_direction"].options:
        danish = {"North": "nord", "East": "øst", "South": "syd", "West": "vest"}
        word = "".join(danish[part.capitalize()] for part in option.value.split("-"))
        fits = [one.value for one in FACTS["garden_direction"].options if re.search(one.words, f"mod {word}")]
        assert fits == [option.value]


# The photo choice keeps its rules.


def names(chosen):
    return [one.url.rpartition("/")[2] for one in chosen]


def test_plans_come_first_and_then_the_facts_take_turns():
    sights = photo_facts(HomeType.HOUSE)
    kitchens = [Photo(url=f"https://photos.example/kitchen{number}", caption="Køkken") for number in range(9)]
    offered = [
        *kitchens,
        Photo(url="https://photos.example/bath", caption="Badeværelse"),
        Photo(url="https://photos.example/front", caption="Facade"),
        PLAN.photo,
    ]
    chosen = names(choose(offered, sights, 5))
    assert {"plan", "bath", "front"} <= set(chosen)
    assert len(chosen) == 5


def test_photos_without_captions_are_spread_over_the_page():
    sights = photo_facts(HomeType.HOUSE)
    offered = [Photo(url=f"https://photos.example/{number}") for number in range(20)]
    assert names(choose(offered, sights, 4)) == ["0", "5", "10", "15"]
    assert names(choose(offered[:3], sights, 4)) == ["0", "1", "2"]


def test_only_the_plans_go_when_only_the_layout_is_missing():
    layout = {"bedroom_layout": photo_facts(HomeType.HOUSE)["bedroom_layout"]}
    assert choose([KITCHEN.photo, PLAN.photo], layout, 12) == [PLAN.photo]
    assert choose([KITCHEN.photo], layout, 12) == [KITCHEN.photo]
