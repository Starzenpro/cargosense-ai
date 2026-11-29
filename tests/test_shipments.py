from fastapi.testclient import TestClient

from app.main import app


def test_register_and_transition_synthetic_shipment(tmp_path, monkeypatch):
    monkeypatch.setenv("CARGOSENSE_DB_PATH", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as client:
        created = client.post("/shipments", json={
            "customer": "Synthetic Importer", "carrier": "Synthetic Carrier",
            "origin": "Durban", "destination": "Rotterdam",
            "mode": "sea", "estimated_arrival": "2027-02-01",
        })
        assert created.status_code == 201
        data = created.json()
        url = f"/shipments/{data['id']}/status"
        assert client.patch(url, json={"status": "delivered"}).status_code == 409
        assert client.patch(url, json={"status": "in_transit"}).status_code == 200
        assert client.patch(url, json={"status": "delivered"}).json()["status"] == "delivered"
    with TestClient(app) as restarted:
        assert restarted.get("/shipments?status=in_transit").json() == []
        assert restarted.get("/shipments?status=delivered").json()[0]["id"] == data["id"]
        history = restarted.get(f"/shipments/{data['id']}/milestones").json()
        assert [event["new_status"] for event in history] == ["registered", "in_transit", "delivered"]
        assert [event["previous_status"] for event in history] == [None, "registered", "in_transit"]
        assert all(event["actor"] == "local-demo" and event["occurred_at"] for event in history)
        assert restarted.get(f"/shipments/{data['id']}").json()["status"] == "delivered"
        page = restarted.get(f"/shipments/{data['id']}/milestones?limit=1").json()
        assert len(page) == 1
        tail = restarted.get(f"/shipments/{data['id']}/milestones", params={"after": page[0]["id"]}).json()
        assert [event["new_status"] for event in tail] == ["in_transit", "delivered"]
        assert restarted.get("/shipments/missing").status_code == 404
