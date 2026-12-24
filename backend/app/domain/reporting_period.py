"""Turn a dashboard period selection into a concrete time range (clinic time zone)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.constants import DAY_PERIOD_HOURS, PILOT_START_AT, REPORTING_TIME_ZONE, WEEK_PERIOD_DAYS
from app.core.error_messages import ErrorMessage
from app.domain.enums import DashboardPeriod

TIME_ZONE = ZoneInfo(REPORTING_TIME_ZONE)


class InvalidReportingPeriodError(ValueError):
    def __init__(self, message: ErrorMessage) -> None:
        super().__init__(message.value)
        self.message = message


def resolve_period(
    period: DashboardPeriod,
    start_date: date | None = None,
    end_date: date | None = None,
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    """Return an inclusive (start, end) range for the period."""
    now = now or datetime.now(TIME_ZONE)

    if period == DashboardPeriod.TODAY:
        return now.replace(hour=0, minute=0, second=0, microsecond=0), now
    if period == DashboardPeriod.LAST_24_HOURS:
        return now - timedelta(hours=DAY_PERIOD_HOURS), now
    if period == DashboardPeriod.PILOT_SO_FAR:
        pilot_start = datetime.fromisoformat(PILOT_START_AT).replace(tzinfo=TIME_ZONE)
        return pilot_start, now
    if period == DashboardPeriod.LAST_7_DAYS:
        return now - timedelta(days=WEEK_PERIOD_DAYS), now
    if period == DashboardPeriod.THIS_MONTH:
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), now
    if period == DashboardPeriod.CUSTOM:
        if start_date is None or end_date is None:
            raise InvalidReportingPeriodError(ErrorMessage.CUSTOM_PERIOD_REQUIRED)
        if start_date > end_date:
            raise InvalidReportingPeriodError(ErrorMessage.INVALID_DATE_RANGE)
        return (
            datetime.combine(start_date, time.min, tzinfo=TIME_ZONE),
            datetime.combine(end_date, time.max, tzinfo=TIME_ZONE),
        )
    return now - timedelta(hours=DAY_PERIOD_HOURS), now
