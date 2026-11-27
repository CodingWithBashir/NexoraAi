"""Optional accounts via Supabase Auth.

``NEXORA_AUTH=none`` (default): single-user mode, every request is allowed and ``current_user``
returns ``None`` (the store then shows all records).

``NEXORA_AUTH=supabase``: every ``/api`` route except the public ones requires a Supabase access
token, sent as ``Authorization: Bearer <jwt>`` or — for EventSource and download links, which
cannot set headers — as ``?access_token=<jwt>``. Tokens are verified with the project's JWT secret
(``NEXORA_SUPABASE_JWT_SECRET``, HS256) or, if that is not set, the project's JWKS endpoint
(asymmetric signing keys). The user id (``sub``) scopes tasks, chats, files and memory.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import HTTPException, Request

from .config import settings

PUBLIC_PREFIXES = ("/api/health", "/api/auth/config", "/api/share/")


@dataclass(frozen=True)
class User:
    id: str
    email: str | None = None


def enabled() -> bool:
    return settings.auth == "supabase"


@lru_cache(maxsize=1)
def _jwks() -> jwt.PyJWKClient:
    if not settings.supabase_url:
        raise RuntimeError("NEXORA_SUPABASE_URL is required for JWKS verification")
    return jwt.PyJWKClient(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json", cache_keys=True)


def verify(token: str) -> User:
    try:
        if settings.supabase_jwt_secret:
            claims = jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
        else:
            key = _jwks().get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key.key, algorithms=["RS256", "ES256"], audience="authenticated")
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"Invalid session: {e}") from e
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(401, "Invalid session: no subject")
    return User(id=str(sub), email=claims.get("email"))


def token_from(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.query_params.get("access_token")


async def require_user(request: Request) -> None:
    """Router-level dependency: authenticates and stores the user on ``request.state``."""
    request.state.user = None
    if not enabled() or request.url.path.startswith(PUBLIC_PREFIXES) or request.method == "OPTIONS":
        return
    token = token_from(request)
    if not token:
        raise HTTPException(401, "Sign in required")
    request.state.user = verify(token)


def current_user(request: Request) -> str | None:
    """User id for scoping, or ``None`` in single-user mode."""
    u: User | None = getattr(request.state, "user", None)
    return u.id if u else None


def actor(request: Request) -> str:
    u: User | None = getattr(request.state, "user", None)
    return (u.email or u.id) if u else "Bashir"
