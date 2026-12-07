import os
from pathlib import Path
from contextlib import asynccontextmanager

import psycopg

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from psycopg_pool import PoolTimeout, PoolClosed
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

DB_ERRORS = (psycopg.Error, PoolTimeout, PoolClosed)

pool = ConnectionPool(
    kwargs={
        "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "port": int(os.getenv("POSTGRES_PORT", "5433")),
        "dbname": "fraudguard",
        "user": "fraudguard",
        "password": os.environ["POSTGRES_PASSWORD"],
        "connect_timeout": 5,
        "row_factory": dict_row
    },
    min_size=2,
    max_size=10,
    timeout=1,
    open=False
)


def init_database():

    with pool.connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id BIGSERIAL PRIMARY KEY,
                request_id UUID UNIQUE NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                amount DOUBLE PRECISION NOT NULL,
                risk_score DOUBLE PRECISION NOT NULL,
                threshold DOUBLE PRECISION NOT NULL,
                predicted_class INTEGER NOT NULL,
                decision VARCHAR(50) NOT NULL,
                alert_created BOOLEAN NOT NULL,
                model_version VARCHAR(20) NOT NULL,
                decision_latency_ms DOUBLE PRECISION,
                features JSONB NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_transactions_date
            ON transactions(created_at DESC)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_transactions_decision
            ON transactions(decision)
        """)

    print("PostgreSQL tables initialized")


@asynccontextmanager
async def lifespan(app):

    try:
        pool.open(wait=True, timeout=10)
        init_database()

        print("PostgreSQL pool connected")

        yield

    finally:
        pool.close()


def save_transaction(
    request_id,
    features,
    risk_score,
    threshold,
    predicted_class,
    decision,
    alert_created,
    model_version,
    latency_ms
):

    with pool.connection() as conn:

        conn.execute("""
            INSERT INTO transactions (
                request_id,
                amount,
                risk_score,
                threshold,
                predicted_class,
                decision,
                alert_created,
                model_version,
                decision_latency_ms,
                features
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """, (
            request_id,
            features["Amount"],
            risk_score,
            threshold,
            predicted_class,
            decision,
            alert_created,
            model_version,
            latency_ms,
            Jsonb(features)
        ))


def get_transactions(limit=50):

    with pool.connection() as conn:

        return conn.execute("""
            SELECT
                request_id,
                created_at,
                amount,
                risk_score,
                predicted_class,
                decision,
                alert_created,
                model_version,
                decision_latency_ms
            FROM transactions
            ORDER BY created_at DESC, id DESC
            LIMIT %s
        """, (limit,)).fetchall()


def get_statistics():

    with pool.connection() as conn:

        return conn.execute("""
            SELECT
                COUNT(*) AS total_transactions,

                COUNT(*) FILTER (
                    WHERE decision = 'APPROVED'
                ) AS approved,

                COUNT(*) FILTER (
                    WHERE decision = 'BLOCKED'
                ) AS blocked,

                COUNT(*) FILTER (
                    WHERE decision = 'HOLD_BUDGET_EXHAUSTED'
                ) AS held,

                COUNT(*) FILTER (
                    WHERE alert_created = TRUE
                ) AS total_alerts,

                COALESCE(
                    SUM(amount), 0
                ) AS total_amount,

                COALESCE(
                    AVG(decision_latency_ms), 0
                ) AS average_decision_latency_ms

            FROM transactions
        """).fetchone()


def ping():

    with pool.connection() as conn:
        conn.execute("SELECT 1")

    return True
