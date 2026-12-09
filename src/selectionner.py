from pathlib import Path
from time import perf_counter
import json
import joblib
import yaml
import mlflow
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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

business = params["business"]

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-Model-Selection")

val = pd.read_csv(ROOT / "data/processed/validation.csv")

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

X = val[features]
y = val["Class"]

budget = business["daily_alert_budget"]
volume = business["expected_daily_transactions"]

k = min(len(val), int(len(val) * budget / volume))

paths = {
    "logistic_regression":
        ROOT / "models/baselines/logistic_regression.pkl",

    "random_forest":
        ROOT / "models/baselines/random_forest.pkl",

    "flaml":
        ROOT / "models/automl/flaml_model.pkl"
}

results = {}
loaded_models = {}

def find_threshold(scores, k):

    scores = np.asarray(scores, dtype=np.float64)

    values, counts = np.unique(
        scores, return_counts=True
    )

    values = values[::-1]
    counts = counts[::-1]

    cumulative = np.cumsum(counts)

    valid = np.where(cumulative <= k)[0]

    if len(valid) == 0:
        return float(np.nextafter(values[0], np.inf))

    return float(values[valid[-1]])

def measure_latency(model, X):

    samples = X.sample(
        n=min(300, len(X)),
        random_state=42
    ).reset_index(drop=True)

    rows = [
        samples.iloc[[i]]
        for i in range(len(samples))
    ]

    for row in rows[:20]:
        model.predict_proba(row)

    times = []

    for row in rows:

        start = perf_counter()

        model.predict_proba(row)

        times.append(
            (perf_counter() - start) * 1000
        )

    return {
        "latency_mean_ms": float(np.mean(times)),
        "latency_p95_ms": float(np.percentile(times, 95)),
        "latency_p99_ms": float(np.percentile(times, 99)),
        "latency_max_ms": float(np.max(times))
    }

for name, path in paths.items():

    print(f"\n===== {name.upper()} =====")

    model = joblib.load(path)

    # Reduce parallelism overhead for single predictions
    if "n_jobs" in model.get_params():
        model.set_params(n_jobs=1)

    loaded_models[name] = model

    scores = np.asarray(
        model.predict_proba(X)[:, 1],
        dtype=np.float64
    )

    threshold = find_threshold(scores, k)

    pred = (scores >= threshold).astype(int)

    alerts = int(pred.sum())

    assert alerts <= k, "Alert budget exceeded"

    tn, fp, fn, tp = confusion_matrix(
        y, pred, labels=[0, 1]
    ).ravel()

    latency = measure_latency(model, X)

    metrics = {
        "average_precision": float(
            average_precision_score(y, scores)
        ),
        "roc_auc": float(
            roc_auc_score(y, scores)
        ),
        "precision": float(
            precision_score(y, pred, zero_division=0)
        ),
        "recall": float(
            recall_score(y, pred, zero_division=0)
        ),
        "f1": float(
            f1_score(y, pred, zero_division=0)
        ),
        "threshold": threshold,
        "alerts": alerts,
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_negatives": int(tn),
        "model_size_bytes": path.stat().st_size,
        **latency
    }

    results[name] = metrics

    with mlflow.start_run(run_name=name):

        mlflow.log_params({
            "model": name,
            "validation_alert_budget": k,
            "daily_alert_budget": budget
        })

        mlflow.log_metrics(metrics)

    print(json.dumps(metrics, indent=4))

eligible = [
    name for name, metrics in results.items()
    if metrics["alerts"] <= k
    and metrics["latency_p99_ms"] <
        business["max_latency_ms"]
]

report_dir = ROOT / "reports"

table = pd.DataFrame(results).T

table.to_csv(
    report_dir / "model_comparison.csv"
)

with open(report_dir / "model_comparison.json", "w") as f:
    json.dump(results, f, indent=4)

# Model performance chart
columns = [
    "average_precision",
    "precision",
    "recall",
    "f1"
]

ax = table[columns].plot(
    kind="bar",
    figsize=(12, 6)
)

ax.set_title("FraudGuard AI - Model Performance")
ax.set_ylabel("Score")
ax.set_ylim(0, 1)
plt.xticks(rotation=0)
plt.tight_layout()

plt.savefig(
    report_dir / "comparaison_modeles.png",
    dpi=200
)

plt.close()

# Latency chart
ax = table[[
    "latency_mean_ms",
    "latency_p95_ms",
    "latency_p99_ms"
]].plot(
    kind="bar",
    figsize=(12, 6)
)

ax.set_title("FraudGuard AI - Inference Latency")
ax.set_ylabel("Milliseconds")
plt.xticks(rotation=0)
plt.tight_layout()

plt.savefig(
    report_dir / "comparaison_latence.png",
    dpi=200
)

plt.close()

if not eligible:
    raise RuntimeError("No eligible model")

# Priority: recall, average precision, then latency
best = max(
    eligible,
    key=lambda name: (
        results[name]["recall"],
        results[name]["average_precision"],
        -results[name]["latency_p99_ms"]
    )
)

candidate_dir = ROOT / "models/candidate"
candidate_dir.mkdir(parents=True, exist_ok=True)

joblib.dump(
    loaded_models[best],
    candidate_dir / "model.pkl"
)

metadata = {
    "selected_model": best,
    "features": features,
    "daily_alert_budget": budget,
    "validation_alert_budget": k,
    **results[best]
}

with open(candidate_dir / "metadata.json", "w") as f:
    json.dump(metadata, f, indent=4)

print("\n===== BEST MODEL =====")
print(json.dumps(metadata, indent=4))

print("\nModel selection completed.")
print("Test dataset remains untouched.")
