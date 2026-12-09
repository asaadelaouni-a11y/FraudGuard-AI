from pathlib import Path
import json
import mlflow

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "reports/h2o_metrics.json") as f:
    report = json.load(f)

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-H2O-AutoML")

with mlflow.start_run(run_name="H2O-GLM-Validation") as run:

    mlflow.log_params({
        "framework": "H2O AutoML",
        "h2o_version": report["h2o_version"],
        "model_id": report["selected_model"],
        "algorithm": report["metrics"]["algorithm"],
        "validation_alert_budget": report["validation_alert_budget"],
        "dataset": "chronological_validation"
    })

    metrics = {
        key: value
        for key, value in report["metrics"].items()
        if isinstance(value, (int, float))
    }

    metrics["training_seconds"] = report["training_seconds"]

    mlflow.log_metrics(metrics)

    mlflow.log_artifact(
        str(ROOT / "reports/h2o_metrics.json")
    )

    mlflow.log_artifact(
        str(ROOT / "reports/h2o_leaderboard.csv")
    )

    mlflow.log_artifact(
        str(ROOT / report["model_path"]),
        artifact_path="h2o_model"
    )

    mlflow.set_tags({
        "status": "experimental",
        "quality_gate": "rejected",
        "reason": "Average Precision below 0.70",
        "production_model_changed": "false"
    })

    print("MLflow Run ID:", run.info.run_id)

print("H2O MLflow tracking completed")
