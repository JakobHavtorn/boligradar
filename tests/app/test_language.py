def test_no_language_is_chosen_until_the_page_chooses_one(client):
    assert client.get("/api/language").json() == {"code": None}
    assert client.put("/api/language", json={"code": "da"}).json() == {"code": "da"}
    assert client.get("/api/language").json() == {"code": "da"}
    assert client.put("/api/language", json={"code": "en"}).json() == {"code": "en"}


def test_only_english_and_danish_can_be_chosen(client):
    assert client.put("/api/language", json={"code": "de"}).status_code == 422
