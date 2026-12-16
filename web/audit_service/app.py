from pathlib import Path
from hmac import compare_digest
import json
import math
import os

from flask import Flask, jsonify, render_template_string, request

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


def audit_data():
    return {
        "model_audit": {
            name: read_report(filename)
            for name, filename in REPORTS.items()
        },
        "active_model": "Logistic Regression",
        "active_model_version": "1"
    }


@app.get("/v1/audit")
def audit():
    try:
        return jsonify(audit_data())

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


# Kept with the Flask entry point so the existing single-file container can serve it.
AUDIT_PAGE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#F5F7FB">
<title>Audit IA · FraudGuard-AI</title>
<style>
:root{color-scheme:light;font:15px/1.5 Inter,"Segoe UI",system-ui,sans-serif;background:#F5F7FB;color:#0F172A}
*{box-sizing:border-box}body{margin:0}h1,h2,p{margin:0}small,p{color:#64748B}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px max(18px,calc((100% - 1120px)/2));background:#fff;border-bottom:1px solid #E2E8F0}
.brand{display:flex;align-items:center;gap:10px;font-size:18px;font-weight:750;letter-spacing:-.04em;white-space:nowrap}
.mark{display:grid;place-items:center;background:#2563EB;color:white;border-radius:11px;width:40px;height:40px}
.accent{color:#2563EB}.scope{font-size:13px;font-weight:650;color:#475569;white-space:nowrap}
main{max-width:1160px;margin:auto;padding:30px 20px}h1{font-size:clamp(1.9rem,4vw,2.5rem);letter-spacing:-.05em}h2{font-size:1.14rem;letter-spacing:-.02em}
.lead{margin:2px 0 22px}.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:16px}
.kpi,section.panel{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:18px;box-shadow:0 8px 28px #0f172a06;min-width:0}
.kpi p{font-size:.84rem}.kpi strong{display:block;font-size:clamp(1.2rem,2.5vw,1.8rem);letter-spacing:-.045em;margin:3px 0;overflow-wrap:anywhere}
.kpi .model{font-size:1.23rem}.kpi .success{color:#166534}.kpi .warning{color:#92400E}
section.panel{margin-bottom:16px}.panel>p{margin:3px 0 13px}.table-wrap{overflow:auto;border:1px solid #E2E8F0;border-radius:9px}
:focus-visible{outline:2px solid #2563EB;outline-offset:3px}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:.87rem}
th,td{text-align:left;padding:11px 12px;border-bottom:1px solid #EDF2F7;font-variant-numeric:tabular-nums}tr:last-child td{border-bottom:0}
th{background:#F7F9FC;color:#475569;font-size:.78rem}footer{color:#64748B;font-size:.82rem}
.issue{border:1px solid #F3D9A9;border-radius:10px;background:#FFF6E7;color:#92400E;padding:16px}
@media(max-width:700px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.kpi,section.panel{padding:13px}header{flex-wrap:wrap}}
</style>
</head>
<body>
<header>
    <div class="brand"><span class="mark"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s7-3.5 7-10V5l-7-3-7 3v7c0 6.5 7 10 7 10zM9 12l2 2 4-4"/></svg></span><span>FraudGuard<span class="accent">-AI</span></span></div>
    <span class="scope">Validation historique</span>
</header>
<main>
    <h1>Audit IA</h1>
    <p class="lead">Rapports de validation des modèles et performances par groupe de montants.</p>
    {% if unavailable %}
        <p class="issue" role="alert">Service d’audit indisponible. Les rapports n’ont pas pu être chargés.</p>
    {% else %}
        <section class="kpis" aria-label="Résumé de la validation">
            <div class="kpi"><p>Modèle actif déclaré</p><strong class="model">{{ report.active_model }}</strong><small>Version {{ report.active_model_version }}</small></div>
            <div class="kpi"><p>Validation</p><strong>{{ fair.overall.count|integer }}</strong><small>Transactions historiques</small></div>
            <div class="kpi"><p>Recall global</p><strong class="success">{{ fair.overall.recall|percentage }}</strong><small>Sur le jeu de validation</small></div>
            <div class="kpi"><p>Écart maximal de recall</p><strong class="warning">{{ fair.group_disparities.recall|percentage("points") }}</strong><small>Entre groupes de montants</small></div>
        </section>
        <section class="panel"><h2>Comparaison des modèles candidats</h2><p>H2O AutoML et InterpretML · Jeu de validation</p>
            <div class="table-wrap" role="region" aria-label="Comparaison des modèles" tabindex="0">
                <table aria-label="Comparaison des modèles"><thead><tr><th scope="col">Modèle</th><th scope="col">Average Precision</th><th scope="col">Recall</th><th scope="col">Precision</th><th scope="col">Alertes</th></tr></thead>
                <tbody>{% for label, metrics in models %}<tr><td><strong>{{ label }}</strong></td><td>{{ metrics.average_precision|percentage }}</td><td>{{ metrics.recall|percentage }}</td><td>{{ metrics.precision|percentage }}</td><td>{{ metrics.alerts|integer }}</td></tr>{% endfor %}</tbody></table>
            </div>
        </section>
        <section class="panel"><h2>Performances par groupe de montants</h2><p>FAIRLEARN · Jeu de validation</p>
            <div class="table-wrap" role="region" aria-label="Performances par groupe" tabindex="0">
                <table aria-label="Performances par groupe"><thead><tr><th scope="col">Groupe</th><th scope="col">Transactions</th><th scope="col">Fraudes</th><th scope="col">Recall</th><th scope="col">Faux positifs</th><th scope="col">Taux d’alertes</th></tr></thead>
                <tbody>{% for name, group in fair.by_group.items() %}<tr><td><strong>{{ labels.get(name, name) }}</strong></td><td>{{ group.count|integer }}</td><td>{{ group.fraud_count|integer }}</td><td>{{ group.recall|percentage }}</td><td>{{ group.false_positive_rate|percentage }}</td><td>{{ group.alert_rate|percentage }}</td></tr>{% endfor %}</tbody></table>
            </div>
        </section>
        <footer>L’audit porte sur les montants uniquement. L’équité démographique reste non évaluée.</footer>
    {% endif %}
</main>
</body>
</html>"""


@app.template_filter("percentage")
def percentage(value, suffix="%"):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return "—"
    return f"{value * 100:.2f}".replace(".", ",") + f" {suffix}"


@app.template_filter("integer")
def integer(value):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return "—"
    return f"{value:,.0f}".replace(",", " ")


@app.get("/audit/")
def audit_interface():
    try:
        report = audit_data()
        reports = report["model_audit"]
        return render_template_string(
            AUDIT_PAGE,
            report=report,
            fair=reports["fairlearn"],
            models=[
                ("H2O AutoML", reports["h2o"]["metrics"]),
                ("InterpretML – EBM", reports["interpretml"]),
            ],
            labels={"Low": "Faible (0–50)", "Medium": "Moyen (>50–200)", "High": "Élevé (>200)"},
        )
    except (OSError, KeyError, TypeError, ValueError):
        app.logger.exception("Report interface unavailable")
        return render_template_string(AUDIT_PAGE, unavailable=True), 503




@app.get("/v2/audit")
def sparkov_audit():
    try:
        path = Path(__file__).with_name(
            "sparkov6_report.json"
        )

        with path.open(encoding="utf-8") as f:
            report = json.load(f)

        if len(report["features"]) != 6:
            raise ValueError("Invalid model schema")

        return jsonify(report)

    except (OSError, ValueError, KeyError, TypeError):
        app.logger.exception("Sparkov audit unavailable")

        return jsonify({
            "error": "Audit report unavailable"
        }), 503


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False
    )
