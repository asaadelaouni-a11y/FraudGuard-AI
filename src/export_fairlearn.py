from pathlib import Path
import json

import mlflow
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "models/candidate/metadata.json") as f:
    metadata = json.load(f)

features = metadata["features"]
threshold = float(metadata["threshold"])

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))

model = mlflow.sklearn.load_model(
    "models:/FraudGuard-Fraud-Detection/1"
)

val = pd.read_csv(
    ROOT / "data/processed/validation.csv"
)

scores = model.predict_proba(
    val[features]
)[:, 1]

pred = (scores >= threshold).astype(int)

budget = int(metadata["validation_alert_budget"])

assert int(pred.sum()) <= budget

result = pd.DataFrame({
    "Amount": val["Amount"],
    "actual_class": val["Class"].astype(int),
    "predicted_class": pred,
    "risk_score": scores
})

result.to_csv(
    ROOT / "reports/fairlearn_input.csv",
    index=False
)

print("Model version: 1")
print("Threshold:", threshold)
print("Transactions:", len(result))
print("Alerts:", int(pred.sum()))
print("Predictions exported successfully")
