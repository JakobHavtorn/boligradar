import threading

from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.reading.reading_desk import Stopped


def test_a_quiet_tool_has_no_work(client):
    assert client.get("/api/work").json() == []


def test_an_answer_that_is_being_written_shows_its_home(client, save, monkeypatch):
    save(1)
    client.post("/api/searches", json={"name": "A"})
    client.put("/api/model/consent", json=client.get("/api/model").json()["account"])
    may_end = threading.Event()
    monkeypatch.setattr(
        "boligradar.app.assistant.question_desk.QuestionDesk._answer", lambda *_: may_end.wait(10) and None
    )
    body = {"text": "Why?", "is_private_open": True}
    assert client.post("/api/searches/1/homes/1/questions", json=body).status_code == 202
    job = next(one for one in client.get("/api/work").json() if one["kind"] == "questions")
    may_end.set()
    assert (job["kind"], [one["home"] for one in job["items"]]) == ("questions", [1])
    assert job["items"][0]["street"]


def test_the_activity_names_each_home_that_the_model_reads(client, save, database, monkeypatch):
    """Several homes read at the same time, and the list names them all."""
    for number in (1, 2):
        save(number)
    with database.connect() as db:
        db.execute("UPDATE listings SET text = 'Et hus.'")
    client.post("/api/searches", json={"name": "A"})
    client.put("/api/model/consent", json=client.get("/api/model").json()["account"])
    may_end, arrived = threading.Event(), threading.Semaphore(0)

    def blocked(self, purpose, question, versions, timeout=120, report=None, model=None) -> None:
        arrived.release()
        may_end.wait(10)
        raise Stopped

    monkeypatch.setattr(ModelDesk, "ask", blocked)
    assert client.post("/api/homes/1/reading").status_code == 202
    assert client.post("/api/homes/2/reading").status_code == 202
    assert arrived.acquire(timeout=5)
    assert arrived.acquire(timeout=5)
    job = next(one for one in client.get("/api/work").json() if one["kind"] == "homes")
    assert [one["home"] for one in job["items"]] == [1, 2]
    assert all(one["street"] for one in job["items"])
    assert job["waiting"] == 0  # The homes that run count as being read, not as waiting.
    may_end.set()
