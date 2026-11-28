"""
Generates a synthetic shipment dataset so the delay-prediction model can
be trained and tested without any real (and sensitive) AGL operational
data. Columns are deliberately named to match the feature set the AGL
job spec calls out: route distance, carrier reliability, customs flags,
port congestion, weather risk -> binary delay outcome.

Run: python scripts/generate_synthetic_data.py
"""
import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
N = 4000


def generate(n: int = N) -> pd.DataFrame:
    route_distance_km = RNG.uniform(50, 12000, n)
    carrier_on_time_rate = RNG.beta(8, 2, n)  # skewed toward reliable carriers
    customs_flagged = RNG.binomial(1, 0.12, n).astype(bool)
    port_congestion_index = RNG.beta(2, 5, n)
    weather_risk_index = RNG.beta(2, 6, n)

    # Latent delay probability as a function of the features, plus noise —
    # gives the model something real to learn without hand-labelling.
    logit = (
        -2.0
        + 0.00015 * route_distance_km
        - 3.0 * carrier_on_time_rate
        + 1.8 * customs_flagged
        + 3.2 * port_congestion_index
        + 2.5 * weather_risk_index
    )
    prob = 1 / (1 + np.exp(-logit))
    delayed = RNG.binomial(1, prob)

    return pd.DataFrame(
        {
            "route_distance_km": route_distance_km.round(1),
            "carrier_on_time_rate": carrier_on_time_rate.round(3),
            "customs_flagged": customs_flagged,
            "port_congestion_index": port_congestion_index.round(3),
            "weather_risk_index": weather_risk_index.round(3),
            "delayed": delayed,
        }
    )


if __name__ == "__main__":
    df = generate()
    out_path = "data/synthetic_shipments.csv"
    df.to_csv(out_path, index=False)
    print(f"Wrote {len(df)} rows to {out_path} (delay rate: {df['delayed'].mean():.2%})")
