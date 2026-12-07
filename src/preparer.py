from pathlib import Path
import json
import pandas as pd
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "params.yaml") as f:
    params = yaml.safe_load(f)["preparation"]

df = pd.read_csv(ROOT / "data/raw/creditcard.csv")

if df.isnull().any().any():
    raise ValueError("Le dataset contient des valeurs manquantes")

if not np.isfinite(df.to_numpy()).all():
    raise ValueError("Le dataset contient des valeurs non finies")

if set(df["Class"].unique()) != {0, 1}:
    raise ValueError("Classes invalides")

df = df.sort_values("Time", kind="stable").reset_index(drop=True)

n = len(df)

# Frontieres temporelles sans separer les memes timestamps
t1 = df.iloc[int(n * params["train_size"])]["Time"]
t2 = df.iloc[int(n * (
    params["train_size"] + params["validation_size"]
))]["Time"]

train = df[df["Time"] < t1]
validation = df[(df["Time"] >= t1) & (df["Time"] < t2)]
test = df[df["Time"] >= t2]

output = ROOT / "data/processed"
output.mkdir(parents=True, exist_ok=True)

reports = ROOT / "reports"
reports.mkdir(exist_ok=True)

summary = {}

for name, part in [
    ("train", train),
    ("validation", validation),
    ("test", test)
]:
    if part["Class"].nunique() != 2:
        raise ValueError(f"Classes insuffisantes dans {name}")

    part.to_csv(output / f"{name}.csv", index=False)

    summary[name] = {
        "transactions": int(len(part)),
        "normal": int((part["Class"] == 0).sum()),
        "fraudes": int((part["Class"] == 1).sum()),
        "taux_fraude": float(part["Class"].mean())
    }

    print(f"\n--- {name.upper()} ---")
    print("Transactions :", len(part))
    print("Fraudes :", int(part["Class"].sum()))
    print("Taux de fraude :", round(part["Class"].mean()*100, 4), "%")

assert len(train) + len(validation) + len(test) == n
assert train["Time"].max() < validation["Time"].min()
assert validation["Time"].max() < test["Time"].min()

with open(reports / "data_summary.json", "w") as f:
    json.dump(summary, f, indent=4)

print("\nPreparation terminee avec succes.")
print("Distribution naturelle conservee.")
