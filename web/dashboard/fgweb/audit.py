"""Authenticated, read-only view for the Flask validation reports."""
import math
import os

import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


def pct(value):
    if value is None:
        return "N/D"
    value = float(value)
    if not math.isfinite(value):
        return "N/D"
    return f"{value * 100:.2f} %".replace(".", ",")


def make_context(payload):
    reports = payload["model_audit"]
    h2o = reports["h2o"]["metrics"]
    ebm = reports["interpretml"]
    fair = reports["fairlearn"]
    model_rows = []
    for name, report in [("H2O AutoML", h2o), ("InterpretML - EBM", ebm)]:
        model_rows.append({
            "name": name,
            "ap": pct(report["average_precision"]),
            "recall": pct(report["recall"]),
            "precision": pct(report["precision"]),
            "alerts": int(report["alerts"]),
        })
    groups = []
    for key, label in [("Low", "Faible (0–50)"), ("Medium", "Moyen (>50–200)"), ("High", "Élevé (>200)")]:
        group = fair["by_group"][key]
        groups.append({
            "label": label,
            "count": int(group["count"]),
            "frauds": int(group["fraud_count"]),
            "recall": pct(group["recall"]),
            "fpr": pct(group["false_positive_rate"]),
            "alerts": pct(group["alert_rate"]),
        })
    gap = fair["group_disparities"]["recall"]
    return {
        "active_model": payload["active_model"],
        "active_version": payload["active_model_version"],
        "model_rows": model_rows,
        "groups": groups,
        "recall": pct(fair["overall"]["recall"]),
        "recall_gap": pct(gap).replace("%", "points"),
        "validation_count": int(fair["overall"]["count"]),
    }


@login_required
@never_cache
@require_GET
def audit_page(request):
    url = os.getenv("FRAUD_AUDIT_URL", "http://127.0.0.1:5001").rstrip("/")
    try:
        response = requests.get(
            url + "/v1/audit",
            headers={"X-API-Key": settings.FRAUD_API_KEY},
            timeout=(2, 4),
            allow_redirects=False,
        )
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError("Unexpected status")
        context = make_context(response.json())
    except (requests.RequestException, ValueError, KeyError, TypeError, OverflowError):
        return render(request, "audit.html", {"unavailable": True}, status=503)
    return render(request, "audit.html", context)


@login_required
@never_cache
@require_GET
def sparkov_audit_page(request):

    url = os.getenv(
        "FRAUD_AUDIT_URL",
        "http://127.0.0.1:5001"
    ).rstrip("/")

    try:

        response = requests.get(
            url + "/v2/audit",
            headers={
                "X-API-Key": settings.FRAUD_API_KEY
            },
            timeout=(2, 10),
            allow_redirects=False
        )

        response.raise_for_status()

        if response.status_code != 200:
            raise ValueError("Unexpected status")

        r = response.json()

        if len(r["features"]) != 6:
            raise ValueError("Invalid schema")

        models = []

        for row in r["comparison"]:
            models.append({
                "name": row["Model"],
                "recall": pct(row["Recall"]),
                "precision": pct(row["Precision"]),
                "f1": pct(row["F1"]),
                "ap": pct(row["Average_Precision"]),
                "alerts": int(row["Alerts"])
            })

        groups = []

        for key, label in [
            ("gender", "Genre"),
            ("age", "Age")
        ]:

            rows = []

            for row in r["fairlearn"][key]:

                name = row.get(
                    "gender" if key == "gender"
                    else "customer_age",
                    "N/D"
                )

                rows.append({
                    "name": name,
                    "count": int(row["Transactions"]),
                    "frauds": int(row["Fraudes"]),
                    "recall": pct(row["Recall"]),
                    "precision": pct(row["Precision"]),
                    "fpr": pct(row["False_Positive_Rate"])
                })

            groups.append({
                "label": label,
                "rows": rows
            })

        shap_rows = []

        for row in r["shap_global"]:
            shap_rows.append({
                "name": row.get("Unnamed: 0", "N/D"),
                "importance": round(
                    float(row["Importance_SHAP"]), 4
                )
            })

        context = {
            "model_name": r["model_name"],
            "version": r["model_version"],
            "threshold": pct(r["threshold"]),
            "recall": pct(r["validation"]["Recall"]),
            "test_recall": pct(r["test"]["Recall"]),
            "test_precision": pct(r["test"]["Precision"]),
            "lime_r2": round(r["lime"]["local_r2"], 4),
            "gender_gap": pct(
                r["fairlearn"]["metrics"]["gender_recall_gap"]
            ).replace("%", "points"),
            "age_gap": pct(
                r["fairlearn"]["metrics"]["age_recall_gap"]
            ).replace("%", "points"),
            "models": models,
            "groups": groups,
            "shap_rows": shap_rows
        }

    except (
        requests.RequestException,
        ValueError, KeyError, TypeError, OverflowError
    ):

        return render(
            request,
            "audit_sparkov.html",
            {"unavailable": True},
            status=503
        )

    return render(
        request,
        "audit_sparkov.html",
        context
    )
