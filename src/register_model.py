from pathlib import Path
import json
import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from mlflow import MlflowClient
from mlflow.models import infer_signature

ROOT = Path(__file__).resolve().parents[1]

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-Registry")

model = joblib.load(
    ROOT / "models/candidate/model.pkl"
)

with open(ROOT / "models/candidate/metadata.json") as f:
    metadata = json.load(f)

with open(ROOT / "reports/test_metrics.json") as f:
    metrics = json.load(f)

features = metadata["features"]
threshold = float(metadata["threshold"])

train = pd.read_csv(
    ROOT / "data/processed/train.csv",
    nrows=5
)

example = train[features]

signature = infer_signature(
    example,
    model.predict_proba(example)
)

model_name = "FraudGuard-Fraud-Detection"

with mlflow.start_run(run_name="Register-Candidate"):

    mlflow.log_params({
        "selected_model": metadata["selected_model"],
        "threshold": threshold,
        "daily_alert_budget": metadata["daily_alert_budget"]
    })

    mlflow.log_metrics(metrics)

    mlflow.log_artifact(
        str(ROOT / "models/candidate/metadata.json")
    )

    model_info = mlflow.sklearn.log_model(
        sk_model=model,
        name="fraud_model",
        signature=signature,
        input_example=example,
        pyfunc_predict_fn="predict_proba",
        metadata=metadata
    )

    registered = mlflow.register_model(
        model_info.model_uri,
        model_name
    )

client = MlflowClient()

client.set_model_version_tag(
    model_name,
    registered.version,
    "status",
    "candidate"
)

client.set_registered_model_alias(
    model_name,
    "candidate",
    registered.version
)

uri = f"models:/{model_name}@candidate"

loaded = mlflow.sklearn.load_model(uri)

original_scores = model.predict_proba(example)
loaded_scores = loaded.predict_proba(example)

np.testing.assert_allclose(
    original_scores,
    loaded_scores
)

print("\n===== MODEL REGISTRY =====")
print("Model:", model_name)
print("Version:", registered.version)
print("Alias: candidate")
print("URI:", uri)
print("Threshold:", threshold)
print("Prediction verification: OK")

registry_info = {
    "model_name": model_name,
    "version": str(registered.version),
    "alias": "candidate",
    "model_uri": uri,
    "threshold": threshold
}

with open(ROOT / "reports/registry_info.json", "w") as f:
    json.dump(registry_info, f, indent=4)

print("\nModel registration completed.")
