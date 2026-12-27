from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


class Base(DeclarativeBase):
    pass


BIGINT = BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql").with_variant(Integer(), "sqlite")
UINT = Integer().with_variant(mysql.INTEGER(unsigned=True), "mysql")
USMALLINT = SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), "mysql")
UTINYINT = SmallInteger().with_variant(mysql.TINYINT(unsigned=True), "mysql")
UTC_DATETIME = DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql")
USERNAME = String(32).with_variant(
    mysql.VARCHAR(32, charset="utf8mb4", collation="utf8mb4_0900_as_ci"), "mysql"
).with_variant(String(32, collation="NOCASE"), "sqlite")
MYSQL_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_0900_ai_ci"}


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        MYSQL_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(USERNAME, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(5), nullable=False, default="user", server_default="user")
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("name", name="uq_categories_name"), MYSQL_OPTIONS)

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    sort_order: Mapped[int] = mapped_column(USMALLINT, nullable=False, default=0, server_default="0")


class Shop(Base):
    __tablename__ = "shops"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'hidden')", name="ck_shops_status"),
        CheckConstraint(
            "(lng IS NULL AND lat IS NULL) OR "
            "(lng IS NOT NULL AND lat IS NOT NULL AND lng BETWEEN -180 AND 180 AND lat BETWEEN -90 AND 90)",
            name="ck_shops_coordinates",
        ),
        Index("ix_shops_status_category_id", "status", "category_id", "id"),
        MYSQL_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", name="fk_shops_category"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    business_hours: Mapped[str | None] = mapped_column(String(120))
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    lat: Mapped[Decimal | None] = mapped_column(Numeric(8, 6))
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="draft", server_default="draft")
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now, onupdate=utc_now)

    category: Mapped[Category] = relationship()


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "shop_id", name="uq_reviews_user_shop"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        CheckConstraint("length(trim(content)) > 0", name="ck_reviews_content"),
        CheckConstraint("status IN ('published', 'deleted', 'removed')", name="ck_reviews_status"),
        CheckConstraint("version >= 1", name="ck_reviews_version"),
        CheckConstraint(
            "status <> 'removed' OR "
            "(moderation_reason IS NOT NULL AND length(trim(moderation_reason)) > 0 "
            "AND moderated_by IS NOT NULL AND moderated_at IS NOT NULL)",
            name="ck_reviews_moderation",
        ),
        Index("ix_reviews_shop_status_published_id", "shop_id", "status", "published_at", "id"),
        MYSQL_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", name="fk_reviews_author"), nullable=False)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shops.id", name="fk_reviews_shop"), nullable=False)
    rating: Mapped[int] = mapped_column(UTINYINT, nullable=False)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(9), nullable=False, default="published", server_default="published")
    version: Mapped[int] = mapped_column(UINT, nullable=False, default=1, server_default="1")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    published_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now, onupdate=utc_now)
    moderation_reason: Mapped[str | None] = mapped_column(String(255))
    moderated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_reviews_moderator"))
    moderated_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)


class ReviewImage(Base):
    __tablename__ = "review_images"
    __table_args__ = (
        UniqueConstraint("object_key", name="uq_review_images_object_key"),
        UniqueConstraint("review_id", "sort_order", name="uq_review_images_review_order"),
        CheckConstraint("sort_order BETWEEN 1 AND 3", name="ck_review_images_sort_order"),
        CheckConstraint("mime_type IN ('image/jpeg', 'image/png')", name="ck_review_images_mime_type"),
        CheckConstraint("size_bytes BETWEEN 1 AND 5242880", name="ck_review_images_size"),
        MYSQL_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", name="fk_review_images_review"), nullable=False)
    object_key: Mapped[str] = mapped_column(String(255), nullable=False)
    sort_order: Mapped[int] = mapped_column(UTINYINT, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(20), nullable=False)
    size_bytes: Mapped[int] = mapped_column(UINT, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, nullable=False, default=utc_now)
