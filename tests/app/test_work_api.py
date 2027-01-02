import threading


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
