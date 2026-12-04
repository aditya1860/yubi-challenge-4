"""P3 tests: B3 rolling-window frequency caps and D3 timezone/DST/quarantine."""

from datetime import datetime, timedelta, timezone

from voiceguard.events import parse_event
from voiceguard.verify.rolling import RollingFrequencyStore


def test_rolling_store_out_of_order_and_eviction():
    store = RollingFrequencyStore(max_daily=2, max_weekly=4, max_customers=3)
    t0 = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)  # 10:30 IST

    # Out-of-order arrival on same local day
    ex1, d1, _ = store.record_and_check("c1", t0 + timedelta(hours=2), "Asia/Kolkata")
    ex2, d2, _ = store.record_and_check("c1", t0, "Asia/Kolkata")
    ex3, d3, _ = store.record_and_check("c1", t0 + timedelta(hours=1), "Asia/Kolkata")
    assert not ex1 and not ex2
    assert ex3 and d3 == 3

    # Eviction when exceeding max_customers=3
    for cid in ("c2", "c3", "c4"):
        store.record_and_check(cid, t0, "Asia/Kolkata")
    assert len(store._store) == 3
    assert "c1" not in store._store


def test_dst_and_midnight_crossing_and_invalid_tz():
    store = RollingFrequencyStore(max_daily=1, max_weekly=5)
    # 2026-03-08 is US DST spring-forward day
    t_utc = datetime(2026, 3, 8, 23, 30, tzinfo=timezone.utc)  # 19:30 EDT (same day)
    t_next_utc = datetime(2026, 3, 9, 2, 0, tzinfo=timezone.utc)  # 22:00 EDT (STILL March 8 local!)
    ex1, d1, _ = store.record_and_check("dst-cust", t_utc, "America/New_York")
    ex2, d2, _ = store.record_and_check("dst-cust", t_next_utc, "America/New_York")
    assert not ex1 and d1 == 1
    assert ex2 and d2 == 2  # Both are March 8 in America/New_York

    ev, q = parse_event(
        {
            "event_type": "call_started",
            "event_id": "e1",
            "call_id": "c-bad-tz",
            "seq": 0,
            "ts": "2026-05-15T10:00:00Z",
            "customer_id": "cust-1",
            "customer_local_tz": "Mars/Olympus",
            "language": "en",
        }
    )
    assert ev is None and q is not None and q.reason_code == "SCHEMA_VALIDATION_ERROR"
