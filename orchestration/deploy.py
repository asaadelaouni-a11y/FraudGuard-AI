from pathlib import Path
from prefect import flow
from prefect.schedules import Cron

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":

    flow.from_source(
        source=str(ROOT),
        entrypoint="orchestration/flow_mlops.py:fraudguard_pipeline"
    ).deploy(
        name="hebdomadaire",
        work_pool_name="fraudguard-pool",
        build=False,
        push=False,
        concurrency_limit=1,
        schedules=[
            Cron(
                "0 6 * * 1",
                timezone="Africa/Casablanca"
            )
        ]
    )

    print("Weekly deployment created successfully")
