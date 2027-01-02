import json
from datetime import date
from decimal import Decimal

import pytest

from boligradar.extraction.answering import (
    PICTURES,
    Doubt,
    Earlier,
    Evidence,
    Form,
    Part,
    QuestionForAgent,
    homes_question_about,
    question_about,
    read_answer,
    read_draft,
    said,
)
from boligradar.extraction.harness import HarnessError, ToolServer
from boligradar.facts import text_facts
from boligradar.model import HomeType, Language, Photo

EVIDENCE = Evidence(
    "What if we put in 200,000 kr. more?",
    {"danbolig": "Taget er fra 2015. Haven er stor.", "home": "Der er 12 m til skoven."},
    text_facts(HomeType.HOUSE),
    {"costs", "listing_texts"},
    {Decimal(16_450)},
)


def check(text, quote=None, tool="costs", fact=None):
    answer = {
        "parts": [{"text": text, "quote": quote, "tool": tool, "fact": fact}],
        "question_for_agent": None,
    }
    [part] = read_answer(answer, EVIDENCE).parts
    return part


def test_a_quote_shows_as_it_stands_in_its_listing():
    part = check("The roof is from 2015.", "taget er  fra 2015", "listing_texts")
    assert (part.quote, part.source, part.doubts) == ("Taget er fra 2015", "danbolig", ())


def test_a_quote_that_nobody_wrote_never_shows():
    part = check("The roof is from 2016.", "Taget er fra 2016", "listing_texts")
    assert (part.quote, part.numbers) == (None, ("2016",))
    assert part.doubts == (Doubt.NO_SUCH_QUOTE, Doubt.UNKNOWN_NUMBER)


def test_numbers_come_from_a_tool_or_from_the_user():
    assert check("With 200,000 kr. more, it is 16,450 kr. a month.").doubts == ()
    part = check("You save 700 kr. a month.")
    assert (part.doubts, part.numbers) == ((Doubt.UNKNOWN_NUMBER,), ("700",))


def test_a_part_must_rest_on_something_that_the_model_looked_up():
    assert check("It is a fine home.", tool="registers").doubts == (Doubt.NO_BASIS,)
    assert check("It is a fine home.", tool=None).doubts == (Doubt.NO_BASIS,)


def test_what_the_assistant_says_about_itself_needs_no_source():
    def doubts(text, **more):
        part = {"text": text, "quote": None, "tool": None, "about_assistant": True}
        return read_answer({"parts": [part | more]}, many()).parts[0].doubts

    assert doubts("I can compare prices and gardens.") == ()
    # What looks like a statement about a home is one, whatever the model calls it.
    assert doubts("I know 23 homes.") == (Doubt.NO_BASIS,)
    assert doubts("Prøvevej 7 has a fine garden.") == (Doubt.NO_BASIS,)
    assert doubts("It has a fine garden.", homes=[7]) == (Doubt.NO_BASIS,)
    assert doubts("I looked it up.", about_assistant=False) == (Doubt.NO_BASIS,)


def test_an_answer_is_one_text_with_headings_and_lists():
    forms = [
        ("Yes.", "paragraph"),
        ("It is new.", "sentence"),
        ("The rest", "heading"),
        ("Roof: old.", "item"),
    ]
    parts = [{"form": form, "text": text, "quote": None, "tool": "costs"} for text, form in forms]
    assert said(read_answer({"parts": parts}, EVIDENCE).parts) == "Yes. It is new.\nThe rest\n- Roof: old."


def test_a_heading_needs_no_source_but_a_statement_does():
    def check(text):
        part = {"form": "heading", "text": text, "quote": None, "tool": None}
        [heading] = read_answer({"parts": [part]}, EVIDENCE).parts
        return heading.form, heading.doubts

    assert check("What we do not know") == (Form.HEADING, ())
    assert check("Homes under 999 kr") == (Form.HEADING, (Doubt.UNKNOWN_NUMBER,))
    assert check("The roof is as good as new.") == (Form.PARAGRAPH, (Doubt.NO_BASIS,))


def test_a_draft_gives_the_parts_that_are_complete():
    parts = [{"text": f"Part {name}", "quote": None, "tool": "costs", "fact": None} for name in "ab"]
    whole = json.dumps({"parts": parts, "question_for_agent": None})
    counts = [len(read_draft(whole[:end], EVIDENCE)) for end in range(len(whole) + 1)]
    assert counts == sorted(counts)
    assert set(counts) == {0, 1, 2}
    assert all(part.text in ("Part a", "Part b") for part in read_draft(whole[:-3], EVIDENCE))


def test_an_answer_in_another_form_is_a_fault():
    with pytest.raises(HarnessError):
        read_answer({"parts": "yes"}, EVIDENCE)


def test_the_model_can_only_name_tools_that_exist():
    question = question_about(
        "How old is it?", ToolServer("x", ("run",), ("home", "costs")), date(2026, 12, 28)
    )
    names = question.schema["$defs"]["_Part"]["properties"]["tool"]["anyOf"][0]["enum"]
    assert names == ["home", "costs"]
    assert "28 December 2026" in question.prompt


def test_a_part_can_prove_a_fact_that_the_user_can_save():
    def fact(key, value, quote="Taget er fra 2015"):
        return check("From 2015.", quote, "listing_texts", {"key": key, "value": value}).fact

    proven = fact("roof_year", 2015)
    assert (proven.key, proven.value) == ("roof_year", 2015)
    assert fact("roof_year", 2016) is None  # The quote has another year.
    assert fact("kitchen_year", 2015) is None  # The quote is about the roof.
    assert fact("roof_year", True) is None
    assert fact("has_lift", True) is None  # A house has no such fact.
    assert fact("roof_year", 2015, "Taget er nyt") is None


def test_the_model_gets_the_conversation_and_the_facts():
    tools = ToolServer("x", ("run",), ("home",))
    before = [Earlier("How old is it?", "It is from 1965.")]
    prompt = question_about("And the roof?", tools, date(2026, 1, 1), EVIDENCE.facts, before).prompt
    assert prompt.index("How old is it?") < prompt.index("from 1965") < prompt.index("And the roof?")
    assert "- roof_year: Roof replaced. a year" in prompt


def many():
    """What the tools say about two homes of a search."""
    evidence = Evidence("Which three have the best garden?")
    homes = [
        {"id": 7, "address": "Prøvevej 7, 8000 Aarhus C", "values": {"plot_size": 812}},
        {"id": 9, "address": "Prøvevej 9, 8000 Aarhus C", "values": {"plot_size": 455}},
    ]
    found = {"pass_your_limits": 23, "remarks": ["Garden: known for 2 of 23 homes."], "homes": homes}
    evidence.add("find_homes", json.dumps(found))
    evidence.add("find_homes", json.dumps(found))
    texts = [
        {"id": 7, "address": "Prøvevej 7, 8000 Aarhus C", "texts": {"danbolig": "Haven er fra 1987."}},
        {"id": 9, "address": "Prøvevej 9, 8000 Aarhus C", "texts": {"danbolig": "Der er en gynge."}},
    ]
    evidence.add("listing_texts", json.dumps({"homes": texts}))
    return evidence


def check_many(text, homes, quote=None):
    part = {"text": text, "quote": quote, "tool": "find_homes", "homes": homes}
    [checked] = read_answer({"parts": [part]}, many()).parts
    return checked


def test_a_part_names_only_homes_that_a_tool_returned():
    assert many().remarks == ["Garden: known for 2 of 23 homes."]
    part = check_many("Both are good.", [7, 8, 7])
    assert ([one.address for one in part.homes], part.doubts) == (
        ["Prøvevej 7, 8000 Aarhus C"],
        (Doubt.NO_SUCH_HOME,),
    )


def test_a_number_and_a_quote_belong_to_their_own_home():
    assert check_many("The plot at Prøvevej 7 is 812 m².", [7]).doubts == ()
    assert check_many("The plot at Prøvevej 9 is 812 m².", [9]).numbers == ("812",)
    assert check_many("Of 23 homes, the largest plot is 812 m².", []).doubts == ()
    part = check_many("It has a swing.", [7, 9], "Der er en gynge")
    assert (part.source, part.quoted_home, part.doubts) == ("danbolig", 9, ())
    assert check_many("It has a swing.", [7], "Der er en gynge").doubts == (Doubt.NO_SUCH_QUOTE,)
    assert check_many("The garden is from 1987.", [7]).numbers == ("1987",)


def test_the_cells_of_a_comparison_are_checked_like_a_text():
    def check(*rows: list[str]) -> Part:
        comparison = {"columns": ["Plot", "This home"], "rows": rows}
        part = {"text": "Beside each other.", "quote": None, "tool": "find_homes", "comparison": comparison}
        return read_answer({"parts": [part]}, many()).parts[0]

    good = check(["Area", "812 m²"], ["Another", "-455 m²"])
    assert good.comparison
    assert good.doubts == ()
    assert "Area | 812 m²" in good.said
    assert check(["Area", "812 m²"], ["Guess", "999 m²"]).numbers == ("999",)
    assert check(["Area"]).comparison is None


def test_at_most_three_questions_follow():
    asked = ["Why?", " ", "Why?", "When?", "Where?", "Who?"]
    assert read_answer({"parts": [], "follow_ups": asked}, EVIDENCE).follow_ups == ("Why?", "When?", "Where?")


def test_a_table_has_only_values_that_a_tool_gave():
    def check(homes, fields) -> Part:
        table = {"homes": homes, "fields": fields}
        rest: dict[str, object] = {"quote": None, "tool": "find_homes", "homes": []}
        evidence = many()
        evidence.homes[9].fields["roof_year"] = None
        return read_answer({"parts": [{"text": "Two plots.", "table": table} | rest]}, evidence).parts[0]

    part = check([9, 7], ["plot_size", "roof_year", "invented"])
    assert part.table
    assert part.table.fields == ("plot_size", "roof_year")
    assert [(row.home.id, row.values) for row in part.table.rows] == [(9, (455, None)), (7, (812, None))]
    assert "Prøvevej 9" in part.said
    assert part.doubts == ()
    assert check([7, 9, 8], ["plot_size"]).doubts == (Doubt.NO_SUCH_HOME,)
    assert check([7], ["plot_size"]).table is None
    assert check([7, 9], ["invented"]).table is None


def test_a_home_that_the_text_names_counts_too():
    assert check_many("It has 455 m², and Prøvevej 7 has 812 m².", [9]).doubts == ()
    assert check_many("It has 455 m², and Prøvevej 71 has 812 m².", [9]).numbers == ("71", "812")
    assert check_many("Prøvevej 7 has 455 m².", []).numbers == ("455",)


def test_an_answer_about_many_homes_has_its_own_form():
    question = homes_question_about("Why?", ToolServer("x", ("run",), ("a",)), date(2026, 1, 2), "- price")
    assert question.schema["title"] == "HomesAnswer"
    assert question.schema["required"] == ["parts", "follow_ups"]
    assert question.schema["$defs"]["_Part"]["required"] == [
        "form",
        "text",
        "quote",
        "tool",
        "about_assistant",
        "homes",
        "table",
    ]
    assert "- price" in question.prompt


def test_a_part_shows_only_a_photo_that_the_model_got():
    photos = [Photo(url=f"https://photos.example/{room}", caption=room) for room in ("Køkken", "Stue")]
    evidence = Evidence("How does it look?", photos=photos)
    evidence.add("photos", json.dumps({"photos": [{"number": 1}, {"number": 2}]}))

    def check(number, text="The kitchen looks new."):
        part = {"text": text, "quote": None, "tool": "photos", "photo": number}
        return read_answer({"parts": [part]}, evidence).parts[0]

    assert check(2).doubts == (Doubt.NO_SUCH_PHOTO,)  # The list is not a look at the photo.
    evidence.add("photos", json.dumps({PICTURES: [{"number": 2}]}))
    seen = check(2)
    assert seen.photo
    assert (seen.photo.url, seen.photo.caption, seen.doubts) == (photos[1].url, "Stue", ())
    assert check(1).photo is None
    assert check(9).doubts == (Doubt.NO_SUCH_PHOTO,)
    assert check(2, "It has 2 windows.").numbers == ("2",)  # The number of a photo proves no number.


def test_only_a_home_with_photos_has_a_place_for_one():
    def ask(*names):
        return question_about("Why?", ToolServer("boligradar", (), names), date(2026, 1, 1))

    assert "photo" not in ask("costs").schema["$defs"]["_Part"]["properties"]
    assert "photo" in ask("costs", "photos").schema["$defs"]["_Part"]["required"]
    assert "Photos of the listing" not in ask("costs").system


def across():
    """What the tools say about one home in two searches, with another score in each."""
    evidence = Evidence("Which home fits best?")
    for search, name, score, cost in (
        (1, "Hus i Prøvested", 81, 14_250),
        (2, "Lejlighed i byen", 47, 16_900),
    ):
        home = {
            "id": 7,
            "address": "Prøvevej 7, 8000 Aarhus C",
            "values": {"living_area": 120, "monthly_cost": cost},
            "score_of_100": score,
            "search": {"id": search, "name": name},
            "of_the_search": ["monthly_cost", "score_of_100"],
        }
        evidence.add("find_homes", json.dumps({"homes": [home]}))
    return evidence


def check_across(text, table=None):
    part = {"text": text, "quote": None, "tool": "find_homes", "homes": [7], "table": table}
    [checked] = read_answer({"parts": [part]}, across()).parts
    return checked


@pytest.mark.parametrize(
    ("text", "doubts"),
    [
        ("In Hus i Prøvested, Prøvevej 7 scores 81.", ()),
        ("In Lejlighed i byen, Prøvevej 7 costs 16,900 kr. a month.", ()),
        ("Prøvevej 7 scores 81.", (Doubt.NO_SEARCH,)),
        ("Prøvevej 7 costs 14,250 kr. a month.", (Doubt.NO_SEARCH,)),
        ("Prøvevej 7 has 120 m² in all searches.", ()),  # The area is the same in each search.
    ],
)
def test_a_number_of_a_search_stands_with_the_name_of_the_search(text, doubts):
    assert check_across(text).doubts == doubts


def test_a_home_links_to_the_search_that_the_model_looked_in_first_and_keeps_its_values():
    part = check_across("In Hus i Prøvested, Prøvevej 7 scores 81.")
    assert [(one.id, one.search) for one in part.homes] == [(7, 1)]
    assert across().homes[7].fields["score_of_100"] == 81  # not the 47 of the other search


def test_a_table_about_all_searches_names_its_search():
    table = {"homes": [7], "fields": ["score_of_100"]}
    assert Doubt.NO_SEARCH in check_across("The table shows the scores.", table).doubts
    assert Doubt.NO_SEARCH not in check_across("The scores in Hus i Prøvested.", table).doubts


def test_a_table_with_homes_of_two_searches_names_both():
    evidence = across()
    other = {"id": 8, "address": "Prøvevej 8, 8000 Aarhus C", "values": {}, "score_of_100": 55}
    other |= {"search": {"id": 2, "name": "Lejlighed i byen"}, "of_the_search": ["score_of_100"]}
    evidence.add("find_homes", json.dumps({"homes": [other]}))
    table = {"homes": [7, 8], "fields": ["score_of_100"]}

    def doubts(text):
        part = {"text": text, "quote": None, "tool": "find_homes", "table": table}
        return read_answer({"parts": [part]}, evidence).parts[0].doubts

    assert doubts("The scores in Hus i Prøvested.") == (Doubt.NO_SEARCH,)
    assert doubts("The scores in Hus i Prøvested and Lejlighed i byen.") == ()


def test_a_search_alone_needs_no_name():
    assert check_many("Prøvevej 7 has a plot of 812 m².", [7]).doubts == ()


def test_a_number_of_one_search_does_not_go_with_the_name_of_another():
    assert check_across("In Hus i Prøvested, Prøvevej 7 costs 16,900 kr. a month.").doubts == (
        Doubt.NO_SEARCH,
    )


def test_a_chosen_language_decides_the_language_of_the_answer():
    tools = ToolServer("boligradar", ("boligradar", "tools"), ("costs",))
    today = date(2026, 12, 30)
    chosen = question_about("Hvor gammelt er taget?", tools, today, language=Language.ENGLISH).prompt
    assert chosen.endswith("Write your answer in English, whatever the language of the question.")
    assert question_about("Hvor gammelt er taget?", tools, today).prompt.endswith(
        "The question. Answer in its language:\nHvor gammelt er taget?"
    )


def test_the_question_for_the_agent_is_in_danish_and_in_english():
    tools = ToolServer("boligradar", ("boligradar", "tools"), ("costs",))
    question = question_about("How old is the roof?", tools, date(2026, 12, 30))
    assert "question in Danish in `danish`, and the same in English in `english`" in question.system
    answer = {
        "parts": [],
        "question_for_agent": {"danish": "Hvor gammelt er taget?", "english": "How old is the roof?"},
    }
    assert read_answer(answer, EVIDENCE).question_for_agent == QuestionForAgent(
        danish="Hvor gammelt er taget?", english="How old is the roof?"
    )
    with pytest.raises(HarnessError):  # The agent gets both languages, also on a Danish page.
        read_answer({"parts": [], "question_for_agent": {"danish": "Hvor gammelt er taget?"}}, EVIDENCE)


def test_the_checks_of_quotes_and_numbers_pass_in_danish_and_in_english():
    """An answer in either language rests on the same invented home, and passes the same checks."""

    # An English answer, with the quote of the Danish text as in its source.
    english = check("The roof is from 2015.", "Taget er fra 2015", "listing_texts")
    assert (english.quote, english.doubts, english.numbers) == ("Taget er fra 2015", (), ())
    assert check("With 200,000 kr. more, it costs 16,450 kr. a month.").doubts == ()

    # A Danish answer, with the same quote and numbers in the Danish format.
    danish = check("Taget er fra 2015.", "Taget er fra 2015", "listing_texts")
    assert (danish.quote, danish.doubts, danish.numbers) == ("Taget er fra 2015", (), ())
    assert check("Med 200.000 kr. mere koster den 16.450 kr. om måneden.").doubts == ()
