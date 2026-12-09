from pathlib import Path
import json
import joblib
import mlflow
import shap
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from lime.lime_tabular import LimeTabularExplainer

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-XAI")

model = joblib.load(
    ROOT / "models/candidate/model.pkl"
)

with open(ROOT / "models/candidate/metadata.json") as f:
    metadata = json.load(f)

features = metadata["features"]
threshold = float(metadata["threshold"])

train = pd.read_csv(
    ROOT / "data/processed/train.csv"
)

val = pd.read_csv(
    ROOT / "data/processed/validation.csv"
)

X_train = train[features]
X_val = val[features]

# Select a correctly detected fraud from validation
scores = model.predict_proba(X_val)[:, 1]

detected = np.flatnonzero(
    (val["Class"].to_numpy() == 1)
    & (scores >= threshold)
)

if len(detected) == 0:
    raise RuntimeError("No detected fraud found")

idx = int(detected[0])
transaction = X_val.iloc[[idx]]
score = float(scores[idx])

print("Selected transaction:", idx)
print("Actual class: Fraud")
print("Risk score:", score)
print("Threshold:", threshold)

# Multi-model SHAP explanation
background = X_train.sample(n=500, random_state=42)
sample = X_val.sample(n=2000, random_state=42)

model_type = type(model).__name__

if list(model.classes_) != [0, 1]:
    raise RuntimeError("Unexpected class order")

if hasattr(model, "named_steps"):
    scaler = model.named_steps["scaler"]
    classifier = model.named_steps["classifier"]

    explainer = shap.LinearExplainer(
        classifier,
        shap.maskers.Independent(
            scaler.transform(background),
            max_samples=500
        ),
        feature_names=features
    )

    def explain_rows(frame):
        values = explainer(scaler.transform(frame))
        values.data = frame.to_numpy()
        return values

    expected = model.decision_function(transaction)
    shap_unit = "log_odds"
    shap_method = "LinearExplainer"

elif model_type in [
    "XGBClassifier",
    "LGBMClassifier",
    "RandomForestClassifier"
]:
    explainer = shap.TreeExplainer(
        model,
        model_output="raw",
        feature_perturbation="tree_path_dependent",
        feature_names=features
    )

    def explain_rows(frame):
        values = explainer(frame)

        if values.values.ndim == 3:
            values = values[:, :, 1]

        if values.values.ndim != 2:
            raise RuntimeError("Unexpected SHAP dimensions")

        values.data = frame.to_numpy()
        return values

    shap_method = "TreeExplainer"

    if model_type == "XGBClassifier":
        expected = model.predict(
            transaction, output_margin=True
        )
        shap_unit = "log_odds"

    elif model_type == "LGBMClassifier":
        expected = model.predict(
            transaction, raw_score=True
        )
        shap_unit = "log_odds"

    else:
        expected = model.predict_proba(transaction)[:, 1]
        shap_unit = "probability"

else:
    raise RuntimeError(
        f"Unsupported model: {model_type}"
    )

global_values = explain_rows(sample)
local = explain_rows(transaction)

np.testing.assert_allclose(
    np.asarray(local.base_values).reshape(-1)
    + local.values.sum(axis=1),
    np.asarray(expected).reshape(-1),
    rtol=1e-4,
    atol=1e-4
)

print("Model type:", model_type)
print("SHAP method:", shap_method)
print("SHAP output unit:", shap_unit)
print("SHAP consistency check: PASSED")

# SHAP global importance
shap.plots.bar(
    global_values,
    max_display=15,
    show=False
)

plt.title("FraudGuard AI - SHAP Global")
plt.tight_layout()
plt.savefig(
    REPORTS / "shap_global.png",
    dpi=200,
    bbox_inches="tight"
)
plt.close("all")

# SHAP beeswarm
shap.plots.beeswarm(
    global_values,
    max_display=15,
    show=False
)

plt.title("FraudGuard AI - SHAP Beeswarm")
plt.tight_layout()
plt.savefig(
    REPORTS / "shap_beeswarm.png",
    dpi=200,
    bbox_inches="tight"
)
plt.close("all")

# SHAP local explanation
shap.plots.waterfall(
    local[0],
    max_display=12,
    show=False
)

plt.title("FraudGuard AI - SHAP Local")
plt.tight_layout()
plt.savefig(
    REPORTS / "shap_local.png",
    dpi=200,
    bbox_inches="tight"
)
plt.close("all")

# Global feature importance
importance = pd.DataFrame({
    "feature": features,
    "importance": np.abs(
        global_values.values
    ).mean(axis=0)
}).sort_values(
    "importance",
    ascending=False
)

importance.to_csv(
    REPORTS / "shap_importance.csv",
    index=False
)

# LIME explanation
lime_explainer = LimeTabularExplainer(
    training_data=X_train.sample(
        n=10000,
        random_state=42
    ).to_numpy(),
    feature_names=features,
    class_names=["Normal", "Fraud"],
    mode="classification",
    random_state=42
)

def predict_proba(values):
    frame = pd.DataFrame(
        values,
        columns=features
    )
    return model.predict_proba(frame)

lime_result = lime_explainer.explain_instance(
    transaction.iloc[0].to_numpy(),
    predict_proba,
    labels=(1,),
    num_features=10,
    num_samples=5000
)

fig = lime_result.as_pyplot_figure(label=1)
fig.tight_layout()
fig.savefig(
    REPORTS / "lime_local.png",
    dpi=200,
    bbox_inches="tight"
)
plt.close(fig)

lime_result.save_to_file(
    str(REPORTS / "lime_explanation.html")
)

local_contributions = sorted(
    zip(features, local.values[0]),
    key=lambda pair: abs(pair[1]),
    reverse=True
)

result = {
    "model": metadata["selected_model"],
    "validation_row": idx,
    "real_class": 1,
    "predicted_class": 1,
    "risk_score": score,
    "threshold": threshold,
    "shap_output_unit": shap_unit,
    "shap_method": shap_method,
    "model_type": model_type,
    "shap_top_features": [
        {
            "feature": name,
            "contribution": float(value)
        }
        for name, value in local_contributions[:10]
    ],
    "lime_explanation": lime_result.as_list(label=1),
    "lime_local_fidelity_r2": float(lime_result.score)
}

with open(REPORTS / "xai_results.json", "w") as f:
    json.dump(result, f, indent=4)

with mlflow.start_run(run_name="SHAP-LIME"):

    mlflow.log_param(
        "model",
        metadata["selected_model"]
    )

    mlflow.log_metric("risk_score", score)
    mlflow.log_metric(
        "lime_local_fidelity_r2",
        float(lime_result.score)
    )

    for name in [
        "shap_global.png",
        "shap_beeswarm.png",
        "shap_local.png",
        "shap_importance.csv",
        "lime_local.png",
        "lime_explanation.html",
        "xai_results.json"
    ]:
        mlflow.log_artifact(
            str(REPORTS / name),
            artifact_path="xai"
        )

print("\n===== TOP 10 FEATURES =====")
print(importance.head(10).to_string(index=False))

print("\n===== XAI RESULTS =====")
print(json.dumps(result, indent=4))

print("\nSHAP and LIME completed successfully.")
