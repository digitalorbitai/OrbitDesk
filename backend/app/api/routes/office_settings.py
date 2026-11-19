"""Practice-level settings."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_dashboard_repository
from app.api.openapi import STAFF_ERRORS
from app.core.constants import API_V1_PREFIX, OFFICE_SETTINGS_PATH
from app.domain.enums import ApiTag
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import OfficeSettingsResponse
from app.services import dashboard_service

router = APIRouter(prefix=f"{API_V1_PREFIX}{OFFICE_SETTINGS_PATH}", tags=[ApiTag.OFFICE])


@router.get(
    "",
    response_model=OfficeSettingsResponse,
    summary="Get office settings",
    description="Returns the practice name for the dashboard header ('Dental Office' if none is configured).",
    responses=STAFF_ERRORS,
)
def get_office_settings(
    repository: Annotated[DashboardRepository, Depends(get_dashboard_repository)],
) -> OfficeSettingsResponse:
    return OfficeSettingsResponse(practice_name=dashboard_service.get_practice_name(repository))
