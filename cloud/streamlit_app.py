from datetime import date, timedelta
import json
import os
import subprocess
import sys
import streamlit as st
from backend import Backend, ROOT, header


@st.cache_resource
def start():
    for script in ("generate_synthetic_data", "train_delay_model"):
        subprocess.run([sys.executable, f"scripts/{script}.py"], cwd=ROOT, check=True, timeout=180)
    from app.main import app
    return Backend(app)


@st.cache_resource(ttl=3000)
def staff():
    from demo import provision
    records, tokens = provision()
    os.environ["CARGOSENSE_SHIPMENT_IDENTITIES"] = json.dumps(records)
    return tokens["manager"]


header("CargoSense AI", "Extract freight fields, retrieve customs guidance and estimate delay risk with the trained XGBoost model.")
api = start()
a, b, c, d = st.tabs(["Documents", "Knowledge", "Risk", "Register"])
with a:
    raw = st.text_area("Synthetic bill of lading", "B/L Number: SYN-49281\nVessel: Pacific Cedar\nPort of Loading: Durban\nPort of Discharge: Rotterdam", height=150, max_chars=2400)
    if st.button("Extract fields", type="primary") and raw.strip():
        st.json(api.request("/extract-document", {"raw_text": raw}))
with b:
    q = st.text_input("Question", "Which documents are needed for customs clearance?", max_chars=250)
    if st.button("Search guidance") and q.strip():
        answer = api.request("/ask", {"question": q})
        st.text(answer["answer"])
        st.json(answer["sources"])
with c:
    with st.form("risk"):
        distance = st.number_input("Route distance (km)", 1, 25000, 6500)
        rate = st.slider("Carrier on-time rate", 0., 1., .8)
        congestion = st.slider("Port congestion", 0., 1., .6)
        weather = st.slider("Weather risk", 0., 1., .2)
        flagged = st.checkbox("Customs flag")
        invoice = st.number_input("Invoice amount", 0, 100000, 1720)
        st.caption("Route mean 1,000 · Standard deviation 150")
        st.form_submit_button("Estimate risk")
    prediction = api.request("/predict-delay", dict(route_distance_km=distance, carrier_on_time_rate=rate, customs_flagged=flagged, port_congestion_index=congestion, weather_risk_index=weather))
    st.metric("Delay probability", f"{prediction['delay_probability']:.1%}")
    st.json(api.request("/detect-anomaly", dict(invoice_amount=invoice, route_avg_amount=1000, route_std_amount=150)))
with d:
    token = staff()
    if st.button("Register a synthetic shipment"):
        record = api.request("/shipments", dict(customer="demo", carrier="Sample Freight", origin="Durban", destination="Rotterdam", mode="sea", estimated_arrival=str(date.today()+timedelta(days=20))), token)
        st.session_state.shipment = record["id"]
    if "shipment" in st.session_state:
        path = "/shipments/" + st.session_state.shipment
        record = api.request(path, token=token)
        nxt = {"registered":"in_transit", "in_transit":"delivered"}.get(record["status"])
        if nxt and st.button("Advance to "+nxt):
            api.request(path+"/status", {"status": nxt}, token, method="PATCH")
            st.rerun()
        st.json(record)
        st.json(api.request(path+"/milestones", token=token))
