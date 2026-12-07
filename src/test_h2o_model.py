from pathlib import Path
import json

import h2o
import numpy as np

from sklearn.metrics import average_precision_score

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "reports/h2o_metrics.json") as f:
    report = json.load(f)

assert h2o.__version__ == report["h2o_version"]

h2o.init(
    ip="127.0.0.1",
    port=54325,
    name="fraudguard-h2o",
    nthreads=2,
    max_mem_size="1G"
)

try:
    h2o.no_progress()

    model = h2o.load_model(
        str(ROOT / report["model_path"])
    )

    val = h2o.import_file(
        str(ROOT / "data/processed/validation.csv")
    )

    scores = model.predict(
        val[report["features"]]
    ).as_data_frame()["p1"].to_numpy()

    y = val["Class"].as_data_frame().iloc[:, 0].astype(int)

    ap = average_precision_score(y, scores)

    alerts = int(
        (scores >= report["metrics"]["threshold"]).sum()
    )

    assert np.isclose(
        ap,
        report["metrics"]["average_precision"],
        atol=1e-8
    )

    assert alerts == report["metrics"]["alerts"]
    assert alerts <= report["validation_alert_budget"]

    print("Model:", model.model_id)
    print("Average Precision:", ap)
    print("Alerts:", alerts)
    print("H2O model reload: PASSED")
    print("Prediction consistency: PASSED")
    print("Alert budget: PASSED")

finally:
    h2o.cluster().shutdown(prompt=False)
