import argparse
from secrets import token_urlsafe

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Review, Shop, User
from app.security import hash_password


DEMO_REVIEWS = (
    ("甲", 5, "现场演示用的 5 星样例，演示图文点评下架和评分重算流程。"),
    ("乙", 3, "现场演示用的 3 星样例，用于与另一条演示点评比较。"),
)


def seed_demo(shop_id: int) -> int:
    inserted = 0
    with SessionLocal.begin() as db:
        shop = db.scalar(select(Shop).where(Shop.id == shop_id).with_for_update())
        if shop is None or shop.status != "published":
            raise ValueError("请选择已上架的门店作为演示目标。")

        for marker, rating, content in DEMO_REVIEWS:
            username = f"演示食客{marker}-{shop_id}"
            author = db.scalar(select(User).where(User.username == username))
            if author is not None:
                review = db.scalar(select(Review).where(Review.shop_id == shop_id, Review.user_id == author.id))
                if review is not None and review.is_demo:
                    continue
                raise ValueError(f"演示作者名称已被占用：{username}。")

            author = User(username=username, role="user", password_hash=hash_password(token_urlsafe(32)))
            db.add(author)
            db.flush()
            db.add(Review(shop_id=shop_id, user_id=author.id, rating=rating, content=content, is_demo=True))
            inserted += 1
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="为已上架店铺添加两条带演示标记的样例点评。")
    parser.add_argument("--shop-id", type=int, required=True, help="已人工确认并上架的门店 ID")
    args = parser.parse_args()
    if not 0 < args.shop_id < 2**64:
        parser.error("--shop-id 须为有效的门店 ID。")
    try:
        inserted = seed_demo(args.shop_id)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"店铺 {args.shop_id} 新增 {inserted} 条已标记的演示点评。")


if __name__ == "__main__":
    main()
