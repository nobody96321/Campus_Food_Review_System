"""Seed the isolated MySQL database used by the NFR-01 performance check."""

import json
from secrets import token_urlsafe

from sqlalchemy import func, select

from app.db import SessionLocal, engine
from app.models import Category, Review, Shop, User
from app.security import hash_password


def main() -> None:
    database = engine.url.database or ""
    if engine.url.get_backend_name() != "mysql" or not database.endswith("_loadtest"):
        raise SystemExit("Use an isolated MySQL database with a name ending in _loadtest.")

    with SessionLocal.begin() as session:
        if session.scalar(select(Shop.id).limit(1)) or session.scalar(select(Review.id).limit(1)):
            raise SystemExit("The performance dataset requires empty shops and reviews tables.")

        category_ids = list(session.scalars(select(Category.id).order_by(Category.id)))
        if not category_ids:
            raise SystemExit("Run the application initializer before seeding performance data.")

        users = [
            User(username=f"perftest_{index:02d}", password_hash=hash_password(token_urlsafe(24)), role="user")
            for index in range(1, 11)
        ]
        shops = [
            Shop(
                category_id=category_ids[index % len(category_ids)],
                name=f"压测样本门店 {index:03d}",
                address="虚构压测地址",
                status="published",
            )
            for index in range(1, 101)
        ]
        session.add_all(users + shops)
        session.flush()

        reviews = [
            Review(
                user_id=user.id,
                shop_id=shop.id,
                rating=(index % 5) + 1,
                content="用于接口性能验收的合成点评。",
                status="published",
                is_demo=True,
            )
            for shop in shops
            for index, user in enumerate(users)
        ]
        session.add_all(reviews)
        session.flush()

        printout = {
            "database": database,
            "shops": session.scalar(select(func.count()).select_from(Shop)),
            "reviews": session.scalar(select(func.count()).select_from(Review)),
            "shop_id": shops[0].id,
            "query": "压测样本",
        }

    print(json.dumps(printout, ensure_ascii=False))


if __name__ == "__main__":
    main()
