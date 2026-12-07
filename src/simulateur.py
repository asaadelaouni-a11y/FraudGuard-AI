from pathlib import Path
from collections import Counter
from time import sleep, perf_counter
import argparse
import json

import pandas as pd
import requests

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()

parser.add_argument("--count", type=int, default=50)
parser.add_argument("--frauds", type=int, default=5)
parser.add_argument("--interval", type=float, default=1)

args = parser.parse_args()

if not 0 <= args.frauds <= args.count or args.count < 1:
    parser.error("Invalid transaction count")

if args.interval < 0:
    parser.error("Interval must be positive")

config = dotenv_values(ROOT / ".env")

URL = "http://127.0.0.1:8000"

headers = {
    "X-API-Key": config["API_KEY"]
}

df = pd.read_csv(
    ROOT / "data/processed/validation.csv"
)

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

normal = df[df["Class"] == 0].sample(
    n=args.count - args.frauds,
    replace=True,
    random_state=42
)

fraud = df[df["Class"] == 1].sample(
    n=args.frauds,
    replace=True,
    random_state=42
)

transactions = pd.concat(
    [normal, fraud]
).sample(
    frac=1,
    random_state=42
).reset_index(drop=True)

results = []
counts = Counter()

print("===== FRAUDGUARD SIMULATOR =====")
print("Transactions:", args.count)
print("Simulated frauds:", args.frauds)
print("Interval:", args.interval, "seconds")

with requests.Session() as session:

    session.headers.update(headers)

    health = session.get(
        URL + "/health",
        timeout=5
    )

    health.raise_for_status()

    for i, row in transactions.iterrows():

        payload = {
            "features": {
                f: float(row[f])
                for f in features
            }
        }

        start = perf_counter()

        try:

            response = session.post(
                URL + "/v1/predict",
                json=payload,
                timeout=5
            )

            response.raise_for_status()

            result = response.json()

            http_ms = (perf_counter() - start) * 1000

            decision = result["decision"]

            counts[decision] += 1

            results.append({
                "actual_class": int(row["Class"]),
                "predicted_class": result["predicted_class"],
                "amount": float(row["Amount"]),
                "risk_score": result["risk_score"],
                "decision": decision,
                "http_latency_ms": http_ms
            })

            print(
                f"[{i+1}/{args.count}] "
                f"Amount={row['Amount']:.2f} | "
                f"Risk={result['risk_score']:.4f} | "
                f"{decision} | "
                f"{http_ms:.2f} ms"
            )

        except requests.RequestException as exc:

            counts["ERROR"] += 1
            print(f"Request failed: {exc}")

        if i + 1 < args.count:
            sleep(args.interval)

summary = {
    "requested_transactions": args.count,
    "successful_transactions": len(results),
    "simulated_frauds": args.frauds,
    "decisions": dict(counts),
    "results": results
}

with open(
    ROOT / "reports/simulation_results.json",
    "w"
) as f:
    json.dump(summary, f, indent=4)

print("\n===== SIMULATION SUMMARY =====")

for decision, count in counts.items():
    print(decision, ":", count)

print("Simulation completed")
