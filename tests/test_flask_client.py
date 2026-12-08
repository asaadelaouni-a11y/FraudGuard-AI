import requests
from dotenv import dotenv_values

url = "http://127.0.0.1:5001"

key = dotenv_values(".env")["API_KEY"]

headers = {"X-API-Key": key}

response = requests.get(
    url + "/health", timeout=5
)

assert response.status_code == 200
print("Health check: PASSED")

response = requests.get(
    url + "/v1/audit", timeout=5
)

assert response.status_code == 401
print("Missing API key: PASSED")

response = requests.get(
    url + "/v1/audit",
    headers={"X-API-Key": "invalid"},
    timeout=5
)

assert response.status_code == 401
print("Invalid API key: PASSED")

response = requests.get(
    url + "/v1/audit",
    headers=headers,
    timeout=5
)

assert response.status_code == 200

data = response.json()["model_audit"]

assert set(data) == {
    "h2o", "interpretml", "fairlearn"
}

print("Model audit: PASSED")

response = requests.get(
    url + "/v1/fairness",
    headers=headers,
    timeout=5
)

assert response.status_code == 200

print("Fairlearn endpoint: PASSED")

print("ALL FLASK TESTS PASSED")
