"""Create the five campus food review tables."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

bigint = sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql").with_variant(sa.Integer(), "sqlite")
uint = sa.Integer().with_variant(mysql.INTEGER(unsigned=True), "mysql")
usmallint = sa.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), "mysql")
utinyint = sa.SmallInteger().with_variant(mysql.TINYINT(unsigned=True), "mysql")
utc_datetime = sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql")
username = sa.String(32).with_variant(
    mysql.VARCHAR(32, charset="utf8mb4", collation="utf8mb4_0900_as_ci"), "mysql"
).with_variant(sa.String(32, collation="NOCASE"), "sqlite")
mysql_options = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", bigint, primary_key=True, autoincrement=True),
        sa.Column("username", username, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(5), nullable=False, server_default="user"),
        sa.Column("created_at", utc_datetime, nullable=False),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        **mysql_options,
    )
    op.create_table(
        "categories",
        sa.Column("id", bigint, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("sort_order", usmallint, nullable=False, server_default="0"),
        sa.UniqueConstraint("name", name="uq_categories_name"),
        **mysql_options,
    )
    op.create_table(
        "shops",
        sa.Column("id", bigint, primary_key=True, autoincrement=True),
        sa.Column("category_id", bigint, sa.ForeignKey("categories.id", name="fk_shops_category"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("business_hours", sa.String(120)),
        sa.Column("lng", sa.Numeric(9, 6)),
        sa.Column("lat", sa.Numeric(8, 6)),
        sa.Column("status", sa.String(9), nullable=False, server_default="draft"),
        sa.Column("created_at", utc_datetime, nullable=False),
        sa.Column("updated_at", utc_datetime, nullable=False),
        sa.CheckConstraint("status IN ('draft', 'published', 'hidden')", name="ck_shops_status"),
        sa.CheckConstraint(
            "(lng IS NULL AND lat IS NULL) OR "
            "(lng IS NOT NULL AND lat IS NOT NULL AND lng BETWEEN -180 AND 180 AND lat BETWEEN -90 AND 90)",
            name="ck_shops_coordinates",
        ),
        **mysql_options,
    )
    op.create_index("ix_shops_status_category_id", "shops", ["status", "category_id", "id"])
    op.create_table(
        "reviews",
        sa.Column("id", bigint, primary_key=True, autoincrement=True),
        sa.Column("user_id", bigint, sa.ForeignKey("users.id", name="fk_reviews_author"), nullable=False),
        sa.Column("shop_id", bigint, sa.ForeignKey("shops.id", name="fk_reviews_shop"), nullable=False),
        sa.Column("rating", utinyint, nullable=False),
        sa.Column("content", sa.String(500), nullable=False),
        sa.Column("status", sa.String(9), nullable=False, server_default="published"),
        sa.Column("version", uint, nullable=False, server_default="1"),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("published_at", utc_datetime, nullable=False),
        sa.Column("updated_at", utc_datetime, nullable=False),
        sa.Column("moderation_reason", sa.String(255)),
        sa.Column("moderated_by", bigint, sa.ForeignKey("users.id", name="fk_reviews_moderator")),
        sa.Column("moderated_at", utc_datetime),
        sa.UniqueConstraint("user_id", "shop_id", name="uq_reviews_user_shop"),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        sa.CheckConstraint("length(trim(content)) > 0", name="ck_reviews_content"),
        sa.CheckConstraint("status IN ('published', 'deleted', 'removed')", name="ck_reviews_status"),
        sa.CheckConstraint("version >= 1", name="ck_reviews_version"),
        sa.CheckConstraint(
            "status <> 'removed' OR "
            "(moderation_reason IS NOT NULL AND length(trim(moderation_reason)) > 0 "
            "AND moderated_by IS NOT NULL AND moderated_at IS NOT NULL)",
            name="ck_reviews_moderation",
        ),
        **mysql_options,
    )
    op.create_index(
        "ix_reviews_shop_status_published_id", "reviews", ["shop_id", "status", "published_at", "id"]
    )
    op.create_table(
        "review_images",
        sa.Column("id", bigint, primary_key=True, autoincrement=True),
        sa.Column("review_id", bigint, sa.ForeignKey("reviews.id", name="fk_review_images_review"), nullable=False),
        sa.Column("object_key", sa.String(255), nullable=False),
        sa.Column("sort_order", utinyint, nullable=False),
        sa.Column("mime_type", sa.String(20), nullable=False),
        sa.Column("size_bytes", uint, nullable=False),
        sa.Column("created_at", utc_datetime, nullable=False),
        sa.UniqueConstraint("object_key", name="uq_review_images_object_key"),
        sa.UniqueConstraint("review_id", "sort_order", name="uq_review_images_review_order"),
        sa.CheckConstraint("sort_order BETWEEN 1 AND 3", name="ck_review_images_sort_order"),
        sa.CheckConstraint("mime_type IN ('image/jpeg', 'image/png')", name="ck_review_images_mime_type"),
        sa.CheckConstraint("size_bytes BETWEEN 1 AND 5242880", name="ck_review_images_size"),
        **mysql_options,
    )


def downgrade() -> None:
    op.drop_table("review_images")
    op.drop_table("reviews")
    op.drop_table("shops")
    op.drop_table("categories")
    op.drop_table("users")
