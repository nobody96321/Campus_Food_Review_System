from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.config import get_settings


SESSION_COOKIE = "campus_session"
SESSION_PATH = "/api/v1"
SESSION_ISSUER = "campus-food-review"
JWT_ALGORITHM = "HS256"
PASSWORD_HASH = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return PASSWORD_HASH.hash(password)


DUMMY_PASSWORD_HASH = hash_password(uuid4().hex)


def verify_password(password: str, saved_hash: str | None) -> bool:
    try:
        matches = PASSWORD_HASH.verify(password, saved_hash or DUMMY_PASSWORD_HASH)
    except (ValueError, UnknownHashError):
        return False
    return bool(saved_hash) and matches


def create_session_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "iss": SESSION_ISSUER,
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.session_minutes),
        },
        settings.jwt_secret,
        algorithm=JWT_ALGORITHM,
    )


def session_user_id(token: str) -> int | None:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[JWT_ALGORITHM],
            issuer=SESSION_ISSUER,
            options={"require": ["iss", "sub", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError):
        return None
    return user_id if 0 < user_id <= 2**64 - 1 else None
