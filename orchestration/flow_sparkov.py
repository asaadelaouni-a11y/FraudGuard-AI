import os
import json
import time
import subprocess
import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from pathlib import Path
from importlib.metadata import version
from prefect import flow, task, get_run_logger
from prefect.cache_policies import NO_CACHE
from sklearn.base import clone
from sklearn.metrics import (
    recall_score,
    precision_score,
    f1_score,
    accuracy_score,
    roc_auc_score,
    average_precision_score,
    precision_recall_curve
)
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "sparkov_assets/dataset"

MODEL = (
    ROOT / "sparkov_assets/model_6inputs/"
    "LightGBM_6inputs.pkl"
)

MODEL_NAME = "FraudGuard-Sparkov-LightGBM-6inputs"


# =====================================
# TASK 1 - DVC
# =====================================

@task(name="Verification DVC", cache_policy=NO_CACHE, persist_result=False)
def verify_data():

    logger = get_run_logger()

    result = subprocess.run(
        [
            "dvc", "status", "--json",
            "sparkov_assets/dataset.dvc",
            "sparkov_assets/model_6inputs.dvc"
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True
    )

    status = json.loads(result.stdout)

    if status:
        raise RuntimeError(
            f"DVC files modified: {status}"
        )

    for path in [
        DATA / "prepared/train.csv",
        DATA / "prepared/validation.csv",
        DATA / "raw/fraudTrain.csv",
        MODEL
    ]:

        if not path.is_file():
            raise FileNotFoundError(path)

        logger.info(f"Verified: {path.name}")

    logger.info("DVC CHECK: PASSED")


# =====================================
# TASK 2 - FEATURE ENGINEERING
# =====================================

@task(name="Preparation des six variables", cache_policy=NO_CACHE, persist_result=False)
def prepare_data():

    logger = get_run_logger()

    saved = joblib.load(MODEL)

    train = pd.read_csv(
        DATA / "prepared/train.csv"
    )

    val = pd.read_csv(
        DATA / "prepared/validation.csv"
    )

    def prepare(df):

        df = df.copy()

        df["distance_band"] = pd.cut(
            df["distance_km"],
            bins=saved["distance_bins"],
            labels=saved["distance_labels"],
            include_lowest=True
        ).astype(str)

        X = df[saved["features"]]

        assert X["distance_band"].isin(
            saved["supported_distance_bands"]
        ).all()

        assert X.notna().all().all()

        return X, df["is_fraud"]

    Xt, yt = prepare(train)
    Xv, yv = prepare(val)

    raw = pd.read_csv(
        DATA / "raw/fraudTrain.csv",
        usecols=[
            "trans_date_trans_time",
            "amt",
            "category",
            "is_fraud"
        ]
    )

    raw["trans_date_trans_time"] = pd.to_datetime(
        raw["trans_date_trans_time"]
    )

    raw = raw.sort_values(
        "trans_date_trans_time",
        kind="stable"
    ).tail(len(val)).reset_index(drop=True)

    assert np.allclose(
        raw["amt"], val["amount"]
    )

    assert np.array_equal(
        raw["category"], val["category"]
    )

    assert np.array_equal(
        raw["is_fraud"], yv
    )

    days = raw["trans_date_trans_time"].dt.date

    logger.info(f"Training: {len(Xt)} transactions")
    logger.info(f"Validation: {len(Xv)} transactions")
    logger.info(f"Features: {saved['features']}")

    return Xt, yt, Xv, yv, days


# =====================================
# TASK 3 - TRAINING
# =====================================

@task(name="Entrainement LightGBM", cache_policy=NO_CACHE, persist_result=False)
def train_model(Xt, yt):

    logger = get_run_logger()

    saved = joblib.load(MODEL)

    pipeline = clone(saved["pipeline"])

    start = time.perf_counter()

    pipeline.fit(Xt, yt)

    duration = time.perf_counter() - start

    logger.info(
        f"Training completed in {duration:.2f} seconds"
    )

    return pipeline


# =====================================
# TASK 4 - EVALUATION
# =====================================

@task(name="Evaluation et optimisation du seuil", cache_policy=NO_CACHE, persist_result=False)
def evaluate_model(pipeline, Xv, yv, days):

    logger = get_run_logger()

    scores = pipeline.predict_proba(Xv)[:, 1]

    precision, recall, thresholds = (
        precision_recall_curve(yv, scores)
    )

    valid = np.flatnonzero(
        recall[:-1] >= 0.80
    )

    if len(valid) == 0:
        raise RuntimeError("No valid threshold")

    best = valid[
        np.argmax(precision[:-1][valid])
    ]

    threshold = float(thresholds[best])

    pred = (scores >= threshold).astype(int)

    alerts = pd.DataFrame({
        "day": days.to_numpy(),
        "alerts": pred
    }).groupby("day")["alerts"].sum()

    sample = Xv.sample(
        200, random_state=42
    )

    pipeline.predict_proba(sample.iloc[:1])

    times = []

    for i in range(len(sample)):

        row = sample.iloc[i:i+1]

        start = time.perf_counter()

        pipeline.predict_proba(row)

        times.append(
            (time.perf_counter() - start) * 1000
        )

    metrics = {
        "threshold": threshold,
        "accuracy": float(accuracy_score(yv, pred)),
        "recall": float(recall_score(yv, pred)),
        "precision": float(precision_score(yv, pred)),
        "f1": float(f1_score(yv, pred)),
        "roc_auc": float(roc_auc_score(yv, scores)),
        "average_precision": float(
            average_precision_score(yv, scores)
        ),
        "alerts": int(pred.sum()),
        "max_daily_alerts": int(alerts.max()),
        "latency_mean_ms": float(np.mean(times)),
        "latency_p99_ms": float(np.percentile(times, 99))
    }

    for name, value in metrics.items():
        logger.info(f"{name}: {value}")

    return metrics


# =====================================
# TASK 5 - QUALITY GATE
# =====================================

@task(name="Controle qualite", cache_policy=NO_CACHE, persist_result=False)
def quality_gate(metrics):

    logger = get_run_logger()

    conditions = {
        "recall": metrics["recall"] >= 0.80,
        "average_precision":
            metrics["average_precision"] >= 0.70,
        "daily_alert_budget":
            metrics["max_daily_alerts"] <= 500,
        "latency":
            metrics["latency_p99_ms"] < 100
    }

    for name, passed in conditions.items():

        logger.info(
            f"{name}: {'PASSED' if passed else 'FAILED'}"
        )

    if not all(conditions.values()):
        raise RuntimeError("QUALITY GATE FAILED")

    logger.info("QUALITY GATE PASSED")


# =====================================
# TASK 6 - MLFLOW REGISTRY
# =====================================

@task(name="Enregistrement MLflow", cache_policy=NO_CACHE, persist_result=False)
def register_candidate(pipeline, metrics, Xv):

    logger = get_run_logger()

    saved = joblib.load(MODEL)

    mlflow.set_tracking_uri(
        os.getenv(
            "MLFLOW_TRACKING_URI",
            "http://mlflow:5000"
        )
    )

    mlflow.set_experiment(
        "FraudGuard-AI-Sparkov-Prefect"
    )

    example = Xv.iloc[:5].copy()

    signature = infer_signature(
        example,
        pipeline.predict_proba(example)
    )

    requirements = [
        f"{p}=={version(p)}"
        for p in [
            "mlflow",
            "scikit-learn",
            "lightgbm",
            "pandas",
            "numpy",
            "scipy",
            "cloudpickle"
        ]
    ]

    config = {
        "threshold": metrics["threshold"],
        "features": saved["features"],
        "distance_labels": saved["distance_labels"],
        "supported_distance_bands":
            saved["supported_distance_bands"],
        "status": "candidate"
    }

    with mlflow.start_run(
        run_name="Prefect-LightGBM-6inputs"
    ):

        mlflow.log_params({
            "algorithm": "LightGBM",
            "dataset": "Sparkov",
            "features": 6,
            "daily_alert_budget": 500,
            "orchestrator": "Prefect"
        })

        mlflow.log_metrics(metrics)

        mlflow.log_dict(
            metrics,
            "validation_metrics.json"
        )

        mlflow.log_dict(
            config,
            "decision_config.json"
        )

        mlflow.log_artifact(
            str(ROOT / "sparkov_assets/dataset.dvc"),
            artifact_path="provenance"
        )

        mlflow.log_artifact(
            str(ROOT / "sparkov_assets/model_6inputs.dvc"),
            artifact_path="provenance"
        )

        mlflow.set_tags({
            "model_status": "candidate",
            "dataset_type": "synthetic",
            "quality_gate": "passed",
            "test_evaluation": "not_performed",
            "xai_audit": "pending"
        })

        info = mlflow.sklearn.log_model(
            sk_model=pipeline,
            name="lightgbm_pipeline",
            signature=signature,
            input_example=example,
            pyfunc_predict_fn="predict_proba",
            serialization_format="cloudpickle",
            pip_requirements=requirements,
            metadata=config
        )

    registered = mlflow.register_model(
        info.model_uri,
        MODEL_NAME
    )

    client = MlflowClient()

    client.set_model_version_tag(
        registered.name,
        registered.version,
        "status",
        "candidate"
    )

    uri = (
        f"models:/{registered.name}/"
        f"{registered.version}"
    )

    loaded = mlflow.sklearn.load_model(uri)

    assert np.allclose(
        loaded.predict_proba(example),
        pipeline.predict_proba(example)
    )

    logger.info(f"Registered model: {registered.name}")
    logger.info(f"Version: {registered.version}")
    logger.info("REGISTRY CHECK: PASSED")

    return uri


# =====================================
# PREFECT FLOW
# =====================================

@flow(
    name="FraudGuard-Sparkov-LightGBM",
    log_prints=True
)
def fraudguard_sparkov():

    verify_data()

    Xt, yt, Xv, yv, days = prepare_data()

    pipeline = train_model(Xt, yt)

    metrics = evaluate_model(
        pipeline, Xv, yv, days
    )

    quality_gate(metrics)

    uri = register_candidate(
        pipeline, metrics, Xv
    )

    print("PIPELINE COMPLETED SUCCESSFULLY")
    print("Candidate:", uri)
    print("Manual deployment approval required")


if __name__ == "__main__":
    fraudguard_sparkov()
