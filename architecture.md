# Architecture

```mermaid
flowchart LR
    subgraph Client
        PBI[Power BI / Copilot Studio]
        API_CLIENT[Ops staff / LOB apps]
    end

    subgraph CargoSense_API[FastAPI service]
        DOC[Document Extraction]
        RAG[RAG Engine]
        DELAY[Delay Predictor]
        ANOM[Anomaly Detector]
    end

    subgraph Providers
        AOAI[Azure OpenAI\nchat + embeddings]
        ADI[Azure AI Document Intelligence]
        LOCAL[Local fallback\n(TF-IDF + regex)]
    end

    subgraph MLOps
        MLF[MLflow tracking + registry]
        DRIFT[PSI Drift Monitor]
        GHA[GitHub Actions CI/CD]
    end

    subgraph Azure
        ACA[Container Apps]
        ACR[Container Registry]
        LAW[Log Analytics]
    end

    PBI -->|natural-language Q&A| RAG
    API_CLIENT --> DOC
    API_CLIENT --> DELAY
    API_CLIENT --> ANOM

    DOC -.->|configured| ADI
    DOC -.->|fallback| LOCAL
    RAG -.->|configured| AOAI
    RAG -.->|fallback| LOCAL

    DELAY --> MLF
    DRIFT --> MLF

    GHA --> ACR --> ACA
    ACA --> LAW
```

## Design decisions worth calling out

**Provider abstraction over hard Azure coupling.** Every AI call goes
through `app/providers/*`, which picks an Azure implementation when
credentials are present and a deterministic local implementation
otherwise. This means the repo is reviewable and testable by anyone
without an Azure subscription, while the production path (Azure OpenAI
+ Azure AI Document Intelligence) is a config change, not a rewrite —
directly matching the job spec's Azure AI Services / Azure OpenAI
requirement.

**Retrieval kept swappable, not hard-wired to a vector DB.** The RAG
engine's retrieval step is isolated behind `RAGEngine.retrieve()`.
Swapping the TF-IDF baseline for Azure AI Search + Azure OpenAI
embeddings — or Dataverse as the document source — touches one file.

**Explainable anomaly detection.** A per-route z-score was chosen over
an unsupervised black-box model so a finance reviewer can see exactly
why an invoice was flagged, in one sentence, without a model
interpretability layer bolted on afterward.

**MLOps as first-class, not an afterthought.** Training is a script,
not a notebook; runs are logged to MLflow (params, metrics, model
artifact); drift detection is a pure function with its own unit tests,
ready to be scheduled as a periodic GitHub Actions job or Azure ML
pipeline step.

## Integration points into the existing Microsoft stack (per job spec)

| Job spec requirement | How this repo addresses it |
|---|---|
| Power Platform / AI Builder / Power Pages | `/ask` and `/predict-delay` are plain REST endpoints — callable from a Power Automate HTTP action or a Power Apps custom connector without any code changes here |
| Power BI natural-language Q&A | `/ask` is designed to sit behind a Power BI "Q&A visual" via a custom data connector, or behind a Copilot Studio topic that calls the REST API as an action |
| Copilot Studio agents | The RAG engine's system prompt and retrieval logic can be reused as the "generative answers" data source for a Copilot Studio agent |
| Azure AI Foundry | `AzureOpenAIProvider` targets an Azure OpenAI resource; migrating to an AI Foundry project endpoint is a config change to `app/config.py` |
| MLOps / CI-CD / drift detection | `.github/workflows/ci.yml`, `app/services/drift_monitor.py`, MLflow tracking in `scripts/train_delay_model.py` |
