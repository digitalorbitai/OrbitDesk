"""Service-role repository for clinic user administration and audit logs.

This repository must only be constructed with the server-side service-role
client. Clinic-facing routes authorize the caller before using it, and every
clinic query explicitly excludes internal super-admin profiles.
"""

from __future__ import annotations

from typing import Any

from app.core.constants import AUDIT_LOG_LIMIT
from app.repositories.common import Column, PersistenceError, PersistenceOperation, Table, all_rows, first_row

PROFILE_COLUMNS = ",".join([
    Column.ID, Column.EMAIL, Column.FULL_NAME, Column.ROLE, Column.IS_ACTIVE,
    Column.MUST_CHANGE_PASSWORD, Column.IS_INTERNAL_SUPER_ADMIN,
    Column.LAST_LOGIN_AT, Column.CREATED_AT, "updated_at",
])


class UserRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    def list_clinic_users(self) -> list[dict]:
        try:
            return all_rows(
                self._client.table(Table.PROFILES).select(PROFILE_COLUMNS)
                .eq(Column.IS_INTERNAL_SUPER_ADMIN, False)
                .order(Column.CREATED_AT).execute()
            )
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_LOOKUP) from exc

    def get_clinic_user(self, user_id: str) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.PROFILES).select(PROFILE_COLUMNS)
                .eq(Column.ID, user_id).eq(Column.IS_INTERNAL_SUPER_ADMIN, False)
                .limit(1).execute()
            )
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_LOOKUP) from exc

    def get_profile_by_email(self, email: str) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.PROFILES).select(PROFILE_COLUMNS)
                .eq(Column.EMAIL, email.lower()).limit(1).execute()
            )
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_LOOKUP) from exc

    def insert_clinic_profile(self, profile: dict) -> dict:
        try:
            row = first_row(self._client.table(Table.PROFILES).insert(profile).execute())
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_CREATE) from exc
        if row is None:
            raise PersistenceError(PersistenceOperation.USER_CREATE)
        return row

    def update_clinic_profile(self, user_id: str, changes: dict) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.PROFILES).update(changes)
                .eq(Column.ID, user_id).eq(Column.IS_INTERNAL_SUPER_ADMIN, False)
                .execute()
            )
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_UPDATE) from exc

    def update_own_security_flags(self, user_id: str, changes: dict) -> None:
        try:
            self._client.table(Table.PROFILES).update(changes).eq(Column.ID, user_id).execute()
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.USER_UPDATE) from exc

    def insert_audit_log(self, entry: dict) -> None:
        try:
            self._client.table(Table.SECURITY_AUDIT_LOGS).insert(entry).execute()
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.AUDIT_LOG) from exc

    def list_audit_logs(self) -> list[dict]:
        try:
            return all_rows(
                self._client.table(Table.SECURITY_AUDIT_LOGS)
                .select("*").order(Column.CREATED_AT, desc=True)
                .limit(AUDIT_LOG_LIMIT).execute()
            )
        except Exception as exc:
            raise PersistenceError(PersistenceOperation.AUDIT_LOG) from exc
