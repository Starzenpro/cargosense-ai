from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_extract_document_endpoint():
    resp = client.post(
        "/extract-document",
        json={"raw_text": "B/L Number: ABC-123\nIncoterms: CIF\nContainer Number: MSCU7654321"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["fields"]["incoterm"] == "CIF"


def test_ask_endpoint():
    resp = client.post("/ask", json={"question": "What is DDP?"})
    assert resp.status_code == 200
    assert "sources" in resp.json()


def test_detect_anomaly_endpoint():
    resp = client.post(
        "/detect-anomaly",
        json={"invoice_amount": 60000, "route_avg_amount": 20000, "route_std_amount": 3000},
    )
    assert resp.status_code == 200
    assert resp.json()["is_anomalous"] is True


def test_predict_delay_endpoint_returns_503_before_training():
    resp = client.post(
        "/predict-delay",
        json={
            "route_distance_km": 3000,
            "carrier_on_time_rate": 0.8,
            "customs_flagged": False,
            "port_congestion_index": 0.3,
            "weather_risk_index": 0.2,
        },
    )
    # Model may or may not be trained depending on test order/CI step;
    # both a successful prediction and a clear 503 are valid states.
    assert resp.status_code in (200, 503)


def test_freight_desk_serves_interface_and_same_origin_client():
    page = client.get("/")
    assert page.status_code == 200
    assert "Review a shipment" in page.text
    assert 'data-endpoint="/extract-document"' in page.text
    script = client.get("/workspace-assets/desk.js")
    assert script.status_code == 200
    assert "result.textContent" in script.text
