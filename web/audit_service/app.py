from pathlib import Path
from hmac import compare_digest
import json
import os

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[2]

app = Flask(__name__)

API_KEY = os.environ.get("FRAUDGUARD_API_KEY")

if not API_KEY:
    raise RuntimeError("API key is not configured")

REPORTS = {
    "h2o": "h2o_metrics.json",
    "interpretml": "interpretml_metrics.json",
    "fairlearn": "fairlearn_metrics.json"
}


def read_report(filename):

    with open(
        ROOT / "reports" / filename,
        encoding="utf-8"
    ) as f:

        return json.load(f)


@app.before_request
def authenticate():

    if request.path == "/health":
        return None

    supplied = request.headers.get("X-API-Key", "")

    if not compare_digest(
        supplied.encode("utf-8"),
        API_KEY.encode("utf-8")
    ):
        return jsonify({
            "error": "Unauthorized"
        }), 401


@app.after_request
def security_headers(response):

    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"

    return response


@app.get("/health")
def health():

    try:

        for filename in REPORTS.values():
            read_report(filename)

    except (OSError, ValueError):

        return jsonify({
            "status": "unavailable"
        }), 503

    return jsonify({
        "status": "healthy",
        "service": "FraudGuard Audit",
        "framework": "Flask"
    })


@app.get("/v1/audit")
def audit():

    try:

        return jsonify({
            "model_audit": {
                name: read_report(filename)
                for name, filename in REPORTS.items()
            },
            "active_model": "Logistic Regression",
            "active_model_version": "1"
        })

    except (OSError, ValueError):

        app.logger.exception("Report unavailable")

        return jsonify({
            "error": "Audit report unavailable"
        }), 503


@app.get("/v1/fairness")
def fairness():

    try:
        return jsonify(
            read_report(REPORTS["fairlearn"])
        )

    except (OSError, ValueError):

        return jsonify({
            "error": "Fairlearn report unavailable"
        }), 503


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False
    )
