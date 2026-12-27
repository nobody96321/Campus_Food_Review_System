from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.errors import ApiError
from app.models import Category, Review, Shop
from app.services.cache import POPULAR_LIMIT, read_popular_ids, write_popular_ids


def shop_filters(q: str | None, category_id: int | None, status: str | None) -> list[ColumnElement[bool]]:
    filters = []
    if status is not None:
        filters.append(Shop.status == status)
    if category_id is not None:
        filters.append(Shop.category_id == category_id)
    if q and (keyword := q.strip()):
        filters.append(Shop.name.icontains(keyword, autoescape=True))
    return filters


def _rating_fields(total: int, count: int) -> dict:
    avg = (Decimal(total) / count).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) if count else None
    return {"avg_rating": float(avg) if avg is not None else None, "review_count": count}


def get_shop_rating(db: Session, shop_id: int) -> dict:
    total, count = db.execute(
        select(func.sum(Review.rating), func.count(Review.id)).where(
            Review.shop_id == shop_id, Review.status == "published"
        )
    ).one()
    return _rating_fields(total, count)


def dump_shop(
    shop: Shop, category: Category, avg_rating: float | None, review_count: int, *, include_status: bool = False
) -> dict:
    result = {
        "id": shop.id,
        "name": shop.name,
        "category_id": category.id,
        "category": {"id": category.id, "name": category.name},
        "address": shop.address,
        "business_hours": shop.business_hours,
        "lng": float(shop.lng) if shop.lng is not None else None,
        "lat": float(shop.lat) if shop.lat is not None else None,
        "avg_rating": avg_rating,
        "review_count": review_count,
    }
    if include_status:
        result["status"] = shop.status
    return result


def _rating_columns():
    return (
        select(
            func.sum(Review.rating).label("rating_sum"),
            func.count(Review.id).label("review_count"),
        )
        .where(Review.shop_id == Shop.id, Review.status == "published")
        .correlate(Shop)
    )


def _shop_query():
    reviews = _rating_columns()
    return select(
        Shop,
        Category,
        reviews.with_only_columns(func.sum(Review.rating)).scalar_subquery(),
        reviews.with_only_columns(func.count(Review.id)).scalar_subquery(),
    ).join(Category, Category.id == Shop.category_id)


def _dump_results(rows, *, include_status: bool = False) -> list[dict]:
    return [
        dump_shop(shop, category, **_rating_fields(total, count), include_status=include_status)
        for shop, category, total, count in rows
    ]


def _count_shops(db: Session, filters: list[ColumnElement[bool]]) -> int:
    return db.scalar(select(func.count(Shop.id)).where(*filters))


def _popular_ids(db: Session) -> list[int]:
    available, ids = read_popular_ids()
    if ids is not None:
        return ids
    count = func.count(Review.id)
    avg = func.avg(Review.rating)
    statement = (
        select(Shop.id)
        .join(Review, Review.shop_id == Shop.id)
        .where(Shop.status == "published", Review.status == "published")
        .group_by(Shop.id)
        .order_by(count.desc(), avg.desc(), Shop.id)
        .limit(POPULAR_LIMIT)
    )
    ids = list(db.scalars(statement))
    if available:
        write_popular_ids(ids)
    return ids


def shops_with_ratings(
    db: Session,
    filters: list[ColumnElement[bool]],
    *,
    page: int,
    page_size: int,
    include_status: bool = False,
    popular: bool = False,
) -> dict:
    statement = _shop_query().where(*filters)
    if popular and (ids := _popular_ids(db)):
        rank = {shop_id: index for index, shop_id in enumerate(ids)}
        statement = statement.order_by(case(rank, value=Shop.id, else_=len(ids)))
    rows = db.execute(statement.order_by(Shop.id).offset((page - 1) * page_size).limit(page_size))
    result = _dump_results(rows, include_status=include_status)
    return {"items": result, "total": _count_shops(db, filters), "page": page, "page_size": page_size}


def public_shops(
    db: Session, q: str | None, category_id: int | None, view: str, page: int, page_size: int
) -> dict:
    filters = shop_filters(q, category_id, "published")
    if view == "map":
        rows = db.execute(
            _shop_query().where(*filters, Shop.lng.is_not(None), Shop.lat.is_not(None)).order_by(Shop.id)
        )
        result = _dump_results(rows)
        return {
            "items": result,
            "total": len(result),
            "matched_total": _count_shops(db, filters),
            "page": 1,
            "page_size": len(result),
        }
    return shops_with_ratings(
        db, filters, page=page, page_size=page_size, popular=not (q and q.strip()) and category_id is None
    )


def public_shop(db: Session, shop_id: int) -> dict:
    rows = _dump_results(db.execute(_shop_query().where(Shop.id == shop_id, Shop.status == "published")))
    if not rows:
        raise ApiError(404, "SHOP_NOT_FOUND", "店铺不存在或已下架。")
    return rows[0]
