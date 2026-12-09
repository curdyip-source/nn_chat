import threading
import time

from app.services import cdek_orders


def test_cdek_webhook_does_not_wait_for_cdek(monkeypatch):
    gate = threading.Event()

    def slow(db, body):
        gate.wait(2)

    class DummySession:
        def close(self):
            return None

    monkeypatch.setattr(cdek_orders, "SessionLocal", lambda: DummySession())
    monkeypatch.setattr(cdek_orders, "handle_status_webhook", slow)

    started = time.perf_counter()
    cdek_orders.schedule_status_webhook({"type": "ORDER_STATUS", "uuid": "x"})
    elapsed = time.perf_counter() - started
    gate.set()

    assert elapsed < 0.4
