from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
import logging

from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Review, ReviewImage, Shop, User, utc_now
from app.services import media
from app.services.shops import get_shop_rating


logger = logging.getLogger(__name__)


def _utc_text(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _dump_review(
    review: Review,
    username: str,
    images: list[ReviewImage],
    *,
    admin: bool = False,
) -> dict:
    result = {
        "id": review.id,
        "shop_id": review.shop_id,
        "author": {"username": username},
        "rating": review.rating,
        "content": review.content,
        "status": review.status,
        "version": review.version,
        "is_demo": review.is_demo,
        "published_at": _utc_text(review.published_at),
        "updated_at": _utc_text(review.updated_at),
        "images": [
            {
                "id": image.id,
                "url": f"/api/v1/review-images/{image.id}",
                "mime_type": image.mime_type,
                "size_bytes": image.size_bytes,
                "sort_order": image.sort_order,
            }
            for image in images
        ],
    }
    if admin:
        result["author"]["id"] = review.user_id
        result.update(
            moderation_reason=review.moderation_reason,
            moderated_by=review.moderated_by,
            moderated_at=_utc_text(review.moderated_at),
        )
    return result


def get_shop(db: Session, shop_id: int, *, public: bool = False, lock: bool = False) -> Shop:
    statement = select(Shop).where(Shop.id == shop_id)
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    shop = db.scalar(statement)
    if shop is None or (public and shop.status != "published"):
        raise ApiError(404, "SHOP_NOT_FOUND", "店铺不存在或已下架。")
    return shop


def _images_for_reviews(db: Session, review_ids: list[int]) -> dict[int, list[ReviewImage]]:
    images_by_review = defaultdict(list)
    if review_ids:
        images = db.scalars(
            select(ReviewImage)
            .where(ReviewImage.review_id.in_(review_ids))
            .order_by(ReviewImage.sort_order)
        )
        for image in images:
            images_by_review[image.review_id].append(image)
    return images_by_review


def list_reviews(
    db: Session,
    shop_id: int,
    *,
    page: int,
    page_size: int,
    viewer: User | None = None,
    admin: bool = False,
    status: str | None = None,
) -> dict:
    get_shop(db, shop_id, public=not admin)
    filters = [Review.shop_id == shop_id]
    if not admin:
        filters += [Review.status == "published", Shop.status == "published"]
    elif status is not None:
        filters.append(Review.status == status)

    query = select(Review, User.username).join(User, User.id == Review.user_id)
    count_query = select(func.count(Review.id)).select_from(Review)
    if not admin:
        query = query.join(Shop, Shop.id == Review.shop_id)
        count_query = count_query.join(Shop, Shop.id == Review.shop_id)
    total = db.scalar(count_query.where(*filters))
    offset = (page - 1) * page_size
    entries = []
    if offset < total:
        entries = db.execute(
            query.where(*filters)
            .order_by(Review.published_at.desc(), Review.id.desc())
            .offset(offset)
            .limit(page_size)
        ).all()

    own = None
    if not admin and viewer is not None and viewer.role == "user":
        own = db.scalar(select(Review).where(Review.shop_id == shop_id, Review.user_id == viewer.id))
    review_ids = [review.id for review, _ in entries]
    if own is not None and own.status == "published" and own.id not in review_ids:
        review_ids.append(own.id)
    images_by_review = _images_for_reviews(db, review_ids)
    result = {
        "items": [
            _dump_review(review, username, images_by_review[review.id], admin=admin)
            for review, username in entries
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
    if not admin:
        result["my_review"] = (
            _dump_review(own, viewer.username, images_by_review[own.id])
            if own is not None and own.status == "published"
            else None
        )
        result["can_review"] = bool(
            viewer is not None
            and viewer.role == "user"
            and (own is None or own.status == "deleted")
        )
    return result


def _lock_review(db: Session, review_id: int) -> tuple[Shop, Review]:
    shop_id = db.scalar(select(Review.shop_id).where(Review.id == review_id))
    if shop_id is None:
        raise ApiError(404, "REVIEW_NOT_FOUND", "点评不存在。")
    shop = get_shop(db, shop_id, lock=True)
    review = db.scalar(
        select(Review)
        .where(Review.id == review_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if review is None:
        raise ApiError(404, "REVIEW_NOT_FOUND", "点评不存在。")
    return shop, review


def _require_current(review: Review, version: int, author: User | None = None) -> None:
    if author is not None and review.user_id != author.id:
        raise ApiError(403, "FORBIDDEN", "只能操作自己的点评。")
    if review.version != version:
        raise ApiError(409, "VERSION_CONFLICT", "点评已发生变化，请重新读取后再操作。")
    if review.status != "published":
        raise ApiError(409, "REVIEW_NOT_PUBLISHED", "这条点评当前无法修改或下架。")


@contextmanager
def _write_with_images(db: Session) -> Iterator[tuple[list[str], list[str]]]:
    uploaded: list[str] = []
    retired: list[str] = []
    committing = False
    try:
        yield uploaded, retired
        committing = True
        db.commit()
    except Exception as exc:
        db.rollback()
        if committing and isinstance(exc, DBAPIError) and exc.connection_invalidated:
            # A lost connection during COMMIT can leave its outcome unknown.
            if uploaded:
                logger.warning("Review commit outcome unknown; keeping uploaded image objects")
        else:
            media.remove_images(uploaded)
        raise
    else:
        media.remove_images(retired)


def _replace_images(
    db: Session,
    review: Review,
    retained_ids: list[int],
    new_images: list[media.ValidatedImage],
    uploaded: list[str],
    retired: list[str],
) -> list[ReviewImage]:
    existing = _images_for_reviews(db, [review.id])[review.id]
    retained_set = set(retained_ids)
    if not retained_set.issubset({image.id for image in existing}):
        raise ApiError(422, "VALIDATION_ERROR", "保留的图片须来自当前点评。")

    remaining = []
    for image in existing:
        if image.id in retained_set:
            remaining.append(image)
        else:
            retired.append(image.object_key)
            db.delete(image)
    db.flush()

    # Keep the stored relative order. Move retained rows left one at a time so
    # (review_id, sort_order) remains unique even while the updates are flushed.
    for sort_order, image in enumerate(remaining, start=1):
        if image.sort_order != sort_order:
            image.sort_order = sort_order
            db.flush()

    for sort_order, new_image in enumerate(new_images, start=len(remaining) + 1):
        object_key = media.new_object_key(new_image)
        uploaded.append(object_key)
        media.put_image(object_key, new_image)
        image = ReviewImage(
            review_id=review.id,
            object_key=object_key,
            sort_order=sort_order,
            mime_type=new_image.mime_type,
            size_bytes=len(new_image.data),
        )
        db.add(image)
        remaining.append(image)
    db.flush()
    return remaining


def _change_result(
    db: Session,
    review: Review,
    username: str,
    images: list[ReviewImage],
    *,
    admin: bool = False,
) -> dict:
    return {
        "review": _dump_review(review, username, images, admin=admin),
        **get_shop_rating(db, review.shop_id),
    }


def publish(
    db: Session,
    shop_id: int,
    author: User,
    rating: int,
    content: str,
    new_images: list[media.ValidatedImage],
) -> dict:
    with _write_with_images(db) as (uploaded, retired):
        get_shop(db, shop_id, public=True, lock=True)
        existing = db.scalar(
            select(Review)
            .where(Review.shop_id == shop_id, Review.user_id == author.id)
            .with_for_update()
        )
        if existing is not None and existing.status == "removed":
            raise ApiError(409, "REVIEW_BLOCKED", "您的点评已因违规下架，无法在此店铺重新发布。")
        if existing is not None and existing.status == "published":
            raise ApiError(409, "REVIEW_EXISTS", "您已点评此店铺，可以编辑现有点评。")

        now = utc_now()
        if existing is None:
            existing = Review(user_id=author.id, shop_id=shop_id, version=1)
            db.add(existing)
        else:
            existing.version += 1
        existing.status = "published"
        existing.rating = rating
        existing.content = content
        existing.is_demo = False
        existing.published_at = now
        existing.updated_at = now
        try:
            db.flush()
        except IntegrityError as exc:
            detail = str(exc.orig)
            if "uq_reviews_user_shop" in detail or "reviews.user_id, reviews.shop_id" in detail:
                raise ApiError(409, "REVIEW_EXISTS", "您已点评此店铺，可以编辑现有点评。") from exc
            raise
        images = _replace_images(db, existing, [], new_images, uploaded, retired)
        return _change_result(db, existing, author.username, images)


def edit(
    db: Session,
    review_id: int,
    author: User,
    version: int,
    rating: int,
    content: str,
    retained_ids: list[int],
    new_images: list[media.ValidatedImage],
) -> dict:
    with _write_with_images(db) as (uploaded, retired):
        shop, review = _lock_review(db, review_id)
        _require_current(review, version, author)
        if shop.status != "published":
            raise ApiError(404, "SHOP_NOT_FOUND", "店铺不存在或已下架。")
        review.rating = rating
        review.content = content
        review.version += 1
        review.updated_at = utc_now()
        images = _replace_images(db, review, retained_ids, new_images, uploaded, retired)
        return _change_result(db, review, author.username, images)


def delete(db: Session, review_id: int, author: User, version: int) -> None:
    with _write_with_images(db) as (uploaded, retired):
        _, review = _lock_review(db, review_id)
        _require_current(review, version, author)
        review.status = "deleted"
        review.version += 1
        review.updated_at = utc_now()
        _replace_images(db, review, [], [], uploaded, retired)


def remove(db: Session, review_id: int, admin: User, version: int, reason: str) -> dict:
    _, review = _lock_review(db, review_id)
    _require_current(review, version)
    now = utc_now()
    review.status = "removed"
    review.version += 1
    review.moderation_reason = reason
    review.moderated_by = admin.id
    review.moderated_at = now
    review.updated_at = now
    db.flush()
    images = _images_for_reviews(db, [review.id])[review.id]
    username = db.scalar(select(User.username).where(User.id == review.user_id))
    result = _change_result(db, review, username, images, admin=True)
    db.commit()
    return result


def public_image(db: Session, image_id: int) -> ReviewImage:
    image = db.scalar(
        select(ReviewImage)
        .join(Review, Review.id == ReviewImage.review_id)
        .join(Shop, Shop.id == Review.shop_id)
        .where(ReviewImage.id == image_id, Review.status == "published", Shop.status == "published")
    )
    if image is None:
        raise ApiError(404, "IMAGE_NOT_FOUND", "图片不存在或已下架。")
    return image
