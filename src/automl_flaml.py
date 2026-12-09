from pathlib import Path
from time import perf_counter
import json
import yaml
import joblib
import mlflow
import numpy as np
import pandas as pd

from flaml import AutoML
from sklearn.base import clone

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
business = params["business"]

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-AutoML")

train = pd.read_csv(ROOT / "data/processed/train.csv")
val = pd.read_csv(ROOT / "data/processed/validation.csv")

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

X_train = train[features]
y_train = train["Class"]

X_val = val[features]
y_val = val["Class"]

# Internal chronological split for AutoML tuning
cutoff = train.iloc[int(len(train) * 0.80)]["Time"]

search_train = train[train["Time"] < cutoff]
search_val = train[train["Time"] >= cutoff]

assert search_train["Class"].nunique() == 2
assert search_val["Class"].nunique() == 2

model_dir = ROOT / "models/automl"
model_dir.mkdir(parents=True, exist_ok=True)

automl = AutoML()

settings = {
    "time_budget": params["automl"]["time_budget"],
    "metric": params["automl"]["metric"],
    "task": "classification",
    "estimator_list": ["lgbm", "xgboost"],
    "eval_method": "holdout",
    "retrain_full": False,
    "seed": seed,
    "n_jobs": 4,
    "verbose": 2,
    "mlflow_logging": False
}

with mlflow.start_run(run_name="FLAML-AutoML"):

    start = perf_counter()

    automl.fit(
        X_train=search_train[features],
        y_train=search_train["Class"],
        X_val=search_val[features],
        y_val=search_val["Class"],
        **settings
    )

    # Refit the selected configuration on all training data
    model = clone(automl.model.estimator)
    model.fit(X_train, y_train)

    training_seconds = perf_counter() - start

    if "n_jobs" in model.get_params():
        model.set_params(n_jobs=1)

    scores = model.predict_proba(X_val)[:, 1]

    budget = business["daily_alert_budget"]
    volume = business["expected_daily_transactions"]

    k = min(len(val), int(len(val) * budget / volume))

    if k < 1:
        raise ValueError("Invalid alert budget")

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
        "true_negatives": int(tn),
        "training_seconds": training_seconds
    }

    model_path = model_dir / "flaml_model.pkl"

    joblib.dump(model, model_path)

    mlflow.log_params({
        "best_estimator": automl.best_estimator,
        "time_budget": settings["time_budget"],
        "metric": settings["metric"],
        "seed": seed,
        "daily_alert_budget": budget,
        "validation_alert_budget": k
    })

    mlflow.log_dict(
        automl.best_config,
        "best_config.json"
    )

    mlflow.log_metrics(metrics)

    mlflow.log_artifact(
        str(model_path),
        artifact_path="models"
    )

    result = {
        "model": "flaml",
        "best_estimator": automl.best_estimator,
        "best_config": automl.best_config,
        "model_size_bytes": model_path.stat().st_size,
        **metrics,
        "run_id": mlflow.active_run().info.run_id
    }

    with open(ROOT / "reports/automl_metrics.json", "w") as f:
        json.dump(result, f, indent=4, default=str)

    print("\n===== FLAML RESULTS =====")
    print(json.dumps(result, indent=4, default=str))

print("\nAutoML completed successfully.")
print("Test dataset remains untouched.")
