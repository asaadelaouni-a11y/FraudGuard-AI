from pathlib import Path
import json
import math
import mlflow

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "reports/fairlearn_metrics.json") as f:
    report = json.load(f)

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))

mlflow.set_experiment("FraudGuard-Fairlearn")

with mlflow.start_run(
    run_name="Logistic-Regression-Fairness-Audit"
) as run:

    mlflow.log_params({
        "framework": "Fairlearn",
        "fairlearn_version": report["version"],
        "model": report["model"],
        "model_version": report["model_version"],
        "dataset": report["dataset"],
        "grouping_variable": "Amount",
        "low_max": 50,
        "medium_max": 200
    })

    metrics = {}

    for key, value in report["overall"].items():

        if value is not None and math.isfinite(value):
            metrics[f"overall_{key}"] = value

    for group, values in report["by_group"].items():

        for key, value in values.items():

            if value is not None and math.isfinite(value):
                metrics[f"{group.lower()}_{key}"] = value

    for key, value in report["group_disparities"].items():

        if value is not None and math.isfinite(value):
            metrics[f"disparity_{key}"] = value

    mlflow.log_metrics(metrics)

    for filename in [
        "fairlearn_metrics.json",
        "fairlearn_by_group.csv",
        "fairlearn_analysis.png"
    ]:

        mlflow.log_artifact(
            str(ROOT / "reports" / filename)
        )

    mlflow.set_tags({
        "audit_type": "amount_group_performance",
        "demographic_fairness_verified": "false",
        "production_model_changed": "false",
        "limitation": report["limitation"]
    })

    print("MLflow Run ID:", run.info.run_id)

print("Fairlearn MLflow tracking: PASSED")
