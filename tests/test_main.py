from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_quote_standard():
    payload = {
        "driver_age": 32,
        "years_licensed": 10,
        "car_value": 20000,
        "car_year": 2022,
        "claims_last_3y": 0,
        "coverage": "standard",
    }
    r = client.post("/quotes", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["quote_id"].startswith("QT-")
    assert data["annual_premium"] > 0
    assert "breakdown" in data


def test_create_quote_invalid_age():
    payload = {
        "driver_age": 15,
        "years_licensed": 0,
        "car_value": 10000,
        "car_year": 2020,
    }
    r = client.post("/quotes", json=payload)
    assert r.status_code == 422
