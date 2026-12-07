import json
import requests
import pandas as pd

from dotenv import dotenv_values

key = dotenv_values(".env")["API_KEY"]

headers = {
    "X-API-Key": key
}

url = "http://127.0.0.1:8000"

response = requests.get(
    url + "/health",
    timeout=10
)

print("HEALTH:", response.json())

df = pd.read_csv(
    "data/processed/validation.csv"
)

features = [
    f"V{i}" for i in range(1, 29)
] + ["Amount"]

with open("reports/xai_results.json") as f:
    xai = json.load(f)

normal = df[df["Class"] == 0].iloc[0]
fraud = df.iloc[xai["validation_row"]]

for name, row in [
    ("NORMAL", normal),
    ("FRAUD", fraud)
]:

    payload = {
        "features": {
            f: float(row[f])
            for f in features
        }
    }

    response = requests.post(
        url + "/v1/predict",
        json=payload,
        headers=headers,
        timeout=10
    )

    print("\n===== " + name + " =====")
    print("HTTP:", response.status_code)

    response.raise_for_status()

    print(
        json.dumps(
            response.json(),
            indent=4
        )
    )
