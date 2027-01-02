import contextlib
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from tests.app.fake_source import AREA, listing

from boligradar.app.demo.demo_pdf import pdf
from boligradar.app.home_page.house_view import ListingView
from boligradar.app.reading import report_inbox
from boligradar.app.storage.document_files import first_page_text
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.web import report_api
from boligradar.model import HomeType, ListingDetails, ListingFields
from boligradar.sources.contacts import contact_email

PAGE = """Tilstandsrapport
Prøvevej 1
8000 Aarhus C
Rapporten er gyldig fra 01.03.2026 til 01.09.2026"""
SEARCH = {
    "name": "A",
    "regions": [{"name": "One", "postcodes": ["8000"]}],
    "home_types": ["house", "apartment"],
}


@pytest.fixture
def folder(client, save, tmp_path):
    save(1)
    save(2)
    client.post("/api/searches", json=SEARCH)
    place = tmp_path / "Downloads"
    place.mkdir()
    answer = client.put("/api/reports/folder", json={"path": str(place)}).json()
    assert answer["path"] == str(place.resolve())
    assert (answer["default"], answer["note"]) == ("~/Downloads/boligradar-reports", None)
    return place


def folder_view(path, **more):
    return {
        "path": path,
        "default": "~/Downloads/boligradar-reports",
        "can_choose": True,
        "note": None,
    } | more


def test_the_tool_watches_no_folder_until_the_user_chooses_one(client, tmp_path):
    assert client.get("/api/reports/folder").json() == folder_view(None)
    assert client.get("/api/reports/waiting").json() == {"files": [], "homes": [], "problem": None}
    refused = client.put("/api/reports/folder", json={"path": str(tmp_path / "missing")})
    assert refused.status_code == 422


def test_watch_makes_the_default_folder_and_says_so(client, tmp_path, monkeypatch):
    """The server makes no folder other than the default."""
    default = tmp_path / "Downloads" / "boligradar-reports"
    monkeypatch.setattr(report_inbox, "DEFAULT_FOLDER", str(default))
    monkeypatch.setattr(report_api, "DEFAULT_FOLDER", str(default))
    answer = client.put("/api/reports/folder", json={"path": str(default)})
    assert answer.json()["note"]["key"] == "reports.folder_made"
    assert default.is_dir()


def test_select_opens_the_folder_window_of_the_system(client, tmp_path, monkeypatch):
    chosen = tmp_path / "Rapporter"

    def window():
        return chosen

    monkeypatch.setattr(report_api, "choose_folder", window)
    answer = client.post("/api/reports/folder/choose").json()
    assert answer == folder_view(str(chosen))


def test_select_changes_nothing_when_the_user_cancels(client, tmp_path, monkeypatch):
    place = tmp_path / "Downloads"
    place.mkdir()
    client.put("/api/reports/folder", json={"path": str(place)})

    def window():
        return None

    monkeypatch.setattr(report_api, "choose_folder", window)
    answer = client.post("/api/reports/folder/choose").json()
    assert answer == folder_view(str(place.resolve()))


def test_the_select_button_is_not_there_without_a_picker_program(client, monkeypatch):
    monkeypatch.setattr(report_api, "can_choose_folder", lambda: False)
    assert client.get("/api/reports/folder").json()["can_choose"] is False


def test_a_new_report_is_suggested_for_the_home_that_page_1_names(client, folder):
    (folder / "tilstandsrapport.pdf").write_bytes(pdf(PAGE, "Side 2"))
    (folder / "notes.txt").write_text("not a report")
    found = client.get("/api/reports/waiting").json()
    [waiting] = found["files"]
    assert [one["street"] for one in found["homes"]] == ["Prøvevej 1", "Prøvevej 2"]
    assert waiting["name"] == "tilstandsrapport.pdf"
    assert waiting["suggestion"] == {
        "kind": "condition",
        "homes": [1],
        "period_start": "2026-03-01",
        "period_end": "2026-09-01",
        "problem": None,
    }


def test_a_confirmed_file_is_a_copy_and_the_original_stays_unchanged(client, folder, database):
    original = folder / "rapport.pdf"
    original.write_bytes(pdf(PAGE))
    before = (original.read_bytes(), os.stat(original).st_mtime)
    [waiting] = client.get("/api/reports/waiting").json()["files"]
    made = client.post(f"/api/reports/waiting/{waiting['id']}", json={"home_id": 1, "kind": "condition"})
    assert made.status_code == 201
    assert (original.read_bytes(), os.stat(original).st_mtime) == before
    [document] = HomeStore(database).get(1).documents
    assert (document.kind, document.period_start.isoformat(), document.part) == (
        "condition",
        "2026-03-01",
        None,
    )
    assert client.get("/api/reports/waiting").json()["files"] == []
    original.unlink()
    assert HomeStore(database).get(1).documents[0].pages == 1


def test_an_ignored_file_is_not_shown_again_and_a_changed_file_is_new(client, folder):
    report = folder / "rapport.pdf"
    report.write_bytes(pdf("Noget andet"))
    [waiting] = client.get("/api/reports/waiting").json()["files"]
    assert waiting["suggestion"]["homes"] == []
    assert client.delete(f"/api/reports/waiting/{waiting['id']}").status_code == 204
    assert client.get("/api/reports/waiting").json()["files"] == []
    assert client.delete(f"/api/reports/waiting/{waiting['id']}").status_code == 404
    report.write_bytes(pdf(PAGE, "and a new page"))
    [again] = client.get("/api/reports/waiting").json()["files"]
    assert again["suggestion"]["homes"] == [1]


def test_a_file_that_changes_while_it_waits_waits_once(client, folder):
    report = folder / "rapport.pdf"
    report.write_bytes(pdf("Noget andet"))
    client.get("/api/reports/waiting")
    report.write_bytes(pdf(PAGE))
    [waiting] = client.get("/api/reports/waiting").json()["files"]
    assert waiting["suggestion"]["homes"] == [1]


def test_two_tabs_can_ask_at_once(client, folder, monkeypatch):
    both = threading.Barrier(2)

    def slow(data):
        with contextlib.suppress(threading.BrokenBarrierError):
            both.wait(0.3)  # The other tab arrives here too, unless it has to wait for this one.
        return first_page_text(data)

    monkeypatch.setattr(report_inbox, "first_page_text", slow)
    (folder / "rapport.pdf").write_bytes(pdf(PAGE))
    with ThreadPoolExecutor() as tabs:
        answers = list(tabs.map(lambda _: client.get("/api/reports/waiting"), range(2)))
    assert [len(one.json()["files"]) for one in answers] == [1, 1]


def test_a_folder_that_we_cannot_read_says_why(client, folder):
    folder.chmod(0)
    try:
        assert "does not let Boligradar read" in client.get("/api/reports/waiting").json()["problem"]
    finally:
        folder.chmod(0o700)
    folder.rmdir()
    assert "no longer there" in client.get("/api/reports/waiting").json()["problem"]


def test_a_report_that_the_user_adds_has_its_period_too(client, folder, database):
    """Else a report of the folder would replace a newer one."""
    (folder / "rapport.pdf").write_bytes(pdf(PAGE))
    [waiting] = client.get("/api/reports/waiting").json()["files"]
    client.post(f"/api/reports/waiting/{waiting['id']}", json={"home_id": 1, "kind": "condition"})
    newer = pdf(PAGE.replace("01.03.2026 til 01.09.2026", "01.03.2027 til 01.09.2027"))
    path = "/api/homes/1/documents?kind=condition&name=ny.pdf"
    assert client.post(path, content=newer).status_code == 201
    home = HomeStore(database).get(1)
    assert [one.name for one in home.current_documents] == ["ny.pdf"]


def test_a_file_that_is_no_pdf_says_why(client, folder):
    (folder / "broken.pdf").write_bytes(b"not a pdf")
    [waiting] = client.get("/api/reports/waiting").json()["files"]
    assert waiting["suggestion"]["problem"] == {"key": "error.not_a_pdf", "values": []}


def test_an_apartment_asks_which_part_and_the_report_whose_period_starts_last_counts(
    client, folder, database
):
    HomeStore(database).save_ref(listing(3, home_type=HomeType.APARTMENT), AREA, now())
    older, newer = PAGE.replace("Prøvevej 1", "Prøvevej 3"), PAGE.replace("Prøvevej 1", "Prøvevej 3")
    newer = newer.replace("01.03.2026 til 01.09.2026", "01.06.2026 til 01.12.2026")
    for name, text in (("new.pdf", newer), ("old.pdf", older), ("common.pdf", older)):
        (folder / name).write_bytes(pdf(text))
    waiting = {one["name"]: one["id"] for one in client.get("/api/reports/waiting").json()["files"]}
    for name, part in (("new.pdf", None), ("old.pdf", "home"), ("common.pdf", "common")):
        body = {"home_id": 3, "kind": "condition", "part": part}
        assert client.post(f"/api/reports/waiting/{waiting[name]}", json=body).status_code == 201
    home = HomeStore(database).get(3)
    by_name = {one.name: one for one in home.documents}
    assert by_name["new.pdf"].part == "home"  # an apartment always has a part
    assert home.replaced == {by_name["old.pdf"].id}


def test_the_page_of_a_home_names_the_agent_its_contact_address_and_the_case_number(database, save):
    save(1, seller="Nybolig", case_number="1234567(123)")
    homes = HomeStore(database)
    homes.save_details(listing(1, seller="Nybolig"), ListingDetails(fields=ListingFields()), 1, now())
    home = homes.get(1)
    assert home is not None
    view = ListingView.of(home)
    assert (view.agent, view.case_number) == ("Nybolig", "1234567(123)")
    assert view.email == contact_email("Nybolig")
    save(2)
    other = homes.get(2)
    assert other is not None
    assert ListingView.of(other).email is None  # the agent of an invented source is in no table
