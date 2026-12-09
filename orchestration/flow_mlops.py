from pathlib import Path
import subprocess
import json
import os

from prefect import flow, task, get_run_logger

ROOT = Path(__file__).resolve().parents[1]

if os.name == "nt":
    SCRIPTS = ROOT / ".venv" / "Scripts"
    DVC = SCRIPTS / "dvc.exe"
else:
    SCRIPTS = Path("/usr/local/bin")
    DVC = SCRIPTS / "dvc"


def run_dvc(*args):

    logger = get_run_logger()

    env = os.environ.copy()
    env["PATH"] = str(SCRIPTS) + os.pathsep + env["PATH"]

    result = subprocess.run(
        [str(DVC), *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if result.stdout:
        logger.info(result.stdout)

    if result.stderr:
        logger.warning(result.stderr)

    result.check_returncode()


@task(name="Preparation des donnees")
def prepare_data():
    run_dvc("repro", "preparation")


@task(name="Entrainement des modeles")
def train_models():
    run_dvc("repro", "entrainement")
    run_dvc("repro", "automl")


@task(name="Selection du meilleur modele")
def select_model():
    run_dvc("repro", "selection")


@task(name="Controle qualite")
def quality_gate():

    logger = get_run_logger()

    with open(ROOT / "models/candidate/metadata.json") as f:
        metrics = json.load(f)

    conditions = {
        "recall": metrics["recall"] >= 0.80,
        "average_precision": metrics["average_precision"] >= 0.70,
        "alert_budget": metrics["alerts"] <= metrics["validation_alert_budget"],
        "latency": metrics["latency_p99_ms"] < 100
    }

    for name, passed in conditions.items():
        logger.info(f"{name}: {passed}")

    if not all(conditions.values()):
        raise RuntimeError("Quality Gate FAILED")

    logger.info("Quality Gate PASSED")
    logger.info("Selected model: " + metrics["selected_model"])


@task(name="Explicabilite SHAP et LIME")
def explain_model():
    run_dvc("repro", "xai")


@task(name="Verification du pipeline")
def verify_pipeline():
    run_dvc("status")


@flow(name="FraudGuard-MLOps-Pipeline", log_prints=True)
def fraudguard_pipeline():

    prepare_data()
    train_models()
    select_model()
    quality_gate()
    explain_model()
    verify_pipeline()

    print("FraudGuard pipeline completed successfully")
    print("Candidate requires deployment approval")


if __name__ == "__main__":
    fraudguard_pipeline()
