from pathlib import Path
from time import perf_counter
import json

import h2o
import numpy as np

from h2o.automl import H2OAutoML

from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "models/candidate/metadata.json") as f:
    metadata = json.load(f)

features = metadata["features"]
budget = int(metadata["validation_alert_budget"])

h2o.init(
    ip="127.0.0.1",
    port=54325,
    name="fraudguard-h2o",
    nthreads=2,
    max_mem_size="1G"
)

train = h2o.import_file(
    str(ROOT / "data/processed/train.csv")
)

val = h2o.import_file(
    str(ROOT / "data/processed/validation.csv")
)

train["Class"] = train["Class"].asfactor()
val["Class"] = val["Class"].asfactor()

print("Train:", train.shape)
print("Validation:", val.shape)
print("Alert budget:", budget)

aml = H2OAutoML(
    max_runtime_secs=180,
    max_models=4,
    nfolds=0,
    seed=42,
    sort_metric="AUCPR",
    stopping_metric="AUCPR",
    balance_classes=False,
    include_algos=["GLM", "GBM", "DRF"],
    verbosity="info"
)

start = perf_counter()

aml.train(
    x=features,
    y="Class",
    training_frame=train,
    validation_frame=val,
    leaderboard_frame=val
)

training_seconds = perf_counter() - start

leaderboard = aml.leaderboard.as_data_frame()

print("\n===== H2O LEADERBOARD =====")
print(leaderboard.to_string(index=False))

leaderboard.to_csv(
    ROOT / "reports/h2o_leaderboard.csv",
    index=False
)

y = val["Class"].as_data_frame().iloc[:, 0].astype(int).to_numpy()


def find_threshold(scores, k):

    values, counts = np.unique(
        scores,
        return_counts=True
    )

    values = values[::-1]
    counts = counts[::-1]

    valid = np.flatnonzero(
        np.cumsum(counts) <= k
    )

    if len(valid) == 0:
        return float(
            np.nextafter(values[0], np.inf)
        )

    return float(values[valid[-1]])


results = {}

for model_id in leaderboard["model_id"]:

    model = h2o.get_model(model_id)

    predictions = model.predict(
        val[features]
    ).as_data_frame()

    scores = predictions["p1"].to_numpy(
        dtype=np.float64
    )

    threshold = find_threshold(scores, budget)

    pred = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y, pred, labels=[0, 1]
    ).ravel()

    metrics = {
        "algorithm": model.algo,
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
        "alerts": int(pred.sum()),
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_negatives": int(tn)
    }

    assert metrics["alerts"] <= budget

    results[model_id] = metrics

    print("\nMODEL:", model_id)
    print(json.dumps(metrics, indent=4))

best_id = max(
    results,
    key=lambda name: (
        results[name]["recall"],
        results[name]["average_precision"],
        -results[name]["alerts"]
    )
)

best_model = h2o.get_model(best_id)

model_dir = ROOT / "models/h2o"
model_dir.mkdir(parents=True, exist_ok=True)

model_path = h2o.save_model(
    model=best_model,
    path=str(model_dir),
    force=True
)

summary = {
    "selected_model": best_id,
    "h2o_version": h2o.__version__,
    "features": features,
    "validation_alert_budget": budget,
    "training_seconds": training_seconds,
    "model_path": str(
        Path(model_path).relative_to(ROOT)
    ),
    "metrics": results[best_id],
    "all_models": results
}

with open(
    ROOT / "reports/h2o_metrics.json",
    "w"
) as f:
    json.dump(summary, f, indent=4)

print("\n===== BEST H2O MODEL =====")
print(json.dumps(summary["metrics"], indent=4))

print("\nModel saved:", model_path)
print("H2O AutoML completed successfully")
print("Test dataset remains untouched")
print("Current production service unchanged")
