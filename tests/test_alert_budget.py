from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from api.alert_budget import AlertBudget


def test_concurrent_alert_budget():

    prefix = f"fraudguard:test:{uuid4().hex}"

    manager1 = AlertBudget(
        limit=500,
        prefix=prefix
    )

    manager2 = AlertBudget(
        limit=500,
        prefix=prefix
    )

    key = manager1.current_key()

    def send_alert(i):

        manager = manager1 if i % 2 == 0 else manager2

        return manager.reserve(True)

    try:

        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(
                pool.map(send_alert, range(600))
            )

        created = sum(result[0] for result in results)
        rejected = len(results) - created

        status = manager1.status()

        print("\nSimulated requests:", len(results))
        print("Alerts created:", created)
        print("Alerts rejected:", rejected)
        print("Redis status:", status)

        assert created == 500
        assert rejected == 100
        assert status["alerts_today"] == 500
        assert status["remaining_alerts"] == 0

        assert all(
            count <= 500
            for _, count in results
        )

        manager3 = AlertBudget(
            limit=500,
            prefix=prefix
        )

        assert manager3.reserve(True) == (False, 500)

    finally:
        manager1.client.delete(key)


def test_normal_transaction_no_alert():

    prefix = f"fraudguard:test:{uuid4().hex}"

    manager = AlertBudget(
        limit=500,
        prefix=prefix
    )

    try:
        created, count = manager.reserve(False)

        assert created is False
        assert count == 0

    finally:
        manager.client.delete(manager.current_key())
