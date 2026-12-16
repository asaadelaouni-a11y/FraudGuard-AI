from pathlib import Path
from api import database as db
from datetime import datetime, timezone
from api.alert_budget import AlertBudget
from redis.exceptions import RedisError
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import os
import json
import secrets
import logging
import math

import mlflow
import mlflow.sklearn
import pandas as pd

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from pydantic import field_validator

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("API_KEY")

if not API_KEY:
    raise RuntimeError("API_KEY is missing")

with open(ROOT / "docker/deployment/v1/metadata.json") as f:
    metadata = json.load(f)

with open(ROOT / "docker/deployment/v1/registry_info.json") as f:
    registry = json.load(f)

FEATURES = metadata["features"]
THRESHOLD = float(registry["threshold"])
DAILY_BUDGET = int(metadata["daily_alert_budget"])

MODEL_VERSION = registry["version"]
MODEL_NAME = registry["model_name"]

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))

MODEL_URI = f"models:/{MODEL_NAME}/{MODEL_VERSION}"

print("Loading registered model...")

model = mlflow.sklearn.load_model(MODEL_URI)

print("Model loaded successfully")

app = FastAPI(
    lifespan=db.lifespan,
    title="FraudGuard AI API",
    description="Real-time credit card fraud detection demo",
    version="1.0.0"
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fraudguard")

key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)

def verify_key(key: str = Depends(key_header)):
    if not key or not secrets.compare_digest(
        key.encode("utf-8"),
        API_KEY.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "APIKey"}
        )

FiniteNumber = Annotated[
    float,
    Field(strict=True, allow_inf_nan=False)
]

class Transaction(BaseModel):

    model_config = ConfigDict(extra="forbid")

    features: dict[str, FiniteNumber]

    @field_validator("features")
    @classmethod
    def validate_features(cls, values):

        if set(values) != set(FEATURES):
            raise ValueError(
                "Exactly 29 expected features are required"
            )

        if values["Amount"] < 0:
            raise ValueError(
                "Amount must be positive or zero"
            )

        return values

class Prediction(BaseModel):
    request_id: str
    model_version: str
    risk_score: float
    threshold: float
    predicted_class: int
    decision: str
    alert_created: bool
    alerts_today: int
    remaining_alerts: int
    latency_ms: float

budget_manager = AlertBudget(DAILY_BUDGET)

def manage_budget(suspicious):

    try:
        return budget_manager.reserve(suspicious)

    except RedisError:
        logger.exception("Redis budget unavailable")

        raise HTTPException(
            status_code=503,
            detail="Alert budget service unavailable"
        )

@app.get(
    "/v1/budget",
    dependencies=[Depends(verify_key)]
)
def budget_info():

    try:
        return budget_manager.status()

    except RedisError:
        raise HTTPException(
            status_code=503,
            detail="Alert budget service unavailable"
        )

@app.get("/health")
def health():

    try:
        db.ping()
    except db.DB_ERRORS:
        raise HTTPException(
            status_code=503,
            detail="PostgreSQL unavailable"
        )

    return {
        "database": "connected",
        "status": "healthy",
        "model_loaded": True,
        "version": MODEL_VERSION
    }

@app.get(
    "/v1/model-info",
    dependencies=[Depends(verify_key)]
)
def model_info():

    return {
        "name": MODEL_NAME,
        "version": MODEL_VERSION,
        "algorithm": metadata["selected_model"],
        "threshold": THRESHOLD,
        "daily_alert_budget": DAILY_BUDGET,
        "features": FEATURES
    }

@app.post(
    "/v1/predict",
    response_model=Prediction,
    dependencies=[Depends(verify_key)]
)
def predict(transaction: Transaction):

    start = perf_counter()
    request_id = str(uuid4())

    frame = pd.DataFrame(
        [transaction.features],
        columns=FEATURES
    )

    try:
        score = float(
            model.predict_proba(frame)[0, 1]
        )

        if not math.isfinite(score):
            raise ValueError("Invalid model output")

    except Exception:
        logger.exception(
            "Prediction failed: %s", request_id
        )
        raise HTTPException(
            status_code=500,
            detail="Prediction failed"
        )

    suspicious = score >= THRESHOLD

    alert_created, alerts_today = manage_budget(
        suspicious
    )

    if not suspicious:
        decision = "APPROVED"

    elif alert_created:
        decision = "BLOCKED"

    else:
        decision = "HOLD_BUDGET_EXHAUSTED"

    decision_latency = (perf_counter() - start) * 1000

    try:
        db.save_transaction(
            request_id=request_id,
            features=transaction.features,
            risk_score=score,
            threshold=THRESHOLD,
            predicted_class=int(suspicious),
            decision=decision,
            alert_created=alert_created,
            model_version=MODEL_VERSION,
            latency_ms=decision_latency
        )

    except db.DB_ERRORS:
        logger.exception("Database write failed")

        raise HTTPException(
            status_code=503,
            detail="Transaction storage unavailable"
        )

    latency = (perf_counter() - start) * 1000

    logger.info(
        "request=%s decision=%s latency=%.3fms",
        request_id,
        decision,
        latency
    )

    return {
        "request_id": request_id,
        "model_version": MODEL_VERSION,
        "risk_score": score,
        "threshold": THRESHOLD,
        "predicted_class": int(suspicious),
        "decision": decision,
        "alert_created": alert_created,
        "alerts_today": alerts_today,
        "remaining_alerts": DAILY_BUDGET - alerts_today,
        "latency_ms": round(latency, 4)
    }


@app.get(
    "/v1/transactions",
    dependencies=[Depends(verify_key)]
)
def transaction_history(limit: int = 50):

    if not 1 <= limit <= 500:
        raise HTTPException(
            status_code=422,
            detail="Limit must be between 1 and 500"
        )

    try:
        return db.get_transactions(limit)

    except db.DB_ERRORS:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


@app.get(
    "/v1/statistics",
    dependencies=[Depends(verify_key)]
)
def statistics():

    try:
        return db.get_statistics()

    except db.DB_ERRORS:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

from api.sparkov import router as sparkov_router

app.include_router(
    sparkov_router,
    dependencies=[Depends(verify_key)]
)

from api.sparkov6 import router as sparkov6_router

app.include_router(
    sparkov6_router,
    dependencies=[Depends(verify_key)]
)
