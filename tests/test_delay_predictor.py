import numpy as np
import pytest

from app.services.delay_predictor import DelayPredictor, risk_tier
from app.services.drift_monitor import compute_drift_report


def test_raises_clear_error_when_model_not_trained(tmp_path):
    predictor = DelayPredictor(model_path=str(tmp_path / "does_not_exist.joblib"))
    assert predictor.is_loaded is False
    with pytest.raises(RuntimeError, match="train_delay_model"):
        predictor.predict(
            route_distance_km=1000,
            carrier_on_time_rate=0.9,
            customs_flagged=False,
            port_congestion_index=0.2,
            weather_risk_index=0.1,
        )


@pytest.mark.parametrize(
    "prob,expected",
    [(0.1, "low"), (0.45, "medium"), (0.8, "high")],
)
def test_risk_tier_boundaries(prob, expected):
    assert risk_tier(prob) == expected


def test_drift_report_flags_shifted_feature():
    rng = np.random.default_rng(0)
    baseline = {"port_congestion_index": rng.beta(2, 5, 2000)}
    # current batch drawn from a very different distribution -> should drift
    current = {"port_congestion_index": rng.beta(6, 2, 2000)}
    report = compute_drift_report(baseline, current, threshold=0.2)
    assert report["port_congestion_index"]["drifted"] is True


def test_drift_report_no_drift_for_identical_distribution():
    rng = np.random.default_rng(0)
    baseline = {"weather_risk_index": rng.beta(2, 6, 2000)}
    current = {"weather_risk_index": baseline["weather_risk_index"].copy()}
    report = compute_drift_report(baseline, current, threshold=0.2)
    assert report["weather_risk_index"]["drifted"] is False
