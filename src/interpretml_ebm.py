from pathlib import Path
from time import perf_counter
import json

import interpret
import joblib
import numpy as np
import pandas as pd

from interpret import preserve
from interpret.glassbox import ExplainableBoostingClassifier

from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)


def main():

    ROOT = Path(__file__).resolve().parents[1]

    with open(ROOT / "models/candidate/metadata.json") as f:
        metadata = json.load(f)

    features = metadata["features"]
    budget = int(metadata["validation_alert_budget"])

    train = pd.read_csv(
        ROOT / "data/processed/train.csv"
    )

    val = pd.read_csv(
        ROOT / "data/processed/validation.csv"
    )

    X_train = train[features]
    y_train = train["Class"].astype(int)

    X_val = val[features]
    y_val = val["Class"].astype(int)

    print("===== FRAUDGUARD INTERPRETML =====")
    print("Training rows:", len(train))
    print("Validation rows:", len(val))
    print("Features:", len(features))
    print("Alert budget:", budget)

    model = ExplainableBoostingClassifier(
        interactions=0,
        max_bins=128,
        max_rounds=1000,
        outer_bags=4,
        learning_rate=0.05,
        n_jobs=2,
        random_state=42
    )

    print("\nTraining EBM model...")

    start = perf_counter()

    model.fit(X_train, y_train)

    training_seconds = perf_counter() - start

    scores = model.predict_proba(X_val)[:, 1].astype(
        np.float64
    )

    values, counts = np.unique(
        scores,
        return_counts=True
    )

    values = values[::-1]
    counts = counts[::-1]

    valid = np.flatnonzero(
        np.cumsum(counts) <= budget
    )

    if len(valid):
        threshold = float(values[valid[-1]])
    else:
        threshold = float(
            np.nextafter(values[0], np.inf)
        )

    pred = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_val, pred, labels=[0, 1]
    ).ravel()

    metrics = {
        "model": "Explainable Boosting Machine",
        "interpret_version": interpret.__version__,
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
        "alert_budget": budget,
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_negatives": int(tn),
        "training_seconds": training_seconds
    }

    assert metrics["alerts"] <= budget

    model_dir = ROOT / "models/interpretml"
    model_dir.mkdir(parents=True, exist_ok=True)

    model_path = model_dir / "ebm.pkl"

    joblib.dump(model, model_path)

    reloaded = joblib.load(model_path)

    np.testing.assert_allclose(
        reloaded.predict_proba(X_val.iloc[:20]),
        model.predict_proba(X_val.iloc[:20])
    )

    print("Model reload: PASSED")
    print("Alert budget: PASSED")

    global_exp = model.explain_global(
        name="FraudGuard Global Explanation"
    )

    preserve(
        global_exp,
        file_name=str(
            ROOT / "reports/interpretml_global.html"
        )
    )

    fraud_index = int(
        np.flatnonzero(y_val.to_numpy() == 1)[0]
    )

    sample = X_val.iloc[[fraud_index]]

    local_exp = model.explain_local(
        sample,
        y_val.iloc[[fraud_index]],
        name="FraudGuard Local Explanation"
    )

    preserve(
        local_exp,
        selector_key=0,
        file_name=str(
            ROOT / "reports/interpretml_local.html"
        )
    )

    importance = pd.DataFrame({
        "feature": model.term_names_,
        "importance": model.term_importances()
    }).sort_values(
        "importance",
        ascending=False
    )

    importance.to_csv(
        ROOT / "reports/interpretml_importance.csv",
        index=False
    )

    metrics["local_example"] = {
        "validation_row": fraud_index,
        "actual_class": int(y_val.iloc[fraud_index]),
        "risk_score": float(scores[fraud_index]),
        "predicted_class": int(pred[fraud_index])
    }

    with open(
        ROOT / "reports/interpretml_metrics.json",
        "w"
    ) as f:
        json.dump(metrics, f, indent=4)

    print("\n===== INTERPRETML RESULTS =====")
    print(json.dumps(metrics, indent=4))

    print("\n===== TOP 10 FEATURES =====")
    print(importance.head(10).to_string(index=False))

    print("\nInterpretML completed successfully")
    print("Test dataset remains untouched")
    print("Current API model unchanged")


if __name__ == "__main__":
    main()
