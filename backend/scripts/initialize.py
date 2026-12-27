from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Category, User
from app.schemas.auth import normalize_username
from app.security import hash_password


CATEGORIES = ("重庆小面", "火锅串串", "家常快餐", "特色小吃", "甜品饮品", "烧烤夜宵")


def main() -> None:
    settings = get_settings()
    try:
        username = normalize_username(settings.admin_username)
    except ValueError as exc:
        raise SystemExit(f"ADMIN_USERNAME 校验失败：{exc}") from None

    with SessionLocal.begin() as db:
        admin = db.scalar(select(User).where(User.username == username))
        if admin is None:
            if not 8 <= len(settings.admin_password) <= 128 or not settings.admin_password.strip():
                raise SystemExit("请通过 ADMIN_PASSWORD 设置 8～128 字的初始管理员密码。")
            db.add(User(username=username, password_hash=hash_password(settings.admin_password), role="admin"))
        elif admin.role != "admin":
            raise SystemExit("ADMIN_USERNAME 已被普通账号占用，请配置另一个用户名。")

        existing_names = set(db.scalars(select(Category.name)))
        db.add_all(
            Category(name=name, sort_order=index)
            for index, name in enumerate(CATEGORIES, start=1)
            if name not in existing_names
        )

    print("预置餐饮分类和管理员账号已就绪。")


if __name__ == "__main__":
    main()
