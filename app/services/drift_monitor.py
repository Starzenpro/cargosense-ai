"""
Population Stability Index (PSI) drift check between the training
distribution and a new batch of production features.

Job-spec mapping: "Implement MLOps practices including... monitoring,
drift detection, and responsible retraining." Wired into CI as a
scheduled check in a real deployment (see docs/architecture.md); exposed
here as a small, independently-testable function rather than buried in
a notebook.
"""
from __future__ import annotations

import numpy as np


def _psi_for_feature(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    breakpoints = np.quantile(expected, np.linspace(0, 1, bins + 1))
    breakpoints[0], breakpoints[-1] = -np.inf, np.inf
    expected_pct = np.histogram(expected, breakpoints)[0] / len(expected)
    actual_pct = np.histogram(actual, breakpoints)[0] / len(actual)
    expected_pct = np.clip(expected_pct, 1e-4, None)
    actual_pct = np.clip(actual_pct, 1e-4, None)
    return float(np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct)))


def compute_drift_report(
    baseline: dict[str, np.ndarray], current: dict[str, np.ndarray], threshold: float
) -> dict:
    report = {}
    for feature, expected_values in baseline.items():
        if feature not in current:
            continue
        psi = _psi_for_feature(np.asarray(expected_values), np.asarray(current[feature]))
        report[feature] = {
            "psi": round(psi, 4),
            "drifted": psi >= threshold,
            "severity": "high" if psi >= 0.25 else ("moderate" if psi >= threshold else "none"),
        }
    return report
