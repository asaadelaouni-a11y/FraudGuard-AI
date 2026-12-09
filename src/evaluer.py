from pathlib import Path
import json
import joblib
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
    accuracy_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
    PrecisionRecallDisplay,
    RocCurveDisplay
)

ROOT = Path(__file__).resolve().parents[1]

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-Final-Evaluation")

candidate = ROOT / "models/candidate"
reports = ROOT / "reports"

model = joblib.load(candidate / "model.pkl")

with open(candidate / "metadata.json") as f:
    metadata = json.load(f)

features = metadata["features"]
threshold = float(metadata["threshold"])

test = pd.read_csv(
    ROOT / "data/processed/test.csv"
)

X_test = test[features]
y_test = test["Class"]

print("Selected model:", metadata["selected_model"])
print("Test transactions:", len(test))
print("Real frauds:", int(y_test.sum()))
print("Frozen threshold:", threshold)

scores = np.asarray(
    model.predict_proba(X_test)[:, 1],
    dtype=np.float64
)

pred = (scores >= threshold).astype(int)

tn, fp, fn, tp = confusion_matrix(
    y_test, pred, labels=[0, 1]
).ravel()

alerts = int(pred.sum())

metrics = {
    "accuracy": float(
        accuracy_score(y_test, pred)
    ),
    "average_precision": float(
        average_precision_score(y_test, scores)
    ),
    "roc_auc": float(
        roc_auc_score(y_test, scores)
    ),
    "precision": float(
        precision_score(y_test, pred, zero_division=0)
    ),
    "recall": float(
        recall_score(y_test, pred, zero_division=0)
    ),
    "f1": float(
        f1_score(y_test, pred, zero_division=0)
    ),
    "threshold": threshold,
    "test_transactions": len(test),
    "alerts": alerts,
    "alert_rate": alerts / len(test),
    "true_positives": int(tp),
    "false_positives": int(fp),
    "false_negatives": int(fn),
    "true_negatives": int(tn)
}

with mlflow.start_run(run_name="Final-Test"):

    mlflow.log_params({
        "model": metadata["selected_model"],
        "threshold": threshold,
        "dataset": "independent_chronological_test"
    })

    mlflow.log_metrics(metrics)

    # Confusion matrix
    ConfusionMatrixDisplay.from_predictions(
        y_test,
        pred,
        labels=[0, 1],
        display_labels=["Normal", "Fraud"],
        cmap="Blues"
    )

    plt.title("FraudGuard AI - Final Confusion Matrix")
    plt.tight_layout()
    plt.savefig(
        reports / "test_confusion_matrix.png",
        dpi=200
    )
    plt.close()

    # Precision-Recall curve
    PrecisionRecallDisplay.from_predictions(
        y_test,
        scores
    )

    plt.axhline(
        y=float(y_test.mean()),
        linestyle="--",
        color="gray",
        label="Random baseline"
    )

    plt.title("FraudGuard AI - Precision Recall Curve")
    plt.legend()
    plt.tight_layout()
    plt.savefig(
        reports / "test_precision_recall.png",
        dpi=200
    )
    plt.close()

    # ROC curve
    RocCurveDisplay.from_predictions(
        y_test,
        scores
    )

    plt.plot(
        [0, 1], [0, 1],
        linestyle="--",
        color="gray"
    )

    plt.title("FraudGuard AI - ROC Curve")
    plt.tight_layout()
    plt.savefig(
        reports / "test_roc_curve.png",
        dpi=200
    )
    plt.close()

    with open(reports / "test_metrics.json", "w") as f:
        json.dump(metrics, f, indent=4)

    for name in [
        "test_confusion_matrix.png",
        "test_precision_recall.png",
        "test_roc_curve.png",
        "test_metrics.json"
    ]:
        mlflow.log_artifact(str(reports / name))

print("\n===== FINAL TEST RESULTS =====")
print(json.dumps(metrics, indent=4))

print("\nFinal evaluation completed.")
print("Threshold unchanged.")
print("No retraining on test data.")
