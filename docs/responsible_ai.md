# Responsible AI & Governance

Maps to the job spec's "AI Governance, Ethics and Risk" section.

## Principles applied in this repo

**Transparency.** Every AI-touched response identifies which engine
produced it (`engine` field on `/ask`, `/extract-document`) so a
reviewer always knows whether an answer came from Azure OpenAI or the
local fallback, and can weight trust accordingly.

**Accountability.** Model versioning (`MODEL_VERSION` constant,
returned on every `/predict-delay` call) means any downstream decision
can be traced back to the exact model that produced it — a prerequisite
for the "named process owner" style controls used in regulated
automation.

**Privacy (POPIA-aligned).** The synthetic training data contains no
real personal information. If this were extended to real shipment
data, shipper/consignee personal details (names, ID/passport numbers)
should be tokenised or excluded from any model-training feature set —
only operational metadata (route, timing, weight, flags) belongs in
`FEATURE_ORDER`. `docs/model_card.md` flags this as a precondition for
using real data.

**Human oversight.** The delay classifier and anomaly detector are
explicitly framed as triage aids (see model card "Intended use") —
outputs surface a probability and a reason string, not an automated
action. Any workflow that would auto-notify a customer or auto-adjust
an invoice based on these outputs should sit behind an explicit
approval step, consistent with the "guardrails for generative AI
solutions" requirement.

**Hallucination guardrails on the RAG copilot.** The system prompt
instructs the model to answer only from retrieved context and to say
so when it doesn't know, rather than improvise (see
`app/services/rag_engine.py::SYSTEM_PROMPT`). The `/ask` endpoint
returns `sources` alongside every answer so a user can verify the
grounding.

## Pre-production checklist (for a real AGL deployment)

- [ ] Replace synthetic training data with a governed extract of real
      shipment history; document the extract's date range and any
      known biases (e.g. under-representation of a specific trade lane)
- [ ] Confirm PII fields are excluded from model features and from the
      RAG knowledge base
- [ ] Assign a named process owner and data steward for this system
- [ ] Add access controls (this repo ships no auth — an API gateway or
      Azure AD App Registration should front the FastAPI service in
      production)
- [ ] Schedule the drift monitor as a recurring job and define an
      escalation path when PSI crosses threshold
