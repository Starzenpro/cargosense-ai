# Model Card — Shipment Delay Risk Classifier

**Model version:** delay-model-v1 · **Type:** XGBoost binary classifier · **Owner:** AI Engineering

## Intended use
Estimate the probability that an in-transit shipment will arrive later
than scheduled, to prioritise proactive customer communication and
carrier follow-up. Output is a probability + risk tier (low/medium/
high), not a guarantee — it is a triage aid for ops staff, not an
automated decision that changes a shipment's status without review.

## Training data
Synthetic (`scripts/generate_synthetic_data.py`), generated because no
real AGL operational data is available in this portfolio context. The
feature set and causal structure are designed to mirror realistic
freight delay drivers (route distance, carrier reliability, customs
flags, port congestion, weather risk) so that swapping in real
historical shipment data requires no code changes — only replacing the
CSV the training script reads from `data/synthetic_shipments.csv`.

## Features
`route_distance_km`, `carrier_on_time_rate`, `customs_flagged`,
`port_congestion_index`, `weather_risk_index`.

## Evaluation (on synthetic hold-out, 20%)
ROC-AUC ≈ 0.72, accuracy ≈ 0.80, F1 ≈ 0.26 on the minority (delayed)
class at a 0.5 threshold. The F1 score reflects both the synthetic
class imbalance (~20% delayed) and the 0.5 threshold choice; the
risk-tier bucketing in `risk_tier()` is designed to be used instead of
a single hard cutoff so ops can triage the "medium" band manually
rather than relying on one threshold.

## Known limitations
- Trained on synthetic data — real-world performance must be
  re-evaluated once historical AGL shipment data is available, and this
  model should not be trusted for production decisions until then.
- No temporal/seasonal features yet (e.g. peak-season effects); a
  natural next iteration once real data provides that signal.

## Monitoring
`app/services/drift_monitor.py` computes Population Stability Index
per feature between the training distribution and a live batch;
`DRIFT_PSI_THRESHOLD` (default 0.2) controls the alert threshold —
mirrors the job spec's "monitoring, drift detection, and responsible
retraining" MLOps requirement.

## Responsible AI notes
See `docs/responsible_ai.md` for governance, fairness, and POPIA
considerations that apply once this model is trained on real personal/
commercial shipment data.
