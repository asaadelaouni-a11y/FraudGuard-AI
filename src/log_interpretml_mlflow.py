from pathlib import Path
import json
import mlflow

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "reports/interpretml_metrics.json") as f:
    report = json.load(f)

import os
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("FraudGuard-InterpretML")

with mlflow.start_run(run_name="EBM-Validation"):

    mlflow.log_params({
        "framework": "InterpretML",
        "model": "ExplainableBoostingMachine",
        "interpret_version": report["interpret_version"],
        "interactions": 0,
        "max_bins": 128,
        "max_rounds": 1000,
        "outer_bags": 4,
        "learning_rate": 0.05,
        "random_state": 42,
        "dataset": "chronological_validation"
    })

    mlflow.log_metrics({
        key: value
        for key, value in report.items()
        if isinstance(value, (int, float))
    })

    for filename in [
        "interpretml_metrics.json",
        "interpretml_importance.csv",
        "interpretml_global.html",
        "interpretml_local.html"
    ]:
        mlflow.log_artifact(
            str(ROOT / "reports" / filename)
        )

    mlflow.log_artifact(
        str(ROOT / "models/interpretml/ebm.pkl"),
        artifact_path="ebm_model"
    )

    mlflow.set_tags({
        "status": "experimental",
        "production_model_changed": "false"
    })

print("InterpretML MLflow tracking: PASSED")
