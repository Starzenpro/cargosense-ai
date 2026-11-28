"""
Shipment delay-risk classifier.

Job-spec mapping: "Develop predictive models, classification systems...
Manage the full AI solution lifecycle: data exploration, model
development, testing, deployment, monitoring, and continuous
improvement." This module is the "model development + serving" half;
scripts/train_delay_model.py is "data exploration + training +
MLflow tracking"; app/services/drift_monitor.py (see docs/architecture.md)
covers "monitoring, drift detection".
"""
from __future__ import annotations

import os

import joblib
import numpy as np

from app.config import get_settings

settings = get_settings()

FEATURE_ORDER = [
    "route_distance_km",
    "carrier_on_time_rate",
    "customs_flagged",
    "port_congestion_index",
    "weather_risk_index",
]

MODEL_PATH = os.path.join(settings.model_dir, "delay_model.joblib")
MODEL_VERSION = "delay-model-v1"


def risk_tier(probability: float) -> str:
    if probability < 0.3:
        return "low"
    if probability < 0.6:
        return "medium"
    return "high"


class DelayPredictor:
    def __init__(self, model_path: str = MODEL_PATH) -> None:
        self._model_path = model_path
        self._model = None
        if os.path.exists(model_path):
            self._model = joblib.load(model_path)

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def predict(
        self,
        route_distance_km: float,
        carrier_on_time_rate: float,
        customs_flagged: bool,
        port_congestion_index: float,
        weather_risk_index: float,
    ) -> dict:
        if self._model is None:
            raise RuntimeError(
                "Delay model not trained yet. Run `python scripts/train_delay_model.py` first."
            )
        row = np.array(
            [[
                route_distance_km,
                carrier_on_time_rate,
                float(customs_flagged),
                port_congestion_index,
                weather_risk_index,
            ]]
        )
        proba = float(self._model.predict_proba(row)[0][1])
        return {
            "delay_probability": round(proba, 4),
            "risk_tier": risk_tier(proba),
            "model_version": MODEL_VERSION,
        }
