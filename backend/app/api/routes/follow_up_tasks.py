"""Follow-up tasks for calls that need staff attention."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.api.dependencies import get_dashboard_repository
from app.api.openapi import error_responses
from app.api.routes.calls import EndDateQuery, PeriodQuery, StartDateQuery
from app.core.constants import API_V1_PREFIX, FOLLOW_UP_TASKS_PATH
from app.domain.enums import ApiTag, DashboardPeriod
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    FollowUpTaskResponse,
    TaskStatusHistoryResponse,
    TaskStatusUpdateRequest,
)
from app.services import dashboard_service

router = APIRouter(prefix=f"{API_V1_PREFIX}{FOLLOW_UP_TASKS_PATH}", tags=[ApiTag.FOLLOW_UP_TASKS])


@router.get(
    "",
    response_model=list[FollowUpTaskResponse],
    summary="List follow-up tasks in a reporting period",
    description=(
        "Returns the follow-up tasks for calls created in the period, newest first. "
        "Only calls where AI consent was granted have tasks shown."
    ),
    responses=error_responses(
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.INTERNAL_SERVER_ERROR,
    ),
)
def list_follow_up_tasks(
    repository: Annotated[DashboardRepository, Depends(get_dashboard_repository)],
    period: PeriodQuery = DashboardPeriod.LAST_24_HOURS,
    start_date: StartDateQuery = None,
    end_date: EndDateQuery = None,
) -> list[dict]:
    return dashboard_service.list_follow_up_tasks(repository, period, start_date, end_date)


@router.get(
    "/{task_id}/history",
    response_model=list[TaskStatusHistoryResponse],
    summary="List a task's status history",
    description=(
        "Returns every status change of the task, newest first, with who made it and when. "
        "The list is empty when the status has never been changed. Entries are recorded "
        "by the database and cannot be edited or deleted through the API."
    ),
    responses=error_responses(
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.NOT_FOUND,
        HTTPStatus.INTERNAL_SERVER_ERROR,
    ),
)
def get_follow_up_task_history(
    task_id: Annotated[int, Path(description="ID of the follow-up task.", ge=1)],
    repository: Annotated[DashboardRepository, Depends(get_dashboard_repository)],
) -> list[dict]:
    return dashboard_service.get_task_history(repository, task_id)


@router.patch(
    "/{task_id}/status",
    response_model=FollowUpTaskResponse,
    summary="Change a task's status",
    description=(
        "Sets the task to `To-Do`, `In Progress` or `Complete`. `Complete` records the "
        "completion time and marks the call's follow-up as `Resolved`; any other status "
        "clears the completion time and is copied onto the call. The database records who "
        "made the change (`updated_by`) and adds an entry to the task's history. Returns the updated task."
    ),
    responses=error_responses(
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.NOT_FOUND,
        HTTPStatus.INTERNAL_SERVER_ERROR,
    ),
)
def update_follow_up_task_status(
    task_id: Annotated[int, Path(description="ID of the follow-up task.", ge=1)],
    body: TaskStatusUpdateRequest,
    repository: Annotated[DashboardRepository, Depends(get_dashboard_repository)],
) -> dict:
    return dashboard_service.update_task_status(repository, task_id, body.status)
