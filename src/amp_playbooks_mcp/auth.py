from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from fastmcp.server.auth.providers.workos import AuthKitProvider

from .config import Settings


@dataclass(frozen=True)
class Principal:
    workos_id: str
    email: str
    name: str | None


def build_auth_provider(settings: Settings) -> AuthKitProvider:
    return AuthKitProvider(
        authkit_domain=settings.workos_authkit_domain,
        base_url=settings.workos_authkit_domain,
    )


def principal_from_claims(claims: Mapping[str, Any]) -> Principal:
    email = claims.get("email")
    if not email:
        raise ValueError("token has no email claim")
    return Principal(
        workos_id=claims.get("sub", ""),
        email=email,
        name=claims.get("name") or None,
    )
