from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.domain.enums import DashboardPeriod
from app.domain.reporting_period import resolve_period

NOW = datetime(2026, 12, 23, 10, 30, tzinfo=ZoneInfo("America/Toronto"))


def test_today_starts_at_toronto_midnight():
    start, end = resolve_period(DashboardPeriod.TODAY, now=NOW)
    assert start == datetime(2026, 12, 23, 0, 0, tzinfo=ZoneInfo("America/Toronto"))
    assert end == NOW


def test_last_24_hours_is_rolling_window():
    now = datetime(2026, 12, 24, 5, 21, tzinfo=ZoneInfo("America/Toronto"))
    start, end = resolve_period(DashboardPeriod.LAST_24_HOURS, now=now)
    assert start == now - timedelta(hours=24)
    assert end == now
    # Yesterday evening's real calls are inside the rolling window.
    assert start <= datetime(2026, 12, 23, 17, 5, tzinfo=ZoneInfo("America/Toronto")) <= end


def test_pilot_so_far_starts_at_launch_time():
    start, end = resolve_period(DashboardPeriod.PILOT_SO_FAR, now=NOW)
    assert start == datetime(2026, 12, 23, 17, 0, tzinfo=ZoneInfo("America/Toronto"))
    assert end == NOW


def test_pilot_so_far_includes_first_real_call_at_5_05_pm():
    # Forwarding was on before the official 6:30 p.m. start; the first real
    # patient call arrived Dec 23 at 5:05 p.m. and must be counted.
    now = datetime(2026, 12, 24, 8, 0, tzinfo=ZoneInfo("America/Toronto"))
    start, end = resolve_period(DashboardPeriod.PILOT_SO_FAR, now=now)
    first_real_call = datetime(2026, 12, 23, 17, 5, tzinfo=ZoneInfo("America/Toronto"))
    assert start <= first_real_call <= end
