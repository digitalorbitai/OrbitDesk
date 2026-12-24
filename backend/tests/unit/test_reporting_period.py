from datetime import datetime
from zoneinfo import ZoneInfo

from app.domain.enums import DashboardPeriod
from app.domain.reporting_period import resolve_period

NOW = datetime(2026, 12, 23, 10, 30, tzinfo=ZoneInfo("America/Toronto"))


def test_today_starts_at_toronto_midnight():
    start, end = resolve_period(DashboardPeriod.TODAY, now=NOW)
    assert start == datetime(2026, 12, 23, 0, 0, tzinfo=ZoneInfo("America/Toronto"))
    assert end == NOW


def test_pilot_so_far_starts_at_launch_time():
    start, end = resolve_period(DashboardPeriod.PILOT_SO_FAR, now=NOW)
    assert start == datetime(2026, 12, 23, 18, 30, tzinfo=ZoneInfo("America/Toronto"))
    assert end == NOW
