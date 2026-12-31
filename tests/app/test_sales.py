from boligradar.app.collecting.combine import keep_apart
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.sale_store import SaleStore

OLD = {"date": "1998-11-30", "price": 900_000, "is_normal": False, "note": "In the family"}
NEW = {"date": "2015-03-02", "price": 2_000_000, "is_normal": True, "note": ""}


def shown(client, home=1):
    if not client.get("/api/searches").json():
        client.post("/api/searches", json={"name": "A"})
    return client.get(f"/api/searches/1/homes/{home}").json()


def test_a_person_adds_changes_and_removes_sales(client, save):
    save(1, price=3_000_000)
    path = "/api/homes/1/sales"
    assert client.put(path, json=[OLD, NEW]).status_code == 204
    home = shown(client)
    assert home["sales"] == [NEW, OLD]
    assert (home["since_last_sale"]["difference"], home["since_last_sale"]["change"]) == (1_000_000, 0.5)
    changed = {**NEW, "is_normal": False, "note": "Two properties"}
    client.put(path, json=[changed])
    home = shown(client)
    assert (home["sales"], home["since_last_sale"]) == ([changed], None)
    client.put(path, json=[])
    assert shown(client)["sales"] == []


def test_refuses_a_sale_that_makes_no_sense(client, save):
    save(1)
    assert client.put("/api/homes/1/sales", json=[{**NEW, "price": 0}]).status_code == 422
    assert client.put("/api/homes/9/sales", json=[NEW]).status_code == 404


def test_reading_pasted_text_stores_nothing(client, save):
    save(1)
    answer = client.post("/api/sales/read", json={"text": "Salg 02-03-2015 2.000.000 kr."})
    assert answer.json() == [NEW]
    assert shown(client)["sales"] == []


def test_combined_homes_share_their_sales_and_keep_their_own(client, database, save):
    """A sale that both have stands once, and a change reaches both."""
    save(1)
    save(2)
    client.put("/api/homes/1/sales", json=[NEW])
    client.put("/api/homes/2/sales", json=[NEW, OLD])
    with database.connect() as db:
        db.execute("UPDATE homes SET same_as = 1 WHERE id = 2")
    assert shown(client)["sales"] == [NEW, OLD]
    marked = {**NEW, "note": "Checked"}
    client.put("/api/homes/1/sales", json=[marked, OLD])
    keep_apart(database, 2, now)
    sales = SaleStore(database)
    assert HomeStore(database).get(2)
    assert [one.note for one in sales.of_home(1)] == ["Checked"]
    assert [one.note for one in sales.of_home(2)] == ["Checked", "In the family"]
