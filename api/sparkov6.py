from pathlib import Path
import json
from functools import lru_cache
from time import perf_counter

import logging
import math
import mlflow.sklearn
import numpy as np
import pandas as pd

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(
    prefix="/v3",
    tags=["LightGBM - 6 inputs"]
)

logger = logging.getLogger("fraudguard.sparkov")


CONFIG = json.loads(
    Path(__file__).with_name(
        "sparkov6_config.json"
    ).read_text(encoding="utf-8-sig")
)

MODEL_NAME = CONFIG["model_name"]
MODEL_VERSION = CONFIG["model_version"]
MODEL_URI = CONFIG["model_uri"]
THRESHOLD = float(CONFIG["threshold"])

FEATURES = CONFIG["features"]

DISTANCE_BANDS = CONFIG["distance_labels"]

SUPPORTED_BANDS = CONFIG[
    "supported_distance_bands"
]

GROUPS = {
    "Montant": "num__amount",
    "Categorie": "cat__category_",
    "Heure": "num__hour",
    "Jour": "cat__day_of_week_",
    "Age": "num__customer_age",
    "Distance": "cat__distance_band_"
}


class SparkovTransaction(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    amount: float = Field(
        ge=0, allow_inf_nan=False
    )

    category: str = Field(
        min_length=1, max_length=64
    )

    hour: int = Field(ge=0, le=23)

    day_of_week: int = Field(ge=0, le=6)

    customer_age: int = Field(ge=0, le=130)

    distance_band: str = Field(
        min_length=1, max_length=16
    )


@lru_cache(maxsize=1)
def load_pipeline():

    pipeline = mlflow.sklearn.load_model(MODEL_URI)

    if list(pipeline.classes_) != [0, 1]:
        raise ValueError("Unexpected model classes")

    if list(pipeline.feature_names_in_) != FEATURES:
        raise ValueError("Unexpected model schema")

    logger.info("Sparkov LightGBM loaded")

    return pipeline


def get_pipeline():

    try:
        return load_pipeline()

    except Exception:
        logger.exception("Sparkov model unavailable")

        raise HTTPException(
            status_code=503,
            detail="Sparkov model unavailable"
        )


def get_categories(pipeline):

    encoder = pipeline.named_steps[
        "preprocessing"
    ].named_transformers_["cat"]

    return [
        str(c) for c in encoder.categories_[0]
    ]


@lru_cache(maxsize=1)
def load_explainer():

    import shap

    pipeline = load_pipeline()

    return shap.TreeExplainer(
        pipeline.named_steps["model"]
    )


def explain_transaction(pipeline, frame):

    prep = pipeline.named_steps["preprocessing"]
    model = pipeline.named_steps["model"]

    Xt = prep.transform(frame)

    names = prep.get_feature_names_out()

    explainer = load_explainer()

    values = explainer.shap_values(Xt)

    if isinstance(values, list):
        values = values[1]

    values = np.asarray(values)

    if values.ndim == 3:
        values = values[:, :, 1]

    values = values[0]

    base = float(
        np.asarray(
            explainer.expected_value
        ).reshape(-1)[-1]
    )

    raw_score = float(
        np.asarray(
            model.predict(Xt, raw_score=True)
        ).reshape(-1)[0]
    )

    if not np.isclose(
        base + values.sum(),
        raw_score,
        atol=1e-4
    ):
        raise ValueError("Invalid SHAP explanation")

    contributions = []

    for label, prefix in GROUPS.items():

        indices = [
            i for i, name in enumerate(names)
            if name == prefix
            or name.startswith(prefix)
        ]

        if not indices:
            raise ValueError("Unknown feature group")

        value = float(values[indices].sum())

        contributions.append({
            "feature": label,
            "contribution": value,
            "effect": (
                "increases_risk"
                if value > 0
                else "decreases_risk"
                if value < 0
                else "neutral"
            )
        })

    contributions.sort(
        key=lambda x: abs(x["contribution"]),
        reverse=True
    )

    return {
        "method": "SHAP TreeExplainer",
        "scale": "log_odds",
        "base_value": base,
        "raw_score": raw_score,
        "contributions": contributions
    }


@router.get("/model-info")
def sparkov_model_info():

    pipeline = get_pipeline()

    return {
        "name": MODEL_NAME,
        "version": MODEL_VERSION,
        "algorithm": "LightGBM",
        "threshold": THRESHOLD,
        "features": FEATURES,
        "categories": get_categories(pipeline),
        "distance_bands": DISTANCE_BANDS,
        "supported_distance_bands": SUPPORTED_BANDS,
        "status": "candidate",
        "mode": "demonstration"
    }


@router.post("/predict")
def sparkov_predict(
    transaction: SparkovTransaction,
    explain: bool = False
):

    pipeline = get_pipeline()

    if transaction.category not in get_categories(pipeline):
        raise HTTPException(
            status_code=422,
            detail="Unknown merchant category"
        )

    if transaction.distance_band not in SUPPORTED_BANDS:
        raise HTTPException(
            status_code=422,
            detail="Distance outside training domain"
        )

    frame = pd.DataFrame(
        [transaction.model_dump()],
        columns=FEATURES
    )

    try:

        start = perf_counter()

        score = float(
            pipeline.predict_proba(frame)[0, 1]
        )

        inference_ms = (
            perf_counter() - start
        ) * 1000

        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Invalid prediction")

        suspicious = score >= THRESHOLD

        result = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "risk_score": score,
            "threshold": THRESHOLD,
            "predicted_class": int(suspicious),
            "decision": (
                "FRAUD_SUSPECTED"
                if suspicious
                else "NORMAL"
            ),
            "inference_ms": round(inference_ms, 4),
            "mode": "demonstration",
            "transaction": transaction.model_dump(),
            "distance_warning": (
                "Distance band partially represented"
                if transaction.distance_band == "100-200"
                else None
            )
        }

        if explain:
            result["explanation"] = explain_transaction(
                pipeline, frame
            )

        return result

    except Exception:

        logger.exception("Sparkov prediction failed")

        raise HTTPException(
            status_code=500,
            detail="Prediction or explanation failed"
        )
