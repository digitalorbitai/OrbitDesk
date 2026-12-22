"""Calls handled by the AI receptionist."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_dashboard_repository
from app.api.openapi import error_responses
from app.core.constants import API_V1_PREFIX, CALLS_PATH, DASHBOARD_CALL_LIMIT
from app.domain.enums import ApiTag, DashboardPeriod
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import CallResponse
from app.services import dashboard_service

router = APIRouter(prefix=f"{API_V1_PREFIX}{CALLS_PATH}", tags=[ApiTag.CALLS])

PERIOD_DESCRIPTION = (
    "Reporting period: `today` (Toronto calendar day), `24h` (last 24 hours), "
    "`week` (last 7 days), `month` (since the 1st of this month), `pilot` "
    "(since pilot launch) or `custom` (requires `start_date` and `end_date`). "
    "Dates are interpreted in the clinic's time zone (America/Toronto)."
)
PeriodQuery = Annotated[DashboardPeriod, Query(description=PERIOD_DESCRIPTION)]
StartDateQuery = Annotated[
    date | None, Query(description="First day (inclusive), YYYY-MM-DD. Only for `custom`.")
]
EndDateQuery = Annotated[
    date | None, Query(description="Last day (inclusive), YYYY-MM-DD. Only for `custom`.")
]


@router.get(
    "",
    response_model=list[CallResponse],
    summary="List calls in a reporting period",
    description=(
        "Returns the calls created in the period, newest first (up to "
        f"{DASHBOARD_CALL_LIMIT}). Calls where AI consent was not granted contain only "
        "limited fields; the AI-derived fields are null."
    ),
    responses=error_responses(
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.INTERNAL_SERVER_ERROR,
    ),
)
def list_calls(
    repository: Annotated[DashboardRepository, Depends(get_dashboard_repository)],
    period: PeriodQuery = DashboardPeriod.LAST_24_HOURS,
    start_date: StartDateQuery = None,
    end_date: EndDateQuery = None,
) -> list[dict]:
    return dashboard_service.list_calls(repository, period, start_date, end_date)
