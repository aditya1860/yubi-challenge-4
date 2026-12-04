"""Bounded O(1) amortized rolling-window per-customer frequency cap store."""

from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


class RollingFrequencyStore:
    """Tracks per-customer call timestamps with bounded LRU memory and TTL eviction."""

    def __init__(self, max_daily: int = 3, max_weekly: int = 10, max_customers: int = 100_000) -> None:
        self.max_daily = max_daily
        self.max_weekly = max_weekly
        self.max_customers = max_customers
        self._store: OrderedDict[str, list[datetime]] = OrderedDict()

    def record_and_check(self, customer_id: str, ts: datetime, tz_name: str) -> tuple[bool, int, int]:
        """Record call timestamp and return (exceeded, daily_count, weekly_count)."""
        tz = ZoneInfo(tz_name)
        local_date = ts.astimezone(tz).date()
        week_cutoff = ts - timedelta(days=7)

        if customer_id in self._store:
            self._store.move_to_end(customer_id)
            history = self._store[customer_id]
        else:
            if len(self._store) >= self.max_customers:
                self._store.popitem(last=False)
            history = []
            self._store[customer_id] = history

        history.append(ts)
        # Evict entries older than 7 days relative to max seen timestamp
        max_ts = max(history)
        cutoff = max_ts - timedelta(days=7)
        history[:] = [t for t in history if t >= cutoff]

        daily_count = sum(1 for t in history if t.astimezone(tz).date() == local_date)
        weekly_count = sum(1 for t in history if t >= week_cutoff)
        exceeded = daily_count > self.max_daily or weekly_count > self.max_weekly
        return exceeded, daily_count, weekly_count
