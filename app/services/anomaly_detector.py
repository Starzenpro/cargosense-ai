"""
Invoice anomaly detection.

Job-spec mapping: "Enhance Power BI reporting with AI-driven insights,
forecasting, anomaly detection". This is a lightweight statistical
detector (per-route z-score) chosen deliberately over a black-box model:
finance/ops stakeholders can audit *why* an invoice was flagged, which
matters for the spec's "practical, secure, ethically governed" framing
and for POPIA-adjacent explainability expectations (see
docs/responsible_ai.md).
"""
from __future__ import annotations


class AnomalyDetector:
    def __init__(self, z_threshold: float = 2.5) -> None:
        self._z_threshold = z_threshold

    def check(self, invoice_amount: float, route_avg_amount: float, route_std_amount: float) -> dict:
        std = route_std_amount if route_std_amount > 0 else 1e-6
        z = (invoice_amount - route_avg_amount) / std
        is_anomalous = abs(z) >= self._z_threshold
        direction = "above" if z > 0 else "below"
        reason = (
            f"Invoice is {abs(z):.2f} standard deviations {direction} the route average "
            f"(threshold: {self._z_threshold})."
            if is_anomalous
            else "Within normal range for this route."
        )
        return {"is_anomalous": is_anomalous, "z_score": round(z, 3), "reason": reason}
