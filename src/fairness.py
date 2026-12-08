from pathlib import Path
import json

import fairlearn
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from fairlearn.metrics import (
    MetricFrame,
    selection_rate,
    true_positive_rate,
    false_positive_rate
)

from sklearn.metrics import accuracy_score

ROOT = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    ROOT / "reports/fairlearn_input.csv"
)

y = df["actual_class"].astype(int)
pred = df["predicted_class"].astype(int)

groups = pd.cut(
    df["Amount"],
    bins=[-np.inf, 50, 200, np.inf],
    labels=["Low", "Medium", "High"]
).astype(str)


def fraud_count(y_true, y_pred):
    return int(np.sum(np.asarray(y_true) == 1))


def normal_count(y_true, y_pred):
    return int(np.sum(np.asarray(y_true) == 0))


def safe_recall(y_true, y_pred):
    if fraud_count(y_true, y_pred) == 0:
        return np.nan

    return true_positive_rate(y_true, y_pred)


def safe_fpr(y_true, y_pred):
    if normal_count(y_true, y_pred) == 0:
        return np.nan

    return false_positive_rate(y_true, y_pred)


metrics = {
    "count": lambda y_true, y_pred: len(y_true),
    "fraud_count": fraud_count,
    "normal_count": normal_count,
    "accuracy": accuracy_score,
    "recall": safe_recall,
    "false_positive_rate": safe_fpr,
    "alert_rate": selection_rate
}

frame = MetricFrame(
    metrics=metrics,
    y_true=y,
    y_pred=pred,
    sensitive_features=groups.rename("amount_group")
)

by_group = frame.by_group.reindex(
    ["Low", "Medium", "High"]
)

rates = [
    "recall",
    "false_positive_rate",
    "alert_rate"
]

differences = frame.difference(
    method="between_groups"
)[rates]

for metric in rates:
    if by_group[metric].isna().any():
        differences[metric] = np.nan

by_group.to_csv(
    ROOT / "reports/fairlearn_by_group.csv"
)

summary = {
    "framework": "Fairlearn",
    "version": fairlearn.__version__,
    "model": "Logistic Regression",
    "model_version": 1,
    "dataset": "chronological_validation",
    "grouping_variable": "Amount",
    "group_boundaries": [50, 200],
    "overall": json.loads(
        frame.overall.to_json()
    ),
    "by_group": json.loads(
        by_group.to_json(orient="index")
    ),
    "group_disparities": json.loads(
        differences.to_json()
    ),
    "demographic_fairness_verified": False,
    "limitation": (
        "No demographic attributes available. "
        "Amount-based performance audit only."
    )
}

with open(
    ROOT / "reports/fairlearn_metrics.json",
    "w"
) as f:
    json.dump(summary, f, indent=4)

fig, axes = plt.subplots(
    1, 3, figsize=(15, 5)
)

titles = [
    "Fraud Detection Recall",
    "False Positive Rate",
    "Alert Rate"
]

colors = [
    "#2563eb",
    "#ef4444",
    "#f59e0b"
]

for ax, metric, title, color in zip(
    axes, rates, titles, colors
):
    values = by_group[metric] * 100

    ax.bar(
        values.index,
        values.values,
        color=color
    )

    ax.set_title(title)
    ax.set_ylabel("Percentage (%)")
    ax.grid(axis="y", alpha=0.2)

fig.suptitle(
    "FraudGuard AI - Fairlearn Group Audit"
)

fig.tight_layout()

fig.savefig(
    ROOT / "reports/fairlearn_analysis.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close(fig)

print("\n===== OVERALL METRICS =====")
print(frame.overall)

print("\n===== METRICS BY GROUP =====")
print(by_group.to_string())

print("\n===== GROUP DISPARITIES =====")
print(differences)

print("\nFairlearn audit completed successfully")
print("Current API model unchanged")
print("Test dataset remains untouched")
