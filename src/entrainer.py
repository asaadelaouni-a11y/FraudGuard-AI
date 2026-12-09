from pathlib import Path
import json
import pandas as pd
import numpy as np
import yaml
import joblib
import mlflow

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "params.yaml") as f:
    params = yaml.safe_load(f)

seed = params["project"]["random_state"]
training = params["training"]
business = params["business"]

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-Baselines")

train = pd.read_csv(ROOT / "data/processed/train.csv")
val = pd.read_csv(ROOT / "data/processed/validation.csv")

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

X_train = train[features]
y_train = train["Class"]

X_val = val[features]
y_val = val["Class"]

models = {
    "logistic_regression": Pipeline([
        ("scaler", StandardScaler()),
        ("classifier", LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=seed
        ))
    ]),

    "random_forest": RandomForestClassifier(
        n_estimators=training["n_estimators"],
        max_depth=training["max_depth"],
        class_weight=training["class_weight"],
        random_state=seed,
        n_jobs=-1
    )
}

model_dir = ROOT / "models/baselines"
model_dir.mkdir(parents=True, exist_ok=True)

budget = business["daily_alert_budget"]
volume = business["expected_daily_transactions"]

k = min(len(val), int(len(val) * budget / volume))

if k < 1:
    raise ValueError("Budget de validation insuffisant")

results = {}

for name, model in models.items():

    print(f"\n===== {name.upper()} =====")

    with mlflow.start_run(run_name=name):

        model.fit(X_train, y_train)

        scores = model.predict_proba(X_val)[:, 1]

        ordered = np.sort(scores)[::-1]
        threshold = float(ordered[k - 1])

        if np.sum(scores >= threshold) > k:
            threshold = float(
                np.nextafter(threshold, np.inf)
            )

        pred = (scores >= threshold).astype(int)

        tn, fp, fn, tp = confusion_matrix(
            y_val, pred, labels=[0, 1]
        ).ravel()

        metrics = {
            "average_precision": float(
                average_precision_score(y_val, scores)
            ),
            "roc_auc": float(
                roc_auc_score(y_val, scores)
            ),
            "precision": float(
                precision_score(y_val, pred, zero_division=0)
            ),
            "recall": float(
                recall_score(y_val, pred, zero_division=0)
            ),
            "f1": float(
                f1_score(y_val, pred, zero_division=0)
            ),
            "threshold": threshold,
            "alerts": int(pred.sum()),
            "true_positives": int(tp),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_negatives": int(tn)
        }

        mlflow.log_params({
            "model": name,
            "random_state": seed,
            "features": len(features),
            "daily_alert_budget": budget,
            "validation_alert_budget": k
        })

        mlflow.log_metrics(metrics)

        model_path = model_dir / f"{name}.pkl"

        joblib.dump(model, model_path)

        mlflow.log_artifact(
            str(model_path),
            artifact_path="models"
        )

        results[name] = {
            **metrics,
            "run_id": mlflow.active_run().info.run_id
        }

        print(json.dumps(metrics, indent=4))

with open(ROOT / "reports/baseline_metrics.json", "w") as f:
    json.dump(results, f, indent=4)

print("\nEntrainement termine avec succes.")
print("Budget validation :", k)
print("Le jeu de test reste intact.")
