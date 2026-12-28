import json

import pytest

from boligradar.extraction.harness import HarnessError, Picture, Reply
from boligradar.extraction.photos import ShownPhoto, choose, look_at_photos
from boligradar.facts import FACTS as ALL
from boligradar.facts import own_fact, photo_facts
from boligradar.model import HomeType, Photo

SIGHTS = photo_facts(HomeType.HOUSE)
FACTS = {key: ALL[key] for key in SIGHTS}


def photo(name, caption=None, is_plan=False):
    return Photo(url=f"https://photos.example/{name}", caption=caption, is_floor_plan=is_plan)


KITCHEN, PLAN = photo("kitchen", "Køkken"), photo("plan", "Stueplan", True)


def look(answer, facts=FACTS, shown=(KITCHEN, PLAN)):
    asked = []

    def ask(question):
        asked.append(question)
        empty: dict[str, object] = dict.fromkeys(facts) | {"more_floor_plans": [], "not_real": []}
        return Reply(empty | answer, "small", 1.0, None)

    pictures = [ShownPhoto(one, Picture(b"", "image/jpeg")) for one in shown]
    found = look_at_photos(pictures, "type: house", facts, ask)
    return {key: (one.value, one.photo) for key, one in found.items()}, asked[0]


def claim(value, number):
    return {"value": value, "photo": number, "confidence": "medium"}


def test_a_fact_names_its_photo():
    found, question = look({"kitchen_state": claim("Dated", 1), "on_one_floor": claim(False, 2)})
    assert found == {"kitchen_state": ("Dated", KITCHEN), "on_one_floor": (False, PLAN)}
    assert "1: a photo. The agent calls it 'Køkken'\n2: a floor plan" in question.prompt
    assert len(question.pictures) == 2


def test_the_layout_needs_a_floor_plan():
    layout = {"bedroom_layout": claim("Together", 1)}
    assert look(layout)[0] == {}
    # The page can forget to say that a picture is a plan, and then the model says it.
    assert look(layout | {"more_floor_plans": [1]})[0] == {"bedroom_layout": ("Together", KITCHEN)}


def test_a_picture_of_how_the_home_could_look_proves_nothing():
    other = photo("other")
    answer = {
        "kitchen_state": claim("New", 1),
        "bathroom_state": claim("Dated", 2),
        "on_one_floor": claim(True, 3),
        "not_real": [1, 3],
    }
    found, question = look(answer, shown=(photo("staged"), other, PLAN))
    # A floor plan is a drawing, and it counts all the same.
    assert found == {"bathroom_state": ("Dated", other), "on_one_floor": (True, PLAN)}
    assert "visualisering" in question.system


@pytest.mark.parametrize(
    ("caption", "goes"),
    [
        ("Visualisering af køkken", False),
        ("Køkken, illustration", False),
        ("Eksempel på indretning", False),
        ("AI-genereret billede", False),
        ("Virtuelt møbleret stue", False),
        ("Virtuel fremvisning", True),
        ("Køkken i hvid", True),
        (None, True),
    ],
)
def test_a_caption_can_say_that_a_picture_is_not_real(caption, goes):
    one = photo("one", caption)
    assert (choose([one, PLAN], SIGHTS, 5) == [one, PLAN]) is goes
    # Also an illustrated floor plan is a floor plan.
    assert choose([photo("plan", caption, True)], SIGHTS, 5) != []


@pytest.mark.parametrize(
    "answer",
    [
        {"kitchen_state": claim("Dated", 3)},  # There is no such photo.
        {"kitchen_state": claim("Lovely", 1)},
        {"has_covered_parking": claim(False, 1)},  # What the photos do not show can still be there.
        {"kitchen_state": claim("Dated", 1) | {"note": "A woman cooks."}},
    ],
)
def test_an_answer_that_does_not_fit_is_refused(answer):
    with pytest.raises(HarnessError):
        look(answer)


def test_a_question_of_the_household_gets_only_a_yes():
    own = own_fact("Fireplace", "Is there a fireplace?")
    found, question = look({own.key: claim(True, 1)}, {own.key: own})
    assert found == {own.key: (True, KITCHEN)}
    assert "Is there a fireplace?" in json.dumps(question.schema)


def test_the_answer_has_no_room_for_a_description():
    def texts(schema):
        if isinstance(schema, dict):
            if schema.get("type") == "string" and "enum" not in schema and "const" not in schema:
                yield schema
            for value in schema.values():
                yield from texts(value)
        elif isinstance(schema, list):
            for value in schema:
                yield from texts(value)

    assert list(texts(look({})[1].schema)) == []


def names(chosen):
    return [one.url.rpartition("/")[2] for one in chosen]


def test_plans_come_first_and_then_the_facts_take_turns():
    kitchens = [photo(f"kitchen{number}", "Køkken") for number in range(9)]
    offered = [*kitchens, photo("bath", "Badeværelse"), photo("front", "Facade"), PLAN]
    chosen = names(choose(offered, SIGHTS, 5))
    assert {"plan", "bath", "front"} <= set(chosen)
    assert len(chosen) == 5


def test_photos_without_captions_are_spread_over_the_page():
    offered = [photo(str(number)) for number in range(20)]
    assert names(choose(offered, SIGHTS, 4)) == ["0", "5", "10", "15"]
    assert names(choose(offered[:3], SIGHTS, 4)) == ["0", "1", "2"]


def test_only_the_plans_go_when_only_the_layout_is_missing():
    layout = {"bedroom_layout": SIGHTS["bedroom_layout"]}
    assert choose([KITCHEN, PLAN], layout, 12) == [PLAN]
    assert choose([KITCHEN], layout, 12) == [KITCHEN]
