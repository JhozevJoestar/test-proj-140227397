from uuid import uuid4

from fastapi.testclient import TestClient

from main import app
from tycoon.database import session_dependency


def test_idempotency_history_and_validation(sessions, monkeypatch):
    monkeypatch.delenv("GAME_PASSWORD", raising=False)

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[session_dependency] = test_db
    try:
        with TestClient(app) as client:
            empty_state = client.get("/api/state")
            assert empty_state.status_code == 200
            assert empty_state.json()["shops"][0]["metrics"]["cogs"] == "0.00"

            key = {"Idempotency-Key": str(uuid4())}
            data = {"shop_id": 1, "product_id": 1, "quantity": 10}
            first = client.post("/api/trades/buy", json=data, headers=key)
            again = client.post("/api/trades/buy", json=data, headers=key)
            conflict = client.post("/api/trades/buy", json={**data, "quantity": 11}, headers=key)
            invalid = client.post("/api/trades/buy", json={**data, "quantity": -1},
                                  headers={"Idempotency-Key": str(uuid4())})
            assert first.status_code == again.status_code == 200
            assert not first.json()["replayed"] and again.json()["replayed"]
            assert conflict.status_code == 409
            assert invalid.status_code == 422

            history = client.get("/api/history", params={"kind": "buy", "search": "Молоко", "limit": 1})
            assert history.status_code == 200
            assert history.json()["total"] == 1
            assert history.json()["items"][0]["line"]["stock_delta"] == 10
            assert client.get("/api/history?kind=sell").json()["total"] == 0

            sale = client.post("/api/trades/sell", json={**data, "quantity": 2},
                               headers={"Idempotency-Key": str(uuid4())})
            assert sale.status_code == 200
            state = client.get("/api/state")
            assert state.status_code == 200
            assert state.json()["shops"][0]["metrics"]["cogs"] == "110.00"
            assert client.get("/api/reconcile").json()["ok"]
    finally:
        app.dependency_overrides.clear()
