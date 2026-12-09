# Phase 1 — FraudGuard Compose

Build only: `docker compose config --quiet`, then `docker compose build mlflow flask`.
The FastAPI service uses the same local image as MLflow.
Do not start services until existing native services and database containers are stopped, MLflow SQLite is backed up and migrated into docker/state/mlflow, and artifact paths are checked. Never use two PostgreSQL or Redis instances on the same data volumes.
Existing external data volumes are referenced, not created or deleted. All published ports bind to local loopback. No secrets in the archive. Linux wheel availability and actual build/startup must be verified on the target PC. Django, Prefect, Node-RED and mobile are not migrated by this phase.
