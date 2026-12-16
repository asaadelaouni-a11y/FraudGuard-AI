
import os
import random
from locust import HttpUser, task, between

KEY = os.environ["FG_BENCH_API_KEY"]

EXAMPLES = [
    ({
        "amount": 45.16,
        "category": "grocery_pos",
        "hour": 7,
        "day_of_week": 4,
        "customer_age": 38,
        "distance_band": "50-100"
    }, "NORMAL"),
    ({
        "amount": 878.77,
        "category": "shopping_pos",
        "hour": 22,
        "day_of_week": 3,
        "customer_age": 69,
        "distance_band": "0-50"
    }, "FRAUD_SUSPECTED")
]

class FraudGuardUser(HttpUser):

    wait_time = between(0.2, 0.5)

    @task
    def predict(self):

        payload, expected = random.choice(EXAMPLES)

        with self.client.post(
            "/v3/predict?explain=false",
            json=payload,
            headers={"X-API-Key": KEY},
            name="LightGBM Prediction",
            catch_response=True,
            timeout=15
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"HTTP {response.status_code}"
                )
                return

            try:
                result = response.json()

                if result["decision"] != expected:
                    response.failure("Incorrect prediction")
                else:
                    response.success()

            except (ValueError, KeyError):
                response.failure("Invalid response")
