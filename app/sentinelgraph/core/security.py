from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from typing import Any

import jwt
from pwdlib import PasswordHash

from sentinelgraph.core.config import Settings

_password_hash = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = _password_hash.hash(token_urlsafe(48))


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def get_jwt_secret(settings: Settings) -> str:
    if settings.jwt_secret_key is None:
        raise ValueError(
            "JWT is not configured. Set SENTINELGRAPH_JWT_SECRET_KEY to a random secret "
            "of at least 32 characters."
        )
    return settings.jwt_secret_key.get_secret_value()


def create_access_token(user_id: int, settings: Settings) -> tuple[str, int]:
    expires_in = settings.jwt_access_token_minutes * 60
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
        "type": "access",
    }
    token = jwt.encode(payload, get_jwt_secret(settings), algorithm="HS256")
    return token, expires_in


def decode_access_token(token: str, settings: Settings) -> int:
    payload = jwt.decode(
        token,
        get_jwt_secret(settings),
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        options={"require": ["sub", "exp", "iat", "iss", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise jwt.InvalidTokenError("Invalid token subject")
    return int(subject)
