from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas.auth import LoginInput, RegisteredUser, RegisterInput, SessionUser
from app.security import SESSION_COOKIE, SESSION_PATH, create_session_token, hash_password, verify_password


router = APIRouter(prefix="/auth", tags=["账号"])
DB = Annotated[Session, Depends(get_db)]


def find_user(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


@router.post("/register", response_model=RegisteredUser, status_code=201)
def register(payload: RegisterInput, db: DB) -> User:
    if payload.password != payload.password_confirmation:
        raise ApiError(422, "PASSWORD_MISMATCH", "两次输入的密码不一致。")
    if find_user(db, payload.username) is not None:
        raise ApiError(409, "USERNAME_EXISTS", "此用户名已被使用。")

    user = User(username=payload.username, password_hash=hash_password(payload.password), role="user")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if find_user(db, payload.username) is not None:
            raise ApiError(409, "USERNAME_EXISTS", "此用户名已被使用。") from None
        raise
    return user


@router.post("/login", response_model=SessionUser)
def login(payload: LoginInput, response: Response, db: DB) -> User:
    user = find_user(db, payload.username)
    if not verify_password(payload.password, user.password_hash if user is not None else None):
        raise ApiError(401, "INVALID_CREDENTIALS", "用户名或密码错误。")

    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        max_age=settings.session_minutes * 60,
        path=SESSION_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return user


@router.get("/me", response_model=SessionUser)
def me(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


@router.post("/logout", status_code=204, response_class=Response)
def logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE,
        path=SESSION_PATH,
        secure=get_settings().cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response
