"""Ontario-only login geolocation using a local DB-IP City Lite MMDB.

The database is deliberately local: login IP addresses are not sent to an
external geolocation API. DB-IP City Lite is licensed CC BY 4.0; see
docs/LOGIN_GEO_BLOCKING.md for attribution and update instructions.
"""

from __future__ import annotations

import ipaddress
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from app.core.config import EnvVar, env

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = "/srv/geoip/dbip-city-lite.mmdb"
Lookup = Callable[[str], dict[str, Any] | None]
_reader_cache: dict[str, tuple[float, Any]] = {}


@dataclass(frozen=True)
class RequestContext:
    ip_address: str | None
    user_agent: str | None = None
    peer_address: str | None = None


@dataclass(frozen=True)
class GeoDecision:
    allowed: bool
    metadata: dict[str, Any]
    override_used: bool = False
    potentially_override_eligible: bool = False


def _parse_ip(value: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not value:
        return None
    candidate = value.strip().strip("[]")
    # Strip an IPv4 port if a proxy supplied host:port. IPv6 zone IDs are not
    # useful for geolocation and are rejected by ipaddress in older forms.
    if candidate.count(":") == 1 and "." in candidate:
        candidate = candidate.rsplit(":", 1)[0]
    candidate = candidate.split("%", 1)[0]
    try:
        parsed = ipaddress.ip_address(candidate)
    except ValueError:
        return None
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped:
        return parsed.ipv4_mapped
    return parsed


def _is_trusted_proxy_peer(peer: str | None) -> bool:
    parsed = _parse_ip(peer)
    return bool(
        parsed
        and (parsed.is_private or parsed.is_loopback or parsed.is_link_local)
    )


def extract_client_ip(peer: str | None, forwarded_for: str | None) -> str | None:
    """Return the client IP without trusting spoofable forwarded headers.

    Caddy is on the private Docker network and appends the address it saw to
    X-Forwarded-For. Therefore, when (and only when) the direct peer is a
    private/loopback/link-local proxy address, the right-most valid forwarded
    address is the client address observed by Caddy; entries to its left may
    have been supplied by the client. If the backend is reached directly from
    a public peer, forwarded headers are ignored entirely.
    """
    peer_ip = _parse_ip(peer)
    if _is_trusted_proxy_peer(peer) and forwarded_for:
        for part in reversed(forwarded_for.split(",")):
            forwarded_ip = _parse_ip(part)
            if forwarded_ip is not None:
                return str(forwarded_ip)
    return str(peer_ip) if peer_ip else None


def request_context(peer: str | None, headers: Any) -> RequestContext:
    user_agent = headers.get("user-agent") if headers is not None else None
    forwarded_for = headers.get("x-forwarded-for") if headers is not None else None
    return RequestContext(
        ip_address=extract_client_ip(peer, forwarded_for),
        user_agent=(user_agent[:512] if user_agent else None),
        peer_address=peer,
    )


def _lookup_mmdb(ip_address: str, db_path: str) -> dict[str, Any] | None:
    path = Path(db_path)
    stat = path.stat()
    if stat.st_size < 1_000_000:
        raise ValueError("GeoIP database is unexpectedly small")
    cached = _reader_cache.get(db_path)
    if cached is None or cached[0] != stat.st_mtime:
        import maxminddb  # local import so mode=off does not require the DB

        reader = maxminddb.open_database(db_path)
        _reader_cache[db_path] = (stat.st_mtime, reader)
    else:
        reader = cached[1]
    result = reader.get(ip_address)
    return result if isinstance(result, dict) else None


def _name(value: Any) -> str | None:
    if isinstance(value, dict):
        names = value.get("names")
        if isinstance(names, dict):
            name = names.get("en") or next(iter(names.values()), None)
            return str(name) if name else None
        name = value.get("name")
        return str(name) if name else None
    return str(value) if value else None


def _location_fields(record: dict[str, Any] | None) -> dict[str, Any]:
    record = record or {}
    country = record.get("country") if isinstance(record.get("country"), dict) else {}
    subdivisions = record.get("subdivisions")
    subdivision = subdivisions[0] if isinstance(subdivisions, list) and subdivisions else {}
    province = _name(subdivision)
    return {
        "country_code": country.get("iso_code"),
        "country": _name(country),
        "province": province,
        "state": province,
        "city": _name(record.get("city")),
    }


def _override_config(now: datetime) -> tuple[str | None, str | None, bool]:
    email = (env(EnvVar.LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL) or "").strip().lower() or None
    scope = (env(EnvVar.LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE) or "").strip().lower() or None
    until_raw = (env(EnvVar.LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL) or "").strip()
    if not email or scope not in {"canada", "worldwide"} or not until_raw:
        return email, scope, False
    try:
        until = datetime.fromisoformat(until_raw.replace("Z", "+00:00"))
    except ValueError:
        logger.error("LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL is invalid; override disabled")
        return email, scope, False
    if until.tzinfo is None:
        logger.error("LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL has no timezone; override disabled")
        return email, scope, False
    return email, scope, now < until.astimezone(timezone.utc)


def evaluate_login_geo(
    context: RequestContext | None,
    email: str | None,
    *,
    now: datetime | None = None,
    lookup: Lookup | None = None,
) -> GeoDecision:
    """Evaluate the Ontario policy for a login or refresh attempt."""
    context = context or RequestContext(ip_address=None)
    now = now or datetime.now(timezone.utc)
    mode = (env(EnvVar.LOGIN_GEO_MODE) or "ontario").strip().lower()
    metadata: dict[str, Any] = {
        "ip_address": context.ip_address,
        "country_code": None,
        "country": None,
        "province": None,
        "state": None,
        "city": None,
        "user_agent": context.user_agent,
        "geo_allowed": False,
        "geo_policy": "ontario_only",
        "blocked_reason": None,
        "override_used": False,
    }

    if mode == "off":
        metadata.update(
            geo_allowed=True,
            geo_policy="off",
            blocked_reason=None,
        )
        # Still record location when a database is available, but never block
        # solely because local/dev has no MMDB installed.
        if context.ip_address and lookup is not None:
            try:
                metadata.update(_location_fields(lookup(context.ip_address)))
            except Exception as exc:  # noqa: BLE001
                logger.warning("GeoIP lookup unavailable in off mode: %s", type(exc).__name__)
        elif context.ip_address:
            db_path = env(EnvVar.LOGIN_GEO_DB_PATH) or DEFAULT_DB_PATH
            if os.path.exists(db_path):
                try:
                    metadata.update(_location_fields(_lookup_mmdb(context.ip_address, db_path)))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("GeoIP lookup unavailable in off mode: %s", type(exc).__name__)
        return GeoDecision(True, metadata)

    if mode != "ontario":
        logger.error("Invalid LOGIN_GEO_MODE %r; failing closed as ontario", mode)
        metadata["geo_policy"] = "ontario_only_invalid_mode"

    parsed_ip = _parse_ip(context.ip_address)
    if parsed_ip is None:
        metadata["blocked_reason"] = "unknown_ip"
        return GeoDecision(False, metadata)
    if parsed_ip.is_private or parsed_ip.is_loopback or parsed_ip.is_link_local or parsed_ip.is_reserved or parsed_ip.is_multicast or parsed_ip.is_unspecified:
        metadata["blocked_reason"] = "non_public_ip"
        return GeoDecision(False, metadata)

    db_path = env(EnvVar.LOGIN_GEO_DB_PATH) or DEFAULT_DB_PATH
    try:
        record = lookup(str(parsed_ip)) if lookup is not None else _lookup_mmdb(str(parsed_ip), db_path)
    except Exception as exc:  # noqa: BLE001 - fail closed, health stays up
        logger.error(
            "Login GeoIP database unavailable at %s (%s); failing closed",
            db_path,
            type(exc).__name__,
        )
        metadata["blocked_reason"] = "geo_database_unavailable"
        return GeoDecision(False, metadata)

    metadata.update(_location_fields(record))
    country_code = metadata.get("country_code")
    province = metadata.get("province")
    if country_code == "CA" and isinstance(province, str) and province.strip().lower() == "ontario":
        metadata["geo_allowed"] = True
        return GeoDecision(True, metadata)

    override_email, override_scope, override_active = _override_config(now)
    scope_allows = bool(
        override_active
        and (
            override_scope == "worldwide"
            or (override_scope == "canada" and country_code == "CA")
        )
    )
    # Refresh does not know the account email until Supabase identifies the
    # session. This flag lets auth_service identify the user only when an
    # active override could apply, then re-evaluate with the real email.
    potentially_eligible = scope_allows
    email_matches = bool(
        email and override_email and email.strip().lower() == override_email
    )
    if scope_allows and email_matches:
        metadata.update(
            geo_allowed=True,
            blocked_reason=None,
            override_used=True,
            override_scope=override_scope,
        )
        return GeoDecision(True, metadata, override_used=True, potentially_override_eligible=True)

    if not country_code or (country_code == "CA" and not province):
        metadata["blocked_reason"] = "unknown_location"
    elif country_code != "CA":
        metadata["blocked_reason"] = "outside_canada"
    else:
        metadata["blocked_reason"] = "outside_ontario"
    return GeoDecision(
        False,
        metadata,
        potentially_override_eligible=potentially_eligible,
    )
