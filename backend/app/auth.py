from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.security import SESSION_COOKIE, session_user_id


def get_optional_user(request: Request, db: Annotated[Session, Depends(get_db)]) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    user_id = session_user_id(token) if token else None
    return db.get(User, user_id) if user_id is not None else None


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise ApiError(401, "LOGIN_REQUIRED", "请登录后继续。")
    return user


def require_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != "user":
        raise ApiError(403, "FORBIDDEN", "只有普通账号可以操作点评。")
    return user


def require_admin(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None or user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "请使用管理员账号访问后台。")
    return user
