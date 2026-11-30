# CargoSense AI

Freight document intelligence, an operations RAG copilot, and
predictive delay/anomaly detection for logistics operations — built as
a direct, hands-on match to an AI Engineer role scoped around Azure AI
Services, Azure OpenAI, RAG, intelligent document processing, and
Microsoft Power Platform integration for a multimodal logistics
operator.

Runs entirely offline out of the box (no Azure subscription required to
clone, test, or demo it) and switches to real Azure OpenAI / Azure AI
Document Intelligence the moment credentials are supplied — see
[Design decisions](docs/architecture.md#design-decisions-worth-calling-out).

## What it does

| Endpoint | Job-spec capability |
|---|---|
| `POST /extract-document` | Intelligent document processing — pulls structured fields (B/L number, container, incoterm, weight, amount) out of raw freight-document text |
| `POST /ask` | RAG copilot over an operations knowledge base (incoterms, customs playbook) — the same shape of endpoint a Power BI Q&A visual or Copilot Studio agent would call |
| `POST /predict-delay` | XGBoost shipment delay-risk classifier (low/medium/high tier) |
| `POST /detect-anomaly` | Explainable per-route invoice anomaly check (z-score + plain-English reason) |
| `GET /health` | Liveness + model-loaded status, for container orchestration probes |

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # optional — leave blank to run on local fallbacks

python scripts/generate_synthetic_data.py
python scripts/train_delay_model.py

uvicorn app.main:app --reload
# -> http://localhost:8000/docs for interactive Swagger UI
```

Run the test suite (19 tests, all offline):

```bash
pytest -v
```

Or run the whole thing in Docker:

```bash
docker compose up --build
```

## Going to real Azure services

Fill in `AZURE_OPENAI_*` and `AZURE_DOCINTELLIGENCE_*` in `.env` and
restart — `app/providers/llm_provider.py` and
`app/providers/doc_intelligence.py` detect the credentials and switch
providers automatically. No other code changes needed.

## Project layout

```
app/
  providers/       # Azure OpenAI / Doc Intelligence, each with a local fallback
  services/        # document extraction, RAG engine, delay model, anomaly detector, drift monitor
  main.py          # FastAPI app wiring it all together
scripts/           # synthetic data generation + model training (MLflow-tracked)
tests/             # 19 unit + API tests, fully offline
infra/bicep/       # Azure Container Apps deployment
.github/workflows/ # CI (lint, test, build) + CD (deploy to Azure)
docs/              # architecture, model card, responsible AI / governance
```

## MLOps & deployment

- **CI** (`.github/workflows/ci.yml`): lint → train baseline model →
  test → build Docker image, on every push/PR.
- **CD** (`.github/workflows/cd.yml`): on successful CI on `main`,
  builds/pushes the image to Azure Container Registry and deploys via
  the Bicep template in `infra/bicep/main.bicep` (inert until Azure
  credentials are added as repo secrets — see the workflow file).
- **Model tracking**: every training run is logged to MLflow
  (`scripts/train_delay_model.py`) — params, metrics, and the model
  artifact.
- **Drift detection**: `app/services/drift_monitor.py` computes PSI per
  feature; see `docs/model_card.md` for how it fits the retraining
  story.

## Governance

See [`docs/responsible_ai.md`](docs/responsible_ai.md) for the
Responsible AI checklist and [`docs/model_card.md`](docs/model_card.md)
for the delay model's intended use, limitations, and monitoring plan.

## Why this repo exists

Built to demonstrate hands-on coverage of an AI Engineer job spec
centred on embedding LLM/RAG, predictive analytics, and intelligent
document processing into an Azure + Microsoft Power Platform ecosystem
for a logistics/freight-forwarding operator — end to end, from model
training through CI/CD to (optional) cloud deployment, not just a
notebook.

## Freight desk walkthrough

Open the API root after starting CargoSense. The freight desk can extract
the prefilled synthetic bill of lading, query logistics knowledge and
check the sample freight invoice against its route baseline. It displays
actual API results and reports whether the prediction model is loaded.
The desk is intended for a local demonstration without customer data.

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
