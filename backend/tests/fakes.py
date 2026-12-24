"""In-memory stand-ins for the Supabase client (tables + auth)."""

from __future__ import annotations

from datetime import datetime
import uuid
from types import SimpleNamespace
from typing import Any


class Resp:
    def __init__(self, data, count=None):
        self.data = data
        self.count = count


def _as_time(value):
    return datetime.fromisoformat(value) if isinstance(value, str) else value


class FakeQuery:
    def __init__(self, db, table):
        self.db, self.table = db, table
        self.op = None
        self.payload = None
        self.filters = {}
        self.ranges = []  # (column, op, value)
        self.members = []  # (column, values)
        self.opts = {}
        self.order_by = None
        self.row_limit = None
        self.count_method = None

    def select(self, *args, count=None, **_kwargs):
        self.op = "select"
        self.count_method = count
        return self

    def insert(self, payload):
        self.op, self.payload = "insert", payload
        return self

    def upsert(self, payload, **opts):
        self.op, self.payload, self.opts = "upsert", payload, opts
        return self

    def update(self, payload):
        self.op, self.payload = "update", payload
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters[col] = val
        return self

    def gte(self, col, val):
        self.ranges.append((col, "gte", val))
        return self

    def lte(self, col, val):
        self.ranges.append((col, "lte", val))
        return self

    def lt(self, col, val):
        self.ranges.append((col, "lt", val))
        return self

    def gt(self, col, val):
        self.ranges.append((col, "gt", val))
        return self

    def in_(self, col, values):
        self.members.append((col, list(values)))
        return self

    def order(self, col, desc=False):
        self.order_by = (col, desc)
        return self

    def limit(self, n):
        self.row_limit = n
        return self

    def _matches(self, row):
        if not all(row.get(k) == v for k, v in self.filters.items()):
            return False
        for col, values in self.members:
            if row.get(col) not in values:
                return False
        for col, op, value in self.ranges:
            current, bound = _as_time(row.get(col)), _as_time(value)
            if current is None:
                return False
            if op == "gte" and not current >= bound:
                return False
            if op == "lte" and not current <= bound:
                return False
            if op == "gt" and not current > bound:
                return False
            if op == "lt" and not current < bound:
                return False
        return True

    def execute(self):
        db, t = self.db, self.table
        db.log.append((t, self.op, self.payload, dict(self.filters), self.opts))
        rows = db.tables.setdefault(t, [])
        if self.op == "select":
            hit = [r for r in rows if self._matches(r)]
            if self.order_by:
                col, desc = self.order_by
                hit.sort(key=lambda r: _as_time(r.get(col)) or datetime.min.replace(tzinfo=datetime.now().astimezone().tzinfo), reverse=desc)
            return Resp(
                hit[: self.row_limit] if self.row_limit else hit,
                count=len(hit) if self.count_method else None,
            )
        if self.op == "insert":
            row = {"id": str(uuid.uuid4()), "created_at": datetime.now().astimezone().isoformat(), **self.payload}
            rows.append(row)
            return Resp([row])
        if self.op == "upsert":
            key = self.opts["on_conflict"]
            existing = next((r for r in rows if r.get(key) == self.payload.get(key)), None)
            if existing:
                if self.opts.get("ignore_duplicates"):
                    return Resp([])
                existing.update(self.payload)
                return Resp([existing])
            row = {"id": len(rows) + 1, **self.payload}
            rows.append(row)
            return Resp([row])
        if self.op == "update":
            hit = [r for r in rows if self._matches(r)]
            for r in hit:
                r.update(self.payload)
            return Resp(hit)
        if self.op == "delete":
            db.tables[t] = [r for r in rows if not self._matches(r)]
            return Resp([])


class FakeDB:
    """Tables only (used by the webhook, which needs no auth)."""

    def __init__(self):
        self.tables: dict[Any, list[dict]] = {}
        self.log: list[tuple] = []

    def table(self, name):
        return FakeQuery(self, name)


class FakeAuthAdmin:
    def __init__(self, auth):
        self.auth = auth

    def create_user(self, payload):
        if any(u["email"] == payload["email"] for u in self.auth.users.values()):
            raise RuntimeError("User already registered")
        user_id = str(uuid.uuid4())
        token = f"token_{user_id}"
        self.auth.users[token] = {"id": user_id, "email": payload["email"], "password": payload["password"], "refresh": f"refresh_{user_id}"}
        return SimpleNamespace(user=SimpleNamespace(id=user_id, email=payload["email"]))

    def update_user_by_id(self, user_id, payload):
        for user in self.auth.users.values():
            if user["id"] == user_id:
                user.update(payload)
                return SimpleNamespace(user=SimpleNamespace(id=user_id, email=user["email"]))
        raise RuntimeError("user not found")

    def delete_user(self, user_id):
        self.auth.users = {t: u for t, u in self.auth.users.items() if u["id"] != user_id}


class FakeAuth:
    def __init__(self, users: dict[str, dict]):
        # access_token -> {"id", "email", "password", "refresh"}
        self.users = users
        self.signed_out = False
        self.admin = FakeAuthAdmin(self)
        self.current_user_id = None

    def _session(self, token: str):
        user = self.users[token]
        return SimpleNamespace(
            session=SimpleNamespace(
                access_token=token, refresh_token=user["refresh"], expires_at=1_900_000_000
            ),
            user=SimpleNamespace(id=user["id"], email=user["email"]),
        )

    def sign_in_with_password(self, credentials):
        for token, user in self.users.items():
            if (user["email"], user["password"]) == (credentials["email"], credentials["password"]):
                return self._session(token)
        raise RuntimeError("invalid credentials")

    def refresh_session(self, refresh_token):
        for token, user in self.users.items():
            if user["refresh"] == refresh_token:
                return self._session(token)
        raise RuntimeError("bad refresh token")

    def get_user(self, token):
        if token not in self.users:
            raise RuntimeError("invalid jwt")
        self.current_user_id = self.users[token]["id"]
        return SimpleNamespace(user=SimpleNamespace(id=self.users[token]["id"], email=self.users[token]["email"]))

    def update_user(self, payload):
        # Tests use one shared fake client; update the most recently
        # authenticated user, falling back to the first user.
        target = self.current_user_id
        for user in self.users.values():
            if target is None or user["id"] == target:
                if payload.get("current_password") != user["password"]:
                    raise RuntimeError("current password required")
                user["password"] = payload["password"]
                return SimpleNamespace(user=SimpleNamespace(id=user["id"], email=user["email"]))
        raise RuntimeError("user not found")

    def sign_out(self):
        self.signed_out = True


class FakeSupabase(FakeDB):
    """Tables + auth + postgrest hook, as a signed-in dashboard client."""

    def __init__(self, users: dict[str, dict]):
        super().__init__()
        self.auth = FakeAuth(users)
        self.postgrest = SimpleNamespace(auth=lambda token: None)
