from pathlib import Path
import random
import math

import pandas as pd

from dotenv import dotenv_values
from locust import HttpUser, task, constant_pacing
from locust.exception import StopUser

ROOT = Path(__file__).resolve().parents[1]

config = dotenv_values(ROOT / ".env")

API_KEY = config["API_KEY"]

BENCHMARK_HOST = "http://127.0.0.1:8002"

FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]

FRAUD_RATE = 492 / 284807

df = pd.read_csv(ROOT / "data/processed/validation.csv")

normal = df[df["Class"] == 0].sample(
    n=5000,
    random_state=42
)

fraud = df[df["Class"] == 1]

def make_payloads(frame):
    return [
        {"features": {k: float(v) for k, v in row.items()}}
        for row in frame[FEATURES].to_dict("records")
    ]

NORMAL_PAYLOADS = make_payloads(normal)
FRAUD_PAYLOADS = make_payloads(fraud)


class FraudGuardUser(HttpUser):

    host = BENCHMARK_HOST
    wait_time = constant_pacing(1)

    def on_start(self):

        if self.host.rstrip("/") != BENCHMARK_HOST:
            raise StopUser("Only the isolated benchmark API is allowed")

        self.client.headers.update({
            "X-API-Key": API_KEY
        })

    @task
    def predict_transaction(self):

        if random.random() < FRAUD_RATE:
            payload = random.choice(FRAUD_PAYLOADS)
        else:
            payload = random.choice(NORMAL_PAYLOADS)

        with self.client.post(
            "/v1/predict",
            json=payload,
            name="/v1/predict",
            timeout=5,
            catch_response=True
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"HTTP {response.status_code}"
                )
                return

            try:
                result = response.json()

                if str(result["model_version"]) != "1":
                    response.failure("Unexpected model version")
                    return

                score = float(result["risk_score"])

                if not math.isfinite(score) or not 0 <= score <= 1:
                    response.failure("Invalid risk score")
                    return

                if result["decision"] not in [
                    "APPROVED",
                    "BLOCKED",
                    "HOLD_BUDGET_EXHAUSTED"
                ]:
                    response.failure("Invalid decision")
                    return

                if not 0 <= result["alerts_today"] <= 500:
                    response.failure("Invalid alert budget")
                    return

                response.success()

            except (KeyError, ValueError, TypeError):
                response.failure("Invalid API response")
