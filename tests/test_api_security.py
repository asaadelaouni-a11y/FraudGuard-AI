import requests
import pandas as pd
from dotenv import dotenv_values

URL = "http://127.0.0.1:8000"
KEY = dotenv_values(".env")["API_KEY"]

HEADERS = {"X-API-Key": KEY}

df = pd.read_csv("data/processed/validation.csv")

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

row = df[df["Class"] == 0].iloc[0]

PAYLOAD = {
    "features": {
        f: float(row[f]) for f in features
    }
}

def test_health():
    r = requests.get(URL + "/health", timeout=10)
    assert r.status_code == 200
    assert r.json()["model_loaded"] is True

def test_missing_key():
    r = requests.post(
        URL + "/v1/predict",
        json=PAYLOAD,
        timeout=10
    )
    assert r.status_code == 401

def test_wrong_key():
    r = requests.post(
        URL + "/v1/predict",
        json=PAYLOAD,
        headers={"X-API-Key": "invalid"},
        timeout=10
    )
    assert r.status_code == 401

def test_missing_features():
    r = requests.post(
        URL + "/v1/predict",
        json={"features": {"Amount": 100}},
        headers=HEADERS,
        timeout=10
    )
    assert r.status_code == 422

def test_negative_amount():
    payload = {"features": PAYLOAD["features"].copy()}
    payload["features"]["Amount"] = -100

    r = requests.post(
        URL + "/v1/predict",
        json=payload,
        headers=HEADERS,
        timeout=10
    )
    assert r.status_code == 422

def test_invalid_type():
    payload = {"features": PAYLOAD["features"].copy()}
    payload["features"]["Amount"] = "invalid"

    r = requests.post(
        URL + "/v1/predict",
        json=payload,
        headers=HEADERS,
        timeout=10
    )
    assert r.status_code == 422

def test_extra_feature():
    payload = {"features": PAYLOAD["features"].copy()}
    payload["features"]["Unknown"] = 123

    r = requests.post(
        URL + "/v1/predict",
        json=payload,
        headers=HEADERS,
        timeout=10
    )
    assert r.status_code == 422

def test_model_info():
    r = requests.get(
        URL + "/v1/model-info",
        headers=HEADERS,
        timeout=10
    )
    assert r.status_code == 200
    assert len(r.json()["features"]) == 29

