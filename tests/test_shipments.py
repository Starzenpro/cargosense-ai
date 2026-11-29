from hashlib import sha256
import json
import time

from fastapi.testclient import TestClient

from app.main import app


def test_register_and_transition_synthetic_shipment(tmp_path, monkeypatch):
    monkeypatch.setenv("CARGOSENSE_DB_PATH", str(tmp_path / "test.sqlite3"))
    entries = [
        {"actor": actor, "customer": customer, "role": role,
         "digest": sha256((actor * 32).encode()).hexdigest(), "expires_at": time.time() + 60}
        for actor, customer, role in (
            ("o", "Synthetic Importer", "operator"),
            ("m", "Synthetic Importer", "manager"),
            ("a", "Another Importer", "analyst"),
        )
    ]
    monkeypatch.setenv("CARGOSENSE_SHIPMENT_IDENTITIES", json.dumps(entries))
    operator = {"Authorization": "Bearer " + "o" * 32}
    manager = {"Authorization": "Bearer " + "m" * 32}
    outsider = {"Authorization": "Bearer " + "a" * 32}
    with TestClient(app, headers=operator) as client:
        assert client.get("/shipments", headers={"Authorization": ""}).status_code == 401
        created = client.post("/shipments", json={
            "customer": "Synthetic Importer", "carrier": "Synthetic Carrier",
            "origin": "Durban", "destination": "Rotterdam",
            "mode": "sea", "estimated_arrival": "2027-02-01",
        })
        assert created.status_code == 201
        data = created.json()
        assert client.get(f"/shipments/{data['id']}", headers=outsider).status_code == 404
        assert client.get(f"/shipments/{data['id']}/milestones", headers=outsider).status_code == 404
        assert client.get("/shipments", headers=outsider).json() == []
        url = f"/shipments/{data['id']}/status"
        assert client.patch(url, json={"status": "in_transit"}).status_code == 403
        assert client.patch(url, headers=manager, json={"status": "delivered"}).status_code == 409
        assert client.patch(url, headers=manager, json={"status": "in_transit"}).status_code == 200
        assert client.patch(url, headers=manager, json={"status": "delivered"}).json()["status"] == "delivered"
    with TestClient(app, headers=operator) as restarted:
        assert restarted.get("/shipments?status=in_transit").json() == []
        assert restarted.get("/shipments?status=delivered").json()[0]["id"] == data["id"]
        history = restarted.get(f"/shipments/{data['id']}/milestones").json()
        assert [event["new_status"] for event in history] == ["registered", "in_transit", "delivered"]
        assert [event["previous_status"] for event in history] == [None, "registered", "in_transit"]
        assert [event["actor"] for event in history] == ["o", "m", "m"]
        assert restarted.get(f"/shipments/{data['id']}").json()["status"] == "delivered"
        page = restarted.get(f"/shipments/{data['id']}/milestones?limit=1").json()
        assert len(page) == 1
        tail = restarted.get(f"/shipments/{data['id']}/milestones", params={"after": page[0]["id"]}).json()
        assert [event["new_status"] for event in tail] == ["in_transit", "delivered"]
        assert restarted.get("/shipments/missing").status_code == 404
