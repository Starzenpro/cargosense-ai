"""
Trains the shipment delay-risk classifier and logs the run to MLflow
(local file store by default — point MLFLOW_TRACKING_URI at a hosted
server, e.g. Azure ML or Databricks, in production).

Run: python scripts/train_delay_model.py
"""
import os
import sys

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings
from app.services.delay_predictor import FEATURE_ORDER, MODEL_PATH

settings = get_settings()

try:
    import mlflow

    MLFLOW_AVAILABLE = True
except ImportError:  # keep training runnable even if mlflow isn't installed
    MLFLOW_AVAILABLE = False


def main() -> None:
    data_path = os.path.join(settings.data_dir, "synthetic_shipments.csv")
    if not os.path.exists(data_path):
        raise SystemExit("Run scripts/generate_synthetic_data.py first.")

    df = pd.read_csv(data_path)
    X = df[FEATURE_ORDER].astype({"customs_flagged": "float"})
    y = df["delayed"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    params = {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.08, "random_state": 42}
    model = XGBClassifier(**params, eval_metric="logloss")

    if MLFLOW_AVAILABLE:
        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        mlflow.set_experiment("cargosense-delay-model")
        run_ctx = mlflow.start_run()
    else:
        run_ctx = None

    model.fit(X_train, y_train)
    proba = model.predict_proba(X_test)[:, 1]
    preds = (proba >= 0.5).astype(int)

    metrics = {
        "auc": roc_auc_score(y_test, proba),
        "accuracy": accuracy_score(y_test, preds),
        "f1": f1_score(y_test, preds),
    }

    if MLFLOW_AVAILABLE:
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        mlflow.xgboost.log_model(model, "model")
        run_ctx.__exit__(None, None, None) if hasattr(run_ctx, "__exit__") else mlflow.end_run()

    os.makedirs(settings.model_dir, exist_ok=True)
    joblib.dump(model, MODEL_PATH)

    print("Training complete.")
    for k, v in metrics.items():
        print(f"  {k}: {v:.4f}")
    print(f"Model saved to {MODEL_PATH}")


if __name__ == "__main__":
    main()
