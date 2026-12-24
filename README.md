# CargoSense AI · Freight desk

**[Open the live Python app ↗](https://starzenpro-cargosense.streamlit.app/)** · [Instant browser version](https://starzenpro.github.io/Starzenpro/#cargo)

Extract a bill of lading, retrieve customs guidance and predict delays with XGBoost. The [server app](cloud/streamlit_app.py) runs on Streamlit Community Cloud. If it is asleep, select the wake-up option and allow time for startup. Use sample data only. Temporary state can reset.

Review a bill of lading, look up customs guidance and compare a freight invoice with its route average. The local desk combines document extraction, retrieval and an XGBoost delay model in a FastAPI application.

![Freight desk showing a parsed Durban shipment, customs guidance and an unusual invoice](docs/demo.jpg)

## Run locally

Use a clean environment without Azure credentials. The local providers require no cloud account. Run these commands from the repository root in a Bash terminal with Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-demo.txt
python scripts/generate_synthetic_data.py
python scripts/train_delay_model.py
python demo.py
```

Open the [freight desk](http://127.0.0.1:8000/) and look for **Delay model loaded**. The launcher creates one-hour operator and manager tokens. Keep the terminal private.

| Action | Expected result with the supplied examples |
| --- | --- |
| Extract fields | The bill of lading number is `SYN-49281` and the origin is Durban. |
| Find guidance | The local knowledge base returns customs guidance and source references. |
| Check invoice | The invoice of 1,720 is 4.8 standard deviations above the route average of 1,000. |

The [API explorer](http://127.0.0.1:8000/docs) also exposes `POST /predict-delay` and the shipment register. Use only synthetic documents. Review extracted fields and model outputs before acting on them.

## Architecture and verification

- [Architecture](docs/architecture.md) covers service boundaries and optional providers.
- [Model card](docs/model_card.md) and [responsible AI notes](docs/responsible_ai.md) describe the synthetic training data and limitations.
- Run `python -m pytest -q` in the activated environment. Tests cover extraction, retrieval, anomaly checks, model handling and shipment workflows.
- The demo requirements omit MLflow and the Azure SDKs. Use `requirements-dev.txt` for the full integration dependencies. Supplying cloud credentials can send input to external services.

## Synthetic shipment register

Use the interactive API at `/docs` to register a shipment, list by status and progress it from registered to in transit to delivered. Set `CARGOSENSE_DB_PATH` to place the SQLite file on a persistent volume. It defaults to `.cargosense/shipments.sqlite3`.

Use GET /shipments/{shipment_id}/milestones to retrieve events in insertion
order. The database commits each event with its shipment registration or
status update. The actor comes from the authenticated identity. Existing shipments
gain history on their next transition. Earlier events are unavailable.

Shipment APIs require an operator-provisioned bearer identity. Set
CARGOSENSE_SHIPMENT_IDENTITIES to a JSON array with actor, customer, role,
digest and expires_at. Use a unique actor and a random bearer token with at
least 32 bytes of entropy, store its lowercase SHA-256 digest, and specify
an expiration as Unix seconds. Each identity can read only its configured
customer. Operators and managers can register shipments. Managers alone
can change status. Removing a digest revokes access. Existing event actors
are retained.

Open the freight desk and load the shipment register with a synthetic staff
token. Operators and managers can record an exception. A manager claims
it for review and the assigned reviewer records the resolution. Exception
changes and their milestone entries commit together. Shipment lifecycle
status is changed through its separate authorized transition.
