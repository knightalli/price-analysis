from fastapi.testclient import TestClient

from price_analysis.app import create_app

client = TestClient(create_app())

SHOP = "sku,name,price,cost\nA-1,Товар,100,80\n"
COMP = "sku,name,price\nA-1,Товар,80\n"


def test_health() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_happy_path():
    response = client.post("/analyze", files=[
        ("own", ("shop.csv", SHOP.encode(), "text/csv")),
        ("competitors", ("a.csv", COMP.encode(), "text/csv")),
    ])
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["products"][0]["sku"] == "A-1"
    assert body["products"][0]["status"] == "dumping"
    assert "summary" in body and body["summary"]["matched"] == 1


def test_broken_own_file_is_422():
    response = client.post("/analyze", files=[
        ("own", ("shop.csv", b"foo,bar\n1,2\n", "text/csv")),
        ("competitors", ("a.csv", COMP.encode(), "text/csv")),
    ])
    assert response.status_code == 422


def test_broken_competitor_is_warning_not_error():
    response = client.post("/analyze", files=[
        ("own", ("shop.csv", SHOP.encode(), "text/csv")),
        ("competitors", ("bad.csv", b"no columns\n", "text/csv")),
        ("competitors", ("a.csv", COMP.encode(), "text/csv")),
    ])
    assert response.status_code == 200
    assert response.json()["warnings"]
    assert len(response.json()["products"]) == 1


def test_unmatched_sku_listed():
    shop = "sku,name,price\nA-9,Только наш,50\n"
    response = client.post("/analyze", files=[
        ("own", ("shop.csv", shop.encode(), "text/csv")),
        ("competitors", ("a.csv", COMP.encode(), "text/csv")),
    ])
    assert response.json()["unmatched"] == ["A-9"]


def test_bad_rules_json_is_422():
    response = client.post("/analyze", files=[
        ("own", ("shop.csv", SHOP.encode(), "text/csv")),
        ("competitors", ("a.csv", COMP.encode(), "text/csv")),
    ], data={"rules_json": "не json"})
    assert response.status_code == 422