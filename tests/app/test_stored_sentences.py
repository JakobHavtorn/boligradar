"""The sentences that the server stored before the keys, after the migration of m8-19.

A stored sentence becomes its key and its values, so that the page writes it in the chosen language.
A sentence that the migration cannot read stays as it is, and the page shows it as it is. A text that
the model or the household wrote never changes.
"""

import sqlite3

from boligradar.app.reading.report_inbox import ReportSuggestion
from boligradar.app.storage.database import Database, migrations
from boligradar.app.storage.exchange_store import About, AnswerState, ExchangeStore
from boligradar.app.storage.plan_store import PlanStore
from boligradar.app.storage.run_store import RunStore
from boligradar.model import Area, TextKey, sentence, unkeyed

MINE = 43  # the number of this ticket's migration; a sibling branch owns the number below it


def old_database(tmp_path, make):
    """A database as it was before the migration of this ticket, with the rows that `make` adds."""
    file = tmp_path / "homes.sqlite3"
    with sqlite3.connect(file) as db:
        for version, sql in migrations():
            if version >= MINE:
                continue
            db.executescript(f"{sql}; PRAGMA user_version = {version};")
        make(db)
    db.close()
    return file


def _search_and_home(db):
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("INSERT INTO homes VALUES (1, 'Prøvevej 1', '8000', 'Aarhus C', 'house', NULL)")
    db.execute("INSERT INTO searches (id, body) VALUES (1, '{}')")


def _exchange(db, number, body):
    db.execute("INSERT INTO exchanges VALUES (?, 1, 1, ?)", (number, body))


def _run(db, number, message, *, complete=True):
    db.execute(
        "INSERT INTO runs (source, area, home_types, started, finished, found, message, complete, covered)"
        " VALUES ('fake', ?, 'house', '2026-12-01T10:00:00+00:00',"
        " '2026-12-01T10:05:00+00:00', 1, ?, ?, 1)",
        (f"postcode:{8000 + number}", message, complete),
    )


def test_stored_problems_of_each_kind_become_keys_with_values(tmp_path):
    def invented(db):
        _search_and_home(db)
        _exchange(
            db,
            1,
            '{"question": "How is the kitchen?", "at": "2026-12-01T10:00:00+00:00", "is_private_open": false,'
            ' "state": "failed", "problem": "The question got no answer because of a fault: TimeoutError",'
            ' "remarks": ["3 homes state this"], "parts": [], "looked_up": [], "question_for_agent": null,'
            ' "follow_ups": [], "model": null}',
        )
        _exchange(
            db,
            2,
            '{"question": "Er køkkenet nyt?", "at": "2026-12-01T10:00:00+00:00", "is_private_open": false,'
            ' "state": "failed", "problem": "The model is off. Switch it on under Model.", "remarks": [],'
            ' "parts": [], "looked_up": [], "question_for_agent": null, "follow_ups": [], "model": null}',
        )
        _exchange(
            db,
            3,
            '{"question": "q", "at": "2026-12-01T10:00:00+00:00", "is_private_open": false,'
            ' "state": "failed", "problem": "The limit of the subscription is reached.", "remarks": [],'
            ' "parts": [], "looked_up": [], "question_for_agent": null, "follow_ups": [], "model": null}',
        )
        _exchange(
            db,
            4,
            '{"question": "q", "at": "2026-12-01T10:00:00+00:00", "is_private_open": false,'
            ' "state": "done", "problem": null, "remarks": [], "parts": [], "looked_up": [],'
            ' "question_for_agent": null, "follow_ups": [], "model": "a model"}',
        )
        # A database that m8-18 made already stores the key and the values.
        _exchange(
            db,
            5,
            '{"question": "q", "at": "2026-12-01T10:00:00+00:00", "is_private_open": false,'
            ' "state": "failed", "problem": {"key": "error.question_fault", "values": ["ValueError"]},'
            ' "remarks": [], "parts": [], "looked_up": [], "question_for_agent": null, "follow_ups": [],'
            ' "model": null}',
        )
        # What the household wrote stays as it is.
        db.execute("INSERT INTO notes VALUES (1, 'Vi så den i weekenden.', NULL)")

    database = Database(old_database(tmp_path, invented))
    [fault, model_off, harness, done, keyed] = ExchangeStore(database).of(About(1, 1))

    # The sentence that the migration can read becomes its key with its values.
    assert fault.problem == sentence(TextKey.ERROR_QUESTION_FAULT, "TimeoutError")
    assert model_off.problem == sentence(TextKey.ERROR_MODEL_OFF)
    # A text of the harness that no key names stays as it is, and so does the question of the household
    # and the remark of a tool, which the model wrote.
    assert harness.problem == unkeyed("The limit of the subscription is reached.")
    assert (done.problem, done.state, done.model) == (None, AnswerState.DONE, "a model")
    assert fault.question == "How is the kitchen?"
    assert fault.remarks == ("3 homes state this",)
    # A sentence that was stored with its key already keeps it.
    assert keyed.problem == sentence(TextKey.ERROR_QUESTION_FAULT, "ValueError")
    # The note of the household is not a sentence of the server, so nothing changes it.
    with database.connect() as db:
        assert db.execute("SELECT body FROM notes").fetchone()[0] == "Vi så den i weekenden."


def test_stored_warnings_of_runs_become_keys_with_values(tmp_path):
    joined = (
        "The result list has 1 home that we could not read: the city is missing. The site of chain"
        " has no page for 1 home."
    )

    def invented(db):
        _search_and_home(db)
        _run(db, 1, "Boligradar stopped before this run was complete.", complete=False)
        _run(db, 2, "No home is marked as gone, because we cannot tell which homes we could not read.")
        _run(
            db,
            3,
            "The result list has 3 homes that we could not read: no address (2), the city is missing (1).",
        )
        _run(db, 4, "The site of chain has no page for 1 home.")
        _run(db, 5, "We could not look for homes by address on the site of finder: answered 500.")
        _run(
            db,
            6,
            "danbolig showed 10 homes in postcode:8006, and 20 last time. No home is marked as gone,"
            " unless the next run shows the same.",
        )
        _run(
            db,
            7,
            "The site of chain gave no usable answer: the site did not answer. We could not read the"
            " pages of 4 homes.",
        )
        _run(
            db,
            8,
            "1 of 2 homes from chain may lack details, because their own page could not be read:"
            " Prøvevej 1, Prøvevej 2. The first error: answered 500.",
        )
        _run(
            db,
            9,
            "Parts of listing pages look changed, so their facts can be missing: the economy (2 homes).",
        )
        # Two warnings that the code of before joined into one text cannot be told apart, so it stays.
        _run(db, 10, joined)
        # The error of a source names what happened, so it stays as it is.
        _run(db, 11, "https://source.example/1 did not answer: timed out", complete=False)
        _run(db, 12, None)

    messages = {
        area: result.message
        for (source, area), result in RunStore(Database(old_database(tmp_path, invented))).results().items()
    }
    assert messages[Area.parse("postcode:8001")] == (sentence(TextKey.RUN_STOPPED),)
    assert messages[Area.parse("postcode:8002")] == (sentence(TextKey.RUN_GONE_UNKNOWN),)
    assert messages[Area.parse("postcode:8003")] == (
        sentence(TextKey.RUN_COULD_NOT_READ, "3", "no address (2), the city is missing (1)"),
    )
    assert messages[Area.parse("postcode:8004")] == (sentence(TextKey.RUN_NO_PAGE, "chain", "1"),)
    assert messages[Area.parse("postcode:8005")] == (
        sentence(TextKey.RUN_NOT_BY_ADDRESS, "finder", "answered 500"),
    )
    assert messages[Area.parse("postcode:8006")] == (
        sentence(TextKey.RUN_FAR_FEWER, "danbolig", "10", "postcode:8006", "20"),
    )
    assert messages[Area.parse("postcode:8007")] == (
        sentence(TextKey.RUN_NO_ANSWER, "chain", "the site did not answer", "4"),
    )
    assert messages[Area.parse("postcode:8008")] == (
        sentence(TextKey.RUN_MAY_LACK, "1", "2", "chain", "Prøvevej 1, Prøvevej 2", "answered 500"),
    )
    assert messages[Area.parse("postcode:8009")] == (
        sentence(TextKey.RUN_CHANGED_PARTS, "the economy (2 homes)"),
    )
    assert messages[Area.parse("postcode:8010")] == (unkeyed(joined),)
    assert messages[Area.parse("postcode:8011")] == (
        unkeyed("https://source.example/1 did not answer: timed out"),
    )
    assert messages[Area.parse("postcode:8012")] == ()


def test_stored_problems_of_plans_and_reports_become_keys_with_values(tmp_path):
    def invented(db):
        db.executemany(
            "INSERT INTO plan_files VALUES (?, '2026-12-01T10:00:00+00:00', ?, 0)",
            [
                ("https://p1", "This is no PDF file that we can open. It can also have a password."),
                ("https://p2", "The file is gone. Remove the document, and add it again."),
                ("https://p3", "A page of this PDF file is broken."),
                ("https://p4", "https://dokument.plandata.dk/x answered 404"),
                ("https://p5", None),
            ],
        )
        empty = '{"kind": null, "homes": [], "period_start": null, "period_end": null, "problem": %s}'
        problems = [
            '"The file is larger than 60 MB."',
            '"This is no PDF file that we can open. It can also have a password."',
            "null",
        ]
        db.executemany(
            "INSERT INTO report_files (path, size, modified, found, state, suggestion) VALUES"
            " (?, 1, '2026-12-01T10:00:00+00:00', '2026-12-01T10:00:00+00:00', 'waiting', ?)",
            [(f"f{number}", empty % problem) for number, problem in enumerate(problems)],
        )

    file = old_database(tmp_path, invented)
    plans = PlanStore(Database(file)).files()
    assert [one.problem for one in plans.values()] == [
        sentence(TextKey.ERROR_NOT_A_PDF),
        sentence(TextKey.ERROR_FILE_GONE),
        sentence(TextKey.ERROR_BROKEN_PAGE),
        # The error of the site names the link, so it stays as it is.
        unkeyed("https://dokument.plandata.dk/x answered 404"),
        None,
    ]
    with sqlite3.connect(file) as db:
        suggestions = [
            ReportSuggestion.model_validate_json(row[0])
            for row in db.execute("SELECT suggestion FROM report_files ORDER BY id")
        ]
    db.close()
    assert [one.problem for one in suggestions] == [
        sentence(TextKey.ERROR_FILE_TOO_LARGE),
        sentence(TextKey.ERROR_NOT_A_PDF),
        None,
    ]
